"""A: what the filings show about US cash takeovers (PLAN.md section 5). Descriptive only; no verdict.

Usage: python -I facts_a.py   -> facts_a.json, deals_a.csv (one row per deal: dates and outcome, no prices)
"""
import csv
import datetime as dt
import json
import os
import statistics
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402
import universe as U  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
D = dt.date.fromisoformat
ANNOUNCE_FORMS = {"DEFA14A", "PREM14A", "PREM14C", "SC14D9C", "SC TO-C"}
DELIST_FORMS = {"25", "25-NSE", "15-12B", "15-12G", "15-15D"}
COMPLETION_ITEMS = {"2.01", "3.01", "5.01", "5.06"}
POSITION = 400  # dollars, a fifth of a $2,000 account


def outcomes():
    sb = U.subs("subs_deals")
    out = []
    for deal in U.deals():
        s = sb.get(deal["cik"])
        dd = D(deal["definitive"])
        rec = {**deal, "announce": deal["definitive"], "completion": None, "break": None, "outcome": "no_data",
               "ticker": None}
        if not s or s.get("missing"):
            out.append(rec)
            continue
        rec["ticker"] = U.common_ticker(s.get("tickers"))
        fl = sorted((D(d), f, set((it or "").split(","))) for f, d, it in s["filings"])
        ann = [d for d, f, it in fl if dd - dt.timedelta(days=200) <= d <= dd
               and (f in ANNOUNCE_FORMS or (f == "8-K" and "1.01" in it))]
        if ann:
            rec["announce"] = str(min(ann))
        delist = [d for d, f, it in fl if f in DELIST_FORMS and d >= dd]
        brk = None
        for d, f, it in fl:
            if d > dd + dt.timedelta(days=730):
                break  # Amendment 4: a termination more than two years later is not this deal's break
            if d <= dd or f != "8-K" or "1.02" not in it or it & COMPLETION_ITEMS:
                continue
            if any(d <= x <= d + dt.timedelta(days=60) for x in delist):
                continue  # a completion follows within 60 days: not a break
            if delist and min(delist) < d:
                break  # already completed before this 8-K
            brk = d
            break
        first_delist = min(delist) if delist else None
        if brk:
            rec["break"] = str(brk)
            later = [x for x in delist if brk + dt.timedelta(days=60) < x <= brk + dt.timedelta(days=730)]
            rec["outcome"] = "broken_then_sold" if later else "broken"
            if later:
                rec["completion"] = str(min(later))
        elif first_delist and first_delist <= dd + dt.timedelta(days=730):
            rec["outcome"] = "completed"
            rec["completion"] = str(first_delist)
        else:
            rec["outcome"] = "unresolved"
        out.append(rec)
    return out


def break_losses(deals):
    """Price change of broken targets still on Yahoo: close 5 trading days before the break 8-K to 5 and 20 after."""
    rows = []
    for d in deals:
        if d["outcome"] not in ("broken", "broken_then_sold") or not d["ticker"]:
            continue
        s = C.yahoo("yahoo_broken", d["ticker"])
        if not s:
            rows.append({**d, "priced": False})
            continue
        b = D(d["break"])
        dates = s["dates"]
        i = next((k for k, x in enumerate(dates) if x >= b), None)
        if i is None or i < 5 or i + 20 >= len(dates) or (b - dates[i - 5]).days > 14:
            rows.append({**d, "priced": False})
            continue
        c = s["close"]
        rows.append({**d, "priced": True, "before": float(c[i - 5]), "chg5": float(c[i + 5] / c[i - 5] - 1),
                     "chg20": float(c[i + 20] / c[i - 5] - 1)})
    return rows


def pending_per_day(deals, start, end):
    """Average number of deals pending (announced, not yet completed or broken) per weekday in [start, end]."""
    days = [start + dt.timedelta(days=k) for k in range((end - start).days + 1)]
    days = [x for x in days if x.weekday() < 5]
    n = np.zeros(len(days))
    for d in deals:
        a = D(d["announce"])
        e = d["completion"] if d["outcome"] == "completed" else d["break"]
        if e is None:
            continue
        e = D(e)
        for k, x in enumerate(days):
            if a <= x < e:
                n[k] += 1
    return float(n.mean()), float(n.min()), float(n.max())


def summarize(deals, label):
    n = len(deals)
    cnt = {o: sum(d["outcome"] == o for d in deals) for o in
           ("completed", "broken", "broken_then_sold", "unresolved", "no_data")}
    resolved = cnt["completed"] + cnt["broken"] + cnt["broken_then_sold"]
    days = [(D(d["completion"]) - D(d["announce"])).days for d in deals if d["outcome"] == "completed"]
    q = np.percentile(days, [10, 50, 90]).tolist() if days else None
    return {"label": label, "deals": n, **cnt,
            "share_broken_of_resolved": (cnt["broken"] + cnt["broken_then_sold"]) / resolved if resolved else None,
            "share_broken_not_sold_of_resolved": cnt["broken"] / resolved if resolved else None,
            "days_to_close_p10_p50_p90": q, "days_to_close_mean": statistics.mean(days) if days else None}


def main():
    deals = outcomes()
    with open(os.path.join(HERE, "deals_a.csv"), "w") as f:
        w = csv.DictWriter(f, ["cik", "name", "form", "announce", "definitive", "completion", "break", "outcome",
                               "ticker"], extrasaction="ignore")
        w.writeheader()
        w.writerows(deals)
    fit = [d for d in deals if d["announce"] <= "2018-12-31"]
    sco = [d for d in deals if d["announce"] >= "2019-01-01"]
    res = {"all": summarize(deals, "2009 - Nov 2026"), "fit": summarize(fit, "announced through 2018"),
           "scored": summarize(sco, "announced 2019 - Nov 2026")}
    years = {}
    for d in deals:
        years.setdefault(d["announce"][:4], []).append(d)
    res["by_year"] = {y: summarize(v, y) for y, v in sorted(years.items())}
    res["pending_per_weekday_2019_2025"] = pending_per_day(deals, dt.date(2019, 1, 1), dt.date(2025, 12, 31))
    bl = break_losses(deals)
    pr = [r for r in bl if r["priced"]]
    res["broken_with_ticker"] = len(bl)
    res["broken_priced"] = len(pr)
    if pr:
        c5 = np.array([r["chg5"] for r in pr])
        c20 = np.array([r["chg20"] for r in pr])
        res["break_change_5d"] = {"mean": c5.mean(), "median": float(np.median(c5)), "worst": c5.min(),
                                  "share_down_10pct": float((c5 < -0.10).mean())}
        res["break_change_20d"] = {"mean": c20.mean(), "median": float(np.median(c20)), "worst": c20.min(),
                                   "p10": float(np.percentile(c20, 10))}
        res["break_dollars_on_400"] = {"mean_20d": POSITION * c20.mean(), "worst_20d": POSITION * c20.min(),
                                       "p10_20d": POSITION * float(np.percentile(c20, 10))}
        res["worst_breaks"] = sorted([{k: r[k] for k in ("name", "announce", "break", "ticker", "chg5", "chg20")}
                                      for r in pr], key=lambda r: r["chg20"])[:10]
        res["break_rows"] = [{k: r[k] for k in ("name", "announce", "break", "ticker", "chg5", "chg20")} for r in pr]
    json.dump(res, open(os.path.join(HERE, "facts_a.json"), "w"), indent=1, default=float)
    for k in ("all", "fit", "scored"):
        print(res[k])
    print("pending per weekday", res["pending_per_weekday_2019_2025"], "broken priced", len(pr), "of", len(bl))
    for k in ("break_change_5d", "break_change_20d", "break_dollars_on_400"):
        print(k, res.get(k))


if __name__ == "__main__":
    main()
