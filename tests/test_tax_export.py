"""`memebot tax-export` (Ideas #260): real trades valued in CAD from the fill's SOL/USD and the Bank of Canada's
daily USD/CAD. No network: the rate source is faked."""

import argparse
import csv
import datetime as dt

import pytest

from memebot.models import Fill, Position, PositionStatus, Side, Stage
from memebot.portfolio import tax
from memebot.portfolio.store import Store


def ts(day: str, hh: int = 12) -> float:
    return dt.datetime.fromisoformat(f"{day}T{hh:02d}:00:00+00:00").timestamp()


def closed_position(pid, mint, opened, closed, entry, realized, fees=0.001) -> Position:
    return Position(mint=mint, symbol=mint[:3], strategy="boost", stage=Stage.CURVE, entry_price_usd=0.001,
                    entry_sol=entry, tokens=1000.0, opened_at=opened, id=pid, realized_sol=realized, fees_sol=fees,
                    status=PositionStatus.CLOSED, closed_at=closed, exit_reason="sell into BOOST")


def journal(tmp_path, simulated=False):
    store = Store(tmp_path / "j.db")
    sim = simulated
    # a buy on Friday Oct 2, sold Saturday Oct 3 (no Bank of Canada rate that day: Friday's is used)
    store.trade(ts("2026-10-02"), None, "AAA", "boost", Fill(True, Side.BUY, "AAAmint", sol_amount=0.05,
                token_amount=1000.0, price_usd=0.0075, fees_sol=0.0007, signature="S1", simulated=sim),
                "buy", sol_usd=150.0)
    store.trade(ts("2026-10-03"), "P1", "AAA", "boost", Fill(True, Side.SELL, "AAAmint", sol_amount=0.06,
                token_amount=1000.0, price_usd=0.0096, fees_sol=0.0008, signature="S2", simulated=sim),
                "sell into BOOST", sol_usd=160.0)
    # a failed sale still paid its fee; an old row without sol_usd uses the fill's own price
    store.trade(ts("2026-10-05"), "P2", "BBB", "boost", Fill(False, Side.SELL, "BBBmint", fees_sol=0.0001,
                error="dropped", simulated=sim), "sell", sol_usd=155.0)
    store.trade(ts("2026-10-05", 13), None, "BBB", "boost", Fill(True, Side.BUY, "BBBmint", sol_amount=0.04,
                token_amount=500.0, price_usd=0.012, fees_sol=0.0005, signature="S3", simulated=sim), "buy")
    store.upsert_position(closed_position("P1", "AAAmint", ts("2026-10-02"), ts("2026-10-03"), 0.05, 0.06))
    return store


RATES = {"2026-09-28": 1.40, "2026-10-01": 1.42, "2026-10-02": 1.43, "2026-10-05": 1.45}


def fake_fetch(calls):
    def fetch(start, end):
        calls.append((start, end))
        return {d: r for d, r in RATES.items() if start <= d <= end}
    return fetch


def test_usdcad_takes_the_last_published_day_and_caches(tmp_path):
    calls, cache = [], {}
    got = tax.usdcad_for(["2026-10-03", "2026-10-04", "2026-10-05"], cache, fake_fetch(calls))
    assert got == {"2026-10-03": 1.43, "2026-10-04": 1.43, "2026-10-05": 1.45}   # the weekend: Friday's rate
    assert len(calls) == 1 and calls[0][0] == "2026-09-23"                       # fetched from 10 days before
    assert tax.usdcad_for(["2026-10-04"], cache, None) == {"2026-10-04": 1.43}   # offline: the cache
    assert tax.usdcad_for(["2026-12-31"], cache, None) == {"2026-12-31": None}   # nothing within 10 days


def test_export_values_real_trades_in_cad_and_leaves_paper_out(tmp_path):
    store = journal(tmp_path)
    calls = []
    ex = tax.build(store, 2026, fetch=fake_fetch(calls))
    assert [t["side"] for t in ex.transactions] == ["buy", "sell", "sell", "buy"]
    buy, sell, failed, old = ex.transactions
    assert buy["sol_cad"] == pytest.approx(150 * 1.43) and buy["value_cad"] == pytest.approx(0.05 * 150 * 1.43, abs=0.01)
    assert sell["usd_cad"] == 1.43                          # Saturday: Friday's rate
    assert failed["landed"] == "no (fee only)" and failed["sol_amount"] == 0 and failed["fees_cad"] != ""
    assert old["sol_usd"] == pytest.approx(0.012 * 500 / 0.04)   # no recorded SOL/USD: the fill's own price
    [p] = ex.positions
    assert p["result_sol"] == pytest.approx(0.01)
    assert p["cost_cad"] == pytest.approx(0.05 * 150 * 1.43, abs=0.01)
    assert p["proceeds_cad"] == pytest.approx(0.06 * 160 * 1.43, abs=0.01)    # valued on the sale day
    assert p["result_cad"] == pytest.approx(p["proceeds_cad"] - p["cost_cad"], abs=0.011)
    assert store.kv_get(tax.FX_KEY)["2026-10-02"] == 1.43   # cached for an offline run
    paper = tax.build(journal(tmp_path / "paper", simulated=True), 2026, fetch=fake_fetch([]))
    assert paper.transactions == [] and paper.positions == []
    marked = tax.build(journal(tmp_path / "paper2", simulated=True), 2026, include_paper=True, fetch=fake_fetch([]))
    assert len(marked.transactions) == 4 and {t["paper"] for t in marked.transactions} == {"yes"}


def test_export_files_and_the_command(tmp_path, monkeypatch, capsys):
    from memebot.cli import cmd_tax_export

    store = journal(tmp_path)
    store.close()
    monkeypatch.setattr(tax, "fetch_boc", fake_fetch([]))
    out = tmp_path / "out"
    cfg = tmp_path / "config.yaml"
    cfg.write_text("mode: paper\n", encoding="utf-8")
    rc = cmd_tax_export(argparse.Namespace(config=str(cfg), db=str(tmp_path / "j.db"), year=2026, out=str(out),
                                           include_paper=False, offline=False))
    assert rc == 0
    rows = list(csv.DictReader((out / "transactions.csv").open(encoding="utf-8")))
    assert len(rows) == 4 and rows[0]["signature"] == "S1"
    assert len(list(csv.DictReader((out / "positions.csv").open(encoding="utf-8")))) == 1
    text = (out / "summary.txt").read_text(encoding="utf-8")
    assert "not tax advice" in text and "3 landed" in text and "1 failed" in text and "Closed positions: 1" in text
    assert "Wrote" in capsys.readouterr().out
    # offline with nothing cached in another year: blank CAD cells and a note, no crash
    ex = tax.build(Store(tmp_path / "j.db"), 2025, fetch=None)
    assert ex.transactions == []
