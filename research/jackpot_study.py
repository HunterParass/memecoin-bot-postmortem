"""Which graduated coins become jackpots in their first 5 minutes on PumpSwap? (Ideas #188, #197)

BOOST's profit comes from rare coins that are 2.5x+ their graduation price 300 s after graduating (a 3x
trade for a buyer at ~85%); without them every entry rule loses a few % a trade. The bot's own trades are
too few to learn what those coins look like (2-3 per period), but every graduated coin can be scored the
same way whether or not a rule bought it. For every graduated coin in the three periods (H1/H2 called
coins, F every new coin), with its price 300 s after graduation as a multiple of the graduation price:

  hour         hour of graduation (UTC)
  age          seconds from creation to graduation (H1/H2 from pump.fun, F from the first candle)
  linger       seconds between the first minute at 85%+ and graduation
  socials      how many of twitter / website / telegram the coin lists (H1/H2 only)
  busy         other graduations in the same period within the hour before (F only: every coin)

Each is bucketed and compared per period: jackpots (2.5x+) per 100 graduations, the share 1.5x+, the
median multiple, and what a buyer at 87% would have averaged. A pattern only counts if it holds in every
period that has the feature.

  python research/jackpot_study.py --forward data/fwd --calls data/call_candles --grad data/calls_all/grad \\
      --sol-prices sol_daily.json [--mayhem mayhem.json] [--climbs data/climb_trades]
"""

from __future__ import annotations

import argparse
import bisect
import json
import statistics
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from first_sight_study import REACT  # noqa: E402
from realtime_entry_study import GP, candle_price, coins_touching_85, net  # noqa: E402

T, H = 0, 2
JACKPOT = 2.5
FILL = 0.87
PERIODS = ("H1", "H2", "F")

BUCKETS = {
    "hour": [(0, 6, "00-06 UTC"), (6, 12, "06-12 UTC"), (12, 18, "12-18 UTC"), (18, 24, "18-24 UTC")],
    "age": [(0, 60, "under 1 min"), (60, 300, "1-5 min"), (300, 1800, "5-30 min"), (1800, 7200, "30 min-2 h"),
            (7200, 1e12, "2 h+")],
    "linger": [(0, 60, "under 1 min"), (60, 300, "1-5 min"), (300, 1800, "5-30 min"), (1800, 1e12, "30 min+")],
    "socials": [(0, 1, "none"), (1, 2, "one"), (2, 4, "two or three")],
    "busy": [(0, 3, "0-2 others"), (3, 8, "3-7 others"), (8, 1e9, "8+ others")],
}


def first_85_trade(climbs: str | None, mint: str, g: float) -> float | None:
    """Time of the first curve trade at 85%+ in the downloaded climb, if there is one."""
    f = Path(climbs) / f"{mint}.json" if climbs else None
    if not f or not f.exists():
        return None
    for x in sorted(json.loads(f.read_text())["trades"], key=lambda x: x[0]):
        if x[4] > 0 and x[0] < g and x[3] / x[4] / GP >= 0.85:
            return x[0]
    return float("inf")   # downloaded, but no curve trade at 85%+ before graduation


def collect(args) -> list[dict]:
    may = json.loads(Path(args.mayhem).read_text()) if args.mayhem else {}
    meta = {}
    if args.grad:
        for f in Path(args.grad).glob("*.json"):
            d = json.loads(f.read_text())
            meta[d["base_mint"]] = d
    rows = []
    collect.dropped = defaultdict(int)
    for period, mint, cs, g, _ in coins_touching_85(args, may):
        if g is None:
            continue
        mult = candle_price(cs, g + 300)
        if mult is None:
            collect.dropped["no price 300 s after graduation"] += 1
            continue
        opened = candle_price(cs, g + 1)
        if opened is None or not 0.5 <= opened <= 2.0:
            collect.dropped["pool opened far from the graduation price (created and graduated at once)"] += 1
            continue
        t_first = first_85_trade(args.climbs, mint, g)
        if t_first is not None and t_first > g - (REACT + 15):
            collect.dropped["at 85%+ for under 22 s before graduating (no bot could buy it)"] += 1
            continue
        if t_first is None and not any(x[H] >= 0.85 and x[T] + 60 <= g for x in cs):
            collect.dropped["no full minute at 85%+ before graduating and no downloaded trades"] += 1
            continue
        row = {"period": period, "mint": mint, "g": g, "mult": mult, "hour": datetime.fromtimestamp(g, timezone.utc).hour}
        t85 = next((x[T] for x in cs if x[H] >= 0.85 and x[T] < g), None)
        if t85 is not None and t85 > cs[0][T]:
            row["linger"] = g - t85
        m = meta.get(mint)
        if period == "F" and cs:
            row["age"] = g - cs[0][T]
        elif m and m.get("curve_seconds") is not None:
            row["age"] = float(m["curve_seconds"])
        if m:
            row["socials"] = sum(bool(m.get(k)) for k in ("twitter", "website", "telegram"))
        rows.append(row)
    times = sorted(r["g"] for r in rows if r["period"] == "F")
    for r in rows:
        if r["period"] == "F":
            r["busy"] = bisect.bisect_left(times, r["g"]) - bisect.bisect_left(times, r["g"] - 3600)
    return rows


def describe(sel: list[dict]) -> str:
    if not sel:
        return "      -      "
    n = len(sel)
    jp = sum(r["mult"] >= JACKPOT for r in sel) / n * 100
    up = sum(r["mult"] >= 1.5 for r in sel) / n * 100
    med = statistics.median(r["mult"] for r in sel)
    avg = sum(net(FILL, r["mult"], True) for r in sel) / n
    return f"{n:4d} jp {jp:4.1f} 1.5x+ {up:3.0f}% med {med:4.2f} buy {avg:+5.0f}%"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--forward", required=True)
    ap.add_argument("--calls")
    ap.add_argument("--grad")
    ap.add_argument("--sol-prices")
    ap.add_argument("--mayhem")
    ap.add_argument("--climbs", help="climb trades (research/fast_grads_download.py): drops coins no bot could buy")
    ap.add_argument("--dump")
    args = ap.parse_args()
    rows = collect(args)
    if args.dump:
        Path(args.dump).write_text("\n".join(json.dumps(r) for r in rows))
    print(f"{len(rows)} graduated coins a bot could buy, with a price 300 s after graduation: " + ", ".join(
        f"{p} {sum(r['period'] == p for r in rows)}" for p in PERIODS) + "; left out: " + ", ".join(
        f"{n} {why}" for why, n in sorted(collect.dropped.items(), key=lambda x: -x[1])))
    print(f"per bucket and period: coins, jackpots ({JACKPOT}x+) per 100, share 1.5x+, median multiple, "
          f"a buyer at {FILL:.0%}'s average")
    print("  all" + " " * 17 + " | ".join(f"{p} {describe([r for r in rows if r['period'] == p])}" for p in PERIODS))
    for key, buckets in BUCKETS.items():
        print(f"== {key}")
        for lo, hi, label in buckets:
            cells = [f"{p} {describe([r for r in rows if r['period'] == p and key in r and lo <= r[key] < hi])}"
                     for p in PERIODS]
            print(f"  {label:18} " + " | ".join(cells))
    big = sorted((r for r in rows if r["mult"] >= JACKPOT), key=lambda r: -r["mult"])
    print(f"== the {len(big)} jackpots (biggest 25)")
    for r in big[:25]:
        print(f"  {r['period']} {r['mint'][:8]} {r['mult']:5.1f}x  hour {r['hour']:2d}  age "
              f"{r.get('age', float('nan')):7.0f} s  linger {r.get('linger', float('nan')):6.0f} s  socials {r.get('socials', '-')}")


if __name__ == "__main__":
    main()
