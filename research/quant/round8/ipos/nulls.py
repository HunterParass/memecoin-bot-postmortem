"""List the symbols that need dividend histories: matched IPOs, ETFs and every seasoned stock any null picks.

Usage: python -I nulls.py   -> <scratch>/lists/div_symbols.txt and null_checks.json (no returns: sizes and sectors only)
Entry days used by the nulls: day 1, and lock-up day 0 - 20, day 0 - 10 and day 0 + 2.
"""
import os
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script's folder
from common import HERE, dump_json, raw  # noqa: E402
from study import Study  # noqa: E402


def main():
    S = Study(with_divs=False)
    P = S.P
    need = {"SPY", "IPO", "QQQ", "IWM"}
    how = Counter()
    for x in S.ipos:
        need.add(x["sym"])
        d0 = P.day(x["lock"])
        for e in (x["d1"], d0 - 20, d0 - 10, d0 + 2):
            if e < x["d1"] or e >= P.T:
                continue
            pick, h = S.null_matches(x, e)
            how[h if pick else "none"] += 1
            need.update(S.pool.sym[i] for i in pick)
    with open(raw("lists", "div_symbols.txt"), "w") as f:
        f.write("\n".join(sorted(need)) + "\n")
    no_sector = sum(1 for x in S.ipos if not x["sector"])
    dump_json({"null_match_how": dict(how), "ipos_without_sector": no_sector, "div_symbols": len(need),
               "ipos": len(S.ipos)}, os.path.join(HERE, "null_checks.json"))
    print(dict(how), "no sector", no_sector, "div symbols", len(need))


if __name__ == "__main__":
    main()
