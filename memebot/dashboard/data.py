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

from ..portfolio.store import Store, why_unwatched
from ..strategy.boost import GRAD_PRICE_SOL, HYBRID_HOLD_X, break_even_grad, hours_label

TICK_POINTS = 600          # most points a lane chart gets (downsampled evenly)
SPARK_POINTS = 60          # most points a closed trade's sparkline gets
CLOSED_ROWS = 40
FEED_ROWS = 60
QUIET_EVENTS = ("evaluation", "opp")   # event kinds too frequent for the feed ("opp": the opportunity ledger)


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


def _unwatched(d: dict) -> bool:
    """The report's rule (store.why_unwatched) for a position's saved record: marked as slept through, or (before the
    marking, Oct 1) sold long after graduation or held far past BOOST's 2-hour time stop."""
    opened, closed = _num(d.get("opened_at")), _num(d.get("closed_at"))
    held = closed - opened if opened is not None and closed is not None else None
    return why_unwatched(_num(d.get("asleep_s")) or 0.0, d.get("exit_reason"), d.get("strategy"), held,
                         closed) is not None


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
        "unwatched": _unwatched(d),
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


def latest_equity(store: Store) -> float | None:
    """The trading account's latest equity in SOL (what the bot sizes its trades from), or None before the first."""
    eq = _rows(store, "SELECT equity_sol FROM equity ORDER BY ts DESC LIMIT 1")
    return float(eq[0]["equity_sol"]) if eq and eq[0]["equity_sol"] is not None else None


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
    usd = _rows(store, "SELECT sol_usd FROM trades WHERE sol_usd > 0 ORDER BY ts DESC LIMIT 1")
    return {
        "now": now, "demo": demo, "mode": (_kv(store, "mode") or cfg.mode or "paper"),
        "bot_seen_at": max(seen) if seen else None,
        "equity_sol": _num(eq[0]["equity_sol"]) if eq else None, "cash_sol": _num(eq[0]["cash_sol"]) if eq else None,
        "today": {"trades": int(t["n"] or 0) if t else 0, "won": int(t["w"] or 0) if t else 0,
                  "pnl_sol": _num(t["p"]) or 0.0 if t else 0.0},
        "kill_switch": bool(risk.get("kill_switch")), "kill_reason": risk.get("kill_reason"),
        "halt_reason": risk.get("halt_reason") if risk.get("halted_until_day") else None,
        "paused": sorted(paused) if isinstance(paused, dict) else [], "manual_pause": bool(_kv(store, "manual_pause")),
        "grad_price_sol": GRAD_PRICE_SOL, "hold_x": HYBRID_HOLD_X, "sol_usd": _num(usd[0]["sol_usd"]) if usd else None,
        "positions": opened, "closed": closed, "feed": _feed(store, now, symbols),
    }


def _since_start(store: Store, cfg, equity: float | None) -> dict:
    """The result since the very start, as the daily email counts it (#301): profit banked in the vault counts,
    paper top-ups don't, and the % is on the money put in (portfolio/topups.since_start)."""
    from ..portfolio.topups import since_start

    start = _num(_kv(store, "start_equity")) or cfg.risk.starting_balance_sol
    vault = _kv(store, "vault_state") or {}
    out = since_start(store, equity, start, _num(vault.get("swept_sol")) or 0.0)
    out.update(vault_usd=_num(vault.get("stable_usd")) or 0.0, pending_sol=_num(vault.get("pending_sol")) or 0.0)
    return {k: _num(v) if isinstance(v, float) else v for k, v in out.items()}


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
    # each trade's close and result, so the page can group by day in the viewer's own time zone
    out["closed_15d"] = [[r["closed_at"], _num(r["pnl_sol"]) or 0.0] for r in _rows(
        store, "SELECT closed_at, pnl_sol FROM positions WHERE status='closed' AND closed_at >= ? ORDER BY closed_at",
        (now - 15 * 86400,))]
    days = [datetime.fromtimestamp(_utc_midnight(now) - k * 86400, tz=timezone.utc).strftime("%Y-%m-%d")
            for k in range(13, -1, -1)]
    out["daily"] = [{"day": d, "pnl_sol": sum(daily.get(d, [])), "trades": len(daily.get(d, []))} for d in days]
    tot = _rows(store, "SELECT COUNT(*) n, SUM(pnl_sol > 0) w, SUM(pnl_sol) p FROM positions WHERE status='closed'")
    out["all_time"] = {"trades": int(tot[0]["n"] or 0), "won": int(tot[0]["w"] or 0), "pnl_sol": _num(tot[0]["p"]) or 0.0}
    try:
        book = boost_book(cfg, store)
        kept, skipped = book.scorecard_sets(now)
        grad = sum(t.graduated_at is not None for t in kept) / len(kept) if kept else None
        bar, measured = break_even_grad(kept, book.result) if kept else (None, False)
        ready, why = book.readiness(now)
        out["boost"] = {
            "trades_7d": len(kept), "graduated": grad,
            "graduated_se": (grad * (1 - grad) / len(kept)) ** 0.5 if kept and grad is not None else None,
            "break_even": bar, "break_even_measured": measured,
            "avg_pct_7d": sum(book.result(t) for t in kept) / len(kept) if kept else None,
            "ready": ready, "ready_why": why, "size_lines": report_lines(book, cfg, now),
            "trade_fraction": position_fraction(cfg),
        }
    except Exception as exc:   # a measurement: the rest of the page still shows
        out["boost"] = {"error": f"{type(exc).__name__}: {exc}"}
    return out


# ---- the Trades tab: the closed-trade history, and one trade's full path for the popup chart ----------------------

def trades(store: Store, limit: int = 300) -> list[dict]:
    """Closed trades, newest first, each with a sparkline."""
    out = []
    for r in _rows(store, "SELECT data FROM positions WHERE status='closed' ORDER BY closed_at DESC LIMIT ?",
                   (max(1, min(int(limit), 1000)),)):
        try:
            d = json.loads(r["data"])
            c = _closed(d, store)
            c["id"] = d.get("id")
            out.append(c)
        except (ValueError, KeyError):
            continue
    return out


def trade(store: Store, cfg, pos_id: str, now: float) -> dict | None:
    """One position (open or closed) with its full price path, for the popup chart."""
    rows = _rows(store, "SELECT data, status FROM positions WHERE id=?", (pos_id,))
    if not rows:
        return None
    d = json.loads(rows[0]["data"])
    if rows[0]["status"] == "open":
        out = _position(d, store, cfg, now)
    else:
        out = _closed(d, store)
        out["ticks"] = _ticks(store, d["mint"], out["opened_at"], out["closed_at"], TICK_POINTS)
        ex = cfg.exits_for(d.get("strategy") or "boost")
        g, hyb = out["graduated_at"], _num(getattr(ex, "boost_hybrid_at_s", 0.0)) or 0.0
        out["hybrid_at"] = g + hyb if g is not None and hyb > 0 else None
        out["sale_at"] = (g + ex.boost_sell_after_s) if g is not None and ex.sell_into_boost_pct > 0 else None
        out["exit_px"] = out["ticks"][-1][1] if out["ticks"] else None
    out["id"], out["status"] = d.get("id"), rows[0]["status"]
    return out


# ---- the Insights tab ----------------------------------------------------------------------------------------------

def _price_at(ticks: list[list[float]], sec: float) -> float | None:
    best = None
    for t, p in ticks:
        if t > sec:
            break
        best = p
    return best


def _latest_review(cfg) -> dict | None:
    """The newest nightly Claude review the bot wrote (reports/review-DATE.json), if there is one."""
    folder = Path(getattr(cfg.review, "out_dir", "reports") or "reports")
    files = sorted(folder.glob("review-*.json")) if folder.is_dir() else []
    files = [f for f in files if not f.name.endswith("-context.json")]
    if not files:
        return None
    try:
        r = json.loads(files[-1].read_text(encoding="utf-8")).get("review") or {}
    except (OSError, ValueError):
        return None
    keep = ("headline", "verdict", "what_worked", "what_lost_money", "filter_analysis", "proposals")
    return {"day": files[-1].stem.replace("review-", ""), **{k: r.get(k) for k in keep}}


def insights(store: Store, cfg, now: float, days: float = 30.0) -> dict:
    """Patterns in our own trades, worked out from the journal (no AI needed): how each kind of exit did, the big
    losers' shape (their peak after the buy, from the saved prices), what selling coins still on the bonding curve
    after N minutes would have changed (Ideas #306), and the graduation share week by week. Plus the latest nightly
    Claude review, when the bot has written one. `rows` let the page group by hour in the viewer's own time zone."""
    from ..strategy.boost import exit_kind

    rows, losers, lag = [], [], {10: [0, 0.0, 0, 0], 30: [0, 0.0, 0, 0]}   # n, SOL change, never-grads, late grads
    by_exit: dict[str, list[float]] = {}
    for r in _rows(store, "SELECT data FROM positions WHERE status='closed' AND closed_at >= ? ORDER BY closed_at",
                   (now - days * 86400,)):
        try:
            d = json.loads(r["data"])
        except ValueError:
            continue
        entry = _num(d.get("entry_sol")) or 0.0
        if entry <= 0 or _unwatched(d):      # unwatched trades are kept apart, as in the report
            continue
        pnl = (_num(d.get("realized_sol")) or 0.0) - entry
        pct = pnl / entry * 100
        opened, closed = _num(d.get("opened_at")), _num(d.get("closed_at"))
        g = _num(d.get("migrated_at"))
        kind = exit_kind(str(d.get("exit_reason") or ""))
        by_exit.setdefault(kind, []).append(pnl)
        rows.append([opened, round(pct, 2), round(pnl, 6), kind, g is not None and g <= (closed or now)])
        tokens = _num(d.get("tokens")) or 0.0
        entry_px = entry / tokens if tokens > 0 else None
        ticks = _ticks(store, d["mint"], opened, closed, 10_000) if opened and closed and entry_px else []
        if ticks and pct <= -50:
            peak = max(ticks, key=lambda k: k[1])
            losers.append({"symbol": str(d.get("symbol") or "?"), "pct": pct, "peak_pct": (peak[1] / entry_px - 1) * 100,
                           "peak_s": peak[0], "held_s": (closed - opened), "graduated": g is not None})
        for n, acc in lag.items():   # still on the curve n minutes in, and we still held it then
            at = opened + n * 60 if opened else None
            if not ticks or at is None or closed is None or closed <= at or (g is not None and g <= at):
                continue
            px = _price_at(ticks, n * 60)
            if px is None or ticks[-1][0] < n * 60:
                continue
            acc[0] += 1
            acc[1] += entry * (px / entry_px - 1) - pnl          # sold then, against what really happened
            acc[2 if g is None else 3] += 1
    total_loss = -sum(x for v in by_exit.values() for x in v if x < 0)
    exits = sorted(({"kind": k, "n": len(v), "pnl_sol": sum(v), "avg_pct": None, "share_of_losses":
                     (-sum(x for x in v if x < 0) / total_loss) if total_loss > 0 else 0.0}
                    for k, v in by_exit.items()), key=lambda e: e["pnl_sol"])
    pct_by_kind: dict[str, list[float]] = {}
    for row in rows:
        pct_by_kind.setdefault(row[3], []).append(row[1])
    for e in exits:
        e["avg_pct"] = sum(pct_by_kind[e["kind"]]) / len(pct_by_kind[e["kind"]])
    weeks = []
    try:
        from ..cli import boost_book

        book = boost_book(cfg, store)
        for k in range(3, -1, -1):
            lo, hi = now - (k + 1) * 7 * 86400, now - k * 7 * 86400
            ts = [t for t in book.trades if t.closed and t.exit_ts is not None and lo < t.exit_ts <= hi]
            kept, _ = book.scorecard_sets(hi, 7.0)
            if kept:
                weeks.append({"end": hi, "n": len(kept),
                              "graduated": sum(t.graduated_at is not None for t in kept) / len(kept),
                              "avg_pct": sum(book.result(t) for t in kept) / len(kept), "all": len(ts)})
    except Exception as exc:
        weeks = [{"error": f"{type(exc).__name__}: {exc}"}]
    findings = _findings(exits, losers, lag, weeks, len(rows))
    return {"days": days, "rows": rows, "exits": exits, "losers": losers[-30:],
            "laggards": {str(n): {"n": a[0], "change_sol": a[1], "never_graduated": a[2], "graduated_later": a[3]}
                         for n, a in lag.items()},
            "weeks": weeks, "findings": findings, "review": _latest_review(cfg)}


def _findings(exits, losers, lag, weeks, n) -> list[dict]:
    """Plain sentences, the most useful first. Each says how many trades it rests on."""
    out = []
    few = (lambda k: k < 30)
    names = {"time stop": "ran to the 2-hour time stop (never graduated in time)", "hybrid": "sold at the 30 s check",
             "300 s sale": "sold into the buyback at 300 s", "dead coin": "sold as a dead coin",
             "agent-timed": "sold on the buyback agent's rhythm", "buyback done": "sold after the buyback ended",
             "other": "ended another way"}
    for e in exits:
        if e["kind"] == "time stop" and e["n"]:
            out.append({"text": f"{e['n']} trade{'s' if e['n'] != 1 else ''} {names['time stop']}: "
                                f"{e['pnl_sol']:+.4f} SOL, {e['share_of_losses']:.0%} of all the money lost "
                                f"(average {e['avg_pct']:+.0f}%).", "n": e["n"], "weak": few(e["n"])})
    if exits:
        best = max(exits, key=lambda e: e["pnl_sol"])
        out.append({"text": f"Most of the profit came from trades {names.get(best['kind'], best['kind'])}: "
                            f"{best['n']} trades, {best['pnl_sol']:+.4f} SOL (average {best['avg_pct']:+.1f}%).",
                    "n": best["n"], "weak": few(best["n"])})
    if losers:
        up = [x for x in losers if x["peak_pct"] > 0]
        import statistics as st
        out.append({"text": f"Of the {len(losers)} trades that lost 50% or more (with saved prices), {len(up)} went above "
                            f"our buy first" + (f": a median peak of {st.median(x['peak_pct'] for x in up):+.0f}% "
                                                f"{st.median(x['peak_s'] for x in up) / 60:.1f} min after the buy"
                                                if up else "") +
                            ". In the live-watch data those early peaks were small and the late graduates looked the "
                            "same, so no exit rule gained (research/laggard_exit_study.py).",
                    "n": len(losers), "weak": few(len(losers))})
    for k, a in lag.items():
        if a[0]:
            out.append({"text": f"Selling every coin still on the bonding curve {k} min after the buy would have changed "
                                f"the result by {a[1]:+.4f} SOL on {a[0]} trades ({a[2]} never graduated, {a[3]} "
                                f"graduated later). Careful reading this: the coins that graduate late include some of "
                                f"the best trades, and in the live-watch data they cost more than such a rule saved "
                                f"(research/laggard_exit_study.py, Ideas #306)" + ("; none among these yet." if not a[3]
                                                                                  else "."),
                        "n": a[0], "weak": few(a[0])})
    good_weeks = [w for w in weeks if "graduated" in w]
    if len(good_weeks) >= 2:
        a, b = good_weeks[-2], good_weeks[-1]
        out.append({"text": f"Graduated after the buy (shadow trades as the rule buys them): {b['graduated']:.0%} in "
                            f"the last 7 days ({b['n']} trades), {a['graduated']:.0%} the week before ({a['n']}).",
                    "n": b["n"], "weak": few(b["n"])})
    if not out:
        out.append({"text": "Not enough closed trades yet to say anything.", "n": n, "weak": True})
    return out


# ---- the Settings tab: the bot's own settings, read-only -------------------------------------------------------------

def trade_size_note(cfg, frac: float | None, equity_sol: float | None) -> str:
    """What a trade comes to in SOL at today's equity, and what happens under the smallest trade (risk.size_position:
    real money skips it; paper with paper_ignores_pauses buys the minimum, so the share it really trades is higher)."""
    r = cfg.risk
    base = f"risk_per_trade_pct {r.risk_per_trade_pct:g} / sizing_stop_pct {cfg.strategies.boost.sizing_stop_pct:g}"
    if not frac or not equity_sol or equity_sol <= 0:
        return base
    size = min(equity_sol * frac, r.max_position_sol)
    if size >= r.min_position_sol:
        cap = " (capped by risk.max_position_sol)" if equity_sol * frac > r.max_position_sol else ""
        return f"{size:.3f} SOL a trade at today's {equity_sol:.3f} SOL{cap}; {base}"
    if cfg.mode == "paper" and r.paper_ignores_pauses:
        return (f"{size:.3f} SOL at today's {equity_sol:.3f} SOL, under the {r.min_position_sol:g} SOL smallest trade: "
                f"paper buys {r.min_position_sol:g} SOL ({r.min_position_sol / equity_sol:.1%} of equity), real money "
                f"would skip the trade; {base}")
    return (f"{size:.3f} SOL at today's {equity_sol:.3f} SOL, under the {r.min_position_sol:g} SOL smallest trade: the "
            f"bot skips the trade; {base}")


def bot_settings(cfg, equity_sol: float | None = None) -> list[dict]:
    """The settings that shape how our bot trades, as it runs them (read-only: change them with `memebot set`)."""
    b, r, ex = cfg.strategies.boost, cfg.risk, cfg.exits_for("boost")
    frac = None
    try:
        from ..portfolio.capacity import position_fraction

        frac = position_fraction(cfg)
    except Exception:
        pass
    pct = (lambda x: f"{x * 100:g}%" if x is not None else "off")
    rows = [
        ("Mode", "mode", cfg.mode, "paper: no real money moves"),
        ("BOOST strategy", "strategies.boost.enabled", "on" if b.enabled else "off", ""),
        ("Buys at", "strategies.boost.buy_frac", pct(b.buy_frac), "of the graduation price, after a second look"),
        ("Second look after", "strategies.boost.buy_check_s", f"{b.buy_check_s:g} s", ""),
        ("Small-buy skip", "strategies.boost.min_climb_avg_buy_sol",
         f"{b.min_climb_avg_buy_sol:g} SOL a buy" if b.min_climb_avg_buy_sol else "off", ""),
        ("Skips Mayhem coins", "strategies.boost.skip_mayhem", "yes" if b.skip_mayhem else "no", "no buyback on them"),
        ("No buys in these hours", "strategies.boost.skip_hours_utc",
         f"{hours_label(b.skip_hours_utc)} UTC" if b.skip_hours_utc else "none", "the night was worse (#285)"),
        ("Slow-market skip", "strategies.boost.slow_market_max_grads",
         f"{b.slow_market_max_grads} or fewer graduations in the last hour" if b.slow_market_max_grads else "off",
         "waits for its Nov 14 check (#157)"),
        ("Trade size", "risk.risk_per_trade_pct", f"{frac * 100:.1f}% of equity" if frac else "-",
         trade_size_note(cfg, frac, equity_sol)),
        ("Smallest trade", "risk.min_position_sol", f"{r.min_position_sol:g} SOL", ""),
        ("Open at once, at most", "risk.max_open_positions", str(r.max_open_positions), ""),
        ("30 s check", "exit_overrides.boost.boost_hybrid_at_s",
         f"at {ex.boost_hybrid_at_s:g} s, sells under 1.1x" if ex.boost_hybrid_at_s else "off",
         "after graduation"),
        ("Sale into the buyback", "exit_overrides.boost.boost_sell_after_s", f"{ex.boost_sell_after_s:g} s after graduation", ""),
        ("Time stop", "exit_overrides.boost.time_stop_minutes", f"{ex.time_stop_minutes:g} min" if ex.time_stop_minutes < 1e6 else "off",
         "for coins still on the curve"),
        ("Stop-loss", "exit_overrides.boost.stop_loss_pct", f"{ex.stop_loss_pct:g}%" if ex.stop_loss_pct < 100 else "none",
         "every stop tested lost money (#291)"),
        ("Daily loss limit", "risk.daily_loss_limit_pct", f"{r.daily_loss_limit_pct:g}%", ""),
        ("Weekly pause", "risk.weekly_limit_hits",
         f"{r.weekly_limit_hits} limit days in {r.weekly_window_days} -> {r.weekly_pause_days} days off" if r.weekly_limit_hits else "off", ""),
        ("Kill switch", "risk.max_drawdown_pct", f"{r.max_drawdown_pct:g}% under the peak", ""),
        ("Paper ignores pauses", "risk.paper_ignores_pauses", "yes" if r.paper_ignores_pauses else "no",
         "paper keeps trading and says when real money would have stopped"),
        ("Profit vault", "profit_sweep.enabled",
         f"{cfg.profit_sweep.stable_pct:g}% of profits to USDC" if cfg.profit_sweep.enabled else "off", ""),
        ("Money manager", "money_manager.enabled", "on" if cfg.money_manager.enabled else "off", ""),
        ("Nightly Claude review", "review.enabled", "on" if cfg.review.enabled else "off", "needs ANTHROPIC_API_KEY"),
    ]
    return [{"label": a, "key": k, "value": v, "note": n} for a, k, v, n in rows]
