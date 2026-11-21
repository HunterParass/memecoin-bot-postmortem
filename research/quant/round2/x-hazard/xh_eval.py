"""x-hazard: the paired score of a curve-sale rule against today's rule (no curve stop) on the same buys.

The walk-forward itself is in xh_run.py (wf_grid, wf_hazard). A rule gives an alarm on panel rows (decision times on the 5 s grid). The first alarm on a buy sells it there
(filled 2 s later: the panel's sell_ret); a buy with no alarm keeps today's outcome (base_ret, exitsim's hybrid).
The paired gain a buy = rule - today, 0 where the rule never fires.

Rolling walk-forward (EXITS_ROUND2.md): folds = the 8 ISO weeks Aug 17 - Oct 5; each fold's parameters come from
the weeks before it only; the out-of-sample weeks are stitched.
"""

from __future__ import annotations

import random
import statistics
from datetime import datetime, timedelta

import numpy as np
import pandas as pd

FOLDS = ["2026-08-17", "2026-08-24", "2026-08-31", "2026-09-07", "2026-09-14", "2026-09-21", "2026-09-28",
         "2026-10-05"]


def week_of(day: str) -> str:
    d = datetime.strptime(day, "%Y-%m-%d")
    return (d - timedelta(days=d.weekday())).strftime("%Y-%m-%d")


class Panel:
    """The panel plus per-buy facts, with fast first-alarm lookup."""

    def __init__(self, df: pd.DataFrame, look: bool = False):
        df = df.sort_values(["mint", "k"]).reset_index(drop=True)
        self.df = df
        self.look = look
        self.mints, start = np.unique(df["mint"].to_numpy(), return_index=True)
        order = np.argsort(start)
        self.mints, start = self.mints[order], start[order]
        self.start = start
        self.end = np.append(start[1:], len(df))
        self.coin_of_row = np.repeat(np.arange(len(self.mints)), self.end - self.start)
        first = df.iloc[start]
        self.day = first["day"].to_numpy()
        self.week = np.array([week_of(d) for d in self.day])
        self.ng = first["ng"].to_numpy(bool)
        sc, bc = ("look_sell_ret", "look_base_ret") if look else ("sell_ret", "base_ret")
        self.base = first[bc].to_numpy(float)
        self.sell = df[sc].to_numpy(float)
        self.okrow = np.isfinite(self.sell)
        if look:
            self.okrow &= ~df["before_look"].to_numpy(bool)

    def first_alarm(self, alarm: np.ndarray) -> np.ndarray:
        """Row index of each buy's first alarm (-1: none)."""
        a = alarm & self.okrow
        idx = np.where(a)[0]
        out = np.full(len(self.mints), -1)
        if len(idx):
            cr = self.coin_of_row[idx]
            u, fi = np.unique(cr, return_index=True)
            out[u] = idx[fi]
        return out

    def gains(self, alarm: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """(gain a buy, fired?) for every buy."""
        fa = self.first_alarm(alarm)
        fired = fa >= 0
        g = np.zeros(len(self.mints))
        g[fired] = self.sell[fa[fired]] - self.base[fired]
        return g, fired


def boot_ci(gain: np.ndarray, day: np.ndarray, boot: int = 2000, seed: int = 11) -> tuple[float, float, float]:
    keys = np.unique(day)
    by = {k: gain[day == k] for k in keys}
    sums = np.array([by[k].sum() for k in keys])
    ns = np.array([len(by[k]) for k in keys])
    rng = np.random.default_rng(seed)
    pick = rng.integers(0, len(keys), size=(boot, len(keys)))
    means = sums[pick].sum(1) / ns[pick].sum(1)
    means.sort()
    return float(means[int(0.05 * boot)]), float(means[int(0.95 * boot)]), float((means <= 0).mean())


def summary(P: Panel, gain: np.ndarray, fired: np.ndarray, mask: np.ndarray | None = None) -> dict:
    m = np.ones(len(gain), bool) if mask is None else mask
    g, f, ng, day, wk, base = gain[m], fired[m], P.ng[m], P.day[m], P.week[m], P.base[m]
    lo, hi, p0 = boot_ci(g, day)
    # without the top 1%: the buys whose rule outcome (or today's) is in the top 1%
    rule = base + g
    cut_r = np.quantile(rule, 0.99)
    cut_b = np.quantile(base, 0.99)
    keep = (rule < cut_r) & (base < cut_b)
    gd = np.sort(g)
    folds = {w: float(g[wk == w].mean()) for w in FOLDS if (wk == w).any()}
    return {
        "n": int(len(g)), "gain": float(g.mean()), "lo90": lo, "hi90": hi, "p_le0": p0,
        "gain_wo_top1": float(g[keep].mean()),
        "gain_wo_top1_diff": float(gd[: len(gd) - max(1, len(gd) // 100)].mean()),
        "folds_pos": int(sum(v > 0 for v in folds.values())), "folds": folds,
        "base_mean": float(base.mean()), "rule_mean": float(rule.mean()),
        "fired": int(f.sum()), "ng": int(ng.sum()), "ng_caught": int((f & ng).sum()),
        "grad_sold": int((f & ~ng).sum()), "grads": int((~ng).sum()),
        "gain_on_ng": float(g[f & ng].sum() / max(1, len(g))), "cost_on_grad": float(g[f & ~ng].sum() / max(1, len(g))),
        "ng_gain_each": float(g[f & ng].mean()) if (f & ng).any() else float("nan"),
        "grad_cost_each": float(g[f & ~ng].mean()) if (f & ~ng).any() else float("nan"),
    }


def fixed(P: Panel, alarm: np.ndarray) -> tuple:
    """A rule with no fitted part, scored on the 8 folds (gain, fired, first-alarm rows)."""
    g, f = P.gains(alarm)
    m = np.isin(P.week, FOLDS)
    fa = np.where(m, P.first_alarm(alarm), -1)
    return np.where(m, g, 0.0), f & m, fa


def random_null(P: Panel, alarm: np.ndarray, n: int = 500, seed: int = 3):
    """A same-share random sale: in each day, the rule's number of sales go to random buys of that day, each sold at
    one of the rule's sale ages that day (the row at that age; none if the buy left the curve first).
    Returns (the rule's gain, the nulls' mean, share of nulls >= the rule's, the nulls' 95th percentile)."""
    rng = np.random.default_rng(seed)
    ages = P.df["age"].to_numpy(float)
    return _null(P, P.first_alarm(alarm), ages, rng, n)


def _null(P: Panel, fired_alarm_rows: np.ndarray, ages: np.ndarray, rng, n: int):
    """fired_alarm_rows: the rule's first-alarm row a buy (-1 none)."""
    fa = fired_alarm_rows
    m = np.isin(P.week, FOLDS)
    obs = np.where(fa >= 0, P.sell[np.maximum(fa, 0)] - P.base, 0.0)[m].mean()
    days = np.unique(P.day[m])
    plan = []
    for d in days:
        idx = np.where((P.day == d) & m)[0]
        a = ages[fa[idx][fa[idx] >= 0]]
        plan.append((idx, a))
    res = np.empty(n)
    tot = m.sum()
    for it in range(n):
        s = 0.0
        for idx, a in plan:
            if not len(a):
                continue
            pick = rng.choice(idx, size=len(a), replace=False)
            aa = rng.permutation(a)
            kk = np.ceil(aa / 5.0 - 1e-9).astype(int)
            row = P.start[pick] + kk - 1
            ok = row < P.end[pick]
            row = np.where(ok, row, 0)
            ok &= P.okrow[row]
            s += np.where(ok, P.sell[row] - P.base[pick], 0.0).sum()
        res[it] = s / tot
    return float(obs), float(res.mean()), float((res >= obs).mean()), float(np.quantile(res, 0.95))


def fmt(name: str, s: dict, variants: int | str = "") -> str:
    fl = " ".join(f"{v:+.2f}" for v in s["folds"].values())
    return (f"{name}: gain {s['gain']:+.2f} a buy (90% {s['lo90']:+.2f} to {s['hi90']:+.2f}), "
            f"folds + {s['folds_pos']}/8 [{fl}], w/o top 1% {s['gain_wo_top1']:+.2f}, "
            f"fired {s['fired']}/{s['n']}: never-grads caught {s['ng_caught']}/{s['ng']} "
            f"({s['ng_gain_each']:+.1f} each), graduates sold {s['grad_sold']}/{s['grads']} "
            f"({s['grad_cost_each']:+.1f} each); today {s['base_mean']:+.2f} -> {s['rule_mean']:+.2f}"
            + (f"; variants {variants}" if variants != "" else ""))
