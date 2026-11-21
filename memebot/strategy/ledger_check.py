"""The opportunity ledger's and the certification's own invariants, checked on a real journal (Oct 22). The outside
reviews checked these in the code and the tests checked them on fixtures; this checks the journal the bot actually
wrote. Mechanics only: counts and orderings, never a trade's result (the forward tests' windows stay unread).

Shown by `memebot doctor`. Each check is (ok, text): True fine, False something to look at, None just information."""

from __future__ import annotations

import json


def _rows(store, sql: str, args=()) -> list:
    try:
        return store.query(sql, args)
    except Exception:
        return []


def watch_ends(store, now: float, wait_s: float) -> tuple[bool | None, str]:
    """Every watch in the ledger has exactly one end (before the same mint's next watch); a watch younger than its
    wait (plus an hour) may still be open."""
    rows = _rows(store, "SELECT mint, message, ts FROM events WHERE kind = 'opp' AND message IN ('watch', 'end') "
                        "AND mint IS NOT NULL ORDER BY mint, ts, id")
    watches = ends = stale = recent = doubled = 0
    open_at: dict[str, float | None] = {}
    seen_end: dict[str, int] = {}
    for r in rows:
        m, msg, ts = r["mint"], r["message"], r["ts"]
        if msg == "watch":
            watches += 1
            if open_at.get(m) is not None:            # the previous watch never got an end
                stale += 1
            open_at[m], seen_end[m] = ts, 0
        else:
            ends += 1
            seen_end[m] = seen_end.get(m, 0) + 1
            if seen_end[m] == 2:
                doubled += 1
            open_at[m] = None
    for m, ts in open_at.items():
        if ts is not None:
            if now - ts > wait_s + 3600:
                stale += 1
            else:
                recent += 1
    if not watches:
        return None, "opportunity ledger: no watches yet"
    return (not stale and not doubled, f"opportunity ledger: {watches} watches, {ends} ends; {recent} still watched; "
                                       f"{stale} without an end past their wait; {doubled} with more than one end")


def decision_clocks(store) -> tuple[bool | None, str]:
    """Every decide event's clocks in order: the scan, the rule's checks done, the order sent, its answer."""
    rows = _rows(store, "SELECT data FROM events WHERE kind = 'opp' AND message = 'decide'")
    bad = sent = 0
    for r in rows:
        try:
            d = json.loads(r["data"])
        except (TypeError, ValueError):
            bad += 1
            continue
        seq = [d.get(k) for k in ("scan_at", "validated_at", "submitted_at", "outcome_at")]
        sent += d.get("submitted_at") is not None
        seq = [x for x in seq if x is not None]
        bad += any(b < a for a, b in zip(seq, seq[1:]))
    if not rows:
        return None, "decisions: none yet"
    return (not bad, f"decisions: {len(rows)}, {sent} with an order sent; {bad} with their clocks out of order")


def uptime_records(store) -> tuple[bool | None, str]:
    """The scanner's "up" records: each from before to, and none overlapping the one before it."""
    rows = _rows(store, "SELECT data FROM events WHERE kind = 'opp' AND message = 'up' ORDER BY ts, id")
    spans, bad, missed = [], 0, 0
    for r in rows:
        try:
            d = json.loads(r["data"])
            spans.append((float(d["from"]), float(d["to"])))
            missed += int(d.get("curve_missing") or 0)
        except (TypeError, ValueError, KeyError):
            bad += 1
    spans.sort()
    bad += sum(1 for a, z in spans if z < a)
    overlap = sum(1 for (a1, z1), (a2, z2) in zip(spans, spans[1:]) if a2 < z1 - 0.5)
    if not rows:
        return None, "scanner uptime records: none yet"
    return (not bad and not overlap, f"scanner uptime records: {len(rows)}; {overlap} overlapping, {bad} malformed; "
                                     f"{missed} on-chain curve reads didn't answer")


def certification(store, fingerprint: str | None, now: float) -> tuple[bool | None, str]:
    """The running test against the lifetime record and its own ledger (no score: that's the report's)."""
    from .certify import KV_KEY, HistoryError, identity_problem, ledger, ledger_problem, lifetime

    t = store.kv_get(KV_KEY)
    if not t:
        return None, "certification: no test yet (it starts at the bot's first start)"
    try:
        past = lifetime(store, strict=True)
    except HistoryError as exc:
        return False, f"certification: {exc}"
    renewing = fingerprint is not None and fingerprint != t.get("policy")
    problem = identity_problem(t, past, renewing=renewing) or ledger_problem(store, t)
    if problem:
        return False, f"certification: {problem}"
    return True, (f"certification: test {t['j']} (settings {t['policy']}), {len(ledger(store, t))} days written; "
                  f"its identity matches the lifetime record" + ("; today's settings differ: a new test at the next "
                                                                 "start" if renewing else ""))


def decision_paths(store) -> tuple[bool | None, str]:
    """Counts by the record's version (the scorer reads today's only) and source, and the chain's reads today."""
    from ..data.chain_paths import DAY_CREDITS, KV_KEY
    from .boost import DECISION_PATH_VERSION as V

    rows = _rows(store, "SELECT data FROM decision_paths")
    if not rows:
        return None, "decision paths: none yet (each comes ~2.5 h after the rule passed a coin)"
    done = failed = cur = chain = 0
    for r in rows:
        try:
            d = json.loads(r["data"])
        except (TypeError, ValueError):
            continue
        done += bool(d.get("complete"))
        failed += bool(d.get("failed"))
        cur += d.get("v") == V
        chain += d.get("v") == V and d.get("src") == "chain"
    line = f"decision paths: {len(rows)} kept, {done} complete, {failed} whose fetch kept failing; {cur} on version {V}"
    line += f" ({chain} from the chain)" if chain else ""
    if len(rows) > cur:
        line += f", {len(rows) - cur} older ones read again while the bot keeps them (30 days)"
    st = None
    try:
        st = store.kv_get(KV_KEY)
    except Exception:
        pass
    if st:
        line += (f"; the chain's reads on {st.get('day')}: {st.get('coins', 0)} coins, {st.get('credits', 0):,.0f} of "
                 f"{DAY_CREDITS:,} credits" + (f" (waiting: {st['paused']})" if st.get("paused") else ""))
    return None, line


def graduates(store) -> tuple[bool | None, str]:
    """Every graduation kept for its 24 h follow-up (memebot/strategy/followup.py): counts only."""
    try:
        n, done, gave_up = store.graduates_count()
    except Exception:
        return None, "graduations followed for 24 h: no table yet"
    if not n:
        return None, "graduations followed for 24 h: none yet (each is read 24 h after it graduates)"
    return None, (f"graduations followed for 24 h: {n} kept, {done} with their follow-up, {gave_up} whose candles "
                  f"never came")


def journal_checks(store, cfg, now: float, fingerprint: str | None = None) -> list[tuple[bool | None, str]]:
    wait_s = cfg.strategies.boost.buy_wait_minutes * 60
    return [watch_ends(store, now, wait_s), decision_clocks(store), uptime_records(store),
            certification(store, fingerprint, now), decision_paths(store), graduates(store)]
