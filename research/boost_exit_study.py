"""Where the 85% BOOST trade's money comes from: selling on the curve near graduation, or holding longer
after it, against the bot's rule (enter at 85% of the graduation price, no stop, sell 300 s after graduation).

Same three periods and fills as research/boost_sweep.py (H1, H2: called coins; F: every new coin).
Take-profits fill at the target. Results are in research/POSTMORTEM.md ("Where the 85% trade's money
comes from").

  python research/boost_exit_study.py --calls data/call_candles --grad data/calls_all/grad \\
      --sol-prices sol_daily.json --forward data/fwd
"""

from __future__ import annotations

import argparse
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import boost_sweep as bs  # noqa: E402
from entry_features_study import load_sol  # noqa: E402


def rules() -> dict[str, bs.Rule]:
    base = dict(frac=0.85, near_high=None, stop=None, curve_ts=120.0)
    out = {"hold, sell 300 s after graduation": bs.Rule(**base, exit_after=300.0)}
    for lvl in (0.92, 0.95, 0.97, 0.99):
        tp = (lvl / 0.85 - 1) * 100
        out[f"sell all on the curve at {lvl:.0%}"] = bs.Rule(**base, exit_after=300.0, tp=(tp, 1.0))
        out[f"sell half at {lvl:.0%}, rest at 300 s"] = bs.Rule(**base, exit_after=300.0, tp=(tp, 0.5))
    for ex in (240, 360, 420, 600, 900, 1800, 3600):
        out[f"sell {ex} s after graduation"] = bs.Rule(**base, exit_after=float(ex))
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--calls", required=True)
    ap.add_argument("--grad", required=True)
    ap.add_argument("--sol-prices", required=True)
    ap.add_argument("--forward", required=True, help="folder with boost_fwd/coins.jsonl and fwd_cache/")
    args = ap.parse_args()
    coins = bs.load_history(Path(args.calls), Path(args.grad), load_sol(args.sol_prices)) + bs.load_forward(Path(args.forward))
    print({p: sum(c.period == p for c in coins) for p in ("H1", "H2", "F")}, "coins")
    for name, r in rules().items():
        cells = []
        for p in ("H1", "H2", "F"):
            xs = [res[2] for c in coins if c.period == p and (res := bs.simulate(c, r)) is not None]
            if len(xs) > 1:
                cells.append(f"{p} {statistics.mean(xs):+6.1f}±{statistics.stdev(xs) / len(xs) ** .5:4.1f} "
                             f"({len(xs)}) median {statistics.median(xs):+5.1f}")
        print(f"{name:36} " + " | ".join(cells))


if __name__ == "__main__":
    main()
