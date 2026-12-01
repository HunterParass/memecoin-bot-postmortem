"""Data checks before the fit run (coverage and agreement only; no returns, no strategy).

  python -I checks.py      -> checks.json
"""
import csv
import os
import sys
from datetime import date

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I leaves the script's folder off the path
from coins import CANDIDATES  # noqa: E402
from common import HERE, SCRATCH, dump, load  # noqa: E402


def rows(path):
    return list(csv.DictReader(path.open())) if path.exists() else []


def main():
    kept = load(HERE / "decisions.json")["kept"]
    cand = {c[0]: c for c in CANDIDATES}
    out = {"spot": {}, "vision_check": {}, "views": {}, "tbill": {}, "perps": {}}
    # spot coverage per symbol (dates and gaps only)
    for c in kept:
        for s in cand[c][1]:
            r = rows(SCRATCH / "spot" / f"{s}.csv")
            if not r:
                out["spot"][s] = {"coin": c, "days": 0}
                continue
            ds = [date.fromisoformat(x["date"]) for x in r]
            span = (ds[-1] - ds[0]).days + 1
            out["spot"][s] = {"coin": c, "first": str(ds[0]), "last": str(ds[-1]), "days": len(ds),
                              "missing_days_inside": span - len(ds)}
    # archive agreement
    agree, n, vol_ok = 0, 0, 0
    for f in sorted((SCRATCH / "vision_check").glob("*.csv")):
        sym = f.stem.rsplit("_", 1)[0]
        a = {x["date"]: x for x in rows(SCRATCH / "spot" / f"{sym}.csv")}
        for x in rows(f):
            y = a.get(x["date"])
            n += 1
            if y and abs(float(y["close"]) - float(x["close"])) <= 1e-12 * max(1, float(x["close"])):
                agree += 1
            qv = float(x["quote_volume"])
            if y and abs(float(y["quote_volume"]) - qv) <= 1e-3 * max(1.0, qv):
                vol_ok += 1
    out["vision_check"] = {"files": len(list((SCRATCH / "vision_check").glob("*.csv"))), "candles": n,
                           "close_identical": agree, "quote_volume_within_0.1pct": vol_ok}
    # views coverage (counts only)
    V = np.load(SCRATCH / "panel" / "views_daily.npz") if (SCRATCH / "panel" / "views_daily.npz").exists() else None
    amap = load(HERE / "article_map.json")["coins"]
    for c in kept:
        v = amap[c]
        d = {"article": v["article"], "moves_since_2017_06": len(v["moves"]),
             "former_titles_used": len({m["from"] for m in v["moves"] if m["main_namespace"]})}
        if V is not None:
            i = list(V["coins"]).index(c)
            x = V["views"][i]
            f0 = int(V["first"][i])
            d["first_day_with_views"] = str(np.datetime64("2017-06-01") + f0) if f0 < len(x) else None
            d["zero_days_after_first"] = int((x[f0:] == 0).sum()) if f0 < len(x) else None
        out["views"][c] = d
    # T-bills
    for y in range(2017, 2027):
        r = rows(SCRATCH / "tbill" / f"{y}.csv")
        out["tbill"][y] = {"days": len(r), "columns_13w": [k for k in (r[0].keys() if r else [])
                                                           if "13 WEEK" in k.upper()]}
    # perps coverage
    for s in load(HERE / "perps_needed.json")["symbols"] if (HERE / "perps_needed.json").exists() else []:
        k, f = rows(SCRATCH / "perp" / f"{s}.csv"), rows(SCRATCH / "funding" / f"{s}.csv")
        out["perps"][s] = {"candles": len(k), "first": k[0]["date"] if k else None,
                           "last": k[-1]["date"] if k else None, "funding_records": len(f)}
    dump(out, HERE / "checks.json")
    print("spot symbols:", len(out["spot"]), "| vision check:", out["vision_check"])
    print("perps:", len(out["perps"]), "| views coins:", len(out["views"]))


if __name__ == "__main__":
    main()
