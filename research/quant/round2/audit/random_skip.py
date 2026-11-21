"""How often a coin flip clears FILTER_ROUND2.md's bar: keep each eligible buy with probability p, independently of
anything, and score it exactly as the bar says (paired, a skipped buy 0, ret and ret_look, 8 folds, days resampled).
The rule loses on average (-3.69% a buy over the 48 days), so skipping any buy at random 'gains' its loss."""

from __future__ import annotations

import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import bar  # noqa: E402


def main(draws: int = 200):
    b = bar.base()
    b = b[b["week"].isin(bar.FOLDS)]
    keys = list(zip(b["mint"], b["day"]))
    for p in (0.5, 0.52, 0.55, 0.6, 0.7):
        rng = random.Random(11)
        clear = g_sum = both = 0
        gains = []
        for _ in range(draws):
            keep = {k: rng.random() < p for k in keys}
            r1, r2 = bar.bar(keep, b, "ret"), bar.bar(keep, b, "ret_look")
            gains.append(r1["gain"])
            clear += r1["clears"]
            both += r1["clears"] and r2["clears"]
            g_sum += r1["gain"]
        gains.sort()
        print(f"keep p={p}: mean gain {g_sum / draws:+.2f} (5-95% of draws {gains[int(.05 * draws)]:+.2f} to "
              f"{gains[int(.95 * draws)]:+.2f}); clears on ret {clear / draws:.0%}, on ret and ret_look "
              f"{both / draws:.0%}", flush=True)


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 200)
