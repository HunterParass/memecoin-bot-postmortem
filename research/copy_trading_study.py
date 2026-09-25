"""Does copying "smart" pump.fun wallets make money after delay and costs? A walk-forward test.

1. Download: for each token in a calls file (graduated or not, so wallets' losing buys count too),
   every trade in its first `--hours` hours (wallet, side, SOL, tokens, price) from pump.fun's API.
2. Score wallets on the earlier tokens (the "formation" period): tokens traded, profit, win rate.
   Wallets that buy within seconds of launch in most of their tokens are insiders or same-block
   snipers that a home bot can't copy, so they are left out.
3. Copy the best wallets on the later tokens: buy `delay` seconds after their first buy, sell
   `delay` seconds after their first sell (or at the end of the window), pay pump.fun's fees, network
   fees and slippage. Compare with copying random wallets and with the wallets' own results.

  python research/copy_trading_study.py --calls calls.jsonl --out data/copy --n 3000

These are undocumented pump.fun endpoints; they may change or rate-limit.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import random
import statistics
import time
from collections import defaultdict
from datetime import datetime
from pathlib import Path

import httpx

TRADES_URL = "https://swap-api.pump.fun/v2/coins/{mint}/trades?limit=100&cursor={cursor}"
CANDLES_URL = ("https://swap-api.pump.fun/v2/coins/{mint}/candles?interval=1m&currency=USD&limit=1000"
               "&createdTs={created_ms}&beforeTs={before_s}")
HEADERS = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}
MAX_PAGES = 150          # 15,000 trades per token; busier tokens are marked truncated
SNIPE_S = 5.0            # a first buy this soon after launch can't be copied from home
# per side, % of trade: pump.fun fee on the curve / small PumpSwap coins (~1.25%), slippage (~1%);
# plus two network fees of ~0.0005 SOL on a 0.07 SOL trade
FEE_PCT_SIDE, SLIP_PCT_SIDE, SIZE_SOL, TX_SOL = 1.25, 1.0, 0.07, 0.0005


_PACE_S = 0.15      # pump.fun's trade endpoint refuses bursts; evenly paced requests get through
_next_at = 0.0


async def _pace() -> None:
    global _next_at
    now = time.monotonic()
    wait = _next_at - now
    _next_at = max(now, _next_at) + _PACE_S
    if wait > 0:
        await asyncio.sleep(wait)


async def get(client: httpx.AsyncClient, url: str):
    for k in range(20):
        await _pace()
        try:
            r = await client.get(url)
        except httpx.TransportError:
            await asyncio.sleep(2 + k)
            continue
        if r.status_code == 429 or r.status_code >= 500:
            await asyncio.sleep(1.0)
            continue
        return r.json() if r.status_code == 200 else None
    return None


async def fetch_token(client, mint: str, call_ts: float, hours: float, out: Path) -> str:
    # creation time: the first 1-minute candle (pump.fun candles cover the token's whole life)
    before = int(call_ts + hours * 3600)
    candles = await get(client, CANDLES_URL.format(mint=mint, created_ms=int(call_ts * 1000), before_s=before))
    if not candles:
        return "no candles"
    created = int(candles[0]["timestamp"]) // 1000
    if created > call_ts:
        created = int(call_ts) - 60
    end = created + hours * 3600
    if len(candles) == 1000:  # a busy token: page back to its first minute
        cur = int(candles[0]["timestamp"]) // 1000
        for _ in range(5):
            more = await get(client, CANDLES_URL.format(mint=mint, created_ms=int(call_ts * 1000), before_s=cur))
            if not more:
                break
            candles = more + candles
            created = int(more[0]["timestamp"]) // 1000
            if len(more) < 1000:
                break
            cur = created
        end = created + hours * 3600
    if call_ts - created > 6 * 3600:
        return "old token"  # called long after launch: its launch-window trades aren't what we need
    closes = [[int(c["timestamp"]) // 1000, float(c["close"])] for c in candles
              if int(c["timestamp"]) // 1000 <= end]
    trades, cursor, truncated = [], f"9999999999999999999999-{int(end * 1000)}", False
    for page_no in range(MAX_PAGES):
        d = await get(client, TRADES_URL.format(mint=mint, cursor=cursor))
        if not d or not d.get("trades"):
            break
        for t in d["trades"]:
            trades.append([_ts(t["timestamp"]), t["userAddress"], t["type"] == "buy", float(t["amountSol"]), float(t["baseAmount"]),
                           float(t["priceSol"]), t["program"]])
        nxt = (d.get("pagination") or {})
        if not nxt.get("hasMore"):
            break
        cursor = nxt["nextCursor"]
        if trades[-1][0] < created:
            break
        if page_no == MAX_PAGES - 1:
            truncated = True
    # the API returns trades newest first in chain order: reverse (not sort) to keep same-second order
    trades = [t for t in trades[::-1] if t[0] >= created - 60]
    (out / f"{mint}.json").write_text(json.dumps({"mint": mint, "created": created, "call_ts": call_ts, "end": end,
                                                   "truncated": truncated, "chain_order": True, "closes": closes,
                                                   "trades": trades}))
    return "ok"


def _ts(iso: str) -> float:
    return datetime.fromisoformat(iso.replace("Z", "+00:00")).timestamp()


async def download(calls_path: str, out: Path, n: int, hours: float, concurrency: int, seed: int) -> None:
    out.mkdir(parents=True, exist_ok=True)
    seen, calls = set(), []
    for line in Path(calls_path).read_text().splitlines():
        c = json.loads(line)
        if c["mint"] not in seen:
            seen.add(c["mint"])
            calls.append(c)
    random.Random(seed).shuffle(calls)
    todo = [c for c in calls[:n] if not (out / f"{c['mint']}.json").exists()]
    sem = asyncio.Semaphore(concurrency)
    stats: dict[str, int] = defaultdict(int)
    async with httpx.AsyncClient(headers=HEADERS, timeout=30) as client:
        async def one(c):
            async with sem:
                try:
                    stats[await fetch_token(client, c["mint"], c["t"], hours, out)] += 1
                except Exception as exc:
                    stats["error"] += 1
                    print(f"error {c['mint'][:8]}: {exc}", flush=True)
            if sum(stats.values()) % 100 == 0:
                print(f"progress {sum(stats.values())}/{len(todo)} {dict(stats)}", flush=True)
        await asyncio.gather(*(one(c) for c in todo))
    print(f"downloaded {dict(stats)}", flush=True)


# ------------------------------------------------------------------ analysis
def load(folder: Path) -> list[dict]:
    out = []
    for p in sorted(folder.glob("*.json")):
        tok = json.loads(p.read_text())
        if not tok.get("chain_order"):
            # older files were sorted by second with same-second trades newest first: flip each second
            groups: dict[float, list] = {}
            for t in tok["trades"]:
                groups.setdefault(t[0], []).append(t)
            tok["trades"] = [t for ts in sorted(groups) for t in groups[ts][::-1]]
        out.append(tok)
    return out


def price_at(tok: dict, ts: float) -> float | None:
    """Price (SOL) of the first trade at or after `ts`, or the last price before the window ended."""
    for t in tok["trades"]:
        if t[0] >= ts and t[5] > 0:
            return t[5]
    last = [t[5] for t in tok["trades"] if t[5] > 0]
    return last[-1] if last else None


def wallet_results(tokens: list[dict]) -> dict[str, list[tuple[float, float, float]]]:
    """wallet -> [(profit SOL, return %, seconds from launch to first buy)] per token; tokens still
    held at the end of the window are valued at its last price."""
    out: dict[str, list[tuple[float, float]]] = defaultdict(list)
    for tok in tokens:
        last = price_at(tok, tok["end"] + 1)
        per: dict[str, list[float]] = defaultdict(lambda: [0.0, 0.0, 0.0, 0.0, 1e18])  # buy, sell, tok+, tok-, first
        for ts, w, is_buy, sol, amt, _p, _prog in tok["trades"]:
            x = per[w]
            if is_buy:
                x[0] += sol
                x[2] += amt
                x[4] = min(x[4], ts)
            else:
                x[1] += sol
                x[3] += amt
        for w, (buy, sell, got, sold, first) in per.items():
            if buy < 0.05:  # dust, airdrop receivers and pure sellers
                continue
            held = max(0.0, got - sold)
            value = sell + held * (last or 0.0)
            out[w].append((value - buy, (value / buy - 1) * 100, first - tok["created"]))
    return out


def hold_times(tokens: list[dict]) -> dict[str, float]:
    """wallet -> median seconds from its first buy to its first sell in a token."""
    holds: dict[str, list[float]] = defaultdict(list)
    for tok in tokens:
        first: dict[str, float] = {}
        done: set[str] = set()
        for ts, w, is_buy, _sol, _a, _p, _prog in tok["trades"]:
            if is_buy and w not in first:
                first[w] = ts
            elif not is_buy and w in first and w not in done:
                holds[w].append(ts - first[w])
                done.add(w)
    return {w: statistics.median(v) for w, v in holds.items() if v}


def pick_wallets(results, min_tokens: int, top: int) -> list[str]:
    good = []
    for w, rows in results.items():
        if len(rows) < min_tokens:
            continue
        early = sum(1 for _, _, first in rows if first <= SNIPE_S) / len(rows)
        if early > 0.5:
            continue  # insider / same-block sniper: not copyable
        pnl = sum(p for p, _, _ in rows)
        wins = sum(1 for p, _, _ in rows if p > 0) / len(rows)
        med = statistics.median(r for _, r, _ in rows)
        if pnl > 0 and wins >= 0.5 and med > 0:
            good.append((pnl, w))
    good.sort(reverse=True)
    return [w for _, w in good[:top]]


def copy_trades(tokens: list[dict], wallets: set[str], delay: float) -> list[float]:
    """Our return (%) for each copied first buy of a wallet in `wallets`."""
    rets = []
    for tok in tokens:
        firsts: dict[str, float] = {}
        sells: dict[str, list[float]] = defaultdict(list)
        for ts, w, is_buy, sol, _a, _p, _prog in tok["trades"]:
            if w not in wallets:
                continue
            if is_buy and w not in firsts and sol >= 0.05:
                firsts[w] = ts
            elif not is_buy and w in firsts:
                sells[w].append(ts)
        for w, t_buy in firsts.items():
            if t_buy - tok["created"] <= SNIPE_S:
                continue
            entry = price_at(tok, t_buy + delay)
            t_sell = next((s for s in sells[w] if s > t_buy + delay), None)
            exit_ = price_at(tok, (t_sell + delay) if t_sell else tok["end"] + 1)
            if not entry or not exit_:
                continue
            gross = exit_ / entry
            side = (FEE_PCT_SIDE + SLIP_PCT_SIDE) / 100
            net = gross * (1 - side) * (1 - side) - 2 * TX_SOL / SIZE_SOL
            rets.append((net - 1) * 100)
    return rets


def summarize(name: str, v: list[float]) -> None:
    if not v:
        print(f"  {name:44s}     0 trades")
        return
    v2 = sorted(v)
    k = max(1, len(v2) // 50)
    trimmed = v2[k:-k] if len(v2) > 2 * k else v2
    print(f"  {name:44s} {len(v):5d} trades  avg {statistics.mean(v):+7.1f}%  trimmed {statistics.mean(trimmed):+7.1f}%"
          f"  median {statistics.median(v):+6.1f}%  win {sum(x > 0 for x in v) / len(v):4.0%}")


def analyze(folder: Path, min_tokens: int, top: int) -> None:
    # fresh launches only: the first trade must be at the launch the candles show
    tokens = [t for t in load(folder) if t["trades"] and t["trades"][0][0] - t["created"] <= 120]
    tokens.sort(key=lambda t: t["created"])
    cut = int(len(tokens) * 0.6)
    form, test = tokens[:cut], tokens[cut:]
    print(f"{len(tokens)} tokens ({sum(t['truncated'] for t in tokens)} truncated); formation {len(form)}, test {len(test)}")
    res = wallet_results(form)
    print(f"{len(res)} wallets traded in the formation tokens; {sum(len(r) >= min_tokens for r in res.values())} "
          f"in {min_tokens}+ of them")
    smart = pick_wallets(res, min_tokens, top)
    print(f"{len(smart)} 'smart' wallets picked (profitable, won half+, positive median, not launch snipers)")
    test_res = wallet_results(test)
    own = [r for w in smart for _, r, _ in test_res.get(w, [])]
    summarize("the smart wallets' own results, test tokens", own)
    rng = random.Random(1)
    active = [w for w, r in res.items() if len(r) >= min_tokens]
    rand = set(rng.sample(active, min(len(smart), len(active)))) if active else set()
    for delay in (0.0, 1.0, 2.0, 5.0, 30.0, 120.0):
        summarize(f"copy smart wallets, {delay:.0f} s behind", copy_trades(test, set(smart), delay))
    summarize("copy random active wallets, 5 s behind", copy_trades(test, rand, 5.0))
    # slower wallets: the ones a home bot could at least follow in time
    holds = hold_times(form)
    for lo, label in ((60, "hold 1 min+"), (300, "hold 5 min+"), (900, "hold 15 min+")):
        slow = pick_wallets({w: r for w, r in res.items() if holds.get(w, 0) >= lo}, min_tokens, top)
        own_slow = [r for w in slow for _, r, _ in test_res.get(w, [])]
        print(f"-- smart wallets that usually {label}: {len(slow)}")
        summarize("   their own results, test tokens", own_slow)
        for delay in (5.0, 30.0):
            summarize(f"   copy them, {delay:.0f} s behind", copy_trades(test, set(slow), delay))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--calls", help="calls .jsonl (mint, t); omit to only analyze what's downloaded")
    ap.add_argument("--out", required=True)
    ap.add_argument("--n", type=int, default=3000)
    ap.add_argument("--hours", type=float, default=2.0)
    ap.add_argument("--concurrency", type=int, default=8)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--min-tokens", type=int, default=5)
    ap.add_argument("--top", type=int, default=200)
    args = ap.parse_args()
    if args.calls:
        asyncio.run(download(args.calls, Path(args.out), args.n, args.hours, args.concurrency, args.seed))
    analyze(Path(args.out), args.min_tokens, args.top)


if __name__ == "__main__":
    main()
