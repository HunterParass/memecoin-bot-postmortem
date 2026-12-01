"""Completeness of the IPO list against the Field-Ritter deal list (IPO-age.xlsx) and Ritter's monthly counts.

Usage: python -I checks.py   -> checks.json (names, dates and counts only; no returns)

Ritter's deal list covers US IPOs he counts (ADRs flagged). A Ritter deal is "found" if a kept or excluded calendar deal
has the same ticker (or the same first word of the name) priced within 10 days.
"""
import csv
import os
import re
import sys
from collections import Counter, defaultdict
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script's folder
from common import HERE, dump_json, raw  # noqa: E402
from xlsx import read_rows  # noqa: E402

SPAC = re.compile(r"acquisition|merger|blank check|\bspac\b", re.I)


def d8(s):
    s = str(s)
    return date(int(s[:4]), int(s[4:6]), int(s[6:8]))


def word(name):
    w = re.sub(r"[^a-z0-9 ]", " ", (name or "").lower()).split()
    w = [x for x in w if x not in ("the", "inc", "corp", "co", "ltd", "holdings", "group")]
    return w[0] if w else ""


def main():
    rit = read_rows(raw("ritter", "IPO-age.xlsx"))[1:]
    allc = list(csv.DictReader(open(os.path.join(HERE, "deals_all.csv"))))
    kept = {r["deal_id"]: r for r in csv.DictReader(open(os.path.join(HERE, "deals.csv"))) if not r["excl2"]}
    by_t, by_w = defaultdict(list), defaultdict(list)
    for r in allc:
        if not r["priced"]:
            continue
        d = date.fromisoformat(r["priced"])
        by_t[r["symbol"]].append((d, r))
        by_w[word(r["company"])].append((d, r))
    tab = defaultdict(Counter)
    for row in rit:
        if not row or not row[0] or not str(row[0]).isdigit():
            continue
        dd = d8(row[0])
        if not (2010 <= dd.year <= 2025):
            continue
        name, tick = row[1] or "", (row[2] or "").strip().upper()
        adr = str(row[4]).strip() == "2"
        y = str(dd.year)
        if SPAC.search(name):
            tab[y]["ritter_spac_named"] += 1
            continue
        tab[y]["ritter"] += 1
        tab[y]["ritter_adr"] += adr
        hit = None
        for d, r in by_t.get(tick, []) + by_w.get(word(name), []):
            if abs((d - dd).days) <= 10:
                hit = r
                break
        if hit is None:
            tab[y]["not_in_calendar"] += 1
        elif hit["deal_id"] in kept:
            tab[y]["in_calendar_kept"] += 1
        else:
            tab[y]["in_calendar_excluded:" + (hit["excl1"] or "stage2")] += 1
    mine = Counter(r["priced"][:4] for r in kept.values() if r["priced"] >= "2010")
    for y in mine:
        tab[y]["my_kept"] = mine[y]
    # Ritter's monthly net counts (IPOALL.xlsx: month, year, average first-day return, gross count, net count)
    net, fdr = Counter(), Counter()
    for row in read_rows(raw("ritter", "IPOALL.xlsx")):
        try:
            m, yy = int(row[0]), int(row[1])
            n = int(float(row[4] if len(row) > 4 and row[4] not in (None, "") else row[3]))
            r1 = float(row[2])
        except (TypeError, ValueError, IndexError):
            continue
        yy = yy + 1900 if yy >= 60 else yy + 2000
        if 1 <= m <= 12 and 2010 <= yy <= 2025:
            net[str(yy)] += n
            fdr[str(yy)] += n * r1
    for y in net:
        tab[y]["ritter_net_count_IPOALL"] = net[y]
        # Ritter's average first-day return (offer to first close), all his net IPOs, delisted ones included
        tab[y]["ritter_avg_first_day_pct"] = round(fdr[y] / net[y], 1) if net[y] else None
    out = {"by_year": {y: dict(c) for y, c in sorted(tab.items())}}
    dump_json(out, os.path.join(HERE, "checks.json"))
    for y, c in sorted(tab.items()):
        print(y, dict(c))


if __name__ == "__main__":
    main()
