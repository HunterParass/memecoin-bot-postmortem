"""Farmed BOOST coins, read-only from the public RPC (Nov 8, research/FARMED_COINS_NOV08.md).

A "farmed" coin: someone creates it, buys the whole curve in a block or two, migrates it at once, buys more of the
new pool in the next transaction and holds the pool for pump.fun's buyback. Our bot never sees these coins (they
never sit at 85% of the graduation price). This script reads the farm's whole cycle from the chain.

Nothing here signs or sends. Every call is a read on the public RPC (or --rpc) at --rate requests a second (0.29).

MODES
  index    page the buyback agent's signatures back to --since (unix) into <out>/agent_sigs.jsonl (resumes)
  census   per UTC day in the index, --per-day agent buys spread over the day; for each, the pool and coin
           (getTransaction) and the coin's curve signatures before that buy (getSignaturesForAddress with before=,
           so the bots that hit a dead curve after its migration don't count): farmed = fewer than FARM_SIGS
  cycle    for farmed coins of the census (--days, newest first, or --mints): the curve's transactions, the
           migration, the pool's transactions from its creation to the end of the buyback, the farm wallets'
           trades through their token accounts, and who funded each wallet
  flows    for the cycles read: every k-th pool transaction over the pool's whole life (--n a coin), summed by side
           for wallets outside the farm (who else bought and sold, scaled by k; amounts only)
  analyse  the tables: the census by day (farmed share, boosted pools and SOL a day), the cycles' mechanism
           (wallets, SOL in, sells against the agent's buys, net SOL), operators (shared funders, creators, amounts),
           and prices ONLY for coins created before the blinding cutoff (2026-10-17 00:00 UTC)

BLINDING (ideas.md section 1): the farm's cycle is mechanism data (counts, amounts, timings) at any date. Prices and
returns (the farm's buy price, the pool's price before the agent's buys, a copy trade's return) are computed only for
coins whose pool was created before CUTOFF; `prices()` refuses later coins. The analysis never prints pool reserves
of later coins.

Run: python research/farm_probe.py index --out <dir> --since 1791936000
     python research/farm_probe.py census --out <dir> --per-day 16 --days 2026-11-07,2026-11-06
     python research/farm_probe.py cycle --out <dir> --days 2026-11-07 --n 6
     python research/farm_probe.py analyse --out <dir>
The URL in --rpc is never printed.
"""

from __future__ import annotations

import argparse
import asyncio
import base64
import json
import math
import statistics
import struct
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import cost_audit as ca  # noqa: E402
import landing_probe as lp  # noqa: E402
import margin_study as ms  # noqa: E402
import mev_probe as mp  # noqa: E402

from memebot.constants import PUMP_PROGRAM, TOKEN_2022_PROGRAM, TOKEN_PROGRAM  # noqa: E402
from memebot.data.pumpswap_config import decode_config, global_config_address  # noqa: E402
from memebot.data.solana_rpc import derive_ata  # noqa: E402

CUTOFF = 1792195200            # 2026-10-17 00:00 UTC: no prices or returns for coins created at or after it
FARM_SIGS = 60                 # a farmed coin's whole curve history is a few transactions (median 12 on Nov 6)
BIG_BUY_SOL = 5.0              # an early pool buy this big is the farm's (or a very large sniper's)
EARLY_SLOTS = 3                # ...when it lands within this many slots of the pool's creation
POOL_END_S = 420.0             # the buyback's last buy lands ~327 s after the migration (Nov 4 on)
BOOST_SOL = 17.584505          # the buyback's virtual SOL in the pool's price (research/BOOST_MONITOR_OCT26.md)
MAX_WALLETS = 10               # farm wallets read per coin (the biggest first)
WALLET_TXS = 20                # a wallet's first and last token-account transactions read
LIFE_PAGES = 8                 # the pool's whole history is paged this far (8,000 signatures)
FRESH_SIGS = 200               # a wallet with fewer signatures than this is fresh enough to trace its funder
TX_OPTS = mp.TX_OPTS
PUMP_IX = {mp._disc(n): n for n in ("create", "create_v2", "buy", "buy_exact_sol_in", "sell", "migrate",
                                     "migrate_v2", "extend_account")}


def day_of(t: float) -> str:
    return time.strftime("%Y-%m-%d", time.gmtime(t))


# ---- one transaction, reduced (pure) ------------------------------------------------------------------------------

def amm_trades(tx: dict) -> list[dict]:
    """PumpSwap Buy/SellEvents with the pool's net SOL change (the LP fee stays in the pool)."""
    out = []
    for raw in ca.payloads(tx):
        if raw[:8] not in (ms.BUY_EVENT, ms.SELL_EVENT) or len(raw) < 184:
            continue
        u = lambda off: struct.unpack_from("<Q", raw, off)[0]  # noqa: E731
        # fees: LP (bps at 72, amount 80), protocol (88, 96), coin creator (344, 352: after the seven pubkeys);
        # pump.fun's PumpSwap fee falls with the market cap (memebot/risk/costs.py PUMPSWAP_FEE_TIERS_SOL)
        out.append({"kind": "pool", "buy": raw[:8] == ms.BUY_EVENT, "tok": u(16), "pool_tok": u(48),
                    "pool_sol": u(56), "gross": u(64), "pool_dq": u(104), "sol": u(112), "pool": ca._pk(raw, 120),
                    "user": ca._pk(raw, 152), "fee_bps": u(72) + u(88) + (u(344) if len(raw) >= 360 else 0),
                    "fee": u(80) + u(96) + (u(352) if len(raw) >= 360 else 0)})
    return out


def token_moves(tx: dict, mint: str) -> dict[str, int]:
    """Each owner's change in the coin's balance (raw units), over all its token accounts."""
    meta = tx.get("meta") or {}
    pre: dict = defaultdict(int)
    post: dict = defaultdict(int)
    for rows, acc in ((meta.get("preTokenBalances") or [], pre), (meta.get("postTokenBalances") or [], post)):
        for r in rows:
            if r.get("mint") == mint and r.get("owner"):
                acc[r["owner"]] += int(((r.get("uiTokenAmount") or {}).get("amount")) or 0)
    return {o: post[o] - pre[o] for o in set(pre) | set(post) if post[o] != pre[o]}


def token_left(tx: dict, mint: str, owner: str) -> int | None:
    """The owner's balance of the coin after the transaction (raw units), if its accounts appear."""
    rows = [r for r in (tx.get("meta") or {}).get("postTokenBalances") or [] if r.get("mint") == mint
            and r.get("owner") == owner]
    return sum(int((r.get("uiTokenAmount") or {}).get("amount") or 0) for r in rows) if rows else None


def sol_deltas(tx: dict) -> dict[str, int]:
    """Each account's SOL change in lamports (for a funding transaction: who paid in)."""
    keys, _ = lp.keys_of(tx)
    meta = tx.get("meta") or {}
    pre, post = meta.get("preBalances") or [], meta.get("postBalances") or []
    return {k: post[i] - pre[i] for i, k in enumerate(keys) if i < len(pre) and i < len(post) and post[i] != pre[i]}


def reduce(tx: dict, agent: str, mint: str | None = None, owner: str | None = None) -> dict[str, Any]:
    keys, _ = lp.keys_of(tx)
    row = mp.reduce(tx, agent)
    row["trades"] = mp.curve_trades(tx) + amm_trades(tx)
    row["pump_ix"] = sorted({PUMP_IX[d[:8]] for p, d, _ in mp.program_ixs(tx, keys)
                             if p == PUMP_PROGRAM and d[:8] in PUMP_IX})
    row["pool_create"] = row.pop("logs_create")
    if mint:
        row["tok_moves"] = token_moves(tx, mint)
        if owner:
            row["tok_left"] = token_left(tx, mint, owner)
    return row


# ---- collecting -----------------------------------------------------------------------------------------------------

class Store:
    """Reads cached as JSON lines so a stopped run resumes for free: transactions, signature pages, census rows."""

    def __init__(self, folder: Path) -> None:
        folder.mkdir(parents=True, exist_ok=True)
        self.folder = folder
        self.tx = self._load(folder / "tx_cache.jsonl")
        self.sigs = self._load(folder / "sig_cache.jsonl")

    @staticmethod
    def _load(path: Path) -> dict:
        out: dict = {}
        for line in path.read_text().splitlines() if path.exists() else []:
            try:
                out.update(json.loads(line))
            except ValueError:
                pass
        return out

    def _put(self, name: str, key: str, row: Any) -> None:
        with (self.folder / name).open("a") as f:
            f.write(json.dumps({key: row}) + "\n")

    def put_tx(self, sig: str, row: Any) -> None:
        self.tx[sig] = row
        self._put("tx_cache.jsonl", sig, row)

    def put_sigs(self, key: str, rows: list) -> None:
        self.sigs[key] = rows
        self._put("sig_cache.jsonl", key, rows)


async def get_tx(rpc: lp.Rpc, store: Store, sig: str, agent: str, mint: str | None = None,
                 owner: str | None = None) -> dict | None:
    """A reduced transaction, from the cache when it has the fields asked for."""
    have = store.tx.get(sig)
    if have is not None and (mint is None or "tok_moves" in have) and (owner is None or "tok_left" in have) \
            and all("fee_bps" in t for t in have.get("trades") or [] if t["kind"] == "pool"):
        return have
    tx = await mp.patient(rpc, "getTransaction", [sig, TX_OPTS], tries=4)
    row = reduce(tx, agent, mint, owner) if tx else None
    store.put_tx(sig, row)
    return row


async def get_sigs(rpc: lp.Rpc, store: Store, address: str, before: str | None = None, limit: int = 1000,
                   oldest_t: float | None = None, max_pages: int = 1) -> list[dict]:
    """getSignaturesForAddress, slimmed, newest first; `before` may be any signature (a foreign one works: the RPC
    starts from its slot). Cached by (address, before)."""
    key = f"{address}|{before or ''}|{limit}|{max_pages}"
    if key in store.sigs:
        return store.sigs[key]
    out: list[dict] = []
    cursor = before
    for _ in range(max_pages):
        opts: dict[str, Any] = {"limit": limit}
        if cursor:
            opts["before"] = cursor
        page = await mp.patient(rpc, "getSignaturesForAddress", [address, opts]) or []
        out += [mp.slim(s) for s in page]
        if len(page) < limit or (oldest_t is not None and (page[-1].get("blockTime") or 0) < oldest_t):
            break
        cursor = page[-1]["signature"]
    store.put_sigs(key, out)
    return out


async def agent_of(rpc: lp.Rpc) -> str:
    raw = await rpc.call("getAccountInfo", [global_config_address(), {"encoding": "base64"}])
    return decode_config(base64.b64decode(((raw or {}).get("value") or {}).get("data", [""])[0]))["boost_authority"]


def load_index(folder: Path) -> list[dict]:
    path = folder / "agent_sigs.jsonl"
    rows = [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []
    seen, out = set(), []
    for r in rows:
        if r["sig"] not in seen and r.get("t"):
            seen.add(r["sig"])
            out.append(r)
    return sorted(out, key=lambda r: (r["t"], r["slot"] or 0, r["idx"] or 0))


async def index(rpc: lp.Rpc, folder: Path, since: float, log=print) -> None:
    """The agent's signatures from now back to `since`, appended newest first (a restart continues from the oldest)."""
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / "agent_sigs.jsonl"
    rows = load_index(folder)
    before = rows[0]["sig"] if rows else None
    oldest = rows[0]["t"] if rows else None
    if oldest is not None and oldest < since:
        log(f"index already reaches {day_of(oldest)}")
        return
    agent = await agent_of(rpc)
    pages = 0
    while True:
        opts: dict[str, Any] = {"limit": 1000}
        if before:
            opts["before"] = before
        page = await mp.patient(rpc, "getSignaturesForAddress", [agent, opts]) or []
        with path.open("a") as f:
            for s in page:
                f.write(json.dumps(mp.slim(s)) + "\n")
        pages += 1
        if not page:
            break
        before = page[-1]["signature"]
        oldest = page[-1].get("blockTime") or oldest
        if pages % 10 == 0:
            log(f"  {pages} pages, back to {time.strftime('%m-%d %H:%M', time.gmtime(oldest))} UTC")
        if len(page) < 1000 or (oldest or 0) < since:
            break
    log(f"index: {pages} pages, oldest {time.strftime('%m-%d %H:%M', time.gmtime(oldest or 0))} UTC, "
        f"{rpc.calls} requests")


def pick_census(rows: list[dict], per_day: int, days: set[str] | None = None) -> list[dict]:
    """`per_day` successful agent buys spread evenly over each UTC day (the agent buys each pool ~29 times over
    ~330 s, so buys an hour apart are different pools)."""
    by_day: dict[str, list[dict]] = defaultdict(list)
    for r in rows:
        if r["ok"] and (days is None or day_of(r["t"]) in days):
            by_day[day_of(r["t"])].append(r)
    out = []
    for day in sorted(by_day, reverse=True):
        rs = by_day[day]
        if len(rs) <= per_day:
            out += rs
            continue
        step = len(rs) / per_day
        out += [rs[int((k + 0.5) * step)] for k in range(per_day)]
    return out


def load_census(folder: Path) -> list[dict]:
    path = folder / "census.jsonl"
    rows = [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []
    return list({r["sig"]: r for r in rows}.values())


def classify(row: dict) -> str:
    if row.get("kind") == "not_sol":
        return "not_sol"
    return "farmed" if row["curve_sigs"] < FARM_SIGS else "organic"


async def census(rpc: lp.Rpc, store: Store, per_day: int, days: set[str] | None, log=print) -> None:
    agent = await agent_of(rpc)
    rows = load_index(store.folder)
    done = {r["sig"] for r in load_census(store.folder)}
    cands = [c for c in pick_census(rows, per_day, days) if c["sig"] not in done]
    log(f"census: {len(cands)} agent buys to check over {len({day_of(c['t']) for c in cands})} days")
    seen_pools = {r.get("pool") for r in load_census(store.folder)}
    for k, c in enumerate(cands):
        try:
            tx = await mp.patient(rpc, "getTransaction", [c["sig"], TX_OPTS], tries=4)
        except RuntimeError as exc:
            log(f"  skipped {c['sig'][:8]}: {exc}")
            continue
        pool, mint = lp.pool_of(tx or {}, agent)
        mints = {b.get("mint") for b in (tx or {}).get("meta", {}).get("postTokenBalances") or []}
        row: dict[str, Any] = {"sig": c["sig"], "t": c["t"], "slot": c["slot"], "day": day_of(c["t"]),
                               "pool": pool, "mint": mint}
        if not pool or lp.WSOL not in mints:
            row["kind"] = "not_sol"
        elif pool in seen_pools:
            continue
        else:
            sigs = await get_sigs(rpc, store, mp.bonding_curve(mint), before=c["sig"])
            ts = [s["t"] for s in sigs if s["t"]]
            row.update(kind="sol", curve_sigs=len(sigs), curve_ok=sum(1 for s in sigs if s["ok"]),
                       curve_slots=len({s["slot"] for s in sigs if s["ok"]}),
                       life_s=(c["t"] - min(ts)) if ts else None, span_s=(max(ts) - min(ts)) if ts else None,
                       gap_s=(c["t"] - max(ts)) if ts else None)
            seen_pools.add(pool)
        with (store.folder / "census.jsonl").open("a") as f:
            f.write(json.dumps(row) + "\n")
        if (k + 1) % 10 == 0:
            log(f"  {k + 1}/{len(cands)} ({rpc.calls} requests)")
    log(f"census done, {rpc.calls} requests")


async def cycle(rpc: lp.Rpc, store: Store, agent: str, agent_rows: list[dict], row: dict, log=print) -> dict | None:
    """One farmed coin's whole cycle. Saved as <out>/cycles/<mint>.json."""
    mint, pool = row["mint"], row["pool"]
    out_path = store.folder / "cycles" / f"{mint}.json"
    if out_path.exists():
        return json.loads(out_path.read_text())
    out_path.parent.mkdir(exist_ok=True)
    curve_sigs = await get_sigs(rpc, store, mp.bonding_curve(mint), before=row["sig"])
    curve_txs = {}
    for s in sorted((s for s in curve_sigs if s["ok"]), key=lambda s: (s["slot"], s["idx"] or 0)):
        curve_txs[s["sig"]] = await get_tx(rpc, store, s["sig"], agent, mint)
    mig = next((s for s, r in curve_txs.items() if r and r["pool_create"]), None)
    if mig is None:
        log(f"  {mint[:8]}: no migration among its {len(curve_txs)} curve transactions, skipped")
        return None
    mig_row = curve_txs[mig]
    t0, s0, i0 = mig_row["t"], mig_row["slot"], mig_row["idx"] or 0
    if t0 is None:
        return None
    info = await rpc.call("getAccountInfo", [mint, {"encoding": "base64"}])
    program = ((info or {}).get("value") or {}).get("owner") or TOKEN_2022_PROGRAM
    anchor = next((a for a in agent_rows if a["t"] >= t0 + POOL_END_S + 30), None)
    if anchor is None:
        log(f"  {mint[:8]}: the buyback hasn't ended yet, skipped")
        return None
    pool_sigs = await get_sigs(rpc, store, pool, before=anchor["sig"], oldest_t=t0 - 5, max_pages=12)
    pool_sigs = [s for s in pool_sigs if s["slot"] is not None and (s["slot"], s["idx"] or 0) >= (s0, i0)]
    pool_sigs.sort(key=lambda s: (s["slot"], s["idx"] or 0))
    agent_set = {a["sig"] for a in agent_rows}
    agent_buys = [s for s in pool_sigs if s["ok"] and s["sig"] in agent_set]
    early = [s for s in pool_sigs if s["ok"] and s["sig"] != mig and s["slot"] - s0 <= EARLY_SLOTS
             and s["sig"] not in agent_set][:12]
    early_txs = {s["sig"]: await get_tx(rpc, store, s["sig"], agent, mint) for s in early}
    creator = next((r["signer"] for r in curve_txs.values() if r and "create" in " ".join(r["pump_ix"])), None)
    wallets = farm_wallets(curve_txs, early_txs, pool, creator)
    wallet_data = {}
    for w in wallets[:MAX_WALLETS]:
        ata = derive_ata(w, mint, program if program in (TOKEN_PROGRAM, TOKEN_2022_PROGRAM) else TOKEN_2022_PROGRAM)
        sigs = [s for s in await get_sigs(rpc, store, ata) if s["ok"]]
        sigs.sort(key=lambda s: (s["slot"] or 0, s["idx"] or 0))
        txs = {}
        # a wallet that airdrops dust to thousands (seen Nov 7) has 1,000+ token-account transactions: read its
        # first and last ones, and its balance now says whether it still holds
        picked = sigs if len(sigs) <= 2 * WALLET_TXS else sigs[:WALLET_TXS] + sigs[-WALLET_TXS:]
        for s in picked:
            txs[s["sig"]] = await get_tx(rpc, store, s["sig"], agent, mint, owner=w)
        try:
            bal = await rpc.call("getTokenAccountBalance", [ata])
            now_tok = int((((bal or {}).get("value") or {}).get("amount")) or 0)
        except RuntimeError:
            now_tok = 0                 # the account is closed: sold out, its rent taken back
        funder = None
        wsigs = await get_sigs(rpc, store, w, limit=FRESH_SIGS)
        if 0 < len(wsigs) < FRESH_SIGS:
            oldest = min(wsigs, key=lambda s: (s["slot"] or 0, s["idx"] or 0))
            ftx = await mp.patient(rpc, "getTransaction", [oldest["sig"], TX_OPTS], tries=4)
            if ftx:
                d = sol_deltas(ftx)
                payers = sorted(((v, k) for k, v in d.items() if v < 0 and k != w), key=lambda x: x[0])
                funder = {"sig": oldest["sig"], "t": oldest["t"], "from": payers[0][1] if payers else None,
                          "sol": -payers[0][0] / 1e9 if payers else None, "signer": lp.keys_of(ftx)[0][0]}
        wallet_data[w] = {"ata": ata, "ata_sigs": len(sigs), "txs": txs, "wallet_sigs": len(wsigs), "funder": funder,
                          "now_tok": now_tok}
    # the pool's whole life, newest first: how many transactions after the buyback, and when the last one landed
    life = await get_sigs(rpc, store, pool, limit=1000, oldest_t=t0 - 5, max_pages=LIFE_PAGES)
    life_ok = [x for x in life if x["ok"] and x["t"]]
    pool_life = {"sigs": len(life), "ok": len(life_ok), "complete": bool(life) and (life[-1]["t"] or 0) <= t0 + 1,
                 "last_t": max((x["t"] for x in life_ok), default=None),
                 "after_buyback_ok": sum(1 for x in life_ok if x["t"] > t0 + POOL_END_S)}
    # the pool now: its newest trade's reserves say how much SOL is still in it (an amount, not a price)
    newest = [s for s in await get_sigs(rpc, store, pool, limit=20) if s["ok"]]
    pool_now = None
    for s in sorted(newest, key=lambda s: (-(s["slot"] or 0), -(s["idx"] or 0)))[:3]:
        r = await get_tx(rpc, store, s["sig"], agent, mint)
        t = next((t for t in (r or {}).get("trades") or [] if t["kind"] == "pool" and t["pool"] == pool), None)
        if t:
            pool_now = {"t": r["t"], "sol": (t["pool_sol"] + (t["pool_dq"] if t["buy"] else -t["pool_dq"])) / 1e9,
                        "tok": t["pool_tok"] - t["tok"] if t["buy"] else t["pool_tok"] + t["tok"]}
            break
    data = {"mint": mint, "pool": pool, "t0": t0, "s0": s0, "i0": i0, "day": day_of(t0), "creator": creator,
            "migration": {"sig": mig, "signer": mig_row["signer"], "jito": mig_row["jito"], "idx": i0},
            "curve_txs": curve_txs, "early_txs": early_txs, "agent_buys": agent_buys, "pool_sigs_n": len(pool_sigs),
            "pool_ok_n": sum(1 for s in pool_sigs if s["ok"]), "wallets": wallet_data, "program": program,
            "pool_now": pool_now, "pool_life": pool_life, "read_at": time.time(), "pre_cutoff": t0 < CUTOFF}
    if data["pre_cutoff"]:
        # prices only for coins created before the blinding cutoff: the agent's first buy, the one nearest 300 s
        # and the last one give the pool's price before each (their events carry the reserves)
        picks = {}
        if agent_buys:
            picks["first"] = agent_buys[0]
            picks["t300"] = min(agent_buys, key=lambda s: abs((s["t"] or 0) - t0 - 300))
            picks["last"] = agent_buys[-1]
            picks["t30"] = min(agent_buys, key=lambda s: abs((s["t"] or 0) - t0 - 30))
        data["agent_txs"] = {k: await get_tx(rpc, store, s["sig"], agent, mint) for k, s in picks.items()}
    out_path.write_text(json.dumps(data))
    log(f"  {mint[:8]} ({data['day']}): {len(curve_txs)} curve tx, {len(agent_buys)} agent buys, "
        f"{len(wallets)} farm wallets, {rpc.calls} requests")
    return data


def farm_wallets(curve_txs: dict, early_txs: dict, pool: str, creator: str | None) -> list[str]:
    """The curve's buyers, the big buyers of the pool's first slots and the creator, biggest SOL first."""
    sol: Counter = Counter()
    for r in curve_txs.values():
        for t in (r or {}).get("trades") or []:
            if t["kind"] == "curve" and t["buy"]:
                sol[t["user"]] += t["sol"] / 1e9
    for r in early_txs.values():
        for t in (r or {}).get("trades") or []:
            if t["kind"] == "pool" and t["buy"] and t["pool"] == pool and t["sol"] / 1e9 >= BIG_BUY_SOL:
                sol[t["user"]] += t["sol"] / 1e9
    if creator and creator not in sol:
        sol[creator] = 0.0
    return [w for w, _ in sol.most_common()]


async def cycles(rpc: lp.Rpc, store: Store, days: set[str] | None, mints: set[str] | None, n: int,
                 log=print) -> None:
    agent = await agent_of(rpc)
    agent_rows = load_index(store.folder)
    rows = [r for r in load_census(store.folder) if classify(r) == "farmed"
            and (days is None or r["day"] in days) and (mints is None or r["mint"] in mints)]
    rows.sort(key=lambda r: -r["t"])
    done = 0
    for r in rows:
        if done >= n:
            break
        try:
            if await cycle(rpc, store, agent, agent_rows, r, log) is not None:
                done += 1
        except RuntimeError as exc:
            log(f"  {r['mint'][:8]}: skipped ({exc})")
    log(f"{done} cycles, {rpc.calls} requests")


async def flows(rpc: lp.Rpc, store: Store, mints: set[str] | None, per_coin: int, log=print) -> None:
    """Who else traded a farmed coin's pool: every k-th successful pool transaction over the pool's whole life
    (the cycle's cached signature pages), read and summed by side for wallets outside the farm and the agent, scaled
    by k. Amounts and counts only. Saved into the cycle file as "flows"."""
    agent = await agent_of(rpc)
    folder = store.folder / "cycles"
    for f in sorted(folder.glob("*.json")):
        c = json.loads(f.read_text())
        if (mints and c["mint"] not in mints) or c.get("flows"):
            continue
        key = f"{c['pool']}||1000|{LIFE_PAGES}"
        life = [x for x in store.sigs.get(key, []) if x["ok"] and x["t"] and x["t"] >= c["t0"]]
        if not life:
            continue
        life.sort(key=lambda x: (x["slot"] or 0, x["idx"] or 0))
        k = max(1, len(life) // per_coin)
        picked = life[::k]
        farm = set(c["wallets"]) | {c["creator"]}
        out = {"k": k, "read": 0, "out_buy_sol": 0.0, "out_sell_sol": 0.0, "out_buys": 0, "out_sells": 0,
               "out_wallets": set(), "farm_buy_sol": 0.0, "farm_sell_sol": 0.0, "agent_sol": 0.0,
               "by_hour": defaultdict(lambda: [0.0, 0.0])}
        for x in picked:
            r = await get_tx(rpc, store, x["sig"], agent, c["mint"])
            if not r:
                continue
            out["read"] += 1
            h = int((r["t"] - c["t0"]) // 3600)
            for t in r["trades"]:
                if t["kind"] != "pool" or t["pool"] != c["pool"]:
                    continue
                sol = t["sol"] / 1e9
                if r["agent"]:
                    out["agent_sol"] += sol
                elif t["user"] in farm:
                    out["farm_buy_sol" if t["buy"] else "farm_sell_sol"] += sol
                else:
                    out["out_buy_sol" if t["buy"] else "out_sell_sol"] += sol
                    out["out_buys" if t["buy"] else "out_sells"] += 1
                    out["out_wallets"].add(t["user"])
                    out["by_hour"][h][0 if t["buy"] else 1] += sol
        out["out_wallets"] = len(out["out_wallets"])
        out["by_hour"] = {str(h): [round(a, 2), round(b, 2)] for h, (a, b) in sorted(out["by_hour"].items())}
        c["flows"] = out
        f.write_text(json.dumps(c))
        log(f"  {c['mint'][:8]}: {out['read']} of {len(life)} pool transactions read (every {k}th): outsiders "
            f"bought ~{out['out_buy_sol'] * k:.0f} SOL, sold ~{out['out_sell_sol'] * k:.0f} ({rpc.calls} requests)")


# ---- analysis (pure) ------------------------------------------------------------------------------------------------

def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return (0.0, 1.0)
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (max(0.0, c - h), min(1.0, c + h))


def daily_table(index_rows: list[dict], census_rows: list[dict], buys_per_pool: float = 29.0) -> list[dict]:
    """Per UTC day: the agent's buys (so boosted pools ~ buys / 29), the census's farmed share with its interval,
    and the BOOST SOL that went to farmed pools (pools x share x 17.58)."""
    buys: Counter = Counter(day_of(r["t"]) for r in index_rows if r["ok"])
    days = sorted(set(buys) | {r["day"] for r in census_rows})
    out = []
    for day in days:
        rows = [r for r in census_rows if r["day"] == day and r.get("kind") == "sol"]
        farmed = sum(1 for r in rows if classify(r) == "farmed")
        pools = buys[day] / buys_per_pool
        share = farmed / len(rows) if rows else None
        lo, hi = wilson(farmed, len(rows)) if rows else (None, None)
        out.append({"day": day, "agent_buys": buys[day], "pools": round(pools, 1), "checked": len(rows),
                    "farmed": farmed, "share": share, "lo": lo, "hi": hi,
                    "farmed_pools": round(pools * share, 1) if share is not None else None,
                    "farm_sol": round(pools * share * BOOST_SOL, 1) if share is not None else None,
                    "farm_sol_lo": round(pools * lo * BOOST_SOL, 1) if share is not None else None,
                    "farm_sol_hi": round(pools * hi * BOOST_SOL, 1) if share is not None else None})
    return out


def agent_count_before(agent_buys: list[dict], slot: int, idx: int) -> int:
    """How many of the agent's buys had landed before (slot, idx)."""
    return sum(1 for a in agent_buys if (a["slot"], a["idx"] or 0) < (slot, idx))


def cycle_summary(c: dict) -> dict:
    """One farm cycle, mechanism only: wallets, SOL in by leg, sells (when, against which agent buy), net SOL."""
    pool, t0, s0 = c["pool"], c["t0"], c["s0"]
    agent_buys = sorted(c["agent_buys"], key=lambda s: (s["slot"], s["idx"] or 0))
    curve_in = sum(t["sol"] for r in c["curve_txs"].values() for t in (r or {}).get("trades") or []
                   if t["kind"] == "curve" and t["buy"]) / 1e9
    curve_buy_slots = sorted({r["slot"] for r in c["curve_txs"].values() if r
                              and any(t["kind"] == "curve" and t["buy"] for t in r["trades"])})
    wallets = c["wallets"]
    wallet_set = set(wallets)
    early_buys = [t for r in c["early_txs"].values() for t in (r or {}).get("trades") or []
                  if t["kind"] == "pool" and t["buy"] and t["pool"] == pool]
    farm_early = [t for t in early_buys if t["user"] in wallet_set]
    pool_in = sum(t["sol"] for t in farm_early) / 1e9
    sells, buys_later, transfers_out = [], 0.0, 0
    tok_left_total, tok_bought, fees, now_tok = 0, 0, 0.0, 0
    for r in list(c["curve_txs"].values()) + list(c["early_txs"].values()):
        for t in (r or {}).get("trades") or []:
            if t["user"] in wallet_set and t["buy"]:
                fees += (t["sol"] - t["net"] if t["kind"] == "curve" else t.get("fee", 0)) / 1e9
    for w, d in wallets.items():
        last_left = None
        now_tok += d.get("now_tok") or 0
        for sig, r in sorted(d["txs"].items(), key=lambda kv: ((kv[1] or {}).get("slot") or 0,
                                                               (kv[1] or {}).get("idx") or 0)):
            if not r:
                continue
            if r.get("tok_left") is not None:
                last_left = r["tok_left"]
            for t in r["trades"]:
                if t["user"] != w:
                    continue
                if t["buy"]:
                    tok_bought += t["tok"]
                    if t["kind"] == "pool" and sig not in c["early_txs"]:
                        buys_later += t["sol"] / 1e9
                elif t["kind"] == "pool" and t["pool"] == pool:
                    fees += t.get("fee", 0) / 1e9
                    sells.append({"w": w, "t": (r["t"] or 0) - t0, "slot": r["slot"] - s0, "sol": t["sol"] / 1e9,
                                  "tok": t["tok"], "k": agent_count_before(agent_buys, r["slot"], r["idx"] or 0),
                                  "same_slot_as_agent": any(a["slot"] == r["slot"] for a in agent_buys)})
            moved = (r.get("tok_moves") or {}).get(w, 0)
            if moved < 0 and not any(t["user"] == w and not t["buy"] for t in r["trades"]):
                transfers_out += 1
        if last_left is not None:
            tok_left_total += last_left
    sold = sum(s["sol"] for s in sells)
    sold_tok = sum(s["tok"] for s in sells)
    n_agent = len(agent_buys)
    first_sell = min(sells, key=lambda s: s["t"]) if sells else None
    last_sell = max(sells, key=lambda s: s["t"]) if sells else None
    mig = c["migration"]
    return {"mint": c["mint"], "day": c["day"], "t0": t0, "pre_cutoff": c["pre_cutoff"], "creator": c["creator"],
            "migration_by_creator": mig["signer"] == c["creator"], "migration_jito": mig["jito"],
            "curve_tx": len(c["curve_txs"]), "curve_buy_slots": len(curve_buy_slots),
            "curve_span_slots": (max(curve_buy_slots) - min(curve_buy_slots)) if curve_buy_slots else None,
            "mig_after_curve_slots": s0 - max(curve_buy_slots) if curve_buy_slots else None,
            "wallets": len(wallets), "curve_in_sol": round(curve_in, 3), "pool_in_sol": round(pool_in, 3),
            "pool_in_slot": min((r["slot"] - s0 for r in c["early_txs"].values() if r
                                 and any(t["user"] in wallet_set and t["buy"] for t in r["trades"])), default=None),
            "later_buys_sol": round(buys_later, 3), "in_sol": round(curve_in + pool_in + buys_later, 3),
            "agent_buys": n_agent, "agent_last_s": (agent_buys[-1]["t"] - t0) if agent_buys else None,
            "sells": len(sells), "sold_sol": round(sold, 3),
            "net_sol": round(sold - curve_in - pool_in - buys_later, 3),
            "sold_tok_share": (sold_tok / tok_bought) if tok_bought else None,
            "left_tok_share": (tok_left_total / tok_bought) if tok_bought else None,
            "first_sell_s": first_sell["t"] if first_sell else None,
            "last_sell_s": last_sell["t"] if last_sell else None,
            "first_sell_k": first_sell["k"] if first_sell else None,
            "last_sell_k": last_sell["k"] if last_sell else None,
            "sells_before_last_agent": sum(1 for s in sells if s["k"] < n_agent),
            "sold_before_last_agent_sol": round(sum(s["sol"] for s in sells if s["k"] < n_agent), 3),
            "sold_before_300_sol": round(sum(s["sol"] for s in sells if s["t"] < 294), 3),
            "sells_same_slot_as_agent": sum(1 for s in sells if s["same_slot_as_agent"]),
            "transfers_out": transfers_out, "fees_sol": round(fees, 3),
            "now_tok_share": (now_tok / tok_bought) if tok_bought else None,
            "pool_sol_now": (c.get("pool_now") or {}).get("sol"),
            "pool_now_age_h": ((c.get("read_at", 0) - (c.get("pool_now") or {}).get("t", 0)) / 3600)
            if c.get("pool_now") else None,
            "ata_sigs": {w[:6]: d.get("ata_sigs") for w, d in wallets.items()},
            "pool_life": c.get("pool_life"),
            "flows": {k: (round(v * c["flows"]["k"], 1) if isinstance(v, float) else v)
                      for k, v in c["flows"].items() if k != "by_hour"} if c.get("flows") else None,
            "funders": sorted({(d["funder"] or {}).get("from") or "?" for d in wallets.values()}),
            "pool_tx": c["pool_sigs_n"], "sells_detail": sorted(sells, key=lambda s: s["t"])}


def price(t: dict) -> float:
    """The pool's price (SOL a token, raw units) before a PumpSwap trade, the buyback's virtual SOL included."""
    return (t["pool_sol"] + BOOST_SOL * 1e9) / t["pool_tok"]


def price_after(t: dict) -> float:
    sol = t["pool_sol"] + (t["pool_dq"] if t["buy"] else -t["pool_dq"])
    tok = t["pool_tok"] - t["tok"] if t["buy"] else t["pool_tok"] + t["tok"]
    return (sol + BOOST_SOL * 1e9) / tok


def prices(c: dict) -> dict | None:
    """Prices of one farmed coin, ONLY before the blinding cutoff: the graduation price, the price after the farm's
    post-migration buy (where a copy trade would buy), the pool's price before the agent's buys nearest 30 s, 300 s
    and its last, and the farm's own average sale price."""
    if c["t0"] >= CUTOFF:
        raise ValueError("blinding: no prices for coins created at or after 2026-10-17 00:00 UTC")
    pool = c["pool"]
    wallet_set = set(c["wallets"])
    early = sorted(((r["slot"], r["idx"] or 0, t) for r in c["early_txs"].values() for t in (r or {}).get("trades")
                    or [] if t["kind"] == "pool" and t["pool"] == pool), key=lambda x: (x[0], x[1]))
    if not early:
        return None
    p_grad = price(early[0][2])
    farm_buys = [t for _, _, t in early if t["buy"] and t["user"] in wallet_set]
    if not farm_buys:
        return None
    # the farm's buy may be several transactions; the copy trade buys after the last of them
    after = max(((r["slot"], r["idx"] or 0, t) for r in c["early_txs"].values() for t in (r or {}).get("trades")
                 or [] if t in farm_buys), key=lambda x: (x[0], x[1]))[2]
    p_entry = price_after(after)
    out = {"mint": c["mint"], "day": c["day"], "p_grad": p_grad, "p_entry": p_entry,
           "entry_over_grad": p_entry / p_grad - 1, "farm_avg_buy": sum(t["sol"] for t in farm_buys)
           / sum(t["tok"] for t in farm_buys)}
    for k, r in (c.get("agent_txs") or {}).items():
        t = next((t for t in (r or {}).get("trades") or [] if t["kind"] == "pool" and t["buy"]), None)
        if t:
            out[f"p_{k}"] = price(t)
            out[f"ret_{k}"] = price(t) / p_entry - 1
            out[f"ret_{k}_from_grad"] = price(t) / p_grad - 1
    sells = [t for d in c["wallets"].values() for r in d["txs"].values() for t in (r or {}).get("trades") or []
             if t["kind"] == "pool" and not t["buy"] and t["pool"] == pool and t["user"] in wallet_set]
    if sells:
        out["farm_avg_sell"] = sum(t["sol"] for t in sells) / sum(t["tok"] for t in sells)
        out["farm_sell_over_entry"] = out["farm_avg_sell"] / p_entry - 1
    return out


def mean_ci(xs: list[float]) -> dict:
    n = len(xs)
    if n == 0:
        return {"n": 0}
    m = statistics.mean(xs)
    sd = statistics.stdev(xs) if n > 1 else 0.0
    h = 1.96 * sd / math.sqrt(n) if n > 1 else float("nan")
    return {"n": n, "mean": m, "lo": m - h, "hi": m + h, "median": statistics.median(xs), "min": min(xs),
            "max": max(xs), "positive": sum(1 for x in xs if x > 0)}


def operators(summaries: list[dict], cycles_: list[dict]) -> dict:
    """How many farms: coins grouped by a shared funder, creator or pool buyer, and the recurring amounts."""
    by_funder: dict[str, set] = defaultdict(set)
    by_creator: dict[str, set] = defaultdict(set)
    by_wallet: dict[str, set] = defaultdict(set)
    by_recipient: dict[str, set] = defaultdict(set)
    for c in cycles_:
        if c["creator"]:
            by_creator[c["creator"]].add(c["mint"])
        for w, d in c["wallets"].items():
            by_wallet[w].add(c["mint"])
            for r in d.get("txs", {}).values():          # wallets the farm hands tokens to (airdrop sets repeat)
                for o, dv in (r or {}).get("tok_moves", {}).items():
                    if dv > 0 and o not in c["wallets"] and o != c["pool"]:
                        by_recipient[o].add(c["mint"])
            f = (d.get("funder") or {}).get("from")
            if f:
                by_funder[f].add(c["mint"])
    # union-find over coins sharing any funder, creator or wallet
    parent = {c["mint"]: c["mint"] for c in cycles_}

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for groups in (by_funder, by_creator, by_wallet, by_recipient):
        for mints in groups.values():
            ms_ = sorted(mints)
            for m in ms_[1:]:
                parent[find(m)] = find(ms_[0])
    clusters: dict[str, list] = defaultdict(list)
    for m in parent:
        clusters[find(m)].append(m)
    return {"coins": len(cycles_), "clusters": sorted((len(v) for v in clusters.values()), reverse=True),
            "funders_shared": {f[:8]: len(v) for f, v in by_funder.items() if len(v) > 1},
            "creators_repeat": {k[:8]: len(v) for k, v in by_creator.items() if len(v) > 1},
            "wallets_repeat": {k[:8]: len(v) for k, v in by_wallet.items() if len(v) > 1},
            "recipients_shared": sum(1 for v in by_recipient.values() if len(v) > 1),
            "recipients_seen": len(by_recipient),
            "curve_in_sol": Counter(round(s["curve_in_sol"]) for s in summaries),
            "pool_in_sol": Counter(round(s["pool_in_sol"]) for s in summaries),
            "wallets_per_coin": Counter(s["wallets"] for s in summaries),
            "migration_jito": Counter(s["migration_jito"] for s in summaries),
            "migration_by_creator": Counter(s["migration_by_creator"] for s in summaries)}


def analyse(folder: Path) -> dict:
    index_rows = load_index(folder)
    census_rows = load_census(folder)
    cyc = [json.loads(f.read_text()) for f in sorted((folder / "cycles").glob("*.json"))] \
        if (folder / "cycles").exists() else []
    sums = [cycle_summary(c) for c in cyc]
    sol_rows = [r for r in census_rows if r.get("kind") == "sol"]
    counts = sorted(r["curve_sigs"] for r in sol_rows)
    res: dict[str, Any] = {
        "index": {"buys": sum(1 for r in index_rows if r["ok"]), "first": day_of(index_rows[0]["t"]) if index_rows
                  else None, "last": day_of(index_rows[-1]["t"]) if index_rows else None},
        "census": {"checked": len(sol_rows), "farmed": sum(1 for r in sol_rows if classify(r) == "farmed"),
                   "curve_sigs_hist": dict(Counter(_sig_bucket(n) for n in counts)),
                   "farmed_life_s_p50": lp.pctl([r["life_s"] for r in sol_rows if classify(r) == "farmed"
                                                 and r["life_s"] is not None], 50),
                   "organic_life_s_p50": lp.pctl([r["life_s"] for r in sol_rows if classify(r) == "organic"
                                                  and r["life_s"] is not None], 50)},
        "daily": daily_table(index_rows, census_rows),
        "cycles": [{k: v for k, v in s.items() if k != "sells_detail"} for s in sums],
        "operators": operators(sums, cyc),
    }
    pre = [c for c in cyc if c["pre_cutoff"]]
    pr = [p for p in (prices(c) for c in pre) if p]
    keys = [k for k in ("entry_over_grad", "ret_first", "ret_t30", "ret_t300", "ret_last", "ret_t300_from_grad",
                        "farm_sell_over_entry") if any(k in p for p in pr)]
    res["prices_pre_cutoff"] = {"coins": len(pr), **{k: mean_ci([p[k] for p in pr if k in p]) for k in keys},
                                "rows": pr}
    return res


def _sig_bucket(n: int) -> str:
    for lo, hi in ((0, 20), (20, 60), (60, 200), (200, 1000), (1000, 10 ** 9)):
        if lo <= n < hi:
            return f"{lo}-{hi}" if hi < 10 ** 9 else f"{lo}+"
    return "?"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("mode", choices=("index", "census", "cycle", "flows", "analyse"))
    ap.add_argument("--rpc", default=lp.PUBLIC_RPC, help="a read-only RPC (never printed)")
    ap.add_argument("--rate", type=float, default=0.29, help="requests a second")
    ap.add_argument("--out", default="data/farm")
    ap.add_argument("--since", type=float, default=None, help="index: unix time to page back to")
    ap.add_argument("--per-day", type=int, default=16)
    ap.add_argument("--days", default=None, help="comma-separated UTC days (YYYY-MM-DD)")
    ap.add_argument("--mints", default=None, help="comma-separated mints (cycle)")
    ap.add_argument("--n", type=int, default=6, help="cycle: coins to read")
    a = ap.parse_args()
    folder = Path(a.out)
    days = set(a.days.split(",")) if a.days else None
    if a.mode == "analyse":
        res = analyse(folder)
        text = json.dumps(res, indent=1, default=str)
        (folder / "summary.json").write_text(text)
        print(text)
        return

    async def go() -> None:
        async with httpx.AsyncClient(timeout=60) as client:
            rpc = lp.Rpc(client, a.rpc, gap_s=1.0 / a.rate)
            log = lambda m: print(m, flush=True)  # noqa: E731
            if a.mode == "index":
                await index(rpc, folder, a.since if a.since is not None else time.time() - 3 * 86400, log)
            elif a.mode == "census":
                await census(rpc, Store(folder), a.per_day, days, log)
            elif a.mode == "flows":
                await flows(rpc, Store(folder), set(a.mints.split(",")) if a.mints else None, a.n, log)
            else:
                await cycles(rpc, Store(folder), days, set(a.mints.split(",")) if a.mints else None, a.n, log)
    asyncio.run(go())


if __name__ == "__main__":
    main()
