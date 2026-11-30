"""When was Kamino's oracle a pool value and when a market price? Per quarter, for each LST: the share of days its
Kamino ratio fell by more than 1 bp and the largest daily move; for JitoSOL also the gap to Jito's own value.
(Value data only: no DEX price is read.)

  python -I research/quant/round8/lst/vcheck.py --raw <scratch>/r8lst/hist
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))      # -I drops the script's folder; add it back
from build import kamino_series  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", required=True)
    ap.add_argument("--names", nargs="*", default=["JitoSOL", "mSOL", "bSOL", "jupSOL", "hSOL", "vSOL"])
    ap.add_argument("--denom", default="SOL", help="divide by this reserve's oracle price instead of SOL's")
    a = ap.parse_args()
    raw = Path(a.raw)
    sol = kamino_series(raw, a.denom)
    j = json.loads((raw / "jito" / "stake_pool_stats.json").read_text())
    jito = {}
    for x, y in zip(j["tvl"], j["supply"]):
        d = dt.datetime.fromisoformat(x["date"].replace("Z", "+00:00")).date() + dt.timedelta(days=1)
        jito[d] = x["data"] / 1e9 / y["data"]
    for name in a.names:
        k = kamino_series(raw, name)
        ts = sorted(t for t in k if t in sol)
        v = {dt.datetime.utcfromtimestamp(t).date(): k[t] / sol[t] for t in ts}
        days = sorted(v)
        q = defaultdict(lambda: {"n": 0, "down": 0, "maxmove": 0.0, "gap": []})
        for d0, d1 in zip(days, days[1:]):
            key = f"{d1.year}Q{(d1.month - 1) // 3 + 1}"
            s = v[d1] / v[d0] - 1
            q[key]["n"] += 1
            q[key]["down"] += s < -1e-4
            q[key]["maxmove"] = max(q[key]["maxmove"], abs(s) * 1e4)
            if name == "JitoSOL" and d1 in jito:
                q[key]["gap"].append(abs(v[d1] / jito[d1] - 1) * 1e4)
        print(name)
        for key in sorted(q):
            g = q[key]["gap"]
            extra = f", |Kamino/Jito - 1| median {np.median(g):.1f} bps, max {max(g):.1f}" if g else ""
            print(f"  {key}: {q[key]['n']} days, {q[key]['down']} down >1bp, largest move {q[key]['maxmove']:.1f} "
                  f"bps{extra}")


if __name__ == "__main__":
    main()
