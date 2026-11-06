"""research/source_population_check.py (Nov 6): the board's triggers against the chain's, by what they are only. It
must never print a result: the trades' returns, exits and graduations stay unread (the blinding rules)."""

import importlib.util
from dataclasses import asdict
from pathlib import Path

from memebot.portfolio.store import Store

from .test_report_audit_oct11 import shadow

RESEARCH = Path(__file__).resolve().parent.parent / "research"
spec = importlib.util.spec_from_file_location("source_population_check", RESEARCH / "source_population_check.py")
pc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pc)
DAY = 1793404800.0   # 2026-10-31 00:00 UTC


def test_counts_and_shares_by_source_and_no_result(tmp_path, capsys):
    store = Store(str(tmp_path / "j.db"))
    rows = []
    for i in range(6):
        t = shadow(i, DAY + i * 3600, 123.45 if i % 2 else -67.89, reason="sold into BOOST")
        t.features.update(scan_source="chain" if i < 4 else "board", age_min=None if i < 2 else 30.0,
                          below_peak_pct=0.0 if i < 3 else 12.0, mayhem=False)
        rows.append(asdict(t))
    store.shadow_upsert(rows)
    store.conn.close()
    assert pc.main(["--db", str(tmp_path / "j.db"), "--since", "2026-10-31"]) == 0
    out = capsys.readouterr().out
    chain = pc.summary(pc.from_journal(str(tmp_path / "j.db"), DAY)["chain"])
    assert chain["triggers"] == 4 and chain["age_unknown"] == 0.5 and chain["below_zero"] == 0.75
    assert "since 10-31 (chain)" in out and "F (board)" in out
    for leak in ("123", "67.8", "BOOST sold", "sold into", "graduated"):
        assert leak not in out
    f = pc.summary(pc.from_f())
    # F: Oct 2-16 (Oct 15 had no scans); the board never triggers a coin over 12 h
    assert f["days"] == 14 and f["age_over_12h"] == 0.0
