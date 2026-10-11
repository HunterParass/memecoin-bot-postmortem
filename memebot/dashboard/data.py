"""What `memebot dashboard` shows, read from the bot's journal (Ideas #305). Read-only: the journal is opened with
SQLite's mode=ro, so nothing here can change it, and every number comes from what the bot already writes.

Two reads: `live` (every 2 s: the status line, the open coins with their price ticks, the closed trades, the
activity feed) and `summary` (every 30 s: the numbers that decide, the equity line, the daily results). Both
return plain JSON-safe dicts."""

from __future__ import annotations

import json
import math
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ..portfolio.store import Store
from ..strategy.boost import GRAD_PRICE_SOL, HYBRID_HOLD_X, break_even_grad

TICK_POINTS = 600          # most points a lane chart gets (downsampled evenly)
SPARK_POINTS = 60          # most points a closed trade's sparkline gets
CLOSED_ROWS = 40
FEED_ROWS = 60
QUIET_EVENTS = ("evaluation",)   # event kinds too frequent for the feed


def open_journal(path: str | Path) -> Store:
    """The journal, read-only (SQLite mode=ro): this process can't write to it whatever it runs."""
    store = Store.__new__(Store)
    store.path = str(path)
    uri = Path(path).resolve().as_uri() + "?mode=ro"
    store.conn = sqlite3.connect(uri, uri=True, timeout=2.0, check_same_thread=False)
    store.conn.row_factory = sqlite3.Row
    return store


def _num(x: Any) -> float | None:
    """A JSON-safe number (NaN and infinities become null: JSON has no such values)."""
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) else None


def _rows(store: Store, sql: str, params: tuple = ()) -> list[sqlite3.Row]:
    try:
        return store.query(sql, params)
    except sqlite3.OperationalError:   # a table an older bot hasn't created yet (price_ticks before Oct 11)
        return []


def _kv(store: Store, key: str) -> Any:
    try:
        return store.kv_get(key)
    except (sqlite3.OperationalError, ValueError):
        return None


def _thin(points: list, n: int) -> list:
    """At most n points, evenly spaced, the last one always kept."""
    if len(points) <= n:
        return points
    step = len(points) / n
    out = [points[int(i * step)] for i in range(n - 1)]
    out.append(points[-1])
    return out


def _ticks(store: Store, mint: str, start: float, end: float | None, n: int) -> list[list[float]]:
    """[seconds since `start`, price in SOL] for a coin between start and end."""
    rows = _rows(store, "SELECT ts, price_sol FROM price_ticks WHERE mint=? AND ts>=? AND ts<=? AND price_sol>0 "
                        "ORDER BY ts", (mint, start - 2, end if end is not None else 4e9))
    return _thin([[round(r["ts"] - start, 1), r["price_sol"]] for r in rows], n)


def _position(d: dict, store: Store, cfg, now: float) -> dict:
    """One open coin: what the lane needs."""
    ex = cfg.exits_for(d.get("strategy") or "boost")
    tokens = _num(d.get("tokens")) or 0.0
    entry_sol = _num(d.get("entry_sol")) or 0.0
    entry_px = entry_sol / tokens if tokens > 0 else None          # SOL a token we paid (the fill, slippage in)
    opened = _num(d.get("opened_at")) or now
    ticks = _ticks(store, d["mint"], opened, None, TICK_POINTS)
    last_px = ticks[-1][1] if ticks else None
    g = _num(d.get("migrated_at"))
    hybrid_at = _num(getattr(ex, "boost_hybrid_at_s", 0.0)) or 0.0
    sale_after = _num(getattr(ex, "boost_sell_after_s", 0.0)) or 0.0
    return {
        "mint": d["mint"], "symbol": str(d.get("symbol") or "?"), "strategy": d.get("strategy"),
        "stage": d.get("stage"), "opened_at": opened, "entry_sol": entry_sol, "entry_px": entry_px,
        "last_px": last_px, "last_tick_at": (opened + ticks[-1][0]) if ticks else None,
        "gain_pct": (last_px / entry_px - 1) * 100 if last_px and entry_px else None,
        "graduated_at": g, "hybrid_at": (g + hybrid_at) if g is not None and hybrid_at > 0 else None,
        "sale_at": (g + sale_after) if g is not None and sale_after > 0 and ex.sell_into_boost_pct > 0 else None,
        "hybrid_held": bool(d.get("hybrid_held")), "hybrid_sell": bool(d.get("hybrid_sell")),
        "boost_sold": bool(d.get("boost_sold")), "failed_sells": int(d.get("failed_sells") or 0),
        "pool_open_x": _num(d.get("pool_open_x")), "ticks": ticks,
    }


def _closed(d: dict, store: Store) -> dict:
    tokens = _num(d.get("tokens")) or 0.0
    entry_sol = _num(d.get("entry_sol")) or 0.0
    realized = _num(d.get("realized_sol")) or 0.0
    opened, closed = _num(d.get("opened_at")), _num(d.get("closed_at"))
    pnl = realized - entry_sol
    return {
        "mint": d["mint"], "symbol": str(d.get("symbol") or "?"), "strategy": d.get("strategy"),
        "opened_at": opened, "closed_at": closed, "entry_sol": entry_sol, "pnl_sol": pnl,
        "pnl_pct": pnl / entry_sol * 100 if entry_sol else None, "reason": str(d.get("exit_reason") or ""),
        "entry_px": entry_sol / tokens if tokens > 0 else None, "graduated_at": _num(d.get("migrated_at")),
        "unwatched": (_num(d.get("asleep_s")) or 0.0) > 0,
        "ticks": _ticks(store, d["mint"], opened, closed, SPARK_POINTS) if opened is not None else [],
    }


def _utc_midnight(now: float) -> float:
    return now - now % 86400


def _feed(store: Store, now: float, symbols: dict[str, str]) -> list[dict]:
    """The bot's latest actions, newest first: trades, events and BOOST triggers, in plain words."""
    out = []
    for r in _rows(store, "SELECT ts, mint, symbol, side, sol_amount, success, reason, error FROM trades "
                          "ORDER BY ts DESC LIMIT ?", (FEED_ROWS,)):
        side = (r["side"] or "").lower()
        if r["success"]:
            text = (f"bought {r['sol_amount'] or 0:.4f} SOL" if side == "buy" else
                    f"sold for {r['sol_amount'] or 0:.4f} SOL") + (f": {r['reason']}" if r["reason"] else "")
            kind = side or "trade"
        else:
            text = f"{side or 'order'} failed: {r['error'] or r['reason'] or 'no reason given'}"
            kind = "failed"
        out.append({"ts": r["ts"], "kind": kind, "mint": r["mint"], "symbol": r["symbol"], "text": text})
    for r in _rows(store, "SELECT ts, kind, mint, message FROM events WHERE kind NOT IN (%s) ORDER BY id DESC "
                          "LIMIT ?" % ",".join("?" * len(QUIET_EVENTS)), (*QUIET_EVENTS, FEED_ROWS)):
        out.append({"ts": r["ts"], "kind": r["kind"], "mint": r["mint"], "symbol": symbols.get(r["mint"] or ""),
                    "text": f"{r['kind'].replace('_', ' ')}: {r['message'] or ''}".strip(": ")})
    for r in _rows(store, "SELECT ts, data FROM shadow_trades ORDER BY ts DESC LIMIT ?", (FEED_ROWS,)):
        try:
            d = json.loads(r["data"])
        except ValueError:
            continue
        frac = _num(d.get("frac"))
        decision = d.get("decision") or ("bought" if d.get("traded") else "watched")
        out.append({"ts": r["ts"], "kind": "trigger", "mint": d.get("mint"), "symbol": d.get("symbol"),
                    "text": (f"reached {frac * 100:.0f}% of the curve: {decision}" if frac is not None
                             else f"BOOST trigger: {decision}")})
    out.sort(key=lambda e: e["ts"] or 0.0, reverse=True)
    return out[:FEED_ROWS]


def live(store: Store, cfg, now: float, demo: bool = False) -> dict:
    """The fast read (every 2 s)."""
    eq = _rows(store, "SELECT ts, equity_sol, cash_sol, open_positions FROM equity ORDER BY ts DESC LIMIT 1")
    seen = [x for x in (_kv(store, "last_alive"), eq[0]["ts"] if eq else None) if x]
    tick = _rows(store, "SELECT ts t FROM price_ticks ORDER BY rowid DESC LIMIT 1")   # the newest, without a scan
    if tick and tick[0]["t"]:
        seen.append(tick[0]["t"])
    opened = []
    for r in _rows(store, "SELECT data FROM positions WHERE status='open' ORDER BY opened_at"):
        try:
            opened.append(_position(json.loads(r["data"]), store, cfg, now))
        except (ValueError, KeyError):
            continue
    closed = []
    for r in _rows(store, "SELECT data FROM positions WHERE status='closed' ORDER BY closed_at DESC LIMIT ?",
                   (CLOSED_ROWS,)):
        try:
            closed.append(_closed(json.loads(r["data"]), store))
        except (ValueError, KeyError):
            continue
    day0 = _utc_midnight(now)
    today = _rows(store, "SELECT COUNT(*) n, SUM(pnl_sol > 0) w, SUM(pnl_sol) p FROM positions "
                         "WHERE status='closed' AND closed_at >= ?", (day0,))
    t = today[0] if today else None
    risk = _kv(store, "risk_state") or {}
    paused = _kv(store, "paused_strategies") or {}
    symbols = {p["mint"]: p["symbol"] for p in opened + closed}
    return {
        "now": now, "demo": demo, "mode": (_kv(store, "mode") or cfg.mode or "paper"),
        "bot_seen_at": max(seen) if seen else None,
        "equity_sol": _num(eq[0]["equity_sol"]) if eq else None, "cash_sol": _num(eq[0]["cash_sol"]) if eq else None,
        "today": {"trades": int(t["n"] or 0) if t else 0, "won": int(t["w"] or 0) if t else 0,
                  "pnl_sol": _num(t["p"]) or 0.0 if t else 0.0},
        "kill_switch": bool(risk.get("kill_switch")), "kill_reason": risk.get("kill_reason"),
        "halt_reason": risk.get("halt_reason") if risk.get("halted_until_day") else None,
        "paused": sorted(paused) if isinstance(paused, dict) else [], "manual_pause": bool(_kv(store, "manual_pause")),
        "grad_price_sol": GRAD_PRICE_SOL, "hold_x": HYBRID_HOLD_X,
        "positions": opened, "closed": closed, "feed": _feed(store, now, symbols),
    }


def _since_start(store: Store, cfg, equity: float | None) -> dict:
    """The result since the very start, as the daily email counts it (#301): profit banked in the vault counts,
    paper top-ups don't."""
    start = _num(_kv(store, "start_equity")) or cfg.risk.starting_balance_sol
    tops = _kv(store, "paper_topups") or {}
    first = _num(tops.get("first_start")) or start
    added = _num(tops.get("added")) or 0.0
    vault = _kv(store, "vault_state") or {}
    banked = _num(vault.get("swept_sol")) or 0.0
    made = (equity or 0.0) + banked - first - added if equity is not None else None
    return {"start_sol": first, "topped_up_sol": added, "banked_sol": banked,
            "vault_usd": _num(vault.get("stable_usd")) or 0.0, "pending_sol": _num(vault.get("pending_sol")) or 0.0,
            "made_sol": made, "made_pct": made / first * 100 if made is not None and first else None}


def summary(store: Store, cfg, now: float) -> dict:
    """The slow read (every 30 s): the numbers that decide, the equity line, the daily results."""
    from ..cli import boost_book, equity_curve
    from ..portfolio.capacity import position_fraction
    from ..portfolio.growth import report_lines

    eq_rows = _rows(store, "SELECT ts, equity_sol FROM equity WHERE ts >= ? ORDER BY ts", (now - 30 * 86400,))
    curve = equity_curve(store, eq_rows) if eq_rows else []
    points = _thin([[r["ts"], _num(v)] for r, v in zip(eq_rows, curve)], 500)
    last_eq = _rows(store, "SELECT equity_sol FROM equity ORDER BY ts DESC LIMIT 1")
    out: dict[str, Any] = {"since_start": _since_start(store, cfg, _num(last_eq[0]["equity_sol"]) if last_eq else None),
                           "equity": points}
    daily: dict[str, list[float]] = {}
    for r in _rows(store, "SELECT closed_at, pnl_sol FROM positions WHERE status='closed' AND closed_at >= ?",
                   (_utc_midnight(now) - 13 * 86400,)):
        day = datetime.fromtimestamp(r["closed_at"], tz=timezone.utc).strftime("%Y-%m-%d")
        daily.setdefault(day, []).append(r["pnl_sol"] or 0.0)
    days = [datetime.fromtimestamp(_utc_midnight(now) - k * 86400, tz=timezone.utc).strftime("%Y-%m-%d")
            for k in range(13, -1, -1)]
    out["daily"] = [{"day": d, "pnl_sol": sum(daily.get(d, [])), "trades": len(daily.get(d, []))} for d in days]
    tot = _rows(store, "SELECT COUNT(*) n, SUM(pnl_sol > 0) w, SUM(pnl_sol) p FROM positions WHERE status='closed'")
    out["all_time"] = {"trades": int(tot[0]["n"] or 0), "won": int(tot[0]["w"] or 0), "pnl_sol": _num(tot[0]["p"]) or 0.0}
    try:
        book = boost_book(cfg, store)
        kept, skipped = book.scorecard_sets(now)
        grad = sum(t.graduated_at is not None for t in kept) / len(kept) if kept else None
        bar, measured = break_even_grad(kept) if kept else (None, False)
        ready, why = book.readiness(now)
        out["boost"] = {
            "trades_7d": len(kept), "graduated": grad,
            "graduated_se": (grad * (1 - grad) / len(kept)) ** 0.5 if kept and grad is not None else None,
            "break_even": bar, "break_even_measured": measured,
            "avg_pct_7d": sum(t.ret_pct for t in kept) / len(kept) if kept else None,
            "ready": ready, "ready_why": why, "size_lines": report_lines(book, cfg, now),
            "trade_fraction": position_fraction(cfg),
        }
    except Exception as exc:   # a measurement: the rest of the page still shows
        out["boost"] = {"error": f"{type(exc).__name__}: {exc}"}
    return out
