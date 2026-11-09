"""The owner's idea (Nov 9, Ideas #390): learn the jackpot pattern on a few days, use it on the next few. F only
(research/shadow_oct16.csv, Sept 25 - Oct 16, already read; jackpot_predictor_study.load refuses anything later).
Learn on 3 days (each feature's median cut and the side that jackpotted more; the strongest gap picked), use on the
next 2 (buy only that side), step 2 days. The bot's own look's buys at the audited costs.

  python research/week_pattern_check_nov09.py
"""
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "research"))
import jackpot_predictor_study as jp  # noqa: E402

buys = [b for b in jp.load() if b.look]
days = sorted({b.t[:10] for b in buys})
names = sorted({n for n in jp.RAW + jp.DERIVED + tuple(n for n, _ in jp.BREADTH)
                if sum(b.f.get(n) is not None for b in buys) > 0.8 * len(buys)})

def gap(bs, k, cut):
    x, j = jp.arr(bs, k), jp.jacks(bs)
    ok = ~np.isnan(x)
    a, b = j[ok & (x > cut)], j[ok & ~(x > cut)]
    return (a.mean() - b.mean()) if a.size >= 8 and b.size >= 8 else np.nan

kept_r, all_r, kept_j, skip_j, rows = [], [], [], [], []
agree = tot = 0
i = 3
while i + 2 <= len(days):
    a = [b for b in buys if b.t[:10] in days[i - 3:i]]
    bb = [b for b in buys if b.t[:10] in days[i:i + 2]]
    i += 2
    if len(a) < 60 or len(bb) < 30:
        continue
    best = None
    for k in names:
        cut = float(np.nanmedian(jp.arr(a, k)))
        g = gap(a, k, cut)
        if np.isnan(g):
            continue
        g2 = gap(bb, k, cut)
        if not np.isnan(g2) and g != 0 and g2 != 0:
            tot += 1
            agree += (g > 0) == (g2 > 0)
        if best is None or abs(g) > abs(best[1]):
            best = (k, g, cut)
    k, g, cut = best
    x = jp.arr(bb, k)
    keep = np.isnan(x) | ((x > cut) if g > 0 else ~(x > cut))
    r, j = jp.rets(bb), jp.jacks(bb)
    kept_r += list(r[keep])
    all_r += list(r)
    kept_j += list(j[keep])
    skip_j += list(j[~keep])
    rows.append(f"  learn {days[i-5]}..{days[i-3]} ({len(a)} buys) -> use {days[i-2]}..{days[i-1]} ({len(bb)}): "
                f"{k} {'>' if g > 0 else '<='} {cut:.3g}; kept {keep.sum()}: {r[keep].mean():+.1f}% a buy vs all "
                f"{r.mean():+.1f}%")
print(f"{len(rows)} learn-3-days -> use-2-days tries (F, the bot's look's {len(buys)} buys)")
print("\n".join(rows))
print(f"\nEvery feature's direction held into the next 2 days {agree} of {tot} times ({agree / tot:.0%}; "
      "coin flip 50%)")
kr, ar = np.array(kept_r), np.array(all_r)
print(f"The strategy, pooled: kept {len(kr)} of {len(ar)} buys; jackpots kept {np.mean(kept_j):.1%} vs skipped "
      f"{np.mean(skip_j):.1%}; mean a buy kept {kr.mean():+.1f}% vs all {ar.mean():+.1f}%")
rng = np.random.default_rng(9)
# a random half kept, same share, as the luck line
sh = len(kr) / len(ar)
rand = [ar[rng.random(len(ar)) < sh].mean() for _ in range(4000)]
print(f"A random {sh:.0%} of the same buys: mean {np.mean(rand):+.1f}% a buy, 90% of draws within "
      f"[{np.percentile(rand, 5):+.1f}, {np.percentile(rand, 95):+.1f}]")
