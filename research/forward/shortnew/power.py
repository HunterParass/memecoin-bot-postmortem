"""Power of the SHORTNEW bar (no download). Like round8/leads_sens (its power() and its ACT/PNUT trades, read from
leads_sens/short/short_sens.json), but for this read's whole bar: whole listing months of shortnew's 168 scored
trades plus ACT and PNUT (170: the review's fairer edge) are drawn until a simulated test has n shorts; it passes
if the mean minus T-bills and the mean minus the random-shorts null are both > 0 with month-block bootstrap
P < 0.05 (the uncentred null check is near 0 at these edges and is not simulated). Also the edge halved, and n at the
4 yearly reads at 4.8 listings a month less the share this read's automatic pump.fun rule removes (from the 2025
validation; --excluded-share); and the whole test with its stop rules, at the observed edge and at an edge of zero.
Writes power.json.

  python -I power.py [--excluded-share 0.0]
"""
import argparse
import csv
import json
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
SRC = HERE.parents[1] / "quant" / "round8"


def sim_power(x, y, months, n, sims=1000, draws=1000, alpha=0.05, seed=7):
    labs = sorted(set(months))
    g = np.array([labs.index(m) for m in months])
    Sx = np.bincount(g, weights=x, minlength=len(labs))
    Sy = np.bincount(g, weights=y, minlength=len(labs))
    N = np.bincount(g, minlength=len(labs)).astype(float)
    rng = np.random.default_rng(seed)
    wins = 0
    for _ in range(sims):
        k = int(np.ceil(n / N.mean() * 1.5)) + 5
        pick = rng.integers(0, len(labs), size=k)
        m = int(np.searchsorted(np.cumsum(N[pick]), n)) + 1
        sx, sy, nn = Sx[pick[:m]], Sy[pick[:m]], N[pick[:m]]
        dr = rng.integers(0, m, size=(draws, m))
        ok = True
        for s in (sx, sy):
            obs = s.sum() / nn.sum()
            bm = s[dr].sum(1) / nn[dr].sum(1)
            ok &= obs > 0 and np.mean(bm - obs >= obs) < alpha
        wins += ok
    return wins / sims


def with_stops(ret, x, y, months, cuts, sims=1000, draws=1000, alpha=0.05, seed=11, zero_edge=False):
    """Share of whole simulated tests (interim reads at the trade counts in `cuts`, the last one final) that pass at
    the final read: a stop at an interim read (60+ shorts and a mean return <= 0; 100+ and mean minus T-bills <= 0;
    more than 10% wiped out after 60+) ends the test as a fail. Also the share stopped early. zero_edge: every short's
    return and both gaps shifted so their means are 0 (the result the independent checks point to)."""
    labs = sorted(set(months))
    g = np.array([labs.index(m) for m in months])
    if zero_edge:
        ret, x, y = ret - ret.mean(), x - x.mean(), y - y.mean()
    Sr = np.bincount(g, weights=ret, minlength=len(labs))
    Sx = np.bincount(g, weights=x, minlength=len(labs))
    Sy = np.bincount(g, weights=y, minlength=len(labs))
    Sw = np.bincount(g, weights=(ret <= -1).astype(float), minlength=len(labs))
    N = np.bincount(g, minlength=len(labs)).astype(float)
    rng = np.random.default_rng(seed)
    wins = stopped = 0
    for _ in range(sims):
        k = int(np.ceil(cuts[-1] / N.mean() * 1.5)) + 5
        pick = rng.integers(0, len(labs), size=k)
        c = np.cumsum(N[pick])
        stop = False
        for n in cuts[:-1]:
            m = int(np.searchsorted(c, n)) + 1
            nn = N[pick[:m]].sum()
            if (nn >= 60 and Sr[pick[:m]].sum() <= 0) or (nn >= 100 and Sx[pick[:m]].sum() <= 0) or \
                    (nn >= 60 and Sw[pick[:m]].sum() / nn > 0.10):
                stop = True
                break
        if stop:
            stopped += 1
            continue
        m = int(np.searchsorted(c, cuts[-1])) + 1
        sx, sy, nn = Sx[pick[:m]], Sy[pick[:m]], N[pick[:m]]
        dr = rng.integers(0, m, size=(draws, m))
        ok = True
        for sv in (sx, sy):
            obs = sv.sum() / nn.sum()
            bm = sv[dr].sum(1) / nn[dr].sum(1)
            ok &= obs > 0 and np.mean(bm - obs >= obs) < alpha
        wins += ok
    return wins / sims, stopped / sims


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--excluded-share", type=float, default=0.0)
    a = ap.parse_args()
    rows = [r for r in csv.DictReader(open(SRC / "shortnew" / "trades_score.csv")) if r["option"] == "h7_x1_nostop"]
    ret = np.array([float(r["ret"]) for r in rows])
    tb = np.array([float(r["tbill"]) for r in rows])
    nm = np.array([float(r["null_mean"] or "nan") for r in rows])
    mon = [r["day"][:7] for r in rows]
    extra = json.loads((SRC / "leads_sens" / "short" / "short_sens.json").read_text())["act_pnut_trades"]
    nov = np.nanmean([n for n, m in zip(nm, mon) if m == "2024-11"])
    ret = np.append(ret, [t["ret"] for t in extra])
    tb = np.append(tb, [t["tbill"] for t in extra])
    nm = np.append(nm, [nov] * len(extra))          # their null twins were never priced: November 2024's mean
    mon = mon + ["2024-11"] * len(extra)
    nm = np.where(np.isnan(nm), np.nanmean(nm), nm)
    x, y = ret - tb, ret - nm
    out = {"trades": len(ret), "edge_vs_tbill": float(x.mean()), "edge_vs_null": float(y.mean()),
           "excluded_share_assumed": a.excluded_share, "by_n": {}, "by_n_half_edge": {}, "reads": {}}
    for n in (60, 100, 150, 200, 230, 260, 300):
        out["by_n"][n] = sim_power(x, y, mon, n)
        out["by_n_half_edge"][n] = sim_power(x - x.mean() / 2, y - y.mean() / 2, mon, n)
        print(n, out["by_n"][n], out["by_n_half_edge"][n], flush=True)
    rate = 4.8 * (1 - a.excluded_share)
    for name, months in (("1", 12), ("2", 24), ("3", 36), ("final", 48)):
        n = int(round(rate * months))
        out["reads"][name] = {"expected_shorts": n, "power": sim_power(x, y, mon, n),
                              "power_half_edge": sim_power(x - x.mean() / 2, y - y.mean() / 2, mon, n)}
        print(name, out["reads"][name], flush=True)
    cuts = [out["reads"][r]["expected_shorts"] for r in ("1", "2", "3", "final")]
    for lab, kw in (("observed_edge", {}), ("zero_edge", {"zero_edge": True})):
        pw, st = with_stops(ret, x, y, mon, cuts, **kw)
        out[f"whole_test_with_stops_{lab}"] = {"pass_at_final": pw, "stopped_early": st}
        print("with stops", lab, pw, st, flush=True)
    (HERE / "power.json").write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
