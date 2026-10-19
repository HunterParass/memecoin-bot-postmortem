"""Ideas #320 (Oct 16): at every BOOST buy point the bot records who holds the coin as wallet clusters (shared
funder, funded by each other, tied to the creator), and the test E that will judge it is fixed before its data."""

import csv
import importlib.util
from pathlib import Path

import pytest
from solders.keypair import Keypair

from memebot.analysis.entities import FunderTracer
from memebot.config import Config
from memebot.data.solana_rpc import pump_bonding_curve
from memebot.portfolio.store import Store
from memebot.strategy.boost import ShadowBook

from .test_boost import FakeHolderRpc, old_levels, trig

spec = importlib.util.spec_from_file_location(
    "ng", Path(__file__).resolve().parent.parent / "research" / "nevergrad_entry_study.py")
ng = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ng)


def wallet():
    return str(Keypair().pubkey())


async def test_the_buy_point_records_the_holders_as_wallet_clusters():
    mint = "So11111111111111111111111111111111111111112"
    b = [wallet() for _ in range(4)]               # a bundle: four wallets one funder paid for
    dev, linked, ex1, ex2, odd = (wallet() for _ in range(5))
    pct = {b[0]: 15, b[1]: 12, b[2]: 10, b[3]: 8, linked: 5, dev: 3, ex1: 2, ex2: 2, odd: 1}
    largest = [{"address": "CURVE", "uiAmount": 2.0e8}] + [{"address": f"A{w}", "uiAmount": p * 1e7}
                                                         for w, p in pct.items()]
    owners = {"CURVE": pump_bonding_curve(mint), **{f"A{w}": w for w in pct}}
    store = Store(":memory:")
    book = ShadowBook(old_levels(Config()).strategies.boost, store, rpc=FakeHolderRpc(largest, owners))
    book._tracer = FunderTracer(store, book.rpc)
    known = [(w, "CABAL") for w in b] + [(dev, "DEVFUNDER"), (linked, dev), (ex1, "EXCHANGE"), (ex2, "EXCHANGE")]
    known += [(f"X{i}", "EXCHANGE") for i in range(30)]          # an exchange funds everyone: it links no one
    store.conn.executemany("INSERT INTO wallet_funders(wallet, funder, checked) VALUES (?,?,0)", known)
    t = trig()
    t.mint, t.features["creator"] = mint, dev
    st = book.record(t, traded=False)
    assert await book.entities_at_buy(st)
    f = st.features
    assert f["buy_top1_pct"] == pytest.approx(15) and f["buy_creator_pct"] == pytest.approx(3)
    assert f["ent_largest_pct"] == pytest.approx(45)              # the bundle, seen through its four wallets
    assert f["ent_creator_linked_pct"] == pytest.approx(8)        # the creator and the wallet it funded
    assert f["ent_linked_pct"] == pytest.approx(53) and f["ent_groups"] == 2
    assert f["ent_traced"] == 8 and f["ent_untraced"] == 1        # `odd` couldn't be traced (no RPC history here)
    assert 0 <= f["ent_read_s"] < 10                              # when the holders were read (Oct 19 amendment)
    assert not await book.entities_at_buy(st)                     # once a buy
    assert not await ShadowBook(old_levels(Config()).strategies.boost, Store(":memory:")).entities_at_buy(st)


def e_export(path, n, recorded_from=0, flagged_fail=True):
    cols = ["mint", "time_utc", "bought_by_rule", "closed", "ret_pct", "graduated", "minutes_to_buy",
            "ent_traced", "ent_largest_pct", "ent_linked_pct", "ent_creator_linked_pct"]
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, cols)
        w.writeheader()
        for i in range(n):
            big = i % 3 == 0                                       # a third held by one big cluster
            ng_ = big and i % 2 == 0 if flagged_fail else i % 7 == 0
            rec = i >= recorded_from
            w.writerow({"mint": f"E{i}", "time_utc": f"2026-10-{17 + i // 60:02d} {i % 60 // 3:02d}:{i % 60:02d}:00",
                        "bought_by_rule": "True", "closed": "True", "ret_pct": -85 if ng_ else 15,
                        "graduated": str(not ng_), "minutes_to_buy": 1,
                        "ent_traced": 9 if rec else "", "ent_largest_pct": (40 if big else 5) if rec else "",
                        "ent_linked_pct": (50 if big else 8) if rec else "", "ent_creator_linked_pct": 0 if rec else ""})


def test_e_is_read_only_with_its_recording_and_enough_buys(tmp_path):
    p = tmp_path / "e.csv"
    e_export(p, 600, recorded_from=10**9)
    assert ng.run_e(p) == {"E": "no recording"}
    e_export(p, 300)
    assert ng.run_e(p) == {"E": "not enough"}
    e_export(p, 600)
    calls = ng.run_e(p)
    assert calls["E1"] == "ADOPT AS A SHADOW SKIP" and calls["E2"] == "ADOPT AS A SHADOW SKIP"
    assert calls["E3"] == "no"                                    # nobody creator-linked: never flagged
    e_export(p, 600, flagged_fail=False)
    assert ng.run_e(p)["E1"] == "no"


def test_t_reads_the_frozen_cuts_only_on_triggers_after_fs_export(tmp_path):
    p = tmp_path / "t.csv"
    cols = ["mint", "time_utc", "bought_by_rule", "closed", "ret_pct", "graduated", "minutes_to_buy",
            "tape_buyers", "tape_avg_buy_sol"]
    def write(n, start_day, thin_fails=True):
        with open(p, "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, cols)
            w.writeheader()
            for i in range(n):
                thin = i % 3 == 0
                fail = (thin and i % 2 == 0) if thin_fails else i % 7 == 0
                w.writerow({"mint": f"T{i}", "time_utc": f"2026-10-{start_day + i // 60:02d} {i % 60 // 3:02d}:{i % 60:02d}:00",
                            "bought_by_rule": "True", "closed": "True", "ret_pct": -85 if fail else 15,
                            "graduated": str(not fail), "minutes_to_buy": 1,
                            "tape_buyers": 60 if thin else 300, "tape_avg_buy_sol": 0.9 if thin else 0.2})
    write(600, 10)                                    # every trigger before F's export ended: none read
    assert ng.run_t(p) == {"T": "not enough"}
    write(600, 17)
    assert ng.run_t(p) == {"T1": "ADOPT AS A SHADOW SKIP", "T2": "ADOPT AS A SHADOW SKIP"}
    write(600, 17, thin_fails=False)
    assert ng.run_t(p)["T1"] == "no"
