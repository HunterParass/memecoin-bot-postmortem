"""Paper top-ups (`memebot paper-topup`, Oct 9): SOL added to the paper bankroll by hand. Money put in, not made, so
every result "since the start" leaves it out: the daily email, the dashboard, the report's drawdown and equity line.

Each top-up is logged as a `paper_topup` event ("paper cash 0.2500 -> 0.8000 SOL (+0.5500); ..."), the full record
since the first version. The kv record below (Oct 11) misses a top-up made before it, so the events are read first.
"""

from __future__ import annotations

import re
import sqlite3

PAPER_TOPUPS_KEY = "paper_topups"   # {"first_start": SOL, "added": SOL}: money added by hand, not made
_EVENT = re.compile(r"-> ([\d.]+) SOL \(\+([\d.]+)")
ALIGN_S = 120.0   # how far before its event the reading holding a top-up can be


def note_paper_topup(store, start_before: float | None, added: float) -> None:
    """Keep what `memebot paper-topup` added and the start it was added to: the daily email's "% since the start"
    leaves it out, so 0.6 SOL put back by hand doesn't read as 0.6 SOL made back (report audit, Oct 11)."""
    rec = store.kv_get(PAPER_TOPUPS_KEY) or {}
    if rec.get("first_start") is None and start_before:
        rec["first_start"] = float(start_before)
    rec["added"] = float(rec.get("added") or 0.0) + max(0.0, float(added))
    store.kv_set(PAPER_TOPUPS_KEY, rec)


def topups(store) -> list[tuple[float, float, float]]:
    """(when, paper cash after, SOL added) of every top-up, oldest first. The running bot stamped its event a moment
    after the equity reading that already held the new cash (before Oct 14): such a top-up is dated to that reading,
    or a curve would count it one reading late (a spike up, then a fall the size of the top-up)."""
    out = []
    try:
        for r in store.query("SELECT ts, message FROM events WHERE kind='paper_topup' ORDER BY ts"):
            m = _EVENT.search(r["message"] or "")
            if not m:
                continue
            at, to = float(r["ts"]), float(m.group(1))
            last = store.query("SELECT ts, cash_sol FROM equity WHERE ts BETWEEN ? AND ? ORDER BY ts DESC LIMIT 1",
                               (at - ALIGN_S, at))
            held = last and abs((last[0]["cash_sol"] or 0.0) - to) < 6e-5   # the event rounds to 4 places
            out.append((float(last[0]["ts"]) if held else at, to, float(m.group(2))))
    except sqlite3.OperationalError:   # a journal without the tables yet
        pass
    return out


def _query_one(store, sql: str, params: tuple = ()) -> float | None:
    try:
        rows = store.query(sql, params)
    except sqlite3.OperationalError:
        return None
    return float(rows[0][0]) if rows and rows[0][0] is not None else None


def since_start(store, equity: float | None, start: float | None, banked: float) -> dict:
    """The result since the very start, against the money put in (the first start plus every top-up), and since the
    last top-up. Profit banked in the vault counts, a top-up doesn't (report audit, Oct 11). Oct 14: the % was taken
    on the first start alone, so +0.3 SOL made on a bankroll topped up from 0.8 to 10 SOL read as +37% (now +3%), and
    a top-up made before the kv record (Oct 9) wasn't left out at all."""
    tops = topups(store)
    try:
        rec = store.kv_get(PAPER_TOPUPS_KEY) or {}
    except (sqlite3.OperationalError, ValueError):
        rec = {}
    first_row = _query_one(store, "SELECT equity_sol FROM equity ORDER BY ts LIMIT 1") if tops else None
    first = first_row or float(rec.get("first_start") or 0.0) or float(start or 0.0)
    added = sum(t[2] for t in tops) if tops else float(rec.get("added") or 0.0)
    put_in = first + added
    made = equity + banked - put_in if equity is not None else None
    out = {"start_sol": first, "topped_up_sol": added, "put_in_sol": put_in, "banked_sol": banked, "made_sol": made,
           "made_pct": made / put_in * 100 if made is not None and put_in else None,
           "last_topup_at": None, "last_topup_to_sol": None, "since_topup_sol": None, "since_topup_pct": None}
    if tops and equity is not None:
        at, to, _ = tops[-1]
        banked_since = _query_one(store, "SELECT SUM(sol_amount) FROM vault_sweeps WHERE ts >= ?", (at,)) or 0.0
        m = equity + banked_since - to
        out.update(last_topup_at=at, last_topup_to_sol=to, since_topup_sol=m,
                   since_topup_pct=m / to * 100 if to else None)
    return out
