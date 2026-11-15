"""Why the higher entry level is better, and how sure the gap is (discovery; read after the choice was frozen).
- the level's dose-response on both halves (0.998 and 0.999 were scored here AFTER the finalists were frozen at
  0.997 / 0.995: they are counted as tries, and not selectable);
- the 99.7% rule against the 99% rule: a day bootstrap of the gap; which coins each has that the other hasn't;
- the fills where our own 0.07 SOL would complete the curve."""
import math
import random
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import data  # noqa: E402
import lc  # noqa: E402
import qlab  # noqa: E402

coins = data.load()
R = {}
print("| entry level | trades | mean % | w/o top 1% | Aug 10-30 (2 s / 3 s) | Aug 31-Sep 13 (2 s / 3 s) | graduated | P(mean<=0) |")
print("|---|---|---|---|---|---|---|---|")
for x in (0.97, 0.98, 0.985, 0.99, 0.995, 0.997, 0.998, 0.999):
    r2, r3 = lc.run(coins, lc.params(x=x)), lc.run(coins, lc.params(x=x, lat=3.0))
    R[x] = r2
    a2, b2 = data.halves(r2)
    a3, b3 = data.halves(r3)
    e = qlab.evaluate(r2)
    print(f"| {x:g} | {len(r2)} | {e['mean']:+.2f} | {e['mean_wo_top1pct']:+.2f} | {lc.mean(a2):+.2f} / {lc.mean(a3):+.2f} | "
          f"{lc.mean(b2):+.2f} / {lc.mean(b3):+.2f} | {np.mean([r['grad'] for r in r2]):.1%} | {e['p_mean_le_0']:.3f} |", flush=True)


def gap(hi, lo, days=None, boot=4000):
    """mean(hi) - mean(lo), resampling whole days."""
    bh, bl = defaultdict(list), defaultdict(list)
    for r in hi:
        bh[r["day"]].append(r["ret"])
    for r in lo:
        bl[r["day"]].append(r["ret"])
    keys = sorted(d for d in set(bh) | set(bl) if days is None or days(d))
    rng = random.Random(7)
    out = []
    for _ in range(boot):
        pick = [keys[rng.randrange(len(keys))] for _ in keys]
        h = [x for d in pick for x in bh[d]]
        l = [x for d in pick for x in bl[d]]
        out.append(sum(h) / len(h) - sum(l) / len(l))
    out.sort()
    h = [x for d in keys for x in bh[d]]
    l = [x for d in keys for x in bl[d]]
    return sum(h) / len(h) - sum(l) / len(l), out[int(.05 * boot)], out[int(.95 * boot)], sum(o <= 0 for o in out) / boot


print()
for x in (0.997, 0.995):
    for name, days in (("all discovery", None), ("Aug 10-30", lambda d: d <= data.CHOOSE_TO),
                       ("Aug 31 - Sep 13", lambda d: d > data.CHOOSE_TO)):
        g = gap(R[x], R[0.99], days)
        print(f"{x:g} minus 0.99, {name}: {g[0]:+.2f} points a trade (90% {g[1]:+.2f} to {g[2]:+.2f}), P(gap<=0) {g[3]:.3f}")

# which coins
print()
k99 = {(r["mint"], r["day"]): r for r in R[0.99]}
k997 = {(r["mint"], r["day"]): r for r in R[0.997]}
both = set(k99) & set(k997)
only99 = set(k99) - set(k997)
only997 = set(k997) - set(k99)
print(f"coins in both: {len(both)}: the 99% rule {np.mean([k99[k]['ret'] for k in both]):+.2f}, the 99.7% rule "
      f"{np.mean([k997[k]['ret'] for k in both]):+.2f}; the same fill on {sum(k99[k]['entry_ts'] == k997[k]['entry_ts'] for k in both)}")
o = [k99[k] for k in only99]
print(f"only the 99% rule: {len(o)}: {lc.mean(o):+.2f} (graduated {np.mean([r['grad'] for r in o]):.1%}; "
      f"median s to graduation {np.nanmedian([r['wait_g'] for r in o]):.0f})")
o = [k997[k] for k in only997]
print(f"only the 99.7% rule: {len(o)}: {lc.mean(o):+.2f}")
# the 99% rule's coins the 99.7% rule skips: it never traded at 99.7%+ before completing, or it completed within 2 s
for nm, hi in (("99.7%", 0.997), ("99.5%", 0.995)):
    rows = R[hi]
    own = [r for r in rows if lc.V_GRAD * math.sqrt(r["x_in"]) + lc.BASE_SIZE >= lc.V_GRAD]
    rest = [r for r in rows if lc.V_GRAD * math.sqrt(r["x_in"]) + lc.BASE_SIZE < lc.V_GRAD]
    print(f"{nm}: our own 0.07 SOL would complete the curve on {len(own)} of {len(rows)} fills ({len(own) / len(rows):.1%}): "
          f"those {lc.mean(own):+.2f}%, the rest {lc.mean(rest):+.2f}% (w/o top 1% {lc.wo_top(rest):+.2f})")
    a, b = data.halves(rest)
    print(f"    the rest: Aug 10-30 {lc.mean(a):+.2f}, Aug 31 - Sep 13 {lc.mean(b):+.2f}; " + qlab.report("rest", rest, 133))
    for lo_, hi_ in ((0, 0.9), (0.9, 0.95), (0.95, 0.98), (0.98, 0.995), (0.995, 0.9988), (0.9988, 1.02)):
        v = [r for r in rows if lo_ <= r["x_in"] < hi_]
        print(f"    fill at {lo_:g}-{hi_:g} of the graduation price: {len(v)} trades, {lc.mean(v):+.2f}%, graduated "
              f"{np.mean([r['grad'] for r in v]):.1%}, median s to graduation {np.nanmedian([r['wait_g'] for r in v]):.0f}")
