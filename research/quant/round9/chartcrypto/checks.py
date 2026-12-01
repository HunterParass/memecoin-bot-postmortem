"""Checks on prices only, before any return is computed (PLAN.md section 1). Writes checks.json.
Usage: python -I checks.py
"""
import json
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)                      # -I leaves the script's folder off the path; this folder is ours
import analysis as A  # noqa: E402
import common as C  # noqa: E402


def main():
    raw = C.raw_dir()
    uni = C.load_universe()
    spans = C.membership(uni)
    months = json.load(open(os.path.join(raw, "listing", "months_1d.json")))
    mask = C.Masker(C.eligible_bases(months))
    data = A.load_all_4h()
    end_ts = pd.Timestamp(C.SCORE[1], tz="UTC") + pd.Timedelta(days=1)
    out = {"members_per_quarter": {q: len(m) for q, m in uni["quarters"].items()},
           "distinct_members": len(spans), "stable_like_flags": uni["flags"], "masked_tickers": len(mask.map)}
    missing_coins = [mask(b) for b in spans if b not in data]
    out["members_without_4h_data"] = missing_coins
    tot_bars = tot_fill = 0
    per_coin = {}
    partial = 0
    days = 0
    for b, df in data.items():
        df = df[df.index < end_ts]
        in_mem = np.zeros(len(df), dtype=bool)
        for s, e in spans[b]:
            in_mem |= (df.index >= s) & (df.index < e)
        nf = 0
        nb = 0
        for seg, n_fill in C.segments(df, "4h"):
            m = np.zeros(len(seg), dtype=bool)
            for s, e in spans[b]:
                m |= (seg.index >= s) & (seg.index < e)
            filled_mask = ~seg.index.isin(df.index)
            nf += int((filled_mask & m).sum())
            nb += int(m.sum())
            d = C.to_daily(seg)
            dm = np.zeros(len(d), dtype=bool)
            for s, e in spans[b]:
                dm |= (d.index >= s) & (d.index < e)
            partial += int(((d["n4h"] < 6) & dm).sum())
            days += int(dm.sum())
        tot_bars += nb
        tot_fill += nf
        if nb and nf / nb > 0.005:
            per_coin[mask(b)] = {"member_bars": nb, "filled": nf, "share": round(nf / nb, 4)}
    out["member_4h_bars"] = tot_bars
    out["member_4h_bars_filled"] = tot_fill
    out["filled_share"] = tot_fill / max(tot_bars, 1)
    out["coins_over_0.5pct_filled"] = per_coin
    out["member_days"] = days
    out["member_days_with_fewer_than_6_bars"] = partial
    # daily closes built from 4h against Binance's own 1d files (ranking months; BTC, ETH, SOL and all members)
    diffs = []
    n_cmp = 0
    for q in C.quarter_starts():
        m = C.ranking_month(q)
        for b in uni["quarters"][q.strftime("%Y-%m-%d")]:
            p = os.path.join(raw, "binance1d", f"{b}USDT-1d-{m}.zip")
            if b not in data or not os.path.exists(p):
                continue
            d1 = C.read_kline_zip(p)["close"]
            d4 = C.to_daily(data[b])["close"]
            common = d1.index.intersection(d4.index)
            if len(common) == 0:
                continue
            rel = np.abs(d4.loc[common].to_numpy() / d1.loc[common].to_numpy() - 1)
            n_cmp += len(common)
            diffs += list(rel)
    diffs = np.array(diffs)
    out["daily_from_4h_vs_1d_file"] = {"days_compared": n_cmp, "share_identical": float(np.mean(diffs < 1e-9)),
                                       "share_over_0.5pct": float(np.mean(diffs > 0.005)),
                                       "max_rel_diff": float(diffs.max()) if len(diffs) else None}
    json.dump(out, open(os.path.join(HERE, "checks.json"), "w"), indent=1)
    print(json.dumps({k: v for k, v in out.items() if k not in ("members_per_quarter",)}, indent=1)[:3000])


if __name__ == "__main__":
    main()
