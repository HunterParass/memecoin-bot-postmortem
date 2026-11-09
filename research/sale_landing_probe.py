"""How late our BOOST sale lands after the buyback agent's buy, what each second costs, and how the fastest sellers
land (Nov 8, research/SALE_LANDING_NOV08.md).

Read-only, public RPC (or --rpc), at most 0.3 requests a second (20 agents share the node), every answer cached in
--cache so a rerun costs nothing. Nothing here signs or sends.

MODES
  pick      recent boosted SOL migrations (--recent N, spaced --every-min apart) and, with --pre-cutoff, coins that
            graduated Oct 14-16 (before the blinding cutoff): the coin, its pool, its boost vault, the agent's buys
            (signature, slot, block time, index in the block) -> <out>/coins.json
  hist      the pool's successful transactions by slot offset from each agent buy (signatures only: how fast the
            crowd reacts, in slots, over every agent buy of the recent coins) -> <out>/hist.json
  blocks    for agent buys 240-330 s after graduation (recent coins): the blocks at S-5 (control), S and S+1, every
            transaction on the pool decoded (side, SOL, tips, priority fee, programs, position) -> <out>/blocks.json
  path      pre-cutoff pools only: the pool's price slot by slot for ~11 s after each agent buy 270-335 s after
            graduation (the trades decoded from PumpSwap's events) -> <out>/path.json
  ws        live: a websocket accountSubscribe on a fresh graduate's mint (the agent burns what it buys, so the
            supply falls at each buy) against a 2 s HTTP poll of the same account -> <out>/ws.json
  analyse   the tables, from the files above (no network)

BLINDING (ideas.md section 1): prices are read only on pools of coins graduated before 2026-10-17 00:00 UTC (`path`).
Everything on later coins is mechanism: counts, slots, positions, fees, tips, programs, single trades' SOL amounts.

Run: python research/sale_landing_probe.py pick --recent 12 --pre-cutoff 6
     python research/sale_landing_probe.py hist; ... blocks; ... path; ... ws; ... analyse
"""

from __future__ import annotations

import argparse
import asyncio
import base64
import hashlib
import json
import statistics as st
import struct
import sys
import time
import urllib.request
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import landing_probe as lp  # noqa: E402  (tip accounts, fee and key helpers)
import margin_study as ms  # noqa: E402  (PumpSwap event layout, bootstrap)

from memebot.constants import PUMP_AMM_PROGRAM, SOL_MINT  # noqa: E402
from memebot.data.pool_price import canonical_pool  # noqa: E402
from memebot.strategy.boost import GRAD_PRICE_SOL  # noqa: E402
from memebot.strategy.buyback_watch import agent_rhythm, boost_vault, split_sigs  # noqa: E402

RPC = "https://api.mainnet-beta.solana.com"
MIGRATION_WALLET = "9C4nRvhhVquCKATjDCx5FKvNS9PNgNqgyWy9AcoDjYv5"   # signs pump.fun's MigrateV2
AGENT = "HTVZVEQMBsNanubDPTs3CxDAEGNFQHJY8c1441iy2S5r"             # the buyback agent's signer
CUTOFF = 1792195200          # 2026-10-17 00:00 UTC (calendar.timegm): no prices on coins graduated at or after it
PRE_FROM, PRE_TO = 1791936000, 1792180800   # Oct 14 00:00 - Oct 16 20:00 UTC: the pre-cutoff picks
GAP_S = 3.4                  # 0.3 requests a second
TX_OPTS = {"encoding": "json", "maxSupportedTransactionVersion": 1}
BLOCK_OPTS = {"encoding": "json", "maxSupportedTransactionVersion": 1, "transactionDetails": "full",
              "rewards": False}
HIST_LO, HIST_HI = -10, 15   # slot offsets around an agent buy
SALE_WINDOW = (240.0, 330.0)  # agent buys read in `blocks`: where our 294-306 s sale lands, and a margin
PATH_WINDOW = (270.0, 335.0)
FULL_SLOTS = 14              # `path` reads every trade this many slots after the buy...
SAMPLE_SLOTS = (15, 20, 25, 30, 40, 50)   # ...and the first trade at or after each of these
MAX_FULL = 40
STAKE = 0.053
KNOWN_PROGRAMS = {
    PUMP_AMM_PROGRAM: "pump_amm (direct)",
    "JUP6LkbZbjS1jKKwapdHNy74zcZ3tLUZoi5QNyVTaV4": "Jupiter v6",
    "BSfD6SHZigAfDWSjzD5Q41jw8LmKwtmjskPH9XW1mrRW": "Photon",
    "6m2CDdhRgxpH4WjvdzxAYbGxwdGUz5MziiL5jek2kBma": "OKX DEX",
    "routeUGWgWzqBWFcrCfv8tritsqukccJPu3q5GPP3xS": "Raydium router",
}

_last = [0.0]
_cache_dir = [Path("/tmp") / "sale_landing_cache"]
CALLS = Counter()


def set_cache(path: Path) -> None:
    _cache_dir[0] = path
    path.mkdir(parents=True, exist_ok=True)


def call(method: str, params: list, rpc: str = RPC, tries: int = 8, cache: bool = True) -> Any:
    """One JSON-RPC call, rate-limited and cached on disk (the cache key is the method and its parameters)."""
    key = hashlib.sha1((method + json.dumps(params, sort_keys=True)).encode()).hexdigest()
    f = _cache_dir[0] / method / (key + ".json")
    if cache and f.exists():
        return json.loads(f.read_text())["result"]
    err = None
    for i in range(tries):
        wait = GAP_S - (time.time() - _last[0])
        if wait > 0:
            time.sleep(wait)
        _last[0] = time.time()
        CALLS[method] += 1
        body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
        req = urllib.request.Request(rpc, data=body, headers={"content-type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                d = json.loads(r.read())
        except Exception as e:  # noqa: BLE001  (429s, timeouts: back off and retry)
            err = e
            time.sleep(min(90, 5 * 2 ** i))
            continue
        if "error" in d:
            err = d["error"]
            code = err.get("code") if isinstance(err, dict) else None
            if code in (-32007, -32009):          # a skipped slot, or a block the node no longer holds
                result = None
                break
            if code in (429, -32005, -32014, -32016) or "429" in str(err) or "Too many" in str(err):
                time.sleep(min(90, 5 * 2 ** i))
                continue
            raise RuntimeError(f"{method}: {err}")
        result = d.get("result")
        break
    else:
        raise RuntimeError(f"{method}: gave up ({err})")
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps({"result": result}))
    return result


# ---- pure helpers -----------------------------------------------------------------------------------------------

def coin_of(tx: dict) -> str | None:
    """The migrated coin: the mint whose canonical PumpSwap pool is one of the transaction's accounts."""
    keys, _ = lp.keys_of(tx)
    keys = set(keys)
    for m in sorted({b["mint"] for b in (tx.get("meta") or {}).get("postTokenBalances") or []} - {SOL_MINT}):
        if canonical_pool(m) in keys:
            return m
    return None


def agent_chain(vault_sigs: list[dict]) -> tuple[dict | None, list[dict]]:
    """(the migration that funded the vault, the agent's buys in its rhythm: sig, slot, t, idx) from the vault's
    signature list; a retry sharing a second with a buy is dropped (the latest per second kept)."""
    mig, later, _ = split_sigs(vault_sigs)
    if mig is None:
        return None, []
    by_t: dict[int, dict] = {}
    for s in later:
        by_t[s["blockTime"]] = s
    chain = [by_t[t] for t in agent_rhythm(sorted(by_t))]
    return mig, [{"sig": s["signature"], "slot": s["slot"], "t": s["blockTime"], "idx": s.get("transactionIndex")}
                 for s in chain]


def gap_stats(buys: list[dict]) -> dict:
    """The agent's rhythm in slots and seconds, and how well its next buy's slot can be predicted from the gaps
    seen so far (the causal median gap; errors in slots, from the fourth buy on)."""
    if len(buys) < 4:
        return {}
    slots = [b["slot"] for b in buys]
    gaps = [b - a for a, b in zip(slots, slots[1:])]
    errs = []
    for k in range(3, len(slots)):
        pred = slots[k - 1] + st.median(gaps[:k - 1])
        errs.append(slots[k] - pred)
    secs = (buys[-1]["t"] - buys[0]["t"]) / max(1, slots[-1] - slots[0])
    return {"n": len(buys), "gaps": gaps, "gap_median": st.median(gaps), "gap_p10": lp.pctl(gaps, 10),
            "gap_p90": lp.pctl(gaps, 90), "ms_per_slot": 1000 * secs, "pred_err": errs,
            "turn_pos": Counter(s % 4 for s in slots), "block_idx": [b["idx"] for b in buys]}


def slot_hist(pool_sigs: list[dict], buys: list[dict], lo: int = HIST_LO, hi: int = HIST_HI) -> dict:
    """Successful pool transactions by slot offset from each agent buy; in the buy's own slot split by position
    (before / after the agent's). Offsets are counted only where the pool's list covers them."""
    ok = [(s["slot"], s.get("transactionIndex") or 0) for s in pool_sigs if s.get("err") is None]
    by_slot: dict[int, list[int]] = defaultdict(list)
    for slot, idx in ok:
        by_slot[slot].append(idx)
    first, last = (min(by_slot), max(by_slot)) if by_slot else (0, 0)
    counts = Counter()
    same_before = same_after = covered = 0
    for b in buys:
        S = b["slot"]
        if S + lo < first or S + hi > last:
            continue
        covered += 1
        for off in range(lo, hi + 1):
            counts[off] += sum(1 for i in by_slot.get(S + off, []) if off != 0 or i != (b["idx"] or -1))
        ai = b["idx"] or 0
        same_before += sum(1 for i in by_slot.get(S, []) if i < ai)
        same_after += sum(1 for i in by_slot.get(S, []) if i > ai)
    return {"buys": covered, "counts": {str(k): v for k, v in sorted(counts.items())},
            "same_before": same_before, "same_after": same_after, "pool_txs": len(ok),
            "span_slots": last - first + 1 if by_slot else 0}


def amm_events(tx: dict, pool: str) -> list[dict]:
    """PumpSwap Buy/SellEvents on this pool: side, trader, tokens, the trader's SOL and the reserves before it."""
    out, seen = [], set()
    for raw in ms.event_payloads(tx):
        if raw[:8] not in (ms.BUY_EVENT, ms.SELL_EVENT) or len(raw) < 184 or raw in seen:
            continue   # a program logs each event and emits it as an inner instruction too: count it once
        seen.add(raw)
        if _pk(raw, 120) != pool:
            continue
        u = struct.unpack_from
        out.append({"buy": raw[:8] == ms.BUY_EVENT, "tok": u("<Q", raw, 16)[0], "pb": u("<Q", raw, 48)[0],
                    "pq": u("<Q", raw, 56)[0], "gross": u("<Q", raw, 64)[0], "sol": u("<Q", raw, 112)[0],
                    "user": _pk(raw, 152)})
    return out


def _pk(raw: bytes, off: int) -> str:
    from solders.pubkey import Pubkey
    return str(Pubkey.from_bytes(raw[off:off + 32]))


def pool_rows(block: dict, slot: int, pool: str) -> list[dict]:
    """Every transaction on the pool in a block, reduced: position, signer, fees, tips, programs, trades."""
    rows = []
    for idx, tx in enumerate(block.get("transactions") or []):
        keys, _ = lp.keys_of(tx)
        if pool not in keys:
            continue
        row = lp.tx_row(tx, AGENT)
        apps = sorted({keys[ix["programIdIndex"]] for ix in (tx["transaction"]["message"].get("instructions") or [])
                       if ix.get("programIdIndex") is not None and ix["programIdIndex"] < len(keys)}
                      - {lp.COMPUTE_BUDGET, lp.SYSTEM, "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA",
                         "ATokenGPvbdGVxr1b2hvZbsiqW5xWH25efTNsLJA8knL", "TokenzQdBNbLqP5VEhdkAS6EPFLC1PHnBqCXEpPxuEb",
                         "MemoSq4gqABAXKb96qnH8TysNcWxMyWCqXgDLGmfcHr"})
        trades = amm_events(tx, pool)
        rows.append({"slot": slot, "idx": idx, "signer": row["signer"], "agent": row["agent"], "failed": row["failed"],
                     "prio": row["priority_lamports"], "cu_limit": row["cu_limit"], "cu_used": row["cu_used"],
                     "jito": row["jito_tip"], "helius": row["helius_tip"], "other": row["other_relay_tip"],
                     "apps": apps, "version": row["version"],
                     "sells": [t for t in trades if not t["buy"]], "buys": [t for t in trades if t["buy"]]})
    return rows


def price_of(ev: dict) -> float:
    """SOL a token from the reserves before a trade."""
    return (ev["pq"] / 1e9) / (ev["pb"] / 1e6) if ev["pb"] else float("nan")


def path_of(interval: dict, lags: tuple[int, ...]) -> dict[int, float] | None:
    """The pool's price (SOL a token) at slot lag L after an agent buy: the reserves before the first trade at or
    after slot S+L (L >= 1), or after the agent's own trade (L = 0); before the buy at L = -1."""
    S, ai = interval["slot"], interval["idx"]
    agent = interval.get("agent")
    trades = sorted((t for t in interval["trades"]), key=lambda t: (t["slot"], t["idx"]))
    if agent is None:
        return None
    out = {-1: price_of(agent)}
    after = [t for t in trades if (t["slot"], t["idx"]) > (S, ai)]
    if not after:
        return None
    out[0] = price_of(after[0])
    for L in lags:
        if L <= 0:
            continue
        t = next((t for t in after if t["slot"] >= S + L), None)
        # every trade up to full_cut was read, and the first one at or after each SAMPLE_SLOTS lag: a lag between the
        # two (a capped read) may have an unread trade before t, so it is left out
        known_to = interval.get("full_cut") or S + FULL_SLOTS
        if t is None or known_to - S < L <= FULL_SLOTS:
            continue
        out[L] = price_of(t)
    return out


def points(p_lag: float, p0: float) -> float:
    """Points of the 0.053 SOL stake: the same tokens (bought at 0.91x the graduation price) sold at p_lag instead
    of p0, pool fee aside (it scales both)."""
    tokens = STAKE / (0.91 * GRAD_PRICE_SOL)
    return 100 * tokens * (p_lag - p0) / STAKE


def boot_mean(vals_by_coin: list[list[float]], n: int = 2000, seed: int = 11) -> tuple[float, float, float]:
    return ms.boot(vals_by_coin, n, seed)


# ---- network: picking coins --------------------------------------------------------------------------------------

def coin_record(mig_sig: dict, rpc: str) -> dict | None:
    """The coin behind a migration, if it is a boosted SOL coin (Mayhem coins, most migrations now, have no
    buyback): its pool, vault and the agent's buys."""
    tx = call("getTransaction", [mig_sig["signature"], TX_OPTS], rpc)
    mint = coin_of(tx) if tx else None
    if not mint:
        return None
    pool = canonical_pool(mint)
    # 1000, not 200: other wallets' failed retries of the migration can crowd a vault's list (179 of 200, Nov 8)
    sigs = call("getSignaturesForAddress", [boost_vault(pool), {"limit": 1000}], rpc) or []
    mig, buys = agent_chain(sigs)
    if mig is None or len(buys) < 15:
        return None
    return {"mint": mint, "pool": pool, "vault": boost_vault(pool), "mig_sig": mig["signature"], "g_slot": mig["slot"],
            "g": mig["blockTime"], "buys": buys, "pre_cutoff": mig["blockTime"] < CUTOFF}


def pick(args) -> None:
    """Migrations spaced --every-min apart (recent) and 8 h apart on Oct 14-16 (pre-cutoff); each pick tries the
    migration at its time and up to 7 older ones until one is a boosted SOL coin."""
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    f = out / "coins.json"
    coins = json.loads(f.read_text()) if f.exists() else []
    have = {c["mint"] for c in coins}
    n_recent = len([c for c in coins if not c["pre_cutoff"]])
    n_pre = len([c for c in coins if c["pre_cutoff"]])
    all_sigs: list[dict] = []
    before, pages = None, 0
    while pages < 40:
        opt = {"limit": 1000, **({"before": before} if before else {})}
        page = call("getSignaturesForAddress", [MIGRATION_WALLET, opt], args.rpc) or []
        pages += 1
        if not page:
            break
        all_sigs += [s for s in page if s.get("blockTime") and s.get("err") is None]
        before = page[-1]["signature"]
        oldest = page[-1].get("blockTime") or 0
        print(f"paged to {time.strftime('%m-%d %H:%M', time.gmtime(oldest))}", flush=True)
        if oldest < (PRE_FROM if args.pre_cutoff else time.time() - 1.5 * args.recent * args.every_min * 60):
            break
    starts = []          # (index into all_sigs, kind)
    want = time.time() - 900
    for i, s in enumerate(all_sigs):
        if s["blockTime"] <= want and len([k for _, k in starts if k == "recent"]) < args.recent:
            starts.append((i, "recent"))
            want = s["blockTime"] - args.every_min * 60
    want = PRE_TO
    for i, s in enumerate(all_sigs):
        if PRE_FROM <= s["blockTime"] <= want and len([k for _, k in starts if k == "pre"]) < args.pre_cutoff:
            starts.append((i, "pre"))
            want = s["blockTime"] - 8 * 3600
    for i, kind in starts:
        if (kind == "recent" and n_recent >= args.recent) or (kind == "pre" and n_pre >= args.pre_cutoff):
            continue
        for s in all_sigs[i:i + 8]:
            if kind == "pre" and s["blockTime"] >= CUTOFF:
                break
            r = coin_record(s, args.rpc)
            if r is None or r["mint"] in have:
                continue
            g = gap_stats(r["buys"])
            print(f"  {kind}: {r['mint'][:8]} g={time.strftime('%m-%d %H:%M', time.gmtime(r['g']))} "
                  f"buys={len(r['buys'])} gap={g.get('gap_median')} slots, {g.get('ms_per_slot', 0):.0f} ms/slot, "
                  f"last at {r['buys'][-1]['t'] - r['g']} s", flush=True)
            coins.append(r)
            have.add(r["mint"])
            if kind == "recent":
                n_recent += 1
            else:
                n_pre += 1
            f.write_text(json.dumps(coins))
            break
        else:
            print(f"  {kind}: no boosted SOL coin within 8 migrations of "
                  f"{time.strftime('%m-%d %H:%M', time.gmtime(all_sigs[i]['blockTime']))}", flush=True)
    print(f"{len(coins)} coins ({n_pre} pre-cutoff); calls: {dict(CALLS)}")


# ---- network: the pool's signatures around every agent buy ---------------------------------------------------------

def pool_sigs_between(pool: str, newest_sig: str, oldest_sig: str, oldest_slot: int, rpc: str,
                      max_pages: int = 14) -> list[dict]:
    out, before = [], newest_sig
    for _ in range(max_pages):
        opt = {"limit": 1000, "before": before, "until": oldest_sig}
        page = call("getSignaturesForAddress", [pool, opt], rpc) or []
        if not page:
            break
        out += page
        before = page[-1]["signature"]
        if len(page) < 1000 or (page[-1].get("slot") or 0) <= oldest_slot:
            break
    return out


def hist(args) -> None:
    out = Path(args.out)
    coins = [c for c in json.loads((out / "coins.json").read_text()) if not c["pre_cutoff"]]
    f = out / "hist.json"
    rows = json.loads(f.read_text()) if f.exists() else {}
    for c in coins:
        if c["mint"] in rows:
            continue
        sigs = pool_sigs_between(c["pool"], c["buys"][-1]["sig"], c["mig_sig"], c["g_slot"], args.rpc)
        h = slot_hist(sigs, c["buys"][:-1])
        h["gap"] = gap_stats(c["buys"])
        h["gap"]["turn_pos"] = dict(h["gap"]["turn_pos"])
        rows[c["mint"]] = h
        f.write_text(json.dumps(rows))
        print(f"  {c['mint'][:8]}: {h['pool_txs']} pool txs over {h['span_slots']} slots, {h['buys']} buys covered;"
              f" same slot before/after the agent {h['same_before']}/{h['same_after']}", flush=True)
    print(f"calls: {dict(CALLS)}")


# ---- network: the blocks around agent buys in our sale's window ---------------------------------------------------

def blocks(args) -> None:
    out = Path(args.out)
    coins = [c for c in json.loads((out / "coins.json").read_text()) if not c["pre_cutoff"]]
    f = out / "blocks.json"
    rows = json.loads(f.read_text()) if f.exists() else []
    done = {(r["mint"], r["slot"]) for r in rows}
    for c in coins:
        cand = [b for b in c["buys"] if SALE_WINDOW[0] <= b["t"] - c["g"] <= SALE_WINDOW[1]]
        step = max(1, len(cand) // args.per_coin)
        for b in cand[::step][:args.per_coin]:
            if (c["mint"], b["slot"]) in done:
                continue
            S = b["slot"]
            rec = {"mint": c["mint"], "slot": S, "t": b["t"] - c["g"], "agent_idx": b["idx"], "blocks": {}}
            for off in (-5, 0, 1):
                blk = call("getBlock", [S + off, BLOCK_OPTS], args.rpc)
                if blk is None:
                    rec["blocks"][str(off)] = None
                    continue
                rec["blocks"][str(off)] = {"n_txs": len(blk.get("transactions") or []),
                                           "rows": pool_rows(blk, S + off, c["pool"])}
            rows.append(rec)
            f.write_text(json.dumps(rows))
            b0 = rec["blocks"].get("0") or {}
            sells = [r for r in b0.get("rows", []) if r["sells"] and not r["failed"]]
            print(f"  {c['mint'][:8]} {rec['t']:.0f} s slot {S}: block {b0.get('n_txs')} txs, pool rows"
                  f" {len(b0.get('rows', []))}, sales {len(sells)} (agent idx {b['idx']})", flush=True)
    print(f"calls: {dict(CALLS)}")


# ---- network: the price path after agent buys on pre-cutoff pools ---------------------------------------------------

def path(args) -> None:
    out = Path(args.out)
    coins = [c for c in json.loads((out / "coins.json").read_text()) if c["pre_cutoff"]]
    f = out / "path.json"
    rows = json.loads(f.read_text()) if f.exists() else []
    done = {(r["mint"], r["slot"]) for r in rows}
    for c in coins:
        assert c["g"] < CUTOFF
        buys = c["buys"]
        for k in range(len(buys) - 1):
            b, nxt = buys[k], buys[k + 1]
            if not (PATH_WINDOW[0] <= b["t"] - c["g"] <= PATH_WINDOW[1]) or (c["mint"], b["slot"]) in done:
                continue
            S = b["slot"]
            opt = {"limit": 1000, "before": nxt["sig"], "until": b["sig"]}
            sigs = call("getSignaturesForAddress", [c["pool"], opt], args.rpc) or []
            ok = sorted(((s["slot"], s.get("transactionIndex") or 0, s["signature"]) for s in sigs
                         if s.get("err") is None and s["signature"] != b["sig"]))
            want = [s for s in ok if s[0] <= S + FULL_SLOTS][:MAX_FULL]
            # capped: the last read slot may hold unread trades too, so only the slots before it are complete
            full_cut = want[-1][0] - 1 if len(want) == MAX_FULL and want[-1][0] < S + FULL_SLOTS else S + FULL_SLOTS
            for L in SAMPLE_SLOTS:
                s = next((s for s in ok if s[0] >= S + L), None)
                if s and s not in want:
                    want.append(s)
            rec = {"mint": c["mint"], "slot": S, "idx": b["idx"] or 0, "t": b["t"] - c["g"], "agent": None,
                   "trades": [], "n_sigs": len(sigs), "n_ok": len(ok), "full_cut": full_cut,
                   "ms_per_slot": gap_stats(buys).get("ms_per_slot")}
            atx = call("getTransaction", [b["sig"], TX_OPTS], args.rpc)
            if atx:
                ev = [t for t in amm_events(atx, c["pool"]) if t["buy"]]
                rec["agent"] = ev[0] if ev else None
            for slot, idx, sig in sorted(want):
                tx = call("getTransaction", [sig, TX_OPTS], args.rpc)
                if not tx or (tx.get("meta") or {}).get("err") is not None:
                    continue
                for t in amm_events(tx, c["pool"]):
                    rec["trades"].append({"slot": slot, "idx": idx, **t})
            rows.append(rec)
            f.write_text(json.dumps(rows))
            p = path_of(rec, (1, 5, 10, 20, 50))
            lift = (p[0] / p[-1] - 1) * 100 if p and p.get(0) and p.get(-1) else float("nan")
            print(f"  {c['mint'][:8]} {rec['t']:.0f} s: {len(ok)} pool txs to the next buy, {len(rec['trades'])} read;"
                  f" lift {lift:+.2f}%", flush=True)
    print(f"calls: {dict(CALLS)}")


# ---- network: websocket against polling, live -------------------------------------------------------------------

def supply_of(acc_data_b64: str) -> int | None:
    try:
        raw = base64.b64decode(acc_data_b64)
        return struct.unpack_from("<Q", raw, 36)[0] if len(raw) >= 44 else None
    except (ValueError, struct.error):
        return None


async def ws_run(mint: str, g: float, seconds: float, rpc: str, ws_url: str, poll_s: float) -> dict:
    import websockets

    ws_events, slot_events, polls = [], [], []
    t_end = time.time() + seconds

    async def subscribe() -> None:
        async with websockets.connect(ws_url, open_timeout=20, max_size=8 * 2 ** 20) as ws:
            await ws.send(json.dumps({"jsonrpc": "2.0", "id": 1, "method": "accountSubscribe",
                                      "params": [mint, {"encoding": "base64", "commitment": "processed"}]}))
            await ws.send(json.dumps({"jsonrpc": "2.0", "id": 2, "method": "slotSubscribe"}))
            while time.time() < t_end:
                try:
                    m = json.loads(await asyncio.wait_for(ws.recv(), 15))
                except asyncio.TimeoutError:
                    continue
                now = time.time()
                if m.get("method") == "accountNotification":
                    v = m["params"]["result"]
                    ws_events.append({"at": now, "slot": v["context"]["slot"],
                                      "supply": supply_of(v["value"]["data"][0])})
                elif m.get("method") == "slotNotification":
                    slot_events.append({"at": now, "slot": m["params"]["result"]["slot"]})

    async def poll() -> None:
        loop = asyncio.get_running_loop()
        while time.time() < t_end:
            t0 = time.time()
            body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "getAccountInfo",
                               "params": [mint, {"encoding": "base64", "commitment": "processed"}]}).encode()

            def go() -> dict:
                req = urllib.request.Request(rpc, data=body, headers={"content-type": "application/json"})
                with urllib.request.urlopen(req, timeout=20) as r:
                    return json.loads(r.read())
            try:
                d = await loop.run_in_executor(None, go)
                v = d["result"]
                polls.append({"asked": t0, "at": time.time(), "slot": v["context"]["slot"],
                              "supply": supply_of(v["value"]["data"][0])})
            except Exception as exc:  # noqa: BLE001
                polls.append({"asked": t0, "at": time.time(), "error": type(exc).__name__})
            await asyncio.sleep(max(0.0, poll_s - (time.time() - t0)))

    await asyncio.gather(subscribe(), poll())
    return {"mint": mint, "g": g, "ws": ws_events, "slots": slot_events, "polls": polls, "poll_s": poll_s}


def ws(args) -> None:
    """Wait for a fresh boosted graduate, then watch its mint for --seconds."""
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    ws_url = "wss://" + args.rpc[len("https://"):]
    mint = g = None
    for _ in range(60):
        page = call("getSignaturesForAddress", [MIGRATION_WALLET, {"limit": 5}], args.rpc, cache=False) or []
        fresh = [s for s in page if s.get("err") is None and time.time() - (s.get("blockTime") or 0) < 45]
        for s in fresh:
            tx = call("getTransaction", [s["signature"], TX_OPTS], args.rpc)
            m = coin_of(tx) if tx else None
            if m:
                mint, g = m, s["blockTime"]
                break
        if mint:
            break
        time.sleep(8)
    if not mint:
        print("no fresh graduation found")
        return
    print(f"watching {mint[:8]} from g+{time.time() - g:.0f} s for {args.seconds} s", flush=True)
    rec = asyncio.run(ws_run(mint, g, args.seconds, args.rpc, ws_url, args.poll_s))
    f = out / "ws.json"
    recs = json.loads(f.read_text()) if f.exists() else []
    recs.append(rec)
    f.write_text(json.dumps(recs))
    print(ws_table(rec))


def ws_table(rec: dict) -> str:
    """Each supply drop (an agent buy): when the websocket said so, when the poll first saw it."""
    drops = []
    last = None
    for e in rec["ws"]:
        if e["supply"] is not None and last is not None and e["supply"] < last:
            drops.append(e)
        last = e["supply"] if e["supply"] is not None else last
    slot_at = {s["slot"]: s["at"] for s in rec["slots"]}
    lines, ws_lag, poll_lag, rtts = [], [], [], []
    for p in rec["polls"]:
        if "at" in p and "asked" in p and "error" not in p:
            rtts.append(p["at"] - p["asked"])
    for d in drops:
        seen = next((p for p in rec["polls"] if "supply" in p and p["supply"] is not None and p["supply"] <= d["supply"]
                     and p["at"] >= d["at"] - 1.0), None)
        s_at = slot_at.get(d["slot"])
        if s_at is not None:
            ws_lag.append(d["at"] - s_at)
        if seen is not None and s_at is not None:
            poll_lag.append(seen["at"] - s_at)
        gap = (seen["at"] - d["at"]) if seen else float("nan")
        lines.append(f"  slot {d['slot']}: ws {d['at'] - (s_at or d['at']):+.3f} s after the slot's notice; "
                     f"poll saw it {gap:+.2f} s after the websocket")
    head = (f"{len(drops)} supply drops (agent buys) in {len(rec['ws'])} notifications; websocket lag after the slot "
            f"notice median {st.median(ws_lag) if ws_lag else float('nan'):.3f} s; the {rec['poll_s']} s poll saw them "
            f"median {st.median(poll_lag) if poll_lag else float('nan'):.2f} s after the slot (RTT median "
            f"{st.median(rtts) if rtts else float('nan'):.3f} s, {len(rec['polls'])} polls)")
    return head + "\n" + "\n".join(lines)


# ---- analyse ----------------------------------------------------------------------------------------------------

def analyse(args) -> dict:
    out = Path(args.out)
    coins = json.loads((out / "coins.json").read_text())
    summary: dict[str, Any] = {}
    recent = [c for c in coins if not c["pre_cutoff"]]
    print(f"== coins: {len(recent)} recent (mechanism), {sum(c['pre_cutoff'] for c in coins)} pre-cutoff (prices)")

    # 1. the agent's rhythm in slots, and the prediction error
    gaps, errs, ms, turn, idxs = [], [], [], Counter(), []
    for c in recent:
        g = gap_stats(c["buys"])
        gaps += [[x] for x in g["gaps"]]
        errs += g["pred_err"]
        ms.append(g["ms_per_slot"])
        turn.update(g["turn_pos"])
        idxs += [i for i in g["block_idx"] if i is not None]
    flat = [x[0] for x in gaps]
    within = {k: sum(1 for e in errs if abs(e) <= k) / len(errs) for k in (0, 1, 2, 3, 5)} if errs else {}
    summary["rhythm"] = {"gaps_n": len(flat), "gap_median": st.median(flat), "gap_p10": lp.pctl(flat, 10),
                         "gap_p90": lp.pctl(flat, 90), "gap_counts": dict(Counter(flat).most_common(8)),
                         "ms_per_slot_median": st.median(ms), "pred_err_n": len(errs),
                         "pred_err_abs_median": st.median([abs(e) for e in errs]) if errs else None,
                         "pred_within": within, "turn_pos": dict(turn),
                         "agent_block_idx_p50": lp.pctl(idxs, 50), "agent_block_idx_p25": lp.pctl(idxs, 25)}
    print(f"\n== 1. RHYTHM: {len(flat)} gaps, median {st.median(flat):.0f} slots (p10 {lp.pctl(flat, 10)}, p90 "
          f"{lp.pctl(flat, 90)}), {st.median(ms):.0f} ms a slot; gap counts {dict(Counter(flat).most_common(8))}")
    print(f"   predicting the next buy's slot from the median gap so far: |error| median "
          f"{summary['rhythm']['pred_err_abs_median']} slots; within 0/1/2/3/5 slots: "
          + ", ".join(f"{100 * v:.0f}%" for v in within.values()))
    print(f"   the agent's slot in the leader's 4-slot turn (slot mod 4): {dict(sorted(turn.items()))}; its index in"
          f" the block p25/p50 {lp.pctl(idxs, 25)}/{lp.pctl(idxs, 50)}")

    # 2. the crowd's reaction by slot offset
    f = out / "hist.json"
    if f.exists():
        rows = json.loads(f.read_text())
        tot, buys = Counter(), 0
        same_b = same_a = 0
        for h in rows.values():
            buys += h["buys"]
            same_b += h["same_before"]
            same_a += h["same_after"]
            for k, v in h["counts"].items():
                tot[int(k)] += v
        base = st.mean(tot[k] for k in range(HIST_LO, -2)) if buys else 0.0
        per = {k: tot[k] / buys for k in sorted(tot)} if buys else {}
        summary["hist"] = {"buys": buys, "per_slot": {str(k): round(v, 3) for k, v in per.items()},
                           "baseline": round(base / buys, 3) if buys else None,
                           "same_before": same_b / buys if buys else None,
                           "same_after": same_a / buys if buys else None,
                           "excess": {str(k): round((tot[k] - base) / buys, 3) for k in range(0, HIST_HI + 1)} if buys
                           else {}}
        print(f"\n== 2. THE CROWD'S REACTION (signatures only, {len(rows)} coins, {buys} agent buys): successful pool"
              f" transactions a slot by offset from the buy; baseline (offsets -10..-3) {base / buys:.2f} a slot")
        print("   " + "  ".join(f"{k:+d}:{per[k]:.2f}" for k in sorted(per)))
        print(f"   in the agent's own slot: {same_b / buys:.2f} before its position, {same_a / buys:.2f} after; "
              f"excess over the baseline at +0/+1/+2/+3/+4/+5: "
              + ", ".join(f"{(tot[k] - base) / buys:+.2f}" for k in range(0, 6)))
        # coin by coin, so one busy pool can't hide a reaction on the quiet ones: each coin's count in the slots
        # after the buy as a ratio of its own baseline
        ratios = {k: [] for k in range(0, 6)}
        for h in rows.values():
            b = st.mean(h["counts"].get(str(k), 0) for k in range(HIST_LO, -2))
            if b > 0:
                for k in ratios:
                    ratios[k].append(h["counts"].get(str(k), 0) / b)
        summary["hist"]["ratio_median_by_coin"] = {str(k): round(st.median(v), 2) for k, v in ratios.items() if v}
        summary["hist"]["ratio_max_by_coin"] = {str(k): round(max(v), 2) for k, v in ratios.items() if v}
        print("   coin by coin, slots +0..+5 as a ratio of the coin's own baseline, median (max): "
              + ", ".join(f"{st.median(v):.2f} ({max(v):.2f})" for v in ratios.values() if v))

    # 3. who sells in the agent's block and the next
    f = out / "blocks.json"
    if f.exists():
        recs = json.loads(f.read_text())
        summary["blocks"] = block_tables(recs)

    # 4. the price path (pre-cutoff pools only)
    f = out / "path.json"
    if f.exists():
        recs = json.loads(f.read_text())
        summary["path"] = path_tables(recs)

    f = out / "ws.json"
    if f.exists():
        for rec in json.loads(f.read_text()):
            print("\n== 5. WEBSOCKET vs POLL (live): " + ws_table(rec))
    (out / "summary.json").write_text(json.dumps(summary, indent=1, default=str))
    return summary


def block_tables(recs: list[dict]) -> dict:
    def sales(rows: list[dict]) -> list[dict]:
        return [r for r in rows if r["sells"] and not r["failed"] and not r["agent"]]

    n = len(recs)
    ctrl = [sales((r["blocks"].get("-5") or {}).get("rows", [])) for r in recs if r["blocks"].get("-5")]
    own_before, own_after, nxt, adjacent = [], [], [], 0
    for r in recs:
        b0 = r["blocks"].get("0")
        if not b0:
            continue
        ai = next((x["idx"] for x in b0["rows"] if x["agent"]), r["agent_idx"])
        own_before.append([x for x in sales(b0["rows"]) if x["idx"] < ai])
        own_after.append([x for x in sales(b0["rows"]) if x["idx"] > ai])
        adjacent += sum(1 for x in sales(b0["rows"]) if x["idx"] == ai + 1)
        b1 = r["blocks"].get("1")
        if b1:
            nxt.append(sales(b1["rows"]))

    def mean_n(groups: list[list[dict]]) -> float:
        return st.mean(len(g) for g in groups) if groups else float("nan")

    def any_share(groups: list[list[dict]]) -> float:
        return sum(1 for g in groups if g) / len(groups) if groups else float("nan")

    def sol(groups: list[list[dict]]) -> float:
        return st.mean(sum(t["sol"] for x in g for t in x["sells"]) / 1e9 for g in groups) if groups else float("nan")

    def profile(groups: list[list[dict]], label: str) -> dict:
        xs = [x for g in groups for x in g]
        if not xs:
            return {"label": label, "n": 0}
        apps = Counter(a for x in xs for a in (x["apps"] or ["(none)"]))
        prio = [x["prio"] for x in xs]
        return {"label": label, "n": len(xs),
                "jito": sum(1 for x in xs if x["jito"]) / len(xs),
                "helius": sum(1 for x in xs if x["helius"]) / len(xs),
                "other_relay": sum(1 for x in xs if x["other"]) / len(xs),
                "jito_tip_p50": lp.pctl([x["jito"] for x in xs if x["jito"]], 50),
                "prio_p50": lp.pctl(prio, 50), "prio_p90": lp.pctl(prio, 90),
                "no_prio": sum(1 for p in prio if p == 0) / len(xs),
                "cu_limit_p50": lp.pctl([x["cu_limit"] for x in xs if x["cu_limit"]], 50),
                "v1_share": sum(1 for x in xs if x["version"] == "1") / len(xs),
                "sol_p50": lp.pctl([sum(t["sol"] for t in x["sells"]) / 1e9 for x in xs], 50),
                "apps": [(KNOWN_PROGRAMS.get(a, a[:12]), c) for a, c in apps.most_common(8)],
                "signers_distinct": len({x["signer"] for x in xs})}

    tab = {"agent_buys": n, "ctrl_sales_per_block": mean_n(ctrl), "own_before_per_block": mean_n(own_before),
           "own_after_per_block": mean_n(own_after), "next_per_block": mean_n(nxt),
           "any_ctrl": any_share(ctrl), "any_before": any_share(own_before), "any_after": any_share(own_after),
           "any_next": any_share(nxt), "adjacent_after_agent": adjacent,
           "sol_ctrl": sol(ctrl), "sol_before": sol(own_before), "sol_after": sol(own_after), "sol_next": sol(nxt),
           "block_txs_p50": lp.pctl([(r["blocks"].get("0") or {}).get("n_txs", 0) for r in recs], 50),
           "profiles": [profile(ctrl, "control block (S-5)"), profile(own_before, "agent's block, before it"),
                        profile(own_after, "agent's block, after it"), profile(nxt, "next block (S+1)")]}
    print(f"\n== 3. SALES AROUND THE AGENT'S BUY ({n} buys at {SALE_WINDOW[0]:.0f}-{SALE_WINDOW[1]:.0f} s, recent "
          f"coins; blocks of ~{tab['block_txs_p50']} transactions)")
    print(f"   sales a block: control S-5 {tab['ctrl_sales_per_block']:.2f} | agent's block before it "
          f"{tab['own_before_per_block']:.2f}, after it {tab['own_after_per_block']:.2f} | next block "
          f"{tab['next_per_block']:.2f}")
    print(f"   share of buys with a sale: control {tab['any_ctrl']:.0%} | before {tab['any_before']:.0%}, after "
          f"{tab['any_after']:.0%} | next {tab['any_next']:.0%}; right after the agent (index+1): {adjacent}")
    print(f"   SOL sold a block: control {tab['sol_ctrl']:.2f} | before {tab['sol_before']:.2f}, after "
          f"{tab['sol_after']:.2f} | next {tab['sol_next']:.2f}")
    for p in tab["profiles"]:
        if p["n"]:
            print(f"   {p['label']}: n {p['n']}, signers {p['signers_distinct']}, Jito {p['jito']:.0%} (tip p50 "
                  f"{p['jito_tip_p50']}), Helius {p['helius']:.0%}, other relay {p['other_relay']:.0%}; priority "
                  f"p50/p90 {p['prio_p50']}/{p['prio_p90']} lamports, none {p['no_prio']:.0%}; cu limit p50 "
                  f"{p['cu_limit_p50']}; v1 {p['v1_share']:.0%}; sale p50 {p['sol_p50']} SOL")
            print(f"      programs: {p['apps']}")
    return tab


def path_tables(recs: list[dict]) -> dict:
    lags = tuple(range(1, FULL_SLOTS + 1)) + SAMPLE_SLOTS
    by_coin: dict[str, list[dict]] = defaultdict(list)
    for r in recs:
        p = path_of(r, lags)
        if p and p.get(0) and p.get(-1):
            by_coin[r["mint"]].append({"p": p, "ms": r.get("ms_per_slot") or 212.0, "t": r["t"]})
    n = sum(len(v) for v in by_coin.values())
    print(f"\n== 4. THE PRICE AFTER THE AGENT'S BUY (pre-cutoff pools: {len(by_coin)} coins, {n} buys at "
          f"{PATH_WINDOW[0]:.0f}-{PATH_WINDOW[1]:.0f} s). Points of the stake against selling right after the buy "
          f"(mean, 95% CI resampling coins)")
    lift = boot_mean([[100 * (x["p"][0] / x["p"][-1] - 1) for x in v] for v in by_coin.values()])
    print(f"   the buy's lift (right after / right before): {lift[0]:+.2f}% [{lift[1]:+.2f}, {lift[2]:+.2f}]")
    secs = (0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 4.0, 5.0, 6.0, 8.0, 10.0)
    table: dict[str, Any] = {"coins": len(by_coin), "buys": n, "lift_pct": lift, "at": {}}

    def at(x: dict, s: float) -> float | None:
        """Points at s seconds after the buy: the price at the slot lag that covers s (the latest state known)."""
        L = int(s * 1000 / x["ms"])
        known = [k for k in x["p"] if 0 <= k <= L]
        if not known:
            return None
        return points(x["p"][max(known)], x["p"][0])

    line = []
    for s in secs:
        vals = [[v for v in (at(x, s) for x in xs) if v is not None] for xs in by_coin.values()]
        vals = [v for v in vals if v]
        m = boot_mean(vals)
        table["at"][str(s)] = m
        line.append(f"{s:g}s {m[0]:+.2f}")
    print("   " + ", ".join(line))
    for a, b in ((1.0, 2.0), (1.0, 3.0), (0.5, 3.0), (2.0, 4.0), (3.0, 6.0)):
        vals = []
        for xs in by_coin.values():
            v = [(at(x, b) - at(x, a)) / (b - a) for x in xs if at(x, a) is not None and at(x, b) is not None]
            if v:
                vals.append(v)
        m = boot_mean(vals)
        table[f"slope_{a:g}_{b:g}"] = m
        print(f"   points a second, {a:g} -> {b:g} s: {m[0]:+.2f} [{m[1]:+.2f}, {m[2]:+.2f}] (median coin "
              f"{st.median(st.mean(v) for v in vals):+.2f})")
    # the share of the lift still there
    for s in (1.0, 2.0, 3.0, 5.0):
        vals = [[100 * (x["p"][max(k for k in x["p"] if 0 <= k <= int(s * 1000 / x['ms']))] / x["p"][-1] - 1)
                 for x in xs] for xs in by_coin.values()]
        m = boot_mean(vals)
        table[f"vs_before_{s:g}"] = m
        print(f"   price {s:g} s after the buy against right before it: {m[0]:+.2f}% [{m[1]:+.2f}, {m[2]:+.2f}]")
    return table


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["pick", "hist", "blocks", "path", "ws", "analyse"])
    ap.add_argument("--out", default="research/sale_landing")
    ap.add_argument("--cache", default="/tmp/sale_landing_cache")
    ap.add_argument("--rpc", default=RPC)
    ap.add_argument("--recent", type=int, default=12)
    ap.add_argument("--pre-cutoff", type=int, default=0)
    ap.add_argument("--every-min", type=float, default=60.0)
    ap.add_argument("--per-coin", type=int, default=3)
    ap.add_argument("--seconds", type=float, default=330.0)
    ap.add_argument("--poll-s", type=float, default=2.0)
    args = ap.parse_args()
    set_cache(Path(args.cache))
    {"pick": pick, "hist": hist, "blocks": blocks, "path": path, "ws": ws, "analyse": analyse}[args.mode](args)


if __name__ == "__main__":
    main()
