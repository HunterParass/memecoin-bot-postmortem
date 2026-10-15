"""The outside review's go/no-go for real money (Oct 15, research/REVIEW_OCT15.md): a betting score on whole days.

The real-money gate asks "is the average above zero by one standard error?" and asks it on every scan, so luck gets
many tries. This scores the shadow book day by day instead (each UTC entry day's buys are one cohort; S_d is the day's
net result in stakes), as a mixture of bets M = mean over k of prod(1 + 2^-k S_d). If the true day result is at or
below 0, M stays under 1/alpha with probability at least 1 - alpha however often it's read (Ville's inequality), so a
GO is never a lucky look. alpha_j = 0.05 / (j (j + 1)) spends the 5% across every test this bot ever runs.

To keep every bet's factor above 1/2, a day may lose at most STAKE_CAP stakes, counting each open trade as a total
loss: the day stops admitting buys before that (the bot's daily loss limit, 8% at 1% sizing, already does this for
real money; here it is applied to the shadow book's buys in time order).

Shown in `memebot report` next to the current gate, which still decides; the day-resampled lines are diagnostics, and
so is the review's concentration check (operator_lines: the result without each of the five biggest launch operators).
"""

from __future__ import annotations

import hashlib
import json
import random
import statistics
from dataclasses import dataclass
from datetime import datetime, timezone

STAKE_CAP = 8.0             # the most a day's buys may lose, in stakes (each open trade counted as a total loss)
OPEN_RESERVE = 1.01         # an open trade's worst case: the stake and its fees
BET_KS = tuple(range(4, 11))   # bets 1/16 .. 1/1024 of the score per stake of a day's result
ALPHA = 0.05
MIN_DAYS, MIN_FILLS = 14, 1000
SETTLE_S = 6 * 3600.0       # a day's buys are all settled 6 h after it ends (the longest hold)
TEST_DAYS = 90              # a test retires after this many days; a new one spends the next share of alpha
RESAMPLES = 10_000
KV_KEY = "certify_test"


@dataclass
class Cohort:
    day: str
    n: int          # buys admitted
    s: float        # their net result, in stakes
    capped: int     # buys the day's loss budget turned away
    unresolved: int


def alpha(j: int) -> float:
    return ALPHA / (j * (j + 1))


def policy_fingerprint(cfg, fill_model: int) -> str:
    """The settings that change what a trade makes (entries, exits, sizes, costs). A change starts a new test."""
    b, ex, r = cfg.strategies.boost, cfg.exits_for("boost"), cfg.risk
    keys = {
        "boost": {k: getattr(b, k) for k in ("buy_frac", "max_buy_frac", "buy_check_s", "min_climb_avg_buy_sol",
                                             "skip_mayhem", "skip_hours_utc", "max_creator_fee_bps",
                                             "buy_slippage_bps", "sell_slippage_bps", "priority_fee_sol",
                                             "shadow_size_sol")},
        "exits": {k: getattr(ex, k) for k in ("boost_hybrid_at_s", "boost_hybrid_hold_x", "boost_sell_after_s",
                                              "boost_sell_on_agent_buy", "time_stop_minutes", "stop_loss_pct")},
        "risk": {k: getattr(r, k) for k in ("risk_per_trade_pct", "min_position_sol", "max_position_sol")},
        "router": cfg.execution.router, "fill_model": fill_model,
    }
    return hashlib.sha256(json.dumps(keys, sort_keys=True, default=str).encode()).hexdigest()[:8]


def next_midnight(ts: float) -> float:
    return ts - ts % 86400 + 86400


def ensure_test(store, fingerprint: str, now: float) -> dict:
    """The running test, started or renewed by the bot: a new one (the next share of alpha) when the settings change
    or the old one is TEST_DAYS old. It starts at the next UTC midnight, so its first day is whole."""
    t = store.kv_get(KV_KEY) or {}
    if not t or t.get("policy") != fingerprint or now - t.get("start", now) > TEST_DAYS * 86400:
        t = {"j": int(t.get("j", 0)) + 1, "start": next_midnight(now), "policy": fingerprint}
        store.kv_set(KV_KEY, t)
    return t


def cohorts(trades, result, now: float, since: float, cap: float = STAKE_CAP) -> list[Cohort]:
    """Each settled UTC day from `since`: its buys in entry order, each admitted only while the day's settled result
    so far, less every open trade and the new one as total losses, stays above -cap. An unsettled trade counts as a
    total loss (the review: a missing outcome can't make the edge)."""
    by_day: dict[str, list] = {}
    for t in trades:
        start = t.entry_ts or t.ts
        if start >= since:
            by_day.setdefault(datetime.fromtimestamp(start, tz=timezone.utc).strftime("%Y-%m-%d"), []).append(t)
    out = []
    for day in sorted(by_day):
        end = datetime.strptime(day, "%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp() + 86400
        if now < end + SETTLE_S:
            continue
        admitted: list[tuple[float, float]] = []   # (exit time, result in stakes)
        capped = unresolved = 0
        for t in sorted(by_day[day], key=lambda t: t.entry_ts or t.ts):
            at = t.entry_ts or t.ts
            settled = sum(r for x, r in admitted if x <= at)
            still_open = sum(1 for x, _ in admitted if x > at)
            if settled - (still_open + 1) * OPEN_RESERVE < -cap:
                capped += 1
                continue
            if t.closed and t.exit_ts is not None:
                admitted.append((t.exit_ts, result(t) / 100))
            else:
                unresolved += 1
                admitted.append((end + SETTLE_S, -OPEN_RESERVE))
        out.append(Cohort(day, len(admitted), sum(r for _, r in admitted), capped, unresolved))
    return out


def score(days: list[Cohort]) -> float:
    """The mixture of bets: mean over k of prod(1 + 2^-k S_d)."""
    comps = []
    for k in BET_KS:
        m = 1.0
        for c in days:
            m *= max(0.0, 1 + 2.0 ** -k * c.s)
        comps.append(m)
    return statistics.mean(comps)


def day_bootstrap(groups: list[list[tuple[bool, float]]], n: int = RESAMPLES, seed: int = 7) -> dict | None:
    """Whole days resampled together: the graduation share p, the graduates' and the others' mean net a, b (fractions
    of the stake), the mean a trade mu and the break-even share p* = -b / (a - b), each with its 95% interval."""
    days = [g for g in groups if g]
    if len(days) < 3:
        return None
    sums = [(sum(1 for gr, _ in d if gr), sum(r for gr, r in d if gr), sum(1 for gr, _ in d if not gr),
             sum(r for gr, r in d if not gr)) for d in days]
    rng = random.Random(seed)
    draws = {"p": [], "a": [], "b": [], "mu": [], "p_star": []}
    for _ in range(n):
        ng = sa = nn = sb = 0.0
        for _ in days:
            x = sums[rng.randrange(len(sums))]
            ng, sa, nn, sb = ng + x[0], sa + x[1], nn + x[2], sb + x[3]
        if ng == 0 or nn == 0:
            continue
        a, b = sa / ng, sb / nn
        draws["p"].append(ng / (ng + nn))
        draws["a"].append(a)
        draws["b"].append(b)
        draws["mu"].append((sa + sb) / (ng + nn))
        if a > b and b < 0 < a:
            draws["p_star"].append(-b / (a - b))
    out = {}
    for k, v in draws.items():
        if len(v) >= n // 2:
            v.sort()
            out[k] = (v[int(0.025 * len(v))], v[int(0.975 * len(v)) - 1])
    return out


def lines(book, store, now: float) -> list[str]:
    """The report's lines: the running test's score and its conditions, then the day-resampled diagnostics."""
    test = store.kv_get(KV_KEY) if store is not None else None
    # the rule's buys: the settled ones, and the ones the paper bot bought that never settled (counted as losses)
    kept = [t for t in book.trades if not book.rule_skips(t) and not t.no_entry
            and (t.closed or (t.decision or "").startswith("bought"))]
    out = []
    if not test:
        out.append("  real-money certification (outside review, Oct 15): starts at the bot's next restart with this "
                   "version, from the next UTC midnight")
    else:
        days = cohorts(kept, book.result, now, test["start"])
        m, need = score(days), 1 / alpha(test["j"])
        fills = sum(c.n for c in days)
        last = days[-MIN_DAYS:]
        recent = sum(c.s for c in last)
        since = datetime.fromtimestamp(test["start"], tz=timezone.utc).strftime("%b %d")
        go = m >= need and len(days) >= MIN_DAYS and fills >= MIN_FILLS and recent > 0
        out.append(f"  real-money certification (outside review, Oct 15): score {m:.2f}, GO needs {need:.0f}; "
                   f"{len(days)} of {MIN_DAYS} days, {fills} of {MIN_FILLS} buys; last {len(last)} days "
                   f"{recent:+.1f} stakes [test {test['j']} since {since}, settings {test['policy']}] -> "
                   + ("GO by this test (the current gate still decides)" if go else "not yet"))
        capped = sum(c.capped for c in days)
        if capped or any(c.unresolved for c in days):
            out.append(f"    the day's {STAKE_CAP:g}-stake loss budget turned away {capped} buys; "
                       f"{sum(c.unresolved for c in days)} unresolved counted as total losses")
    groups: dict[str, list[tuple[bool, float]]] = {}
    for t in kept:
        if t.closed and now - (t.exit_ts or now) <= 14 * 86400:
            day = datetime.fromtimestamp(t.entry_ts or t.ts, tz=timezone.utc).strftime("%Y-%m-%d")
            groups.setdefault(day, []).append((t.graduated_at is not None, book.result(t) / 100))
    bs = day_bootstrap(list(groups.values()))
    if bs and "mu" in bs:
        pct = lambda k, f=100: f"[{bs[k][0] * f:+.1f}, {bs[k][1] * f:+.1f}]" if k in bs else "[n/a]"  # noqa: E731
        p = [r for g in groups.values() for r in g]
        grad = sum(gr for gr, _ in p) / len(p)
        mu = statistics.mean(r for _, r in p)
        star = (f", break-even {bs['p_star'][0]:.0%}-{bs['p_star'][1]:.0%}" if "p_star" in bs
                else ", break-even undefined in too many resamples")
        out.append(f"  day-resampled (whole days, 95%), last 14 days: graduated {grad:.0%} "
                   f"[{bs['p'][0]:.0%}, {bs['p'][1]:.0%}], net {mu * 100:+.1f}% a trade {pct('mu')}" + star
                   + f"; graduates {pct('a')}, the rest {pct('b')}")
    return out


TOP_OPERATORS = 5
MIN_OPERATOR_ROWS = 20


def _operators(store, creators: set[str]) -> dict[str, str]:
    """creator -> operator: the creator's funding wallet where the journal traced one, else the creator itself."""
    out = {c: c for c in creators}
    conn = getattr(store, "conn", None)
    if conn is None or not creators:
        return out
    try:
        for r in conn.execute(f"SELECT creator, funder FROM creators WHERE funder IS NOT NULL AND funder != '' AND "
                              f"creator IN ({','.join('?' * len(creators))})", sorted(creators)):
            out[r["creator"]] = r["funder"]
    except Exception:   # an older journal: creators only
        pass
    return out


def _without(rows: list[tuple[str | None, float]], drop: set) -> float | None:
    xs = [r for k, r in rows if k not in drop]
    return statistics.mean(xs) if xs else None


def operator_lines(book, store, now: float) -> list[str]:
    """The outside review's concentration check (Oct 15): the trades the real-money gate judges, the mean a trade with
    all of them and without each of the five launch operators that made the most of them, then without all five. An
    operator is the creator's funding wallet where the journal traced it, else the creator. An edge that rests on one
    coin farm ends when the farm stops. Then the same trades by launch tool (the coin picture's host, recorded from
    Oct 15), measured only."""
    trades = book.gate_trades(now)
    if len(trades) < MIN_OPERATOR_ROWS:
        return []
    out = []
    ops = _operators(store, {t.features.get("creator") for t in trades if t.features.get("creator")})
    rows = [(ops.get(t.features.get("creator")), book.result(t)) for t in trades]
    counts = _counts(k for k, _ in rows)
    if counts:
        top = sorted(counts, key=lambda k: (-counts[k], k))[:TOP_OPERATORS]
        whole = statistics.mean(r for _, r in rows)
        each = [_without(rows, {k}) for k in top]
        rest = _without(rows, set(top))
        line = (f"  launch operators (outside review, Oct 15): {len(rows)} buys from {len(counts)} operators; the "
                f"{len(top)} biggest made {sum(counts[k] for k in top)}. Mean a trade {whole:+.1f}%; without each of "
                f"them " + ", ".join("n/a" if x is None else f"{x:+.1f}" for x in each)
                + ("" if rest is None else f"; without all {len(top)} {rest:+.1f}%"))
        if any(x is not None and (x > 0) != (whole > 0) for x in each):
            line += " -> leaving out one operator turns the result's sign: it rests on a few coin farms"
        out.append(line)
    by_tool: dict[str, list] = {}
    for t in trades:
        if t.features.get("image_host"):
            by_tool.setdefault(t.features["image_host"], []).append(t)
    if sum(len(v) for v in by_tool.values()) >= MIN_OPERATOR_ROWS:
        top = sorted(by_tool, key=lambda k: (-len(by_tool[k]), k))[:TOP_OPERATORS]
        out.append("  by launch tool (the coin picture's host, recorded from Oct 15; measured only): " + ", ".join(
            f"{k} {len(by_tool[k])} ({statistics.mean(book.result(t) for t in by_tool[k]):+.0f}%, graduated "
            f"{sum(t.graduated_at is not None for t in by_tool[k]) / len(by_tool[k]):.0%})" for k in top))
    return out


def _counts(keys) -> dict[str, int]:
    out: dict[str, int] = {}
    for k in keys:
        if k:
            out[k] = out.get(k, 0) + 1
    return out
