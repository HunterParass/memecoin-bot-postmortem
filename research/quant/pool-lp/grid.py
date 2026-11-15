"""Runs a family of variants over the discovery days (each day's pools loaded once) and scores them: the whole of
discovery, the choosing weeks (Aug 10-30) and the checking weeks (Aug 31 - Sep 13), walk forward.

  python grid.py <family> [days...]      # families: see FAMILIES; rows cached in cache/rows_<family>.parquet
"""

from __future__ import annotations

import json
import sys
import time

import numpy as np
import pandas as pd

import mm
import poolmodel as pm
import qlab
import strategies as st

CHOOSE_TO = "2026-08-31"        # choose on the days before, check on the days from


def fam_lp():
    v = {}
    for t0 in (2, 30, 60):
        for t1 in (60, 120, 300, 600, 898):
            if t1 > t0:
                v[f"lp t{t0}-{t1}"] = (lambda cs, d, t0=t0, t1=t1: st.lp(cs, d, t0, t1))
    return v


def fam_dip():
    v = {}
    for d in (0.15, 0.20, 0.30, 0.40, 0.50):
        for m in (1, 2, 4):
            v[f"dip d{d:.2f} m{m}"] = (lambda cs, day, d=d, m=m: st.dip_buy(cs, day, d, m_exit=m))
    return v


def fam_ref():
    return {"hold 2-300": lambda cs, d: st.hold(cs, d, 2, 300), "hold 2-60": lambda cs, d: st.hold(cs, d, 2, 60)}


def fam_ride():
    v = {}
    for xm in (35, 45, 60):
        for nl in (5, 10, 15):
            v[f"ride x{xm} n{nl}"] = (lambda cs, d, xm=xm, nl=nl: st.agent_ride(cs, d, xm, nl))
    return v


_EL = None


def eligible(day):
    global _EL
    if _EL is None:
        co = qlab.coins()
        _EL = co[co["eligible"]]
    return _EL[_EL["day"] == day]


def fam_boost():
    v = {"boost hyb": dict(mode="hyb"), "boost now": dict(mode="now")}
    for n in (3, 5, 10, 20):
        v[f"boost agent n{n}"] = dict(mode="agent", n=n)
    for lv in ((1.2,), (1.3,), (1.5,), (2.0,), (1.2, 1.4), (1.25, 1.5, 2.0), (1.2, 1.3, 1.4, 1.5, 1.6)):
        v[f"boost limit {'/'.join(f'{x:g}' for x in lv)}"] = dict(mode="limit", levels=lv)
    return {k: (lambda cs, d, kw=kw: st.boost_exit(cs, d, eligible(d), **kw)) for k, kw in v.items()}


def fam_scalp():
    v = {}
    for xm in (21, 23, 25, 27):
        for early in (1.0, 2.0, 3.0):
            v[f"scalp x{xm} e{early:g}"] = (lambda cs, d, xm=xm, early=early: st.agent_scalp(cs, d, xm, early))
    return v


def fam_scalp2():
    v = {}
    for xm in (21, 23, 25):
        for early in (1.0, 2.0, 3.0):
            for ml in (0.6, 1.0):
                v[f"scalp x{xm} e{early:g} left{ml:g}"] = (
                    lambda cs, d, xm=xm, early=early, ml=ml: st.agent_scalp(cs, d, xm, early, min_left=ml))
    return v


FAMILIES = {"lp": fam_lp, "dip": fam_dip, "ref": fam_ref, "ride": fam_ride, "boost": fam_boost, "scalp": fam_scalp,
            "scalp2": fam_scalp2}


def run(family: str, variants: dict, days: list[str]) -> pd.DataFrame:
    rows = []
    for d in days:
        t = time.time()
        cs = mm.load(d)
        for name, fn in variants.items():
            for r in fn(cs, d):
                r["variant"] = name
                rows.append(r)
        print(d, len(cs), f"{time.time() - t:.0f}s", flush=True)
    df = pd.DataFrame(rows)
    df.to_parquet(pm.CACHE / f"rows_{family}.parquet", index=False)
    return df


def score(df: pd.DataFrame, tried: int) -> None:
    for name, g in df.groupby("variant", sort=False):
        rows = g.to_dict("records")
        a = [r for r in rows if r["day"] < CHOOSE_TO]
        b = [r for r in rows if r["day"] >= CHOOSE_TO]
        ea, eb = qlab.evaluate(a, boot=500), qlab.evaluate(b, boot=500)
        print(qlab.report(name, rows, tried))
        print(f"    choose {ea.get('n', 0)} mean {ea.get('mean', float('nan')):+.2f} wo1% "
              f"{ea.get('mean_wo_top1pct', float('nan')):+.2f} | check {eb.get('n', 0)} mean "
              f"{eb.get('mean', float('nan')):+.2f} wo1% {eb.get('mean_wo_top1pct', float('nan')):+.2f} | max open "
              f"{mm.most_open(rows)}", flush=True)


if __name__ == "__main__":
    fam = sys.argv[1]
    days = sys.argv[2:] or qlab.days("discovery")
    variants = FAMILIES[fam]()
    df = run(fam, variants, days)
    score(df, len(variants))
