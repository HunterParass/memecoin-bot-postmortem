"""The decision paths from the chain (data/chain_paths.py, boost.ShadowBook._chain_decision_paths, Nov 21): pump.fun's
trade list refuses the home PC, so every path failed (807 of 807, Nov 15). A fake Helius node holds one synthetic coin
at a time: its curve's TradeEvents, the migration, a constant-product pool's Buy/SellEvents among trade-less probes,
and the buyback agent's buy-and-burns (vault and pool balances, no event). Synthetic data only."""

import base64
import math
import struct

import pytest
from solders.keypair import Keypair
from solders.pubkey import Pubkey

from memebot.config import Config
from memebot.constants import SOL_MINT
from memebot.data import chain_paths
from memebot.data.chain_candles import BUY_EVENT, SELL_EVENT
from memebot.data.chain_paths import DAY_CREDITS, KV_KEY, ChainPaths, boost_vault, post_price
from memebot.data.chain_tape import TRADE_EVENT
from memebot.data.pool_price import bonding_curve_address, canonical_pool
from memebot.portfolio.store import Store
from memebot.strategy import buyback_watch, ledger_check
from memebot.strategy.boost import (
    CHAIN_GRAD_WINDOW,
    CHAIN_SALE_WINDOW,
    DECISION_GRAD_S,
    DECISION_PATH_VERSION,
    DECISION_STOP_MARGIN_S,
    GRAD_PRICE_SOL,
    RETRY_AFTER_S,
    TAPE_TRIES,
    ShadowBook,
    ShadowTrade,
)
from memebot.utils.usage import KV_KEY as USAGE_KEY
from memebot.utils.usage import METER, cycle_bounds

from .test_scorer import START, contract
from .test_scorer import opp as ledger_opp
from .test_scorer import run as score

AUTH = str(Keypair().pubkey())       # the boost authority: signs the agent's buys
VIRTUAL = 17_585_000_000             # the pool's virtual SOL (lamports): in its price, not in its SOL account
D0 = START + 3600 + 0.4              # a decision (validated_at), inside the scorer's test clock
STOP = 7200.0


def trade_event(mint, wallet, buy, sol_l, tok_raw, v_sol_l, v_tok_raw, ts):
    raw = TRADE_EVENT + bytes(Pubkey.from_string(mint)) + struct.pack("<QQ", sol_l, tok_raw)
    raw += bytes([1 if buy else 0]) + bytes(Pubkey.from_string(wallet)) + struct.pack("<q", int(ts))
    return raw + struct.pack("<QQ", v_sol_l, v_tok_raw) + bytes(100)


def pool_event(pool, wallet, buy, base_raw, reserve_raw, quote_l, lp_l, user_quote_l):
    """PumpSwap's BuyEvent/SellEvent: base at 16, the pool's base reserve before at 48, quote at 64, the LP fee at 80,
    the user's quote (fees in) at 112, the pool at 120, the user at 152."""
    raw = (BUY_EVENT if buy else SELL_EVENT) + struct.pack("<q", 0) + struct.pack("<Q", base_raw) + bytes(24)
    raw += struct.pack("<QQ", reserve_raw, 0) + struct.pack("<QQQ", quote_l, 20, lp_l) + bytes(24)
    raw += struct.pack("<Q", user_quote_l)
    assert len(raw) == 120
    return raw + bytes(Pubkey.from_string(pool)) + bytes(Pubkey.from_string(wallet)) + bytes(100)


def bal(i, mint, owner, amount):
    return {"accountIndex": i, "mint": mint, "owner": owner, "uiTokenAmount": {"amount": str(amount), "decimals": 6}}


class Node:
    """getTransactionsForAddress (full, newest first, the blockTime and status filters, pages of `limit`) and
    getAccountInfo, over the transactions added; `fail` calls raise first (a rate limit)."""

    def __init__(self):
        self.txs, self.calls, self.accounts, self.fail, self._n = [], [], {}, 0, {}

    def add(self, ts, addrs, events=(), logs=(), pre=(), post=(), keys=None, err=None):
        ts = int(ts)
        n = self._n.get(ts, 0)
        self._n[ts] = n + 1
        sig = f"sig{len(self.txs)}"
        tx = {"_addrs": set(addrs), "blockTime": ts, "slot": ts * 10 + n // 50, "transactionIndex": n % 50,
              "transaction": {"signatures": [sig], "message": {"accountKeys": keys or [str(Keypair().pubkey())]}},
              "meta": {"err": err, "logMessages": list(logs) + [f"Program data: {base64.b64encode(e).decode()}"
                                                                for e in events],
                       "preTokenBalances": list(pre), "postTokenBalances": list(post)}}
        self.txs.append(tx)
        return tx

    async def call(self, method, params):
        self.calls.append(method)
        if self.fail:
            self.fail -= 1
            raise RuntimeError("rpc: 429 Too Many Requests")
        if method == "getAccountInfo":
            return {"value": self.accounts.get(params[0])}
        assert method == "getTransactionsForAddress"
        addr, cfg = params
        assert cfg["transactionDetails"] == "full" and cfg["sortOrder"] == "desc" and cfg["limit"] <= 100
        f = cfg["filters"]
        rows = [t for t in self.txs if addr in t["_addrs"] and t["blockTime"] < f["blockTime"]["lt"]
                and (f.get("status") != "succeeded" or t["meta"]["err"] is None)]
        rows.sort(key=lambda t: (t["blockTime"], t["slot"], t["transactionIndex"]), reverse=True)
        start = int(cfg.get("paginationToken") or 0)
        end = start + cfg["limit"]
        return {"data": rows[start:end], "paginationToken": str(end) if end < len(rows) else None}

    def gtfa(self):
        return self.calls.count("getTransactionsForAddress")


def curve_account(complete):
    raw = bytes(48) + bytes([1 if complete else 0]) + bytes(100)
    return {"data": [base64.b64encode(raw).decode(), "base64"], "owner": "pump"}


class Coin:
    """One synthetic coin on the node, with the true price after each of its trades (`truth`: ts, slot, place in the
    slot, price) to check the decoded paths against."""

    def __init__(self, node, d, g=None, hold=True, probes=3, curve_from=-700.0, curve_to=None, broken_at=None,
                 quiet=(0, 0)):
        self.node, self.d, self.g = node, d, g
        self.mint = str(Keypair().pubkey())
        self.curve, self.pool = bonding_curve_address(self.mint), canonical_pool(self.mint)
        self.vault = boost_vault(self.pool)
        self.vault_owner = str(Keypair().pubkey())
        self.truth = []
        end = g if g is not None else (curve_to or d + STOP + 400)
        node.accounts[self.curve] = curve_account(g is not None)
        w = [str(Keypair().pubkey()) for _ in range(4)]
        v_tok = 300_000_000 * 10**6
        ts, k = d + curve_from, 0
        while ts <= end:
            frac = (0.80 + 0.20 * (ts - d - curve_from) / (end - d - curve_from)) if g is not None else \
                max(0.2, 0.85 - 0.6 * (ts - d) / STOP)
            v_sol = int(frac * GRAD_PRICE_SOL * v_tok / 10**6 * 1e9)
            ev = trade_event(self.mint, w[k % 4], k % 3 != 2, 100_000_000, 200_000 * 10**6, v_sol, v_tok, ts)
            if broken_at is not None and abs(ts - broken_at) < 3:
                ev = ev[:60]                                    # an unreadable trade event
            tx = self.node.add(ts, {self.curve}, [ev], logs=["Program log: Instruction: Buy"])
            self.truth.append((int(ts), tx["slot"], tx["transactionIndex"], (v_sol / 1e9) / (v_tok / 1e6)))
            if k % 4 == 0:
                self.node.add(ts, {self.curve})                  # a transaction on the curve that isn't a trade
            ts, k = ts + 5, k + 1
        if g is None:
            return
        # the migration: the curve's last real transaction (later tries only log "already migrated"), the pool's
        # first, and the vault's funding
        self.node.add(g, {self.curve, self.pool, self.vault}, logs=["Program log: Instruction: MigrateV2"],
                      post=[bal(1, SOL_MINT, self.vault_owner, VIRTUAL)],
                      keys=[AUTH, self.vault])
        self.node.add(g + 5000, {self.curve}, logs=["Program log: Instruction: MigrateV2", "Program log: already "
                                                    "migrated"])
        self.Q, self.B = int(GRAD_PRICE_SOL * 200_000_000 * 1e9), 200_000_000 * 10**6   # effective SOL, tokens raw
        self.left = VIRTUAL
        agent_at = {int(g + 3 + 12 * i) for i in range(29)}
        for s in range(int(g) + 1, int(g) + 431):
            for _ in range(probes):
                self.node.add(s, {self.pool})                    # an MEV bot's probe: names the pool, trades nothing
            if g + quiet[0] <= s < g + quiet[1]:
                continue                                         # probes only: no trade, no agent
            buy = (s % 2 == 0) if s > g + 60 else hold
            self._trade(s, buy, w[s % 4])
            if s == g + 30:                                      # a failed buy: the status filter leaves it out
                self.node.add(s, {self.pool}, [pool_event(self.pool, w[0], True, 10**6, self.B, 10**9, 0, 10**9)],
                              err={"InstructionError": [0, {"Custom": 6004}]})
            if s in agent_at:
                self._agent(s)

    def _trade(self, s, buy, wallet):
        q0, b0 = self.Q, self.B
        if buy:
            b = int(b0 * 500_000_000 / (q0 + 500_000_000))
            q = math.ceil(q0 * b / (b0 - b))
            lp = q * 20 // 10_000
            self.Q, self.B = q0 + q + lp, b0 - b
        else:
            b = int(b0 * 0.004)
            q = q0 * b // (b0 + b)
            lp = q * 20 // 10_000
            self.Q, self.B = q0 - q + lp, b0 + b
        tx = self.node.add(s, {self.pool}, [pool_event(self.pool, wallet, buy, b, b0, q, lp, q + 3 * lp)])
        self.truth.append((s, tx["slot"], tx["transactionIndex"], (self.Q / 1e9) / (self.B / 1e6)))

    def _agent(self, s):
        """boost_buy_and_burn: 0.6 SOL from the vault into the pool, the tokens burned out of the pool's vault."""
        q = min(600_000_000, self.left)
        b = int(self.B * q / (self.Q + q))
        real = self.Q - VIRTUAL
        pre = [bal(1, SOL_MINT, self.vault_owner, self.left), bal(2, self.mint, self.pool, self.B),
               bal(3, SOL_MINT, self.pool, real)]
        post = ([bal(1, SOL_MINT, self.vault_owner, self.left - q)] if self.left - q > 0 else []) + [
            bal(2, self.mint, self.pool, self.B - b), bal(3, SOL_MINT, self.pool, real + q)]
        self.left -= q
        self.Q, self.B = self.Q + q, self.B - b
        tx = self.node.add(s, {self.pool, self.vault}, logs=["Program log: Instruction: BoostBuyAndBurn"], pre=pre,
                           post=post, keys=[AUTH, self.vault, str(Keypair().pubkey()), str(Keypair().pubkey())])
        self.truth.append((s, tx["slot"], tx["transactionIndex"], (self.Q / 1e9) / (self.B / 1e6)))

    def expected(self, a, z):
        """(per-second path, opening price) a window [a, z] should hold, from the truth."""
        rows = sorted(self.truth, key=lambda r: (r[1], r[2]))
        per_s = {}
        for ts, _, _, px in rows:
            if a <= ts <= z:
                per_s[math.floor(ts - self.d)] = px / GRAD_PRICE_SOL
        before = [r for r in rows if r[0] < a]
        return sorted(per_s.items()), (before[-1][3] / GRAD_PRICE_SOL if before else None)

    def standing(self, x):
        rows = sorted((r for r in self.truth if r[0] <= x), key=lambda r: (r[1], r[2]))
        return rows[-1][3] / GRAD_PRICE_SOL


def trade_for(coin, passes=None, graduated=True, **features):
    t = ShadowTrade(coin.mint, coin.mint[:4], coin.d - 120, 0.86 * GRAD_PRICE_SOL, 0.86, coin.d - 3600, True)
    t.graduated_at = coin.g if graduated else None
    t.decision = "bought"
    t.features.update(rule_check="pass", rule_passes=passes or [coin.d], **features)
    return t


def book_with(node, store, now, trades):
    book = ShadowBook(Config().strategies.boost, store)
    book.path_chain = ChainPaths(node, store, clock=lambda: now)
    book.trades += trades
    return book


def due(last):
    return last + STOP + DECISION_STOP_MARGIN_S + DECISION_GRAD_S + 121


def same_path(window, want):
    got = window["path"]
    assert [k for k, _ in got] == [k for k, _ in want]
    for (_, g), (_, w) in zip(got, want):
        assert g == pytest.approx(w, rel=1e-4)


# ---------------------------------------------------------------- the windows


def test_the_pools_price_after_a_trade_comes_from_its_amounts_without_the_virtual_sol():
    """Constant product with the pool's virtual SOL in it: the event has neither, the amounts and the token reserve
    still give the price after the trade exactly."""
    Q, B = 120 * 10**9 + VIRTUAL, 250_000_000 * 10**6
    b = int(B * 0.01)
    q = math.ceil(Q * b / (B - b))
    lp = q * 20 // 10_000
    assert post_price(True, b, q, lp, B) == pytest.approx(((Q + q + lp) / 1e9) / ((B - b) / 1e6), rel=1e-9)
    q = Q * b // (B + b)
    lp = q * 20 // 10_000
    assert post_price(False, b, q, lp, B) == pytest.approx(((Q - q + lp) / 1e9) / ((B + b) / 1e6), rel=1e-9)
    assert post_price(True, b, 999, 0, B) == 0.0 and post_price(True, B, q, 0, B) == 0.0   # dust; the whole pool
    pool = canonical_pool(str(Keypair().pubkey()))
    assert boost_vault(pool) == buyback_watch.boost_vault(pool)


async def test_a_graduates_windows_from_the_chain_hold_every_trades_price_and_the_agent():
    node, store = Node(), Store(":memory:")
    d, g = D0, int(D0) + 200
    coin = Coin(node, d, g)
    t = trade_for(coin, passes=[d, d + 30], buy_submitted_at=d + 31)
    now = due(d + 31)
    book = book_with(node, store, now, [t])
    assert await book.decision_paths_once(now) == 1
    p = store.decision_path_get(coin.mint)
    assert p["v"] == DECISION_PATH_VERSION and p["src"] == "chain" and p["complete"] is True
    assert p["graduated_at"] == g and p["decided_at"] == d and p["bot_entry_at"] == d + 31
    assert set(p["windows"]) == {"entry", "graduation", "sale"}
    e, gw, sw = (p["windows"][k] for k in ("entry", "graduation", "sale"))
    assert (e["from"], e["to"]) == (round(d - 60, 1), g)                 # on the curve, to the migration
    assert (gw["from"], gw["to"]) == (g + CHAIN_GRAD_WINDOW[0], g + CHAIN_GRAD_WINDOW[1])
    assert (sw["from"], sw["to"]) == (g + CHAIN_SALE_WINDOW[0], g + CHAIN_SALE_WINDOW[1])
    for w in (e, gw, sw):
        path, open_px = coin.expected(w["from"], w["to"])
        assert w["covered"] and w["open"][1] == pytest.approx(open_px, rel=1e-4)
        same_path(w, path)
    agent = [g + 3 + 12 * i for i in range(29)]
    assert gw["agent_buys"] == agent and gw["agent_buys_causal"] == agent[2:] and gw["agent_covered"]
    at39 = dict(gw["path"])[math.floor(g + 39 - d)]                    # the agent's buy (no event) priced in the path
    assert at39 == pytest.approx(coin.standing(g + 39), rel=1e-4) and coin.truth[-1][0] > g + 39
    raw = store.decision_raw_get(coin.mint)["windows"]
    assert set(raw) == {"entry", "hybrid", "sale"} and all(r["covered"] for r in raw.values())
    assert (raw["entry"]["from"], raw["entry"]["to"]) == (round(d + 21, 1), round(d + 91, 1))   # the bot's own buy
    row = raw["sale"]["trades"][0]
    assert len(row) == 11 and row[8] == "pump_amm" and row[10].startswith("sig") and row[0] == row[2] * 10
    assert [r[:2] for r in raw["sale"]["trades"]] == sorted(r[:2] for r in raw["sale"]["trades"])
    assert all(not r[8] == "pump_amm" or r[2] >= g for r in raw["entry"]["trades"])
    assert p["credits"] == 10 * node.gtfa() and node.calls.count("getAccountInfo") == 0   # g came from the book
    assert store.kv_get(KV_KEY)["credits"] == p["credits"] and store.kv_get(KV_KEY)["coins"] == 1
    assert t.features["decision_path"] == DECISION_PATH_VERSION


async def test_a_coin_that_never_graduated_gets_the_entry_and_the_time_stop_from_its_curve():
    node, store = Node(), Store(":memory:")
    coin = Coin(node, D0)
    t = trade_for(coin, graduated=False)
    now = due(D0)
    book = book_with(node, store, now, [t])
    assert await book.decision_paths_once(now) == 1
    p = store.decision_path_get(coin.mint)
    assert p["graduated_at"] is None and set(p["windows"]) == {"entry", "stop"} and p["complete"] is True
    assert node.calls.count("getAccountInfo") == 1                       # the curve isn't complete: no search
    st = p["windows"]["stop"]
    assert (st["from"], st["to"]) == (round(D0 + STOP - 120, 1), round(D0 + STOP + DECISION_STOP_MARGIN_S, 1))
    path, open_px = coin.expected(st["from"], st["to"])
    same_path(st, path)
    assert st["open"][1] == pytest.approx(open_px, rel=1e-4)
    assert set(store.decision_raw_get(coin.mint)["windows"]) == {"entry", "stop"}


async def test_a_graduation_the_book_didnt_keep_is_found_on_the_chain_and_a_late_decision_reads_the_pools_start():
    node, store = Node(), Store(":memory:")
    d, g = D0, int(D0) + 8                                               # a decision 8 s before the migration
    coin = Coin(node, d, g)
    t = trade_for(coin, graduated=False)
    now = due(d)
    book = book_with(node, store, now, [t])
    assert await book.decision_paths_once(now) == 1
    p = store.decision_path_get(coin.mint)
    assert p["graduated_at"] == g and p["complete"] is True             # the real migration, not the later try
    e = p["windows"]["entry"]
    assert e["to"] == round(d + 15, 1)                                   # into the pool: a landing after g has a price
    path, _ = coin.expected(e["from"], e["to"])
    same_path(e, path)
    assert book._grad[coin.mint] == g


# ---------------------------------------------------------------- coverage, retries, pacing


async def test_a_window_past_its_read_cap_or_with_an_unreadable_trade_isnt_covered_and_is_final(monkeypatch):
    monkeypatch.setattr(chain_paths, "WINDOW_CALLS", 1)
    node, store = Node(), Store(":memory:")
    coin = Coin(node, D0, int(D0) + 200, probes=6)                       # the sale window: ~210 transactions
    t = trade_for(coin)
    now = due(D0)
    book = book_with(node, store, now, [t])
    assert await book.decision_paths_once(now) == 1
    p = store.decision_path_get(coin.mint)
    assert p["windows"]["sale"]["covered"] is False and p["windows"]["sale"]["capped"] is True
    assert p["complete"] is False and t.features["decision_path"] == DECISION_PATH_VERSION   # final at once
    assert t.features[f"decision_path_tries_v{DECISION_PATH_VERSION}"] == 1
    monkeypatch.undo()
    # 52 s of probes alone before the sale window: past OPEN_CALLS pages, no trade says what price stood at its start
    node1, store1 = Node(), Store(":memory:")
    coin1 = Coin(node1, D0, int(D0) + 200, probes=6, quiet=(240, CHAIN_SALE_WINDOW[0]))
    t1 = trade_for(coin1)
    book1 = book_with(node1, store1, now, [t1])
    assert await book1.decision_paths_once(now) == 1
    s1 = store1.decision_path_get(coin1.mint)["windows"]["sale"]
    assert s1["open"] is None and s1["covered"] is False and s1["capped"] is True
    assert t1.features["decision_path"] == DECISION_PATH_VERSION          # final: a second read would end the same
    node2, store2 = Node(), Store(":memory:")
    coin2 = Coin(node2, D0, broken_at=D0 + 7200)
    t2 = trade_for(coin2, graduated=False)
    book2 = book_with(node2, store2, now, [t2])
    assert await book2.decision_paths_once(now) == 1
    p2 = store2.decision_path_get(coin2.mint)
    assert p2["windows"]["entry"]["covered"] and not p2["windows"]["stop"]["covered"] and not p2["complete"]
    assert "decision_path" not in t2.features                            # tried again later (an RPC hiccup?)


async def test_an_rpc_failure_is_tried_again_then_kept_as_an_explicit_failed_record():
    node, store = Node(), Store(":memory:")
    coin = Coin(node, D0, int(D0) + 200)
    t = trade_for(coin)
    now = due(D0)
    book = book_with(node, store, now, [t])
    node.fail = 1
    assert await book.decision_paths_once(now) == 0
    assert t.features[f"decision_path_tries_v{DECISION_PATH_VERSION}"] == 1 and "decision_path" not in t.features
    assert await book.decision_paths_once(now + 10) == 0                 # its retry isn't due yet: nothing read
    assert await book.decision_paths_once(now + RETRY_AFTER_S) == 1      # the next try works
    assert store.decision_path_get(coin.mint)["complete"] is True
    node2, store2 = Node(), Store(":memory:")
    coin2 = Coin(node2, D0, int(D0) + 200)
    t2 = trade_for(coin2)
    book2 = book_with(node2, store2, now, [t2])
    node2.fail = 10**6
    at = now
    for _ in range(TAPE_TRIES):
        await book2.decision_paths_once(at)
        at += RETRY_AFTER_S
    p = store2.decision_path_get(coin2.mint)
    assert p["complete"] is False and "429" in p["failed"] and p["src"] == "chain"
    assert t2.features["decision_path"] == DECISION_PATH_VERSION
    assert await book2.decision_paths_once(at) == 0                      # out of tries


async def test_the_reads_wait_while_the_month_is_tight_or_the_days_share_is_spent(monkeypatch):
    node, store = Node(), Store(":memory:")
    coin = Coin(node, D0, int(D0) + 200)
    t = trade_for(coin)
    now = due(D0)
    book = book_with(node, store, now, [t])
    tries = f"decision_path_tries_v{DECISION_PATH_VERSION}"
    monkeypatch.setattr(METER, "tight", True)
    assert await book.decision_paths_once(now) == 0 and node.calls == [] and tries not in t.features
    assert "tight" in store.kv_get(KV_KEY)["paused"]
    monkeypatch.setattr(METER, "tight", False)
    start, _ = cycle_bounds(now, METER.cycle_day)
    store.kv_set(USAGE_KEY, {"start": start, "budget": 1e6, "projected": 0.95e6})   # on course for 95% of it
    assert await book.decision_paths_once(now) == 0 and node.calls == []
    assert "projection" in store.kv_get(KV_KEY)["paused"]
    store.kv_set(USAGE_KEY, {"start": start, "budget": 1e6, "projected": 0.80e6})
    day = store.kv_get(KV_KEY)
    store.kv_set(KV_KEY, {**day, "credits": DAY_CREDITS})               # today's share already spent
    book.path_chain = ChainPaths(node, store, clock=lambda: now)        # a restart reads it back from the journal
    assert await book.decision_paths_once(now) == 0 and node.calls == []
    store.kv_set(KV_KEY, {**day, "credits": 0.0})
    book.path_chain = ChainPaths(node, store, clock=lambda: now)
    assert await book.decision_paths_once(now) == 1 and store.kv_get(KV_KEY)["paused"] is None
    # the day's share comes as the day goes: 500 credits by 00:30 UTC is past it, by noon well inside it
    early = ChainPaths(node, Store(":memory:"))
    early.state(START + 1800)["credits"] = 500.0
    assert "so far" in early.paused(START + 1800) and early.paused(START + 43200) is None


async def test_the_v3_records_that_failed_are_read_again_under_v4_after_the_new_coins():
    node, store = Node(), Store(":memory:")
    old = Coin(node, D0 - 3 * 86400, int(D0 - 3 * 86400) + 200)
    new = Coin(node, D0, int(D0) + 200)
    t_old = trade_for(old, decision_path=3, decision_path_tries_v3=3)    # v3: pump.fun refused all three tries
    store.decision_path_put(old.mint, old.d, {"v": 3, "anchor": "validated_at", "decided_at": old.d, "windows": {},
                                              "passes": [old.d], "complete": False, "failed": "HTTP 403"})
    t_new = trade_for(new)
    now = due(D0)
    book = book_with(node, store, now, [t_old, t_new])
    assert await book.decision_paths_once(now) == 1
    assert store.decision_path_get(new.mint)["complete"] and "decision_path_tries_v4" not in t_old.features
    line = ledger_check.decision_paths(store)[1]
    assert "1 on version 4 (1 from the chain)" in line and "1 older ones read again" in line
    assert "1 coins" in line and f"of {DAY_CREDITS:,} credits" in line
    assert await book.decision_paths_once(now + 60) == 1
    p = store.decision_path_get(old.mint)
    assert p["v"] == DECISION_PATH_VERSION and p["complete"] is True and "failed" not in p
    assert t_old.features["decision_path"] == DECISION_PATH_VERSION and t_old.features["decision_path_tries_v4"] == 1
    assert "2 complete, 0 whose fetch kept failing; 2 on version 4 (2 from the chain)" in ledger_check.decision_paths(
        store)[1]


# ---------------------------------------------------------------- the scorer on paths the chain made


async def test_the_scorer_replays_paths_made_from_the_chain():
    """Three rule passes, each scored at the bot's own decision plus the 7 s latency on the paths the chain source
    wrote: one held at g+30 and sold after the agent's buy, one sold by the hybrid, one whose curve completed before
    the fill."""
    node, store = Node(), Store(":memory:")
    held = Coin(node, D0, int(D0) + 200, hold=True)
    sold = Coin(node, D0 + 2000, int(D0 + 2000) + 300, hold=False)
    late = Coin(node, D0 + 5000, int(D0 + 5000) + 5)
    trades = []
    for c in (held, sold, late):
        ledger_opp(store, c.mint, c.d, g=c.g, with_path=False)
        trades.append(trade_for(c))
    now = due(late.d)
    book = book_with(node, store, now, trades)
    assert await book.decision_paths_once(now, max_n=3) == 3
    assert all(store.decision_path_get(c.mint)["complete"] for c in (held, sold, late))
    res, opps = score(store, contract(), START + 3 * 86400)
    by = {o.mint: t for o in opps for t in res.trades if t.opp == o.id}
    a, b, c = by[held.mint], by[sold.mint], by[late.mint]
    for t, coin in ((a, held), (b, sold)):
        assert t.filled and not t.unresolved and t.entry_at == coin.d + 7.0
        assert t.entry_px == pytest.approx(coin.standing(coin.d + 7.0), rel=1e-4)
        assert t.exit_px == pytest.approx(coin.standing(t.exit_at), rel=1e-4)
    assert "after the agent's buy" in a.reason and held.g + 294 < a.exit_at <= held.g + CHAIN_SALE_WINDOW[1]
    assert b.reason.startswith("hybrid exit") and b.exit_at == sold.g + 32.0
    assert c.reason == "failed: the curve completed before the fill" and not c.unresolved
