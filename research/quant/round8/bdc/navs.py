"""Each BDC's published NAV per share and the day it became public (from SEC data only; no price is read).

Usage: python -I navs.py <scratch-root> [coverage]
Writes nav_points.csv here: one row per company and period end with
  cik, period_end, kind (Q = quarter end, FY = fiscal year end), nav (as filed in the latest filing that reports it),
  nav_filed (that filing's date: the share basis; splits after it are applied in prepare.py), nav_first (as first
  tagged) and nav_first_filed, published (the filing date of the company's own 10-Q / 10-K for that period end, from
  its submissions history; if none matches, the first XBRL filing that carries the value: later, so conservative),
  pub_source (report or xbrl).
Only facts from forms 10-Q, 10-K and their amendments are used (prospectus figures are left out).
With "coverage", also prints, for every scheduled decision date, how many listed BDCs had their latest report's NAV
in the data (dates only; no NAV value is looked at).
"""
import bisect
import csv
import datetime as dt
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fetch_sec  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
PERIODIC = ("10-Q", "10-K", "10-Q/A", "10-K/A", "10-KT", "10-KT/A")


def day(s):
    return dt.date.fromisoformat(s)


def report_map(root, cik):
    """{period end: (first filing date of a 10-Q/10-K for it, form)} from the submissions history."""
    s = json.load(open(os.path.join(root, "sec_subs", f"CIK{cik}.json")))
    out = {}
    for f in fetch_sec.filings_of(root, cik, s):
        if f["form"] in PERIODIC and f["report"]:
            e = f["report"]
            orig = not f["form"].endswith("/A")
            key = (0 if orig else 1, f["filed"])   # the original report wins over an amendment; then the earliest
            if e not in out or key < out[e][2]:
                out[e] = (f["filed"], f["form"].split("/")[0], key)
    return out


def nav_facts(root, cik):
    p = os.path.join(root, "sec_facts", f"CIK{cik}.json")
    if not os.path.exists(p):
        return None
    f = json.load(open(p))
    rows = f["facts"].get("us-gaap", {}).get("NetAssetValuePerShare", {}).get("units", {}).get("USD/shares", [])
    return [r for r in rows if r.get("form") in PERIODIC and r.get("val") is not None and r["val"] > 0]


def build(root):
    bdcs = list(csv.DictReader(open(os.path.join(HERE, "bdc_list.csv"))))
    out = []
    for b in bdcs:
        facts = nav_facts(root, b["cik"])
        if not facts:
            continue
        rmap = report_map(root, b["cik"])
        ends = sorted(rmap)
        by_end = {}
        for r in facts:
            by_end.setdefault(r["end"], []).append(r)
        for e, rs in sorted(by_end.items()):
            # match the fact's date to one of the company's own period ends (within 3 days)
            match = None
            i = bisect.bisect_left(ends, e)
            for j in (i - 1, i):
                if 0 <= j < len(ends) and abs((day(ends[j]) - day(e)).days) <= 3:
                    match = ends[j]
            last = max(rs, key=lambda r: (r["filed"], r["accn"]))
            first = min(rs, key=lambda r: (r["filed"], r["accn"]))
            if match:
                pub, form, _ = rmap[match]
                src = "report"
            else:
                pub, form, src = first["filed"], first["form"].split("/")[0], "xbrl"
            out.append({"cik": b["cik"], "period_end": e, "kind": "FY" if form.startswith("10-K") else "Q",
                        "nav": last["val"], "nav_filed": last["filed"], "nav_first": first["val"],
                        "nav_first_filed": first["filed"], "published": max(pub, e), "pub_source": src})
    with open(os.path.join(HERE, "nav_points.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(out[0]))
        w.writeheader()
        w.writerows(out)
    print("NAV points:", len(out), "companies:", len({r["cik"] for r in out}))
    return out


def schedule(first_year=2017, last="2026-11-25"):
    """Scheduled quarterly decision dates (calendar dates; the first trading day on or after is used later)."""
    out = []
    for y in range(first_year, 2027):
        for m in (3, 5, 8, 11):
            d = f"{y}-{m:02d}-20"
            if d <= last:
                out.append(d)
    return out


def coverage(root, points):
    """Dates only: at each scheduled date, of the BDCs with a listing sign that had filed a 10-Q/10-K in the
    previous 200 days, how many have the NAV of their latest filed report in nav_points."""
    bdcs = [b for b in csv.DictReader(open(os.path.join(HERE, "bdc_list.csv"))) if fetch_sec.listed_sign(b)]
    have = {}
    for r in points:
        have.setdefault(r["cik"], set()).add(r["period_end"])
    rmaps = {b["cik"]: report_map(root, b["cik"]) for b in bdcs}
    excluded = json.load(open(os.path.join(HERE, "frozen.json")))["excluded"]
    for d in schedule():
        alive = cov = 0
        for b in bdcs:
            if "" < b["n54c"] < d or b["cik"] in excluded:   # not a BDC then, or notes-only listing
                continue
            rmap = rmaps[b["cik"]]
            known = [(v[0], e) for e, v in rmap.items() if v[0] < d]
            if not known:
                continue
            pub, e = max(known)
            if (day(d) - day(pub)).days > 200:
                continue
            alive += 1
            ends = have.get(b["cik"], set())
            if any(abs((day(x) - day(e)).days) <= 3 for x in ends):
                cov += 1
        print(d, "alive with a listing sign:", alive, "latest NAV in data:", cov, f"({cov / max(alive, 1):.0%})")


if __name__ == "__main__":
    if len(sys.argv) not in (2, 3):
        sys.exit(__doc__)
    pts = build(sys.argv[1])
    if len(sys.argv) == 3 and sys.argv[2] == "coverage":
        coverage(sys.argv[1], pts)
