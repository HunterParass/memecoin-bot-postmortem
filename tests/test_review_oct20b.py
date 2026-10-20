"""The fourth outside review (Oct 20, the diff d8078fd..d6fb95b): the certification, the read-once records, the
research studies' plumbing and the live recordings, each finding checked and fixed."""

import asyncio
import importlib.util
import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path

import pytest

from memebot.analysis.entities import UNKNOWN, FunderTracer
from memebot.config import Config
from memebot.portfolio.store import Store
from memebot.risk.costs import CostModel
from memebot.strategy.boost import ShadowBook
from memebot.strategy.certify import SCORING_WAIT_S, final_result, scored_days

from .test_report_audit_oct11 import shadow
from .test_review_oct19b import SlowRpc

DAY = datetime(2026, 10, 20, tzinfo=timezone.utc).timestamp()


def scored_book(tmp_path):
    cfg = Config()
    cfg.strategies.boost.skip_hours_utc = []
    store = Store(str(tmp_path / "j.db"))
    book = ShadowBook(cfg.strategies.boost, store, costs=CostModel(cfg.execution), hybrid_at_s=30.0,
                      record_api=object())
    for d in range(3):
        for k in range(4):
            t = shadow(100 * d + k, DAY + d * 86400 + 8 * 3600 + k * 600, 10.0)
            t.entry_price = 1e-7
            t.policy_key, t.policy_src, t.policy_ret_pct = book.policy_key, "ticks", 10.0
            if d == 1:   # day 2: the hybrid still scored on 1-minute candles, flattering (+50 against a +10 fixed sale)
                t.policy_src, t.policy_ret_pct = "candles", 50.0
            book.trades.append(t)
    book._persist(book.trades)
    return book, store


def test_the_reports_score_stops_where_the_ledger_still_waits(tmp_path):
    """Finding 3: scored_days added the days the ledger was holding back for their final scores, and GO read them."""
    book, store = scored_book(tmp_path)
    test = {"j": 1, "start": DAY, "policy": "p"}
    soon = DAY + 3 * 86400 + 12 * 3600                    # day 2 ended 36 h ago: its scores may still change
    days, _ = scored_days(book, store, test, soon)
    assert [c.day for c in days] == ["2026-10-20"]
    later = DAY + 2 * 86400 + SCORING_WAIT_S + 3600     # past the wait: day 2 counts, its candle hybrids as fixed sales
    days, _ = scored_days(book, store, test, later)
    assert [c.day for c in days] == ["2026-10-20", "2026-10-21", "2026-10-22"]
    assert days[1].s == days[0].s                         # +10 each, never the candle hybrid's +50


def test_a_candle_hybrid_counts_its_fixed_sale(tmp_path):
    book, _ = scored_book(tmp_path)
    t = next(t for t in book.trades if t.policy_src == "candles")
    assert book.result(t) == 50.0 and final_result(book, t) == 10.0
    t.tick_ret_pct = 12.0
    assert final_result(book, t) == 12.0                  # the fixed sale second by second, where replayed
    u = next(t for t in book.trades if t.policy_src == "ticks")
    assert final_result(book, u) == book.result(u)


# ---------------------------------------------------------------- finding 5: the read-once records

def research(name):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).resolve().parent.parent / "research" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


registry = research("registry")


def test_a_damaged_record_stops_the_reading_instead_of_being_skipped(tmp_path):
    rec = tmp_path / "v.json"
    registry.save(rec, "T", {"verdict": "no", "calls": {"T1": "no"}})
    with open(rec.with_suffix(".log"), "a", encoding="utf-8") as fh:
        fh.write('["M", {"calls": {"M1": "ADO')                  # a write cut short
    with pytest.raises(registry.RegistryError):
        registry.first(rec, "M")
    rec.with_suffix(".log").write_text("", encoding="utf-8")
    rec.write_text("{not json", encoding="utf-8")
    with pytest.raises(registry.RegistryError):
        registry.read(rec)


def test_verdicts_kept_only_in_the_json_are_copied_into_the_log_before_a_new_write(tmp_path):
    rec = tmp_path / "v.json"
    rec.write_text(json.dumps({"E": {"calls": {"E1": "no"}}}), encoding="utf-8")   # written before the log existed
    registry.save(rec, "T", {"calls": {"T1": "no"}})
    rec.unlink()                                                                 # the JSON lost: E survives
    assert registry.first(rec, "E") == {"calls": {"E1": "no"}} and registry.first(rec, "T")


def test_two_readings_at_once_cant_both_take_the_first_read(tmp_path):
    rec = tmp_path / "v.json"
    with registry.lock(rec):
        with pytest.raises(registry.RegistryError, match="another reading"):
            with registry.lock(rec):
                pass
    assert not rec.with_suffix(".lock").exists()
    rec.with_suffix(".lock").write_text("1 0\n")                  # left by a run that died hours ago
    old = time.time() - registry.LOCK_STALE_S - 60
    os.utime(rec.with_suffix(".lock"), (old, old))
    with registry.lock(rec):
        pass


def test_the_studies_need_the_config_to_exist(tmp_path, capsys):
    with pytest.raises(registry.RegistryError, match="no config"):
        registry.config_file(str(tmp_path / "missing.yaml"), tmp_path / "default.yaml")
    nt = research("night_test")
    assert nt.main(["--config", str(tmp_path / "missing.yaml")]) == 1
    assert "NOT READ: no config" in capsys.readouterr().out
    ng = research("nevergrad_entry_study")
    assert ng.verdict_record(str(tmp_path / "missing.yaml")) is None


def test_the_pace_study_runs_after_a_forward_check_was_kept(tmp_path, capsys):
    """Finding 11: a kept forward check has "from", not "end"; the ordinary run printed v["end"] for every record."""
    from .test_pace_week_study import journal
    pw = research("pace_week_study")
    db = tmp_path / "j.db"
    journal(db)
    rec = tmp_path / pw.VERDICT_FILE
    registry.save(rec, "P", {"verdict": "LEAD: freeze G <= 40", "end": "2026-10-16", "run_utc": "x"})
    registry.save(rec, "P_confirm", {"verdict": "NO", "from": "2026-10-17", "cut": 40.0, "run_utc": "y"})
    assert pw.main(["--db", str(db), "--config", str(tmp_path / "none.yaml")]) == 0
    out = capsys.readouterr().out
    assert "THE P_confirm VERDICT (first decisive run, y, from 2026-10-17): NO" in out


# ---------------------------------------------------------------- finding 12: a cancelled funder lookup

async def test_a_lookup_whose_callers_were_cancelled_still_keeps_what_it_found():
    store = Store(":memory:")
    tr = FunderTracer(store, SlowRpc())
    caller = asyncio.ensure_future(tr.funders(["W9"]))
    await asyncio.sleep(0.002)                            # the lookup has started (it takes 10 ms)...
    assert tr._inflight
    caller.cancel()                                       # ...when the buy that asked goes away
    await asyncio.sleep(0.05)                             # the shared lookup finishes on its own
    assert tr.cached(["W9"]) == {"W9": UNKNOWN}
