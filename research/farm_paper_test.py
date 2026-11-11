"""Test FP: does riding a farmed BOOST coin pay? (registered Nov 11 on the owner's yes; the proposal:
research/FARMED_COINS_NOV08.md section 5, Ideas #395)

A farmed coin: one wallet set creates it, buys its whole curve, migrates it and buys more of the new pool in one block,
then holds the pool while pump.fun's buyback agent spends 17.58 SOL in it. On 4 such coins of Oct 16, buying after
the farm and selling at 300 s made +14% to +29%; on Nov 7, 4 of 5 farms sold during the buyback. This is the one
forward read. Paper only: nothing is traded.

EVERY CHOICE, frozen Nov 11, before its window (EXPOSURE_LOG.md, tests):
- SAMPLE: each UTC day of the window, PICKS of the buyback agent's successful transactions spread evenly over the day;
  each new SOL pool among them is looked at once.
- FARMED: under FARM_SIGS curve signatures before the sampled agent buy (research/farm_probe.py's rule) and a curve
  that lived under MAX_CURVE_S. A coin failing either is never priced (the BOOST rule's coins sit near 85% for
  minutes: their prices stay blinded).
- QUALIFIES: wallets other than the agent bought at least FARM_POOL_SOL of the pool in the migration's slot.
- THE TRADE: buy at the pool's price before the agent's buy nearest ENTRY_S after the migration, sell at the price
  before its buy nearest EXIT_S; COST_PTS points round trip. No agent buy within EXIT_SLACK_S of EXIT_S, or its
  transaction unreadable: -100%. An entry that can't be read leaves the coin out (no trade), counted.
- WINDOW: the UTC days from START; READ on or after START + DAYS days (the last day recorded), with MIN_N qualifying
  coins; with fewer, more days until MIN_N or MAX_DAYS, then INSUFFICIENT.
- VERDICT, once: PASS when the mean net is above 0, the low end of its 95% bootstrap interval (RESAMPLES draws of
  coins, SEED) is above 0, and under BIG_LOSS_SHARE of the coins lost 50% or more. Else NO: the idea is closed.
  PASS builds nothing by itself: a farmed-coin strategy would be its own registered test with real fills.
- AMENDED BEFORE THE WINDOW (Nov 11): the proposal's 12 picks a day would give ~4 qualifying coins a day (Nov 7's
  read: about half farmed, 3 of 5 with a pool buy), under its own 80 in 14 days: 24 picks, and the extension to day
  28 rather than a short read.

The day files (research/farm_test/day_<date>.json) hold each coin's prices; `record` prints counts only and `read`
prints a result only with the verdict.

  python research/farm_paper_test.py record [--day YYYY-MM-DD] [--rpc URL]   # default: yesterday, UTC
  python research/farm_paper_test.py read
"""

from __future__ import annotations

import argparse
import asyncio
import json
import random
import statistics
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "research"))

OUT = ROOT / "research" / "farm_test"
START = "2026-11-12"
DAYS, MAX_DAYS, MIN_N = 14, 28, 80
PICKS = 24
FARM_SIGS, MAX_CURVE_S = 60, 60.0
FARM_POOL_SOL = 20.0
ENTRY_S, EXIT_S, EXIT_SLACK_S = 30.0, 300.0, 30.0
COST_PTS = 5.0
BIG_LOSS, BIG_LOSS_SHARE = -50.0, 1 / 8
RESAMPLES, SEED = 10_000, 11
PUBLIC_RPC = "https://api.mainnet-beta.solana.com"
WSOL = "So11111111111111111111111111111111111111112"


def day_start(day: str) -> float:
    return datetime.strptime(day, "%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp()


def day_of(ts: float) -> str:
    return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%d")


def window_days(n: int) -> list[str]:
    return [day_of(day_start(START) + k * 86400) for k in range(n)]


def picks(rows: list[dict], n: int) -> list[dict]:
    """`n` successful agent transactions spread evenly over the day (rows in time order)."""
    ok = [r for r in rows if r["ok"]]
    if len(ok) <= n:
        return ok
    step = len(ok) / n
    return [ok[int((k + 0.5) * step)] for k in range(n)]


def farmed(curve_sigs: list[dict]) -> bool:
    """Few curve signatures, and a curve that lived under MAX_CURVE_S (the whole curve bought at once)."""
    ts = [s["t"] for s in curve_sigs if s["ok"] and s["t"]]
    return len(curve_sigs) < FARM_SIGS and bool(ts) and max(ts) - min(ts) < MAX_CURVE_S


def nearest(buys: list[dict], t0: float, at: float) -> dict | None:
    return min(buys, key=lambda s: abs(s["t"] - t0 - at)) if buys else None


def agent_trade(row: dict | None, pool: str) -> dict | None:
    """The agent's pool buy in a reduced transaction (research/farm_probe.reduce)."""
    return next((t for t in (row or {}).get("trades") or [] if t["kind"] == "pool" and t["buy"]
                 and t["pool"] == pool), None)


def net_pts(p_entry: float, p_exit: float | None) -> float:
    return -100.0 if p_exit is None else (p_exit / p_entry - 1) * 100 - COST_PTS


async def coin(rpc, store, agent: str, pick: dict, seen: set, log=print) -> dict | None:
    """One sampled agent buy: its pool, whether the coin is farmed and qualifies, and the trade's prices."""
    import farm_probe as fp
    import landing_probe as lp
    import mev_probe as mp

    from memebot.strategy.buyback_watch import boost_vault

    tx = await mp.patient(rpc, "getTransaction", [pick["sig"], mp.TX_OPTS], tries=4)
    pool, mint = lp.pool_of(tx or {}, agent)
    mints = {b.get("mint") for b in ((tx or {}).get("meta") or {}).get("postTokenBalances") or []}
    if not pool or WSOL not in mints:
        return {"kind": "not_sol"}
    if pool in seen:
        return None
    seen.add(pool)
    curve_sigs = await fp.get_sigs(rpc, store, mp.bonding_curve(mint), before=pick["sig"])
    row = {"mint": mint, "pool": pool, "curve_sigs": len(curve_sigs)}
    if not farmed(curve_sigs):
        return dict(row, kind="organic")          # never priced
    vault = await fp.get_sigs(rpc, store, boost_vault(pool), limit=100)
    vault = sorted((s for s in vault if s["t"]), key=lambda s: (s["slot"] or 0, s["idx"] or 0))
    mig = next((s for s in vault if s["ok"]), None)
    if mig is None:
        return dict(row, kind="farmed", why="no migration on the vault")
    t0, s0 = mig["t"], mig["slot"]
    buys = [s for s in vault if s["ok"] and s is not mig and 0 < s["t"] - t0 <= 420]
    row.update(kind="farmed", t0=t0, agent_buys=len(buys))
    if not buys:
        return dict(row, why="no agent buys")
    # the pool's transactions from its creation to the agent's first buy: the farm's pool buy is in the migration slot
    early = await fp.get_sigs(rpc, store, pool, before=buys[0]["sig"], limit=1000, max_pages=3)
    in_slot = [s for s in early if s["ok"] and s["slot"] == s0][:16]
    farm_sol = 0.0
    for s in in_slot:
        r = await fp.get_tx(rpc, store, s["sig"], agent, mint)
        farm_sol += sum(t["sol"] for t in (r or {}).get("trades") or [] if t["kind"] == "pool" and t["buy"]
                        and t["pool"] == pool and t["user"] != agent) / 1e9
    row["farm_pool_sol"] = round(farm_sol, 3)
    if farm_sol < FARM_POOL_SOL:
        return dict(row, qualifies=False)
    row["qualifies"] = True
    ent = nearest(buys, t0, ENTRY_S)
    ext = nearest(buys, t0, EXIT_S)
    te = agent_trade(await fp.get_tx(rpc, store, ent["sig"], agent, mint), pool)
    if te is None:
        return dict(row, why="entry unreadable", traded=False)
    p_entry = fp.price(te)
    p_exit = None
    if ext is not None and abs(ext["t"] - t0 - EXIT_S) <= EXIT_SLACK_S:
        tx_ = agent_trade(await fp.get_tx(rpc, store, ext["sig"], agent, mint), pool)
        p_exit = fp.price(tx_) if tx_ is not None else None
    return dict(row, traded=True, entry_s=ent["t"] - t0, exit_s=(ext["t"] - t0) if ext else None,
                p_entry=p_entry, p_exit=p_exit, net_pts=round(net_pts(p_entry, p_exit), 3))


async def record(day: str, url: str, log=print) -> Path:
    import farm_probe as fp
    import httpx
    import landing_probe as lp
    import mev_probe as mp

    d0, d1 = day_start(day), day_start(day) + 86400
    store = fp.Store(ROOT / "data" / "farm_test_cache")
    async with httpx.AsyncClient(timeout=30) as client:
        rpc = lp.Rpc(client, url, gap_s=1 / 0.29)
        agent = await fp.agent_of(rpc)
        rows, before = [], None
        for _ in range(60):                       # the agent's ~15,000 transactions a day, newest first
            opts = {"limit": 1000, **({"before": before} if before else {})}
            page = await mp.patient(rpc, "getSignaturesForAddress", [agent, opts]) or []
            if not page:
                break
            rows += [mp.slim(s) for s in page]
            before = page[-1]["signature"]
            if (page[-1].get("blockTime") or 0) < d0 or len(page) < 1000:
                break
        day_rows = sorted((r for r in rows if r["t"] and d0 <= r["t"] < d1), key=lambda r: (r["t"], r["slot"] or 0))
        seen: set = set()
        coins = []
        for p in picks(day_rows, PICKS):
            try:
                c = await coin(rpc, store, agent, p, seen, log)
            except RuntimeError as exc:
                c = {"kind": "error", "why": str(exc)[:120]}
            if c is not None:
                coins.append(c)
        calls = rpc.calls
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f"day_{day}.json"
    path.write_text(json.dumps({"day": day, "recorded_at": time.time(), "agent_txs": len(day_rows),
                                "picks": PICKS, "calls": calls, "coins": coins}, indent=1))
    q = [c for c in coins if c.get("qualifies")]
    log(f"recorded {path.name}: {len(coins)} pools looked at, {sum(c.get('kind') == 'farmed' for c in coins)} farmed, "
        f"{len(q)} qualify, {sum(1 for c in q if c.get('traded'))} traded; {calls} requests")
    return path


def traded(days: list[str]) -> list[float]:
    out = []
    for d in days:
        p = OUT / f"day_{d}.json"
        if p.exists():
            out += [c["net_pts"] for c in json.loads(p.read_text())["coins"] if c.get("traded")]
    return out


def verdict(nets: list[float]) -> tuple[str, list[str]]:
    rng = random.Random(SEED)
    means = sorted(statistics.mean(rng.choices(nets, k=len(nets))) for _ in range(RESAMPLES))
    lo, hi = means[int(0.025 * RESAMPLES)], means[int(0.975 * RESAMPLES) - 1]
    m = statistics.mean(nets)
    big = sum(1 for x in nets if x <= BIG_LOSS) / len(nets)
    ok = m > 0 and lo > 0 and big < BIG_LOSS_SHARE
    return ("PASS" if ok else "NO"), [f"  {len(nets)} coins: mean {m:+.1f} points a coin after {COST_PTS:g} of costs "
                                       f"[95% {lo:+.1f}, {hi:+.1f}]; lost 50%+ on {big:.0%} (needs under "
                                       f"{BIG_LOSS_SHARE:.1%}); median {statistics.median(nets):+.1f}"]


def read(now: float | None = None) -> str:
    now = time.time() if now is None else now
    vpath = OUT / "verdict.json"
    if vpath.exists():
        v = json.loads(vpath.read_text())
        return f"FP VERDICT (kept {v['day']}): {v['verdict']}"
    done = [d for d in window_days(MAX_DAYS) if (OUT / f"day_{d}.json").exists()]
    days_due = [d for d in window_days(MAX_DAYS) if day_start(d) + 86400 <= now]
    n = len(traded(done))
    head = f"FP: {len(done)} days recorded from {START}, {n} coins traded on paper (reads at {MIN_N} after {DAYS} days)"
    enough = len(days_due) >= DAYS and all(d in done for d in window_days(DAYS))
    if not enough or (n < MIN_N and len(days_due) < MAX_DAYS):
        return head + ". NOT READ YET: no result is shown before the read"
    nets = traded(done)
    if len(nets) < MIN_N:
        v, lines = "INSUFFICIENT", [f"  {len(nets)} coins by day {MAX_DAYS}, under {MIN_N}: nothing changes"]
    else:
        v, lines = verdict(nets)
    vpath.write_text(json.dumps({"day": day_of(now), "verdict": v, "coins": len(nets), "days": done}, indent=1))
    return "\n".join([head] + lines + [f"FP VERDICT: {v}"])


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("cmd", choices=["record", "read"])
    ap.add_argument("--day", help="the UTC day to record (default: yesterday)")
    ap.add_argument("--rpc", default=PUBLIC_RPC)
    a = ap.parse_args(argv)
    if a.cmd == "record":
        day = a.day or day_of(time.time() - 86400)
        if (OUT / "verdict.json").exists() or day not in window_days(MAX_DAYS) or day_start(day) + 86400 > time.time():
            print(f"FP records only finished days from {START}, before its verdict: nothing done for {day}")
            return 0
        if (OUT / f"day_{day}.json").exists():
            print(f"FP: {day} already recorded")
        else:
            asyncio.run(record(day, a.rpc))
    print(read())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
