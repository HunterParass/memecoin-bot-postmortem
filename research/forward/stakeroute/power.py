"""Power of the STAKEROUTE bar, from the source study's committed daily values (no download): every 13-, 26- and
52-week window starting weekly inside Dec 1 2024 - Nov 30 2026, run through read.py's evaluate() from 10 SOL in
JitoSOL. Writes power.json.

  python -I power.py
"""
from __future__ import annotations

import datetime as dt
import json
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
from read import evaluate  # noqa: E402
from sim import load_lst  # noqa: E402

SRC = HERE.parents[1] / "quant" / "round8" / "stakeroute"


def main() -> None:
    days, vals = load_lst(SRC / "lst_daily.csv")
    cost = json.loads((HERE / "frozen.json").read_text())["cost"]
    first, last = dt.date(2024, 12, 1), dt.date(2026, 11, 30)
    out = {"note": "share of past windows (Dec 2024 - Nov 2026, weekly starts) that the registered bar would have "
                   "called PASS, FAIL or NO SWITCH; overlapping windows, so a guide, not a precise power"}
    for weeks in (13, 26, 52):
        rows = []
        s = first
        while s + dt.timedelta(days=7 * weeks) <= last:
            e = s + dt.timedelta(days=7 * weeks)
            r = evaluate(days, vals, days.index(s), days.index(e), cost, n_random=500, draws=1000)
            rows.append({"start": str(s), "verdict": r["verdict"].split(":")[0], "extra_sol": r["extra_sol_vs_JitoSOL"],
                         "switches": r["switches"], "random_share": r["random_share_at_least_as_good"],
                         "persistence": r["persistence_share"], "bootstrap_p": r["bootstrap_p"]})
            s += dt.timedelta(days=7)
        recent = [x for x in rows if x["start"] >= "2025-12-01"]
        out[f"{weeks}_weeks"] = {"windows": len(rows), "verdicts": dict(Counter(x["verdict"] for x in rows)),
                                 "pass_share": round(sum(x["verdict"] == "PASS" for x in rows) / len(rows), 3),
                                 "recent_windows_from_2025-12": len(recent),
                                 "recent_verdicts": dict(Counter(x["verdict"] for x in recent)),
                                 "rows": rows}
        print(weeks, out[f"{weeks}_weeks"]["verdicts"], "recent:", out[f"{weeks}_weeks"]["recent_verdicts"], flush=True)
    (HERE / "power.json").write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
