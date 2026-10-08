"""Does the small-buy skip (Ideas #203) still pick worse coins in October? Graduates only.

The Oct 6-8 live watches (research/nongrad_study.py, research/ROUND3.md 20) found the opposite of Jul-Sep: the skip
dropped 13 of 54 buys and all 13 graduated, +47% a trade against +0.7% for the 41 it kept. The watches are small, so
this checks the half of that we can check on more coins: the October graduates the bot's full rule buys
(research/longwin_study.py V4, 1-second candles, three sets) split by the climb the bot reads before buying (its
curve trades from the last trade under 75% to the first at 85%+, up to its first sight at 85%;
memebot.strategy.boost.climb_features). The graduation share can't be checked here (these sets hold graduates
only), so this answers: among coins that graduate, do small-buy climbs make less after graduation?

Fixed before the download: the cut is the bot's 0.3 SOL; the test is the difference of the two groups' mean
sale / buy at g+300, with a bootstrap 90% interval (coins resampled), plus medians and means without each group's
best coin; 0.2 and 0.5 are shown as a check, not chosen from.

Result (Oct 8 evening; 272 coins, 256 climbs readable): small-buy climbs 90 coins, +20.8% a trade (median +14.7%),
the rest 166 coins, +5.8% (median -9.2%): small minus rest +14.9% [bootstrap 90% +0.7%, +28.4%]. Every cut agrees
(0.2: +17.7%, 0.5: +25.1%), two of three sets agree and the third ties. With the skip on the October graduates
made +8.6% a trade (182 buys), without it +12.6% (272). In October the skip drops the better coins.

  python research/skip_oct_study.py download      # ~1-3 pump.fun requests a coin, cached in data/skip_oct/
  python research/skip_oct_study.py analyse
"""

from __future__ import annotations

import argparse
import asyncio
import json
import random
import statistics as st
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import longwin_study as lw  # noqa: E402
from memebot.data.pumpfun import PumpSwapApi  # noqa: E402
from memebot.strategy.boost import climb_features  # noqa: E402

OUT = Path("data/skip_oct")
CUT, CHECKS = 0.3, (0.2, 0.5)
BOOT, SEED = 5000, 1


def bought() -> list[tuple[lw.Coin, dict]]:
    """The October graduates the bot's full rule (V4) buys, with its replay result."""
    _, old = lw.selection(list(lw.SETS))
    coins = lw.load(Path("data/longwin"), old)
    out = []
    for c in coins:
        r = lw.run(c, den="nominal")
        if r["trade"]:
            out.append((c, r))
    return out


async def download(rate: float) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    sw = PumpSwapApi(rate_per_s=rate)
    sw.max_retry_wait_s, sw.max_retries = 90.0, 6
    todo = [(c, r) for c, r in bought() if not (OUT / f"{c.mint}.json").exists()]
    print(f"{len(todo)} coins to fetch", flush=True)
    try:
        for i, (c, r) in enumerate(todo, 1):
            first = r["first_t"] + 1.0
            try:
                trades, complete = await sw.trades_before(c.mint, first, 1)
                feats = climb_features(trades)
                if not feats.get("climb_seen") and not complete:
                    trades, complete = await sw.trades_before(c.mint, first, 3)
                    feats = climb_features(trades)
            except Exception as exc:          # a refused coin is retried on the next run
                print(f"{c.mint}: {exc}", flush=True)
                continue
            (OUT / f"{c.mint}.json").write_text(json.dumps({"mint": c.mint, "first_t": r["first_t"],
                                                            "complete": complete, "climb": feats}))
            if i % 25 == 0:
                print(f"{i}/{len(todo)}", flush=True)
    finally:
        await sw.close()


def describe(name: str, xs: list[float]) -> str:
    if not xs:
        return f"   {name}: none"
    best = st.mean(sorted(xs)[:-1]) if len(xs) > 1 else float("nan")
    return (f"   {name}: {len(xs)} coins, mean {st.mean(xs):+.1%}, median {st.median(xs):+.1%}, without the best one "
            f"{best:+.1%}")


def diff_ci(a: list[float], b: list[float], rng: random.Random) -> tuple[float, float, float]:
    ds = sorted(st.mean(rng.choices(a, k=len(a))) - st.mean(rng.choices(b, k=len(b))) for _ in range(BOOT))
    return st.mean(a) - st.mean(b), ds[int(0.05 * BOOT)], ds[int(0.95 * BOOT)]


def analyse() -> None:
    rows = []
    for c, r in bought():
        f = OUT / f"{c.mint}.json"
        climb = json.loads(f.read_text())["climb"] if f.exists() else None
        avg = climb.get("climb_avg_buy") if climb and climb.get("climb_seen") else None
        rows.append({"set": c.set, "ret": r["ret"] - 1, "avg": avg, "fetched": climb is not None})
    print(f"== October graduates the bot's rule buys (V4): {len(rows)}; climbs read {sum(r['avg'] is not None for r in rows)}"
          f", not readable {sum(r['fetched'] and r['avg'] is None for r in rows)}, not fetched "
          f"{sum(not r['fetched'] for r in rows)}")
    rng = random.Random(SEED)
    for cut in (CUT, *CHECKS):
        small = [r["ret"] for r in rows if r["avg"] is not None and r["avg"] < cut]
        rest = [r["ret"] for r in rows if r["avg"] is not None and r["avg"] >= cut]
        print(f"\n== cut {cut} SOL a buy" + ("  (the bot's)" if cut == CUT else "  (check)"))
        print(describe("small-buy climbs (skipped)", small))
        print(describe("the rest (bought)", rest))
        if len(small) >= 2 and len(rest) >= 2:
            d, lo, hi = diff_ci(small, rest, rng)
            print(f"   small minus rest: {d:+.1%} a trade [bootstrap 90% {lo:+.1%}, {hi:+.1%}]")
        if cut == CUT:
            for s in sorted({r["set"] for r in rows}):
                a = [r["ret"] for r in rows if r["set"] == s and r["avg"] is not None and r["avg"] < cut]
                b = [r["ret"] for r in rows if r["set"] == s and r["avg"] is not None and r["avg"] >= cut]
                if a and b:
                    print(f"   {s}: small {len(a)} mean {st.mean(a):+.1%} median {st.median(a):+.1%} | rest {len(b)} "
                          f"mean {st.mean(b):+.1%} median {st.median(b):+.1%}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=("download", "analyse"))
    ap.add_argument("--rate", type=float, default=0.4)
    args = ap.parse_args()
    if args.cmd == "download":
        asyncio.run(download(args.rate))
    else:
        analyse()


if __name__ == "__main__":
    main()
