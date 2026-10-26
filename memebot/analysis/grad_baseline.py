"""Has trading after graduation started working? (Ideas #160)

The migration and momentum strategies are off because buying coins after they graduate lost in every one
of 918 tested rules (research/migration_sweep.py). The bot keeps recording every graduation it sees,
minute by minute (MigrationCurveRecorder), so this baseline can watch for the market changing: buy 10
minutes after graduation, stop at -25% (filled at the first minute's price below it, which is where a real
stop lands), sell after 2 hours, PumpSwap costs both ways. If it turns clearly positive, the post-graduation
research is worth re-running.
"""

from __future__ import annotations

import statistics
from collections import defaultdict


def baseline_trades(store, since: float, entry_min: int = 10, exit_min: int = 120, stop_pct: float = 25.0,
                    side_cost_pct: float = 4.0, fixed_pct: float = 1.5) -> list[tuple[float, float]]:
    """(graduation time, net return %) for every graduation recorded long enough since `since`."""
    # "+mint": the same order, sorted after the time index finds the window (Oct 26, round 4); as "mint" the planner
    # walked the primary key instead, every row ever recorded, to skip that sort
    rows = store.query("SELECT mint, migrated_at, minute, price FROM migration_curves WHERE migrated_at >= ? "
                       "ORDER BY +mint, minute", (since,))
    by_mint: dict[str, list] = defaultdict(list)
    grad: dict[str, float] = {}
    for r in rows:
        if r["price"]:
            by_mint[r["mint"]].append((r["minute"], r["price"]))
            grad[r["mint"]] = r["migrated_at"]
    out = []
    for mint, pts in by_mint.items():
        if pts[-1][0] < exit_min:
            continue  # not followed long enough (yet)
        entry = next((p for m, p in pts if m >= entry_min), None)
        if not entry:
            continue
        exit_px = None
        for m, p in pts:
            if m <= entry_min:
                continue
            if p <= entry * (1 - stop_pct / 100):
                exit_px = p
                break
            if m >= exit_min:
                exit_px = p
                break
        if exit_px is None:
            continue
        side = side_cost_pct / 100
        out.append((grad[mint], (exit_px / entry * (1 - side) * (1 - side) - fixed_pct / 100 - 1) * 100))
    return out


def baseline_line(store, now: float, days: float = 7.0, min_trades: int = 100, alert_pct: float = 3.0) -> str | None:
    trades = baseline_trades(store, now - days * 86400)
    if not trades:
        return None
    rets = [r for _, r in trades]
    avg = statistics.mean(rets)
    line = (f"After-graduation baseline (buy 10 min after graduation, -25% stop, sell after 2 h), last {days:.0f} "
            f"days: {len(rets)} graduations, avg {avg:+.1f}%, win rate {sum(r > 0 for r in rets) / len(rets):.0%}")
    if len(rets) >= min_trades and avg > alert_pct:
        line += ". CHANGED: this used to lose; re-run research/migration_sweep.py before turning anything on"
    return line
