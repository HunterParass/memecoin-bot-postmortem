"""The study's statistics on top of engine.py: per-grid event tables, T1/T2 statistics with their bootstraps and
placebo positions, and the trading portfolios for T3-T5. Used by selftest.py, fit.py and score.py."""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402
import engine as E  # noqa: E402

CTRL = tuple(f"C{i}" for i in range(len(common.OFFSETS)))


def fine_grids(a, placebo=0, coarse=False):
    S = common.FINE[a]
    g = {"R": (S, 0.0)}
    g.update({f"C{i}": (S, f) for i, f in enumerate(common.OFFSETS)})
    for j, f in enumerate(common.random_offsets()[:placebo]):
        g[f"P{j}"] = (S, f)
    if coarse:
        S2 = common.COARSE[a]
        g["RC"] = (S2, 0.0)
        g.update({f"CC{i}": (S2, f) for i, f in enumerate(common.OFFSETS)})
    return g


def horizons(A):
    """Speed horizons: minutes for crypto (15m, 1h, 4h, 1d), trading days for ETFs (1)."""
    return (15, 60, 240, 1440) if A.crypto else (1,)


def event_tables(A, kappa, grids, want=("touch", "cross")):
    """{grid: {"touch": {bar, dir, day, out}, "cross": {bar, dir, day, cont: {h: array}}}}"""
    ev = E.level_events(A, kappa, grids, want)
    out = {}
    for g, kinds in ev.items():
        out[g] = {}
        if "touch" in kinds:
            t = kinds["touch"]
            out[g]["touch"] = {"bar": t["bar"], "dir": t["dir"], "lev": t["lev"], "day": A.day[t["bar"]],
                               "out": E.races(A, kappa, t)}
        if "cross" in kinds:
            c = kinds["cross"]
            out[g]["cross"] = {"bar": c["bar"], "dir": c["dir"], "lev": c["lev"], "day": A.day[c["bar"]],
                               "cont": {h: E.speeds(A, c, h) for h in horizons(A)}}
    return out


def period_days(start, end):
    return np.arange(np.datetime64(start, "D"), np.datetime64(end, "D") + 1)


def _daily(days, ev_day, w, mask):
    di = (ev_day[mask] - days[0]).astype(np.int64)
    ok = (di >= 0) & (di < len(days))
    return np.bincount(di[ok], weights=np.asarray(w, float)[mask][ok], minlength=len(days))


def t1_arrays(tab, days, grids_r, grids_c):
    """Per-day counts (bounce, cross) for the round grids and the pooled control grids."""
    res = {}
    for name, gs in (("R", grids_r), ("C", grids_c)):
        b = np.zeros(len(days))
        c = np.zeros(len(days))
        for g in gs:
            t = tab[g]["touch"]
            b += _daily(days, t["day"], np.ones(len(t["out"])), t["out"] == 1)
            c += _daily(days, t["day"], np.ones(len(t["out"])), t["out"] == 0)
        res[name] = (b, c)
    return res


def t2_arrays(tab, days, grids_r, grids_c, h):
    res = {}
    for name, gs in (("R", grids_r), ("C", grids_c)):
        s = np.zeros(len(days))
        k = np.zeros(len(days))
        for g in gs:
            x = tab[g]["cross"]
            v = x["cont"][h]
            ok = np.isfinite(v)
            s += _daily(days, x["day"], np.where(ok, v, 0.0), ok)
            k += _daily(days, x["day"], np.ones(len(v)), ok)
        res[name] = (s, k)
    return res


def rate(b, c):
    return b / (b + c) if (b + c) > 0 else np.nan


def t1_stat(arrs):
    """arrs: {asset: {"R": (b, c), "C": (b, c)}} of daily arrays; equal-weight mean of (round - control) rates."""
    d = [rate(v["R"][0].sum(), v["R"][1].sum()) - rate(v["C"][0].sum(), v["C"][1].sum()) for v in arrs.values()]
    return float(np.nanmean(d))


def t1_boot(arrs, starts):
    per = []
    for v in arrs.values():
        bR, cR = E.boot_sum(v["R"][0], starts), E.boot_sum(v["R"][1], starts)
        bC, cC = E.boot_sum(v["C"][0], starts), E.boot_sum(v["C"][1], starts)
        with np.errstate(invalid="ignore", divide="ignore"):
            per.append(bR / (bR + cR) - bC / (bC + cC))
    with np.errstate(all="ignore"):
        import warnings
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            return np.nanmean(np.vstack(per), axis=0)


def t2_stat(arrs):
    d = []
    for v in arrs.values():
        sR, kR = v["R"][0].sum(), v["R"][1].sum()
        sC, kC = v["C"][0].sum(), v["C"][1].sum()
        d.append(sR / kR - sC / kC if kR > 0 and kC > 0 else np.nan)
    return float(np.nanmean(d))


def t2_boot(arrs, starts):
    per = []
    for v in arrs.values():
        sR, kR = E.boot_sum(v["R"][0], starts), E.boot_sum(v["R"][1], starts)
        sC, kC = E.boot_sum(v["C"][0], starts), E.boot_sum(v["C"][1], starts)
        with np.errstate(invalid="ignore", divide="ignore"):
            per.append(sR / kR - sC / kC)
    import warnings
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return np.nanmean(np.vstack(per), axis=0)


def placebo_position(stat, others):
    others = np.asarray(others, float)
    others = others[np.isfinite(others)]
    return float((1 + np.sum(others >= stat)) / (1 + len(others)))


# ---------------------------------------------------------------- trading


def rule_entries(tab_g, rule):
    if rule == "R1":   # fade: a touch from above (support)
        t = tab_g["touch"]
        return t["bar"][t["dir"] == -1]
    if rule == "R2":   # follow: an upward cross
        x = tab_g["cross"]
        return x["bar"][x["dir"] == 1]
    raise ValueError(rule)


def sleeve(A, kappa, entries, days, rf, cost, lo_t, hi_t=None):
    lo_bar = A.idx_at(lo_t)
    hi_bar = A.n if hi_t is None else A.idx_at(hi_t)
    e, x, nsig = E.trades(A, kappa, entries, max(lo_bar, A.first_event), hi_bar)
    r = E.sleeve_daily(A, e, x, cost, days, rf)
    net = A.c[x] / A.c[e] * (1 - cost) ** 2 - 1 if len(e) else np.zeros(0)
    return r, {"trades": int(len(e)), "signals": int(nsig), "net": net,
               "hold_bars": (x - e) if len(e) else np.zeros(0)}


def hold_sleeve(A, days, rf, cost, lo_t):
    i0 = max(A.idx_at(lo_t), A.first_event)
    e, x = np.array([i0]), np.array([A.n - 1])
    return E.sleeve_daily(A, e, x, cost, days, rf)


def random_entry_sleeves(A, kappa, nsig, days, rf, cost, lo_t, n_port, rng):
    lo_bar = max(A.idx_at(lo_t), A.first_event)
    out = np.zeros((n_port, len(days)))
    for k in range(n_port):
        ent = rng.integers(lo_bar, A.n - 1, size=nsig) if nsig else np.zeros(0, np.int64)
        e, x, _ = E.trades(A, kappa, ent, lo_bar, A.n)
        out[k] = E.sleeve_daily(A, e, x, cost, days, rf)
    return out


def rf_for(days):
    z = np.load(os.path.join(common.scratch(), "prepared", "tbill.npz"))
    k = np.searchsorted(z["cal"], days)
    return z["daily"][k]
