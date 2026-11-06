"""Screen A1 (research/a1_screen.py, Nov 6): the frozen candidate rule over weekly scans, the DCA flag, and one
verdict on or after Jan 4, 2027 (kept, then repeated). No network: scans are written by hand."""

import importlib.util
import json
from datetime import datetime, timezone
from pathlib import Path

RESEARCH = Path(__file__).resolve().parent.parent / "research"
spec = importlib.util.spec_from_file_location("a1_screen", RESEARCH / "a1_screen.py")
a1 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(a1)


def ts(y, m, d):
    return datetime(y, m, d, 0, 30, tzinfo=timezone.utc).timestamp()


def scan(path, at, wallet_usd, buys=12, dca=()):
    pool = {"pool": "POOL1", "name": "XYZ / SOL", "token": "XYZ", "reserve": 100_000.0, "prints": 300, "span_h": 3.0,
            "repeat": 4, "regular": [{"wallet": "W" * 44, "buys": buys, "gap_s": 60.0, "usd": wallet_usd,
                                      "sum_usd": wallet_usd * buys, "cv_gap": 0.2, "cv_usd": 0.1}]}
    path.joinpath(f"scan_{datetime.fromtimestamp(at, tz=timezone.utc):%Y-%m-%d}.json").write_text(
        json.dumps({"at": at, "pools": [pool], "dca_live": list(dca)}))


def test_a_candidate_needs_the_numbers_in_two_scans_and_the_verdict_waits_for_jan_4(tmp_path, monkeypatch):
    monkeypatch.setattr(a1, "OUT", tmp_path)
    scan(tmp_path, ts(2026, 11, 9), 300.0)                      # 0.3% of the reserve, 12 buys: one scan only
    assert a1.candidates(a1.scans()) == []
    scan(tmp_path, ts(2026, 11, 16), 300.0, dca=[{"outm": "XYZ", "inm": "U", "per": 1, "freq": 55}])
    found = a1.candidates(a1.scans())
    assert len(found) == 1 and found[0]["scans"] == 2 and found[0]["dca_like"] == 1
    out = a1.read(ts(2026, 12, 1))
    assert "1 candidates" in out and "not read yet" in out and not (tmp_path / "verdict.json").exists()
    out = a1.read(ts(2027, 1, 4))
    assert "A1 VERDICT: FOUND" in out and json.loads((tmp_path / "verdict.json").read_text())["verdict"] == "FOUND"
    assert "A1 VERDICT (kept 2027-01-04): FOUND" in a1.read(ts(2027, 2, 1))


def test_small_or_irregular_buyers_are_not_candidates(tmp_path, monkeypatch):
    monkeypatch.setattr(a1, "OUT", tmp_path)
    for d in (9, 16, 23):
        scan(tmp_path, ts(2026, 11, d), 100.0)                  # 0.1% of the reserve: too small
    assert a1.candidates(a1.scans()) == []
    assert "A1 VERDICT: NONE" in a1.read(ts(2027, 1, 5))


def test_a_scan_with_no_answers_is_not_saved(tmp_path, monkeypatch):
    import sys
    import types

    fake = types.SimpleNamespace(
        scan_rows=lambda mints, top: [{"pool": "P", "name": "N", "token": "T", "reserve": 1.0, "prints": 0,
                                       "span_h": 0.0, "repeat": 0, "regular": []}],
        dca_rows=lambda path: [], dca_live=lambda rows, now: [])
    monkeypatch.setitem(sys.modules, "mechanical_flows_probe", fake)
    monkeypatch.setattr(a1, "OUT", tmp_path)
    assert a1.record(ts(2026, 11, 9)) is None and not list(tmp_path.glob("scan_*.json"))
    fake.scan_rows = lambda mints, top: [{"pool": "P", "name": "N", "token": "T", "reserve": 1.0, "prints": 300,
                                          "span_h": 2.0, "repeat": 0, "regular": []}]
    path = a1.record(ts(2026, 11, 9))
    assert path.name == "scan_2026-11-09.json" and json.loads(path.read_text())["dca_ok"] is False
    assert "couldn't be read on 2026-11-09" in a1.read(ts(2026, 11, 10))
