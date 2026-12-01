"""Identity of each dead fund from SEC metadata only (PLAN.md sections 3.1 and 3.5; Amendment 1).

Usage: python -I -B fetch_ids.py <scratch-root> tickers|ways
  tickers: efts.sec.gov full-text search, every filing of the fund's CIK filed 2015-2026 (up to 3 pages of 100):
           the display names carry the ticker the SEC had for that CIK at the time ("NAME  (TTP)  (CIK ...)").
           -> <root>/sec_efts/ids_<cik>.json
  ways:    the fund's merger / reorganisation filings (forms 425, N-14, N-14 8C, DEFM14A, DEF 14A, PRE 14A,
           N-14/A, 497 with the fund's CIK) in the 30 months before its death: the other entities named on them
           (acquirer candidates). -> <root>/sec_efts/ways_<cik>.json
Keyless, generic User-Agent, about one request a second. Metadata only (no filing text: www.sec.gov is not used).
"""
import datetime as dt
import json
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402
import net  # noqa: E402


def rows_of(js):
    out = []
    for h in js["hits"]["hits"]:
        s = h["_source"]
        out.append({"date": s.get("file_date"), "form": s.get("form"), "names": s.get("display_names"),
                    "ciks": s.get("ciks"), "adsh": s.get("adsh")})
    return out


def query(params, pages=3):
    rows, total = [], None
    for pg in range(pages):
        js = net.efts(dict(params, **({"from": pg * 100} if pg else {})))
        total = js["hits"]["total"]["value"]
        rows += rows_of(js)
        if len(rows) >= total or not js["hits"]["hits"]:
            break
    return rows, total


def main(root, what):
    d = os.path.join(root, "sec_efts")
    os.makedirs(d, exist_ok=True)
    funds = common.dead_funds()
    for n, r in enumerate(funds):
        cik = r["cik"]
        out = os.path.join(d, ("ids_" if what == "tickers" else "ways_") + cik + ".json")
        if os.path.exists(out):
            continue
        if what == "tickers":
            params = {"ciks": cik, "dateRange": "custom", "startdt": "2015-01-01", "enddt": "2026-11-30"}
        else:
            end = dt.date.fromisoformat(r["death"]) + dt.timedelta(days=30)
            start = end - dt.timedelta(days=930)
            params = {"ciks": cik, "forms": "425,N-14,N-14 8C,N-14/A,DEFM14A,DEF 14A,PRE 14A,497,DEFA14A,8-K",
                      "dateRange": "custom", "startdt": start.isoformat(), "enddt": end.isoformat()}
        try:
            rows, total = query(params)
        except RuntimeError as e:
            print("failed", cik, e, file=sys.stderr, flush=True)
            continue
        json.dump({"cik": cik, "params": params, "total": total, "rows": rows}, open(out, "w"))
        if n % 20 == 0:
            print(what, n, len(funds), flush=True)


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[2] not in ("tickers", "ways"):
        sys.exit(__doc__)
    main(*sys.argv[1:])
