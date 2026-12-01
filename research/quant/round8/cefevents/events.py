"""Build the event list of round8/cef's 322 funds (PLAN.md section 3) from the filings metadata. No price is read.

Usage: python -I -B events.py <scratch-root>
Reads <root>/efts_events/*.json (fetch_events.py), round8/cef's filings_13d.csv and frozen.json, and the split events
in <root>/yahoo/<ticker>.json (rights offerings). Writes events.csv and events_summary.json here.
"""
import collections
import csv
import datetime as dt
import json
import os
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.environ.get("CEFEV_OUT") or HERE   # dry runs only
sys.path.insert(0, HERE)
import sec  # noqa: E402

START = "2005-01-01"
SPLITS = [1.5, 2, 2.5, 3, 4, 5, 6, 8, 10, 20]


def days_between(a, b):
    return (dt.date.fromisoformat(b) - dt.date.fromisoformat(a)).days


def clusters(rows, gap):
    """Rows sorted by date, split where the gap to the previous row is more than `gap` days."""
    rows = sorted(rows, key=lambda r: (r["date"], r["id"]))
    out = []
    for r in rows:
        if out and days_between(out[-1][-1]["date"], r["date"]) <= gap:
            out[-1].append(r)
        else:
            out.append([r])
    return out


def load(root, kind, cik):
    """The documents of one query whose subject (the first display name) is the fund itself: funds that are
    activists (e.g. Saba's) also appear as the filer of other funds' 13Ds and tender filings (Amendment 1)."""
    p = os.path.join(root, "efts_events", f"{kind}_{cik}.json")
    if not os.path.exists(p):
        return None
    tag = f"(CIK {cik})"
    return [r for r in json.load(open(p))["rows"] if r["names"] and tag in r["names"][0]]


def activist(filer, fz):
    f = filer.upper()
    return not any(w in f for w in fz["non_activist_filers"])


def yahoo_splits(root, t):
    p = os.path.join(root, "yahoo", t + ".json")
    if not os.path.exists(p):
        return None
    try:
        res = json.load(open(p))["chart"]["result"]
    except Exception:
        return None
    if not res:
        return []
    r = res[0]
    off = r["meta"].get("gmtoffset", -18000)
    ev = (r.get("events") or {}).get("splits") or {}
    out = []
    for k, v in ev.items():
        ratio = v["numerator"] / v["denominator"]
        day = dt.datetime.utcfromtimestamp(int(k) + off).strftime("%Y-%m-%d")
        out.append((day, ratio, f"{v['numerator']}:{v['denominator']}"))
    return sorted(out)


def is_rights_ratio(x):
    if not (0.80 <= x <= 1.25) or abs(x - 1) < 0.001:
        return False
    return not any(abs(x / f - 1) < 0.02 or abs(x * f - 1) < 0.02 for f in SPLITS)


def main(root):
    ciks = list(csv.DictReader(open(os.path.join(sec.CEF, "ciks.csv"))))
    fz = json.load(open(os.path.join(sec.CEF, "frozen.json")))
    ev = []
    missing = collections.Counter()
    for c in ciks:
        t, cik = c["ticker"], c["cik"]
        # ---- T: tender offer clusters (60-day gap); preferred-share tenders flagged ----
        T, TP = load(root, "T", cik), load(root, "TP", cik)
        if T is None or TP is None:
            missing["T"] += 1
        else:
            pref_ids = {r["id"] for r in TP}
            for cl in clusters(T, 60):
                npref = sum(r["id"] in pref_ids for r in cl)
                has_ti = any(r["root"] == "SC TO-I" or r["form"].startswith("SC TO-I") for r in cl)
                ev.append({"ticker": t, "cik": cik, "type": "T_pref" if npref > 0.5 * len(cl) else "T",
                           "announce": cl[0]["date"], "complete": cl[-1]["date"] if has_ti else "",
                           "docs": len(cl), "pref_docs": npref,
                           "forms": "|".join(sorted({r["form"] for r in cl})), "filer": ""})
        # ---- S: "standstill" document clusters (365-day gap) ----
        S = load(root, "S", cik)
        if S is None:
            missing["S"] += 1
        else:
            for cl in clusters(S, 365):
                ev.append({"ticker": t, "cik": cik, "type": "S", "announce": cl[0]["date"], "complete": "",
                           "docs": len(cl), "pref_docs": 0, "forms": "|".join(sorted({r["form"] for r in cl})),
                           "filer": ""})
        # ---- R: rights offerings (Yahoo's small "splits" = ex-rights dates; announcement from efts) ----
        ys = yahoo_splits(root, t)
        R = load(root, "R", cik)
        if ys is None or R is None:
            missing["R"] += 1
        else:
            for day, ratio, txt in ys:
                if not is_rights_ratio(ratio):
                    continue
                prior = sorted(r["date"] for r in R if 0 <= days_between(r["date"], day) <= 120)
                ev.append({"ticker": t, "cik": cik, "type": "R", "announce": prior[0] if prior else "",
                           "complete": day, "docs": len(prior), "pref_docs": 0, "forms": f"yahoo split {txt}",
                           "filer": ""})
    # ---- A: activist campaign starts (round8/cef's 13D list; none on the fund in the previous 365 days) ----
    last = {}
    for r in sorted(csv.DictReader(open(os.path.join(sec.CEF, "filings_13d.csv"))), key=lambda r: r["date"]):
        if not activist(r["filer"], fz):
            continue
        prev = last.get(r["ticker"])
        last[r["ticker"]] = r["date"]
        if prev is not None and days_between(prev, r["date"]) <= 365:
            continue
        ev.append({"ticker": r["ticker"], "cik": r["cik"], "type": "A", "announce": r["date"], "complete": "",
                   "docs": 1, "pref_docs": 0, "forms": r["form"], "filer": r["filer"]})
    ev = [e for e in ev if (e["announce"] or e["complete"]) >= START]
    ev.sort(key=lambda e: (e["announce"] or e["complete"], e["ticker"], e["type"]))
    with open(os.path.join(OUT, "events.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(ev[0].keys()))
        w.writeheader()
        w.writerows(ev)
    summ = {"missing_query_files": dict(missing), "by_type": dict(collections.Counter(e["type"] for e in ev)),
            "by_year_type": {}, "rights_without_announcement": sum(1 for e in ev if e["type"] == "R" and
                                                                     not e["announce"])}
    for e in ev:
        y = (e["announce"] or e["complete"])[:4]
        summ["by_year_type"].setdefault(y, collections.Counter())[e["type"]] += 1
    json.dump(summ, open(os.path.join(OUT, "events_summary.json"), "w"), indent=1, default=dict)
    print(json.dumps(summ, indent=1, default=dict))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
