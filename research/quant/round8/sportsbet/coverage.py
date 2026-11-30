"""Column coverage of the football-data.co.uk files: which odds columns exist, by season (no result column is read).

Usage: python -I coverage.py <fd-folder> [out.json]
Prints, for each season, the share of match rows with a usable value (> 1.0) in each odds group, so the plan can say
which columns exist when. Reads only the header and the odds columns; FTR (the result) is never opened here.
"""
import csv
import json
import os
import sys
from collections import defaultdict

GROUPS = {
    "pinnacle_pre (PSH/PH)": [("PSH", "PSD", "PSA"), ("PH", "PD", "PA")],
    "pinnacle_close (PSCH)": [("PSCH", "PSCD", "PSCA")],
    "betbrain_max_pre (BbMxH)": [("BbMxH", "BbMxD", "BbMxA")],
    "betbrain_avg_pre (BbAvH)": [("BbAvH", "BbAvD", "BbAvA")],
    "market_max_pre (MaxH)": [("MaxH", "MaxD", "MaxA")],
    "market_avg_pre (AvgH)": [("AvgH", "AvgD", "AvgA")],
    "market_max_close (MaxCH)": [("MaxCH", "MaxCD", "MaxCA")],
    "market_avg_close (AvgCH)": [("AvgCH", "AvgCD", "AvgCA")],
    "exchange_close (BFECH)": [("BFECH", "BFECD", "BFECA")],
    "exchange_pre (BFEH)": [("BFEH", "BFED", "BFEA")],
}


def ok(v):
    try:
        return float(v) > 1.0
    except (TypeError, ValueError):
        return False


def main(root, out=None):
    table = {}
    for season in sorted(os.listdir(root)):
        counts, rows, files = defaultdict(int), 0, 0
        extra_cols = set()
        for name in sorted(os.listdir(os.path.join(root, season))):
            path = os.path.join(root, season, name)
            with open(path, encoding="latin-1", newline="") as fh:
                rdr = csv.reader(fh)
                try:
                    head = [h.strip() for h in next(rdr)]
                except StopIteration:
                    continue
                files += 1
                idx = {h: i for i, h in enumerate(head) if h}
                skip = ("PSCH", "MaxCH", "AvgCH", "VCH")
                extra_cols.update(h for h in head if h.endswith("CH") and h not in skip)
                for r in rdr:
                    if not r or not r[0].strip():
                        continue
                    rows += 1
                    for g, alts in GROUPS.items():
                        for cols in alts:
                            if all(c in idx and idx[c] < len(r) and ok(r[idx[c]]) for c in cols):
                                counts[g] += 1
                                break
        table[season] = {"files": files, "rows": rows,
                         **{g: round(counts[g] / rows, 3) if rows else 0 for g in GROUPS},
                         "other_closing_home_columns": sorted(extra_cols)}
        print(season, files, rows, {g.split(" ")[0]: table[season][g] for g in GROUPS})
        print("   closing columns of named books:", " ".join(sorted(extra_cols)))
    if out:
        with open(out, "w") as fh:
            json.dump(table, fh, indent=1)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
