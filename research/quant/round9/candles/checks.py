"""Data checks on prices only, before any return (PLAN.md 1.2): writes checks.json. Usage: python -I checks.py"""
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402
import data as D  # noqa: E402
import engine as E  # noqa: E402


def crypto_checks():
    uni = D.universe()
    out = {"pairs": {}, "sample_1d_vs_built": {}}
    years_of = {}
    for y, coins in uni["years"].items():
        for c in coins:
            for b in c["bases"]:
                years_of.setdefault(b, []).append(int(y))
    for b in sorted(years_of):
        bars = D.binance_4h(b)
        if bars is None:
            out["pairs"][b] = {"missing_data": True}
            continue
        t = bars["t"]
        rec = {"years": years_of[b], "bars_4h": 0, "missing_4h_bars": 0, "gaps_over_3_days": 0, "days": 0,
               "partial_days": 0, "ohlc_inconsistent_bars": 0, "off_grid_bars": 0, "partial_by_year": {}}
        for y in years_of[b]:  # only the years the pair is in the universe (other years were not downloaded)
            m = (t >= D.ymd_to_ms(f"{y}-01-01")) & (t < D.ymd_to_ms(f"{y + 1}-01-01"))
            if not m.any():
                continue
            tt = t[m]
            gaps = np.diff(tt) // (4 * 3600_000) - 1
            d = D.to_daily({k: v[m] for k, v in bars.items()})
            rec["bars_4h"] += int(m.sum())
            rec["missing_4h_bars"] += int(gaps[gaps > 0].sum())
            rec["gaps_over_3_days"] += int(np.sum(np.diff(tt) > D.GAP_CUT_MS))
            rec["days"] += int(len(d["n"]))
            rec["partial_days"] += int(np.sum(d["n"] < 6))
            rec["partial_by_year"][y] = int(np.sum(d["n"] < 6))
            rec["ohlc_inconsistent_bars"] += int(np.sum((bars["h"][m] < np.maximum(bars["o"][m], bars["c"][m]))
                                                        | (bars["l"][m] > np.minimum(bars["o"][m], bars["c"][m]))))
            rec["off_grid_bars"] += int(np.sum(tt % (4 * 3600_000) != 0))
        rec["partial_share"] = rec["partial_days"] / rec["days"] if rec["days"] else 0.0
        out["pairs"][b] = rec
    for b in ("BTC", "ETH"):
        ref = D.binance_1d_sample(b)
        built = D.to_daily(D.binance_4h(b))
        idx = {int(t): i for i, t in enumerate(built["t"])}
        n = ok = 0
        worst = 0.0
        for t, (o, h, l, c) in ref.items():
            if t not in idx:
                continue
            i = idx[t]
            rel = max(abs(built["o"][i] / o - 1), abs(built["h"][i] / h - 1), abs(built["l"][i] / l - 1),
                      abs(built["c"][i] / c - 1))
            n += 1
            ok += rel <= 1e-4
            worst = max(worst, rel)
        out["sample_1d_vs_built"][b] = {"days": n, "equal_within_0.01pct": ok, "worst_rel_diff": worst}
    return out


def stock_checks():
    out = {}
    m = E.build_stocks()
    for t, a in m["assets"].items():
        y = D.yahoo(t)
        info = dict(m["info"][t])
        if y is None:
            info["yahoo"] = "not served"
        else:
            rc, ro, rd = [], [], []
            for i, d in enumerate(a["date"]):
                yc, yo = y["close"].get(d), y["open"].get(d)
                if yc:
                    rc.append(abs(a["c"][i] / yc - 1))
                    rd.append(d[:3])
                if yo and np.isfinite(a["o"][i]) and a["o"][i] > 0:
                    ro.append(abs(a["o"][i] / yo - 1))
            rc, ro, rd = np.array(rc), np.array(ro), np.array(rd)
            info["yahoo"] = {"common_days": int(len(rc)), "close_within_0.1pct": float(np.mean(rc <= 1e-3)),
                             "close_worst": float(rc.max()), "open_within_0.1pct": float(np.mean(ro <= 1e-3)),
                             "open_worst": float(ro.max()),
                             "close_within_0.1pct_by_decade": {dec + "0s": float(np.mean(rc[rd == dec] <= 1e-3))
                                                               for dec in np.unique(rd)}}
        info["first"], info["last"], info["days"] = a["date"][0], a["date"][-1], len(a["date"])
        out[t] = info
    tb = D.tbill()
    ds = sorted(tb)
    out["tbill"] = {"first": ds[0], "last": ds[-1], "days": len(ds)}
    return out


if __name__ == "__main__":
    res = {"crypto": crypto_checks(), "stocks": stock_checks()}
    cp = res["crypto"]["pairs"]
    res["crypto"]["summary"] = {
        "pairs": len(cp), "max_partial_share": max(v.get("partial_share", 0) for v in cp.values()),
        "pairs_over_0.5pct_partial": sorted(k for k, v in cp.items() if v.get("partial_share", 0) > 0.005),
        "total_missing_4h_bars": sum(v.get("missing_4h_bars", 0) for v in cp.values()),
        "pairs_with_gaps_over_3_days": sorted(k for k, v in cp.items() if v.get("gaps_over_3_days", 0) > 0)}
    json.dump(res, open(os.path.join(C.HERE, "checks.json"), "w"), indent=1, default=lambda o: o.item())
    print(json.dumps(res["crypto"]["summary"], indent=1, default=lambda o: o.item()))
    print(json.dumps(res["crypto"]["sample_1d_vs_built"], indent=1, default=lambda o: o.item()))
    for t in ("SPY", "QQQ"):
        s = res["stocks"][t]
        print(t, s["first"], s["last"], s["days"], "bad years:", s["bad_years"], "widened:", s["widened_bars"],
              "dividends:", s["dividends"])
        print("  yahoo:", json.dumps(s["yahoo"]))
    print("tbill:", res["stocks"]["tbill"])
