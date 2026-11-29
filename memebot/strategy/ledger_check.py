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


def uptime_records(store, now: float | None = None) -> tuple[bool | None, str]:
    """The scanner's "up" records: each from before to, and none overlapping the one before it. With `now` (Nov 22,
    counts only): the last 24 h's scans by where their coins came from and its curve reads that came back without a
    curve, split into those the RPC didn't answer (a batch that failed) and those it answered without pump.fun's
    standard SOL curve (only the board's rows are read on-chain: the feed's carry the reserves)."""
    rows = _rows(store, "SELECT data FROM events WHERE kind = 'opp' AND message = 'up' ORDER BY ts, id")
    spans, bad, missed = [], 0, 0
    day: dict[str, int] = {}
    for r in rows:
        try:
            d = json.loads(r["data"])
            spans.append((float(d["from"]), float(d["to"])))
            missed += int(d.get("curve_missing") or 0)
            if now is not None and float(d["to"]) >= now - 86400:
                for k, v in d.items():
                    if k.startswith(("scans_", "curve_missing")) and isinstance(v, (int, float)):
                        day[k] = day.get(k, 0) + int(v)
        except (TypeError, ValueError, KeyError, AttributeError):
            bad += 1
    spans.sort()
    bad += sum(1 for a, z in spans if z < a)
    overlap = sum(1 for (a1, z1), (a2, z2) in zip(spans, spans[1:]) if a2 < z1 - 0.5)
    if not rows:
        return None, "scanner uptime records: none yet"
    line = (f"scanner uptime records: {len(rows)}; {overlap} overlapping, {bad} malformed; {missed} on-chain curve "
            f"reads didn't answer")
    if now is not None and day:
        src = ", ".join(f"{k[6:]} {v:,}" for k, v in sorted(day.items()) if k.startswith("scans_"))
        line += f"; last 24 h: {day.get('curve_missing', 0):,}"
        if "curve_missing_failed" in day or "curve_missing_answered" in day:
            line += (f" ({day.get('curve_missing_failed', 0):,} in batches the RPC refused or timed out, "
                     f"{day.get('curve_missing_answered', 0):,} answered without pump.fun's standard SOL curve, read "
                     f"again each minute while on the board)")
        if src:
            line += f", scans by source {src}"
    return not bad and not overlap, line


def certification(store, fingerprint: str | None, now: float) -> tuple[bool | None, str]:
    """The running test against the lifetime record and its own ledger (no score: that's the report's)."""
    from .certify import (KV_KEY, HistoryError, identity_problem, ledger, ledger_problem, lifetime, void_note,
                          void_problem)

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
    note = void_note(store, t)   # Nov 26 (the owner's amendment): how many written days are read as void, counts only
    if not note:   # Nov 29: a void named for this test's number that doesn't apply says why, in ids only
        note = void_problem(store, t)
    return True, (f"certification: test {t['j']} (settings {t['policy']}), {len(ledger(store, t))} days written; "
                  f"its identity matches the lifetime record" + (f"; {note}" if note else "")
                  + ("; today's settings differ: a new test at the next start" if renewing else ""))


def decision_paths(store, now: float | None = None) -> tuple[bool | None, str]:
    """Mechanism only: the records by version (the scorer reads today's only) and source, the chain's windows past a
    read cap and credits a coin, the coins due and not read yet (new, and older versions' records waiting to be read
    again), and the chain's reads today. Never a price or a result."""
    from ..data.chain_paths import DAY_CREDITS, KV_KEY
    from .boost import DECISION_PATH_VERSION as V
    from .boost import KEEP_S, dpath_due

    rows = _rows(store, "SELECT data FROM decision_paths")
    if not rows:
        return None, "decision paths: none yet (each comes ~2.5 h after the rule passed a coin)"
    done = failed = cur = chain = capped = mismatched = 0
    credits: list[float] = []
    for r in rows:
        try:
            d = json.loads(r["data"])
        except (TypeError, ValueError):
            continue
        done += bool(d.get("complete"))
        failed += bool(d.get("failed"))
        if d.get("v") != V:
            continue
        cur += 1
        if d.get("src") == "chain":
            chain += 1
            if d.get("credits") is not None:
                credits.append(float(d["credits"]))
        ws = [w for w in (d.get("windows") or {}).values() if isinstance(w, dict)]
        capped += sum(1 for w in ws if w.get("capped"))
        mismatched += sum(1 for w in ws if w.get("mismatched"))
    line = f"decision paths: {len(rows)} kept, {done} complete, {failed} whose fetch kept failing; {cur} on version {V}"
    if chain:
        line += f" ({chain} from the chain" + (f", {sum(credits) / len(credits):.0f} credits a coin" if credits else "")
        line += f", {capped} windows past a read cap, {mismatched} whose events didn't match the pool's vault)"
    if len(rows) > cur:
        line += (f"; {len(rows) - cur} older ones: each is read again only while the bot still holds its coin (30 days)"
                 f" and after the new ones, so few will be")
    if now is not None:
        new = old = 0
        try:
            for t in store.shadow_load(now - KEEP_S):
                f = t.get("features") or {}
                if dpath_due(f, now):
                    old += "decision_path" in f
                    new += "decision_path" not in f
        except Exception:
            pass
        line += f"; due and not read yet: {new} new, {old} older"
    st = None
    try:
        st = store.kv_get(KV_KEY)
    except Exception:
        pass
    if st:
        line += (f"; the chain's reads on {st.get('day')}: {st.get('coins', 0)} coins, {st.get('credits', 0):,.0f} of "
                 f"{st.get('allowance', DAY_CREDITS):,} credits" + (f" (waiting: {st['paused']})"
                                                                     if st.get("paused") else ""))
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
    return [watch_ends(store, now, wait_s), decision_clocks(store), uptime_records(store, now),
            certification(store, fingerprint, now), decision_paths(store, now), graduates(store)]
