"""The fourteenth outside review (Nov 8, research/REVIEW14_NOV08.md): the Nov 6-7 code. Each test showed a bug before
its fix. Fakes only; no network, no outcome of any BOOST-rule trade."""

import asyncio
import importlib.util
import json
import sys
import types
from datetime import datetime, timezone
from pathlib import Path

from solders.pubkey import Pubkey

from memebot.config import Config
from memebot.constants import TOKEN_PROGRAM
from memebot.data.chain_tape import ChainTape
from memebot.data.pool_price import bonding_curve_address, canonical_pool
from memebot.data.solana_rpc import RpcError, derive_ata
from memebot.portfolio.store import Store
from memebot.strategy import crowd_watch as cw
from memebot.strategy.boost import CHAIN_TAPE_DELAY_S, GRAD_PRICE_SOL, TAPE_DELAY_S, TAPE_TRIES, ShadowBook
from memebot.strategy.buyback_watch import boost_vault

from .test_chain_tape_nov06 import MINT, FakeNode, Refused, node_with
from .test_report_audit_oct11 import shadow

RESEARCH = Path(__file__).resolve().parent.parent / "research"
T0 = 1_794_000_000.0
SLOT0 = 400_000_000


# --- 1. crowding watch D: a late buyer whose token account is closed crashed the whole coin read ---------------------

class ClosedAccountRpc:
    """A coin with two late buyers: A sold 60% at 100 s; B flipped on the curve and closed its account before the
    migration (no transaction since, and getTokenAccountBalance says the account doesn't exist)."""

    def __init__(self, mint, a, b, acc):
        self.mint, self.a, self.b, self.acc = mint, a, b, acc
        self.vault = boost_vault(canonical_pool(mint))

    async def call(self, method, params):
        if method == "getAccountInfo":
            return {"value": {"owner": TOKEN_PROGRAM}}
        assert method == "getTokenAccountBalance" and params[0] == self.acc[self.b]
        raise RpcError("getTokenAccountBalance: Invalid param: could not find account")

    async def get_signatures(self, address, limit=100):
        if address == self.vault:
            return [{"signature": "mig", "slot": SLOT0, "blockTime": T0, "err": None}] + [
                {"signature": f"ag{i}", "slot": SLOT0 + 5 + 30 * i, "blockTime": T0 + 2 + 12 * i, "err": None}
                for i in range(28)]
        if address == self.acc[self.a]:
            return [{"signature": "a1", "slot": SLOT0 + 250, "blockTime": T0 + 100, "err": None}]
        return []

    async def get_transaction(self, sig):
        tb = lambda amt: [{"owner": self.a, "mint": self.mint, "uiTokenAmount": {"amount": str(amt)}}]  # noqa: E731
        return {"meta": {"preTokenBalances": tb(1_000_000), "postTokenBalances": tb(400_000)}}


class Tape:
    def __init__(self, trades):
        self.trades = trades

    async def trades_before(self, mint, before_s, pages=3):
        return [t for t in self.trades if t[0] < before_s], True


def test_a_closed_token_account_doesnt_lose_the_coin():
    mint, a, b = (str(Pubkey.new_unique()) for _ in range(3))
    trades = [[T0 - 30, a, True, 2.0, 1e6, 0.9 * GRAD_PRICE_SOL],
              [T0 - 25, b, True, 4.0, 2e6, 0.92 * GRAD_PRICE_SOL],      # the biggest late buyer...
              [T0 - 10, b, False, 4.0, 2e6, 0.93 * GRAD_PRICE_SOL]]     # ...sold it all before the migration
    acc = {w: derive_ata(w, mint, TOKEN_PROGRAM) for w in (a, b)}
    w = cw.CrowdWatch(None, ClosedAccountRpc(mint, a, b, acc), Tape(trades))
    d = asyncio.run(w.read_coin(mint, T0))                 # before the fix: RpcError, the coin failed 3 times
    assert d["late_n"] == 2 and d["followed"] == 1          # B held nothing at the migration: nothing to follow
    assert d["out_294"] == 600_000 / 1_000_000 and d["dumpers"] == 1


# --- 2. the chain tape: an empty answer was saved as the coin's tape, and the read came too soon ---------------------

def book_with(tmp_path, chain):
    book = ShadowBook(Config().strategies.boost, Store(str(tmp_path / "j.db")), record_api=Refused())
    book.tape_chain = chain
    return book


async def test_an_empty_chain_answer_is_a_retry_not_a_tape(tmp_path):
    node = FakeNode([])                                      # the index hasn't got the curve yet (or never will)
    book = book_with(tmp_path, ChainTape(node))
    t = shadow(1, T0, 10.0)
    t.mint = MINT
    book.trades = [t]
    assert await book.tapes_once(T0 + 3600.0) == 0
    assert "tape_n_trades" not in t.features                # before the fix: tape_n_trades 0, never read again
    assert t.features["tape_chain_tries"] == 1 and book._retry_at[f"tape-chain:{MINT}"] > T0 + 3600.0
    assert book.store.tape_get(MINT) is None


async def test_the_chain_is_read_later_than_pumpfuns_list(tmp_path):
    """The chain's index of a finalized block lags the trigger by more than pump.fun's TAPE_DELAY_S; a later read
    can only hold more of the trades before the trigger (its filter is the trigger's time), never fewer."""
    assert CHAIN_TAPE_DELAY_S >= 120.0 > TAPE_DELAY_S
    book = book_with(tmp_path, ChainTape(node_with(60, int(T0) - 100)))
    t = shadow(1, T0, 10.0)
    t.mint = MINT
    book.trades = [t]
    assert await book.tapes_once(T0 + CHAIN_TAPE_DELAY_S - 1.0) == 0 and "tape_n_trades" not in t.features
    assert await book.tapes_once(T0 + CHAIN_TAPE_DELAY_S) == 1 and t.features["tape_n_trades"] == 60


def test_doctor_counts_the_buys_out_of_the_backfills_reach_as_given_up():
    from memebot.strategy.boost import VARIANT_BACKFILL_S

    t0 = datetime(2026, 10, 31, tzinfo=timezone.utc).timestamp()
    book = ShadowBook(Config().strategies.boost, Store(":memory:"))
    trades = [shadow(i, t0 + i * 3600, 5.0) for i in range(4)]
    trades[0].features["tape_n_trades"] = 120
    trades[1].features["tape_chain_tries"] = TAPE_TRIES
    book.trades = trades                                     # 2 and 3: no tape, no tries left to count...
    now = t0 + VARIANT_BACKFILL_S + 4 * 3600                # ...and older than the backfill reaches
    assert book.tape_coverage_line(now).startswith("tapes for the rule's buys since 10/30: 1 of 4, 3 given up")


# --- 3. screen A1: a token's pool that is also among the busiest was scanned (and saved) twice ----------------------

def _a1():
    spec = importlib.util.spec_from_file_location("a1_screen_r14", RESEARCH / "a1_screen.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_a_pool_in_both_of_a1s_lists_is_saved_once(tmp_path, monkeypatch):
    a1 = _a1()
    pump_pool = {"pool": "PUMPSOL", "name": "PUMP / SOL", "token": a1.TOKENS["PUMP"], "reserve": 1e6, "prints": 300,
                 "span_h": 2.0, "repeat": 0, "regular": []}

    def scan_rows(mints, top):   # mechanical_flows_probe.scan_rows dedupes within one call only
        rows = [dict(pump_pool)] if top else []              # PUMP / SOL is among the busiest...
        rows += [dict(pump_pool) for m in mints if m == a1.TOKENS["PUMP"]]   # ...and PUMP's largest pool
        seen, out = set(), []
        for r in rows:
            if r["pool"] not in seen:
                seen.add(r["pool"])
                out.append(r)
        return out

    fake = types.SimpleNamespace(scan_rows=scan_rows, dca_rows=lambda path: [], dca_live=lambda rows, now: [])
    monkeypatch.setitem(sys.modules, "mechanical_flows_probe", fake)
    monkeypatch.setattr(a1, "OUT", tmp_path)
    path = a1.record(T0)
    pools = [p["pool"] for p in json.loads(path.read_text())["pools"]]
    assert pools == ["PUMPSOL"]                              # before the fix: twice, so a candidate's scans doubled


def test_the_chain_tape_keeps_its_contract():
    """Pinned here because REVIEW14 checked them against Helius's docs and pump.fun's IDL (Nov 8)."""
    from memebot.data.chain_tape import CREDITS_PER_100, TRADE_EVENT

    assert TRADE_EVENT[0] == 189 and CREDITS_PER_100 == 10
    node = node_with(5)
    rows, complete = asyncio.run(ChainTape(node).trades_before(MINT, 1_000_000 + 10, pages=1))
    assert complete and len(rows) == 5 and node.calls[0][1] == bonding_curve_address(MINT)
