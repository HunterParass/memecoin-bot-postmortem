"""Ritter's survivorship-free long-run IPO returns (Table 19 of IPOs-long-run-returns-on-IPOs.pdf), read after
scoring to size this study's survivorship gap.

Usage: pdftotext -layout longrun.pdf longrun.txt (in <scratch>/ritter/), then python -I ritter_longrun.py
-> ritter_table19.json: per IPO year 2010-2024: IPOs, average first-day return, average 1-year return and 3-year
buy-and-hold return from the first close (delisted stocks kept), market- and style-adjusted 3-year returns.
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script's folder
from common import HERE, dump_json, raw  # noqa: E402


def main():
    txt = open(raw("ritter", "longrun.txt")).read()
    start = txt.index("Table 19: Updated Table I of Ritter and Welch")
    block = txt[start:start + 8000]
    out = {}
    for line in block.splitlines():
        m = re.match(r"\s+(20[12]\d)\s+(\d+)" + r"\s+(-?[\d.]+)%" * 5, line)
        if m:
            y, n, fd, r1, r3, ma, sa = m.groups()
            out[y] = {"ipos": int(n), "first_day": float(fd) / 100, "one_year": float(r1) / 100,
                      "three_year": float(r3) / 100, "three_year_market_adj": float(ma) / 100,
                      "three_year_style_adj": float(sa) / 100}
    dump_json(out, os.path.join(HERE, "ritter_table19.json"))
    print(out)


if __name__ == "__main__":
    main()
