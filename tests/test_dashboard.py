"""`memebot dashboard` (Ideas #305): read-only by construction, the engine's price ticks, the data the page draws."""

import json
import sqlite3
import threading
import urllib.error
import urllib.request
from pathlib import Path

import pytest

from memebot.config import Config
from memebot.dashboard import data, demo
from memebot.dashboard.server import Dashboard, serve
from memebot.models import Position, Stage
from memebot.portfolio.store import Store
from memebot.strategy.boost import GRAD_PRICE_SOL

STATIC = Path(__file__).resolve().parents[1] / "memebot" / "dashboard" / "static"
NOW = 1_791_700_000.0


@pytest.fixture()
def journal(tmp_path):
    return demo.build(tmp_path / "j.db", NOW)


def test_the_journal_is_opened_read_only(journal, tmp_path):
    journal.close()
    ro = data.open_journal(tmp_path / "j.db")
    with pytest.raises(sqlite3.OperationalError):
        ro.conn.execute("INSERT INTO kv(key, value) VALUES ('x', '1')")
    ro.close()


def test_live_and_summary_on_a_journal(journal, tmp_path):
    p = Position(mint="M" * 44, symbol="<img src=x onerror=alert(1)>", strategy="boost", stage=Stage.MIGRATED,
                 entry_price_usd=1.0, entry_sol=0.05, tokens=0.05 / (0.9 * GRAD_PRICE_SOL), opened_at=NOW - 100)
    p.migrated_at = NOW - 40
    journal.upsert_position(p)
    journal.ticks_put([(p.mint, NOW - 100 + k, (0.9 + k / 1000) * GRAD_PRICE_SOL, 1.0, "test") for k in range(100)])
    journal.close()
    store = data.open_journal(tmp_path / "j.db")
    cfg = Config()
    cfg.exit_overrides.boost = {"boost_hybrid_at_s": 30.0}
    out = data.live(store, cfg, NOW)
    [lane] = [x for x in out["positions"] if x["mint"] == p.mint]
    assert lane["symbol"] == p.symbol                     # passed on as text: the page never inserts it as HTML
    assert lane["entry_px"] / GRAD_PRICE_SOL == pytest.approx(0.9)
    assert lane["gain_pct"] == pytest.approx((0.999 / 0.9 - 1) * 100, rel=1e-3)
    assert lane["hybrid_at"] == pytest.approx(NOW - 10) and lane["sale_at"] == pytest.approx(NOW + 260)
    assert len(lane["ticks"]) == 100 and lane["ticks"][0][0] == pytest.approx(0.0)
    assert out["closed"] and all("ticks" in c for c in out["closed"]) and out["feed"]
    json.dumps(out, allow_nan=False)
    s = data.summary(store, cfg, NOW)
    assert s["since_start"]["start_sol"] == 0.8 and s["since_start"]["banked_sol"] == pytest.approx(0.06)
    assert len(s["daily"]) == 14 and s["equity"] and s["boost"]["trades_7d"] > 0
    assert s["boost"]["size_lines"][0].startswith("Size:")
    # the result since the start counts the vault and matches the trades: equity + banked - start = their P&L
    assert s["since_start"]["made_sol"] == pytest.approx(s["all_time"]["pnl_sol"], abs=1e-6)
    store.close()


def test_an_older_journal_without_price_ticks_still_shows(tmp_path):
    path = tmp_path / "old.db"
    Store(path).close()
    con = sqlite3.connect(path)
    con.execute("DROP TABLE price_ticks")
    con.commit()
    con.close()
    store = data.open_journal(path)
    out = data.live(store, Config(), NOW)
    assert out["positions"] == [] and out["bot_seen_at"] is None
    store.close()


async def test_the_engine_records_held_coins_prices_for_the_dashboard():
    from .test_hybrid_audit import Pools, graduated, hybrid_engine

    eng, market, clock = hybrid_engine()
    a = graduated(eng, clock, "AAA", since=5.0)
    a.pair_address = "PoolA"
    eng.pool_prices = Pools({"AAA": GRAD_PRICE_SOL * 0.98})
    await eng.fast_exits_once()
    clock.advance(0.5)
    await eng.fast_exits_once()          # within a second: not a second tick
    clock.advance(1.0)
    await eng.fast_exits_once()
    clock.advance(1.0)
    await eng.fast_exits_once()          # each pass writes what the passes before it kept (this one's waits)
    rows = eng.store.query("SELECT mint, price_sol, src FROM price_ticks")
    assert [r["mint"] for r in rows] == ["AAA"] * 2
    assert rows[0]["price_sol"] == pytest.approx(GRAD_PRICE_SOL * 0.98)


def _get(url, method="GET"):
    req = urllib.request.Request(url, method=method)
    op = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        r = op.open(req, timeout=5)
        return r.status, dict(r.headers), r.read()
    except urllib.error.HTTPError as exc:
        return exc.code, dict(exc.headers), exc.read()


def test_the_server_is_read_only_and_serves_the_page(journal, tmp_path):
    journal.close()
    dash = Dashboard(Config(), tmp_path / "j.db", demo=True, clock=lambda: NOW)
    server = serve(dash, "127.0.0.1", 0)
    port = server.server_address[1]
    t = threading.Thread(target=server.serve_forever, daemon=True)
    t.start()
    try:
        base = f"http://127.0.0.1:{port}"
        code, headers, body = _get(base + "/")
        assert code == 200 and b"/app.js" in body
        assert "script-src 'self'" in headers["Content-Security-Policy"] and headers["X-Content-Type-Options"] == "nosniff"
        code, _, body = _get(base + "/api/live")
        assert code == 200 and json.loads(body)["demo"] is True
        code, _, body = _get(base + "/api/summary")
        assert code == 200 and "since_start" in json.loads(body)
        for method in ("POST", "PUT", "DELETE"):
            assert _get(base + "/api/live", method)[0] == 405
        assert _get(base + "/nothing-here")[0] == 404
    finally:
        server.shutdown()
        server.server_close()
        dash.close()


def test_the_page_never_inserts_data_as_html():
    """Coin names come from strangers on pump.fun: the page builds every node with textContent/createTextNode."""
    js = (STATIC / "app.js").read_text()
    for risky in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval(", "new Function"):
        assert risky not in js, risky
    html = (STATIC / "index.html").read_text()
    assert "<script>" not in html and "onclick" not in html   # no inline script: the CSP allows only app.js


def test_the_demo_moves_open_coins(tmp_path):
    path = tmp_path / "d.db"
    demo.build(path, NOW).close()
    live = demo.LiveDemo(path)
    live.start()
    try:
        import time

        for _ in range(40):
            store = data.open_journal(path)
            opened = data.live(store, Config(), time.time())["positions"]
            store.close()
            if opened and all(p["ticks"] for p in opened):
                break
            time.sleep(0.1)
        assert opened and all(p["ticks"] for p in opened)
    finally:
        live.stop.set()
        live.join(5)


def test_trades_trade_insights_and_settings(journal, tmp_path):
    journal.close()
    store = data.open_journal(tmp_path / "j.db")
    cfg = Config()
    cfg.exit_overrides.boost = {"boost_hybrid_at_s": 30.0}
    ts = data.trades(store, 50)
    assert ts and all(t["id"] for t in ts) and ts[0]["closed_at"] >= ts[-1]["closed_at"]
    one = data.trade(store, cfg, ts[0]["id"], NOW)
    assert one["status"] == "closed" and one["ticks"] and one["exit_px"] == one["ticks"][-1][1]
    assert data.trade(store, cfg, "no-such-id", NOW) is None
    ins = data.insights(store, cfg, NOW)
    assert ins["rows"] and ins["exits"] and ins["findings"] and set(ins["laggards"]) == {"10", "30"}
    kinds = {e["kind"] for e in ins["exits"]}
    assert "hybrid" in kinds and abs(sum(e["share_of_losses"] for e in ins["exits"]) - 1) < 1e-9
    json.dumps(ins, allow_nan=False)
    labels = {r["label"]: r["value"] for r in data.bot_settings(cfg)}
    assert labels["30 s check"].startswith("at 30 s") and labels["Mode"] == "paper"
    assert data.latest_equity(store) > 0
    store.close()


def test_trade_size_note_says_what_a_trade_comes_to():
    cfg = Config()
    cfg.risk.risk_per_trade_pct, cfg.strategies.boost.sizing_stop_pct = 0.6, 30   # 2% of equity a trade
    cfg.risk.min_position_sol, cfg.risk.max_position_sol = 0.04, 0.12
    notes = {r["label"]: r["note"] for r in data.bot_settings(cfg, 0.8)}
    assert "0.016 SOL" in notes["Trade size"] and "paper buys 0.04 SOL (5.0% of equity)" in notes["Trade size"]
    cfg.mode = "live"
    assert "the bot skips the trade" in data.trade_size_note(cfg, 0.02, 0.8)
    assert data.trade_size_note(cfg, 0.02, 5.0).startswith("0.100 SOL a trade at today's 5.000 SOL;")
    assert data.trade_size_note(cfg, 0.02, 10.0).startswith("0.120 SOL a trade at today's 10.000 SOL (capped")
    assert data.trade_size_note(cfg, 0.02, None).startswith("risk_per_trade_pct")


def test_the_new_routes(journal, tmp_path):
    journal.close()
    dash = Dashboard(Config(), tmp_path / "j.db", clock=lambda: NOW)
    server = serve(dash, "127.0.0.1", 0)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        base = f"http://127.0.0.1:{server.server_address[1]}"
        code, _, body = _get(base + "/api/trades?limit=5")
        trades = json.loads(body)["trades"]
        assert code == 200 and len(trades) == 5
        code, _, body = _get(base + "/api/trade?id=" + trades[0]["id"])
        assert code == 200 and json.loads(body)["ticks"]
        assert _get(base + "/api/trade?id=x%27%20OR%201%3D1")[0] == 400     # not an id: refused before any query
        assert _get(base + "/api/trade?id=nothing")[0] == 404
        code, _, body = _get(base + "/api/insights")
        assert code == 200 and json.loads(body)["findings"]
        code, _, body = _get(base + "/api/config")
        assert code == 200 and json.loads(body)["settings"]
    finally:
        server.shutdown()
        server.server_close()
        dash.close()
