"""The BOOST on fresh coins, second by second (Oct 5, Ideas #223).

pump.fun keeps 1-second candles for recent coins (research/boost_week_download.py --candles). For every graduated
coin of the last ~day (pump.fun's list reaches ~1,050 coins back), from 90 s before graduation to 420 s after:

  1. the pop: price 0 ... 420 s after graduation against the graduation price (the curve's last price), the share at
     2x+ and 2.7x+ at our 300 s sale, against September's 1-minute-candle numbers (Ideas #214)
  2. coins our rule could buy (at 85%+ of the graduation price for 22 s+ before graduating, so the look at +15 s
     saw them): their trade from the look's fill to a sale at 240 ... 360 s, against selling at 300 s
  3. when the price peaks and when the selling volume comes (the farmers' exit), second by second
  4. pump.fun's own boost_mode for each coin (did it get the buyback?) and SOL vs USDC pairs

  python research/boost_week_study.py --dir data/boost_1s
"""

from __future__ import annotations

import argparse
import bisect
import json
import statistics as st
from collections import Counter, defaultdict
from pathlib import Path

SOL_MINT = "11111111111111111111111111111111"
TIMES = (0, 30, 60, 120, 180, 240, 270, 285, 300, 315, 330, 360, 400)
SALES = (240, 270, 285, 300, 315, 330, 360)
LOOK_S, FILL_S = 15.0, 7.0


def load(folder: Path) -> list[dict]:
    coins = []
    for f in folder.glob("*.json"):
        if f.name == "list.jsonl":
            continue
        d = json.loads(f.read_text())
        if d.get("skipped") or not d.get("candles") or not d.get("g"):
            continue
        coins.append(d)
    return coins


def path_of(d: dict):
    """(times, closes) and the graduation price (the last curve close), or None if the curve isn't in the data."""
    cs = d["candles"]
    g = d["g"]
    curve = [c for c in cs if c[0] < g]
    if not curve:
        return None
    ts = [c[0] for c in cs]
    px = [c[4] for c in cs]
    return ts, px, curve[-1][4]


def at(ts, px, t):
    i = bisect.bisect_right(ts, t) - 1
    return px[i] if i >= 0 else None


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", required=True)
    args = ap.parse_args()
    coins = load(Path(args.dir))
    rows, dropped = [], Counter()
    for d in coins:
        p = path_of(d)
        if p is None:
            dropped["no curve trades in the 90 s before graduation (created and graduated at once)"] += 1
            continue
        ts, px, gp = p
        g = d["g"]
        mult = {t: at(ts, px, g + t) / gp for t in TIMES}
        pre = [(t, x) for t, x in zip(ts, px) if g - 90 <= t < g]
        t85 = next((t for t, x in pre if x >= 0.85 * gp), None)
        lingered = t85 is not None and (g - t85 >= LOOK_S + FILL_S)
        entry = None
        if lingered:
            fill = at(ts, px, t85 + LOOK_S + FILL_S)
            entry = fill / gp if fill else None
        post = [(t - g, x / gp, c[5]) for t, x, c in zip(ts, px, d["candles"]) if g <= t <= g + 420]
        peak_t = max(post, key=lambda r: r[1])[0] if post else None
        vol = defaultdict(float)
        for t, _, v in post:
            vol[int(t // 10) * 10] += v
        rows.append({"mult": mult, "entry": entry, "peak_t": peak_t, "vol": vol, "boost_mode": d.get("boost_mode"),
                     "usdc": (d.get("quote_mint") or SOL_MINT) != SOL_MINT, "program": d.get("program"),
                     "g": g})
    print(f"{len(rows)} graduated coins with 1-second prices (graduated "
          f"{min(r['g'] for r in rows):.0f} .. {max(r['g'] for r in rows):.0f}); left out: "
          + ", ".join(f"{n} {w}" for w, n in dropped.items()))
    # pump.fun's boost_mode NONE = no buyback: Mayhem coins (their curves fail the scanner's standard-curve check,
    # Oct 5: all 157 no-buyback SOL pairs of the day did, all 832 standard curves got the buyback)
    sol = [r for r in rows if not r["usdc"] and r["boost_mode"] != "NONE"]
    mayhem = [r for r in rows if not r["usdc"] and r["boost_mode"] == "NONE"]
    print(f"quote: {len(rows) - sum(r['usdc'] for r in rows)} SOL pairs ({len(sol)} with the buyback, {len(mayhem)} "
          f"without: Mayhem coins), {sum(r['usdc'] for r in rows)} USDC pairs")

    print("\n1. price after graduation / graduation price, SOL-paired coins with the buyback (what our scanner trades; "
          "September, 1-minute candles: median -5% at 1 min, -15/-20% at 5 min, 10-14% at 2x+ at 5 min)")
    for t in TIMES:
        xs = sorted(r["mult"][t] for r in sol)
        print(f"   +{t:3d} s: median {st.median(xs):.2f}, mean {st.mean(xs):.2f}, 2x+ {sum(x >= 2 for x in xs) / len(xs):.0%},"
              f" 2.7x+ {sum(x >= 2.7 for x in xs) / len(xs):.0%}, under 0.5x {sum(x < 0.5 for x in xs) / len(xs):.0%}")
    if mayhem:
        print(f"   Mayhem coins (no buyback, the bot skips them): {len(mayhem)}, median "
              + ", ".join(f"{st.median(r['mult'][t] for r in mayhem):.2f} at +{t} s" for t in (30, 60, 300)))
    usdc = [r for r in rows if r["usdc"]]
    if usdc:
        xs = [r["mult"][300] for r in usdc]
        print(f"   USDC pairs: {len(xs)} coins, at +300 s median {st.median(xs):.2f}, mean {st.mean(xs):.2f}")

    buy = [r for r in sol if r["entry"]]
    print(f"\n2. coins our rule could buy (at 85%+ for {LOOK_S + FILL_S:.0f} s+ before graduating): {len(buy)} of {len(sol)}; "
          f"entry (the look's fill) median {st.median(r['entry'] for r in buy):.2f} x the graduation price")
    base = [r["mult"][300] / r["entry"] for r in buy]
    print(f"   selling at 300 s: gross {st.mean(base) * 100 - 100:+.1f}% a trade on average, typical "
          f"{st.median(base) * 100 - 100:+.1f}%, 3x+ {sum(x >= 3 for x in base) / len(base):.0%}")
    for t in SALES:
        rel = [r["mult"][t] / r["entry"] - r["mult"][300] / r["entry"] for r in buy]
        better = sum(r["mult"][t] > r["mult"][300] for r in buy) / len(buy)
        se = st.stdev(rel) / len(rel) ** 0.5 * 100
        print(f"   sell at {t} s instead: {st.mean(rel) * 100:+.1f} points a trade (+-{2 * se:.1f}), "
              f"median {st.median(rel) * 100:+.1f}, better on {better:.0%} of coins")

    print("\n3. when the price peaks after graduation (all SOL pairs) and when the volume comes")
    peaks = sorted(r["peak_t"] for r in sol if r["peak_t"] is not None)
    print(f"   peak second: median {st.median(peaks):.0f} s, quartiles {peaks[len(peaks) // 4]:.0f} / "
          f"{peaks[3 * len(peaks) // 4]:.0f} s; " + ", ".join(
              f"{a}-{b} s {sum(a <= p < b for p in peaks) / len(peaks):.0%}"
              for a, b in ((0, 60), (60, 240), (240, 300), (300, 360), (360, 421))))
    buckets = sorted({b for r in sol for b in r["vol"]})
    tot = {b: sum(r["vol"].get(b, 0) for r in sol) for b in buckets}
    top = sorted(tot, key=lambda b: -tot[b])[:6]
    print("   busiest 10 s windows by SOL volume (all coins summed): "
          + ", ".join(f"{b}-{b + 10} s {tot[b]:,.0f} SOL" for b in sorted(top)))


if __name__ == "__main__":
    main()
