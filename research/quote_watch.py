"""Live collector for the non-SOL quote study (research/quote_coin_study.py; the owner's question, Oct 21: can the
bot trade the pump.fun coins priced in USDC, PUMP, tokenized stocks and other tokens?).

The bot only trades curves quoted in SOL. pump.fun now also launches coins quoted in other tokens (on Oct 21 about a
quarter of the ~150 curve coins nearest graduation), and those get the BOOST buyback too. Studying them needs the
coins that reached 85% and DIDN'T graduate as well as the ones that did, and pump.fun has no listing of past curve
coins, so this watches live, as the never-graduate watches did (research/nongrad_study.py):

  every POLL_S     the "graduating" board (the ~150 curve coins nearest graduation, every quote): each coin's market
                   cap, its quote and its curve account
  every CHAIN_S    every watched coin's bonding curve read on-chain (one getMultipleAccounts a 100 coins): its
                   progress to graduation, frac = ((virtual tokens - real tokens) / virtual tokens)^2, the same for
                   every quote (every curve completes at 279.9M virtual tokens)
  every GRAD_S     the "graduated" board (the last ~150 graduations): which coins graduated, and every graduation's
                   quote (the share of non-SOL coins among them) and boost_mode (NONE: a Mayhem coin; saved from Oct 21
                   07:10 UTC; research/board_capture_study.py reads it from each coin's record)

Appends JSON lines to data/quote_watch/: board.jsonl, chain.jsonl, graduated.jsonl, and polls.jsonl (every board
poll, answered or not, with when it finished: the gaps the capture study needs; from the Oct 21 evening version).
POLL_S is a target: the board, the chain batches and the graduated board run one after another, with retries, so a
gap can be longer. Resumable; reads nothing private and trades nothing.

  python research/quote_watch.py --hours 2       # run in pieces; each piece appends
"""

from __future__ import annotations

import argparse
import asyncio
import base64
import json
import struct
import time
from pathlib import Path

import httpx

OUT = Path("data/quote_watch")
API = "https://frontend-api-v3.pump.fun"
RPC = "https://api.mainnet-beta.solana.com"
CHAIN = "solana:5eykt4UsFv8P8NJdTREpY1vzqKqZKvdp"
POLL_S, CHAIN_S, GRAD_S = 20.0, 30.0, 600.0
KEEP_S = 3 * 3600.0                  # a coin off the board this long is no longer read on-chain


def frac_of(raw: bytes) -> tuple[float, bool] | None:
    """(progress to the graduation price, complete) of a bonding-curve account, any quote."""
    try:
        vt, _vq, rt, _rq, _sup = struct.unpack_from("<5Q", raw, 8)
        complete = bool(raw[48])
    except (struct.error, IndexError):
        return None
    if complete:
        return 1.0, True
    return (((vt - rt) / vt) ** 2 if vt else 0.0), False


async def get_json(c: httpx.AsyncClient, url: str, **params):
    for k in range(6):
        try:
            r = await c.get(url, params=params)
        except httpx.HTTPError:
            await asyncio.sleep(2 + 2 * k)
            continue
        if r.status_code == 429 or r.status_code >= 500:
            await asyncio.sleep(3 + 3 * k)
            continue
        try:
            return r.json()
        except ValueError:
            return None
    return None


async def main(hours: float) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    stop = time.time() + hours * 3600
    curves: dict[str, tuple[str, float]] = {}       # mint -> (curve account, last seen on the board)
    next_chain = next_grad = 0.0
    headers = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}
    async with httpx.AsyncClient(headers=headers, timeout=30) as c, httpx.AsyncClient(timeout=30) as rpc:
        while time.time() < stop:
            now = time.time()
            d = await get_json(c, f"{API}/coins/boards/graduating", limit=150, chains=CHAIN)
            coins = (d or {}).get("coins") or []
            with open(OUT / "polls.jsonl", "a") as fh:   # every poll, answered or not, and when it finished
                fh.write(json.dumps({"t": round(now, 1), "done": round(time.time(), 1), "ok": d is not None,
                                     "n": len(coins)}) + "\n")
            with open(OUT / "board.jsonl", "a") as fh:
                for x in coins:
                    fh.write(json.dumps({"t": round(now, 1), "mint": x["mint"], "q": x.get("quote_mint"),
                                         "mcap": x.get("market_cap"), "usd": x.get("market_cap_usd"),
                                         "created": x.get("created_timestamp"), "ath": x.get("ath_market_cap"),
                                         "complete": x.get("complete"), "program": x.get("program"),
                                         "bc": x.get("bonding_curve"), "sym": x.get("symbol")}) + "\n")
                    if x.get("bonding_curve"):
                        curves[x["mint"]] = (x["bonding_curve"], now)
            if now >= next_chain:
                next_chain = now + CHAIN_S
                live = [(m, bc) for m, (bc, seen) in curves.items() if now - seen < KEEP_S]
                for i in range(0, len(live), 100):
                    part = live[i:i + 100]
                    try:
                        r = await rpc.post(RPC, json={"jsonrpc": "2.0", "id": 1, "method": "getMultipleAccounts",
                                                      "params": [[bc for _, bc in part], {"encoding": "base64"}]})
                        vals = r.json()["result"]["value"]
                    except (httpx.HTTPError, KeyError, ValueError, TypeError):
                        continue
                    t = time.time()
                    with open(OUT / "chain.jsonl", "a") as fh:
                        for (m, _), v in zip(part, vals):
                            if not v:
                                continue
                            f = frac_of(base64.b64decode(v["data"][0]))
                            if f is not None:
                                fh.write(json.dumps({"t": round(t, 1), "mint": m, "frac": round(f[0], 5),
                                                     "complete": f[1]}) + "\n")
                    await asyncio.sleep(1.0)
            if now >= next_grad:
                next_grad = now + GRAD_S
                tg = time.time()   # its own request's time, not the loop's (eighth review)
                d = await get_json(c, f"{API}/coins/boards/graduated", limit=150, chains=CHAIN)
                with open(OUT / "graduated.jsonl", "a") as fh:
                    for x in (d or {}).get("coins") or []:
                        fh.write(json.dumps({"t": round(tg, 1), "mint": x["mint"], "q": x.get("quote_mint"),
                                             "created": x.get("created_timestamp"), "sym": x.get("symbol"),
                                             "pool": x.get("pump_swap_pool") or x.get("pool_address"),
                                             "boost": x.get("boost_mode")}) + "\n")
            await asyncio.sleep(max(1.0, POLL_S - (time.time() - now)))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--hours", type=float, default=2.0)
    asyncio.run(main(ap.parse_args().hours))
