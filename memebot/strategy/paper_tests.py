"""The two registered paper tests from the quant round (Nov 15, the owner's "A"; research/PAPER_TESTS_NOV15.md):
what L99 (strategy/late_curve.py) and E120 (strategy/early_model.py: its rule only, not running) share.

Each test keeps its own paper book: one journal row a coin it judged (table paper_tests), never a position, an order,
the paper wallet or the vault. Nothing here can trade: there is no executor in it.

- THE COSTS: the audited ones, frozen (SideCosts.realistic at 0.07 SOL on the default execution settings, so a
  change in config.yaml can't move a test): `net` is research/quant/qlab.py's.
- THE READ (each test once, research/paper_test_read.py through research/registry.py): at READ_N closed trades or
  READ_DAYS after the test's start, whichever comes first; under MIN_N closed at READ_DAYS: INSUFFICIENT. GO when the
  day bootstrap's P(mean <= 0) is under P_CUT and the mean without the top 1% is above zero; it also says whether
  the mean reaches TARGET_PCT. A failed buy (the curve completed first) costs its network fee, spread over its
  day's trades (research/quant/auditor/aud_late.py's conservative book).
- BEFORE THE READ only mechanism leaves this module (`mechanism_lines`): counts and timings, never a price, a
  return or a win count (the blinding rule, ideas.md section 1).
"""

from __future__ import annotations

import json
import random
import statistics
from datetime import datetime, timezone

from .boost import GRAD_PRICE_SOL

G = GRAD_PRICE_SOL
STAKE_SOL = 0.07
LATENCY_S = 2.0               # a decision fills this long after it (the research's fill; paper's buy path ~1-2 s)
FAILED_TX_PCT = 0.15          # one transaction that lands and fails: 0.000105 SOL of a 0.07 SOL stake
READ_N, READ_DAYS, MIN_N = 150, 60, 30
P_CUT, TARGET_PCT = 0.05, 3.0
BOOT, SEED = 2000, 7          # qlab.evaluate's
DAY = 86400.0
GAP_S = 30.0                  # a pass this late (sleep, a stall, a restart): open paper trades weren't watched
KEEP_JUDGED_S = 24 * 3600.0   # a coin stays judged this long in memory (the journal row is kept for good)
# config flag / subcommand -> the registry's test name. E120 isn't here: its rule is built (early_model.py) but it
# has no live driver (no source for its features within the RPC budget), so there is nothing to start or read
TESTS = {"l99": "L99"}
VERDICT_FILES = {"l99": "l99_test_verdict.json"}
# a row's status. FILLED: a paper buy was made; DONE: it is over
OPEN, CLOSED, FAILED, UNPRICED, UNWATCHED = "open", "closed", "failed", "unpriced", "unwatched"
BUYING = "buying"             # decided, its fill not read yet
FILLED = (OPEN, CLOSED, UNPRICED, UNWATCHED)
_COSTS: dict = {}


def costs() -> dict:
    """The audited costs at 0.07 SOL, in % (qlab.costs()): frozen on the default execution settings."""
    if not _COSTS:
        from ..config import ExecutionConfig
        from ..risk.costs import CostModel
        from .boost import SideCosts

        _COSTS.update(SideCosts.realistic(CostModel(ExecutionConfig()), STAKE_SOL).__dict__)
    return _COSTS


def net(entry_px: float, exit_px: float, venue: str = "amm") -> float:
    """A trade's net return in % at the audited costs (qlab.net): venue 'amm' (the pool) or 'curve'."""
    c = costs()
    sell = c["sell_amm_pct"] if venue == "amm" else c["sell_curve_pct"]
    return (exit_px / entry_px * (1 - c["buy_pct"] / 100) * (1 - sell / 100) - c["fixed_pct"] / 100 - 1) * 100


def day_of(ts: float) -> str:
    return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%d")


def hour_of(ts: float) -> int:
    return int((ts % DAY) // 3600)


def week_of(day: str) -> str:
    d = datetime.strptime(day, "%Y-%m-%d")
    return datetime.fromordinal(d.toordinal() - d.weekday()).strftime("%Y-%m-%d")


# ------------------------------------------------------------------------------------------------ the journal


class Book:
    """One test's rows in the journal: {mint, ts (the decision), status, ...}. `start()` records the test's start
    the first time it runs."""

    def __init__(self, store, test: str) -> None:
        self.store, self.test = store, test

    @property
    def kv_key(self) -> str:
        return f"paper_test_{self.test}"

    def start(self, now: float) -> float:
        st = self.store.kv_get(self.kv_key) or {}
        if not st.get("start"):
            st["start"] = now
            self.store.kv_set(self.kv_key, st)
        return float(st["start"])

    def started(self) -> float | None:
        st = self.store.kv_get(self.kv_key) or {}
        return float(st["start"]) if st.get("start") else None

    def put(self, rec: dict) -> None:
        self.store.paper_test_put(self.test, rec["mint"], rec["ts"], rec)

    def has(self, mint: str) -> bool:
        """Whether the coin has its row already: a coin is judged once, and its row is never replaced by a new
        decision."""
        return self.store.paper_test_has(self.test, mint)

    def rows(self, since: float = 0.0) -> list[dict]:
        return self.store.paper_test_rows(self.test, since)

    def note(self, key: str, n: int = 1) -> None:
        """A counter kept beside the start (data gaps: looks without a live feed, reads that failed)."""
        st = self.store.kv_get(self.kv_key) or {}
        st[key] = int(st.get(key, 0)) + n
        self.store.kv_set(self.kv_key, st)

    def notes(self) -> dict:
        return {k: v for k, v in (self.store.kv_get(self.kv_key) or {}).items() if k != "start"}


def close(rec: dict, why: str, at: float, px: float | None, venue: str, decided_at: float | None = None) -> dict:
    """End a filled row: its sale's reason, time and price (None: unpriced), and the net return."""
    rec.update(exit_reason=why, exit_at=at, exit_px=px, venue=venue, exit_decided_at=decided_at)
    if px is None or px <= 0:
        rec["status"] = UNPRICED
    else:
        rec["status"], rec["ret"] = CLOSED, net(rec["fill_px"], px, venue)
    return rec


# ------------------------------------------------------------------------------------------------ the score


def evaluate(rows: list[dict], boot: int = BOOT, seed: int = SEED) -> dict:
    """qlab.evaluate, line for line: rows with 'day' and 'ret' (net %, one stake each). The mean and median a trade,
    the mean without the top 1%, weeks up, and P(mean <= 0) from resampling whole days."""
    if not rows:
        return {"n": 0}
    rets = [r["ret"] for r in rows]
    s = sorted(rets)
    trim = s[:max(1, len(s) - len(s) // 100)]
    by_day: dict[str, list[float]] = {}
    weeks: dict[str, list[float]] = {}
    for r in rows:
        by_day.setdefault(r["day"], []).append(r["ret"])
        weeks.setdefault(week_of(r["day"]), []).append(r["ret"])
    rng = random.Random(seed)
    keys = sorted(by_day)
    means = []
    for _ in range(boot):
        pick = [by_day[keys[rng.randrange(len(keys))]] for _ in keys]
        flat = [x for d in pick for x in d]
        means.append(sum(flat) / len(flat))
    means.sort()
    return {"n": len(rets), "days": len(keys), "mean": statistics.mean(rets), "median": statistics.median(rets),
            "mean_wo_top1pct": statistics.mean(trim), "sum_stakes": sum(rets) / 100,
            "weeks_up": sum(statistics.mean(v) > 0 for v in weeks.values()), "weeks": len(weeks),
            "lo90": means[int(0.05 * boot)], "hi90": means[int(0.95 * boot)],
            "p_mean_le_0": sum(m <= 0 for m in means) / boot}


def with_failed_fees(trades: list[dict], failed: list[dict]) -> list[dict]:
    """Score rows {day, ret}: each day's failed buys cost FAILED_TX_PCT each, spread over that day's trades; a day
    of failed buys and no trade gets one row carrying their cost (aud_late.day_trades, conservative)."""
    n_failed: dict[str, int] = {}
    for f in failed:
        d = day_of(f["ts"])
        n_failed[d] = n_failed.get(d, 0) + 1
    by_day: dict[str, list[float]] = {}
    for t in trades:
        by_day.setdefault(day_of(t["fill_at"]), []).append(t["ret"])
    out = []
    for d in sorted(set(by_day) | set(n_failed)):
        rets, k = by_day.get(d, []), n_failed.get(d, 0)
        if rets:
            out += [{"day": d, "ret": r - k * FAILED_TX_PCT / len(rets)} for r in rets]
        elif k:
            out.append({"day": d, "ret": -k * FAILED_TX_PCT})
    return out


def window(rows: list[dict], start: float, now: float) -> dict:
    """What the read reads, and whether it is due. The first READ_N closed trades in buy order, once no earlier buy
    is still open; or, READ_DAYS after the start, the trades bought before then that have closed."""
    end = start + READ_DAYS * DAY
    buys = sorted((r for r in rows if r.get("status") in FILLED and r.get("fill_at") is not None
                   and r["fill_at"] >= start), key=lambda r: r["fill_at"])
    closed = [r for r in buys if r["status"] == CLOSED and r["fill_at"] < end]
    how, due, read = None, False, []
    if len(closed) >= READ_N:
        last = closed[READ_N - 1]["fill_at"]
        read = closed[:READ_N]
        if not any(r["status"] == OPEN and r["fill_at"] <= last for r in buys):
            how, due = f"its first {READ_N} closed trades", True
    if not due and now >= end:
        read = closed[:READ_N]
        how, due = f"the trades closed in its {READ_DAYS} days", True
    until = read[-1]["fill_at"] if read and how and how.startswith("its first") else end
    failed = [r for r in rows if r.get("status") == FAILED and start <= r["ts"] <= until]
    gaps = [r for r in buys if r["status"] in (UNPRICED, UNWATCHED) and r["fill_at"] <= until]
    still_open = sum(1 for r in buys if r["status"] == OPEN and r["fill_at"] <= until)
    return {"due": due, "how": how, "read": read, "failed": failed, "gaps": gaps, "open": still_open,
            "closed": len(closed), "end": end}


def verdict(w: dict) -> tuple[str, list[str]]:
    """(the verdict, the lines printed with it) of a due window. Only the read calls this."""
    read = w["read"]
    if len(read) < MIN_N:
        return "INSUFFICIENT", [f"  {len(read)} closed trades, under the {MIN_N} the read needs: INSUFFICIENT, final"]
    e = evaluate(with_failed_fees(read, w["failed"]))
    plain = evaluate([{"day": day_of(r["fill_at"]), "ret": r["ret"]} for r in read])
    go = e["p_mean_le_0"] < P_CUT and e["mean_wo_top1pct"] > 0
    reaches = e["mean"] >= TARGET_PCT
    lines = [
        f"  {len(read)} closed trades on {plain['days']} days; {len(w['failed'])} failed buys (their fees are in "
        f"the score); left out: {len(w['gaps'])} unpriced or unwatched, {w['open']} still open",
        f"  mean {e['mean']:+.2f}% a trade (90% {e['lo90']:+.2f} to {e['hi90']:+.2f}), median {e['median']:+.2f}%, "
        f"without the top 1% {e['mean_wo_top1pct']:+.2f}%, weeks up {e['weeks_up']}/{e['weeks']}",
        f"  day bootstrap P(mean <= 0) = {e['p_mean_le_0']:.3f} (GO needs under {P_CUT:g}, and the mean without "
        f"the top 1% above zero)",
        f"  reaches the owner's {TARGET_PCT:+g}% a trade: {'YES' if reaches else 'NO'} (before failed buys' fees the "
        f"mean is {plain['mean']:+.2f}%)",
        "  sales by reason: " + ", ".join(f"{k} {v}" for k, v in sorted(_reasons(read).items())),
    ]
    unpriced = [r for r in w["gaps"] if r["status"] == UNPRICED]
    if unpriced:   # reported only, never the verdict (the exam's finalist left unpriced graduates out too)
        worst = evaluate(with_failed_fees(read + [dict(r, ret=-100.0) for r in unpriced], w["failed"]))
        lines.append(f"  reported only: with the {len(unpriced)} unpriced graduates counted at -100%, the mean would "
                     f"be {worst['mean']:+.2f}% a trade")
    lines.append("  A GO is not real money: it goes to the owner with the certification's own steps.")
    return ("GO" if go else "NO GO") + (", reaches +3%" if go and reaches else ", under +3%" if go else ""), lines


# ------------------------------------------------------------------------------------------------ mechanism only


def _reasons(rows: list[dict]) -> dict[str, int]:
    """Closed trades by their sale's reason. A RESULT (a take-profit is a win, a drop a loss): the read's lines
    only, never before it."""
    out: dict[str, int] = {}
    for r in rows:
        out[r.get("exit_reason", "?")] = out.get(r.get("exit_reason", "?"), 0) + 1
    return out


def _median(xs: list[float]) -> str:
    xs = [x for x in xs if x is not None]
    return f"{statistics.median(xs):.1f} s" if xs else "-"


def _span(rows: list[dict], a: str, b: str) -> str:
    return _median([r[b] - r[a] for r in rows if r.get(a) and r.get(b)])


def mechanism_lines(test: str, rows: list[dict], start: float | None, now: float, notes: dict | None = None,
                    on: bool = True) -> list[str]:
    """Counts and timings only: never a price, a return or a win count, nor the sales' reasons (how many trades
    took profit or were stopped is a win count)."""
    name = TESTS[test]
    if start is None:
        return [f"{name}: not started yet (it starts the first time the bot runs with paper_tests.{test} on"
                + ("" if on else "; it is OFF in config.yaml") + ")"]
    w = window(rows, start, now)
    by: dict[str, int] = {}
    for r in rows:
        by[r.get("status", "?")] = by.get(r.get("status", "?"), 0) + 1
    filled = sum(by.get(s, 0) for s in FILLED)
    skips = {k: v for k, v in by.items() if k not in FILLED and k != FAILED}
    lines = [
        f"{name} (paper only, mechanism only) since {day_of(start)}, day {int((now - start) // DAY) + 1} of "
        f"{READ_DAYS}" + ("" if on else "  [OFF in config.yaml]"),
        f"  decisions {len(rows)}: bought {filled}, failed buys (the curve completed first) {by.get(FAILED, 0)}, "
        + (", ".join(f"{k} {v}" for k, v in sorted(skips.items())) or "no skips"),
        f"  open {by.get(OPEN, 0)}, closed {by.get(CLOSED, 0)}"
        + f"; data gaps: unpriced {by.get(UNPRICED, 0)}, unwatched {by.get(UNWATCHED, 0)}"
        + "".join(f", {k} {v}" for k, v in sorted((notes or {}).items())),
        f"  timings (medians): the state's age at the look {_median([r.get('state_age_s') for r in rows])}, look to "
        f"decision {_span(rows, 'look_at', 'decided_at')}, decision to fill {_span(rows, 'decided_at', 'fill_at')}, "
        f"sale decision to fill {_span(rows, 'exit_decided_at', 'exit_at')}",
    ]
    if w["due"]:
        lines.append(f"  READY: the read is due on {w['how']}: run it once (memebot {test})")
    else:
        lines.append(f"  reads at {READ_N} closed trades ({w['closed']} so far) or on {day_of(w['end'])}, whichever "
                     f"comes first; until then no price, return or win count is shown")
    return lines


def doctor_lines(store, cfg, now: float) -> list[tuple[bool | None, str]]:
    """One line a test for `memebot doctor`: counts only."""
    out = []
    for test, name in TESTS.items():
        on = bool(getattr(getattr(cfg, "paper_tests", None), test, False))
        try:
            book = Book(store, test)
            start, rows, notes = book.started(), book.rows(), book.notes()
        except Exception:   # a journal from before the tests: nothing to say
            continue
        if start is None:
            if on:
                out.append((None, f"paper test {name}: on, not started yet (it needs paper mode and the on-chain "
                                  f"curve feed)"))
            continue
        by: dict[str, int] = {}
        for r in rows:
            by[r.get("status", "?")] = by.get(r.get("status", "?"), 0) + 1
        last = max((r["ts"] for r in rows), default=None)
        out.append((True if on else None,
                    f"paper test {name} (counts only){'' if on else ' [OFF]'}: day {int((now - start) // DAY) + 1} "
                    f"of {READ_DAYS}, decisions {len(rows)}, bought {sum(by.get(k, 0) for k in FILLED)}, failed buys "
                    f"{by.get(FAILED, 0)}, open {by.get(OPEN, 0)}, closed {by.get(CLOSED, 0)} of {READ_N}, unpriced "
                    f"{by.get(UNPRICED, 0)}, unwatched {by.get(UNWATCHED, 0)}"
                    + "".join(f", {k} {v}" for k, v in sorted(notes.items()))
                    + f"; its RPC credits in the last 24 h: {_credits_24h(store, now):,.0f}"
                    + (f"; last decision {(now - last) / 3600:.1f} h ago" if last else "")))
    return out


def _credits_24h(store, now: float, client: str = "rpc:paper_tests") -> float:
    """The paper tests' own RPC client's credits over the last day (the hourly usage rows, utils/usage.py)."""
    total = 0.0
    try:
        for r in store.query("SELECT data FROM events WHERE kind = 'usage' AND ts >= ?", (now - DAY,)):
            billed = (json.loads(r["data"] or "{}").get("billed") or {})
            total += sum(v for k, v in billed.items() if k.startswith(client + " "))
    except Exception:
        return 0.0
    return total


def status(test: str, rows: list[dict], start: float | None, now: float) -> tuple[str, str, str, float]:
    """(state, when, note, eta) for /today's calendar: counts only."""
    if start is None:
        return "NOT YET", "not started", "starts when the bot runs it", now + READ_DAYS * DAY
    w = window(rows, start, now)
    note = f"{w['closed']} of {READ_N} closed trades, day {int((now - start) // DAY) + 1} of {READ_DAYS}"
    if w["due"]:
        return "READY", "now", note, 0.0
    days = max((now - start) / DAY, 0.5)
    eta = min(w["end"], now + (READ_N - w["closed"]) / (w["closed"] / days) * DAY) if w["closed"] else w["end"]
    return "NOT YET", "~" + datetime.fromtimestamp(eta, tz=timezone.utc).strftime("%b %d").replace(" 0", " "), note, eta


def load(db_path: str, test: str) -> tuple[list[dict], float | None, dict]:
    """(rows, start, notes) from a journal file on a connection of its own (read only: no schema is written)."""
    import sqlite3
    from pathlib import Path

    conn = sqlite3.connect(Path(db_path).resolve().as_uri() + "?mode=ro", uri=True)
    try:
        try:
            rows = [json.loads(r[0]) for r in conn.execute("SELECT data FROM paper_tests WHERE test = ? ORDER BY ts",
                                                           (test,))]
        except sqlite3.OperationalError:   # a journal from before the tests existed
            rows = []
        kv = conn.execute("SELECT value FROM kv WHERE key = ?", (f"paper_test_{test}",)).fetchone()
    finally:
        conn.close()
    st = json.loads(kv[0]) if kv else {}
    return rows, (float(st["start"]) if st.get("start") else None), {k: v for k, v in st.items() if k != "start"}
