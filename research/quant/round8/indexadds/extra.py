"""Descriptive add-on written after the single scoring run (no test, no verdict): where the addition move happens.
For each year: the overnight jump (from the close before the news to the first open one can trade, minus SPY), the
move from that open to the index-fund close (minus SPY), and 60 trading days after it (from the close before the
news, minus SPY); split into additions moving up from the S&P 400 and the others for 2015-2026.
Reads paths.csv and events_located.csv; writes extra.json. Usage: python -I extra.py"""
import json
import os

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))


def stats(g):
    return {"n": int(len(g)), "jump_mean": float(g["jump"].mean()), "jump_median": float(g["jump"].median()),
            "jump_share_up": float((g["jump"] > 0).mean()), "open_to_d0_mean": float(g["open_to_d0"].mean()),
            "open_to_d0_median": float(g["open_to_d0"].median()),
            "base_to_d0p60_mean": float(g["d0p60"].mean()) if g["d0p60"].notna().any() else None}


def main():
    p = pd.read_csv(os.path.join(HERE, "paths.csv"))
    a = p[p["kind"] == "add"].copy()
    a["jump"] = a["t1_open"] - a["t1_open_spy"]
    a["open_to_d0"] = (1 + a["d0"]) / (1 + a["t1_open"]) - (1 + a["d0_spy"]) / (1 + a["t1_open_spy"])
    a["d0p60"] = a["d0+60"] - a["d0+60_spy"]
    L = pd.read_csv(os.path.join(HERE, "events_located.csv"))[["event_id", "from400"]]
    a = a.merge(L, on="event_id", how="left")
    out = {"by_year": {str(y): stats(g) for y, g in a.groupby("year")},
           "by_period": {name: stats(a[(a["year"] >= lo) & (a["year"] <= hi)])
                         for name, lo, hi in (("2007-2014", 2007, 2014), ("2015-2019", 2015, 2019),
                                              ("2020-2021", 2020, 2021), ("2022-2026", 2022, 2026))},
           "2015-2026_from_sp400": stats(a[(a["year"] >= 2015) & (a["from400"] == True)]),  # noqa: E712
           "2015-2026_not_from_sp400": stats(a[(a["year"] >= 2015) & (a["from400"] != True)]),  # noqa: E712
           "largest_jumps_2020_2026": a[a["year"] >= 2020].nlargest(8, "jump")[["event_id", "jump"]]
           .round(4).values.tolist()}
    with open(os.path.join(HERE, "extra.json"), "w") as f:
        json.dump(out, f, indent=1)
    for k, v in out["by_period"].items():
        print(k, {x: (round(y, 4) if isinstance(y, float) else y) for x, y in v.items()})
    for k in ("2015-2026_from_sp400", "2015-2026_not_from_sp400"):
        print(k, {x: (round(y, 4) if isinstance(y, float) else y) for x, y in out[k].items()})


if __name__ == "__main__":
    main()
