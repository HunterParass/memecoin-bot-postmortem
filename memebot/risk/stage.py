"""The first live stage's pause rules, read from the order record (research/STATUS.md section 3; Oct 26, round 4).

The stage is an execution check, not a profitability test (research/TAILS_OCT26.md section 4). Its timing and cost
rules need what only the order record holds (execution/attempts.py, the journal's order_attempts):
  - landing: a decision that took over 20 s to land, or 2 of 10 landings in a row over 10 s;
  - execution drag: from 20 round trips on, execution costing more than 2 points a round trip over the cost model's
    estimate made at the decision (kept with the buy's attempt);
  - an unknown outcome: a transaction sent and never settled (it may have landed).
The fourth, no entry on a quote over 2 s old, refuses the buy at the send (execution/live.py, MAX_BUY_QUOTE_AGE_S).

Each pauses NEW buys only: sales, exits and the reconciliation go on. A pause is saved with the risk state and holds
until the owner's `memebot reset-kill-switch`: nothing loosens by itself, and it resumes only after a written diagnosis.
The reset starts the evidence again (the rules read only what happened after it), so the attempts already diagnosed
don't pause it straight back. Live enforces them; paper computes them on its simulated steps and only says when real
money would have paused (as the weekly pause does), never changing what paper does.
"""

from __future__ import annotations

import json
import sqlite3
import time
from typing import Any

from ..execution.attempts import FAILED, FILLED, UNKNOWN, _span

MAX_BUY_QUOTE_AGE_S = 2.0          # no entry on a quote older than this at the send (execution/live.py)
STALE_QUOTE = "not sent: a stale quote"   # that refusal's error, to count it
LANDING_MAX_S = 20.0               # one decision over this to land pauses
SLOW_S, SLOW_COUNT, SLOW_RUN = 10.0, 2, 10   # ...or 2 landings over 10 s within 10 in a row ("2 of the last 10")
DRAG_AFTER, DRAG_MAX_PTS = 20, 2.0  # from 20 round trips on, execution over the model by more than 2 points pauses
STAGE_TRIPS, STAGE_DAYS, REVIEW_AFTER = 100, 14, 10   # the stage's length: shown in the report, ended by the owner

_COLS = ("id, ts, side, mint, position_id, outcome, error, error_key, simulated, size_sol, priority_fee_sol, "
         "decided_at, decided_mono, quoted_at, quoted_mono, sent_at, sent_mono, confirmed_at, confirmed_mono")


def _attempts(store: Any, simulated: bool, since: float) -> list:
    try:
        return store.query(f"SELECT {_COLS} FROM order_attempts WHERE simulated = ? AND ts > ? ORDER BY ts, id",
                           (int(simulated), since))
    except sqlite3.OperationalError:   # a journal from before the table, read without the schema (Store.reader)
        return []


def landings(rows: list) -> list[tuple[Any, float]]:
    """(attempt, seconds from its decision to its landing) for each one that landed (filled, or failed on-chain), as
    `memebot report` counts them: by the monotonic clock when both stamps have it, else the wall clock."""
    return [(r, d) for r in rows
            if r["outcome"] in (FILLED, FAILED) and (d := _span(r, "decided", "confirmed")) is not None]


def _what(r: Any) -> str:
    return f"a {r['side']} of {(r['mint'] or '?')[:8]}"


def _landing_breach(landed: list[tuple[Any, float]]) -> tuple[str, str] | None:
    for r, d in landed:
        if d > LANDING_MAX_S:
            return "landing over 20 s", (f"{_what(r)} took {d:.1f} s from the decision to its landing (the limit is "
                                         f"{LANDING_MAX_S:g} s)")
    # every run of 10, not only the last one: a check missed in between (a restart) still finds the pair
    slow = [i for i, (_, d) in enumerate(landed) if d > SLOW_S]
    for j in range(SLOW_COUNT - 1, len(slow)):
        first = slow[j - SLOW_COUNT + 1]
        if slow[j] - first < SLOW_RUN:
            ds = ", ".join(f"{landed[i][1]:.1f}" for i in slow[j - SLOW_COUNT + 1:j + 1])
            return "slow landings", (f"{SLOW_COUNT} of {SLOW_RUN} landings in a row took over {SLOW_S:g} s from the "
                                     f"decision ({ds} s; the limit is {SLOW_COUNT - 1})")
    return None


def _unknown(rows: list) -> tuple[str, str] | None:
    for r in rows:
        if r["outcome"] == UNKNOWN:
            why = r["error_key"] or r["error"] or "?"
            return "unknown outcome", f"{_what(r)} was sent and never settled ({why}): it may have landed; check it"
    return None


def drag(store: Any, simulated: bool, since: float, account_sol: float = 0.0) -> dict:
    """Execution against the cost model, round trip by round trip, for the positions closed after `since`: what the
    buy and its sales paid short of the decisions' own prices (venue fees, impact, slippage and the price's move while
    the order was on its way, as the model's parts are) plus every transaction fee the position's attempts paid
    (failed sales and retries included), in points of the stake, against the model's round trip estimated at the
    decision. A round trip counts when its buy carries the model's estimate and both legs record what they paid (a
    write-off has no sale to measure). The fees of buys that failed on-chain are added on top: a failure costs its fee
    and no round trip shows it. The token account's cost is taken as modeled (`account_sol`): its rent goes back at a
    close no attempt records.
    Returns {"n", "model" (the mean estimate), "cost" (the mean measured), "drag" (cost over model, points)}."""
    out = {"n": 0, "model": None, "cost": None, "drag": None}
    try:
        rows = store.query(
            "SELECT a.position_id, a.side, a.outcome, a.size_sol, a.expected_out, a.paid_out, a.fee_lamports, a.data "
            "FROM order_attempts a JOIN positions p ON p.id = a.position_id WHERE p.status = 'closed' AND "
            "p.closed_at > ? AND a.simulated = ? ORDER BY p.closed_at, a.id", (since, int(simulated)))
        failed = store.query(
            "SELECT size_sol, fee_lamports FROM order_attempts WHERE simulated = ? AND ts > ? AND side = 'buy' AND "
            "outcome = ? AND position_id IS NOT NULL AND fee_lamports > 0 AND size_sol > 0",
            (int(simulated), since, FAILED))
    except sqlite3.OperationalError:
        return out
    by: dict[str, list] = {}
    for r in rows:
        by.setdefault(r["position_id"], []).append(r)
    models, costs = [], []
    for legs in by.values():
        buy = next((r for r in legs if r["side"] == "buy" and r["outcome"] == FILLED), None)
        sales = [r for r in legs if r["side"] == "sell" and r["outcome"] == FILLED and (r["expected_out"] or 0) > 0
                 and r["paid_out"] is not None]
        if buy is None or not sales or not (buy["expected_out"] or 0) > 0 or buy["paid_out"] is None \
                or not (buy["size_sol"] or 0) > 0:
            continue
        try:
            model = float(json.loads(buy["data"] or "{}")["model_cost_pct"])
        except (KeyError, TypeError, ValueError):
            continue   # bought before the estimate was kept
        short_buy = 1 - buy["paid_out"] / buy["expected_out"]
        short_sale = 1 - sum(r["paid_out"] for r in sales) / sum(r["expected_out"] for r in sales)
        fees = sum(r["fee_lamports"] or 0 for r in legs) / 1e9 + account_sol
        models.append(model)
        costs.append(100 * (short_buy + short_sale + fees / buy["size_sol"]))
    if not costs:
        return out
    extra = sum(100 * r["fee_lamports"] / 1e9 / r["size_sol"] for r in failed)
    n = len(costs)
    cost = (sum(costs) + extra) / n
    model = sum(models) / n
    return {"n": n, "model": model, "cost": cost, "drag": cost - model}


def _drag_breach(d: dict) -> tuple[str, str] | None:
    if d["n"] >= DRAG_AFTER and d["drag"] > DRAG_MAX_PTS:
        return "execution drag", (f"execution cost {d['cost']:.1f} points a round trip against the model's "
                                  f"{d['model']:.1f} over {d['n']} round trips: {d['drag']:+.1f} points (the limit is "
                                  f"+{DRAG_MAX_PTS:g} from {DRAG_AFTER} round trips)")
    return None


def check(store: Any, simulated: bool, since: float, account_sol: float = 0.0) -> dict | None:
    """The first rule the attempts done after `since` break, as {"rule", "why"}, or None."""
    rows = _attempts(store, simulated, since)
    found = _unknown(rows) or _landing_breach(landings(rows)) or _drag_breach(drag(store, simulated, since,
                                                                                     account_sol))
    return None if found is None else {"rule": found[0], "why": found[1]}


def _seen(store: Any, simulated: bool, since: float) -> tuple | None:
    """What the rules' evidence was when last read: the newest attempt and the closed positions (two cheap reads)."""
    try:
        return (store.query("SELECT MAX(id) FROM order_attempts")[0][0],
                store.query("SELECT COUNT(*) FROM positions WHERE status = 'closed'")[0][0], since, simulated)
    except sqlite3.OperationalError:
        return None


def fire(risk: Any, store: Any, simulated: bool, now: float, account_sol: float = 0.0) -> str | None:
    """Check the rules unless one already holds; the first broken one is set on the risk state (live: new buys pause;
    paper: noted as what real money would have done). Returns the message for the owner, or None. The engine asks
    after every attempt, every closed position and once a minute; the minute's read is skipped when nothing new was
    recorded (a long paper journal's every attempt, once a minute, would hold up the event loop)."""
    s = risk.state
    if s.stage_pause:
        return None   # paused already: nothing more to say until the owner's reset
    seen = _seen(store, simulated, s.stage_since)
    if seen is not None and seen == getattr(risk, "stage_seen", None):
        return None
    found = check(store, simulated, s.stage_since, account_sol)
    risk.stage_seen = seen
    if found is None:
        return None
    s.stage_pause = dict(found, at=round(now, 1))
    if risk.stage_enforced:
        return (f"LIVE STAGE PAUSE ({found['rule']}): {found['why']}. New buys are paused; open positions are still "
                f"managed and sold. Nothing resumes by itself: write down the diagnosis, then run `memebot "
                f"reset-kill-switch` (research/STATUS.md section 3).")
    return (f"Live stage rule on paper's simulated steps ({found['rule']}): {found['why']}. Real money would pause new "
            f"buys here until `memebot reset-kill-switch`; paper keeps trading.")


def _when(ts: float | None) -> str:
    return time.strftime("%b %d %H:%M UTC", time.gmtime(ts)) if ts else "?"


def status_text(pause: dict, enforced: bool) -> str:
    """One line on a pause in force (memebot status, the daily report)."""
    if enforced:
        return (f"New buys PAUSED by the live stage rule ({pause.get('rule')}) since {_when(pause.get('at'))}: "
                f"{pause.get('why')}. `memebot reset-kill-switch` once the diagnosis is written down.")
    return (f"Real money would have paused new buys on {_when(pause.get('at'))} (live stage rule, "
            f"{pause.get('rule')}): {pause.get('why')}. Paper keeps trading.")


def stage_lines(store: Any, now: float, rs: dict, simulated: bool, account_sol: float = 0.0) -> list[str]:
    """`memebot report`'s lines on the stage: its length, each rule's reading since the last reset, buys by priority
    fee (Ideas #272: failures and landing times by fee), and the pause in force. [] before any attempt."""
    since = float(rs.get("stage_since") or 0.0)
    every = _attempts(store, simulated, 0.0)
    if not every:
        return []
    rows = [r for r in every if r["ts"] > since]
    landed = landings(rows)
    last = landed[-SLOW_RUN:]
    d = drag(store, simulated, since, account_sol)
    buys = [r for r in rows if r["side"] == "buy" and r["position_id"]]
    stale = sum(1 for r in buys if (r["error"] or "").startswith(STALE_QUOTE))
    old = sum(1 for r in buys if (a := _span(r, "quoted", "sent")) is not None and a > MAX_BUY_QUOTE_AGE_S)
    reads = [(f"landing max {max(x for _, x in landed):.1f} s" if landed else "no landing yet")
             + f" (pause over {LANDING_MAX_S:g} s), {sum(1 for _, x in last if x > SLOW_S)} of the last {len(last)} "
             f"over {SLOW_S:g} s (pause at {SLOW_COUNT} of {SLOW_RUN})",
             (f"execution drag {d['drag']:+.1f} points a round trip over the model ({d['cost']:.1f} against "
              f"{d['model']:.1f}) on {d['n']}" if d["n"] else "execution drag: no round trip measured yet")
             + f" (pause over +{DRAG_MAX_PTS:g} from {DRAG_AFTER})",
             f"unknown outcomes {sum(1 for r in rows if r['outcome'] == UNKNOWN)}",
             (f"buys refused on a quote over {MAX_BUY_QUOTE_AGE_S:g} s old {stale}" if not simulated else
              f"buys whose quote was over {MAX_BUY_QUOTE_AGE_S:g} s old at the send {old} (live refuses them)")]
    when = "since the last reset" if since else "since the start"
    pause = rs.get("stage_pause")
    if simulated:
        out = [f"Live stage rules on paper's simulated steps (real money only enforces them), {when}: "
               + "; ".join(reads)]
        out.append("  " + (status_text(pause, False) if pause else "real money would not have paused on them"))
        return out
    trips = store.query("SELECT COUNT(*) FROM positions WHERE status = 'closed'")[0][0]
    start = every[0]["ts"]
    day = int((now - start) // 86400) + 1
    out = [f"Live stage (research/STATUS.md section 3): {trips} round trips of {STAGE_TRIPS}, day {day} of "
           f"{STAGE_DAYS} since the first live order ({_when(start)}); review by hand after the first {REVIEW_AFTER}"
           + ("; ITS LENGTH IS UP: stop and review" if trips >= STAGE_TRIPS or day > STAGE_DAYS else ""),
           f"  rules {when}: " + "; ".join(reads)]
    fees: dict[float, list] = {}
    for r in buys:
        if r["priority_fee_sol"] is not None:
            fees.setdefault(round(r["priority_fee_sol"], 6), []).append(r)
    if fees:
        parts = []
        for fee, rs_ in sorted(fees.items(), reverse=True):
            sent = [r for r in rs_ if r["sent_at"] is not None]
            lands = sorted(x for _, x in landings(rs_))
            parts.append(f"{f'{fee:.6f}'.rstrip('0').rstrip('.')} SOL: {len(sent)} sent, "
                         f"{sum(1 for r in sent if r['outcome'] != FILLED)} not filled"
                         + (f", landing median {lands[len(lands) // 2]:.1f} s" if lands else ""))
        out.append("  buys by priority fee (Ideas #272): " + "; ".join(parts))
    out.append("  " + (status_text(pause, True) if pause else "no rule broken: new buys allowed"))
    return out


def doctor_line(store: Any, now: float, rs: dict, simulated: bool) -> tuple[bool | None, str] | None:
    """`memebot doctor`'s line: (ok, text); FIX when a live pause holds, a note for paper's would-have. None before
    any attempt."""
    if not _attempts(store, simulated, 0.0):
        return None
    pause = rs.get("stage_pause")
    if pause:
        return (None, status_text(pause, False)) if simulated else (False, status_text(pause, True))
    return True, ("live stage rules (landing, execution drag, unknown outcomes): " +
                  ("paper's simulated steps would not have paused" if simulated else "none broken"))
