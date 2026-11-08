"""SKIP_RULES (round 6, Nov 8; research/SKIP_RULES_NOV08.md): the scanner's own cuts (15%+ below the high, older
than 12 h, first seen past 97%) are counted in the opportunity ledger's "up" records, so the report can say how many
coins each cut keeps from being watched. Counts only: no decision changes. Plus research/skip_rules_study.py's
readers on a tiny export."""

import csv
import json
import sys
from pathlib import Path

from memebot.config import Config
from memebot.engine import OPP_UPTIME_S
from memebot.strategy.boost import SCANNER_SKIPS, BoostScanner

from .test_boost import NOW, FakeScanApi, coin
from .test_opportunity_ledger_oct20 import engine

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from research import skip_rules_study as srs  # noqa: E402


def test_scanner_counts_each_of_its_own_cuts_once_a_coin():
    sc = BoostScanner(Config().strategies.boost)
    coins = [coin("PAST", frac=0.98), coin("OLD", age_min=13 * 60), coin("REJ", ath_ratio=1.3),
             coin("LOW", frac=0.55), coin("ODD", standard=False), coin("OK")]
    assert [t.mint for t in sc.scan(coins, NOW)] == ["OK"]
    # LOW is under the entry level (not judged yet) and ODD isn't our kind of curve: neither is a cut of the rule
    assert sc.skips == {"skip_past_max": 1, "skip_old": 1, "skip_below_peak": 1}
    assert set(sc.skips) <= set(SCANNER_SKIPS)
    sc.skips.clear()
    assert sc.scan(coins, NOW + 5) == [] and sc.skips == {}       # judged once: a refused coin isn't counted again


async def test_the_ledger_keeps_the_scanner_cuts_and_the_report_says_them():
    eng, clock = engine()
    eng.boost_api = FakeScanApi([coin("REJ", ath_ratio=1.3, now=NOW), coin("REJ2", ath_ratio=1.2, now=NOW),
                                 coin("OLD", age_min=13 * 60, now=NOW), coin("OK", frac=0.62, now=NOW)])
    await eng.boost_once()
    assert eng.boost_scanner.skips == {}                          # the engine took the counts into the ledger
    assert (eng._opp_up["skip_below_peak"], eng._opp_up["skip_old"]) == (2, 1)
    clock.advance(OPP_UPTIME_S + 1)
    eng.boost_api = FakeScanApi([])
    await eng.boost_once()                                        # the hour's record is written
    rows = eng.store.conn.execute("SELECT message, data FROM events WHERE kind = 'opp'").fetchall()
    [up] = [json.loads(d) for m, d in rows if m == "up"]
    assert (up["skip_below_peak"], up["skip_old"]) == (2, 1) and "skip_past_max" not in up
    eng.shadow.store = eng.store
    line = eng.shadow.opportunity_line(clock.now() + 1)
    assert line.endswith("; never watched, the scanner's own cuts: 15%+ below its high 2, older than 12 h 1")


def row(**kw):
    base = {"mint": kw.get("mint", "M"), "time_utc": "2026-10-05 12:00:00", "decision": "bought", "policy_ret_pct": "",
            "ret_pct": "", "climb_seen": "", "climb_avg_buy": "", "below_peak_pct": "0", "age_min": "5",
            "graduated": "True", "buy_time_utc": "2026-10-05 12:01:00", "grads_1h": "", "mayhem": "False"}
    base.update(kw)
    return base


def test_study_classifies_decisions_and_the_small_buy_skip_as_the_bot_does():
    assert srs.kind(row(decision="bought, real money paused")) == "bought"
    assert srs.kind(row(decision="slots full")) == "account"
    assert srs.kind(row(decision="small-buy climb: average buy 0.12 SOL")) == "rule"
    assert srs.kind(row(decision="graduated during the 15s wait at 85%")) == "look"
    assert srs.kind(row(decision="past 97% before the bot saw it")) == "look"
    assert srs.kind(row(decision="")) == "unknown"
    assert srs.small_climb(row(decision="small-buy climb: average buy 0.12 SOL"))
    assert srs.small_climb(row(climb_seen="True", climb_avg_buy="0.29"))
    assert not srs.small_climb(row(climb_seen="True", climb_avg_buy="0.31"))
    assert not srs.small_climb(row(climb_seen="", climb_avg_buy="0.1"))     # an unmeasured climb isn't skipped
    assert srs.result(row(policy_ret_pct="3.5", ret_pct="-2")) == 3.5
    assert srs.result(row(ret_pct="-2")) == -2.0 and srs.result(row()) is None
    assert srs.buyable(row(decision="slots full", ret_pct="1")) and not srs.buyable(row(decision="slots full"))


def test_study_periods_buckets_and_intervals():
    assert srs.period_of(row(time_utc="2026-09-25 21:40:50")) == "P0 Sept 25 - Oct 1"
    assert srs.period_of(row(time_utc="2026-10-08 23:59:59")) == "F1 Oct 2-8"
    assert srs.period_of(row(time_utc="2026-10-09 00:00:00")) == "F2 Oct 9-16"
    assert srs.period_of(row(time_utc="2026-10-17 00:00:00")) is None      # nothing after Oct 16 is read
    assert [srs.below_bucket(row(below_peak_pct=b)) for b in ("0", "4.9", "9.9", "14.99")] == \
        ["0%", "0-5%", "5-10%", "10-15%"]
    assert [srs.age_bucket(row(age_min=a)) for a in ("59", "179", "359", "700", "")] == \
        ["< 1 h", "1-3 h", "3-6 h", "6-12 h", "unknown"]
    m, lo, hi = srs.mean_ci([1.0, 2.0, 3.0, 4.0], boot=500)
    assert m == 2.5 and lo <= 2.5 <= hi and lo >= 1.0 and hi <= 4.0
    d, dl, dh = srs.diff_ci([10.0] * 20, [0.0] * 20, boot=200)
    assert (d, dl, dh) == (10.0, 10.0, 10.0)                                 # no spread, no interval


def test_study_runs_on_a_small_export(tmp_path):
    rows = [row(mint=f"S{i}", decision="small-buy climb: average buy 0.1 SOL", ret_pct="20", climb_seen="True",
                climb_avg_buy="0.1") for i in range(6)]
    rows += [row(mint=f"K{i}", decision="bought", policy_ret_pct="-5", climb_seen="True", climb_avg_buy="0.8",
                 below_peak_pct="12", age_min="400") for i in range(6)]
    rows += [row(mint="N", decision="never reached 85%"), row(mint="A", decision="slots full", ret_pct="1")]
    path = tmp_path / "shadow.csv"
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    text = "\n".join(srs.run(path))
    assert "14 triggers, 13 with a replay result, 7 the bot's own look could buy" in text
    # A's climb was never measured, so the small-buy comparison leaves it out: 6 skipped of 12 measured
    assert "skips 6 of 12 (50% of the volume)" in text and "the skip COSTS" in text
    assert "10-15%:    6 buys" in text and "6-12 h:    6 buys" in text
    assert "slots full: 1 triggers (1 scored)" in text
