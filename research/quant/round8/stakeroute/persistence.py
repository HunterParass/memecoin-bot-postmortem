"""After the verdict (descriptive, decides nothing): does an LST's trailing yield predict its next yield? Every Monday
of the score period with a full window ahead, across the big 4 and across all LSTs with values, the rank correlation
between the trailing W-day yield and the next W-day yield, and how often the trailing leader stayed ahead of JitoSOL.

  python -I research/quant/round8/stakeroute/persistence.py --built <scratch>/r8stakeroute/built
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
from scipy.stats import spearmanr

sys.path.insert(0, str(Path(__file__).resolve().parent))      # -I drops the script's folder; add it back
from common import BIG4  # noqa: E402
from sim import SPLIT, load_lst, trailing  # noqa: E402

HERE = Path(__file__).resolve().parent


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--built", required=True)
    a = ap.parse_args()
    days, vals = load_lst(Path(a.built) / "lst_daily.csv")
    i0 = days.index(SPLIT)
    out = {}
    for w in (30, 90):
        for uni_name, uni in (("big 4", list(BIG4)), ("all LSTs", list(vals))):
            rhos, lead_beat_j, lead_is_best, n = [], 0, 0, 0
            for i in range(i0, len(days) - w):
                if days[i].weekday() != 0:
                    continue
                past = {x: trailing(vals[x], i, w) for x in uni}
                fut = {x: trailing(vals[x], i + w, w) for x in uni}
                ok = [x for x in uni if np.isfinite(past[x]) and np.isfinite(fut[x])]
                if len(ok) < 3:
                    continue
                rhos.append(spearmanr([past[x] for x in ok], [fut[x] for x in ok])[0])
                lead = max(ok, key=lambda x: past[x])
                n += 1
                lead_beat_j += fut[lead] >= fut["JitoSOL"]
                lead_is_best += lead == max(ok, key=lambda x: fut[x])
            out[f"W={w}, {uni_name}"] = {
                "mondays": n, "mean_rank_corr_past_vs_next": round(float(np.mean(rhos)), 3),
                "share_leader_next_yield_at_least_JitoSOL": round(lead_beat_j / n, 3),
                "share_leader_stays_the_best": round(lead_is_best / n, 3)}
    out["note"] = "computed after the verdict (Nov 30 2026); descriptive only"
    (HERE / "persistence.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
