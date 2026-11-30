"""Unlock events from DefiLlama's public emissions dataset (schedules only: no price is read here).

Reads <scratch>/llama/<slug>.json and writes events_all.csv and tokens_llama.csv next to this script.
The field unlockUsdChart (unlock values in dollars, i.e. prices) is never opened.

An event is one UTC day of one token with a cliff (a block released that day) or the start of a linear stream.
Sizes are shares of the unlocked supply at the end of the day before (all sections DefiLlama documents, burned
sections left out): DefiLlama's modelled stand-in for circulating supply.

Usage: python -I events.py
"""
import bisect
import csv
import glob
import json
import os
import sys
from collections import defaultdict
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import ECO, EXCLUDED_FROM_SUPPLY, HERE, SCRATCH, TEAM_INV  # noqa: E402


def day_of(ts):
    return datetime.fromtimestamp(int(ts), tz=timezone.utc).date()


def group_of(cat):
    if cat in TEAM_INV:
        return "teaminv"
    if cat in ECO:
        return "eco"
    return "other"


def supply_series(d):
    """Daily total unlocked supply (sum over sections, forward-filled), as {date: amount}."""
    label_cat = {}
    for cat, labels in (d.get("categories") or {}).items():
        for lab in labels:
            label_cat[lab] = cat
    per_section = []
    for sec in (d.get("documentedData") or {}).get("data", []) or []:
        if label_cat.get(sec.get("label")) in EXCLUDED_FROM_SUPPLY:
            continue
        pts = {}
        for p in sec.get("data", []) or []:
            try:
                pts[day_of(p["timestamp"])] = float(p.get("unlocked") or 0.0)
            except (KeyError, TypeError, ValueError):
                continue
        if pts:
            per_section.append(pts)
    if not per_section:
        return {}
    days = sorted(set().union(*[set(p) for p in per_section]))
    out, last = {}, [0.0] * len(per_section)
    for dd in days:
        for i, p in enumerate(per_section):
            if dd in p:
                last[i] = p[dd]
        out[dd] = sum(last)
    return out


def supply_before(series, sorted_days, day0):
    """Unlocked supply at the end of the last documented day before day0 (0 if none)."""
    i = bisect.bisect_left(sorted_days, day0) - 1
    return series[sorted_days[i]] if i >= 0 else 0.0


def main():
    files = sorted(glob.glob(os.path.join(SCRATCH, "llama", "*.json")))
    files = [f for f in files if not os.path.basename(f).startswith("_")]
    rows, toks, bad = [], [], []
    for f in files:
        slug = os.path.basename(f)[:-5]
        try:
            d = json.load(open(f))
        except (OSError, ValueError):
            bad.append(slug)
            continue
        m = d.get("metadata") or {}
        series = supply_series(d)
        sdays = sorted(series)
        total = m.get("total") or (d.get("supplyMetrics") or {}).get("maxSupply") or 0
        ev = defaultdict(lambda: defaultdict(float))
        for ue in m.get("unlockEvents", []) or []:
            try:
                ts = int(ue["timestamp"])
            except (KeyError, TypeError, ValueError):
                continue
            d0 = day_of(ts)
            for a in ue.get("cliffAllocations", []) or []:
                amt = float(a.get("amount") or 0.0)
                if amt > 0:
                    ev[d0]["cliff_" + group_of(a.get("category"))] += amt
            for a in ue.get("linearAllocations", []) or []:
                prev = float(a.get("previousRatePerWeek") or 0.0)
                new = float(a.get("newRatePerWeek") or 0.0)
                if a.get("unlockType") != "linear_start" and prev > 0:
                    continue  # rate changes of a running stream are not events
                if new <= 0:
                    continue
                end = a.get("endTimestamp")
                span = 30.0 if not end else max(0.0, min(30.0, (int(end) - ts) / 86400.0))
                ev[d0]["lin30_" + group_of(a.get("category"))] += new * span / 7.0
        first_day = next((dd for dd in sdays if series[dd] > 0), None)
        n_kept = 0
        for d0 in sorted(ev):
            e = ev[d0]
            sb = supply_before(series, sdays, d0)
            row = {
                "slug": slug, "gecko_id": d.get("gecko_id") or "", "day0": d0.isoformat(),
                "supply_before": round(sb, 4), "total_supply": total,
            }
            big = False
            for k in ("cliff_teaminv", "cliff_eco", "cliff_other", "lin30_teaminv", "lin30_eco", "lin30_other"):
                row[k] = round(e.get(k, 0.0), 4)
                pct = 100.0 * e.get(k, 0.0) / sb if sb > 0 else ""
                row["pct_" + k] = round(pct, 5) if pct != "" else ""
                if pct != "" and k != "cliff_other" and k != "lin30_other" and pct >= 0.1:
                    big = True
            if big:
                rows.append(row)
                n_kept += 1
        toks.append({
            "slug": slug, "name": d.get("name") or "", "gecko_id": d.get("gecko_id") or "",
            "first_unlocked_day": first_day.isoformat() if first_day else "", "total_supply": total,
            "n_unlock_days_ge_0.1pct": n_kept, "categories": "|".join(sorted((d.get("categories") or {}).keys())),
        })
    with open(os.path.join(HERE, "events_all.csv"), "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    with open(os.path.join(HERE, "tokens_llama.csv"), "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(toks[0].keys()))
        w.writeheader()
        w.writerows(toks)
    print(f"files {len(files)}, unreadable {len(bad)} {bad[:10]}, tokens {len(toks)}, event days >=0.1% {len(rows)}")


if __name__ == "__main__":
    main()
