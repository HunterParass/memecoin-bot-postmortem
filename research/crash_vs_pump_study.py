"""BOOST coins that crashed vs coins that pumped: is there anything at the buy to size by? (Oct 5, Ideas #247)

The question: if anything we can see when we buy separates the coins that pump from the coins that crash, the bot
could bet more on the likely pumps and less on the likely crashes.

Coins: our rule's buys among Oct 4-5's graduations (research/boost_cliff_study.py's 1-second prices: at 85%+ of the
graduation price for 22 s+ before graduating). Outcome: the price 300 s after graduation over the look's fill
(before costs). Crashed = under 0.5x, pumped = 1.5x or more. Only graduates are in the download; the coins that
never graduate (~10% of our buys, -88%) aren't here.

Features, all known at the moment of the buy (nothing after it):
  price (every coin):  entry level (fill / graduation price), the 22 s from first sight of 85% to the fill (rise
                       and the dip from its high), seconds with trades in the 30 s before the fill (how busy), the
                       coin's age at the fill, the hour (UTC)
  trades (coins with a trade download, research/sandwich_study.py): buys, buyers, average buy, the biggest
                       wallet's share of the buying, the selling share, in the 90 s before graduation up to the fill

For each feature: the coins split at its median, the average and median trade, crashed and pumped shares, in each
half of the day. A feature is only interesting if it points the same way in both halves. Then the sizing test:
fit "bet 1.5x on the better half, 0.5x on the worse" on the first half of the day, apply it to the second.

  python research/crash_vs_pump_study.py --cliff data/cliff --trades data/sandwich
"""

from __future__ import annotations

import argparse
import bisect
import json
import statistics as st
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

LOOK_S, FILL_S = 15.0, 7.0


def rows_from(cliff: Path, trades: Path) -> list[dict]:
    tapes = {}
    for f in trades.glob("*.json"):
        if f.name == "list.jsonl":
            continue
        d = json.loads(f.read_text())
        if not d.get("skipped") and "buy" in d:
            tapes[d["mint"]] = d["buy"]["trades"]
    out = []
    for f in cliff.glob("*.json"):
        d = json.loads(f.read_text())
        cs = sorted({c[0]: c for c in d["candles"]}.values())   # early downloads repeated a page
        g = d["g"]
        if d.get("boost_mode") == "NONE" or g - d["created_ms"] / 1000 < 60:
            continue
        curve = [c for c in cs if c[0] < g]
        if not curve:
            continue
        gp = curve[-1][2]
        ts = [c[0] for c in cs]
        cl = [c[2] for c in cs]

        def at(t):
            i = bisect.bisect_right(ts, t) - 1
            return cl[i] if i >= 0 else None
        t85 = next((t for t, _, c in curve if t >= g - 90 and c >= 0.85 * gp), None)
        if t85 is None or g - t85 < LOOK_S + FILL_S:
            continue
        te = t85 + LOOK_S + FILL_S
        fill, sale = at(te), at(g + 300)
        if not fill or not sale:
            continue
        seg = [c for t, _, c in curve if t85 <= t <= te]
        r = {"mint": d["mint"], "g": g, "ret": sale / fill,
             "entry level": fill / gp,
             "rise in the 22 s": fill / at(t85),
             "dip from the high": fill / max(seg) if seg else 1.0,
             "busy seconds (30 s)": sum(1 for t in ts if te - 30 <= t <= te),
             "age at the buy (min)": (te - d["created_ms"] / 1000) / 60,
             "hour (UTC)": datetime.fromtimestamp(te, timezone.utc).hour}
        tape = tapes.get(d["mint"])
        if tape:
            before = [t for t in tape if t["ts"] <= te]
            buys = [t for t in before if t["is_buy"]]
            if len(buys) >= 5:
                by = defaultdict(float)
                for t in buys:
                    by[t["wallet"]] += t["sol"]
                bsol = sum(by.values())
                ssol = sum(t["sol"] for t in before if not t["is_buy"])
                r.update({"buys": len(buys), "buyers": len(by), "average buy (SOL)": bsol / len(buys),
                          "top wallet share": max(by.values()) / bsol if bsol else 0,
                          "selling share": ssol / (ssol + bsol) if ssol + bsol else 0})
        out.append(r)
    return out


def describe(xs: list[dict]) -> str:
    rets = [x["ret"] for x in xs]
    return (f"{len(xs):3d} coins: avg {st.mean(rets) - 1:+6.1%}, median {st.median(rets) - 1:+6.1%}, "
            f"crashed {sum(r < 0.5 for r in rets) / len(rets):3.0%}, pumped {sum(r >= 1.5 for r in rets) / len(rets):3.0%}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cliff", required=True)
    ap.add_argument("--trades", required=True)
    args = ap.parse_args()
    rows = sorted(rows_from(Path(args.cliff), Path(args.trades)), key=lambda r: r["g"])
    mid = len(rows) // 2
    halves = (("1st half", rows[:mid]), ("2nd half", rows[mid:]))
    print(f"our rule's coins that graduated: {describe(rows)}")
    rets = [r["ret"] for r in rows]
    print(f"   crashed (under 0.5x at 300 s): {sum(x < 0.5 for x in rets)}, pumped (1.5x+): {sum(x >= 1.5 for x in rets)}, "
          f"in between: {sum(0.5 <= x < 1.5 for x in rets)}")
    feats = [k for k in rows[0] if k not in ("mint", "g", "ret")] + ["buys", "buyers", "average buy (SOL)",
                                                                      "top wallet share", "selling share"]
    consistent = []
    print("\nsplit at each feature's median (high vs low), average trade in each half of the day")
    for f in feats:
        have = [r for r in rows if f in r]
        if len(have) < 30:
            continue
        cut = st.median(r[f] for r in have)
        cells, signs = [], []
        for name, h in halves:
            h = [r for r in h if f in r]
            hi = [r["ret"] for r in h if r[f] > cut]
            lo = [r["ret"] for r in h if r[f] <= cut]
            if len(hi) < 5 or len(lo) < 5:
                continue
            d = st.mean(hi) - st.mean(lo)
            signs.append(d > 0)
            cells.append(f"{name}: high {st.mean(hi) - 1:+6.1%} ({len(hi)}) vs low {st.mean(lo) - 1:+6.1%} ({len(lo)})")
        same = len(signs) == 2 and signs[0] == signs[1]
        if same:
            consistent.append((f, cut, signs[0]))
        print(f"   {f:>22} (median {cut:.3g}): " + "; ".join(cells) + ("   <- same way both halves" if same else ""))

    print("\ncrashed vs pumped, average feature values")
    crashed = [r for r in rows if r["ret"] < 0.5]
    pumped = [r for r in rows if r["ret"] >= 1.5]
    for f in feats:
        a = [r[f] for r in crashed if f in r]
        b = [r[f] for r in pumped if f in r]
        if len(a) >= 5 and len(b) >= 5:
            print(f"   {f:>22}: crashed {st.median(a):.3g} (median of {len(a)}), pumped {st.median(b):.3g} ({len(b)})")

    print("\nsizing test: on the 1st half, pick the feature whose better half beat its worse half by the most; bet 1.5x "
          "there and 0.5x on the other half; apply to the 2nd half")
    first, second = halves[0][1], halves[1][1]
    best = None
    for f in feats:
        h = [r for r in first if f in r]
        if len(h) < 20:
            continue
        cut = st.median(r[f] for r in h)
        hi = [r["ret"] for r in h if r[f] > cut]
        lo = [r["ret"] for r in h if r[f] <= cut]
        if len(hi) >= 5 and len(lo) >= 5:
            gap = abs(st.mean(hi) - st.mean(lo))
            if best is None or gap > best[0]:
                best = (gap, f, cut, st.mean(hi) > st.mean(lo))
    if best:
        _, f, cut, high_better = best
        test = [r for r in second if f in r]
        flat = [r["ret"] - 1 for r in test]
        sized = [((1.5 if (r[f] > cut) == high_better else 0.5) * (r["ret"] - 1)) for r in test]
        print(f"   picked on the 1st half: {f} ({'high' if high_better else 'low'} is better, cut {cut:.3g})")
        print(f"   2nd half, {len(test)} coins: flat size {st.mean(flat):+.1%} a coin, tilted {st.mean(sized):+.1%} a coin "
              f"(same total stake); worst coin flat {min(flat):+.0%}, tilted {min(sized):+.0%}")


if __name__ == "__main__":
    main()
