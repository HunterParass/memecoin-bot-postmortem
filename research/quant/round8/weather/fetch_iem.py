"""NBM guidance (as issued), CLI daily highs and hourly METAR temperatures from the Iowa Environmental Mesonet
(public, keyless). PLAN.md section 2.

    python -I fetch_iem.py --what nbs|cli|asos --out <empty scratch folder>

nbs: for each station, half-year chunks of the NBS archive; only the TXN rows of the 07 and 19 UTC runs (06 and 18
UTC after the bulletin's cycles moved in early May 2026) are kept
(runtime, ftime, txn) in nbs.csv. cli: each station's CLI reports by year (date, high, normal high) in cli.csv.
asos: routine hourly METAR temperatures for the Polymarket stations, reduced to the local-day maximum in asos.csv.
One request about every 5 s (IEM asks scripts to go slowly).
"""
import argparse
import csv
import io
import os
import sys
import time
from datetime import datetime
from zoneinfo import ZoneInfo

import httpx

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import KALSHI, POLY  # noqa: E402

IEM = "https://mesonet.agron.iastate.edu"
OLD = {"KNYC", "KMDW"}            # stations whose fit sample reaches back to Aug 2021
MID = {"KMIA", "KAUS"}            # back to May 2023 anyway (the error window)


def get(c, url, params, sleep=5.0):
    for attempt in range(8):
        try:
            r = c.get(url, params=params)
        except httpx.HTTPError as e:
            print("error", type(e).__name__, flush=True)
            time.sleep(20 * (attempt + 1))
            continue
        time.sleep(sleep)
        if r.status_code == 200 and "Too many requests" not in r.text[:200]:
            return r.text
        print("status", r.status_code, r.text[:80].replace("\n", " "), flush=True)
        time.sleep(30 * (attempt + 1))
    return None


def stations():
    s = {v[0] for v in KALSHI.values()} | {v[0] for v in POLY.values()}
    return sorted(s)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--what", required=True, choices=["nbs", "cli", "asos"])
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    c = httpx.Client(timeout=300, headers={"User-Agent": "research-script"})
    path = os.path.join(a.out, a.what + ".csv")
    done = set()
    if os.path.exists(path):
        with open(path) as f:
            done = {(r[1], r[2]) for r in csv.reader(f) if r and r[0] == "#done"}
    f = open(path, "a", newline="")
    w = csv.writer(f)
    if a.what == "nbs":
        for st in stations():
            y0 = 2021 if st in OLD else 2023
            chunks = []
            for y in range(y0, 2027):
                chunks += [(f"{y}-01-01", f"{y}-07-01"), (f"{y}-07-01", f"{y + 1}-01-01")]
            chunks = [ch for ch in chunks if ch[1] > ("2021-07-01" if st in OLD else "2023-04-01")
                      and ch[0] < "2026-12-01"]
            for s0, s1 in chunks:
                if (st, s0) in done:
                    continue
                s1 = min(s1, "2026-12-01")   # an end date in the future returns nothing
                txt = get(c, IEM + "/cgi-bin/request/mos.py",
                          {"station": st, "model": "NBS", "sts": s0 + "T00:00Z", "ets": s1 + "T00:00Z",
                           "format": "csv"})
                n = 0
                if txt:
                    for r in csv.DictReader(io.StringIO(txt)):
                        if (r.get("txn") and r["runtime"][11:13] in ("06", "07", "18", "19")
                                and r["ftime"][11:13] == "00"):
                            w.writerow([st, r["runtime"], r["ftime"], r["txn"]])
                            n += 1
                w.writerow(["#done", st, s0])
                f.flush()
                print(st, s0, n, flush=True)
    elif a.what == "cli":
        import json
        for st in sorted({v[0] for v in KALSHI.values()}):
            y0 = 2021 if st in OLD else 2023
            for y in range(y0, 2027):
                if (st, str(y)) in done:
                    continue
                txt = get(c, IEM + "/json/cli.py", {"station": st, "year": y})
                n = 0
                if txt:
                    for r in json.loads(txt).get("results", []):
                        w.writerow([st, r.get("valid"), r.get("high"), r.get("high_normal"), r.get("product")])
                        n += 1
                w.writerow(["#done", st, str(y)])
                f.flush()
                print(st, y, n, flush=True)
    else:
        for city, (st, tzname) in sorted(POLY.items()):
            if (st, "all") in done:
                continue
            tz = ZoneInfo(tzname)
            txt = get(c, IEM + "/cgi-bin/request/asos.py",
                      {"station": st[1:], "data": "tmpf", "year1": 2023, "month1": 5, "day1": 1, "year2": 2026,
                       "month2": 11, "day2": 30, "tz": "UTC", "format": "onlycomma", "latlon": "no",
                       "missing": "M", "trace": "T", "report_type": "3"}, sleep=8.0)
            best = {}
            if txt:
                for r in csv.DictReader(io.StringIO(txt)):
                    if r.get("tmpf") in (None, "", "M"):
                        continue
                    t = datetime.strptime(r["valid"], "%Y-%m-%d %H:%M").replace(tzinfo=ZoneInfo("UTC"))
                    d = t.astimezone(tz).date().isoformat()
                    v = float(r["tmpf"])
                    if d not in best or v > best[d]:
                        best[d] = v
            for d in sorted(best):
                w.writerow([st, d, round(best[d], 1)])
            w.writerow(["#done", st, "all"])
            f.flush()
            print(st, len(best), flush=True)
    f.close()


if __name__ == "__main__":
    main()
