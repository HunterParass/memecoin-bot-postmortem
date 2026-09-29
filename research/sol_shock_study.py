"""Do BOOST trades go worse right after SOL drops? (Ideas #127)

Memecoins are priced in SOL, and a falling SOL drags the whole market, so "stand aside for an hour after SOL
falls 3-5%" sounds safe. Day-level SOL trends predicted nothing; this checks hourly shocks. Every buyable
coin is replayed under the bot's rule (research/first_sight_study.py: first sight of 85%, sell 300 s after
graduation), and split by how SOL moved over the hours before its 85% crossing (hourly SOL/USDC candles from
GeckoTerminal, cached to --sol-hourly). A pause only counts if the coins it would skip did worse in every
period.

  python research/sol_shock_study.py --forward data/fwd --climbs data/climb_trades --calls data/call_candles \\
      --grad data/calls_all/grad --sol-prices sol_daily.json --sol-hourly sol_hourly.json [--mayhem mayhem.json]
"""

from __future__ import annotations

import argparse
import bisect
import json
import sys
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from first_sight_study import REACT, replay  # noqa: E402

SOL_USDC_POOL = "58oQChx4yWmvKdwLLZzBi4ChoCc2fqCUWBkwMihLYQo2"   # Raydium SOL/USDC, the deepest pool
URL = "https://api.geckoterminal.com/api/v2/networks/solana/pools/{pool}/ohlcv/hour?limit=1000&before_timestamp={ts}"


def fetch_hourly(start: float, end: float) -> dict[int, float]:
    """Hourly closes {hour start: SOL price} from `start` to `end` (1,000 hours a request, newest first)."""
    closes: dict[int, float] = {}
    before = int(end) + 3600
    while before > start:
        req = urllib.request.Request(URL.format(pool=SOL_USDC_POOL, ts=before), headers={"accept": "application/json"})
        with urllib.request.urlopen(req, timeout=30) as r:
            rows = json.load(r)["data"]["attributes"]["ohlcv_list"]
        if not rows:
            break
        for t, _o, _h, _l, c, _v in rows:
            closes[int(t)] = float(c)
        before = min(int(x[0]) for x in rows)
        time.sleep(2.5)   # the free API allows ~30 requests a minute
    return closes


def load_hourly(path: str, start: float, end: float) -> dict[int, float]:
    p = Path(path)
    if p.exists():
        closes = {int(k): v for k, v in json.loads(p.read_text()).items()}
        if closes and min(closes) <= start and max(closes) >= end - 7200:
            return closes
    closes = fetch_hourly(start, end)
    p.write_text(json.dumps(closes))
    return closes


def change(closes: dict[int, float], hours: list[int], t: float, span_h: int) -> float | None:
    """SOL's move (%) over the `span_h` completed hours before `t`."""
    i = bisect.bisect_right(hours, t - 3600) - 1   # the last hour that had closed by t
    if i < span_h:
        return None
    return (closes[hours[i]] / closes[hours[i - span_h]] - 1) * 100


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--forward", required=True)
    ap.add_argument("--climbs", required=True)
    ap.add_argument("--calls")
    ap.add_argument("--grad")
    ap.add_argument("--sol-prices")
    ap.add_argument("--sol-hourly", required=True, help="cache file for the hourly SOL candles")
    ap.add_argument("--mayhem")
    ap.add_argument("--react", type=float, default=REACT)
    args = ap.parse_args()
    rows, weight = replay(args)
    times = [r[4] for r in rows]
    closes = load_hourly(args.sol_hourly, min(times) - 86400, max(times))
    hours = sorted(closes)
    print(f"{len(rows)} replayed coins, {len(hours)} hourly SOL candles")

    def avg(sel):
        w = [weight[(r[0], r[1])] for r in sel]
        return sum(r[2] * x for r, x in zip(sel, w)) / sum(w) if sel else float("nan")

    for span in (1, 4):
        for cut in (-1.0, -2.0, -3.0, -5.0):
            line = []
            for p in ("H1", "H2", "F"):
                sel = [(r, c) for r in rows if r[0] == p and (c := change(closes, hours, r[4], span)) is not None]
                hit = [r for r, c in sel if c <= cut]
                rest = [r for r, c in sel if c > cut]
                line.append(f"{p} {len(hit):3d} after a drop: {avg(hit):+6.1f}% vs {avg(rest):+6.1f}% "
                            f"(pause -> {avg(rest) if rest else float('nan'):+.1f}% on {len(rest)})")
            print(f"SOL {cut:+.0f}% or worse over {span} h:  " + " | ".join(line))
    print("A pause helps only if the 'after a drop' coins are worse in all three periods, on more than a handful.")


if __name__ == "__main__":
    main()
