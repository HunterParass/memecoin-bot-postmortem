"""Crowding watch D (memebot/strategy/crowd_watch.py, Nov 7): the last stretch's buyers, their bags and what they sell
around our sale, against a fake chain. Mechanism only: tokens, counts and times."""

import asyncio

from solders.pubkey import Pubkey

from memebot.constants import TOKEN_PROGRAM
from memebot.data.pool_price import bonding_curve_address, canonical_pool
from memebot.data.solana_rpc import derive_ata
from memebot.strategy import crowd_watch as cw
from memebot.strategy.boost import GRAD_PRICE_SOL
from memebot.strategy.buyback_watch import boost_vault

T0 = 1_794_000_000.0
SLOT0 = 400_000_000


def pk() -> str:
    return str(Pubkey.new_unique())


class Store:
    def __init__(self, rows):
        self.rows, self.kv = rows, {}

    def buyback_rows(self, since):
        return [r for r in self.rows if r["ts"] >= since]

    def kv_get(self, key):
        return self.kv.get(key)

    def kv_set(self, key, value):
        self.kv[key] = value


class Tape:
    def __init__(self, trades):
        self.trades = trades

    async def trades_before(self, mint, before_s, pages=3):
        return [t for t in self.trades if t[0] < before_s], True


class Rpc:
    """A coin: two late buyers (A sells 60% of its bag at 100 s and the rest at 300 s, B holds), one early buyer;
    `organic`: the other coins whose curve had a real climb (any other reads as bought out at once)."""

    def __init__(self, mint, a, b, accounts, organic=(), farmed=()):
        self.mint, self.a, self.b, self.acc = mint, a, b, accounts
        self.vaults = {boost_vault(canonical_pool(m)) for m in [mint, *organic, *farmed]}
        self.organic = {bonding_curve_address(m) for m in organic}   # curves with a real climb (a full page)

    async def call(self, method, params):
        if method == "getSignaturesForAddress":                      # the curve, back from the migration
            assert params[1]["before"] == "mig"
            n = params[1]["limit"] if params[0] in self.organic else 12
            return [{"signature": f"c{i}", "slot": 1, "blockTime": T0 - 10, "err": None} for i in range(n)]
        if method == "getAccountInfo":
            return {"value": {"owner": TOKEN_PROGRAM}}
        assert method == "getTokenAccountBalance" and params[0] == self.acc[self.b]   # B never moved
        return {"value": {"amount": "1000000"}}

    async def get_signatures(self, address, limit=100):
        if address in self.vaults:
            sigs = [{"signature": "mig", "slot": SLOT0, "blockTime": T0, "err": None}]
            sigs += [{"signature": f"ag{i}", "slot": SLOT0 + 5 + 30 * i, "blockTime": T0 + 2 + 12 * i, "err": None}
                     for i in range(28)]
            return sigs
        if address in self.organic:   # after the migration bots keep hitting the dead curve: a full page, always
            return [{"signature": f"x{i}", "slot": 1, "blockTime": T0 + 60, "err": None} for i in range(limit)]
        if address == self.acc[self.a]:
            return [{"signature": "a1", "slot": SLOT0 + 250, "blockTime": T0 + 100, "err": None},
                    {"signature": "a2", "slot": SLOT0 + 5 + 30 * 24 + 1, "blockTime": T0 + 300, "err": None}]
        return []

    async def get_transaction(self, sig):
        bal = {"a1": (1_000_000, 400_000), "a2": (400_000, 0)}[sig]
        tb = lambda amt: [{"owner": self.a, "mint": self.mint, "uiTokenAmount": {"amount": str(amt)}}]  # noqa: E731
        return {"meta": {"preTokenBalances": tb(bal[0]), "postTokenBalances": tb(bal[1])}}


def coin():
    mint, a, b, early = pk(), pk(), pk(), pk()
    trades = [[T0 - 100, early, True, 1.0, 5e6, 0.5 * GRAD_PRICE_SOL],
              [T0 - 30, a, True, 2.0, 1e6, 0.9 * GRAD_PRICE_SOL],
              [T0 - 20, b, True, 1.0, 5e5, 0.95 * GRAD_PRICE_SOL]]
    return mint, a, b, trades, {w: derive_ata(w, mint, TOKEN_PROGRAM) for w in (a, b, early)}


def test_late_buyers_are_the_last_stretch_only():
    _, a, b, trades, _ = coin()
    assert set(cw.late_buyers(trades)) == {a, b}


def test_a_coin_read_from_the_chain():
    mint, a, b, trades, acc = coin()
    w = cw.CrowdWatch(None, Rpc(mint, a, b, acc), Tape(trades))
    d = asyncio.run(w.read_coin(mint, T0))
    assert d["late_n"] == 2 and d["followed"] == 2
    assert d["out_294"] == 600_000 / 2_000_000                  # A's 60% of its bag; B's bag (1M) held
    assert d["dumpers"] == 1                                    # A: all of it by 360 s
    assert d["near_sale"] == 400_000 / 1_000_000                # A's second sale lands at 300 s
    assert d["outs"] == 2 and d["after_agent"] == 1             # the 300 s sale is a slot after an agent buy
    assert d["after_chance"] > 0
    assert not any(k in d for k in ("price", "sol", "ret"))     # mechanism only


def test_once_samples_own_coins_and_checks_others_for_farming(monkeypatch):
    mint, a, b, trades, acc = coin()
    other = pk()
    rows = [{"mint": mint, "ts": T0, "t0": T0, "state": "boosted", "own": True},
            {"mint": other, "ts": T0, "t0": T0, "state": "boosted", "own": False},
            {"mint": pk(), "ts": T0, "t0": T0, "state": "ineligible", "own": False}]
    store = Store(rows)
    rpc = Rpc(mint, a, b, acc, organic=[other])
    w = cw.CrowdWatch(store, rpc, Tape(trades))
    monkeypatch.setattr(cw, "budget_tight", lambda: False)
    assert asyncio.run(w.once(T0 + 700)) == 2
    st = store.kv[cw.KV_KEY]
    assert [c["mint"] for c in st["coins"]] == [mint] and st["farm"][0] == {"mint": other, "at": T0 + 700,
                                                                            "g": T0, "farmed": False}
    farm = pk()
    assert asyncio.run(cw.CrowdWatch(store, Rpc(mint, a, b, acc, farmed=[farm]), None).farmed(farm)) is True
    assert asyncio.run(cw.CrowdWatch(store, Rpc(mint, a, b, acc), None).farmed(pk())) is None   # no vault
    assert asyncio.run(w.once(T0 + 1000)) == 0                  # each coin once
    line = cw.summary(store, T0 + 1000)
    assert "1 of the bot's coins" in line and "farmed boosted coins 0% of 1" in line
    assert cw.doctor_lines(store, T0 + 1000)[0][0] is True
    monkeypatch.setattr(cw, "budget_tight", lambda: True)
    store2 = Store(rows)
    assert asyncio.run(cw.CrowdWatch(store2, rpc, Tape(trades)).once(T0 + 700)) == 0


def test_the_daily_cap(monkeypatch):
    monkeypatch.setattr(cw, "budget_tight", lambda: False)
    store = Store([])
    store.kv[cw.KV_KEY] = {"coins": [{"mint": pk(), "at": T0 - 60, "g": T0 - 600} for _ in range(cw.PER_DAY)],
                           "farm": []}
    rows = [{"mint": pk(), "ts": T0, "t0": T0, "state": "boosted", "own": True}]
    own, other = cw.CrowdWatch(store, None, None)._due(T0 + 700, rows, store.kv[cw.KV_KEY])
    assert own == [] and other == []


def test_nothing_read_yet():
    assert "nothing read yet" in cw.report_lines(Store([]), T0)[0]
