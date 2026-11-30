"""The deal and SPAC universes from filings only (PLAN.md sections 4-5, Amendment 1), and the download lists.

Usage: python -I universe.py deals        -> scratch lists/deal_ciks.csv           (cik,needed_from)
       python -I universe.py spacs        -> scratch lists/spac_ciks.csv           (cik,needed_from)
       python -I universe.py spac_next    -> scratch lists/spac_tickers.txt, lists/spac_xbrl_ciks.csv
       python -I universe.py deal_next    -> scratch lists/broken_tickers.txt
No price is read here.
"""
import csv
import datetime as dt
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402

LISTS = os.path.join(C.SCRATCH, "lists")
D = dt.date.fromisoformat


def jsonl(path):
    with open(path) as f:
        return [json.loads(x) for x in f]


def deals():
    """One deal per target CIK per definitive filing (a filing more than 365 days after the deal's first one is a
    new deal). The target is the filer of the DEFM14A/DEFM14C, or the subject (first CIK) of the SC 14D9."""
    hits = [h for h in jsonl(os.path.join(C.SCRATCH, "efts", "deals.jsonl")) if h["form"] == h["query_form"]]
    by = {}
    for h in hits:
        by.setdefault(int(h["ciks"][0]), set()).add((h["date"], h["form"], h["names"][0]))
    out = []
    for cik, rows in by.items():
        first = None
        for date, form, name in sorted(rows):
            if first is None or D(date) > D(first) + dt.timedelta(days=365):
                first = date
                out.append({"cik": cik, "definitive": date, "form": form, "name": name.split("  (")[0]})
    return sorted(out, key=lambda r: (r["definitive"], r["cik"]))


def spacs():
    """Every CIK with a 424B4 containing the three SPAC phrases; the IPO date is its earliest such 424B4."""
    by = {}
    for h in jsonl(os.path.join(C.SCRATCH, "efts", "spac_424b4_v2.jsonl")):
        if h["form"] != "424B4":
            continue
        c = int(h["ciks"][0])
        if c not in by or h["date"] < by[c]["ipo"]:
            by[c] = {"cik": c, "ipo": h["date"], "name": h["names"][0].split("  (")[0]}
    return sorted(by.values(), key=lambda r: (r["ipo"], r["cik"]))


def subs(name):
    out = {}
    for r in jsonl(os.path.join(C.SCRATCH, name, "subs.jsonl")):
        out[r["cik"]] = r
    return out


def common_ticker(tickers):
    """The CIK's share ticker: drop warrant/unit/right forms (suffix W, U, R, WS, or a dot/dash class) when a plainer
    one exists."""
    if not tickers:
        return None
    plain = [t for t in tickers if not any(s in t for s in (".", "-", "/"))]
    cand = plain or tickers
    cand = sorted(cand, key=len)
    base = cand[0]
    return base


def main(what):
    os.makedirs(LISTS, exist_ok=True)
    if what == "deals":
        ds = deals()
        need = {}
        for r in ds:
            nf = str(D(r["definitive"]) - dt.timedelta(days=210))
            need[r["cik"]] = min(need.get(r["cik"], nf), nf)
        with open(os.path.join(LISTS, "deal_ciks.csv"), "w") as f:
            csv.writer(f).writerows(sorted(need.items()))
        print("deals", len(ds), "targets", len(need))
    elif what == "spacs":
        sp = spacs()
        with open(os.path.join(LISTS, "spac_ciks.csv"), "w") as f:
            csv.writer(f).writerows([(r["cik"], str(D(r["ipo"]) - dt.timedelta(days=30))) for r in sp])
        print("spacs", len(sp))
    elif what == "spac_next":
        sb = subs("subs_spac")
        tick, ciks = set(), []
        for r in spacs():
            s = sb.get(r["cik"])
            if not s or s.get("missing"):
                continue
            t = common_ticker(s.get("tickers"))
            if t:
                tick.add(t)
                ciks.append((r["cik"], r["ipo"]))
        open(os.path.join(LISTS, "spac_tickers.txt"), "w").write("\n".join(sorted(tick)) + "\n")
        with open(os.path.join(LISTS, "spac_xbrl_ciks.csv"), "w") as f:
            csv.writer(f).writerows(ciks)
        print("spacs with a ticker", len(ciks), "tickers", len(tick))
    elif what == "deal_next":
        import facts_a  # noqa: E402  (the outcome rules live there)
        tick = set()
        for d in facts_a.outcomes():
            if d["outcome"] in ("broken", "broken_then_sold") and d["ticker"]:
                tick.add(d["ticker"])
        open(os.path.join(LISTS, "broken_tickers.txt"), "w").write("\n".join(sorted(tick)) + "\n")
        print("broken targets with a ticker", len(tick))


if __name__ == "__main__":
    main(sys.argv[1])
