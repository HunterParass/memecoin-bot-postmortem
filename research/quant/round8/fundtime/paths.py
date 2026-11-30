"""Descriptive paths (PLAN.md section 6): the average minute-by-minute price path around settlements by funding
bucket, period and year, the same at random non-settlement minutes, other round hours and the session opens, and
trading volume around the timestamp. Run after the freeze.

Usage: python -I paths.py   (writes paths.json)
"""
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script dir
from common import FIT_END, HERE, T0
from engine import DAY, SCORE_LAST, Coin, px, session_anchors

TAUS = np.arange(-60, 62)
KEY = [-60, -45, -30, -20, -15, -10, -5, -2, -1, 0, 1, 2, 5, 10, 15, 20, 30, 45, 61]
BUCKETS = ["B1 <-0.01%", "B2 -0.01..0%", "B3 0..0.01%", "B4 =0.01%", "B5 0.01..0.03%", "B6 >=0.03%"]


def bucket(f):
    f = np.asarray(f)
    b = np.full(len(f), "", dtype=object)
    b[f < -0.0001] = BUCKETS[0]
    b[(f >= -0.0001) & (f < 0)] = BUCKETS[1]
    b[(f >= 0) & (f < 0.0001 - 1e-9)] = BUCKETS[2]
    b[np.abs(f - 0.0001) <= 1e-9] = BUCKETS[3]
    b[(f > 0.0001 + 1e-9) & (f < 0.0003)] = BUCKETS[4]
    b[f >= 0.0003] = BUCKETS[5]
    return b


def path_matrix(arr, anchors):
    """bp return P(a + tau) / P(a) - 1 for every anchor and tau."""
    a = np.asarray(anchors)[:, None]
    base = px(arr, np.asarray(anchors))[:, None]
    return (px(arr, a + TAUS[None, :]) / base - 1) * 1e4


def agg(M, full=False):
    ok = np.all(np.isfinite(M), axis=1)
    M = M[ok]
    n = len(M)
    if n < 2:
        return {"n": int(n)}
    mu = M.mean(0)
    se = M.std(0, ddof=1) / np.sqrt(n)
    out = {"n": int(n), "key": {int(t): [round(float(mu[TAUS == t][0]), 3), round(float(se[TAUS == t][0]), 3)]
                                for t in KEY}}
    # the two windows the rules trade: perp/spot -30..0 and +1..+31
    pre = M[:, TAUS == 0][:, 0] - M[:, TAUS == -30][:, 0]
    post = M[:, TAUS == 31][:, 0] - M[:, TAUS == 1][:, 0]
    out["pre30_bp"] = [round(float(pre.mean()), 3), round(float(pre.std(ddof=1) / np.sqrt(n)), 3)]
    out["post1to31_bp"] = [round(float(post.mean()), 3), round(float(post.std(ddof=1) / np.sqrt(n)), 3)]
    if full:
        out["path"] = [round(float(x), 3) for x in mu]
    return out


def vol_ratio(c, anchors):
    """Perp quote volume at each minute around the anchor relative to the median minute of the prior 24 hours."""
    a = np.asarray(anchors)
    v = c.perp_v
    ref = np.array([np.nanmedian(v[max(x - 60 - DAY, 0):max(x - 60, 1)]) for x in a])
    idx = a[:, None] + TAUS[None, :]
    idx = np.clip(idx, 0, len(v) - 1)
    R = v[idx] / ref[:, None]
    R = R[np.all(np.isfinite(R), axis=1)]
    med = np.median(R, axis=0)
    return {int(t): round(float(med[TAUS == t][0]), 3) for t in (-60, -30, -10, -5, -2, -1, 0, 1, 2, 5, 10, 30, 60)}


def random_anchors(c, start, end, per_day=6, seed=11):
    rng = np.random.default_rng(seed)
    t0 = int((start - T0) / pd.Timedelta(minutes=1))
    t1 = int((end - T0) / pd.Timedelta(minutes=1))
    E = np.flatnonzero(c.dist[t0:t1] >= 90) + t0
    days = E // DAY
    out = []
    for d in np.unique(days):
        pool = E[days == d]
        out.append(rng.choice(pool, size=min(per_day, len(pool)), replace=False))
    return np.sort(np.concatenate(out))


def main():
    res = {}
    for name in ("BTC", "ETH", "SOL"):
        c = Coin(name)
        ev = c.events("all")
        T = ev["t"].to_numpy()
        yr = ev["time"].dt.year.to_numpy()
        per = np.where(ev["time"] < FIT_END, "fit", "scored")
        b_pre = bucket(c.signal_pre(T - 60))
        b_set = bucket(ev["F8_known"].to_numpy())
        r = {"signal": "last settled" if c.use_last_settled else "F^ rebuilt"}
        for series, arr in (("perp", c.perp), ("spot", c.spot)):
            M = path_matrix(arr, T)
            r[series] = {
                "all": agg(M, full=True),
                "by_bucket_pre": {b: agg(M[b_pre == b], full=True) for b in BUCKETS},
                "by_bucket_settled": {b: agg(M[b_set == b]) for b in BUCKETS},
                "by_period_bucket_pre": {p: {b: agg(M[(per == p) & (b_pre == b)]) for b in BUCKETS}
                                         for p in ("fit", "scored")},
                "by_year": {int(y): agg(M[yr == y]) for y in np.unique(yr)},
                "by_year_hi_pre": {int(y): agg(M[(yr == y) & (b_pre == BUCKETS[5])]) for y in np.unique(yr)},
                "by_year_neg_pre": {int(y): agg(M[(yr == y) & np.isin(b_pre, BUCKETS[:2])]) for y in np.unique(yr)},
                "by_year_hi_settled": {int(y): agg(M[(yr == y) & (b_set == BUCKETS[5])]) for y in np.unique(yr)},
                "by_hour": {h: agg(M[ev["time"].dt.hour.to_numpy() == h]) for h in (0, 8, 16)},
            }
        # comparators: random non-settlement minutes, other round hours, session opens
        start, end = T0 + pd.Timedelta(days=1), SCORE_LAST
        R = random_anchors(c, start, end)
        rper = np.where(T0 + pd.to_timedelta(R, unit="min") < FIT_END, "fit", "scored")
        rb = bucket(c.signal_pre(R - 60))
        rh = pd.date_range(start, end, freq="4h")
        rh = rh[rh.hour.isin([4, 12, 20])]
        RH = ((rh - T0) / pd.Timedelta(minutes=1)).astype("int64").to_numpy()
        RH = RH[c.dist[RH] >= 90]
        S = session_anchors(start, end)
        for series, arr in (("perp", c.perp), ("spot", c.spot)):
            MR = path_matrix(arr, R)
            r[series]["random"] = {"all": agg(MR, full=True),
                                   "by_bucket_pre": {b: agg(MR[rb == b]) for b in BUCKETS},
                                   "by_period": {p: agg(MR[rper == p]) for p in ("fit", "scored")}}
            r[series]["round_hours_4_12_20"] = agg(path_matrix(arr, RH), full=True)
            for w, g in S.groupby("which"):
                r[series][f"session_{w}"] = agg(path_matrix(arr, g["t"].to_numpy()), full=True)
        r["volume_ratio_perp"] = {"settlements": vol_ratio(c, T[-3000:]), "random": vol_ratio(c, R[-6000:]),
                                  "round hours 04/12/20": vol_ratio(c, RH[-3000:])}
        # how often each funding level occurred (pre-settlement signal), by year; and >= 0.10%
        sig = c.signal_pre(T - 60)
        r["bucket_counts_by_year"] = {int(y): {**{b: int(np.sum((yr == y) & (b_pre == b))) for b in BUCKETS},
                                               ">=0.10%": int(np.sum((yr == y) & (sig >= 0.001))),
                                               "<=-0.03%": int(np.sum((yr == y) & (sig <= -0.0003)))}
                                      for y in np.unique(yr)}
        res[name] = r
        print(name, "perp all pre30", r["perp"]["all"]["pre30_bp"], "random", r["perp"]["random"]["all"]["pre30_bp"],
              flush=True)
        del c
    (HERE / "paths.json").write_text(json.dumps(res) + "\n")


if __name__ == "__main__":
    main()
