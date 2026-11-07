"""Sandwiches, snipers and the buyback's company on BOOST coins, read-only from the public RPC (Nov 6,
research/MEV_SNIPERS_NOV06.md).

Nothing here signs or sends. Every call is a read on the public RPC (or --rpc) at --rate requests a second.

MODES
  collect  find recent boosted SOL pools in the buyback agent's history (the authority in PumpSwap's GlobalConfig),
           then for each pool its signatures from before its creation to ~380 s after, and every successful one read
           (getTransaction) in three windows: the creation's first 3 s; the slots from 2 before to 10 after each agent
           buy of 0-40 s and 240-360 s; and 280-320 s after the creation (our sale lands 294-306 s); and the coin's
           bonding curve: every successful transaction in the 120 s before the migration (where our buy lands).
           Resumes from --out (tx_cache.jsonl keeps every read).
  census   only the first check, on --pools boosted pools spread over the window: was the coin's curve a climb, or
           created and bought out at once ("instant"; two requests a pool)
  analyse  the tables: multi-slot sandwiches by trade size on curve buys and pool sales (a wallet's trade and its
           opposite trade of about the same tokens within 12 slots, other wallets' same-way trades in between at a
           worse price); what lands around each agent buy (front-runs, same-slot and next-slot sellers); the
           creation's first seconds (snipers); which leaders the sandwiches landed with.

BLINDING (ideas.md section 1): mechanism only: who traded, sizes, slots, positions in the block, fees, tips, single
trades' price impact. Nothing here prices a buy against a later sale, so no BOOST-rule outcome is computed.

Run: python research/mev_probe.py collect --out data/mev --pools 12 --hours 8      (or --start/--end unix times)
     python research/mev_probe.py analyse --out data/mev
The URL in --rpc is never printed.
"""

from __future__ import annotations

import argparse
import asyncio
import base64
import hashlib
import json
import statistics
import struct
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

import base58
import httpx

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import cost_audit as ca  # noqa: E402
import landing_probe as lp  # noqa: E402
import margin_study as ms  # noqa: E402

from memebot.constants import PUMP_AMM_PROGRAM, PUMP_PROGRAM  # noqa: E402
from memebot.data.pumpswap_config import decode_config, global_config_address  # noqa: E402

TX_OPTS = {"encoding": "json", "maxSupportedTransactionVersion": 1, "commitment": "confirmed"}
CREATE_S = 3.0             # the creation's first seconds, read in full
AGENT_SLOTS = (-2, 10)     # around each agent buy, read in full
AGENT_READ_S = ((0.0, 40.0), (240.0, 360.0))   # the agent buys read so (its first ones, and ours to sell into)
SALE_S = (280.0, 320.0)    # read in full: our sale's window (294-306 s)
CURVE_S = 120.0            # the curve's last seconds before the migration, read in full
POOL_END_S = 380.0
EDGE_S = 3.0               # a victim counts only this far inside a fully read window (both legs fall inside)
WIDE_SLOTS = 12            # a sandwich's legs at most this many slots apart (three leader turns, ~2.6 s)
MATCH = 0.10               # the closing leg moves the opening leg's tokens within 10%
CORE_MATCH = 0.01          # ...within 1% for the "core" pattern (with a profit and an opening leg of 0.01 SOL+)
CORE_FRONT_SOL = 0.01
SNIPE_SLOTS = 10           # round trips opened this soon after the creation are snipes, not sandwiches
BOOST_SOL = 17.584505      # the buyback's virtual SOL in the pool's price (research/BOOST_MONITOR_OCT26.md)
SIZES = (0.0, 0.01, 0.05, 0.1, 0.2, 0.5, 1.0, 3.0, float("inf"))
BASE_PROGRAMS = {PUMP_PROGRAM, PUMP_AMM_PROGRAM, lp.COMPUTE_BUDGET, lp.SYSTEM,
                 "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA", "TokenzQdBNbLqP5VEhdkAS6EPFLC1PHnBqCXEpPxuEb",
                 "ATokenGPvbdGVxr1b2hvZbsiqW5xWH25efTNsLJA8knL", "MemoSq4gqABAXKb96qnH8TysNcWxMyWCqXgDLGmfcHr",
                 "Memo1UhkJRfHyvLMcVucJwxXeuD728EqVDDwQDxFMNo", "pfeeUxB6jkeY1Hxd7CsFCAjcbHA9rWtchMGdZ6VojVZ"}


def _disc(name: str) -> bytes:
    return hashlib.sha256(f"global:{name}".encode()).digest()[:8]


PUMP_IX = {_disc("buy"): "buy", _disc("buy_exact_sol_in"): "buy_exact_sol_in", _disc("sell"): "sell"}
JUPITER_V6 = "JUP6LkbZbjS1jKKwapdHNy74zcZ3tLUZoi5QNyVTaV4"
# Jupiter v6 exact-in swaps (memebot/execution/route_build.py): v1 ends in in, quoted out, slippage_bps u16, fee u8;
# v2 starts (after shared's u8 id) with in, quoted out, slippage_bps u16
JUP_V1 = {_disc("route"), _disc("shared_accounts_route")}
JUP_V2_AT = {_disc("route_v2"): 8, _disc("shared_accounts_route_v2"): 9}
AMM_IX = {_disc("buy"): "buy", _disc("buy_exact_quote_in"): "buy_exact_quote_in", _disc("sell"): "sell",
          _disc("boost_buy_and_burn"): "boost_buy_and_burn"}


def pctl(xs, q):
    return lp.pctl(list(xs), q)


def bucket(sol: float) -> str:
    for lo, hi in zip(SIZES, SIZES[1:]):
        if lo <= sol < hi:
            return f"{lo:g}-{hi:g}" if hi != float("inf") else f"{lo:g}+"
    return "?"


# ---- one transaction, reduced to what the tables need (pure) --------------------------------------------------------

def program_ixs(tx: dict, keys: list[str]) -> list[tuple[str, bytes, bool]]:
    """(program, data, top level?) of every instruction, top level and inner."""
    msg = (tx.get("transaction") or {}).get("message") or {}
    out = []
    groups = [(msg.get("instructions") or [], True)]
    groups += [(g.get("instructions") or [], False) for g in (tx.get("meta") or {}).get("innerInstructions") or []]
    for ixs, top in groups:
        for ix in ixs:
            i = ix.get("programIdIndex")
            if i is None or i >= len(keys):
                continue
            try:
                data = base58.b58decode(ix.get("data") or "")
            except ValueError:
                data = b""
            out.append((keys[i], data, top))
    return out


def _u64(raw: bytes, off: int) -> int:
    return struct.unpack_from("<Q", raw, off)[0] if len(raw) >= off + 8 else 0


def amm_trades(tx: dict) -> list[dict]:
    """PumpSwap Buy/SellEvents: side, user, the user's SOL (fees in), tokens, the pool's reserves before the trade and
    the user's limit (max SOL in for a buy, min SOL out for a sale)."""
    out = []
    for raw in ca.payloads(tx):
        if raw[:8] not in (ms.BUY_EVENT, ms.SELL_EVENT) or len(raw) < 184:
            continue
        out.append({"kind": "pool", "buy": raw[:8] == ms.BUY_EVENT, "tok": _u64(raw, 16), "limit": _u64(raw, 24),
                    "pool_tok": _u64(raw, 48), "pool_sol": _u64(raw, 56), "gross": _u64(raw, 64),
                    "sol": _u64(raw, 112), "pool": ca._pk(raw, 120), "user": ca._pk(raw, 152)})
    return out


def curve_trades(tx: dict) -> list[dict]:
    """pump.fun TradeEvents: side, user, the user's SOL (fees in buying, out selling), tokens, virtual SOL after."""
    out = []
    for e in ca.pump_events(tx):
        fee = e["fee"] + e["creator_fee"]
        out.append({"kind": "curve", "mint": e["mint"], "buy": e["is_buy"], "user": e["user"], "tok": e["tokens_raw"],
                    "net": e["sol_raw"], "sol": e["sol_raw"] + fee if e["is_buy"] else e["sol_raw"] - fee,
                    "v_sol": e["v_sol"]})
    return out


def jupiter_slippage(tx: dict, keys: list[str]) -> int | None:
    """The slippage_bps a Jupiter v6 swap enforces on-chain (what every reader of the transaction can see)."""
    for prog, data, _ in program_ixs(tx, keys):
        if prog != JUPITER_V6 or len(data) < 27:
            continue
        if data[:8] in JUP_V2_AT:
            return struct.unpack_from("<H", data, JUP_V2_AT[data[:8]] + 16)[0]
        if data[:8] in JUP_V1:
            return struct.unpack_from("<H", data, len(data) - 3)[0]
    return None


def limits(tx: dict, keys: list[str]) -> dict[str, Any]:
    """The pump.fun and PumpSwap instructions' names and their limit arguments (first match each)."""
    out: dict[str, Any] = {}
    for prog, data, _ in program_ixs(tx, keys):
        table = PUMP_IX if prog == PUMP_PROGRAM else AMM_IX if prog == PUMP_AMM_PROGRAM else None
        if not table or len(data) < 24 or data[:8] not in table:
            continue
        side = "curve" if prog == PUMP_PROGRAM else "pool"
        out.setdefault(side, {"ix": table[data[:8]], "a": _u64(data, 8), "b": _u64(data, 16)})
    return out


def headroom(trade: dict, lim: dict | None) -> float | None:
    """How far the trade could have filled worse before its own limit refused it, as a share of what it got (an
    indication of its slippage setting; None when unknown)."""
    if not lim:
        return None
    ix, b = lim["ix"], lim["b"]
    try:
        if trade["kind"] == "pool":
            if trade["buy"]:
                return trade["limit"] / trade["sol"] - 1 if ix == "buy" and trade["sol"] else (
                    1 - b / trade["tok"] if trade["tok"] else None)
            return 1 - trade["limit"] / trade["sol"] if trade["sol"] else None
        if ix == "buy":
            return b / trade["sol"] - 1 if trade["sol"] else None
        if ix == "buy_exact_sol_in":
            return 1 - b / trade["tok"] if trade["tok"] else None
        return 1 - b / trade["sol"] if ix == "sell" and trade["sol"] > 0 else None
    except (ZeroDivisionError, KeyError):
        return None


def reduce(tx: dict, agent: str) -> dict[str, Any]:
    """One landed transaction: its place, signer, landing costs, apps (top-level programs), trades and limits."""
    keys, _ = lp.keys_of(tx)
    row = lp.tx_row(tx, agent)
    lim = limits(tx, keys)
    trades = curve_trades(tx) + amm_trades(tx)
    jup = jupiter_slippage(tx, keys)
    for t in trades:
        h = jup / 1e4 if jup is not None else headroom(t, lim.get(t["kind"]))
        t["headroom"] = round(h, 5) if h is not None else None
        t["jup_bps"] = jup
    apps = sorted({p for p, _, top in program_ixs(tx, keys) if top and p not in BASE_PROGRAMS})
    agent_ix = None
    for prog, data, _ in program_ixs(tx, keys):
        if prog == PUMP_AMM_PROGRAM and data[:8] == _disc("boost_buy_and_burn"):
            got = next((t["tok"] for t in trades if t["kind"] == "pool" and t["buy"]), None)
            agent_ix = {"quote_in": _u64(data, 8), "min_base": _u64(data, 16), "tok": got}
    return {"slot": tx.get("slot"), "idx": tx.get("transactionIndex"), "t": tx.get("blockTime"),
            "signer": row["signer"], "agent": row["agent"], "failed": row["failed"],
            "prio": row["priority_lamports"], "cu_limit": row["cu_limit"], "jito": row["jito_tip"],
            "helius": row["helius_tip"], "other_tip": row["other_relay_tip"], "apps": apps, "trades": trades,
            "agent_ix": agent_ix, "logs_create": any("CreatePool" in (m or "") for m in
                                                     (tx.get("meta") or {}).get("logMessages") or [])}


def bonding_curve(mint: str) -> str:
    from solders.pubkey import Pubkey

    pda, _ = Pubkey.find_program_address([b"bonding-curve", bytes(Pubkey.from_string(mint))],
                                         Pubkey.from_string(PUMP_PROGRAM))
    return str(pda)


# ---- collecting -----------------------------------------------------------------------------------------------------

async def patient(rpc: lp.Rpc, method: str, params: list, tries: int = 6):
    """The public RPC limits getSignaturesForAddress on its own (429 "for a specific RPC call"): wait it out."""
    for k in range(tries):
        try:
            return await rpc.call(method, params)
        except RuntimeError:
            if k == tries - 1:
                raise
            await asyncio.sleep(10.0 * (k + 1))


async def sig_pages(rpc: lp.Rpc, address: str, before: str | None, oldest_t: float, max_pages: int = 12) -> list[dict]:
    """getSignaturesForAddress from `before` back to `oldest_t` (or the start of the address's history)."""
    out: list[dict] = []
    for _ in range(max_pages):
        opts: dict[str, Any] = {"limit": 1000}
        if before:
            opts["before"] = before
        page = await patient(rpc, "getSignaturesForAddress", [address, opts]) or []
        out += page
        if len(page) < 1000 or (page[-1].get("blockTime") or 0) < oldest_t:
            break
        before = page[-1]["signature"]
    return out


def slim(s: dict) -> dict:
    return {"sig": s["signature"], "slot": s.get("slot"), "idx": s.get("transactionIndex"), "t": s.get("blockTime"),
            "ok": s.get("err") is None}


class Cache:
    """Every reduced transaction, one JSON line each (a stopped run resumes without reading them again)."""

    def __init__(self, folder: Path) -> None:
        self.path = folder / "tx_cache.jsonl"
        self.rows: dict[str, Any] = {}
        if self.path.exists():
            for line in self.path.read_text().splitlines():
                try:
                    self.rows.update(json.loads(line))
                except ValueError:
                    pass

    def put(self, sig: str, row: Any) -> None:
        self.rows[sig] = row
        with self.path.open("a") as f:
            f.write(json.dumps({sig: row}) + "\n")


CACHE: Cache | None = None
WORKERS = 2                # requests in flight (the Rpc spaces their starts by 1 / rate)


async def read_txs(rpc: lp.Rpc, sigs: list[str], agent: str, have: dict, log, label: str) -> None:
    todo = [s for s in sigs if s not in have]
    cached = [s for s in todo if CACHE is not None and s in CACHE.rows]
    for s in cached:
        have[s] = CACHE.rows[s]
    todo = [s for s in todo if s not in have]
    queue: asyncio.Queue = asyncio.Queue()
    for s in todo:
        queue.put_nowait(s)
    done = [0]
    missing: list[str] = []

    async def worker() -> None:
        while not queue.empty():
            sig = queue.get_nowait()
            try:
                tx = await patient(rpc, "getTransaction", [sig, TX_OPTS], tries=4)
            except RuntimeError:
                missing.append(sig)     # left out (not cached): the tables count it as unread
                continue
            have[sig] = reduce(tx, agent) if tx else None
            if CACHE is not None:
                CACHE.put(sig, have[sig])
            done[0] += 1
            if done[0] % 200 == 0:
                log(f"    {label}: {done[0]}/{len(todo)}")
    await asyncio.gather(*(worker() for _ in range(WORKERS)))
    if missing:
        log(f"    {label}: {len(missing)} transactions unread (the RPC refused them)")


async def collect_pool(rpc: lp.Rpc, agent: str, agent_sigs: list[dict], cand: dict, folder: Path, seen: set,
                       log, census_only: bool = False) -> bool:
    tx = await rpc.call("getTransaction", [cand["sig"], TX_OPTS])
    pool, mint = lp.pool_of(tx or {}, agent)
    mints = {b.get("mint") for b in (tx or {}).get("meta", {}).get("postTokenBalances") or []}
    if not pool or lp.WSOL not in mints or pool in seen:
        return False
    seen.add(pool)
    f = folder / f"{pool}.json"
    data = json.loads(f.read_text()) if f.exists() else {}
    if data.get("done") and not census_only:
        return True
    anchor = next((s for s in agent_sigs if s["t"] >= cand["t"] + POOL_END_S + 40), None)
    if anchor is None:
        return False
    # Was the coin's curve a real climb, or created and bought out in one go ("instant": the whole curve history
    # sits in the last minutes before the pool)? One request; every boosted pool seen is counted in census.jsonl.
    head = await patient(rpc, "getSignaturesForAddress", [bonding_curve(mint), {"limit": 1000}]) or []
    times = [s["blockTime"] for s in head if s.get("blockTime")]
    life = cand["t"] - min(times) if times else 0.0
    slots = len({s.get("slot") for s in head if s.get("err") is None})
    kind = "organic" if len(head) >= 1000 or life > POOL_END_S + 120 else "instant"
    with (folder / "census.jsonl").open("a") as out:
        out.write(json.dumps({"pool": pool, "mint": mint, "t": cand["t"], "kind": kind, "curve_sigs": len(head),
                              "curve_ok_slots": slots, "life_s": life}) + "\n")
    if census_only:
        return True
    if kind == "instant":
        log(f"  pool {pool[:8]}..: instant graduation ({len(head)} curve signatures over {life:.0f} s), census only")
        return False
    log(f"  pool {pool[:8]}.. (coin {mint[:8]}..), agent buy at {time.strftime('%H:%M:%S', time.gmtime(cand['t']))}")
    sigs = [slim(s) for s in await sig_pages(rpc, pool, anchor["sig"], cand["t"] - POOL_END_S - 60, max_pages=40)]
    sigs.sort(key=lambda s: (s["slot"] or 0, s["idx"] if s["idx"] is not None else 0))
    agent_set = {s["sig"] for s in agent_sigs}
    txs: dict[str, Any] = data.get("txs", {})
    create = None
    for s in [s for s in sigs if s["ok"]][:8]:
        await read_txs(rpc, [s["sig"]], agent, txs, log, "creation")
        if (txs.get(s["sig"]) or {}).get("logs_create"):
            create = s
            break
    if create is None or create["t"] < cand["t"] - POOL_END_S:
        span_s = (sigs[0]["t"] or 0) - cand["t"] if sigs else 0
        log(f"    no CreatePool in its first transactions ({len(sigs)} signatures from {span_s:.0f} s): skipped")
        return False
    t0, s0 = create["t"], create["slot"]
    buys = [s for s in sigs if s["sig"] in agent_set and s["ok"]]
    near = {(b["slot"] + d) for b in buys if any(lo <= (b["t"] or 0) - t0 <= hi for lo, hi in AGENT_READ_S)
            for d in range(AGENT_SLOTS[0], AGENT_SLOTS[1] + 1)}
    want = [s["sig"] for s in sigs if s["ok"] and s["t"] is not None and (
        t0 <= s["t"] <= t0 + CREATE_S or s["slot"] in near or t0 + SALE_S[0] <= s["t"] <= t0 + SALE_S[1])]
    log(f"    {len(sigs)} signatures, {len(buys)} agent buys, reading {len(want)}")
    await read_txs(rpc, want, agent, txs, log, "pool")
    curve = bonding_curve(mint)
    csigs = [slim(s) for s in await sig_pages(rpc, curve, create["sig"], t0 - CURVE_S - 5)]
    csigs.sort(key=lambda s: (s["slot"] or 0, s["idx"] if s["idx"] is not None else 0))
    cwant = [s["sig"] for s in csigs if s["ok"] and s["t"] is not None and t0 - CURVE_S <= s["t"] < t0
             and s["sig"] != create["sig"]]
    ctxs: dict[str, Any] = data.get("curve_txs", {})
    log(f"    curve: {len(csigs)} signatures, reading {len(cwant)}")
    await read_txs(rpc, cwant, agent, ctxs, log, "curve")
    lo = min([s["slot"] for s in csigs if s["slot"]] + [s0]) - 4
    hi = max(s["slot"] for s in sigs if s["slot"]) + 4
    leaders: dict[str, str] = {}
    for start in range(lo, hi + 1, 4000):
        try:
            got = await rpc.call("getSlotLeaders", [start, min(4000, hi - start + 1)]) or []
        except RuntimeError:
            got = []
        leaders.update({str(start + k): v for k, v in enumerate(got)})
    f.write_text(json.dumps({"pool": pool, "mint": mint, "curve": curve, "agent": agent, "create": create,
                             "agent_buys": [b["sig"] for b in buys], "sigs": sigs, "txs": txs, "curve_sigs": csigs,
                             "curve_txs": ctxs, "leaders": leaders, "done": True}))
    return True


async def collect(rpc: lp.Rpc, folder: Path, n_pools: int, hours: float, log=print,
                  start: float | None = None, end: float | None = None, census_only: bool = False) -> None:
    """Pools whose agent buys fall in [start, end] (unix; default the last `hours`). A fixed window picks the same
    pools again after a restart, so the cache's reads aren't wasted."""
    global CACHE
    folder.mkdir(parents=True, exist_ok=True)
    CACHE = Cache(folder)
    raw = await rpc.call("getAccountInfo", [global_config_address(), {"encoding": "base64"}])
    agent = decode_config(base64.b64decode(((raw or {}).get("value") or {}).get("data", [""])[0]))["boost_authority"]
    now = time.time()
    start = start if start is not None else now - hours * 3600
    agent_sigs = [slim(s) for s in await sig_pages(rpc, agent, None, start - 1200, max_pages=30)]
    agent_sigs = sorted([s for s in agent_sigs if s["ok"] and s["t"]], key=lambda s: s["t"])
    log(f"agent {agent[:6]}..: {len(agent_sigs)} buys back to "
        f"{time.strftime('%m-%d %H:%M', time.gmtime(agent_sigs[0]['t']))} UTC")
    lo = max(start, agent_sigs[0]["t"] + 900)
    hi = min(end if end is not None else now, agent_sigs[-1]["t"] - POOL_END_S - 60)
    span = [s for s in agent_sigs if lo <= s["t"] <= hi]
    step = max(1, len(span) // (n_pools * (1 if census_only else 8)))
    cands = span[::step]
    cands = cands[0::3] + cands[1::3] + cands[2::3]     # the first n_pools spread over the whole window
    done, seen = 0, set()
    for cand in cands:
        if done >= n_pools:
            break
        try:
            done += await collect_pool(rpc, agent, agent_sigs, cand, folder, seen, log, census_only)
        except RuntimeError as exc:
            log(f"    skipped: {exc}")
    log(f"{done} pools collected, {rpc.calls} requests")


# ---- analysis (pure) ------------------------------------------------------------------------------------------------

def trade_list(txs: dict, kind: str, key: str, value: str) -> list[dict]:
    out = []
    for sig, r in txs.items():
        if not r or r["failed"]:
            continue
        for n, t in enumerate(r["trades"]):
            if t["kind"] == kind and t.get(key) == value:
                out.append({**t, "sig": sig, "slot": r["slot"], "idx": r["idx"], "n": n, "t": r["t"],
                            "agent": r["agent"], "apps": r["apps"], "jito": r["jito"], "prio": r["prio"],
                            "helius": r["helius"], "other_tip": r["other_tip"], "signer": r["signer"]})
    out.sort(key=lambda t: (t["slot"], t["idx"] if t["idx"] is not None else 0, t["n"]))
    return out


def worse(v: dict, a: dict) -> bool:
    """v filled at a worse price than a, the same way (paid more SOL a token buying, got less selling)."""
    if not v["tok"] or not a["tok"]:
        return False
    pv, pa = v["sol"] / v["tok"], a["sol"] / a["tok"]
    return pv > pa if a["buy"] else pv < pa


def impact(a: dict) -> float | None:
    """The opening leg's own move of the price, as a share (what a victim right after it pays extra, roughly)."""
    if a["kind"] == "curve":
        after = a["v_sol"] / 1e9
        before = after - a["net"] / 1e9 if a["buy"] else after + a["net"] / 1e9
    else:
        before = (a["pool_sol"] + BOOST_SOL * 1e9) / 1e9
        after = before + a["gross"] / 1e9 if a["buy"] else before - a["gross"] / 1e9
    if before <= 0 or after <= 0:
        return None
    return (after / before) ** 2 - 1 if a["buy"] else 1 - (after / before) ** 2


def find_wide(trades: list[dict], max_slots: int = WIDE_SLOTS, match: float = MATCH,
              start_slot: int | None = None) -> list[dict]:
    """Multi-slot sandwiches: a wallet's trade, then its next trade on the venue the other way for about the same
    tokens within max_slots, with other wallets' same-way trades in between at a worse price than its first."""
    by_user: dict[str, list[int]] = defaultdict(list)
    for k, t in enumerate(trades):
        by_user[t["user"]].append(k)
    out = []
    for user, ks in by_user.items():
        for a_k, b_k in zip(ks, ks[1:]):
            a, b = trades[a_k], trades[b_k]
            if (start_slot is not None and a["slot"] < start_slot) or b["buy"] == a["buy"] or a["agent"]:
                continue
            if b["slot"] - a["slot"] > max_slots or abs(b["tok"] - a["tok"]) > match * max(a["tok"], b["tok"]):
                continue
            vic = [v for v in trades[a_k + 1:b_k] if v["user"] != user and v["buy"] == a["buy"] and worse(v, a)
                   and v["sol"] >= 0.01 * a["sol"]]
            if not vic:
                continue
            profit = (b["sol"] - a["sol"]) if a["buy"] else (a["sol"] - b["sol"])
            err = abs(b["tok"] - a["tok"]) / max(a["tok"], b["tok"], 1)
            out.append({"bot": user, "buy_side": a["buy"], "a": a, "b": b, "victims": vic, "gap": b["slot"] - a["slot"],
                        "profit": profit / 1e9, "impact": impact(a), "match_err": err,
                        "core": profit > 0 and a["sol"] >= CORE_FRONT_SOL * 1e9 and err <= CORE_MATCH})
    return out


def is_core(s: dict) -> bool:
    """The pattern a sandwich bot leaves (arXiv 2609.28115, Bitquery): it made money, its opening leg is 0.01 SOL or
    more (not a volume bot's dust), and it sold back what it bought within 1%."""
    return bool(s.get("core"))


def leg_gap_class(gap: int) -> str:
    return "same slot" if gap == 0 else "1-3 slots" if gap <= 3 else "4-7 slots" if gap <= 7 else "8-12 slots"


def victim_rates(trades: list[dict], sands: list[dict], buy: bool, t_lo: float, t_hi: float) -> dict:
    """Victims among the same-way trades in [t_lo, t_hi] (sandwich legs and the agent aside), by size."""
    legs = {(s["a"]["sig"], s["a"]["n"]) for s in sands} | {(s["b"]["sig"], s["b"]["n"]) for s in sands}
    vic: dict[tuple, dict] = {}
    for s in sands:
        for v in s["victims"]:
            if v["buy"] == buy:
                vic[(v["sig"], v["n"])] = {"s": s, "v": v}
    pool = [t for t in trades if t["buy"] == buy and not t["agent"] and t_lo <= (t["t"] or 0) <= t_hi
            and (t["sig"], t["n"]) not in legs]
    out: dict[str, dict] = {}
    for t in pool:
        b = out.setdefault(bucket(t["sol"] / 1e9), {"n": 0, "victims": 0, "loss_share": [], "impact": [],
                                                    "headroom_all": [], "headroom_victims": []})
        b["n"] += 1
        if t.get("headroom") is not None:
            b["headroom_all"].append(t["headroom"])
        hit = vic.get((t["sig"], t["n"]))
        if hit:
            b["victims"] += 1
            s = hit["s"]
            tot = sum(v["sol"] for v in s["victims"]) or 1
            b["loss_share"].append(max(0.0, s["profit"]) * 1e9 / tot)
            if s["impact"] is not None:
                b["impact"].append(s["impact"])
            if t.get("headroom") is not None:
                b["headroom_victims"].append(t["headroom"])
    return out


def agent_rows(pool_trades: list[dict], last_slot: int, t0: float = 0.0) -> list[dict]:
    """For each agent buy: who traded in its slot before and after it, and the sales after it slot by slot."""
    out = []
    for k, a in enumerate(pool_trades):
        if not a["agent"]:
            continue
        S, i = a["slot"], a["idx"] or 0
        near = [t for t in pool_trades if not t["agent"] and AGENT_SLOTS[0] <= t["slot"] - S <= AGENT_SLOTS[1]]
        after = [t for t in near if (t["slot"], t["idx"] or 0) > (S, i)]
        before = [t for t in near if (t["slot"], t["idx"] or 0) < (S, i)]
        sells = [t for t in after if not t["buy"]]
        front = []
        for t in before:
            if t["buy"]:
                close = next((u for u in after if u["user"] == t["user"] and not u["buy"]), None)
                if close:
                    front.append({"user": t["user"], "in": t["sol"] / 1e9, "out": close["sol"] / 1e9,
                                  "gap": close["slot"] - t["slot"]})
        row = {"slot": S, "idx": i, "sol": a["sol"] / 1e9, "jito": a["jito"], "prio": a["prio"],
               "same_before": sum(1 for t in before if t["slot"] == S),
               "same_after_sells": sum(1 for t in sells if t["slot"] == S),
               "first_sell_gap": min((t["slot"] - S for t in sells), default=None),
               "front_runs": front, "sellers_same_or_next": [t["user"] for t in sells if t["slot"] - S <= 1],
               "sell_sol": {k2: sum(t["sol"] for t in sells if t["slot"] - S <= k2) / 1e9 for k2 in (0, 1, 2, 5, 10)},
               "buy_sol_after": {k2: sum(t["sol"] for t in after if t["buy"] and t["slot"] - S <= k2) / 1e9
                                 for k2 in (0, 1, 5, 10)},
               "impact": impact(a), "t": (a["t"] or 0) - t0,
               "complete": last_slot >= S + AGENT_SLOTS[1]
               and any(lo <= (a["t"] or 0) - t0 <= hi for lo, hi in AGENT_READ_S)}
        out.append(row)
    return out


def census(folder: Path) -> dict[str, Any]:
    """The boosted SOL pools checked: how many came from a real curve climb, how many were created and bought out at
    once (the curve's whole history within a few minutes of the pool)."""
    rows: dict[str, dict] = {}
    path = folder / "census.jsonl"
    for line in path.read_text().splitlines() if path.exists() else []:
        r = json.loads(line)
        rows[r["pool"]] = r
    kinds = Counter(r["kind"] for r in rows.values())
    inst = [r for r in rows.values() if r["kind"] == "instant"]
    return {"pools": len(rows), "kinds": dict(kinds),
            "instant_share": kinds["instant"] / len(rows) if rows else None,
            "instant_curve_sigs_p50": pctl([r["curve_sigs"] for r in inst], 50),
            "instant_curve_ok_slots_p50": pctl([r["curve_ok_slots"] for r in inst], 50),
            "first": min((r["t"] for r in rows.values()), default=None),
            "last": max((r["t"] for r in rows.values()), default=None)}


def pool_kind(p: dict) -> str:
    """"instant": the coin was created and bought out within moments of its pool (no curve climb to read)."""
    return "organic" if len(p.get("curve_txs") or {}) > 20 else "instant"


def analyse(folder: Path, kind: str | None = None) -> dict[str, Any]:
    files = sorted(f for f in folder.glob("*.json"))
    pools = [json.loads(f.read_text()) for f in files]
    pools = [p for p in pools if p.get("done") and (kind is None or pool_kind(p) == kind)]
    res: dict[str, Any] = {"pools": len(pools), "kind": kind}
    curve_sw, pool_sw, agent_all, creation, all_curve, all_pool = [], [], [], [], [], []
    rates: dict[str, dict] = defaultdict(dict)    # (window, any/core) -> size bucket -> counts
    leaders_all: Counter = Counter()
    leaders_sw: Counter = Counter()
    agent_ix, agent_idx = [], []
    for p in pools:
        t0, s0 = p["create"]["t"], p["create"]["slot"]
        ct = trade_list(p["curve_txs"], "curve", "mint", p["mint"])
        pt = trade_list(p["txs"], "pool", "pool", p["pool"])
        all_curve += ct
        all_pool += pt
        cs = find_wide(ct)
        ps = find_wide(pt, start_slot=s0 + SNIPE_SLOTS)
        curve_sw += cs
        pool_sw += ps
        for kind, keep in (("any", lambda s: True), ("core", is_core)):
            c_k, p_k = [s for s in cs if keep(s)], [s for s in ps if keep(s)]
            if p["curve_txs"]:
                merge(rates[f"curve_buys/{kind}"], victim_rates(ct, c_k, True, t0 - CURVE_S + EDGE_S, t0 - EDGE_S))
            sale = (t0 + SALE_S[0] + EDGE_S, t0 + SALE_S[1] - EDGE_S)
            merge(rates[f"sale_window_sells/{kind}"], victim_rates(pt, p_k, False, *sale))
            merge(rates[f"sale_window_buys/{kind}"], victim_rates(pt, p_k, True, *sale))
        agent_all += agent_rows(pt, max(s["slot"] for s in p["sigs"]), t0)
        for r in p["txs"].values():
            if r and r["agent_ix"]:
                agent_ix.append(r["agent_ix"])
                agent_idx.append(r["idx"])
        creation.append(creation_row(p, pt))
        for s in cs + ps:
            ld = p["leaders"].get(str(s["a"]["slot"]))
            s["same_leader"] = bool(ld) and all(p["leaders"].get(str(x["slot"])) == ld for x in [s["b"]] + s["victims"])
            if ld:
                leaders_sw[ld] += 1
        for t in ct + pt:
            ld = p["leaders"].get(str(t["slot"]))
            if ld:
                leaders_all[ld] += 1
    res["trades"] = {"curve": len(all_curve), "pool": len(all_pool)}
    res["curve_sandwiches"] = summary_sw(curve_sw)
    res["pool_sandwiches"] = summary_sw(pool_sw)
    res["curve_sandwiches_core"] = summary_sw([s for s in curve_sw if is_core(s)])
    res["pool_sandwiches_core"] = summary_sw([s for s in pool_sw if is_core(s)])
    res["victims"] = {k: finish(v) for k, v in sorted(rates.items())}
    res["agent"] = summary_agent(agent_all, agent_ix, agent_idx)
    res["creation"] = summary_creation(creation)
    res["leaders"] = {"sandwich_openings": sum(leaders_sw.values()), "distinct": len(leaders_sw),
                      "top": [(k[:8], n, leaders_all[k]) for k, n in leaders_sw.most_common(8)],
                      "trades_on_leaders": sum(leaders_all.values())}
    res["apps"] = app_table(all_curve, all_pool)
    res["fees"] = fee_table(all_curve, all_pool)
    return res


def merge(into: dict, add: dict) -> None:
    for k, v in add.items():
        b = into.setdefault(k, {"n": 0, "victims": 0, "loss_share": [], "impact": [], "headroom_all": [],
                                "headroom_victims": []})
        for f in ("n", "victims"):
            b[f] += v[f]
        for f in ("loss_share", "impact", "headroom_all", "headroom_victims"):
            b[f] += v[f]


def finish(rates: dict) -> dict:
    order = [bucket(lo) for lo in SIZES[:-1]]
    out = {}
    for k in order:
        b = rates.get(k)
        if not b:
            continue
        out[k] = {"n": b["n"], "victims": b["victims"], "rate": round(b["victims"] / b["n"], 4) if b["n"] else None,
                  "loss_share_median": pctl(b["loss_share"], 50), "loss_share_mean":
                  statistics.mean(b["loss_share"]) if b["loss_share"] else None,
                  "impact_median": pctl(b["impact"], 50), "impact_mean": statistics.mean(b["impact"])
                  if b["impact"] else None,
                  "headroom_all_p50": pctl(b["headroom_all"], 50),
                  "headroom_victims_p50": pctl(b["headroom_victims"], 50),
                  "headroom_n": len(b["headroom_all"]),
                  # the expected cost a trade of this size: the opening legs' price moves over every trade, points
                  "expected_loss_pts": round(100 * sum(b["impact"]) / b["n"], 4) if b["n"] else None}
    return out


def summary_sw(sw: list[dict]) -> dict:
    bots = Counter(s["bot"] for s in sw)
    return {"n": len(sw), "buy_side": sum(1 for s in sw if s["buy_side"]),
            "same_leader_turn": sum(1 for s in sw if s.get("same_leader")),
            "tight": sum(1 for s in sw if s.get("same_leader") and s["gap"] <= 3),
            "profitable": sum(1 for s in sw if s["profit"] > 0),
            "bots_in_2plus_coins": sum(1 for b in {s["bot"] for s in sw}
                                       if len({s["a"].get("mint") or s["a"].get("pool")
                                               for s in sw if s["bot"] == b}) > 1),
            "gaps": dict(Counter(leg_gap_class(s["gap"]) for s in sw)),
            "victims_per": pctl([len(s["victims"]) for s in sw], 50),
            "profit_sol_p50": pctl([s["profit"] for s in sw], 50),
            "profit_sol_sum": round(sum(s["profit"] for s in sw), 4),
            "front_sol_p50": pctl([s["a"]["sol"] / 1e9 for s in sw], 50),
            "impact_p50": pctl([s["impact"] for s in sw if s["impact"] is not None], 50),
            "bots": len(bots), "top_bots": [(b[:8], n) for b, n in bots.most_common(5)],
            "bot_jito_share": (sum(1 for s in sw if s["a"]["jito"]) / len(sw)) if sw else None,
            "bot_apps": Counter(a for s in sw for a in s["a"]["apps"]).most_common(4),
            "agent_victim": sum(1 for s in sw if any(v["agent"] for v in s["victims"])),
            "list": [{"bot": s["bot"][:8], "buy": s["buy_side"], "gap": s["gap"], "leader": s.get("same_leader"),
                      "front": round(s["a"]["sol"] / 1e9, 3), "back": round(s["b"]["sol"] / 1e9, 3),
                      "profit": round(s["profit"], 4), "impact": round(s["impact"] or 0, 4),
                      "victims": [round(v["sol"] / 1e9, 3) for v in s["victims"]],
                      "agent": any(v["agent"] for v in s["victims"]), "jito": s["a"]["jito"],
                      "apps": [a[:6] for a in s["a"]["apps"]]} for s in sw[:60]]}


def summary_agent(rows: list[dict], agent_ix: list[dict], agent_idx: list) -> dict:
    full = [r for r in rows if r["complete"]]
    sellers = Counter(u for r in full for u in r["sellers_same_or_next"])
    heads = [1 - ix["min_base"] / ix["tok"] for ix in agent_ix if ix.get("tok")]
    return {"buys": len(rows), "complete": len(full),
            "agent_sol_p50": pctl([r["sol"] for r in full], 50), "impact_p50": pctl([r["impact"] for r in full
                                                                                       if r["impact"]], 50),
            "agent_jito_share": sum(1 for r in full if r["jito"]) / len(full) if full else None,
            "agent_jito_p50": pctl([r["jito"] for r in full], 50),
            "agent_prio_p50": pctl([r["prio"] for r in full], 50),
            "agent_block_index_p50": pctl([i for i in agent_idx if i is not None], 50),
            "agent_block_index_p10": pctl([i for i in agent_idx if i is not None], 10),
            "agent_headroom_p50": pctl(heads, 50), "agent_headroom_min": min(heads, default=None),
            "agent_min_base_zero": sum(1 for ix in agent_ix if ix["min_base"] == 0), "agent_ix_read": len(agent_ix),
            "same_slot_before_any": sum(1 for r in full if r["same_before"]) / len(full) if full else None,
            "same_slot_after_sell_any": sum(1 for r in full if r["same_after_sells"]) / len(full) if full else None,
            "first_sell_gap": dict(Counter(("none" if r["first_sell_gap"] is None else min(r["first_sell_gap"], 11))
                                           for r in full)),
            "sell_sol_after_p50": {k: pctl([r["sell_sol"][k] for r in full], 50) for k in (0, 1, 2, 5, 10)},
            "sell_sol_after_mean": {k: statistics.mean([r["sell_sol"][k] for r in full]) if full else None
                                    for k in (0, 1, 2, 5, 10)},
            "buy_sol_after_mean": {k: statistics.mean([r["buy_sol_after"][k] for r in full]) if full else None
                                   for k in (0, 1, 5, 10)},
            # the share of agent buys whose SOL other wallets had sold back into the pool within k slots
            "absorbed_by": {k: sum(1 for r in full if r["sell_sol"][k] >= r["sol"]) / len(full) if full else None
                            for k in (0, 1, 2, 5, 10)},
            "late_window": {"buys": sum(1 for r in full if r["t"] >= 240),
                            "sell_sol_mean": {k: statistics.mean([r["sell_sol"][k] for r in full if r["t"] >= 240])
                                              if any(r["t"] >= 240 for r in full) else None for k in (0, 2, 5, 10)}},
            "front_run_share": sum(1 for r in full if r["front_runs"]) / len(full) if full else None,
            "front_runs": [f for r in full for f in r["front_runs"]][:20],
            "front_run_sol_p50": pctl([f["in"] for r in full for f in r["front_runs"]], 50),
            "front_run_profit_sum": round(sum(f["out"] - f["in"] for r in full for f in r["front_runs"]), 4),
            "sellers_same_or_next": len(sellers), "top_sellers": [(u[:8], n) for u, n in sellers.most_common(6)],
            "sellers_repeat_share": (sum(n for _, n in sellers.most_common(10)) / sum(sellers.values()))
            if sellers else None}


def creation_row(p: dict, pt: list[dict]) -> dict:
    s0, i0, t0 = p["create"]["slot"], p["create"]["idx"] or 0, p["create"]["t"]
    sigs = p["sigs"]
    pre_fail = [s for s in sigs if (s["slot"], s["idx"] or 0) < (s0, i0)]
    post = [s for s in sigs if (s["slot"], s["idx"] or 0) > (s0, i0)]
    by_slot = {d: [s for s in post if s["slot"] - s0 == d] for d in range(0, 6)}
    trades = [t for t in pt if (t["slot"], t["idx"] or 0) > (s0, i0)]
    others = [t for t in trades if not t["agent"]]
    first = others[0] if others else None
    agent_first = next((t for t in trades if t["agent"]), None)
    early = [t for t in others if t["slot"] - s0 <= SNIPE_SLOTS]
    early_buy_users = {t["user"] for t in early if t["buy"]}
    resold = {t["user"] for t in others if not t["buy"] and t["user"] in early_buy_users and (t["t"] or 0) <= t0 + 60}
    return {"pre_creation_sigs": len(pre_fail), "pre_creation_ok": sum(1 for s in pre_fail if s["ok"]),
            "slot_counts": {d: [len(v), sum(1 for s in v if not s["ok"])] for d, v in by_slot.items()},
            "first_1s": sum(1 for s in post if (s["t"] or 0) - t0 <= 1),
            "first_3s_ok": sum(1 for s in post if (s["t"] or 0) - t0 <= 3 and s["ok"]),
            "first_3s_failed": sum(1 for s in post if (s["t"] or 0) - t0 <= 3 and not s["ok"]),
            "first_trade_gap": (first["slot"] - s0) if first else None,
            "first_trade_same_slot": bool(first and first["slot"] == s0),
            "first_trade_sol": first["sol"] / 1e9 if first else None,
            "first_trade_buy": first["buy"] if first else None,
            "agent_first_gap": (agent_first["slot"] - s0) if agent_first else None,
            "early_buys": sum(1 for t in early if t["buy"]), "early_sells": sum(1 for t in early if not t["buy"]),
            "early_buy_sol": sum(t["sol"] for t in early if t["buy"]) / 1e9,
            "early_sell_sol": sum(t["sol"] for t in early if not t["buy"]) / 1e9,
            "early_buyers": len(early_buy_users), "early_buyers_sold_by_60s_seen": len(resold),
            "early_jito_share": sum(1 for t in early if t["jito"]) / len(early) if early else None,
            "early_prio_p50": pctl([t["prio"] for t in early], 50)}


def summary_creation(rows: list[dict]) -> dict:
    keys = ("pre_creation_sigs", "first_1s", "first_3s_ok", "first_3s_failed", "first_trade_gap", "agent_first_gap",
            "early_buys", "early_sells", "early_buy_sol", "early_sell_sol", "early_buyers",
            "early_buyers_sold_by_60s_seen", "early_jito_share", "early_prio_p50")
    out = {k: {"p50": pctl([r[k] for r in rows if r[k] is not None], 50),
               "min": min((r[k] for r in rows if r[k] is not None), default=None),
               "max": max((r[k] for r in rows if r[k] is not None), default=None)} for k in keys}
    out["first_trade_same_slot_share"] = (sum(1 for r in rows if r["first_trade_same_slot"]) / len(rows)
                                          if rows else None)
    out["first_trade_is_sell_share"] = (sum(1 for r in rows if r["first_trade_buy"] is False) / len(rows)
                                        if rows else None)
    out["rows"] = rows
    return out


def app_table(curve: list[dict], pool: list[dict]) -> dict:
    out = {}
    for name, ts in (("curve", curve), ("pool", pool)):
        c = Counter(a for t in ts if not t["agent"] for a in (t["apps"] or ["(direct)"]))
        out[name] = [(a[:10], n) for a, n in c.most_common(10)]
    return out


def fee_table(curve: list[dict], pool: list[dict]) -> dict:
    out = {}
    for name, ts in (("curve", curve), ("pool", pool)):
        ts = [t for t in ts if not t["agent"]]
        if not ts:
            continue
        out[name] = {"n": len(ts), "jito_share": sum(1 for t in ts if t["jito"]) / len(ts),
                     "helius_share": sum(1 for t in ts if t["helius"]) / len(ts),
                     "other_tip_share": sum(1 for t in ts if t["other_tip"]) / len(ts),
                     "prio_p50": pctl([t["prio"] for t in ts], 50), "prio_p90": pctl([t["prio"] for t in ts], 90),
                     "headroom_p50": pctl([t["headroom"] for t in ts if t["headroom"] is not None], 50),
                     "headroom_p90": pctl([t["headroom"] for t in ts if t["headroom"] is not None], 90)}
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("mode", choices=("collect", "census", "analyse"))
    ap.add_argument("--rpc", default=lp.PUBLIC_RPC, help="a read-only RPC (never printed)")
    ap.add_argument("--rate", type=float, default=2.0, help="requests a second")
    ap.add_argument("--out", default="data/mev")
    ap.add_argument("--pools", type=int, default=12)
    ap.add_argument("--hours", type=float, default=8.0)
    ap.add_argument("--start", type=float, default=None, help="unix time: the window's start (else --hours ago)")
    ap.add_argument("--end", type=float, default=None, help="unix time: the window's end (else now)")
    a = ap.parse_args()
    folder = Path(a.out)
    if a.mode in ("collect", "census"):
        async def go() -> None:
            async with httpx.AsyncClient(timeout=60) as client:
                await collect(lp.Rpc(client, a.rpc, gap_s=1.0 / a.rate), folder, a.pools, a.hours,
                              log=lambda m: print(m, flush=True), start=a.start, end=a.end,
                              census_only=a.mode == "census")
        asyncio.run(go())
        return
    res = {"census": census(folder), "organic": analyse(folder, "organic"), "instant": analyse(folder, "instant")}
    text = json.dumps(res, indent=1, default=str)
    (folder.parent / f"{folder.name}_summary.json").write_text(text)
    print(text)


if __name__ == "__main__":
    main()
