"""Inputs of the dead-fund census (PLAN.md section 7), gently. Metadata only.

Usage: python -I -B fetch_census.py <scratch-root> lists|subs|modes
  lists: <root>/efts_census/ncsr_<part>.json, def14a_<part>.json   (N-CSR/N-CSRS filed in 2016; DEF 14A filed
         2015-07-01 .. 2017-06-30)
  subs:  <root>/subs/<cik>.json   data.sec.gov filing lists of the candidates (both lists, plus round8/cef's CIKs)
  modes: <root>/efts_modes/<Q>_<cik>.json   for each listed CEF that died after 2016 (census.py's classification):
         the documents with its CIK matching Q_CONV, Q_MERGE, Q_LIQ from 30 months before to 6 months after death
"""
import csv
import datetime as dt
import glob
import json
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sec  # noqa: E402

NCSR_PARTS = [("2016-01-01", "2016-03-31"), ("2016-04-01", "2016-06-30"), ("2016-07-01", "2016-09-30"),
              ("2016-10-01", "2016-12-31")]
DEF_PARTS = [(f"{y}-{m1:02d}-01", f"{y}-{m2:02d}-{d2}") for y in (2015, 2016, 2017)
             for m1, m2, d2 in ((1, 3, 31), (4, 6, 30), (7, 9, 30), (10, 12, 31))
             if "2015-07-01" <= f"{y}-{m1:02d}-01" <= "2017-04-01"]


def lists(root):
    d = os.path.join(root, "efts_census")
    os.makedirs(d, exist_ok=True)
    for a, b in NCSR_PARTS:
        o = sec.cached_search(os.path.join(d, f"ncsr_{a}.json"),
                              {"forms": "N-CSR,N-CSRS", "dateRange": "custom", "startdt": a, "enddt": b})
        print("ncsr", a, o["total"], len(o["rows"]), flush=True)
    for a, b in DEF_PARTS:
        o = sec.cached_search(os.path.join(d, f"def14a_{a}.json"),
                              {"forms": "DEF 14A", "dateRange": "custom", "startdt": a, "enddt": b})
        print("def14a", a, o["total"], len(o["rows"]), flush=True)


def candidates(root):
    d = os.path.join(root, "efts_census")

    def ciks(pattern):
        s = set()
        for p in glob.glob(os.path.join(d, pattern)):
            for r in json.load(open(p))["rows"]:
                s.update(r["ciks"])
        return s
    a, b = ciks("ncsr_*.json"), ciks("def14a_*.json")
    surv = {r["cik"] for r in csv.DictReader(open(os.path.join(sec.CEF, "ciks.csv"))) if r["cik"]}
    return sorted((a & b) | surv), len(a), len(b), len(a & b), len(surv)


def subs(root):
    cands, na, nb, nab, ns = candidates(root)
    print("N-CSR filers", na, "DEF 14A filers", nb, "both", nab, "survivors", ns, "candidates", len(cands), flush=True)
    d = os.path.join(root, "subs")
    os.makedirs(d, exist_ok=True)
    for i, c in enumerate(cands):
        try:
            sec.submissions(os.path.join(d, c + ".json"), c)
        except Exception as e:
            print("failed:", c, e, file=sys.stderr, flush=True)
        if i % 50 == 0:
            print("subs", i, len(cands), flush=True)


def shift(date, months):
    y, m, dd = map(int, date.split("-"))
    m += months
    y += (m - 1) // 12
    m = (m - 1) % 12 + 1
    return f"{y:04d}-{m:02d}-{min(dd, 28):02d}"


def modes(root):
    import census  # the classification (metadata only)
    dead = [f for f in census.classify(root) if f["status"] == "dead" and f["listed"] and f["death"] >= "2017-01-01"]
    d = os.path.join(root, "efts_modes")
    os.makedirs(d, exist_ok=True)
    today = dt.date.today().isoformat()
    for i, f in enumerate(dead):
        a, b = shift(f["death"], -30), min(shift(f["death"], 6), today)
        for nm, q in (("CONV", sec.Q_CONV), ("MERGE", sec.Q_MERGE), ("LIQ", sec.Q_LIQ)):
            try:
                sec.cached_search(os.path.join(d, f"{nm}_{f['cik']}.json"),
                                  {"q": q, "ciks": f["cik"], "dateRange": "custom", "startdt": a, "enddt": b})
            except Exception as e:
                print("failed:", f["cik"], nm, e, file=sys.stderr, flush=True)
        if i % 25 == 0:
            print("modes", i, len(dead), flush=True)


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[2] not in ("lists", "subs", "modes"):
        sys.exit(__doc__)
    {"lists": lists, "subs": subs, "modes": modes}[sys.argv[2]](sys.argv[1])
