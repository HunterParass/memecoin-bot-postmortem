"""The dead-fund census (PLAN.md section 7): which CEFs alive in 2016 disappeared by Nov 2026, when and how.

Usage: python -I -B census.py <scratch-root>
Reads <root>/subs/*.json and <root>/efts_modes/*.json (fetch_census.py). Writes census.csv (one row per listed CEF)
and census.json (counts) here. Metadata only: no price or return.
"""
import collections
import csv
import json
import os
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import sec  # noqa: E402

BDC = {"10-K", "10-Q", "N-54A", "10-K/A", "10-Q/A", "N-54C"}
OPEN = {"485BPOS", "485APOS", "485BXT", "N-1A", "N-1A/A", "497K", "24F-2NT"}
CONVERT = {"485BPOS", "485APOS", "N-1A", "N-1A/A"}
INTERVAL = {"N-23C3A", "N-23C3B", "N-23C3C", "N-23C3A/A", "N-23C3B/A", "N-23C3C/A"}
LISTING = {"25-NSE", "25-NSE/A", "8-A12B", "8-A12B/A"}
PERIODIC = {"N-CSR", "N-CSRS", "NPORT-P", "N-Q", "N-PX", "N-CEN", "N-30B-2", "N-CSR/A", "N-CSRS/A", "NPORT-P/A"}
CUT = "2017-01-01"


def survivors():
    return {r["cik"]: r["ticker"] for r in csv.DictReader(open(os.path.join(sec.CEF, "ciks.csv"))) if r["cik"]}


def classify(root):
    surv = survivors()
    out = []
    d = os.path.join(root, "subs")
    for fn in sorted(os.listdir(d)):
        j = json.load(open(os.path.join(d, fn)))
        if j.get("missing"):
            continue
        cik = fn[:-5]
        fl = j["filings"]
        forms = [(f["form"], f["date"]) for f in fl]
        dates = [x for _, x in forms]
        earliest = min(dates) if dates else ""
        has = lambda S, before=None, after=None: any(  # noqa: E731
            f in S and (before is None or x < before) and (after is None or x >= after) for f, x in forms)
        s = cik in surv
        if s:
            kind = "cef"
        elif has(BDC):
            kind = "bdc"
        elif has(OPEN, before=CUT):
            kind = "open-end"
        elif len(fl) >= 1000 and earliest >= CUT:
            kind = "open-end (heavy filer)"   # 1,000+ filings since 2017: a fund family's trust, not one CEF
        elif has(INTERVAL, before=CUT):
            kind = "interval"
        else:
            kind = "cef"
        listed = s or has(LISTING) or bool(j.get("exchanges"))
        alive = s or bool([e for e in (j.get("exchanges") or []) if e])
        conv = kind == "cef" and has(CONVERT, after=CUT) and not alive
        per = sorted(x for f, x in forms if f in PERIODIC)
        # existed by the end of 2016: a periodic report by then (or 1,000+ filings since, too many to see further)
        in2016 = bool(per and per[0] < CUT) or (len(fl) >= 1000 and earliest >= CUT)
        last_per = per[-1] if per else ""
        n8f = sorted(x for f, x in forms if f.startswith("N-8F") and x >= "2016-01-01")
        nse = sorted(x for f, x in forms if f.startswith("25-NSE") and x >= "2016-01-01")
        death = ""
        if not alive:
            # the delisting is the end when nothing periodic follows it for 180 days, or when a deregistration
            # (N-8F) follows it: a fund's final report is often filed months after a merger (Amendment 2)
            if nse and (not (last_per and last_per > shift_days(nse[-1], 180)) or any(x >= nse[-1] for x in n8f)):
                death = nse[-1]
            elif n8f:
                death = n8f[0]
            else:
                death = last_per
        status = "alive" if alive else ("converted in place" if conv else "dead")
        out.append({"cik": cik, "name": j.get("name") or "", "ticker": surv.get(cik, ",".join(j.get("tickers") or [])),
                    "kind": kind, "listed": listed, "survivor": s, "status": status, "death": death, "in2016": in2016,
                    "n8f": n8f[0] if n8f else "", "nse_last": nse[-1] if nse else "", "last_periodic": last_per,
                    "former": "; ".join(f.get("name", "") for f in (j.get("formerNames") or []))[:200]})
    return out


def shift_days(date, n):
    import datetime as dt
    return (dt.date.fromisoformat(date) + dt.timedelta(days=n)).isoformat()


def mode_of(root, f):
    """(mode, announcement date, n matching documents) from the text queries (PLAN.md section 7)."""
    d = os.path.join(root, "efts_modes")
    hits = {}
    for nm in ("CONV", "MERGE", "LIQ"):
        p = os.path.join(d, f"{nm}_{f['cik']}.json")
        hits[nm] = sorted(r["date"] for r in json.load(open(p))["rows"]) if os.path.exists(p) else None
    if f["status"] == "converted in place":
        return "C", (hits["CONV"] or [""])[0], len(hits["CONV"] or [])
    for nm, m in (("CONV", "C"), ("MERGE", "M"), ("LIQ", "L")):
        if hits[nm]:
            return m, hits[nm][0], len(hits[nm])
    if any(v is None for v in hits.values()):
        return "?", "", 0
    return "O", "", 0


def main(root):
    rows = classify(root)
    res = {"candidates": len(rows), "by_kind": collections.Counter(r["kind"] for r in rows)}
    cef = [r for r in rows if r["kind"] == "cef"]
    lst = [r for r in cef if r["listed"]]
    res["cef"] = len(cef)
    res["cef_listed"] = len(lst)
    res["cef_unlisted"] = len(cef) - len(lst)
    # alive at the end of 2016: not dead before 2017
    a16 = [r for r in lst if r["in2016"] and not (r["status"] != "alive" and r["death"] and r["death"] < CUT)]
    res["listed_alive_end_2016"] = len(a16)
    res["of_which_in_round8_cef"] = sum(r["survivor"] for r in a16)
    res["status_of_listed_alive_end_2016"] = collections.Counter(r["status"] for r in a16)
    for r in rows:
        r["mode"], r["announced"], r["mode_docs"] = "", "", 0
    for r in a16:
        if r["status"] in ("dead", "converted in place") and r["death"] >= CUT:
            r["mode"], r["announced"], r["mode_docs"] = mode_of(root, r)
    gone = [r for r in a16 if r["mode"]]
    # how often the three way-out queries matched together (C is decided first, so C often also matched M words)
    ov = collections.Counter()
    for r in gone:
        hit = []
        for nm in ("CONV", "MERGE", "LIQ"):
            p = os.path.join(root, "efts_modes", f"{nm}_{r['cik']}.json")
            if os.path.exists(p) and json.load(open(p))["rows"]:
                hit.append(nm)
        ov[f"{r['mode']}: " + ("+".join(hit) or "none")] += 1
    res["way_out_query_overlap"] = dict(sorted(ov.items()))
    res["gone_2017_2026"] = len(gone)
    res["gone_by_mode"] = collections.Counter(r["mode"] for r in gone)
    res["gone_by_year_mode"] = {y: dict(collections.Counter(r["mode"] for r in gone if r["death"][:4] == y))
                                for y in sorted({r["death"][:4] for r in gone})}
    res["announced_by_year_mode"] = {y: dict(collections.Counter(r["mode"] for r in gone if r["announced"][:4] == y))
                                     for y in sorted({r["announced"][:4] for r in gone if r["announced"]})}
    lag = [(_days(r["announced"], r["death"])) for r in gone if r["announced"] and r["death"]]
    res["announce_to_death_days_median"] = sorted(lag)[len(lag) // 2] if lag else None
    res["alive_not_in_round8_cef"] = sum(1 for r in a16 if r["status"] == "alive" and not r["survivor"])
    res["unlisted_cef_status"] = collections.Counter(r["status"] for r in cef if not r["listed"])
    keep = ["cik", "name", "ticker", "kind", "listed", "survivor", "in2016", "status", "death", "mode", "announced",
            "mode_docs", "n8f", "nse_last", "last_periodic", "former"]
    with open(os.path.join(HERE, "census.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=keep, extrasaction="ignore")
        w.writeheader()
        w.writerows(sorted((r for r in rows if r["kind"] == "cef"), key=lambda r: (r["status"], r["death"], r["name"])))
    json.dump(res, open(os.path.join(HERE, "census.json"), "w"), indent=1, default=dict)
    print(json.dumps(res, indent=1, default=dict))


def _days(a, b):
    import datetime as dt
    return (dt.date.fromisoformat(b) - dt.date.fromisoformat(a)).days


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
