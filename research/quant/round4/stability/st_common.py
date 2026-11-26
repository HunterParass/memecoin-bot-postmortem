"""Round 4, stability: shared setup. The 58 pre-blind days (Aug 10 - Oct 16 2026), the lab, the registered fresh
scorer's own functions, and the small statistics every table uses (lift, day-resampled intervals, AUC).

Environment (set here before qlab loads): QLAB_DATA = this folder's cache/data (a mirror of
/home/user/claudebot-data-combined made of links, where the rule's outcomes are built), QLAB_HOLDOUT_FROM=2099-12-31,
QLAB_FINAL_EXAM=1 (only to unlock the spent fresh days Oct 7 - 16). Nothing on or after Oct 17 is ever read.
"""
from __future__ import annotations

import importlib.util
import math
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
QUANT = ROOT / "research" / "quant"
NG = QUANT / "round2" / "nevergrad"
CACHE = HERE / "cache"
OUT = HERE / "out"
SRC_DATA = Path("/home/user/claudebot-data-combined")
DATA = CACHE / "data"
LAST_DAY = "2026-10-16"          # blinding: never a day on or after Oct 17
FRESH_FROM = "2026-10-07"
CHANGE_TS = 1791477180.0         # 2026-10-08 16:33:00 UTC: pump.fun's overflow buy, first seen (PUMP_CHANGES_NOV15)
SEED, BOOT = 7, 2000

os.environ["QLAB_DATA"] = str(DATA)
os.environ["QLAB_HOLDOUT_FROM"] = "2099-12-31"
os.environ["QLAB_FINAL_EXAM"] = "1"
for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(k, "2")
for p in (NG, QUANT, ROOT, ROOT / "research"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))


def mirror() -> None:
    """cache/data: links to the combined folder's data subfolders and small root files (copied), so the outcomes
    this study builds land here and never in the shared folder."""
    import shutil

    DATA.mkdir(parents=True, exist_ok=True)
    for sub in ("days", "curve", "pools", "wallets", "meta"):
        dst = DATA / sub
        if not dst.exists():
            os.symlink(SRC_DATA / sub, dst)
    for f in SRC_DATA.iterdir():
        if f.is_file() and not (DATA / f.name).exists():
            shutil.copyfile(f, DATA / f.name)


def lab():
    import qlab

    assert Path(qlab.DATA).resolve() == DATA.resolve(), qlab.DATA
    return qlab


def score_fresh():
    """The registered one-shot scorer (round3/fresh-data/score_fresh.py), imported as a module (its folder has a
    hyphen), for its registry, feature and cut functions: the frozen candidates are applied exactly as there."""
    p = QUANT / "round3" / "fresh-data" / "score_fresh.py"
    spec = importlib.util.spec_from_file_location("score_fresh", p)
    if "score_fresh" in sys.modules:
        return sys.modules["score_fresh"]
    m = importlib.util.module_from_spec(spec)
    sys.modules["score_fresh"] = m          # its dataclasses look their module up here
    spec.loader.exec_module(m)
    return m


def check_days(ds) -> list:
    ds = sorted(set(ds))
    if ds and ds[-1] > LAST_DAY:
        raise RuntimeError(f"{ds[-1]} is past {LAST_DAY}: the blind starts Oct 17")
    return ds


def period(day: str) -> str:
    return "fresh" if day >= FRESH_FROM else "old"


def week_of(day: str) -> str:
    from datetime import datetime, timedelta

    d = datetime.strptime(day, "%Y-%m-%d")
    return (d - timedelta(days=d.weekday())).strftime("%Y-%m-%d")


# ---------------------------------------------------------------------------------------------- statistics


def lift(x, skip):
    import numpy as np

    x, skip = np.asarray(x, float), np.asarray(skip, bool)
    ok = ~np.isnan(x)
    x, skip = x[ok], skip[ok]
    if not len(x) or (~skip).sum() == 0:
        return float("nan")
    return float(x[~skip].mean() - x.mean())


def lift_wo_top1(x, skip):
    import numpy as np

    x, skip = np.asarray(x, float), np.asarray(skip, bool)
    ok = ~np.isnan(x)
    x, skip = x[ok], skip[ok]
    keep = np.argsort(x, kind="stable")[:len(x) - len(x) // 100]
    return lift(x[keep], skip[keep])


def boot_lift(x, skip, days, boot=BOOT, seed=SEED):
    """90% interval of the lift, whole days resampled (the ratio of resampled sums, ng_wf.score's way)."""
    import numpy as np

    x, skip, days = np.asarray(x, float), np.asarray(skip, bool), np.asarray(days)
    ok = ~np.isnan(x)
    x, skip, days = x[ok], skip[ok], days[ok]
    u, inv = np.unique(days, return_inverse=True)
    dd = np.zeros((len(u), 4))
    np.add.at(dd[:, 0], inv, np.where(skip, 0, x))
    np.add.at(dd[:, 1], inv, (~skip).astype(float))
    np.add.at(dd[:, 2], inv, x)
    np.add.at(dd[:, 3], inv, 1.0)
    rng = np.random.default_rng(seed)
    t = dd[rng.integers(0, len(u), (boot, len(u)))].sum(axis=1)
    lf = t[:, 0] / np.maximum(t[:, 1], 1) - t[:, 2] / np.maximum(t[:, 3], 1)
    return float(np.quantile(lf, 0.05)), float(np.quantile(lf, 0.95))


def boot_mean(x, days, boot=BOOT, seed=SEED):
    import numpy as np

    x, days = np.asarray(x, float), np.asarray(days)
    ok = ~np.isnan(x)
    x, days = x[ok], days[ok]
    u, inv = np.unique(days, return_inverse=True)
    s, n = np.bincount(inv, x, len(u)), np.bincount(inv, None, len(u))
    rng = np.random.default_rng(seed)
    pick = rng.integers(0, len(u), (boot, len(u)))
    m = s[pick].sum(1) / np.maximum(n[pick].sum(1), 1)
    return float(np.quantile(m, 0.05)), float(np.quantile(m, 0.95))


def auc(y, s):
    """P(a random positive scores above a random negative), ties half; NaN scores left out."""
    import numpy as np
    from scipy.stats import rankdata

    y, s = np.asarray(y, float), np.asarray(s, float)
    ok = ~np.isnan(s) & ~np.isnan(y)
    y, s = y[ok], s[ok]
    n1, n0 = y.sum(), (1 - y).sum()
    if n1 == 0 or n0 == 0:
        return float("nan")
    r = rankdata(s)
    return float((r[y == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))


def boot_auc(y, s, days, boot=BOOT, seed=SEED):
    """90% interval of an AUC, whole days resampled (rank-based on the resampled set; vectorised by day weights)."""
    import numpy as np

    y, s, days = np.asarray(y, float), np.asarray(s, float), np.asarray(days)
    ok = ~np.isnan(s) & ~np.isnan(y)
    y, s, days = y[ok], s[ok], days[ok]
    u, inv = np.unique(days, return_inverse=True)
    rng = np.random.default_rng(seed)
    out = []
    order = np.argsort(s, kind="stable")
    s_o, y_o, d_o = s[order], y[order], inv[order]
    # ties: group equal scores
    grp = np.r_[0, np.cumsum(s_o[1:] != s_o[:-1])]
    for _ in range(boot):
        w = np.bincount(rng.integers(0, len(u), len(u)), minlength=len(u)).astype(float)[d_o]
        wp, wn = w * y_o, w * (1 - y_o)
        n1, n0 = wp.sum(), wn.sum()
        if n1 == 0 or n0 == 0:
            continue
        gp = np.bincount(grp, wp)
        gn = np.bincount(grp, wn)
        below = np.cumsum(gn) - gn
        out.append(float((gp * (below + 0.5 * gn)).sum() / (n1 * n0)))
    return float(np.quantile(out, 0.05)), float(np.quantile(out, 0.95))


def summary(x, days, weeks=None):
    """mean, median, mean without the top 1%, the day-resampled 90% interval, weeks up."""
    import numpy as np

    x = np.asarray(x, float)
    ok = ~np.isnan(x)
    xs = np.sort(x[ok])
    o = {"n": int(ok.sum())}
    if not ok.any():
        return o
    o["mean"] = float(xs.mean())
    o["median"] = float(np.median(xs))
    o["mean_wo_top1"] = float(xs[:len(xs) - len(xs) // 100].mean())
    o["lo90"], o["hi90"] = boot_mean(x, days)
    if weeks is not None:
        import pandas as pd

        w = pd.Series(x[ok]).groupby(np.asarray(weeks)[ok]).mean()
        o["weeks_up"] = f"{int((w > 0).sum())}/{len(w)}"
    return o


def fmt(v, f="+.2f"):
    if v is None or (isinstance(v, float) and math.isnan(v)):
        return "n/a"
    return format(v, f)
