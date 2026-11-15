"""Does this engine price today's rule as the paper system does? rule_bot's trades (the bot's own look, priced here)
against outcomes' `ret` on the same coins (the certification's buys).

  python research/quant/strat-curve/validate.py [set]
"""

from __future__ import annotations

import pickle
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))

import qlab  # noqa: E402
import scurve_sim as sim  # noqa: E402


def main() -> int:
    st = sys.argv[1] if len(sys.argv) > 1 else "base"
    rows = pickle.loads((sim.CACHE / f"rows_{st}_rule_bot.pkl").read_bytes())
    c = qlab.coins().drop_duplicates("mint").set_index("mint")
    el = c[c["eligible"]]
    mine = {r["mint"]: r for r in rows}
    both = [m for m in el.index if m in mine]
    print(f"eligible {len(el)}, priced here {len(rows)}, both {len(both)}; eligible not here {len(el) - len(both)}, "
          f"here not eligible {len(set(mine) - set(el.index))}")
    de = np.array([mine[m]["entry_ts"] - el.loc[m, "entry_ts"] for m in both])
    dp = np.array([mine[m]["entry_px"] / el.loc[m, "entry_px"] - 1 for m in both])
    dr = np.array([mine[m]["ret"] - el.loc[m, "ret"] for m in both])
    print("entry time here - outcomes (s): " + ", ".join(f"p{q}={np.percentile(de, q):.1f}" for q in (5, 25, 50, 75, 95)))
    print("entry price here / outcomes - 1: " + ", ".join(f"p{q}={np.percentile(dp, q):+.4f}" for q in (5, 25, 50, 75, 95)))
    print("ret here - outcomes (points): " + ", ".join(f"p{q}={np.percentile(dr, q):+.2f}" for q in (5, 25, 50, 75, 95)))
    print(f"mean ret on the common coins: here {np.mean([mine[m]['ret'] for m in both]):+.2f}%, "
          f"outcomes {el.loc[both, 'ret'].mean():+.2f}%; |diff| > 5 points on {(abs(dr) > 5).sum()} coins")
    big = sorted(both, key=lambda m: -abs(mine[m]["ret"] - el.loc[m, "ret"]))[:8]
    for m in big:
        r, o = mine[m], el.loc[m]
        print(f"  {m[:8]} here {r['ret']:+.1f} ({r['why']}) outcomes {o['ret']:+.1f} ({o['reason']}); "
              f"entry dt {r['entry_ts'] - o['entry_ts']:+.0f} s, px {r['entry_px'] / o['entry_px'] - 1:+.3f}, "
              f"exit dt {r['exit_ts'] - o['exit_ts']:+.0f} s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
