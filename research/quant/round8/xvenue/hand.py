"""Record hand-check decisions by review index (PLAN.md section 4).

    python -I hand.py <review csv> <decisions json> <spec> [<spec> ...]

The review csv holds (index, kalshi ticker, polymarket id) lines; decisions are keyed "ticker|id". Specs:
n:1,2,5-9 rejects; y:0-99 accepts whatever isn't rejected; f:src;rule:36,40 sets flags; s:1:12,13 sets p_side 1
(the Polymarket "No" token pays with Kalshi's YES); note:text:3,4 adds a note; fam:SERIES:flags:note flags every
non-rejected row of one Kalshi series.
"""
import csv
import json
import os
import sys


def idx(s):
    out = []
    for part in s.split(","):
        if "-" in part:
            a, b = part.split("-")
            out += range(int(a), int(b) + 1)
        elif part:
            out.append(int(part))
    return out


def main():
    rev, dec = sys.argv[1], sys.argv[2]
    rows = {int(r[0]): (r[1], r[2]) for r in csv.reader(open(rev))}
    d = json.load(open(dec)) if os.path.exists(dec) else {}

    def entry(i):
        return d.setdefault("|".join(rows[i]), {})
    for spec in sys.argv[3:]:
        kind, rest = spec.split(":", 1)
        if kind == "n":
            for i in idx(rest):
                entry(i)["accept"] = "n"
        elif kind == "f":
            fl, ids = rest.rsplit(":", 1)
            for i in idx(ids):
                entry(i)["flags"] = fl
        elif kind == "s":
            side, ids = rest.split(":", 1)
            for i in idx(ids):
                entry(i)["p_side"] = int(side)
        elif kind == "note":
            txt, ids = rest.rsplit(":", 1)
            for i in idx(ids):
                entry(i)["note"] = txt
        elif kind == "fam":
            ser, fl, txt = rest.split(":", 2)
            for k, p in rows.values():
                key = k + "|" + p
                if k.split("-")[0] == ser and d.get(key, {}).get("accept") != "n":
                    d.setdefault(key, {}).update(flags=fl, note=txt)
        elif kind == "y":
            for i in idx(rest):
                entry(i).setdefault("accept", "y")
    json.dump(d, open(dec, "w"), indent=0)
    print(len(d), "decisions;", sum(v.get("accept") == "n" for v in d.values()), "rejected")


if __name__ == "__main__":
    main()
