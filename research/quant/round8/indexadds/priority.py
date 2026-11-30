"""Order the Yahoo downloads by priority (PLAN.md amendment, Nov 30 ~20:00: Yahoo throttles this network).

(1) SPY, BTC-USD, SOL-USD; (2) additions with an announcement date; (3) Wikipedia's deletions; (4) today's S&P 500
and S&P 400 members (the null's pool); (5) events from the fja05680 file only (1996-2006 paths, deletions);
(6) today's S&P 600 members (the pool for small deleted stocks). Alphabetical inside a category (unrelated to
returns). Writes tickers_priority.txt with the category after each ticker. Usage: python -I priority.py"""
import os

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))


def main():
    e = pd.read_csv(os.path.join(HERE, "events.csv"))
    p = pd.read_csv(os.path.join(HERE, "pool.csv"))
    e = e[e["E"] >= "1996-01-01"]
    wd = e[(e["type"] == "del") & (e["source"] != "fja")]
    cats = [  # second version (20:30): deletions that keep trading first, today's S&P 500 before the S&P 400
        ("1_context", {"SPY", "BTC-USD", "SOL-USD"}),
        ("2_adds_with_A", set(e[(e["type"] == "add") & e["A"].notna()]["yahoo"])),
        ("3a_wiki_dels_no_takeover", set(wd[~wd["corp_action"]]["yahoo"])),
        ("4a_pool_sp500", set(p[p["index"] == "SP500"]["yahoo"])),
        ("4b_pool_sp400", set(p[p["index"] == "SP400"]["yahoo"])),
        ("3b_wiki_dels_takeover", set(wd["yahoo"])),
        ("5_fja_only_events", set(e[e["source"] == "fja"]["yahoo"]) | set(e["yahoo"])),
        ("6_pool_sp600", set(p["yahoo"])),
    ]
    seen, rows = set(), []
    for name, s in cats:
        for t in sorted(s - seen):
            rows.append(f"{t},{name}")
        seen |= s
    with open(os.path.join(HERE, "tickers_priority.txt"), "w") as f:
        f.write("\n".join(rows) + "\n")
    print(len(rows))


if __name__ == "__main__":
    main()
