"""Who else does our trade, and who actually profits? (Oct 6)

DRAFT: download part only; the analysis is added below once the tapes are in.

  python research/wallet_roles_study.py --cliff data/cliff_oct6 --out data/wallets --n 80 --rate 0.4
  python research/wallet_roles_study.py --cliff data/cliff_oct6 --out data/wallets --analyse
"""

from __future__ import annotations

import argparse
import asyncio
import bisect
import json
import sys
import time
from dataclasses import asdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from memebot.data.pumpfun import PumpSwapApi  # noqa: E402
from memebot.utils.http import ApiError  # noqa: E402

LOOK_S, FILL_S = 15.0, 7.0
# the tape: every trade from 120 s before graduation to 450 s after, fetched in three pieces (the API pages
# backwards from the end, so a cut-off piece loses its start, not the whole pre-graduation window)
SEGMENTS = ((-120.0, 1.0, 15), (0.0, 201.0, 45), (200.0, 450.0, 45))      # (from, to, page cap)


def rule_coins(folder: Path) -> list[dict]:
    """Our rule's graduated coins, as research/holdout_check.py picks them, with their mint and fill."""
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
        out.append({"mint": d["mint"], "symbol": d.get("symbol", ""), "g": g, "gp": gp, "t85": t85,
                    "fill_t": t85 + LOOK_S + FILL_S, "entry": e, "sale": at(g + 300) / e,
                    "candles": [[c[0], c[2]] for c in cs]})
    return sorted(out, key=lambda r: r["g"])


async def fetch(api: PumpSwapApi, mint: str, since: float, before: float, pages: int):
    """research/sandwich_study.py's 429-safe wrapper: a 429 that outlasts the client's own retries waits 61 s."""
    for attempt in range(8):
        try:
            return await api.trades_detail(mint, since, before, pages)
        except ApiError as exc:
            if exc.status != 429 or attempt == 7:
                raise
            await asyncio.sleep(61)
    return [], False


async def download(coins: list[dict], out: Path, rate: float) -> None:
    api = PumpSwapApi(rate_per_s=rate)
    api.max_retry_wait_s, api.max_retries = 90.0, 8     # honour Retry-After up to 90 s
    n = 0
    try:
        for c in coins:
            f = out / f"{c['mint']}.json"
            if f.exists():
                continue
            g, seen, parts = c["g"], {}, []
            t0 = time.time()
            try:
                for a, b, pages in SEGMENTS:
                    trades, complete = await fetch(api, c["mint"], g + a, g + b, pages)
                    for t in trades:
                        seen[(t.slot, t.idx, t.tx)] = asdict(t)
                    parts.append({"from": a, "to": b, "complete": complete, "n": len(trades),
                                  "first": min((t.ts - g for t in trades), default=None)})
            except Exception as exc:
                print(f"{c['mint'][:8]}: {exc}", flush=True)
                continue
            trades = sorted(seen.values(), key=lambda t: (t["slot"], t["idx"]))
            f.write_text(json.dumps({"mint": c["mint"], "symbol": c["symbol"], "g": g,
                                     "complete": all(p["complete"] for p in parts), "parts": parts,
                                     "trades": trades}))
            n += 1
            print(f"{n}: {c['symbol'][:12]:>12} {len(trades):5d} trades, "
                  f"{'complete' if all(p['complete'] for p in parts) else 'CUT: ' + str(parts)} "
                  f"({time.time() - t0:.0f} s)", flush=True)
    finally:
        await api.close()


def pick(coins: list[dict], n: int) -> list[dict]:
    """`n` coins spread evenly over the day (so a time split has both halves)."""
    if len(coins) <= n:
        return coins
    return [coins[round(i * (len(coins) - 1) / (n - 1))] for i in range(n)]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cliff", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--n", type=int, default=80)
    ap.add_argument("--rate", type=float, default=0.4)
    ap.add_argument("--analyse", action="store_true")
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    coins = rule_coins(Path(args.cliff))
    if not args.analyse:
        todo = pick(coins, args.n)
        print(f"{len(coins)} rule coins; fetching {len(todo)}", flush=True)
        asyncio.run(download(todo, out, min(args.rate, 0.4)))


if __name__ == "__main__":
    main()
