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


def test_the_busiest_pools_page_on_past_pump_funs_and_each_pool_is_scanned_once(monkeypatch):
    """Nov 6's live scan: pump.fun's venues and stable pairs filled 32 of the top 40, leaving 8 pools; the probe now
    pages on until 40 remain, leaves out pump.fun's coins on other venues, and scans a token's pool that is also among
    the busiest once."""
    sys_path_probe = RESEARCH / "mechanical_flows_probe.py"
    spec = importlib.util.spec_from_file_location("mfp_test", sys_path_probe)
    mf = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mf)

    def pool(i, dex="raydium", base=None):
        return {"attributes": {"address": f"POOL{i}", "name": f"T{i} / SOL", "reserve_in_usd": "1000"},
                "relationships": {"base_token": {"data": {"id": f"solana_{base or f'T{i}'}"}},
                                  "quote_token": {"data": {"id": f"solana_{mf.SOL}"}}, "dex": {"data": {"id": dex}}}}

    calls = []

    def gt(path):
        calls.append(path)
        if path.startswith("/pools?page="):
            page = int(path.split("=")[1].split("&")[0])
            return {"data": [pool(page * 100 + i, "pumpswap" if i % 5 else "raydium",
                                  "COINpump" if (page, i) == (1, 5) else None) for i in range(20)]}
        if path.startswith("/tokens/"):
            return {"data": [pool(100, base="TOK"), pool(999, base="TOK")]}
        return {"data": []}

    monkeypatch.setattr(mf, "gt", gt)
    rows = mf.scan_rows(["TOK"], 10)
    assert sum(c.startswith("/pools?page=") for c in calls) == 3      # 4 non-pump pools a page: 3 pages for 10
    addresses = [r["pool"] for r in rows]
    assert len(addresses) == len(set(addresses)) == 11                # 10 busiest + POOL999 (POOL100 already in)
    assert "POOL105" not in addresses                                 # a graduated pump.fun coin on Raydium


def test_a_dca_order_matches_by_gap_and_size(tmp_path, monkeypatch):
    """REVIEW14 (Nov 8): the frozen text matches gap AND size; a USDC-funded order's size is in dollars."""
    monkeypatch.setattr(a1, "OUT", tmp_path)
    usdc = "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"
    scan(tmp_path, ts(2026, 11, 9), 300.0)
    scan(tmp_path, ts(2026, 11, 16), 300.0, dca=[{"outm": "XYZ", "inm": usdc, "per": 290_000_000, "freq": 58},   # $290
                                                {"outm": "XYZ", "inm": usdc, "per": 900_000_000, "freq": 60},   # $900
                                                {"outm": "XYZ", "inm": "SOLMINT", "per": 5, "freq": 61}])     # gap only
    assert a1.candidates(a1.scans())[0]["dca_like"] == 2


def test_the_scan_records_each_regular_wallets_sells(monkeypatch):
    """REVIEW15 (Nov 8): from the first scan, a regular buyer's sells in the same prints are kept (count, USD)."""
    spec = importlib.util.spec_from_file_location("mfp_sells", RESEARCH / "mechanical_flows_probe.py")
    mf = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mf)
    pool = {"attributes": {"address": "P1", "name": "X / SOL", "reserve_in_usd": "100000"},
            "relationships": {"base_token": {"data": {"id": "solana_TOK"}}, "quote_token": {"data": {"id": "solana_Q"}},
                              "dex": {"data": {"id": "raydium"}}}}
    trades = [{"attributes": {"block_timestamp": f"2026-11-09T00:{i:02d}:00Z", "kind": "buy", "tx_from_address": "W",
                              "volume_in_usd": "300"}} for i in range(12)]
    trades += [{"attributes": {"block_timestamp": "2026-11-09T00:30:00Z", "kind": "sell", "tx_from_address": "W",
                               "volume_in_usd": "250"}}]

    def gt(path):
        return {"data": [pool]} if path.startswith("/tokens/") else {"data": trades}

    monkeypatch.setattr(mf, "gt", gt)
    w = mf.scan_rows(["TOK"], 0)[0]["regular"][0]
    assert (w["buys"], w["sells"], w["sell_usd"]) == (12, 1, 250.0)
