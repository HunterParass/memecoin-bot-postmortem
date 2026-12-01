"""The point-in-time universe (PLAN.md section 2): at each half-year start, the 30 eligible USDT spot altcoins with the
largest quote volume in the 30 days before. Reads volumes only (the quote-volume column of daily klines).

Steps (each resumable):
  python -I universe.py agg     list aggTrades monthly file sizes per symbol (the pre-filter; listings only)
  python -I universe.py rank    download the previous month's daily klines for the top 60 by aggTrades size and rank
Writes universe.json (committed) and the raw listings to the scratch folder.
"""
import json
import os
import re
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script dir
from common import HERE, VISION, eligible, get, raw_dir, read_zip_csv, s3_list, to_ms

DATES = [f"{y}-{m}-01" for y in range(2019, 2027) for m in ("01", "07")]
N_PRE = 60
N_PRE_WIDE = 100
N_UNI = 30
# Bases checked by hand (names only) as not crypto altcoins; see universe.json "excluded_by_hand".
BY_HAND = {"SPCXB": "a tokenised SpaceX share (Binance stock tokens end in B; listed from June 2026), not crypto"}


def prev_month(d):
    t = pd.Timestamp(d) - pd.Timedelta(days=1)
    return f"{t.year}-{t.month:02d}"


def listing():
    return json.loads((raw_dir("listing") / "listing.json").read_text())


def do_agg():
    lst = listing()
    d = raw_dir("aggsizes")
    out_f = d / "aggsizes.json"
    done = json.loads(out_f.read_text()) if out_f.exists() else {}
    need_months = {prev_month(x) for x in DATES}
    syms = [s for s, ms in lst.items() if s != "BTCUSDT" and eligible(s)
            and any(x[:7] in ms for x in DATES)]
    print(len(syms), "symbols to list", flush=True)
    for j, s in enumerate(syms, 1):
        if s in done:
            continue
        ks = s3_list(f"data/spot/monthly/aggTrades/{s}/", delimiter=False, sizes=True)
        sizes = {}
        for k, b in ks:
            m = re.search(r"-(\d{4}-\d{2})\.zip$", k)
            if m and m.group(1) in need_months:
                sizes[m.group(1)] = b
        done[s] = sizes
        if j % 50 == 0:
            out_f.write_text(json.dumps(done))
            print(j, "/", len(syms), flush=True)
    out_f.write_text(json.dumps(done))
    print("done", len(done), flush=True)


def rank_date(date, lst, agg, dd, n_pre):
    m0, pm = date[:7], prev_month(date)
    cands = [s for s in agg if m0 in lst.get(s, {})]
    cands.sort(key=lambda s: -agg[s].get(pm, 0))
    pre = [s for s in cands if agg[s].get(pm, 0) > 0][:n_pre]
    end = pd.Timestamp(date)
    start = end - pd.Timedelta(days=30)
    rows = []
    for rank_agg, s in enumerate(pre, 1):
        f = dd / f"{s}-1d-{pm}.npz"
        if not f.exists():
            b = get(f"{VISION}/data/spot/monthly/klines/{s}/1d/{s}-1d-{pm}.zip", ok404=True)
            if b is None:
                np.savez(f, t=np.array([], dtype="int64"), qv=np.array([]))
            else:
                df = read_zip_csv(b)
                np.savez(f, t=to_ms(df.iloc[:, 0]), qv=df.iloc[:, 7].to_numpy(dtype="float64"))
        z = np.load(f)
        t = pd.to_datetime(z["t"], unit="ms")
        ok = (t >= start) & (t < end)
        qv = z["qv"][ok]
        days = int((qv > 0).sum())
        if days >= 15:
            rows.append((s, float(qv.sum()), float(qv[qv > 0].mean()), days, rank_agg))
    rows = [r for r in rows if r[0][:-4] not in BY_HAND]
    rows.sort(key=lambda r: -r[1])
    return rows[:N_UNI], cands, pre


def do_rank():
    lst = listing()
    agg = json.loads((raw_dir("aggsizes") / "aggsizes.json").read_text())
    dd = raw_dir("daily1d")
    out = {"dates": {}, "prefilter_check": {}}
    for date in DATES:
        n_pre = N_PRE
        while True:
            top, cands, pre = rank_date(date, lst, agg, dd, n_pre)
            near_edge = sum(1 for x in top if x[4] > n_pre - 15)
            # Amendment 1: when 3 or more of the 30 sit in the pre-filter's last 15 ranks, widen it from 60 to 100
            if near_edge >= 3 and n_pre < N_PRE_WIDE and len(pre) == n_pre:
                n_pre = N_PRE_WIDE
                continue
            break
        out["dates"][date] = [{"base": s[:-4], "qv30_usd": round(v), "avg_daily_qv_usd": round(a), "days": d,
                               "aggtrades_rank": r} for s, v, a, d, r in top]
        out["prefilter_check"][date] = {"n_candidates": len(cands), "n_prefiltered": len(pre),
                                        "top30_from_last_15_prefilter_ranks": near_edge,
                                        "worst_agg_rank_in_top30": max((x[4] for x in top), default=None)}
        print(date, len(cands), "candidates;", len(pre), "pre-filtered;", [x[0][:-4] for x in top], flush=True)
    out["excluded_by_hand"] = BY_HAND
    (HERE / "universe.json").write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    {"agg": do_agg, "rank": do_rank}[sys.argv[1]]()
