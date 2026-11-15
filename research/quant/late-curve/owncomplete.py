"""The fills where our own 0.07 SOL buy would complete the curve (the fill price leaves under 0.07 SOL to the
graduation): the data can't replay those (we would be the graduating buy). Each level with and without them."""
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import data  # noqa: E402
import lc  # noqa: E402
import qlab  # noqa: E402

coins = data.load()
print("| entry | fills our buy would complete | those: mean % | the rest: trades | mean % | w/o top 1% | Aug 10-30 | Aug 31-Sep 13 | 90% interval | P(mean<=0) |")
print("|---|---|---|---|---|---|---|---|---|---|")
for x in (0.99, 0.995, 0.997, 0.998, 0.999):
    rows = lc.run(coins, lc.params(x=x))
    own = [r for r in rows if lc.V_GRAD * math.sqrt(r["x_in"]) + lc.BASE_SIZE >= lc.V_GRAD]
    rest = [r for r in rows if lc.V_GRAD * math.sqrt(r["x_in"]) + lc.BASE_SIZE < lc.V_GRAD]
    a, b = data.halves(rest)
    e = qlab.evaluate(rest)
    print(f"| {x:g} | {len(own)} of {len(rows)} ({len(own) / len(rows):.0%}) | {lc.mean(own):+.2f} | {len(rest)} | {e['mean']:+.2f} | "
          f"{e['mean_wo_top1pct']:+.2f} | {lc.mean(a):+.2f} | {lc.mean(b):+.2f} | {e['lo90']:+.2f} to {e['hi90']:+.2f} | {e['p_mean_le_0']:.3f} |")
