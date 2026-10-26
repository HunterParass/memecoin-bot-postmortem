"""Ideas #341, the cost audit (research/cost_audit.py), on synthetic fixtures only: a fake pump.fun API serving trade
records and a fake RPC serving transactions in the shapes the repo's decoders read (TradeEvents and PumpSwap SellEvents
as "Program data" logs, token balances, lamport balances). No real coin's data, no network."""

import asyncio
import base64
import hashlib
import importlib.util
import json
import math
import struct
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

import pytest
from solders.pubkey import Pubkey

from memebot.config import Config
from memebot.constants import PUMP_PROGRAM
from memebot.data.pool_price import bonding_curve_address, canonical_pool
from memebot.data.pumpfun import PumpSwapApi
from memebot.execution.sandwich import Trade
from memebot.portfolio.store import Store
from memebot.risk.costs import CostModel
from memebot.strategy.boost import SideCosts

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("cost_audit", ROOT / "research" / "cost_audit.py")
ca = importlib.util.module_from_spec(spec)
sys.modules.setdefault("cost_audit", ca)        # its dataclasses look their module up while it loads
spec.loader.exec_module(ca)

FREEZE = datetime(2026, 11, 1, 12, 0, tzinfo=timezone.utc).timestamp()
START = datetime(2026, 11, 2, tzinfo=timezone.utc).timestamp()
K, GRAD = ca.ms.CURVE_K, ca.GRAD_PRICE_SOL
TRADE_EVENT = hashlib.sha256(b"event:TradeEvent").digest()[:8]
RENT = 2_039_280
TIP = next(iter(ca.JITO_TIPS))
SALT = "test-salt"


def rank_of(sig: str, salt: str = SALT) -> str:
    return hashlib.sha256((salt + sig).encode()).hexdigest()


def sig_ranked(others, below: bool, prefix: str = "chosen") -> str:
    """A signature the salted draw puts before (below=True) or after every one of `others`."""
    lo, hi = min(rank_of(x) for x in others), max(rank_of(x) for x in others)
    return next(f"{prefix}{k}" for k in range(100_000)
                if (rank_of(f"{prefix}{k}") < lo if below else rank_of(f"{prefix}{k}") > hi))


@pytest.fixture(autouse=True)
def _fast(monkeypatch):
    monkeypatch.setattr(ca, "DRAWS", 60)
    monkeypatch.setattr(ca, "FREEZE", FREEZE)
    monkeypatch.setattr(ca, "SALT", SALT)
    # another test's .env can leave a key behind, which would turn the config's RPC into a private one
    monkeypatch.delenv("HELIUS_API_KEY", raising=False)

    def no_network(*_):
        raise AssertionError("a test reached for the real pump.fun API or RPC")
    monkeypatch.setattr(ca, "make_clients", no_network)


def pk(name: str) -> str:
    return str(Pubkey.from_bytes(hashlib.sha256(name.encode()).digest()))


def pkb(s: str) -> bytes:
    return bytes(Pubkey.from_string(s))


NAMES: dict[str, str] = {}


def W(name: str) -> str:
    """A test wallet's address (events carry the trader as 32 bytes), remembered by its name."""
    addr = pk("wallet-" + name)
    NAMES[addr] = name
    return addr


def iso(t: float) -> str:
    return datetime.fromtimestamp(t, tz=timezone.utc).isoformat().replace("+00:00", "Z")


def v_at(frac: float) -> float:
    return math.sqrt(frac * GRAD * K)


def trade_event(mint, user, sol, tokens, is_buy, v_sol, v_tok, fee, cfee, fee_bps=95, creator_bps=30) -> bytes:
    """pump.fun's TradeEvent, laid out as research/cost_audit_study.py and cost_audit.py read it."""
    b = bytearray(TRADE_EVENT) + pkb(mint) + struct.pack("<QQ", sol, tokens) + bytes([int(is_buy)]) + pkb(user)
    b += struct.pack("<q", 0) + struct.pack("<QQQQ", v_sol, v_tok, 0, 0) + bytes(32)
    b += struct.pack("<QQ", fee_bps, fee) + bytes(32) + struct.pack("<QQ", creator_bps, cfee) + bytes([1])
    b += struct.pack("<QQQq", 0, 0, 0, 0)
    name = b"buy" if is_buy else b"sell"
    b += struct.pack("<I", len(name)) + name + bytes([0]) + struct.pack("<QQ", 0, 0)
    return bytes(b)


def amm_sell_event(pool, user, base_in, pool_base, pool_quote, gross, lp, prot, cr, user_out, virtual,
                   supply=10 ** 15) -> bytes:
    """PumpSwap's SellEvent (pump_amm IDL), laid out as margin_study.decode_amm_event and cost_audit.py read it."""
    b = bytearray(ca.ms.SELL_EVENT) + struct.pack("<q", 0)
    b += struct.pack("<7Q", base_in, 0, 0, 0, pool_base, pool_quote, gross)
    b += struct.pack("<6Q", 2, lp, 93, prot, gross - lp, user_out)
    b += pkb(pool) + pkb(user) + bytes(32 * 5)
    b += struct.pack("<6Q", 30, cr, 0, 0, 5000, 0)
    b += int(virtual).to_bytes(16, "little", signed=True) + bytes([0]) + struct.pack("<Q", supply)
    return bytes(b)


def curve_account(kind: str = "boost") -> dict:
    quote = pkb(pk("USDC-like")) if kind == "non-SOL" else bytes(32)
    raw = bytes(8) + struct.pack("<5Q", 0, 0, 0, 0, 10 ** 15) + bytes([1]) + bytes(32) + \
        bytes([1 if kind == "Mayhem" else 0, 0]) + quote + struct.pack("<Q", 0)
    return {"owner": PUMP_PROGRAM, "data": [base64.b64encode(raw).decode(), "base64"]}


def fee_config_account(tiers) -> dict:
    raw = ca.FEE_CONFIG_DISC + bytes([1]) + bytes(32) + struct.pack("<3Q", 0, 95, 30) + struct.pack("<I", len(tiers))
    for thr, lp, prot, cr in tiers:
        raw += struct.pack("<QQ", thr & (2 ** 64 - 1), thr >> 64) + struct.pack("<3Q", lp, prot, cr)
    return {"owner": ca.PFEE_PROGRAM, "data": [base64.b64encode(raw).decode(), "base64"]}


class FakeRpc:
    def __init__(self):
        self.txs, self.sigs, self.accounts, self.calls = {}, defaultdict(list), {}, Counter()

    def add(self, sig, slot, t, tx, addresses, err=None):
        if tx is not None:
            self.txs[sig] = tx
        for a in addresses:
            self.sigs[a].append({"signature": sig, "slot": slot, "blockTime": int(t), "err": err})

    async def call(self, method, params):
        self.calls[method] += 1
        if method == "getTransaction":
            return self.txs.get(params[0])
        if method == "getSignaturesForAddress":
            rows = list(reversed(self.sigs.get(params[0], [])))
            before = (params[1] or {}).get("before")
            if before:
                rows = rows[[r["signature"] for r in rows].index(before) + 1:]
            return rows[:(params[1] or {}).get("limit", 1000)]
        if method == "getMultipleAccounts":
            return {"value": [self.accounts.get(a) for a in params[0]]}
        if method == "getBlockTime":
            return None
        raise AssertionError(method)


class FakeApi(PumpSwapApi):
    """pump.fun's swap-api: /v2/coins/{mint}/trades pages (newest first, 100 a page) and the pool's time."""

    def __init__(self, world):
        super().__init__()
        self.world, self.gets = world, 0

    async def get(self, path, **kw):
        self.gets += 1
        params = kw.get("params") or {}
        if path == "/v1/pools/pump-pool":
            g = self.world.grads.get(params["base"])
            return {"address": "pool", "timestamp": iso(g)} if g else None
        mint = path.split("/")[3]
        rows = sorted(self.world.rows[mint], key=lambda r: (r["timestamp"], r["slotIndexId"]), reverse=True)
        cur = params["cursor"]
        if cur.startswith("9999"):
            cut = int(cur.split("-")[1])
            i = next((n for n, r in enumerate(rows) if datetime.fromisoformat(
                r["timestamp"].replace("Z", "+00:00")).timestamp() * 1000 < cut), len(rows))
        else:
            i = int(cur.split("-")[1])
        more = i + 100 < len(rows)
        return {"trades": rows[i:i + 100],
                "pagination": {"hasMore": more, "nextCursor": f"i-{i + 100}" if more else None}}


class World:
    """Coins, wallets, their trade records and their transactions, consistent with each other."""

    def __init__(self):
        self.rows, self.grads, self.rpc = defaultdict(list), {}, FakeRpc()
        self.slot, self.n = 1_000_000, 0
        self.held, self.has_ata = defaultdict(int), set()
        self.journal = []

    def coin(self, name, created, g=None, kind="boost"):
        mint = pk("mint-" + name)
        self.rpc.accounts[bonding_curve_address(mint)] = curve_account(kind)
        if g:
            self.grads[mint] = g
            self.journal.append(("graduates", mint, g, {}))
        self.journal.append(("shadow_trades", mint, created + 60, {"created_at": created, "graduated_at": g}))
        return mint

    def ata(self, wallet, mint):
        return pk(f"ata-{wallet}-{mint}")

    def _next(self):
        self.n += 1
        self.slot += 3
        return f"sig{self.n:05d}", self.slot

    def _row(self, mint, t, wallet, is_buy, sol, tokens, slot, idx, sig):
        self.rows[mint].append({"timestamp": iso(t), "userAddress": wallet, "type": "buy" if is_buy else "sell",
                                "amountSol": sol, "baseAmount": tokens, "priceSol": sol / tokens if tokens else 0,
                                "slotIndexId": f"{slot:012d}{idx:010d}", "tx": sig})

    def _tx(self, sig, slot, t, wallet, mint, d_wallet, d_tok, events, extras, network=105_000, err=None):
        ata = self.ata(wallet, mint)
        new = (wallet, mint) not in self.has_ata
        keys = [wallet, ata] + [k for k, _, _ in extras]
        w0 = 10 * 10 ** 9
        pre = [w0, 0 if new else RENT] + [a for _, a, _ in extras]
        post = [w0 + d_wallet - network - (RENT if new and err is None else 0), RENT] + [b for _, _, b in extras]
        if new and err is not None:
            post[1] = 0
        held = self.held[(wallet, mint)]
        pre_tok = [] if new else [{"accountIndex": 1, "mint": mint, "owner": wallet,
                                   "uiTokenAmount": {"amount": str(held), "decimals": 6}}]
        after = held + (d_tok if err is None else 0)
        post_tok = [] if new and err is not None else [{"accountIndex": 1, "mint": mint, "owner": wallet,
                                                        "uiTokenAmount": {"amount": str(after), "decimals": 6}}]
        if err is None:
            self.held[(wallet, mint)] = after
            self.has_ata.add((wallet, mint))
        return {"slot": slot, "blockTime": int(t),
                "transaction": {"signatures": [sig], "message": {"accountKeys": keys, "instructions": [],
                                                                  "header": {"numRequiredSignatures": 1}}},
                "meta": {"err": err, "fee": network, "preBalances": pre, "postBalances": post,
                         "preTokenBalances": pre_tok, "postTokenBalances": post_tok, "innerInstructions": [],
                         "logMessages": ["Program data: " + base64.b64encode(e).decode() for e in events],
                         "loadedAddresses": {"writable": [], "readonly": []}}}

    def buy(self, mint, wallet, t, sol, frac=0.9, v=None, record=True, onchain=True, router=0, tip=0, new_pda=0,
            idx=0, network=105_000, sig=None):
        wallet = W(wallet)
        s = int(round(sol * 1e9))
        v = v if v is not None else v_at(frac)
        vt = K / v
        tok = int((vt - K / (v + s / 1e9)) * 1e6)
        auto, slot = self._next()
        sig = sig or auto
        if record:
            self._row(mint, t, wallet, True, s / 1e9, tok / 1e6, slot, idx, sig)
        if onchain:
            fee, cfee = math.ceil(s * 95 / 1e4), math.ceil(s * 30 / 1e4)
            ev = trade_event(mint, wallet, s, tok, True, int(round((v + s / 1e9) * 1e9)),
                             int(round((vt - tok / 1e6) * 1e6)), fee, cfee)
            extras = [(pk("curve-" + mint), 10 ** 9, 10 ** 9 + s), (pk("feerecip"), 10 ** 9, 10 ** 9 + fee),
                      (pk("vault-" + mint), 10 ** 9, 10 ** 9 + cfee)]
            if router:
                extras.append((pk("router"), 10 ** 9, 10 ** 9 + router))
            if tip:
                extras.append((TIP, 10 ** 9, 10 ** 9 + tip))
            if new_pda:
                extras.append((pk(f"pda-{wallet}"), 0, new_pda))
            tx = self._tx(sig, slot, t, wallet, mint, -(s + fee + cfee) - router - tip - new_pda, tok, [ev], extras,
                          network)
            self.rpc.add(sig, slot, t, tx, [self.ata(wallet, mint)])
        return sig, tok, v + s / 1e9

    def sell_curve(self, mint, wallet, t, tok, frac=0.9, network=105_000, record=True):
        wallet = W(wallet)
        v = v_at(frac)
        vt = K / v
        s = int((v - K / (vt + tok / 1e6)) * 1e9)
        fee, cfee = math.ceil(s * 95 / 1e4), math.ceil(s * 30 / 1e4)
        sig, slot = self._next()
        if record:
            self._row(mint, t, wallet, False, s / 1e9, tok / 1e6, slot, 0, sig)
        ev = trade_event(mint, wallet, s, tok, False, round((v - s / 1e9) * 1e9), round((vt + tok / 1e6) * 1e6),
                         fee, cfee)
        tx = self._tx(sig, slot, t, wallet, mint, s - fee - cfee, -tok, [ev],
                      [(pk("curve-" + mint), 10 ** 12, 10 ** 12 - s)], network)
        self.rpc.add(sig, slot, t, tx, [self.ata(wallet, mint)])
        return sig

    def sell_pool(self, mint, wallet, t, tok, x=100.0, y=300e6, virtual=17.585, network=105_000, record=True,
                  onchain=True):
        wallet = W(wallet)
        dy = tok / 1e6
        gross = int(x * dy / (y + dy) * 1e9)
        lp, prot, cr = math.ceil(gross * 2 / 1e4), math.ceil(gross * 93 / 1e4), math.ceil(gross * 30 / 1e4)
        out = gross - lp - prot - cr
        sig, slot = self._next()
        if record:
            self._row(mint, t, wallet, False, out / 1e9, dy, slot, 0, sig)
        ev = amm_sell_event(canonical_pool(mint), wallet, tok, int(y * 1e6), int((x - virtual) * 1e9), gross, lp, prot,
                            cr, out, int(virtual * 1e9))
        tx = self._tx(sig, slot, t, wallet, mint, out, -tok, [ev], [(pk("vault-q-" + mint), 10 ** 12, 10 ** 12 - out)],
                      network)
        self.rpc.add(sig, slot, t, tx if onchain else None, [self.ata(wallet, mint)])
        return sig

    def transfer_out(self, mint, wallet, t, tok, network=5_000):
        wallet = W(wallet)
        sig, slot = self._next()
        tx = self._tx(sig, slot, t, wallet, mint, 0, -tok, [], [(pk("friend-ata"), RENT, RENT)], network)
        self.rpc.add(sig, slot, t, tx, [self.ata(wallet, mint)])
        return sig

    def failed(self, mint, wallet, t, network=105_000):
        wallet = W(wallet)
        sig, slot = self._next()
        err = {"InstructionError": [3, {"Custom": 6002}]}
        tx = self._tx(sig, slot, t, wallet, mint, 0, 0, [], [], network, err=err)
        self.rpc.add(sig, slot, t, tx, [self.ata(wallet, mint)], err=tx["meta"]["err"])
        return sig

    def journal_db(self, path: Path) -> str:
        db = str(path / "memebot.db")
        store = Store(db)
        for table, mint, ts, data in self.journal:
            if table == "graduates":
                store.conn.execute("INSERT OR IGNORE INTO graduates(mint, ts, done, data) VALUES (?,?,0,?)",
                                   (mint, ts, json.dumps(data)))
            else:
                store.conn.execute("INSERT OR REPLACE INTO shadow_trades(mint, ts, data) VALUES (?,?,?)",
                                   (mint, ts, json.dumps(data)))
        store.conn.commit()
        store.conn.close()
        return db

    def source(self, cache=None):
        return ca.Source(FakeApi(self), self.rpc, ca.Cache(cache))


def run_days(world, day_starts, mints, start=START):
    """gather() on coins taken straight from the world (their span: creation to graduation)."""
    coins = {}
    for table, mint, ts, data in world.journal:
        if table == "shadow_trades" and mint in mints:
            hi = (data["graduated_at"] + 1) if data.get("graduated_at") else data["created_at"] + ca.LINGER_S
            coins[mint] = ca.Coin(mint, max(start, data["created_at"]), hi, start + 14 * 86400)
    return asyncio.run(ca.gather(world.source(), coins, day_starts, SALT))


def by_wallet(rows):
    return {NAMES[r["wallet"]]: r for r in rows}


# ---------------------------------------------------------------------------------------------- the frozen pieces

def test_the_window_needs_freeze_and_starts_at_the_next_midnight():
    with pytest.raises(ca.NotFrozen, match="set it to the freeze commit's UTC time"):
        ca.window(None)
    start, end, deadline = ca.window(FREEZE)
    assert start == START and end == START + 14 * 86400 and deadline == end + 3 * 3600
    assert ca.window(START)[0] == START + 86400                 # a freeze at midnight waits for the next one


def test_the_size_bands_and_the_curve_range():
    assert ca.band_of(49_999_999) is None and ca.band_of(50_000_000) == "0.050-0.075"
    assert ca.band_of(74_999_999) == "0.050-0.075" and ca.band_of(75_000_000) == "0.075-0.100"
    assert ca.band_of(100_000_000) == "0.075-0.100" and ca.band_of(100_000_001) is None

    def trade(frac, sol=0.06, ts=START + 10):
        v = v_at(frac)
        return Trade(1, 0, "W", True, sol, K / v - K / (v + sol), "tx", ts)
    for frac, ok in ((0.84, False), (0.851, True), (0.965, True), (0.975, False)):
        assert (ca.candidate("M", trade(frac), None) is not None) == ok, frac
    assert abs(ca.candidate("M", trade(0.9), None).frac - 0.9) < 1e-6
    assert ca.candidate("M", trade(0.9, ts=START + 100), g=START + 50) is None    # a pool trade after graduation
    assert ca.candidate("M", Trade(1, 0, "W", False, 0.06, 1e5, "tx", START), None) is None


def cand(i, ts, wallet=None, mint="M", band="0.050-0.075", day=None, tx=None):
    return ca.Cand(mint, wallet or f"W{i}", ts, i, 0, tx or f"t{i}", 60_000_000, 1.0, 0.9, band, day or ca.day_of(ts))


def test_band_caps_take_15_a_day_in_the_salted_order_and_a_short_band_stays_short():
    day1 = [cand(i, START + 100 * (20 - i)) for i in range(20)]                 # listed latest first
    short = [cand(100 + i, START + 50 + i, band="0.075-0.100") for i in range(3)]
    day2 = [cand(200 + i, START + 86400 + i) for i in range(16)]
    got = ca.sample(day1 + short + day2, SALT)
    a1 = [c for c in got if c.day == ca.day_of(START) and c.band == "0.050-0.075"]
    assert len(a1) == 15 and {c.tx for c in a1} == {c.tx for c in sorted(day1, key=lambda c: rank_of(c.tx))[:15]}
    assert len([c for c in got if c.band == "0.075-0.100"]) == 3
    assert len([c for c in got if c.day == ca.day_of(START + 86400)]) == 15
    assert [c.ts for c in got] == sorted(c.ts for c in got)                    # handed back in time order


def test_the_draw_spreads_over_the_day_and_is_fixed_by_the_salt():
    cands = [cand(i, START + 360 * i) for i in range(240)]                     # one every 6 minutes, all day
    got = ca.sample(cands, "salt-a")
    assert len(got) == 15 and got == ca.sample(list(reversed(cands)), "salt-a")   # the same draw, any input order
    want = sorted(cands, key=lambda c: rank_of(c.tx, "salt-a"))[:15]
    assert {c.tx for c in got} == {c.tx for c in want}                          # sha256(SALT + signature)
    assert len({ca.hour_block(c.ts) for c in got}) >= 3                          # not the first hour of the day
    assert max(c.ts for c in got) - min(c.ts for c in got) > 12 * 3600
    assert {c.tx for c in got} != {c.tx for c in ca.sample(cands, "salt-b")}   # another salt, another draw
    with pytest.raises(ca.NotFrozen, match="SALT is None"):
        ca.salt_of(None)


def test_one_buy_per_wallet_and_mint_its_first_even_when_the_draw_skips_it():
    early = [cand(i, START + i) for i in range(15)]
    late = cand(50, START + 3600, wallet="LATE", tx=sig_ranked([c.tx for c in early], below=False))
    again = cand(51, START + 86400 + 5, wallet="LATE")                          # LATE's next one, on day 2
    other_mint = cand(52, START + 86400 + 6, wallet="LATE", mint="M2")
    twice = [cand(60, START + 86400 + 7, wallet="TWICE"), cand(61, START + 86400 + 8, wallet="TWICE")]
    got = {(c.wallet, c.mint, c.tx) for c in ca.sample(early + [late, again, other_mint] + twice, SALT)}
    assert ("LATE", "M", late.tx) not in got                                    # 16th of 16 in the draw
    assert ("LATE", "M", "t51") not in got                                      # never sampled later
    assert ("LATE", "M2", "t52") in got                                         # another coin is another pair
    assert ("TWICE", "M", "t60") in got and ("TWICE", "M", "t61") not in got


def test_the_book_split_adds_up_to_sidecosts():
    cfg = Config()
    cm = CostModel(cfg.execution)
    for size in (0.05, 0.0625, 0.1):
        for realistic in (False, True):
            got = ca.book_total(ca.book_parts(cfg.execution, size, cfg.strategies.boost.priority_fee_sol, realistic))
            want = SideCosts.realistic(cm, size) if realistic else \
                SideCosts.from_model(cm, size, 150.0, cfg.strategies.boost.priority_fee_sol)
            for f in ("buy_pct", "sell_amm_pct", "sell_curve_pct", "fixed_pct"):
                assert abs(getattr(got, f) - getattr(want, f)) < 1e-9, (size, realistic, f)


def test_sale_windows_in_their_order():
    g, buy = 10_000.0, 10_000.0 - 6_850.0         # the time stop's window [g+290, g+470) overlaps the agent's
    assert ca.window_of(g + 19.9, g, buy) == "other" and ca.window_of(g + 20, g, buy) == "hybrid"
    assert ca.window_of(g + 60, g, buy) == "other"
    assert ca.window_of(g + 300, g, buy) == "agent"                              # in both: the agent's comes first
    assert ca.window_of(g + 370, g, buy) == "time stop"
    assert ca.window_of(buy + 7_200, None, buy) == "time stop"                   # never graduated: no g windows
    assert ca.window_of(g + 30, None, buy) == "other"


def test_the_fee_configuration_decodes_and_fails_closed():
    tiers = [(0, 0, 95, 30), (420 * 10 ** 9 * 10 ** 9 // 10 ** 9, 20, 5, 95)]
    raw = base64.b64decode(fee_config_account(tiers)["data"][0])
    cfg = ca.decode_fee_config(raw)
    assert cfg["tiers"][0] == (0, 0, 95, 30) and ca.tier_bps(cfg, 1e9) == 125 and ca.tier_bps(cfg, 500e9) == 120
    assert ca.decode_fee_config(b"\x00" * 8 + raw[8:]) is None                    # not a FeeConfig
    bad = bytearray(raw)
    struct.pack_into("<Q", bad, 69 + 16 + 8, 20_000)                              # 200% isn't a fee
    assert ca.decode_fee_config(bytes(bad)) is None
    assert ca.tier_bps(None, 1e9) is None


# ---------------------------------------------------------------------------------------------- one day, measured

def test_prior_holdings_go_first_and_each_sale_transaction_pays_its_fee_in_full():
    w = World()
    g = START + 3_000
    m = w.coin("fifo", START + 60, g=g)
    w.buy(m, "ALICE", START + 300, 0.04, record=False)           # under the bands: not a candidate
    prior = w.held[(W("ALICE"), m)]
    _, tok, _ = w.buy(m, "ALICE", START + 600, 0.06)
    first = int(prior + 0.3 * tok)                                               # the prior lot, then 30% of ours
    w.sell_pool(m, "ALICE", g + 30, first)
    w.sell_pool(m, "ALICE", g + 300, tok - (first - prior))                      # the rest of ours
    w.sell_pool(m, "ALICE", g + 400, 1_000)                                      # nothing of ours left: not followed
    (r,) = run_days(w, [START], {m})[0]
    assert r["status"] == "ok" and r["prior"] == prior and r["bought"] == tok
    assert [x["window"] for x in r["legs"]] == ["hybrid", "agent"]
    share = r["legs"][0]["share"]
    assert abs(share - (first - prior) / first) < 1e-9                          # per token sold
    assert sum(x["tokens"] for x in r["legs"]) == tok and r["sold"] == tok and r["matched"] == 1.0
    assert r["sale_tx"]["network"] == 2 * 105_000                                # two sales, each fee in full
    assert r["unmatched"] == 0 and r["transferred"] == 0
    fee_pct = 100 * sum(x["fee"] for x in r["legs"]) / sum(x["value"] for x in r["legs"])
    assert 1.2 < fee_pct < 1.3                                                   # 1.25% of the gross, of the value
    assert [x["docs_check"] for x in r["legs"]] == ["match", "match"]            # under 420 SOL: the 1.25% tier
    assert all(x["record_err"] < 1e-9 for x in r["legs"])                        # the records agree with the chain


def test_window_precedence_and_no_token_counted_twice():
    w = World()
    g = START + 8_000
    m = w.coin("win", START + 60, g=g)
    buy_t = g - 6_850
    _, tok, _ = w.buy(m, "BOB", buy_t, 0.08)
    q = tok // 4
    for dt in (30, 65, 300, 400):                                               # hybrid, other, agent, time stop
        w.sell_pool(m, "BOB", g + dt, q if dt != 400 else tok - 3 * q)
    rows, _, _, _ = run_days(w, [START], {m})
    (r,) = rows
    assert [x["window"] for x in r["legs"]] == ["hybrid", "other", "agent", "time stop"]
    assert sum(x["tokens"] for x in r["legs"]) == tok
    per = ca.pts_row(r, ca.book_parts(Config().execution, r["stake"], 0.0001))
    assert per["rt_extra"] is not None and per["audit"]["sale network"] == pytest.approx(
        100 * 4 * 105_000 / 1e9 / r["stake"])


def test_unmatched_and_partly_sold_buys_keep_their_buy_side_and_the_follow_up_ends_at_3_hours():
    w = World()
    m = w.coin("unsold", START + 60)                                             # never graduates
    _, tok_a, _ = w.buy(m, "HOLDER", START + 600, 0.06)
    _, tok_b, _ = w.buy(m, "HALF", START + 700, 0.06)
    w.sell_curve(m, "HALF", START + 900, tok_b // 2)
    _, tok_c, _ = w.buy(m, "LATE", START + 800, 0.06)
    w.sell_curve(m, "LATE", START + 800 + 3 * 3600 + 1, tok_c)                   # a second past the follow-up
    _, tok_d, _ = w.buy(m, "EDGE", START + 850, 0.06)
    w.sell_curve(m, "EDGE", START + 850 + 7_200, tok_d)                          # the 2 h stop, a curve sale
    rows = by_wallet(run_days(w, [START], {m})[0])
    assert rows["HOLDER"]["unmatched"] == tok_a and rows["HOLDER"]["matched"] == 0 and not rows["HOLDER"]["legs"]
    assert rows["HALF"]["matched"] == pytest.approx(0.5, abs=1e-6) and rows["HALF"]["unmatched"] == tok_b - tok_b // 2
    assert rows["LATE"]["unmatched"] == tok_c and not rows["LATE"]["legs"]
    assert rows["EDGE"]["legs"][0]["window"] == "time stop" and rows["EDGE"]["legs"][0]["venue"] == "curve"
    book = ca.book_parts(Config().execution, 0.06, 0.0001)
    held = ca.pts_row(rows["HOLDER"], book)
    assert held["buy_extra"] is not None and held["rt_extra"] is None            # its buy side counts, no round trip
    assert ca.pts_row(rows["HALF"], book)["rt_extra"] is None
    assert ca.pts_row(rows["EDGE"], book)["rt_extra"] is not None


def test_transfers_out_consume_like_sales_but_are_never_sold():
    w = World()
    m = w.coin("gift", START + 60)
    _, tok, _ = w.buy(m, "GIVER", START + 600, 0.07)
    w.transfer_out(m, "GIVER", START + 700, tok // 4)
    w.sell_curve(m, "GIVER", START + 800, tok - tok // 4)
    (r,) = run_days(w, [START], {m})[0]
    assert r["transferred"] == tok // 4 and r["sold"] == tok - tok // 4 and r["unmatched"] == 0
    assert r["sale_tx"]["network"] == 5_000 + 105_000                            # the transfer moved our tokens too
    assert ca.pts_row(r, ca.book_parts(Config().execution, r["stake"], 0.0001))["rt_extra"] is None


def test_an_unreadable_buy_keeps_its_place_and_an_unreadable_sale_stops_the_follow_up():
    w = World()
    m = w.coin("gaps", START + 60)
    sigs = {f"W{i:02d}": w.buy(m, f"W{i:02d}", START + 200 + i, 0.06)[0] for i in range(15)}
    w.buy(m, "GHOST", START + 100, 0.06, onchain=False,                          # the record exists, the tx doesn't
          sig=sig_ranked(sigs.values(), below=True))                             # ...and the draw takes it first
    left_out = max(sigs, key=lambda n: rank_of(sigs[n]))
    _, tok, _ = w.buy(m, "STOP", START + 300, 0.08)
    w.sell_curve(m, "STOP", START + 400, tok // 3)
    w.sell_pool(m, "STOP", START + 500, tok // 3, onchain=False)                 # listed, but never readable
    w.sell_curve(m, "STOP", START + 600, tok - 2 * (tok // 3))
    rows = run_days(w, [START], {m})[0]
    band_a = [r for r in rows if r["band"] == "0.050-0.075"]
    assert len(band_a) == 15 and left_out not in {NAMES[r["wallet"]] for r in band_a}   # not replaced by the 16th
    ghost = by_wallet(rows)["GHOST"]
    assert ghost["status"] == "unreadable" and ghost["why"] == "transaction not found or incomplete"
    stop = by_wallet(rows)["STOP"]
    assert stop["sold"] == tok // 3 and stop["unresolved"] == tok - tok // 3 and stop["unmatched"] == 0
    assert stop["notes"]["a followed transaction couldn't be read"] == 1


def test_the_reconciliation_finds_router_fees_tips_rent_and_failed_attempts():
    w = World()
    m = w.coin("costs", START + 60)
    w.failed(m, "RICH", START + 590)                                             # 10 s before: the buy's
    w.failed(m, "RICH", START + 500)                                             # 100 s before: not counted
    _, tok, _ = w.buy(m, "RICH", START + 600, 0.09, router=900_000, tip=200_000, new_pda=1_500_000)
    w.failed(m, "RICH", START + 650)                                             # a failed sale attempt
    w.sell_curve(m, "RICH", START + 700, tok)
    w.failed(m, "RICH", START + 800)                                             # after its tokens were gone
    (r,) = run_days(w, [START], {m})[0]
    assert r["buy"]["router"] == pytest.approx(0.0009) and r["buy"]["rent"] == pytest.approx(0.0015)
    assert r["buy"]["network"] == pytest.approx((105_000 + 200_000) / 1e9)        # the fee and the tip
    assert r["failed_buy"] == 105_000 and r["failed_sale"] == 105_000
    assert r["deposits"] == pytest.approx(RENT / 1e9) and r["inflow"] == 0       # refundable rent: not a cost
    assert r["buy"]["fee"] == pytest.approx(0.09 * 0.0125, rel=1e-4)
    assert r["buy"]["impact"] > 0 and r["buy"]["drift"] == 0                      # alone in its second
    assert abs(r["recon"]) < 1e-6 and abs(r["record_v_err"]) < 1e-6 and r["docs_check"] == "match"
    per = ca.pts_row(r, ca.book_parts(Config().execution, r["stake"], 0.0001))
    assert per["audit"]["buy failed"] == pytest.approx(100 * 105_000 / 1e9 / r["stake"])


def test_the_price_move_is_measured_from_the_end_of_the_previous_second():
    w = World()
    m = w.coin("move", START + 60)
    t = START + 1_000
    _, _, v1 = w.buy(m, "FRONT", t, 0.5, frac=0.9, idx=0)                         # someone else, same second, first
    _, tok, _ = w.buy(m, "AFTER", t, 0.06, v=v1, idx=10_000)
    (r,) = [x for x in run_days(w, [START], {m})[0] if x["wallet"] == W("AFTER")]
    v0 = v_at(0.9)
    p_ref, p_m = v0 * v0 / K, v1 * v1 / K
    assert r["buy"]["drift"] == pytest.approx(tok / 1e6 * (p_m - p_ref), rel=1e-4)
    assert r["buy"]["drift"] > 0


def test_mayhem_and_other_quotes_are_never_sampled_and_fees_are_checked_against_the_tiers():
    w = World()
    good = w.coin("good", START + 60)
    bad = w.coin("mayhem", START + 60, kind="Mayhem")
    usd = w.coin("usd", START + 60, kind="non-SOL")
    for m in (good, bad, usd):
        w.buy(m, "SAME", START + 600, 0.06)
    addrs = ca.fee_config_addresses()
    w.rpc.accounts[addrs["curve"]] = fee_config_account([(0, 0, 95, 30)])
    rows, _, kinds, _ = run_days(w, [START], {good, bad, usd})
    assert [r["mint"] for r in rows] == [good] and rows[0]["fee_check"] == "match"
    assert kinds == Counter({"boost": 1, "Mayhem": 1, "not quoted in SOL": 1})
    w.rpc.accounts[addrs["curve"]] = fee_config_account([(0, 0, 80, 20)])
    assert run_days(w, [START], {good})[0][0]["fee_check"] == "tier"


def test_trade_pages_that_cannot_be_read_are_incomplete():
    w = World()
    m = w.coin("broken", START + 60)
    w.buy(m, "X", START + 600, 0.06)
    w.rows[m].append({"timestamp": iso(START + 700), "userAddress": "Y", "type": "buy", "amountSol": 1,
                      "baseAmount": 1, "slotIndexId": "x", "tx": "z"})            # its place can't be read
    rows, ok = asyncio.run(w.source().trades(m, START, START + 3600))
    assert not ok and len(rows) == 1


# ---------------------------------------------------------------------------------------------- the verdict

def fake_row(i, day, stake=0.06, extra=0.0):
    ts = datetime.strptime(day, "%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp() + (i % 24) * 3600 + 60
    return {"mint": f"M{i % 7}", "wallet": f"W{i % 11}", "day": day, "band": "0.050-0.075", "status": "ok", "ts": ts,
            "stake": stake, "buy": {"fee": stake * 0.0123, "impact": stake * 0.0005, "drift": stake * extra / 100,
                                    "router": 0.0, "network": 0.000105, "rent": 0.0},
            "failed_buy": 0, "failed_sale": 0, "sale_tx": {"router": 0, "network": 105_000, "rent": 0},
            "legs": [{"t": 0, "window": "agent", "venue": "pool", "share": 1.0, "tokens": 100, "value": stake,
                      "fee": stake * 0.0125, "impact": stake * 0.0004, "drift": 0.0, "recon": 0.0,
                      "fee_check": "match"}],
            "bought": 100, "sold": 100, "transferred": 0, "unresolved": 0, "unmatched": 0, "matched": 1.0,
            "inflow": 0.0, "deposits": 0.0, "refunds": 0.0, "notes": Counter(), "fee_check": "match",
            "recon": 0.0, "record_v_err": 0.0, "chain_frac": 0.9}


def test_too_few_under_100_buys_or_under_7_days():
    days = [ca.day_of(START + i * 86400) for i in range(14)]
    exe = Config().execution
    v, _, rec = ca.audit([fake_row(i, days[i % 7]) for i in range(99)], exe, 0.0001, days, {})
    assert v.startswith("TOO FEW: 99 buys on 7 days") and rec["verdict"] == v
    v, _, _ = ca.audit([fake_row(i, days[i % 6]) for i in range(120)], exe, 0.0001, days, {})
    assert v.startswith("TOO FEW: 120 buys on 6 days")
    unread = [dict(fake_row(i, days[i % 7]), status="unreadable") for i in range(5)]
    v, _, _ = ca.audit([fake_row(i, days[i % 7]) for i in range(98)] + unread, exe, 0.0001, days, {})
    assert v.startswith("TOO FEW: 98 buys")                                     # unreadable ones don't count
    v, lines, rec = ca.audit([fake_row(i, days[i % 7]) for i in range(100)], exe, 0.0001, days, {})
    assert v.startswith("AUDITED: the book's costs hold") and rec["decoded"] == 100
    v, lines, rec = ca.audit([fake_row(i, days[i % 7], extra=1.5) for i in range(100)], exe, 0.0001, days, {})
    assert "buy drift" not in v and rec["primary"]["buy drift"] == pytest.approx(2.0)   # under the book's 2-point pad
    v, lines, rec = ca.audit([fake_row(i, days[i % 7], extra=4.0) for i in range(100)], exe, 0.0001, days, {})
    assert v.startswith("AUDITED") and "buy drift" in v and rec["primary"]["buy drift"] == pytest.approx(4.0)
    assert rec["audit_u90"]["buy drift"] >= rec["audit_mean"]["buy drift"]
    assert any("by day" in x for x in lines) and any("by wallet" in x for x in lines)
    assert "extra_drag_book" in rec and rec["extra_drag_book"]["n"] == 100
    assert sum(rec["by_hour_utc"].values()) == 100 and rec["by_hour_utc"]["00-06"] == 28   # i % 24 in 0-5: 28 of 100
    six = rec["reported_only_trading_hours"]["round trip, the book"]
    assert six["n"] == 72 and any(x.startswith("  reported only, 06-24 UTC") for x in lines)


# ---------------------------------------------------------------------------------------------- the read, once

def setup_read(tmp_path, world):
    db = world.journal_db(tmp_path)
    cfg = tmp_path / "config.yaml"
    cfg.write_text(f"storage:\n  db_path: {db}\n", encoding="utf-8")
    return ["--config", str(cfg), "--cache", str(tmp_path / "cache")], tmp_path / ca.VERDICT_FILE


AFTER = ca.window(FREEZE)[2] + ca.SETTLE_S + 60


def small_world():
    w = World()
    m = w.coin("one", START + 60, g=START + 5_000)
    _, tok, _ = w.buy(m, "ONE", START + 600, 0.06)
    w.sell_pool(m, "ONE", START + 5_300, tok)
    return w


def test_the_read_waits_for_freeze_and_the_deadline(tmp_path, monkeypatch, capsys):
    w = small_world()
    args, record = setup_read(tmp_path, w)
    monkeypatch.setattr(ca, "FREEZE", None)
    assert ca.main(args, api=FakeApi(w), rpc=w.rpc, now=AFTER) == 1
    assert "FREEZE is None" in capsys.readouterr().out and not record.exists()
    monkeypatch.setattr(ca, "FREEZE", FREEZE)
    monkeypatch.setattr(ca, "SALT", None)
    for extra in ([], ["--collect"]):
        assert ca.main(args + extra, api=FakeApi(w), rpc=w.rpc, now=AFTER) == 1
        assert "SALT is None" in capsys.readouterr().out and not record.exists()
    monkeypatch.setattr(ca, "SALT", SALT)
    assert ca.main(args, api=FakeApi(w), rpc=w.rpc, now=AFTER - 3600) == 1
    assert "NOT YET" in capsys.readouterr().out and not record.exists()
    assert w.rpc.calls == Counter()                                             # nothing was read


def test_too_few_is_kept_like_any_verdict_and_never_read_again(tmp_path, capsys):
    w = small_world()
    args, record = setup_read(tmp_path, w)
    assert ca.main(args, api=FakeApi(w), rpc=w.rpc, now=AFTER) == 0
    out = capsys.readouterr().out
    assert "VERDICT: TOO FEW: 1 buys on 1 days" in out
    kept = json.loads(record.read_text())["cost_audit"]
    assert kept["verdict"].startswith("TOO FEW") and kept["window"] == "2026-11-02 to 2026-11-15"
    assert json.loads(record.with_name(ca.ROWS_FILE).read_text())["rows"][0]["wallet"] == W("ONE")
    m = w.coin("two", START + 86400, g=START + 90_000)                            # more data afterwards changes nothing
    w.buy(m, "TWO", START + 86400 + 600, 0.06)
    calls = sum(w.rpc.calls.values())
    assert ca.main(args, api=FakeApi(w), rpc=w.rpc, now=AFTER + 86400) == 0
    out = capsys.readouterr().out
    assert "THE VERDICT (first decisive read" in out and "TOO FEW" in out and "nothing is read again" in out
    assert sum(w.rpc.calls.values()) == calls and json.loads(record.read_text())["cost_audit"] == kept


def test_a_held_lock_and_a_public_rpc_refuse_the_read(tmp_path, capsys):
    w = small_world()
    args, record = setup_read(tmp_path, w)
    record.with_suffix(".lock").write_text("123 0\n")
    assert ca.main(args, api=FakeApi(w), rpc=w.rpc, now=AFTER) == 1
    assert "another reading holds" in capsys.readouterr().out
    record.with_suffix(".lock").unlink()
    assert ca.main(args, now=AFTER) == 1                                        # no fakes: the config's public RPC
    assert "needs a private RPC" in capsys.readouterr().out and not record.exists()


def test_an_infrastructure_failure_or_an_empty_journal_writes_nothing(tmp_path, capsys):
    w = small_world()
    args, record = setup_read(tmp_path, w)

    class DownRpc(FakeRpc):
        async def call(self, method, params):
            raise ConnectionError("https://rpc.example/?api-key=SECRET")
    assert ca.main(args, api=FakeApi(w), rpc=DownRpc(), now=AFTER) == 1
    out = capsys.readouterr().out
    assert "NOT READ: RPC getMultipleAccounts failed (ConnectionError)" in out and "SECRET" not in out
    assert not record.exists()
    empty = World()
    (tmp_path / "x").mkdir()
    args2, record2 = setup_read(tmp_path / "x", empty)
    assert ca.main(args2, api=FakeApi(empty), rpc=empty.rpc, now=AFTER) == 1
    assert "holds no coin" in capsys.readouterr().out and not record2.exists()


def test_enough_buys_end_to_end_audited(tmp_path, capsys):
    w = World()
    for d in range(7):
        d0 = START + d * 86400
        m = w.coin(f"day{d}", d0 + 60, g=d0 + 3_000)
        for i in range(16):
            _, tok, _ = w.buy(m, f"D{d}W{i}", d0 + 600 + 30 * i, 0.06 + 0.001 * (i % 5))
            w.sell_pool(m, f"D{d}W{i}", d0 + 3_000 + 300 + i, tok)
    args, record = setup_read(tmp_path, w)
    assert ca.main(args, api=FakeApi(w), rpc=w.rpc, now=AFTER) == 0
    out = capsys.readouterr().out
    assert "sampled 105 buys" in out and "VERDICT: AUDITED" in out and "PRIMARY" in out
    assert "the sample by UTC hour (reported only): 00-06 105, 06-12 0, 12-18 0, 18-24 0" in out
    kept = json.loads(record.read_text())["cost_audit"]
    assert kept["decoded"] == 105 and kept["days"] == 7 and set(kept["primary"]) >= {"buy fee", "sale fee (pool)"}
    assert kept["primary"]["buy drift"] == pytest.approx(2.0)                   # the book's pad beats a 0 move
    assert kept["primary"]["buy fee"] == pytest.approx(1.25)                    # 1.235% paid: the book's 1.25 holds
    assert kept["salt"] == SALT and kept["by_hour_utc"]["00-06"] == 105


def test_collect_keeps_raw_answers_and_shows_no_cost(tmp_path, capsys):
    w = small_world()
    args, record = setup_read(tmp_path, w)
    now = START + 86400 + ca.FOLLOW_S + ca.SETTLE_S + 10                          # day 1 has finished its follow-up
    assert ca.main(args + ["--collect"], api=FakeApi(w), rpc=w.rpc, now=now) == 0
    out = capsys.readouterr().out
    assert out.startswith("COLLECT: the raw records of 1 finished days") and "%" not in out and "fee" not in out
    assert not record.exists() and any((tmp_path / "cache").rglob("*.json"))
    api = FakeApi(w)
    assert ca.main(args, api=api, rpc=w.rpc, now=AFTER) == 0                       # the read uses the cache
    assert "TOO FEW" in capsys.readouterr().out


def test_smoke_runs_only_before_the_window(tmp_path, capsys):
    w = small_world()
    args, _ = setup_read(tmp_path, w)
    assert ca.main(args + ["--smoke", ca.day_of(START)], api=FakeApi(w), rpc=w.rpc, now=AFTER) == 1
    assert "only a day that ended before the window" in capsys.readouterr().out


def test_smoke_prints_a_day_before_the_window_and_keeps_no_verdict(tmp_path, capsys, monkeypatch):
    monkeypatch.setattr(ca, "SALT", None)                                         # before the freeze: no salt yet
    w = World()
    d0 = START - 86400
    m = w.coin("before", d0 + 60, g=d0 + 5_000)
    _, tok, _ = w.buy(m, "EARLY", d0 + 600, 0.06)
    w.sell_pool(m, "EARLY", d0 + 5_300, tok)
    args, record = setup_read(tmp_path, w)
    assert ca.main(args + ["--smoke", ca.day_of(d0)], api=FakeApi(w), rpc=w.rpc, now=AFTER) == 0
    out = capsys.readouterr().out
    assert out.startswith("SMOKE 2026-11-01") and "PRIMARY" in out and "sampled 1 buys" in out
    assert not record.exists()


def test_a_pair_first_seen_after_a_full_day_is_not_sampled_the_next_day():
    w = World()
    d1, d2 = START, START + 86400
    m = w.coin("two-days", d1 + 60, g=d2 + 3_000)                                # on the curve across midnight
    for i in range(15):
        w.buy(m, f"A{i}", d1 + 600 + i, 0.06)
        w.buy(m, f"B{i}", d1 + 700 + i, 0.08)                                    # both bands full in the first hour
    a_sigs = [w.buy(m, f"A{i}", d1 + 800 + i, 0.06)[0] for i in range(15, 30)]    # 30 in band A: 15 drawn
    w.buy(m, "LATE", d1 + 5 * 3600, 0.06, sig=sig_ranked(a_sigs, below=False))  # LATE's first: drawn last
    w.buy(m, "LATE", d2 + 600, 0.06)                                              # its next, on a day with room
    w.buy(m, "NEW", d2 + 700, 0.06)
    rows, scan, _, _ = run_days(w, [d1, d2], {m})
    day2 = {NAMES[r["wallet"]] for r in rows if r["day"] == ca.day_of(d2)}
    assert day2 == {"NEW"}                                                        # LATE's day-2 buy isn't its first
    assert any(c.wallet == W("LATE") and c.day == ca.day_of(d1) for c in scan.pool.values())   # seen on day 1
    assert W("LATE") not in {r["wallet"] for r in rows}


def test_a_coin_pump_fun_does_not_list_is_an_unread_piece_not_an_outage():
    from memebot.utils.http import ApiError

    w = World()
    m = w.coin("gone", START + 60)
    w.buy(m, "X", START + 600, 0.06)

    class Gone(FakeApi):
        async def get(self, path, **kw):
            if "/trades" in path:
                raise ApiError("pump.fun GET -> HTTP 404", status=404)
            return await super().get(path, **kw)

    rows, ok = asyncio.run(ca.Source(Gone(w), w.rpc, ca.Cache(None)).trades(m, START, START + 3600))
    assert rows == [] and not ok

    class Down(FakeApi):
        async def get(self, path, **kw):
            raise ApiError("pump.fun GET -> HTTP 403", status=403)

    with pytest.raises(ca.InfraError, match="HTTP 403"):
        asyncio.run(ca.Source(Down(w), w.rpc, ca.Cache(None)).trades(m, START, START + 3600))
