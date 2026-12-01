"""Turn the Cleveland Fed's monthly nowcast chart file into one row per CPI release (PLAN.md section 4).

    python -I parse_nowcast.py --json <scratch>/clev/nowcast_month.json --out releases.csv --daily nowcast_daily.csv

For each target month: the BLS release date (the chart's "CPI <Mon>" marker), the last headline and core CPI nowcasts
dated before that day (what a trader could read the day before and on the morning of the release), the first
published actual for the month (the chart shows the first release) and the previous month's first actual (the
"no-change" placebo forecast).
"""
import argparse
import csv
import json
from datetime import date

MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def fnum(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def label_date(label, y, m):
    """MM/DD label -> date, choosing the year that puts it nearest the target month (charts run ~2 months on)."""
    mm, dd = (int(x) for x in label.split("/"))
    best = None
    for yy in (y - 1, y, y + 1):
        try:
            d = date(yy, mm, dd)
        except ValueError:
            continue
        gap = abs((d - date(y, m, 15)).days)
        if best is None or gap < best[0]:
            best = (gap, d)
    return best[1]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--daily", required=True, help="also write every daily nowcast here (month, date, cpi, core)")
    a = ap.parse_args()
    daily = []
    charts = json.load(open(a.json))
    rows = {}
    for c in charts:
        y, m = (int(x) for x in c["chart"]["subcaption"].split("-"))
        ds = {d["seriesname"]: d["data"] for d in c["dataset"]}
        n = len(ds["CPI Inflation"])
        days, release = [], None
        for i in range(n):
            tt = ds["CPI Inflation"][i].get("tooltext", "").split("{br}")
            d = label_date(tt[1], y, m)
            days.append(d)
            vh = fnum(ds["CPI Inflation"][i].get("value"))
            vc = fnum(ds["Core CPI Inflation"][i].get("value"))
            if vh is not None or vc is not None:
                daily.append([f"{y}-{m:02d}", d.isoformat(), vh, vc])
            if f"CPI {MON[m - 1]}" in tt[3:] and release is None:
                release = d
        act_h = act_c = None
        for i in range(n):
            act_h = act_h if act_h is not None else fnum(ds["Actual CPI Inflation"][i].get("value"))
            act_c = act_c if act_c is not None else fnum(ds["Actual Core CPI Inflation"][i].get("value"))
        now_h = now_c = None
        now_day = None
        if release is not None:
            for i in range(n):
                if days[i] >= release:
                    continue
                vh = fnum(ds["CPI Inflation"][i].get("value"))
                vc = fnum(ds["Core CPI Inflation"][i].get("value"))
                if vh is not None:
                    now_h, now_day = vh, days[i]
                if vc is not None:
                    now_c = vc
        rows[(y, m)] = {"month": f"{y}-{m:02d}", "release": release.isoformat() if release else "",
                        "nowcast_day": now_day.isoformat() if now_day else "",
                        "nowcast_cpi": now_h, "nowcast_core": now_c, "actual_cpi": act_h, "actual_core": act_c}
    keys = sorted(rows)
    with open(a.out, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["month", "release", "nowcast_day", "nowcast_cpi", "nowcast_core", "actual_cpi", "actual_core",
                    "prev_actual_cpi", "prev_actual_core"])
        for k in keys:
            r = rows[k]
            pk = (k[0] - 1, 12) if k[1] == 1 else (k[0], k[1] - 1)
            p = rows.get(pk, {})
            w.writerow([r["month"], r["release"], r["nowcast_day"], r["nowcast_cpi"], r["nowcast_core"],
                        r["actual_cpi"], r["actual_core"], p.get("actual_cpi"), p.get("actual_core")])
    with open(a.daily, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["month", "date", "nowcast_cpi", "nowcast_core"])
        w.writerows(daily)
    print("months", len(keys), "daily rows", len(daily))


if __name__ == "__main__":
    main()
