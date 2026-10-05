"""The BOOST cliff: when does the price collapse after graduation, and is our 300 s sale before it? (Oct 5)

Found in research/market_map_study.py: graduated BOOST coins don't fade, they fall off a cliff. pump.fun's buyback
agent buys every ~12 s after graduation; seconds after its last buy, one wallet dumps tens of SOL and a couple
hundred more sell in the same 2 seconds (BULLISH, Oct 5: 1.01x to 0.05x the graduation price between 351 and
352 s). Our bot sells 300 s after graduation, or as soon as pump.fun says the buyback is COMPLETED.

With pump.fun's 1-second candles from 90 s before graduation to 900 s after, for every SOL-paired coin with the
buyback (and the Mayhem coins for comparison):

  1. the cliff: the first second the price is under 0.3x the graduation price after having been 0.6x+ since
     graduation; its distribution, and the share of coins whose cliff came before 300 s (our sale lands after
     it), within 300-310 s (a race), or later
  2. our rule's coins (at 85%+ for 22 s+ before graduating): their trade at 300 s with and without the coins that
     fell before it, and what selling at 240 / 270 / 285 s would have done for those
  3. the price just before the cliff (how high the coins were when the farmers sold)

  python research/boost_cliff_study.py --list data/sandwich/list.jsonl --out data/cliff
"""

from __future__ import annotations

import argparse
import asyncio
import bisect
import json
import statistics as st
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from memebot.data.pumpfun import PumpSwapApi  # noqa: E402

SOL_MINT = "11111111111111111111111111111111"
BEFORE_S, AFTER_S = 90.0, 900.0
CLIFF, HELD = 0.3, 0.6
LOOK_S, FILL_S = 15.0, 7.0


async def download(coins: list[dict], out: Path, rate: float) -> None:
    api = PumpSwapApi(rate_per_s=rate)
    api.max_retry_wait_s, api.max_retries = 90.0, 8
    now = time.time()
    try:
        for c in coins:
            f = out / f"{c['mint']}.json"
            if f.exists() or (c.get("quote_mint") or SOL_MINT) != SOL_MINT:
                continue
            try:
                g = await api.graduated_at(c["mint"])
                if g is None or g > now - AFTER_S - 60:
                    continue
                # the newest `limit` candles before beforeTs come back (createdTs doesn't page): page backwards
                seen, before = {}, int(g + AFTER_S)
                for _ in range(4):
                    page = await api.get(f"/v2/coins/{c['mint']}/candles", params={
                        "interval": "1s", "currency": "SOL", "limit": 1000, "createdTs": int((g - BEFORE_S) * 1000),
                        "beforeTs": before})
                    page = [[int(x["timestamp"]) / 1000, float(x["low"]), float(x["close"])] for x in page or []]
                    seen.update((r[0], r) for r in page)
                    if len(page) < 1000 or min(r[0] for r in page) <= g - BEFORE_S:
                        break
                    before = int(min(r[0] for r in page))
                rows = list(seen.values())
            except Exception as exc:
                print(f"{c['mint'][:8]}: {exc}", flush=True)
                continue
            f.write_text(json.dumps({**c, "g": g, "candles": sorted(rows)}))
    finally:
        await api.close()


def analyse(out: Path) -> None:
    rows, after = [], {"climbed": [], "one-buy launch": []}
    for f in out.glob("*.json"):
        d = json.loads(f.read_text())
        d["candles"] = sorted({c[0]: c for c in d["candles"]}.values())  # early downloads repeated a page
        cs, g = d["candles"], d["g"]
        curve = [c for c in cs if c[0] < g]
        if curve and d.get("boost_mode") != "NONE":
            # 4. buying after graduation instead of before (DEEP_RESEARCH #13, now second by second): the first
            # trade's close at or after +N s, sold at the price at 300 s
            gp0, ts0, cl0 = curve[-1][2], [c[0] for c in cs], [c[2] for c in cs]

            def at0(t):
                i = bisect.bisect_right(ts0, t) - 1
                return cl0[i] if i >= 0 else None
            sale = at0(g + 300)
            kind = "one-buy launch" if g - d["created_ms"] / 1000 < 60 else "climbed"
            if sale:
                after[kind].append({n: sale / at0(g + n) for n in (2, 5, 15, 30, 60, 120) if at0(g + n)}
                                   | {"g0": sale / gp0, "g": g})
        if not curve or g - d["created_ms"] / 1000 < 60:
            continue                                    # no climb (a one-buy launch): our rule can't buy these
        gp = curve[-1][2]
        ts = [c[0] for c in cs]
        close = [c[2] for c in cs]

        def at(t):
            i = bisect.bisect_right(ts, t) - 1
            return close[i] if i >= 0 else None

        cliff = None
        for t, low, c in cs:
            if t < g:
                continue
            if c / gp < CLIFF:
                cliff = t - g
                break
            if low / gp < HELD and c / gp < HELD:
                break                                   # faded below 0.6x first: no clean cliff
        pre = [(t, c) for t, _, c in curve if g - 90 <= t]
        t85 = next((t for t, c in pre if c >= 0.85 * gp), None)
        entry = None
        if t85 is not None and g - t85 >= LOOK_S + FILL_S:
            fill = at(t85 + LOOK_S + FILL_S)
            entry = fill / gp if fill else None
        rows.append({"mayhem": d.get("boost_mode") == "NONE", "cliff": cliff, "entry": entry,
                     "m": {s: (at(g + s) or 0) / gp for s in (240, 270, 285, 300, 310, 330, 360, 420, 600, 900)},
                     "before": (at(g + cliff - 1) or 0) / gp if cliff is not None else None})
    print("\n== buying AFTER graduation, selling at 300 s (coins with the buyback; ratio sale / buy, before costs; "
          "a round trip on PumpSwap costs ~3.5%)")
    for kind, xs in after.items():
        if len(xs) < 10:
            continue
        cells = []
        for n in ("g0", 2, 5, 15, 30, 60, 120):
            v = [x[n] for x in xs if n in x]
            lab = "at the graduation price" if n == "g0" else f"+{n} s"
            cells.append(f"{lab}: avg {st.mean(v) - 1:+.1%}, median {st.median(v) - 1:+.1%}")
        print(f"   {kind} ({len(xs)}): " + "; ".join(cells))
        mid = st.median(x["g"] for x in xs)
        for half, sel in (("earlier half", [x for x in xs if x["g"] < mid]), ("later half", [x for x in xs if x["g"] >= mid])):
            v = sorted(x[5] for x in sel if 5 in x)
            if len(v) >= 10:
                net = [x * (1 - 0.035) - 1 for x in v]
                trim = net[:max(1, int(len(net) * 0.98))]
                print(f"      +5 s, {half} ({len(v)}): {st.mean(net):+.1%} a trade after costs, median {st.median(net):+.1%}, "
                      f"without the best 2% {st.mean(trim):+.1%}")
    for name, sel in (("with the buyback", [r for r in rows if not r["mayhem"]]),
                      ("Mayhem (no buyback)", [r for r in rows if r["mayhem"]])):
        if not sel:
            continue
        cl = sorted(r["cliff"] for r in sel if r["cliff"] is not None)
        print(f"\n== {name}: {len(sel)} coins with a climb; {len(cl)} fell off a cliff (under {CLIFF}x after holding "
              f"{HELD}x+) within {AFTER_S:.0f} s, the rest faded or held")
        if cl:
            q = lambda p: cl[min(len(cl) - 1, int(p * len(cl)))]  # noqa: E731
            print(f"   cliff second after graduation: 10% {q(0.1):.0f}, 25% {q(0.25):.0f}, median {q(0.5):.0f}, "
                  f"75% {q(0.75):.0f}, 90% {q(0.9):.0f}")
            n = len(sel)
            print("   " + ", ".join(f"{lab} {sum(a <= c < b for c in cl) / n:.1%}" for lab, a, b in (
                ("before 240 s", 0, 240), ("240-300 s", 240, 300), ("300-310 s (a race with our sale)", 300, 310),
                ("310-420 s", 310, 420), ("420-900 s", 420, 901))) + " of all coins")
            befores = [r["before"] for r in sel if r["before"]]
            print(f"   the price 1 s before the cliff: median {st.median(befores):.2f}x the graduation price")
        print("   median price, x graduation: " + ", ".join(
            f"{s} s {st.median(r['m'][s] for r in sel):.2f}" for s in (240, 300, 360, 420, 600, 900)))
        buy = [r for r in sel if r["entry"]]
        if len(buy) >= 10:
            print(f"   our rule's coins: {len(buy)}; cliff before 300 s on {sum(1 for r in buy if r['cliff'] is not None and r['cliff'] < 300)}")
            for s in (240, 270, 285, 300, 330, 360):
                xs = [r["m"][s] / r["entry"] for r in buy]
                print(f"      sell at {s} s: avg {st.mean(xs) - 1:+.1%} gross, median {st.median(xs) - 1:+.1%}, "
                      f"under 0.3x {sum(x < 0.3 for x in xs) / len(xs):.0%}")


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--list", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--rate", type=float, default=2.0)
    ap.add_argument("--analyse", action="store_true")
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    if not args.analyse:
        coins = [json.loads(x) for x in Path(args.list).read_text().splitlines()]
        await download(coins, out, args.rate)
    analyse(out)


if __name__ == "__main__":
    asyncio.run(main())
