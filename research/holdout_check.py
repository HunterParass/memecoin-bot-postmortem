"""Out-of-sample check of Oct 5's two leads on a later day of graduations (Oct 6, Ideas #247, #249).

Both leads were found on Oct 4-5's coins, after trying several versions, so they flatter themselves. pump.fun's
list only reaches back about a day, so the next day's graduations are fresh data neither rule has seen. The rules
are fixed here exactly as found, nothing is tuned:

  #249 let winners run: a coin at 2x+ our buy at the 300 s sale is held, and sold once it is 20% below its peak
       since then, filled 3 s later (memebot.strategy.boost.runner_exit), or at 900 s after graduation
  #247 entry level: buys under 90% of the graduation price vs at 90%+ (Oct 4-5: +42.7% vs +22.9% a trade)

Our rule's coins, from research/boost_cliff_study.py's 1-second prices (before costs).

  python research/holdout_check.py --cliff data/cliff_oct6
"""

from __future__ import annotations

import argparse
import bisect
import json
import statistics as st
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from memebot.strategy.boost import runner_exit  # noqa: E402

LOOK_S, FILL_S = 15.0, 7.0


def rule_coins(folder: Path) -> list[dict]:
    out = []
    for f in folder.glob("*.json"):
        if f.name == "list.jsonl":
            continue
        d = json.loads(f.read_text())
        cs = sorted({c[0]: c for c in d.get("candles") or []}.values())
        g = d.get("g")
        if not cs or not g or d.get("boost_mode") == "NONE" or g - d["created_ms"] / 1000 < 60:
            continue
        curve = [c for c in cs if c[0] < g]
        if not curve:
            continue
        gp = curve[-1][2]
        ts = [c[0] for c in cs]

        def at(t):
            i = bisect.bisect_right(ts, t) - 1
            return cs[i][2] if i >= 0 else None
        t85 = next((t for t, _, c in curve if t >= g - 90 and c >= 0.85 * gp), None)
        if t85 is None or g - t85 < LOOK_S + FILL_S:
            continue
        e = at(t85 + LOOK_S + FILL_S)
        if not e or not at(g + 300):
            continue
        res = runner_exit([[c[0], c[2]] for c in cs], g, e)
        out.append({"g": g, "sale": at(g + 300) / e, "run": res[1] if res and res[1] is not None else None,
                    "level": e / gp})
    return sorted(out, key=lambda r: r["g"])


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cliff", required=True)
    args = ap.parse_args()
    rows = rule_coins(Path(args.cliff))
    if not rows:
        print("no rule coins")
        return
    mid = len(rows) // 2
    print(f"{len(rows)} of our rule's coins (graduates); sale at 300 s: average {st.mean(r['sale'] for r in rows):.2f}x, "
          f"median {st.median(r['sale'] for r in rows):.2f}x")
    print("\n#249 let winners run (2x+ at the sale, 20% trailing, filled 3 s late), points a trade over all coins:")
    for name, h in (("1st half", rows[:mid]), ("2nd half", rows[mid:]), ("whole day", rows)):
        held = [r for r in h if r["run"] is not None]
        gain = sum((r["run"] - r["sale"]) * 100 for r in held) / len(h)
        better = sum(r["run"] > r["sale"] for r in held)
        print(f"   {name}: {gain:+.1f} points ({len(held)} held, {better} ended higher than the 300 s sale)"
              + (f"; held coins {st.mean(r['sale'] for r in held):.2f}x at 300 s -> {st.mean(r['run'] for r in held):.2f}x"
                 if held else ""))
    print("\n#247 entry level (under 90% of the graduation price vs 90%+), average trade:")
    for name, h in (("1st half", rows[:mid]), ("2nd half", rows[mid:]), ("whole day", rows)):
        lo = [r["sale"] for r in h if r["level"] < 0.90]
        hi = [r["sale"] for r in h if r["level"] >= 0.90]
        if lo and hi:
            print(f"   {name}: under 90% {st.mean(lo) - 1:+.1%} ({len(lo)}), 90%+ {st.mean(hi) - 1:+.1%} ({len(hi)}); "
                  f"medians {st.median(lo) - 1:+.1%} vs {st.median(hi) - 1:+.1%}")


if __name__ == "__main__":
    main()
