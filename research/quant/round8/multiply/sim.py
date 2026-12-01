"""The loop's daily accounting, the switch rule, the random-timing null and the bootstrap (PLAN.md sections 3-7).

Units: SOL at pool value. N = LST tokens held as collateral, u = debt in index units (debt in SOL = u x I_t).
Everything starts as 10 SOL worth of JitoSOL at value on the period's first day.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

START_SOL = 10.0
LT = 0.92          # liquidation LTV, main market elevation group 2 (today's; PLAN.md section 3)
LIQ_BONUS = 0.05   # the group's maximum liquidation bonus: the worst case, on the whole debt


@dataclass
class Costs:
    buy: float = 0.0005          # SOL -> LST, share of the SOL swapped
    sell: float = 0.0012         # LST -> SOL, share of the value sold
    lst_switch: float = 0.0010   # JitoSOL -> another LST at the start
    flash: float = 1e-5          # flash-loan fee on the SOL flash-borrowed
    net: float = 0.001           # SOL of network fees per open / close

    def plus(self, extra: float) -> "Costs":
        return Costs(self.buy + extra, self.sell + extra, self.lst_switch + extra, self.flash, self.net)


@dataclass
class Series:
    """Aligned daily arrays for one period: LST value V (00:00 UTC), debt index I (aligned so that I[t] holds the
    interest accrued up to 00:00 of day t, i.e. Kamino's rows up to day t-1), Kamino's recorded oracle ratio R, and
    plain JitoSOL's value J."""
    dates: pd.DatetimeIndex
    V: np.ndarray
    I: np.ndarray  # noqa: E741 (the debt index, as in the plan)
    R: np.ndarray
    J: np.ndarray


def load(daily_csv: Path, lst: str, sol_res: str, lst_res: str, start: str, end: str, index_col: str = "idx",
         lead: int = 0) -> Series:
    """lead = extra days kept before `start` (for trailing windows); the period itself starts at index `lead`."""
    d = pd.read_csv(daily_csv, parse_dates=["date"]).set_index("date")
    idx = d[f"{sol_res}_{index_col}"].shift(1)          # interest accrued up to 00:00 of each day
    lo = pd.Timestamp(start) - pd.Timedelta(days=lead)
    x = pd.DataFrame({"V": d[f"V_{lst}"], "I": idx, "R": d.get(f"R_{lst_res}"), "J": d["V_JitoSOL"]})[lo:end]
    if x[["V", "I", "J"]].isna().any().any():
        bad = x[x[["V", "I", "J"]].isna().any(axis=1)].index
        raise ValueError(f"missing values on {len(bad)} days, first {bad[0].date()}")
    return Series(x.index, x["V"].to_numpy(), x["I"].to_numpy(), x["R"].to_numpy(dtype=float), x["J"].to_numpy())


@dataclass
class Result:
    equity: np.ndarray                 # mark-to-market equity each day (after that day's actions)
    final: float                       # after closing costs at the end
    max_ltv: float
    max_ltv_day: int
    liquidations: list = field(default_factory=list)
    actions: int = 0
    levered_days: int = 0


def run(s: Series, L: float, costs: Costs, lead: int = 0, schedule: dict | None = None, start_lst_cost: bool = False,
        lt: float = LT, bonus: float = LIQ_BONUS) -> Result:
    """Always-on when schedule is None (open on the first day, re-open the day after a liquidation); otherwise
    schedule maps day index -> target (levered or not), applied on those days only."""
    V, I, R = s.V, s.I, s.R  # noqa: E741
    t0 = lead
    N = START_SOL * ((1 - costs.lst_switch) if start_lst_cost else 1.0) / V[t0]
    u = 0.0
    lev = False
    eq = np.full(len(V), np.nan)
    max_ltv, max_day, liqs, actions, lev_days = 0.0, t0, [], 0, 0
    reopen_at = None

    def open_(t):
        nonlocal N, u, lev, actions
        E = N * V[t] - u * I[t]
        B = (L - 1) * E
        N += B * (1 - costs.buy) / V[t] - costs.net / V[t]
        u = B * (1 + costs.flash) / I[t]
        lev, actions = True, actions + 1

    def close(t):
        nonlocal N, u, lev, actions
        D = u * I[t]
        N -= D * (1 + costs.flash) / (V[t] * (1 - costs.sell)) + costs.net / V[t]
        u, lev, actions = 0.0, False, actions + 1

    for t in range(t0, len(V)):
        if lev and t > t0:
            D = u * I[t]
            ltv = D / (N * V[t])
            ltv_r = D / (N * R[t]) if np.isfinite(R[t]) else 0.0
            m = max(ltv, ltv_r)
            if m > max_ltv:
                max_ltv, max_day = m, t
            if m > lt:
                N -= D * (1 + bonus) / V[t]
                u, lev = 0.0, False
                liqs.append({"day": str(s.dates[t].date()), "ltv": round(m, 4)})
                reopen_at = t + 1 if schedule is None else None
        if schedule is None:
            if t == t0 or t == reopen_at:
                open_(t)
        elif t in schedule:
            if schedule[t] and not lev:
                open_(t)
            elif not schedule[t] and lev:
                close(t)
        if lev and t == len(V) - 1:
            close(t)
        lev_days += lev
        eq[t] = N * V[t] - u * I[t]
    return Result(eq, N * V[-1], max_ltv, max_day, liqs, actions, lev_days)


def mondays(s: Series, lead: int) -> list[int]:
    return [t for t in range(lead, len(s.dates)) if s.dates[t].weekday() == 0]


def rule_schedule(s: Series, lead: int, W: int, X: float, last_decision_before_end: bool = True) -> dict:
    """Each Monday from the period's start: levered if trailing W-day staking yield minus trailing W-day borrow rate
    is above X (both from values known at that Monday 00:00)."""
    sched = {}
    for t in mondays(s, lead):
        if t == len(s.V) - 1 and last_decision_before_end:
            continue                                   # the last day only closes
        stake = (s.V[t] / s.V[t - W]) ** (365 / W) - 1
        borrow = (s.I[t] / s.I[t - W]) ** (365 / W) - 1
        sched[t] = bool(stake - borrow > X)
    return sched


def spells(sched: dict) -> list[int]:
    """Lengths (in decisions) of the runs of levered decisions, in order."""
    out, run_ = [], 0
    for t in sorted(sched):
        if sched[t]:
            run_ += 1
        elif run_:
            out.append(run_)
            run_ = 0
    if run_:
        out.append(run_)
    return out


def random_schedules(sched: dict, n: int, seed: int) -> list[dict]:
    """Random on/off timing with the rule's own spells (number and lengths, shuffled), placed without overlap and
    with at least one off decision between spells (PLAN.md section 6)."""
    days = sorted(sched)
    lens = spells(sched)
    k, n_dec = len(lens), len(days)
    free = n_dec - sum(lens) - max(0, k - 1)
    rng = np.random.default_rng(seed)
    out = []
    for _ in range(n):
        order = rng.permutation(lens)
        # gaps g0..gk >= 0 summing to `free` (uniform composition), plus the mandatory 1 between spells
        cuts = np.sort(rng.choice(free + k, size=k, replace=False))
        gaps = np.diff(np.r_[-1, cuts, free + k]) - 1
        flags, pos = [False] * n_dec, 0
        for i, ln in enumerate(order):
            pos += gaps[i] + (1 if i > 0 else 0)
            for j in range(pos, pos + ln):
                flags[j] = True
            pos += ln
        out.append(dict(zip(days, flags)))
    return out


def weekly_excess(s: Series, res: Result, lead: int) -> np.ndarray:
    """Weekly excess log return over plain JitoSOL: marks at the period's first day (equity 10, before opening costs)
    and every Monday after it; the last mark is the end, after closing costs."""
    marks = [lead] + [t for t in mondays(s, lead + 1) if t > lead + 1]
    if marks[-1] != len(s.V) - 1:
        marks.append(len(s.V) - 1)
    e = np.array([START_SOL] + [res.equity[t] for t in marks[1:-1]] + [res.final])
    j = s.J[marks]
    return np.diff(np.log(e)) - np.diff(np.log(j))


def stationary_bootstrap(x: np.ndarray, draws: int = 10000, block: float = 4.0, seed: int = 12345) -> np.ndarray:
    """Means of stationary-bootstrap resamples (Politis-Romano), mean block length `block`."""
    rng = np.random.default_rng(seed)
    n = len(x)
    idx = np.empty((draws, n), dtype=np.int64)
    idx[:, 0] = rng.integers(0, n, draws)
    new = rng.random((draws, n)) < 1 / block
    starts = rng.integers(0, n, (draws, n))
    for i in range(1, n):
        idx[:, i] = np.where(new[:, i], starts[:, i], (idx[:, i - 1] + 1) % n)
    return x[idx].mean(axis=1)


def bootstrap_p(x: np.ndarray, draws: int = 10000, seed: int = 12345) -> dict:
    m = stationary_bootstrap(x, draws=draws, seed=seed)
    obs = float(x.mean())
    return {"weeks": int(len(x)), "mean_weekly_excess_log": obs,
            "p_one_sided": float(np.mean(m - obs >= obs)),
            "uncentred_share_at_or_below_zero": float(np.mean(m <= 0))}
