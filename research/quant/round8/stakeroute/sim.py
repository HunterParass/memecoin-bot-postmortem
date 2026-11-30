"""The LST rules of PLAN.md section 5 on the daily value series (lst_daily.csv), the random-pick null, and the
block bootstrap. Imported by fit.py and score.py; nothing is run here.
"""

from __future__ import annotations

import datetime as dt
from pathlib import Path

import numpy as np

SPLIT = dt.date(2024, 12, 1)


def load_lst(path: Path) -> tuple[list[dt.date], dict[str, np.ndarray]]:
    lines = path.read_text().splitlines()
    names = lines[0].split(",")[1:]
    days, cols = [], {n: [] for n in names}
    for line in lines[1:]:
        parts = line.split(",")
        days.append(dt.date.fromisoformat(parts[0]))
        for n, x in zip(names, parts[1:]):
            cols[n].append(float(x) if x else np.nan)
    return days, {n: np.array(v) for n, v in cols.items()}


def mondays(days: list[dt.date], i0: int, i1: int) -> list[int]:
    """Decision days: every Monday strictly after the start and before the end mark."""
    return [i for i in range(i0 + 1, i1) if days[i].weekday() == 0]


def trailing(v: np.ndarray, i: int, w: int) -> float:
    if i - w < 0 or not (np.isfinite(v[i]) and np.isfinite(v[i - w])):
        return np.nan
    return (v[i] / v[i - w]) ** (365 / w) - 1


def rotate(days, vals, universe, i0, i1, w, x, cost, start="JitoSOL", sched=None):
    """Hold one LST of `universe`; on each decision day move to the best by trailing w-day yield if
    (y_best - y_hold) x w / 365 > cost[hold][best] + x. `sched` (a list of (day index, target) pairs) replaces the
    rule with forced switches (the random-pick null). Returns the daily wealth (SOL, from 10) and the switches."""
    hold, units = start, 10.0 / vals[start][i0]
    wealth = np.full(i1 - i0 + 1, np.nan)
    switches = []
    plan = dict(sched) if sched is not None else None
    for i in range(i0, i1 + 1):
        if i > i0 and i < i1:
            target = None
            if plan is not None:
                target = plan.get(i)
            elif days[i].weekday() == 0:
                ys = {n: trailing(vals[n], i, w) for n in universe}
                ok = {n: y for n, y in ys.items() if np.isfinite(y)}
                if ok and hold in ok:
                    best = max(ok, key=lambda n: (ok[n], -universe.index(n)))
                    if best != hold and (ok[best] - ok[hold]) * w / 365 > cost[hold][best] + x:
                        target = best
            if target is not None and target != hold:
                sol = units * vals[hold][i] * (1 - cost[hold][target])
                switches.append((str(days[i]), hold, target))
                hold, units = target, sol / vals[target][i]
        wealth[i - i0] = units * vals[hold][i]
    return wealth, switches


def split3(vals, picks, i0, i1, cost, start="JitoSOL"):
    """Equal thirds in `picks` from 10 SOL held as JitoSOL at i0 (paying cost on what leaves JitoSOL), no switching."""
    w = np.zeros(i1 - i0 + 1)
    for n in picks:
        sol = 10 / 3 * (1 - (cost[start][n] if n != start else 0.0))
        w += sol / vals[n][i0] * vals[n][i0:i1 + 1]
    return w


def random_paths(days, vals, universe, i0, i1, w, cost, n_switch, n_paths, seed):
    """The null: the same number of switches on random decision Mondays, each to a random other LST of the universe
    that has a full w-day window that day. Returns the final wealth of each path."""
    rng = np.random.default_rng(seed)
    dec = mondays(days, i0, i1)
    finals = np.empty(n_paths)
    for p in range(n_paths):
        idx = sorted(rng.choice(dec, size=min(n_switch, len(dec)), replace=False)) if n_switch else []
        hold, sched = "JitoSOL", []
        for i in idx:
            opts = [n for n in universe if n != hold and np.isfinite(trailing(vals[n], i, w))]
            if not opts:
                continue
            hold = opts[rng.integers(len(opts))]
            sched.append((i, hold))
        finals[p] = rotate(days, vals, universe, i0, i1, w, 0.0, cost, sched=sched)[0][-1]
    return finals


def weekly_excess(wealth: np.ndarray, bench: np.ndarray, step: int = 7) -> np.ndarray:
    """Weekly log return of the strategy minus the benchmark's (both daily, same start); the last partial week kept."""
    idx = list(range(0, len(wealth), step))
    if idx[-1] != len(wealth) - 1:
        idx.append(len(wealth) - 1)
    s, b = np.log(wealth[idx]), np.log(bench[idx])
    return np.diff(s) - np.diff(b)


def block_bootstrap_p(r: np.ndarray, draws: int = 10_000, mean_block: float = 4.0, seed: int = 12345) -> float:
    """One-sided P that the mean weekly excess is <= 0: stationary bootstrap (Politis-Romano) of the re-centred
    series; P = share of bootstrap means at or above the observed mean."""
    rng = np.random.default_rng(seed)
    n = len(r)
    obs = r.mean()
    rc = r - obs
    p_new = 1 / mean_block
    hits = 0
    for _ in range(draws):
        out = np.empty(n)
        j = rng.integers(n)
        for k in range(n):
            if k > 0 and rng.random() < p_new:
                j = rng.integers(n)
            else:
                j = (j + 1) % n if k > 0 else j
            out[k] = rc[j]
        hits += out.mean() >= obs
    return (hits + 1) / (draws + 1)
