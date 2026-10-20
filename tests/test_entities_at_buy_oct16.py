"""Ideas #320 (Oct 16): at every BOOST buy point the bot records who holds the coin as wallet clusters (shared
funder, funded by each other, tied to the creator), and the test E that will judge it is fixed before its data."""

import csv
import importlib.util
import json
from datetime import datetime, timezone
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
    # second review, Oct 19: funders found for 8 of the 9 top wallets, 57 of their 58%; the exchange's two hold 4%
    assert f["ent_found_pct"] == pytest.approx(57 / 58 * 100, abs=0.1) and f["ent_public_pct"] == pytest.approx(4)
    assert f["ent_decided_at"] is None and f["ent_seen_s"] >= 0 and f["ent_done_s"] >= f["ent_seen_s"]
    assert f["ent_v"] == 3                                        # the method, so E knows which snapshots count
    assert not await book.entities_at_buy(st)                     # once a buy
    assert not await ShadowBook(old_levels(Config()).strategies.boost, Store(":memory:")).entities_at_buy(st)


def e_export(path, n, recorded_from=0, flagged_fail=True, timed=True, seen_s=lambda i: 2.0, found=lambda i: 80.0,
             largest=lambda i, big: 40 if big else 5):
    cols = ["mint", "time_utc", "bought_by_rule", "closed", "ret_pct", "graduated", "minutes_to_buy", "buy_time_utc",
            "ent_traced", "ent_largest_pct", "ent_linked_pct", "ent_creator_linked_pct", "ent_decided_at",
            "ent_seen_s", "ent_found_pct", "policy_src", "ent_v"]
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, cols)
        w.writeheader()
        for i in range(n):
            big = i % 3 == 0                                       # a third held by one big cluster
            ng_ = big and i % 2 == 0 if flagged_fail else i % 7 == 0
            rec = i >= recorded_from
            t = f"2026-10-{17 + i // 60:02d} {i % 60 // 3:02d}:{i % 60:02d}:00"
            buy = ng.stamp_ts(t) + 60
            w.writerow({"mint": f"E{i}", "time_utc": t,
                        "bought_by_rule": "True", "closed": "True", "ret_pct": -85 if ng_ else 15,
                        "graduated": str(not ng_), "minutes_to_buy": 1,
                        "buy_time_utc": datetime.fromtimestamp(buy, tz=timezone.utc).strftime("%Y-%m-%d %H:%M:%S"),
                        "ent_traced": 9 if rec else "", "ent_largest_pct": largest(i, big) if rec else "",
                        "ent_linked_pct": (50 if big else 8) if rec else "", "ent_creator_linked_pct": 0 if rec else "",
                        "ent_decided_at": buy if rec and timed else "", "ent_seen_s": seen_s(i) if rec else "",
                        "ent_found_pct": found(i) if rec else "", "policy_src": "candles",
                        "ent_v": 3 if rec and timed else ""})


def test_e_is_read_only_with_its_recording_and_enough_buys(tmp_path):
    p = tmp_path / "e.csv"
    e_export(p, 600, recorded_from=10**9)
    assert ng.run_e(p) == {"E": "no recording"}
    e_export(p, 300)
    assert ng.run_e(p) == {"E": "not enough"}
    e_export(p, 900)                                              # 800+ snapshots that count (amended Oct 20)
    calls = ng.run_e(p)
    assert calls["E1"] == "ADOPT AS A SHADOW SKIP" and calls["E2"] == "ADOPT AS A SHADOW SKIP"
    assert calls["E3"] == "no"                                    # nobody creator-linked: never flagged
    e_export(p, 900, flagged_fail=False)
    assert ng.run_e(p)["E1"] == "no"


def test_e_counts_only_timely_traced_snapshots_and_they_alone_set_the_cuts(tmp_path, capsys):
    """Second review, Oct 19: an untimed, late or untraced snapshot is missing: never flagged, and kept out of the
    top-third cuts (a late snapshot used to move which timely ones were flagged)."""
    p = tmp_path / "e.csv"
    e_export(p, 600, timed=False)                                 # recorded before timing existed: not E's data
    assert ng.run_e(p) == {"E": "no recording"} and "600 earlier recordings" in capsys.readouterr().out
    # every fourth snapshot was read 30 s after the decision, with a huge value: it can't flag or move the cut
    e_export(p, 600, seen_s=lambda i: 30.0 if i % 4 == 1 else 2.0,
             largest=lambda i, big: 99 if i % 4 == 1 else (40 if big else 5))
    rows = ng.shadow_rows(p)
    late = [r for r in rows if r["mint"] in {f"E{i}" for i in range(1, 600, 4)}]
    assert late and not any(ng.e_counts(r) for r in late)
    desc, flag = ng.lead_flag("E1", rows)
    assert desc == "ent_largest_pct >= 40.0 (top third)"          # from the timely snapshots only (with them: 99)
    assert all(flag(r) is None for r in late)
    # funders found for under half of the top 10's holding: missing, not "no cluster"
    e_export(p, 600, found=lambda i: 30.0)
    assert ng.run_e(p) == {"E": "not enough snapshots"} and "0 that count" in capsys.readouterr().out
    # a few that count among 400+ buys aren't enough either (third review: 200 needed; 600 since the power study of
    # Oct 20), and nothing about the outcomes is printed before that is known
    e_export(p, 600, found=lambda i: 80.0 if i < 150 else 30.0)
    assert ng.run_e(p) == {"E": "not enough snapshots"}
    assert "never graduated" not in capsys.readouterr().out
    # read after the rule's buy in the replay (the decision itself came 20 s after it): missing
    rows = ng.shadow_rows(p)
    r = dict(rows[0], f=dict(rows[0]["f"], ent_found_pct="80", ent_decided_at=str(ng.buy_ts(rows[0]["f"]) + 20)))
    assert not ng.e_counts(r)


def test_e_and_t_are_read_once_each_on_their_own_first_read(tmp_path, capsys):
    p, record = tmp_path / "e.csv", tmp_path / "entities_verdict.json"
    e_export(p, 300)
    assert ng.run_e(p, record) == {"E": "not enough"} and not record.exists()   # not decisive: nothing kept
    e_export(p, 900)
    first = ng.run_e(p, record)
    assert first["E1"] == "ADOPT AS A SHADOW SKIP" and record.exists()
    kept = json.loads(record.read_text())["E"]
    assert kept["buys"] == 876 and len(kept["export_sha256"]) == 64 and kept["reported_hybrid_sources"] == {"candles": 876}
    e_export(p, 900, flagged_fail=False)                          # a later export says otherwise: reported only
    capsys.readouterr()
    assert ng.run_e(p, record) == first
    out = capsys.readouterr().out
    assert "THE E VERDICT (first decisive read" in out and "after the verdict: reported only" in out
    # T reads on its own data, its own day: this export has too few buys for T (and no tape features), which is no
    # verdict (not a final "no")
    assert ng.run_t(p, record) == {"T": "not enough"}
    assert "T" not in json.loads(record.read_text())


def test_t_reads_the_frozen_cuts_only_on_triggers_after_fs_export(tmp_path):
    p = tmp_path / "t.csv"
    cols = ["mint", "time_utc", "bought_by_rule", "closed", "ret_pct", "graduated", "minutes_to_buy",
            "tape_buyers", "tape_avg_buy_sol"]
    def write(n, start_day, thin_fails=True, tape=True):
        with open(p, "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, cols)
            w.writeheader()
            for i in range(n):
                thin = i % 3 == 0
                fail = (thin and i % 2 == 0) if thin_fails else i % 7 == 0
                w.writerow({"mint": f"T{i}",
                            "time_utc": f"2026-10-{start_day + i // 120:02d} {i % 120 // 6:02d}:{i % 60:02d}:00",
                            "bought_by_rule": "True", "closed": "True", "ret_pct": -85 if fail else 15,
                            "graduated": str(not fail), "minutes_to_buy": 1,
                            "tape_buyers": (60 if thin else 300) if tape else "",
                            "tape_avg_buy_sol": (0.9 if thin else 0.2) if tape else ""})
    write(600, 10)                                    # every trigger before F's export ended: none read
    assert ng.run_t(p) == {"T": "not enough"}
    write(1100, 17)                                   # under 1,200 buys in the window (amended Oct 20): not yet
    assert ng.run_t(p) == {"T": "not enough"}
    write(1300, 17)
    assert ng.run_t(p) == {"T1": "ADOPT AS A SHADOW SKIP", "T2": "ADOPT AS A SHADOW SKIP"}
    write(1300, 17, tape=False)                       # enough buys, but no tape recorded: not read, no verdict
    assert ng.run_t(p) == {"T": "not enough rows with the feature"}
    write(1300, 17, thin_fails=False)
    assert ng.run_t(p)["T1"] == "no"


def test_e_counts_only_snapshots_of_the_current_method(tmp_path):
    """Fourth review, Oct 20: a snapshot made before the coverage fix said nothing of its method, so it could count as
    the new measure. Only ent_v 3 snapshots count; E's window starts at the first of them."""
    p = tmp_path / "e.csv"
    e_export(p, 900)
    rows = ng.shadow_rows(p)
    assert all(ng.e_counts(r) for r in rows[:50])
    old = dict(rows[0], f=dict(rows[0]["f"], ent_v=""))
    assert not ng.e_counts(old)
