"""Event filings for round8/cef's 322 funds from SEC full-text search (PLAN.md section 3), gently. Metadata only.

Usage: python -I -B fetch_events.py <scratch-root>
  <root>/efts_events/<kind>_<cik>.json   kind T (tender documents), TP (the ones matching the preferred-share
                                         query), S ("standstill" documents), R (rights-offering documents)
Files already saved are skipped (resume).
"""
import csv
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sec  # noqa: E402

QUERIES = {
    "T": {"forms": sec.F_TENDER},
    "TP": {"forms": sec.F_TENDER, "q": sec.Q_PREF},
    "S": {"forms": sec.F_STAND, "q": sec.Q_STAND},
    "R": {"forms": sec.F_RIGHTS, "q": sec.Q_RIGHTS},
}


def main(root):
    d = os.path.join(root, "efts_events")
    os.makedirs(d, exist_ok=True)
    rows = list(csv.DictReader(open(os.path.join(sec.CEF, "ciks.csv"))))
    for i, r in enumerate(rows):
        cik = r["cik"]
        if not cik:
            continue
        for kind, q in QUERIES.items():
            p = os.path.join(d, f"{kind}_{cik}.json")
            try:
                sec.cached_search(p, {**q, "ciks": cik})
            except Exception as e:
                print("failed:", r["ticker"], kind, e, file=sys.stderr, flush=True)
        if i % 25 == 0:
            print(i, len(rows), flush=True)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
