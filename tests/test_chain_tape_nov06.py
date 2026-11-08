"""The tape and the crowd at the buy from the chain (data/chain_tape.py, Nov 6): pump.fun's trade list answers 403,
so the curve trades come from Helius's getTransactionsForAddress, decoded from pump.fun's TradeEvents. Fakes only."""

import base64
import struct

from solders.keypair import Keypair

from memebot.config import Config
from memebot.data.chain_tape import TRADE_EVENT, ChainTape, trades_of
from memebot.data.pool_price import bonding_curve_address
from memebot.portfolio.store import Store
from memebot.strategy.boost import TAPE_PAGES, ShadowBook
from memebot.utils.usage import UsageMeter

from .test_report_audit_oct11 import shadow

MINT = str(Keypair().pubkey())
OTHER = str(Keypair().pubkey())


def event(mint, wallet, buy, sol, tokens, ts):
    """A TradeEvent's bytes as pump.fun emits them (the fields chain_tape reads, then the reserves)."""
    from solders.pubkey import Pubkey

    raw = TRADE_EVENT + bytes(Pubkey.from_string(mint)) + struct.pack("<QQ", int(sol * 1e9), int(tokens * 1e6))
    raw += bytes([1 if buy else 0]) + bytes(Pubkey.from_string(wallet)) + struct.pack("<q", int(ts))
    return raw + struct.pack("<QQ", 30 * 10**9, 10**15) + bytes(100)


def tx(ts, *events, slot=0, idx=0):
    return {"blockTime": ts, "slot": slot, "transactionIndex": idx,
            "meta": {"logMessages": ["Program log: Instruction: Buy"]
                     + [f"Program data: {base64.b64encode(e).decode()}" for e in events]}}


def test_trades_of_reads_this_coins_events_only():
    w = str(Keypair().pubkey())
    t = tx(1000, event(MINT, w, True, 0.5, 1000.0, 999), event(OTHER, w, False, 0.1, 50.0, 999))
    assert trades_of(t, MINT) == [[999.0, w, True, 0.5, 1000.0, 0.0005]]


class FakeNode:
    """getTransactionsForAddress on one curve, newest first in pages of `limit`, before the blockTime filter."""

    def __init__(self, txs):
        self.txs, self.calls = sorted(txs, key=lambda x: -x["blockTime"]), []

    async def call(self, method, params):
        addr, cfg = params
        self.calls.append((method, addr, dict(cfg)))
        assert method == "getTransactionsForAddress" and cfg["sortOrder"] == "desc"
        assert cfg["filters"]["status"] == "succeeded"
        rows = [t for t in self.txs if t["blockTime"] < cfg["filters"]["blockTime"]["lt"]]
        start = int(cfg.get("paginationToken") or 0)
        page = rows[start:start + cfg["limit"]]
        more = start + cfg["limit"] < len(rows)
        return {"data": page, "paginationToken": str(start + cfg["limit"]) if more else None}


def node_with(n, t0=1_000_000):
    w = [str(Keypair().pubkey()) for _ in range(5)]
    return FakeNode([tx(t0 + i, event(MINT, w[i % 5], i % 3 != 0, 0.1 + i / 1000, 100.0, t0 + i), slot=i)
                     for i in range(n)])


async def test_the_latest_trades_before_the_moment_oldest_first_and_whether_complete():
    node = node_with(50)
    rows, complete = await ChainTape(node).trades_before(MINT, 1_000_000 + 40, pages=3)
    assert complete and len(rows) == 40 and rows[0][0] == 1_000_000 and rows[-1][0] == 1_000_039
    assert node.calls[0][1] == bonding_curve_address(MINT)       # the curve's own history
    node = node_with(500)
    rows, complete = await ChainTape(node).trades_before(MINT, 1_000_000 + 450, pages=3)
    assert not complete and len(rows) == 300 and rows[0][0] == 1_000_150 and rows[-1][0] == 1_000_449


def test_helius_credits_per_100_full_transactions_are_metered():
    m = UsageMeter()
    m.configure("https://mainnet.helius-rpc.com/?api-key=x", budget=1e6)
    m.request("rpc:tape", "POST", "", {"jsonrpc": "2.0", "method": "getTransactionsForAddress"},
              "https://mainnet.helius-rpc.com/?api-key=x")
    m.add_credits("rpc:tape", "getTransactionsForAddress", 20)
    assert m.credits == 30
    pub = UsageMeter()
    pub.configure("https://api.mainnet-beta.solana.com")
    pub.add_credits("rpc:tape", "getTransactionsForAddress", 20)
    assert pub.credits == 0


class Refused:
    async def trades_before(self, *a, **k):
        raise RuntimeError("pumpfun GET -> HTTP 403")


def book_with(tmp_path, chain):
    store = Store(str(tmp_path / "j.db"))
    cfg = Config().strategies.boost
    book = ShadowBook(cfg, store, record_api=Refused())
    book.tape_chain = chain
    return book


async def test_only_the_rule_passed_coins_get_a_chain_tape_and_spent_pumpfun_tries_dont_stop_it(tmp_path):
    t0 = 1_000_000
    chain = ChainTape(node_with(60, t0))
    book = book_with(tmp_path, chain)
    bought = shadow(1, t0 + 100.0, 10.0)
    bought.mint = MINT
    bought.features["tape_tries"] = 3                               # pump.fun refused it three times
    skipped = shadow(2, t0 + 100.0, 10.0, decision="night skip")
    book.trades = [bought, skipped]
    now = t0 + 3600.0
    assert await book.tapes_once(now) == 1
    f = bought.features
    assert f["tape_src"] == "chain" and f["tape_n_trades"] == 60 and f["tape_complete"] is True
    assert f.get("tape_buyers") == 5 and "tape_n_trades" not in skipped.features
    assert len(chain.rpc.calls) == 1 and chain.rpc.calls[0][2]["filters"]["blockTime"]["lt"] == int(bought.ts)
    assert TAPE_PAGES == 3


async def test_the_crowd_at_the_buy_falls_back_to_the_chain(tmp_path):
    t0 = 1_000_000
    book = book_with(tmp_path, ChainTape(node_with(400, t0)))
    st = shadow(3, t0, 10.0)
    st.mint = MINT
    assert await book.crowd_at_buy(st, t0 + 400.0)
    assert st.features["crowd_src"] == "chain" and st.features["crowd_buyers"] == 5
    assert st.features["crowd_obs_at"] == t0 + 400.0


def test_doctor_counts_the_rule_buys_with_their_tape_since_oct_30():
    """Nov 7: T and M wait until the rule's buys since ~Oct 30 have their tapes; doctor counts them (counts only)."""
    from datetime import datetime, timezone

    from memebot.strategy.boost import TAPE_TRIES

    t0 = datetime(2026, 10, 31, tzinfo=timezone.utc).timestamp()
    book = ShadowBook(Config().strategies.boost, Store(":memory:"))
    trades = [shadow(i, t0 + i * 3600, 5.0) for i in range(10)]
    for t in trades[:9]:
        t.features["tape_n_trades"] = 120
    trades[9].features["tape_chain_tries"] = TAPE_TRIES
    old = shadow(99, datetime(2026, 10, 20, tzinfo=timezone.utc).timestamp(), 5.0)   # before the cut: not counted
    skipped = shadow(98, t0, 5.0, decision="too far below its high")                   # not a rule buy
    book.trades = trades + [old, skipped]
    line = book.tape_coverage_line(t0 + 20 * 86400)
    assert line == ("tapes for the rule's buys since 10/30: 9 of 10, 1 given up "
                    "(T and M can be read: /research entities)")
    trades[8].features.pop("tape_n_trades")
    assert book.tape_coverage_line(t0 + 20 * 86400).endswith("(T and M wait until ~90% have one)")
