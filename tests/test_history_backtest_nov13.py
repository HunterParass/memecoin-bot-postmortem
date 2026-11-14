"""The old-history backtest (research/history_backtest.py, Ideas #400): the blinding guard, the SQL's bounds, the
bars, and the paper system's own ShadowBook scoring synthetic Dune rows end to end. No network."""

import asyncio
import gzip
import importlib.util
import json
import re
import sys
from pathlib import Path

import pytest

RESEARCH = Path(__file__).resolve().parent.parent / "research"
sys.path.insert(0, str(RESEARCH))
spec = importlib.util.spec_from_file_location("history_backtest", RESEARCH / "history_backtest.py")
hb = importlib.util.module_from_spec(spec)
spec.loader.exec_module(hb)
G = hb.GRAD_PRICE_SOL


def test_no_day_reaches_the_blind():
    lo, d0, d1, hi = hb.window("2026-10-16")
    assert hi <= hb.BLIND_FROM and d1 == hb.LAST_TRIGGER < d0 + hb.DAY
    with pytest.raises(hb.Blinded):
        hb.window("2026-10-17")
    with pytest.raises(hb.Blinded):
        hb.window("2026-11-01")
    with pytest.raises(ValueError):
        hb.window("2026-07-20")                       # before BOOST began
    for day in ("2026-07-21", "2026-08-31", "2026-10-16"):
        sql = hb.day_sql(day, 0.60, 0.85)
        stamps = re.findall(r"TIMESTAMP '([0-9: -]+)'", sql)
        assert stamps and all(s < "2026-10-17 00:00:01" for s in stamps), day
        assert hb.PUMP_PROGRAM in sql and hb.PUMP_AMM_PROGRAM in sql and "block_month IN (DATE '" in sql
    assert hb.main(["fetch", "--day", "2026-10-20"]) == 1    # refused before any request


def test_the_graduation_minute_merges_curve_and_pool():
    bars = hb.merged([[60.0, 2.0, 3.0, 1.5, 2.5, 4.0, True], [60.0, 1.0, 2.0, 0.5, 1.8, 6.0, False],
                      [0.0, 1.0, 1.0, 1.0, 1.0, 1.0, False]])
    assert bars == [[0.0, 1.0, 1.0, 1.0, 1.0, 1.0, False], [60.0, 1.0, 3.0, 0.5, 2.5, 10.0, True]]


def bars(prices: dict[float, tuple[float, bool]], step: float) -> list[dict]:
    """Dune rows ('m' or 's') from a price a time: one bar a `step`."""
    by: dict[tuple[float, bool], list[float]] = {}
    for ts, (px, pool) in sorted(prices.items()):
        by.setdefault((ts - ts % step, pool), []).append(px)
    kind = "m" if step == 60 else "s"
    return [{"kind": kind, "mint": None, "ts": b, "pool": pool, "o": xs[0], "h": max(xs), "l": min(xs), "c": xs[-1],
             "vol": 0.5 * len(xs), "n": len(xs)} for (b, pool), xs in sorted(by.items())]


def coin_rows(mint: str, t60: float, graduates: bool) -> list[dict]:
    """A coin first at 62% at t60 (14:00 UTC), at 86% a minute later and held there; a graduate completes at t60 +
    6 min and its pool is at 1.3x at once and 2x by the sale; the other sinks to 40% from t85 + 3 min and stays."""
    prices: dict[float, tuple[float, bool]] = {}
    t85 = t60 + 60.0
    g = t60 + 360.0 if graduates else None
    for s in range(-900, int(6.2 * 3600), 5):
        ts = t60 + s
        if s < 0:
            px = 0.55 * G
        elif ts < t85:
            px = 0.62 * G
        elif g is not None and ts < g:
            px = 0.86 * G + (ts - t85) / (g - t85) * 0.14 * G
        elif g is not None:
            px = min(2.0, 1.3 + (ts - g) / 300 * 0.7) * G if ts < g + 1800 else 0.8 * G
        else:
            px = 0.86 * G if ts < t85 + 180 else max(0.40 * G, 0.86 * G - (ts - t85 - 180) / 600 * 0.46 * G)
        prices[ts] = (px, g is not None and ts >= g)
    rows = [{"kind": "c", "mint": mint, "ts": t60, "pool": False, "o": 0.62 * G, "vol": 42.0, "n": 30,
             "created": t60 - 1800, "t85": t85, "g": g}]
    minutes = {ts: v for ts, v in prices.items() if t60 - 900 <= ts < t85 + 245 * 60}
    hi = g + 420 if g is not None else t85 + 900
    secs = {ts: v for ts, v in prices.items() if t85 - hb.SEC_LEAD_S <= ts < hi}
    for r in bars(minutes, 60) + bars(secs, 1):
        r["mint"] = mint
        rows.append(r)
    return rows


def test_the_paper_systems_own_replay_scores_the_history(tmp_path):
    t60 = hb.utc("2026-08-04") + 14 * 3600
    path = tmp_path / "day_2026-08-04.json.gz"
    path.write_bytes(gzip.compress(json.dumps(coin_rows("GRADxxxxxxxx", t60, True)
                                              + coin_rows("DEADxxxxxxxx", t60 + 600, False)).encode()))
    coins, minutes, seconds = hb.load_days([path])
    assert set(coins) == {"GRADxxxxxxxx", "DEADxxxxxxxx"} and coins["GRADxxxxxxxx"]["g"] == t60 + 360
    book, store = asyncio.run(hb.replay(coins, minutes, seconds, str(tmp_path / "j.db")))
    rows = {r["day"] + str(r["grad"]): r for r in hb.scored(book)}
    store.conn.close()
    grad, dead = rows["2026-08-04True"], rows["2026-08-04False"]
    assert grad["ret"] > 50 and dead["ret"] < -30           # sold into the doubling pool; the 2 h curve sale at 40%
    assert not grad["busy"] and len(rows) == 2
    lines = hb.week_lines(list(rows.values()), {"2026-08-04": 2})
    assert lines[1].startswith("2026-08-03") and " 2 " in lines[1] and lines[-1].endswith("2")


def test_a_trigger_older_than_the_rules_12_hours_is_not_one():
    c = {"t60": 100_000.0, "px60": 0.62 * G, "created": 100_000.0 - 13 * 3600, "tape_vol": 1.0, "tape_n": 1}
    assert hb.trigger_of("OLD", c) is None
    c["created"] = 100_000.0 - 3600
    t = hb.trigger_of("NEW", c)
    assert abs(t.frac - 0.62) < 1e-9 and t.features["tape_src"] == "dune" and t.features["rule_check"] == "pass"


def test_rows_the_data_couldnt_order_still_load_nov14():
    """The v2 dataset leaves some rows' place in their block empty (thousands a file): a bar's open or close, or a
    coin's first price at 60%, could come through empty. They load (the bar's other end, else its low; the watch
    level), and a bar with no high or low is left out."""
    assert hb.bar_of({"ts": 60, "o": None, "h": 3.0, "l": 1.0, "c": 2.0, "vol": 1, "pool": False})[1] == 2.0
    assert hb.bar_of({"ts": 60, "o": None, "h": 3.0, "l": 1.0, "c": None, "vol": 1, "pool": False})[1:5] == \
        [1.0, 3.0, 1.0, 1.0]
    assert hb.bar_of({"ts": 60, "o": 1.0, "h": None, "l": 1.0, "c": 1.0}) is None
    rows = [{"kind": "c", "mint": "M", "ts": 1000.0, "o": None, "vol": 3.0, "n": 2, "created": 900.0, "t85": None,
             "g": None},
            {"kind": "m", "mint": "M", "ts": 960.0, "pool": False, "o": None, "h": 2.0, "l": 1.0, "c": None, "vol": 1}]
    import gzip as gz
    import json as js
    import tempfile
    path = Path(tempfile.mkdtemp()) / "day_2026-09-01.json.gz"
    path.write_bytes(gz.compress(js.dumps(rows).encode()))
    coins, minutes, _ = hb.load_days([path])
    assert abs(coins["M"]["px60"] / G - 0.60) < 1e-9 and minutes["M"][0][1] == 1.0


def test_the_scanner_only_sees_a_coin_a_look_finds_in_range_nov15():
    """A look every 5 s: a coin that sits between 60% and 97% is seen at the first look after its first 60% trade; one
    that jumps from under 60% past 97% between looks, or graduates between them, is never a trigger."""
    t60 = 1_000_003.0
    slow = {"t60": t60, "px60": 0.61 * G, "t85": t60 + 900, "g": None}
    assert hb.sighting(slow, None) == (1_000_005.0, 0.61 * G)
    secs = [[t60 - 10, 0, 0, 0, 0.5 * G, 1, False], [t60, 0, 0, 0, 0.99 * G, 1, False],
            [t60 + 3, 0, 0, 0, 1.0 * G, 1, False], [t60 + 4, 0, 0, 0, 1.3 * G, 1, True]]
    jump = {"t60": t60, "px60": 0.99 * G, "t85": t60, "g": t60 + 3}
    assert hb.sighting(jump, secs) is None
    secs2 = [[t60, 0, 0.70 * G, 0, 0.70 * G, 1, False], [t60 + 6, 0, 0.90 * G, 0, 0.90 * G, 1, False]]
    seen = {"t60": t60, "px60": 0.70 * G, "t85": t60 + 6, "g": None}
    assert hb.sighting(seen, secs2) == (1_000_005.0, 0.70 * G)
    # judged once: first found at 98%, it is out for good, even when it is back at 90% at the next look
    secs3 = [[t60, 0, 0.98 * G, 0, 0.98 * G, 1, False], [t60 + 6, 0, 0.90 * G, 0, 0.90 * G, 1, False]]
    assert hb.sighting({"t60": t60, "px60": 0.98 * G, "t85": t60, "g": None}, secs3) is None
    # a spike to 95% that is back at 70% by the look: 26% under its high, out (the scanner's max_below_peak_pct)
    secs4 = [[t60, 0, 0.95 * G, 0, 0.95 * G, 1, False], [t60 + 1, 0, 0.95 * G, 0, 0.70 * G, 1, False]]
    assert hb.sighting({"t60": t60, "px60": 0.95 * G, "t85": t60, "g": None}, secs4) is None
