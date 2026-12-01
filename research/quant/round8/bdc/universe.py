"""The study's BDC list (PLAN.md section 3): universe.csv here, from bdc_list.csv, nav_points.csv and frozen.json.

Usage: python -I universe.py
A member: a BDC (814- file number) with a 10-Q/10-K filed on or after Jul 1, 2021, common stock on NYSE or Nasdaq
(a current ticker there, or for a dead BDC the ticker in frozen.json "dead_tickers"), and at least one NAV per share
in company facts. frozen.json "excluded" lists companies left out by hand, with the reason (e.g. only notes listed).
Membership ends at an N-54C (withdrawal of the BDC election) or, for a company now traded over the counter, at its
last Form 25 / 25-NSE (delisting).
"""
import csv
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fetch_sec  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))


def main():
    fz = json.load(open(os.path.join(HERE, "frozen.json")))
    navc = {r["cik"] for r in csv.DictReader(open(os.path.join(HERE, "nav_points.csv")))}
    out, left = [], []
    for r in csv.DictReader(open(os.path.join(HERE, "bdc_list.csv"))):
        if not (fetch_sec.listed_sign(r) and r["last_periodic"] >= "2021-07-01") or "" < r["n54c"] < "2021-07-01":
            continue
        c = r["cik"]
        why = None
        tick, exch = r["tickers"].split(), r["exchanges"].split()
        if c in fz["excluded"]:
            why = fz["excluded"][c]
        elif tick:
            t = next((t for t, x in zip(tick, exch) if x in ("Nasdaq", "NYSE")), tick[0])
        elif c in fz["dead_tickers"]:
            t = fz["dead_tickers"][c][0]
        else:
            why = "no ticker known"
        if why is None and c not in navc:
            why = "no NAV per share in company facts"
        if why:
            left.append({"cik": c, "name": r["name"], "reason": why})
            continue
        end = r["n54c"]
        if exch and not any(x in ("Nasdaq", "NYSE") for x in exch) and r["last_delisting"]:
            end = min(end or r["last_delisting"], r["last_delisting"])
        out.append({"cik": c, "name": r["name"], "ticker": t, "old_tickers": " ".join(fz["old_tickers"].get(t, [])),
                    "exchange": exch[0] if exch else "(dead)", "bdc_from": r["bdc_from"], "n54c": end,
                    "fy_end": r["fy_end"],
                    "first_periodic": r["first_periodic"], "last_periodic": r["last_periodic"]})
    with open(os.path.join(HERE, "universe.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(out[0]))
        w.writeheader()
        w.writerows(sorted(out, key=lambda x: x["ticker"]))
    with open(os.path.join(HERE, "universe_left_out.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["cik", "name", "reason"])
        w.writeheader()
        w.writerows(left)
    print("members:", len(out), "left out:", len(left))
    for x in left:
        print("  left out:", x["name"], "-", x["reason"])


if __name__ == "__main__":
    main()
