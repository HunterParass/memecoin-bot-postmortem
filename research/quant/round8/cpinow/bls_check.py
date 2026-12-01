"""Cross-check the Cleveland Fed's first-release actuals against BLS API v1 (today's vintage; seasonal factors are
revised for five years, so small differences are expected).

    python -I bls_check.py --bls <scratch>/bls/v1_a.json --out bls_check.json
"""
import argparse
import csv
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bls", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    j = json.load(open(a.bls))
    idx = {}
    for s in j["Results"]["series"]:
        col = "cpi" if s["seriesID"] == "CUSR0000SA0" else "core"
        for d in s["data"]:
            if d["period"].startswith("M") and d["period"] != "M13":
                idx[(col, int(d["year"]), int(d["period"][1:]))] = float(d["value"])
    rel = {r["month"]: r for r in csv.DictReader(open(os.path.join(HERE, "releases.csv")))}
    out = {}
    for col in ("cpi", "core"):
        n = same = 0
        diffs = []
        for mo, r in rel.items():
            y, m = int(mo[:4]), int(mo[5:])
            py, pm = (y - 1, 12) if m == 1 else (y, m - 1)
            if (col, y, m) not in idx or (col, py, pm) not in idx or r["actual_" + col] in ("", "None"):
                continue
            bls = round(100 * (idx[(col, y, m)] / idx[(col, py, pm)] - 1), 1)
            first = round(float(r["actual_" + col]) + 1e-9, 1)
            n += 1
            same += bls == first
            diffs.append(abs(bls - first))
        out[col] = {"months": n, "same_single_decimal": same, "max_abs_diff": max(diffs) if diffs else None}
    json.dump(out, open(a.out, "w"), indent=1)
    print(out)


if __name__ == "__main__":
    main()
