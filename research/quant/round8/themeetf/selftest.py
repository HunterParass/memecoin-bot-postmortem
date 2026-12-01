"""Synthetic self-test of the bar (PLAN.md section 6), run before scoring; reads no price.

A launch calendar like the scored one (Jan 2020 - Nov 2025, a 2021 boom), monthly excess returns over SPY with
shocks shared by all specialized funds, by theme group and by fund; broad launches with smaller shocks. With no
planted effect the bar must almost never pass; with a planted -6% a year (-0.5% a month) it should usually pass.
Writes selftest.json.
"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script's folder
from common import HERE, SEED, dump_json  # noqa: E402
from core import boot_launch_months, boot_series, month_range, null_draws, null_mean_gaps  # noqa: E402

ALPHA = 0.0125
MONTHS = month_range(202001, 202611)
LAUNCH_MONTHS = month_range(202001, 202511)


def one(rng, mu, nb=1000):
    T = len(MONTHS)
    f = rng.normal(0, 0.03, T)                     # shared by all specialized funds (growth/tech regimes)
    g = rng.normal(0, 0.04, (25, T))               # theme groups
    fb = rng.normal(0, 0.012, T)                   # shared by broad funds
    spec, broad = [], []
    for li, m in enumerate(LAUNCH_MONTHS):
        boom = 2.5 if 202101 <= m <= 202112 else 1.0
        for _ in range(rng.poisson(5 * boom)):
            grp = rng.integers(0, 25)
            ex = f + g[grp] + rng.normal(0, 0.06, T) - mu   # fund minus SPY, monthly
            spec.append((li, m, ex))
        for _ in range(rng.poisson(10)):
            broad.append((li, m, fb + rng.normal(0, 0.02, T)))
    out = {}
    for name, H in (("T1", 12), ("T2", 36)):
        rows = [(m, -ex[li + 1:li + 1 + H].sum()) for li, m, ex in spec if li + H < T]
        brows = [(m, -ex[li + 1:li + 1 + H].sum()) for li, m, ex in broad if li + H < T]
        gaps = np.array([x for _, x in rows])
        p1, _ = boot_launch_months(gaps, [m for m, _ in rows], 202001, 202511, n=nb, seed=int(rng.integers(1e9)))
        bym = {}
        for i, (m, _) in enumerate(brows):
            bym.setdefault(m, []).append(i)
        pools = null_draws([{"month": m} for m, _ in rows], bym)
        nm, _ = null_mean_gaps(pools, [x for _, x in brows], n=nb, seed=int(rng.integers(1e9)))
        pos = float(np.mean(nm >= gaps.mean()))
        tot, cnt = np.zeros(T), np.zeros(T)
        for li, m, ex in spec:
            seg = slice(li + 1, min(li + 1 + H, T))
            tot[seg] += -ex[seg]
            cnt[seg] += 1
        x = np.where(cnt > 0, tot / np.maximum(cnt, 1), 0.0)[1:]
        p2, _ = boot_series(x, n=nb, seed=int(rng.integers(1e9)))
        out[name] = {"per_launch": p1 < ALPHA and gaps.mean() > 0, "calendar": p2 < ALPHA and x.mean() > 0,
                     "null": pos < ALPHA}
        out[name]["all"] = all(out[name].values())
        if name == "T2":  # T4: the same calendar series minus 3% a year borrow
            x4 = x - 0.03 / 12 * (cnt[1:] > 0)
            p4, _ = boot_series(x4, n=nb, seed=int(rng.integers(1e9)))
            out["T4"] = {"calendar": p4 < ALPHA and x4.mean() > 0}
    return out


def main():
    rng = np.random.default_rng(SEED)
    res = {}
    for label, mu, reps in (("no effect", 0.0, 300), ("planted -6% a year", 0.005, 200),
                            ("planted -12% a year", 0.01, 200)):
        agg = {}
        for _ in range(reps):
            o = one(rng, mu)
            for t, d in o.items():
                for k, v in d.items():
                    agg.setdefault(f"{t}.{k}", []).append(bool(v))
        res[label] = {k: float(np.mean(v)) for k, v in sorted(agg.items())}
        print(label, res[label], flush=True)
    dump_json(res, os.path.join(HERE, "selftest.json"))


if __name__ == "__main__":
    main()
