"""Round 4, mood: shared setup. The 58 pre-blind days (Aug 10 - Oct 16 2026), the lab, and the stability study's
data builders (round4/stability/st_data.py, st_wf.py) run unchanged against THIS folder's cache.

Environment (set here before qlab loads): QLAB_DATA = this folder's cache/data (a mirror of
/home/user/claudebot-data-combined made of links, where the rule's outcomes are built), QLAB_HOLDOUT_FROM=2099-12-31,
QLAB_FINAL_EXAM=1 (only to unlock the spent fresh days Oct 7 - 16). Nothing on or after Oct 17 is ever read.

How the stability scripts are reused: they `import st_common as S` and read S.CACHE, S.DATA, S.ROOT ... This module
defines the same names for this folder and registers itself as `st_common` (`use_stability()`), so st_data.py and
st_wf.py build this study's population exactly as they built theirs, into cache/ here.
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
STAB = QUANT / "round4" / "stability"
CACHE = HERE / "cache"
OUT = HERE / "out"
SRC_DATA = Path("/home/user/claudebot-data-combined")
DATA = CACHE / "data"
LAST_DAY = "2026-10-16"          # blinding: never a day on or after Oct 17
BLIND_TS = 1792195200.0          # 2026-10-17 00:00:00 UTC
FRESH_FROM = "2026-10-07"
CHANGE_TS = 1791477180.0         # 2026-10-08 16:33:00 UTC (the stability study's split; unused here)
SEED, BOOT = 7, 2000

os.environ["QLAB_DATA"] = str(DATA)
os.environ["QLAB_HOLDOUT_FROM"] = "2099-12-31"
os.environ["QLAB_FINAL_EXAM"] = "1"
for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(k, "2")
for p in (NG, QUANT, ROOT, ROOT / "research"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))


def use_stability():
    """Make the stability study's scripts importable against this folder (see the module's docstring)."""
    sys.modules["st_common"] = sys.modules[__name__]
    if str(STAB) not in sys.path:
        sys.path.append(str(STAB))


def mirror() -> None:
    """cache/data: links to the combined folder's data subfolders and small root files (copied), so the outcomes
    this study builds land here and never in the shared folder (st_common.mirror's way)."""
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
    hyphen), for its registry, feature and cut functions."""
    p = QUANT / "round3" / "fresh-data" / "score_fresh.py"
    if "score_fresh" in sys.modules:
        return sys.modules["score_fresh"]
    spec = importlib.util.spec_from_file_location("score_fresh", p)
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


def lift(x, skip):
    """kept buys' mean minus all buys' mean (st_common.lift; st_wf.py uses it)."""
    import numpy as np

    x, skip = np.asarray(x, float), np.asarray(skip, bool)
    ok = ~np.isnan(x)
    x, skip = x[ok], skip[ok]
    if not len(x) or (~skip).sum() == 0:
        return float("nan")
    return float(x[~skip].mean() - x.mean())


def boot_lift(x, skip, days, boot=BOOT, seed=SEED):
    """90% interval of the lift, whole days resampled (st_common.boot_lift: the ratio of resampled sums)."""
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


def fmt(v, f="+.2f"):
    if v is None or (isinstance(v, float) and math.isnan(v)):
        return "n/a"
    return format(v, f)
