"""After scoring: each trust's discount history, benchmarks over the test months, and the GBTC conversion path.

Usage: python -I -B describe.py <scratch-root>        writes describe.json here
"""
import datetime as dt
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402
import engine as E  # noqa: E402


def stats(v):
    v = np.asarray(v)
    return {"n": int(len(v)), "median": float(np.median(v)), "p10": float(np.percentile(v, 10)),
            "p90": float(np.percentile(v, 90)), "min": float(v.min()), "max": float(v.max()),
            "share_at_discount": float((v < 0).mean())}


def main(root):
    data = E.load_panel(root)
    out = {"trusts": {}}
    for t, p in data["panel"].items():
        rows = p["rows"]
        listed = p["listed"]
        days = [x for x in sorted(rows) if rows[x]["ratio"] and not rows[x].get("spike")
                and 0.1 <= rows[x]["ratio"] <= 20 and (listed is None or x < listed)]
        if not days:
            continue
        D = [rows[x]["ratio"] - 1 for x in days]
        rec = {"first": days[0], "last": days[-1], **stats(D), "by_year": {}}
        for y in sorted({x.year for x in days}):
            v = [rows[x]["ratio"] - 1 for x in days if x.year == y]
            rec["by_year"][y] = {"median": float(np.median(v)), "min": float(min(v)), "max": float(max(v)),
                                 "n": len(v)}
        i_min = int(np.argmin(D))
        i_max = int(np.argmax(D))
        rec["widest"] = (days[i_min], D[i_min])
        rec["highest_premium"] = (days[i_max], D[i_max])
        rec["value_median_usd"] = float(np.median([rows[x]["close"] * rows[x]["volume"] for x in days]))
        out["trusts"][t] = rec
    # month-end discounts (for the report)
    cal = data["cal"]
    decs = E.decision_dates(cal)
    out["month_end_D"] = {t: {x.isoformat(): round(p["rows"][x]["ratio"] - 1, 4) for x in decs
                              if x in p["rows"] and p["rows"][x]["ratio"]
                              and (p["listed"] is None or x < p["listed"])}
                          for t, p in data["panel"].items()}
    # did wide discounts narrow? month-end discount vs 6 and 12 months later (trust still OTC then)
    narrow = {}
    # closer to NAV = |D| smaller later; the change is |D now| - |D later| in points (positive = closer)
    for label, lo in (("all", None), ("D<=-10%", -0.10), ("D<=-15%", -0.15), ("D<=-30%", -0.30)):
        for h in (6, 12):
            for ex in (False, True):
                diffs, listed_n = [], 0
                for t, ser in out["month_end_D"].items():
                    keys = sorted(ser)
                    fl = E.first_label_month(t)
                    for k in keys:
                        if lo is not None and ser[k] > lo:
                            continue
                        kd = C.d(k)
                        if ex and fl is not None and C.month_add((kd.year, kd.month), 1) >= fl:
                            continue
                        target = C.month_add((kd.year, kd.month), h)
                        later = [x for x in keys if (int(x[:4]), int(x[5:7])) == target]
                        if later:
                            diffs.append((abs(ser[k]) - abs(ser[later[0]]), ser[later[0]] - ser[k]))
                        elif data["panel"][t]["listed"] and C.d(k) < data["panel"][t]["listed"] <= \
                                dt.date(*target, 28):
                            listed_n += 1
                key = f"{label}_{h}m_{'without_conv' if ex else 'with_conv'}"
                a = np.array(diffs) if diffs else np.zeros((0, 2))
                narrow[key] = {"n": len(diffs), "share_closer_to_nav": float((a[:, 0] > 0).mean()) if diffs else None,
                               "share_price_up_vs_nav": float((a[:, 1] > 0).mean()) if diffs else None,
                               "median_change_in_D": float(np.median(a[:, 1])) if diffs else None,
                               "listed_before": listed_n}
    out["narrowing"] = narrow
    # benchmarks over the test months (Jan 31, 2024 close to Nov 30, 2026 close)
    a, b = C.TEST_FIRST, C.DATA_END
    yrs = (b - a).days / 365.25
    bm = {}
    for coin in ("BTC", "ETH", "SOL"):
        px = data["coin_px"][coin]
        bm[coin] = px[b] / px[a] - 1
    bm["SOL_staked_5pct"] = (1 + bm["SOL"]) * 1.05 ** yrs - 1
    bm["SPY"] = data["spy_adj"][b] / data["spy_adj"][a] - 1
    months = E.build_months(data, first=C.TEST_FIRST)
    bm["TBILLS"] = float(np.prod([1 + m["tbill"] for m in months]) - 1)
    out["benchmarks_test"] = {k: {"total": v, "usd_2000": 2000 * (1 + v), "a_year": (1 + v) ** (1 / yrs) - 1}
                              for k, v in bm.items()}
    # monthly benchmark paths for worst falls
    wf = {}
    for coin in ("BTC", "ETH", "SOL"):
        px = data["coin_px"][coin]
        wf[coin] = E.worst_fall([px[m["d1"]] / px[m["d"]] - 1 for m in months])
    wf["SPY"] = E.worst_fall([data["spy_adj"][m["d1"]] / data["spy_adj"][m["d"]] - 1 for m in months])
    out["benchmark_worst_fall_month_ends"] = wf
    # the GBTC conversion path: widest point to the exit, against BTC
    g = data["panel"]["GBTC"]["rows"]
    w_day = out["trusts"]["GBTC"]["widest"][0]
    exit_day = dt.date(2024, 1, 3)
    btc = data["coin_px"]["BTC"]
    out["gbtc_conversion"] = {"widest_day": w_day, "widest_D": out["trusts"]["GBTC"]["widest"][1],
                              "exit_day": exit_day, "D_at_exit": g[exit_day]["ratio"] - 1,
                              "gbtc_return": g[exit_day]["close"] / g[w_day]["close"] - 1,
                              "btc_return": btc[exit_day] / btc[w_day] - 1}
    C.save_json(out, "describe.json")
    for t, r in out["trusts"].items():
        print(t, r["first"], r["last"], "median", round(r["median"], 3), "range", round(r["min"], 3),
              round(r["max"], 3), "at discount", round(r["share_at_discount"], 2))
    print(out["benchmarks_test"])


if __name__ == "__main__":
    if len(sys.argv) not in (2, 3):
        sys.exit(__doc__)
    main(sys.argv[1])
