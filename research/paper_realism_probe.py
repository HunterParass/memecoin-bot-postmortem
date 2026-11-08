"""Is paper's fill model realistic for the chain-era coins? Real single trades on the chain next to what paper charges
(Nov 8; the write-up: research/PAPER_REALISM_NOV08.md).

Nothing here signs or sends. Every call is a read on the public RPC (--rpc), one every --gap seconds (3.4 s = under
0.3 requests a second, 20 agents share the endpoint), each transaction cached on disk once.

WHAT PAPER CHARGES (memebot/execution/paper.py, memebot/risk/costs.py; the bot's defaults): a curve buy pays 1.25%
venue fee, a price impact of size/60 SOL, a random extra slippage of 0.2-1.0 x 0.8% (mean 0.48%), the network fee
(0.000105 SOL) and a 4% chance of failing after paying that fee; the fill price is the curve's price read again after
900 ms. A PumpSwap sale pays the market-cap tier fee (1.25% under 420 SOL, 1.20% to 1,470), the constant-product
impact against the pool's SOL side (virtual BOOST SOL included), the same extra slippage, the fee and the 4% failure.

WHAT THIS MEASURES (mechanism only: single trades, their fees, impact, the price's move in the second or two before
them, failed attempts; no buy-to-sale return is computed or printed, and no pool price level is printed):
  collect   recent BOOST graduations from pump.fun's migration wallet (SOL-quoted, not Mayhem, boost credited, a real
            climb). For each coin: the curve's transactions back from the migration until the price was under 80% of
            the graduation price (the stretch our buy lands in); the pool's transactions g+278 .. g+322 s (our sale
            lands 294-306 s); failed signatures in both with their error codes; a few failed pool transactions decoded
            for their sell size.
  analyse   curve buys of 0.05-0.10 SOL made at 85-97% of the graduation price: the fee the event charged, the fill
            against the curve's marginal price just before it (the trade's own impact), the move of the curve in the
            ~1 s and ~2 s before it (2 and 5 slots), the network fee and tips the buyer paid, the share of curve
            attempts that failed (slippage vs other). PumpSwap sales of 0.05-0.10 SOL at 280-320 s: the same, with the
            impact as tokens / (pool tokens + tokens) (exact for a constant-product pool whatever its virtual SOL),
            the price path in the 5 s after each buyback purchase (what each second of sale latency costs), failed
            attempts. Then paper's charges at the same sizes, component by component, in points of a round trip,
            with 90% intervals resampling coins. --mev DIR adds the MEV probe's Nov 6 cache (research/mev_probe.py,
            the same windows, its own record layout).

Run:  python research/paper_realism_probe.py collect --out data/paper_realism --coins 8 --hours 6
      python research/paper_realism_probe.py analyse --out data/paper_realism [--mev data/mev]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import random
import statistics as st
import struct
import sys
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import base58
import httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "research"))
import cost_audit as ca  # noqa: E402
import landing_probe as lp  # noqa: E402
import margin_study as ms  # noqa: E402
import quote_boost_study as qb  # noqa: E402

from memebot.constants import PUMP_AMM_PROGRAM, PUMP_COMPLETE_VIRTUAL_SOL, SOL_MINT  # noqa: E402

RPC_URL = "https://api.mainnet-beta.solana.com"
MIGRATION_WALLET = "9C4nRvhhVquCKATjDCx5FKvNS9PNgNqgyWy9AcoDjYv5"
AGENT = "HTVZVEQMBsNanubDPTs3CxDAEGNFQHJY8c1441iy2S5r"
CUT = datetime(2026, 10, 17, tzinfo=timezone.utc).timestamp()   # blinding: no price level printed at or after it
K_RAW = 30 * 10**9 * 1_073_000_000 * 10**6       # the standard curve's constant, in lamports x raw tokens
GRAD_V_SOL = PUMP_COMPLETE_VIRTUAL_SOL * 1e9     # virtual SOL at completion (lamports): the price is (v_sol / this)^2
TX_OPTS = {"encoding": "json", "maxSupportedTransactionVersion": 1, "commitment": "confirmed"}
MIN_AGE_S = 12 * 60          # a pool younger than this hasn't finished our sale window
STOP_FRAC = 0.80             # the curve stretch ends (going back) at a trade made under this level
MAX_CURVE_TX = 150
MAX_BACK_S = 7200.0
POOL_WINDOW = (278.0, 322.0)
MAX_POOL_TX = 150
MAX_POOL_PAGES = 8
MAX_FAILED_TX = 12           # failed pool transactions decoded a coin (their sell size and error)
OUR_SOL = (0.05, 0.10)
OUR_LEVEL = (0.85, 0.97)
SALE_WINDOW = (280.0, 320.0)
PAPER = {"curve_fee": 1.25, "slip_mean": 0.48, "fail_rate": 0.04, "tx_fee_sol": 0.000105, "latency_s": 0.9,
         "account_sol": 0.00001}
SELL_DISC = hashlib.sha256(b"global:sell").digest()[:8]          # pump_amm's `sell` instruction (anchor)


def utc(ts: float) -> str:
    return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


# ------------------------------------------------------------------------------------------------------ the RPC

class Rpc:
    """The public RPC, one call every `gap` s, 429s waited out, transactions cached on disk."""

    def __init__(self, url: str, gap: float, cache: Path) -> None:
        self.http = httpx.Client(timeout=60.0)
        self.url, self.gap, self.last, self.calls, self.limited = url, gap, 0.0, 0, 0
        self.cache = cache
        cache.mkdir(parents=True, exist_ok=True)

    def call(self, method: str, params: list) -> Any:
        for attempt in range(40):
            wait = self.last + self.gap - time.time()
            if wait > 0:
                time.sleep(wait)
            self.last = time.time()
            self.calls += 1
            try:
                r = self.http.post(self.url, json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params})
                body = r.json() if r.status_code != 429 else {"error": {"code": 429}}
            except (httpx.HTTPError, ValueError) as exc:
                print(f"   ({method}: {type(exc).__name__}; retrying)", flush=True)
                time.sleep(5.0)
                continue
            err = body.get("error")
            if err is None:
                return body.get("result")
            code = err.get("code") if isinstance(err, dict) else None
            if code in (429, -32005, -32007, -32009, -32014, -32016, -32429):
                self.limited += 1
                time.sleep(4.0 + random.random() * 4.0 + min(attempt, 10) * 2)
                continue
            if code == 413:
                self.limited += 1
                time.sleep(60.0)
                continue
            raise RuntimeError(f"{method}: {err}")
        raise RuntimeError(f"{method}: gave up")

    def tx(self, sig: str) -> dict | None:
        f = self.cache / f"{sig}.json"
        if f.exists():
            return json.loads(f.read_text())
        tx = self.call("getTransaction", [sig, TX_OPTS])
        if tx is None:
            return None
        meta = tx.get("meta") or {}
        keep = {"slot": tx.get("slot"), "blockTime": tx.get("blockTime"), "version": tx.get("version"),
                "meta": {k: meta.get(k) for k in ("err", "fee", "logMessages", "innerInstructions", "preTokenBalances",
                                                   "postTokenBalances", "loadedAddresses", "preBalances",
                                                   "postBalances", "computeUnitsConsumed")},
                "transaction": tx.get("transaction")}
        f.write_text(json.dumps(keep))
        return keep

    def sigs(self, address: str, limit: int = 1000, before: str | None = None) -> list[dict]:
        opts: dict[str, Any] = {"limit": limit}
        if before:
            opts["before"] = before
        return self.call("getSignaturesForAddress", [address, opts]) or []


def slim_sig(s: dict) -> dict:
    err = s.get("err")
    code = None
    if isinstance(err, dict):
        ie = err.get("InstructionError")
        if isinstance(ie, list) and len(ie) == 2 and isinstance(ie[1], dict):
            code = ie[1].get("Custom")
        elif isinstance(ie, list) and len(ie) == 2:
            code = str(ie[1])
        else:
            code = next(iter(err.keys()), None)
    return {"sig": s["signature"], "slot": s.get("slot"), "t": s.get("blockTime"), "ok": err is None, "err": code}


# ------------------------------------------------------------------------------------------------------ decoding

def _u64(raw: bytes, off: int) -> int:
    return struct.unpack_from("<Q", raw, off)[0] if len(raw) >= off + 8 else 0


def curve_trades(tx: dict, mint: str) -> list[dict]:
    """pump.fun TradeEvents of the coin: side, user, the curve's SOL (net), the fee charged (protocol + creator),
    tokens, the virtual reserves after the trade."""
    out = []
    for e in ca.pump_events(tx):
        if e.get("mint") != mint:
            continue
        out.append({"buy": bool(e["is_buy"]), "user": e["user"], "net": e["sol_raw"], "tok": e["tokens_raw"],
                    "fee": int(e["fee"]) + int(e["creator_fee"]), "v_sol": e["v_sol"], "v_tok": e["v_tok"]})
    return out


def amm_trades(tx: dict, pool: str) -> list[dict]:
    """PumpSwap Buy/SellEvents of the pool: side, user, tokens, the pool's real reserves before the trade, the gross SOL
    (before fees) and the user's SOL (after them), the fee basis points charged."""
    out = []
    for raw in ca.payloads(tx):
        if raw[:8] not in (ms.BUY_EVENT, ms.SELL_EVENT) or len(raw) < 184:
            continue
        if ca._pk(raw, 120) != pool:
            continue
        sell = raw[:8] == ms.SELL_EVENT
        # pump_amm IDL: coin_creator_fee_basis_points at 344; a sale also carries buyback_fee_basis_points (376) and
        # the pool's virtual_quote_reserves (i128 at 392: the BOOST SOL the price is made of)
        virtual = int.from_bytes(raw[392:408], "little", signed=True) if sell and len(raw) >= 408 else None
        out.append({"buy": not sell, "user": ca._pk(raw, 152), "tok": _u64(raw, 16),
                    "limit": _u64(raw, 24), "pool_tok": _u64(raw, 48), "pool_sol": _u64(raw, 56),
                    "gross": _u64(raw, 64), "sol": _u64(raw, 112), "lp_bps": _u64(raw, 72),
                    "protocol_bps": _u64(raw, 88), "creator_bps": _u64(raw, 344) if len(raw) >= 352 else None,
                    "buyback_bps": _u64(raw, 376) if sell and len(raw) >= 384 else None, "virtual": virtual})
    return out


def reduce_tx(tx: dict, mint: str, pool: str) -> dict:
    row = lp.tx_row(tx, AGENT)
    return {"slot": tx.get("slot"), "t": tx.get("blockTime"), "signer": row["signer"], "agent": row["agent"],
            "failed": row["failed"], "fee": int((tx.get("meta") or {}).get("fee") or 0),
            "prio": row["priority_lamports"], "jito": row["jito_tip"], "helius": row["helius_tip"],
            "other_tip": row["other_relay_tip"], "cu_used": row["cu_used"],
            "curve": curve_trades(tx, mint), "pool": amm_trades(tx, pool)}


def failed_sell(tx: dict) -> dict | None:
    """A failed PumpSwap transaction's sell instruction: tokens in and the minimum SOL out it asked for."""
    keys, _ = lp.keys_of(tx)
    msg = (tx.get("transaction") or {}).get("message") or {}
    for ix in msg.get("instructions") or []:
        i = ix.get("programIdIndex")
        if i is None or i >= len(keys) or keys[i] != PUMP_AMM_PROGRAM:
            continue
        try:
            data = base58.b58decode(ix.get("data") or "")
        except ValueError:
            continue
        if data[:8] == SELL_DISC and len(data) >= 24:
            return {"tok": _u64(data, 8), "min_sol": _u64(data, 16)}
    return None


def migration_of(rpc: Rpc, sig: str) -> dict | None:
    tx = rpc.tx(sig)
    if tx is None or (tx.get("meta") or {}).get("err") is not None:
        return None
    evs = qb.events_of(tx)
    mig = next((d for n, d in evs if n == "CompletePumpAmmMigrationEvent"), None)
    if mig is None:
        return None
    boost = next((d for n, d in evs if n == "InitBoostEvent" and d.get("pool") == mig["pool"]), None)
    pool = next((d for n, d in evs if n == "CreatePoolEvent" and d.get("pool") == mig["pool"]), None)
    quote = mig.get("quote_mint")
    return {"sig": sig, "slot": tx["slot"], "g": float(tx["blockTime"]), "mint": mig["mint"],
            "curve": mig["bonding_curve"], "pool": mig["pool"],
            "sol_quote": quote in (None, SOL_MINT, "11111111111111111111111111111111"),
            "boost": boost.get("virtual_quote_reserves") if boost else None,
            "mayhem": bool(pool.get("is_mayhem_mode")) if pool else None}


# ------------------------------------------------------------------------------------------------------ collecting

def level_before(tr: dict) -> float:
    """The curve's price before a trade, as a fraction of the graduation price."""
    v_pre = tr["v_sol"] - tr["net"] if tr["buy"] else tr["v_sol"] + tr["net"]
    return (v_pre / GRAD_V_SOL) ** 2


def collect_curve(rpc: Rpc, c: dict) -> dict:
    sigs = [slim_sig(s) for s in rpc.sigs(c["curve"], 1000, before=c["sig"]) if s.get("blockTime")]
    sigs.sort(key=lambda s: (s["slot"] or 0), reverse=True)
    txs, n, stop, low_slot = {}, 0, "start", None
    for s in sigs:
        if c["g"] - s["t"] > MAX_BACK_S:
            stop = "time"
            break
        if n >= MAX_CURVE_TX:
            stop = "cap"
            break
        if not s["ok"]:
            continue
        tx = rpc.tx(s["sig"])
        n += 1
        if tx is None:
            continue
        red = reduce_tx(tx, c["mint"], c["pool"])
        txs[s["sig"]] = red
        low_slot = s["slot"]
        levels = [level_before(t) for t in red["curve"]]
        if levels and min(levels) < STOP_FRAC:
            stop = "level"
            break
    else:
        stop = "page" if len(sigs) >= 999 else "all"
    kept = [s for s in sigs if low_slot is not None and s["slot"] >= low_slot]
    return {"sigs": kept, "txs": txs, "fetched": n, "stop": stop, "pages_sigs": len(sigs)}


def collect_pool(rpc: Rpc, c: dict) -> dict:
    """The pool's signatures back to g + POOL_WINDOW[0], then its successful transactions in the window, in time order,
    up to MAX_POOL_TX, and a few failed ones."""
    lo, hi = c["g"] + POOL_WINDOW[0], c["g"] + POOL_WINDOW[1]
    allsigs, before, pages, reached = [], None, 0, False
    while pages < MAX_POOL_PAGES:
        page = rpc.sigs(c["pool"], 1000, before=before)
        pages += 1
        if not page:
            break
        allsigs += [slim_sig(s) for s in page if s.get("blockTime")]
        oldest = min((s.get("blockTime") or 1e18) for s in page)
        before = page[-1]["signature"]
        if oldest < lo:
            reached = True
            break
        if len(page) < 1000:
            reached = True
            break
    window = sorted((s for s in allsigs if lo <= (s["t"] or 0) <= hi), key=lambda s: (s["slot"] or 0))
    if not reached:
        return {"reached": False, "pages": pages, "sigs": window, "txs": {}, "failed_txs": {},
                "sigs_after": len(allsigs)}
    txs, n = {}, 0
    for s in window:
        if not s["ok"]:
            continue
        if n >= MAX_POOL_TX:
            break
        tx = rpc.tx(s["sig"])
        n += 1
        if tx is not None:
            txs[s["sig"]] = reduce_tx(tx, c["mint"], c["pool"])
    last_slot = max((r["slot"] for r in txs.values()), default=None)
    failed = [s for s in window if not s["ok"] and (last_slot is None or s["slot"] <= last_slot)]
    random.Random(8).shuffle(failed)
    failed_txs = {}
    for s in failed[:MAX_FAILED_TX]:
        tx = rpc.tx(s["sig"])
        if tx is not None:
            failed_txs[s["sig"]] = {"slot": tx.get("slot"), "t": tx.get("blockTime"), "err": s["err"],
                                    "sell": failed_sell(tx), "fee": int((tx.get("meta") or {}).get("fee") or 0)}
    return {"reached": True, "pages": pages, "sigs": window, "txs": txs, "failed_txs": failed_txs,
            "fetched": n, "last_slot": last_slot, "sigs_after": len(allsigs)}


def cmd_collect(a: argparse.Namespace) -> None:
    global MAX_CURVE_TX, MAX_POOL_TX
    MAX_CURVE_TX, MAX_POOL_TX = a.curve_cap, a.pool_cap   # the shared RPC decides how much a coin may cost
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    if a.idl:
        qb.IDL_DIR = Path(a.idl)
    rpc = Rpc(a.rpc, a.gap, out / "tx")
    now = time.time()
    have = {p.stem for p in out.glob("coin_*.json")}
    print(f"{utc(now)}: {len(have)} coins already collected; want {a.coins}", flush=True)
    sigs, before = [], None
    for _ in range(6):        # the wallet signs ~1,000 transactions a day: a page a day back
        page = rpc.sigs(MIGRATION_WALLET, 1000, before=before)
        sigs += [s for s in page if s.get("err") is None and s.get("blockTime")]
        if len(page) < 1000 or now - min(s.get("blockTime") or now for s in page) > a.hours * 3600:
            break
        before = page[-1]["signature"]
    sigs = [s for s in sigs if MIN_AGE_S <= now - s["blockTime"] <= a.hours * 3600]
    sigs.sort(key=lambda s: s["blockTime"], reverse=True)
    print(f"   {len(sigs)} migration-wallet transactions {MIN_AGE_S / 60:.0f} min .. {a.hours} h old", flush=True)
    rng = random.Random(a.seed)
    rng.shuffle(sigs)          # spread over the hours rather than the newest minutes
    done, looked = len(have), Counter()
    for s in sigs:
        if done >= a.coins:
            break
        m = migration_of(rpc, s["signature"])
        if m is None:
            looked["not a migration"] += 1
            continue
        if f"coin_{m['mint']}" in have:
            continue
        if not m["sol_quote"] or m["mayhem"] or not m["boost"]:
            looked["usdc/pump, mayhem or unboosted"] += 1
            continue
        print(f"-> {m['mint'][:8]} graduated {utc(m['g'])}: curve...", flush=True)
        curve = collect_curve(rpc, m)
        buyers = {t["user"] for r in curve["txs"].values() for t in r["curve"]
                  if t["buy"] and OUR_LEVEL[0] <= level_before(t) <= 1.0}
        if len(buyers) < 8:
            looked["instant / few buyers"] += 1
            print(f"   skipped: {len(buyers)} wallets bought at 85%+ ({curve['fetched']} transactions)", flush=True)
            continue
        print(f"   {curve['fetched']} curve transactions ({curve['stop']}), {len(buyers)} late buyers; pool...",
              flush=True)
        pool = collect_pool(rpc, m)
        print(f"   pool: reached={pool['reached']} pages={pool['pages']} window sigs={len(pool['sigs'])} "
              f"fetched={pool.get('fetched', 0)} failed decoded={len(pool['failed_txs'])}; "
              f"calls so far {rpc.calls} (limited {rpc.limited})", flush=True)
        (out / f"coin_{m['mint']}.json").write_text(json.dumps({"coin": m, "curve": curve, "pool": pool,
                                                                 "collected": time.time()}))
        done += 1
    print(f"{utc(time.time())}: {done} coins, {rpc.calls} calls, {rpc.limited} rate limits; skipped {dict(looked)}",
          flush=True)


# ------------------------------------------------------------------------------------------------------ analysis

def load_mine(out: Path) -> list[dict]:
    coins = []
    for p in sorted(out.glob("coin_*.json")):
        d = json.loads(p.read_text())
        c = d["coin"]
        curve_rows, pool_rows = [], []
        for sig, r in d["curve"]["txs"].items():
            for i, t in enumerate(r["curve"]):
                curve_rows.append({"slot": r["slot"], "i": i, "t": r["t"], "buy": t["buy"], "user": t["user"],
                                   "net": t["net"], "fee": t["fee"], "tok": t["tok"], "v_sol": t["v_sol"],
                                   "prio": r["prio"], "jito": r["jito"] + r["helius"] + r["other_tip"],
                                   "txfee": r["fee"], "signer": r["signer"]})
        for sig, r in d["pool"]["txs"].items():
            for i, t in enumerate(r["pool"]):
                pool_rows.append({"slot": r["slot"], "i": i, "t": r["t"], "buy": t["buy"], "user": t["user"],
                                  "tok": t["tok"], "pool_tok": t["pool_tok"], "pool_sol": t["pool_sol"],
                                  "gross": t["gross"], "sol": t["sol"], "agent": r["agent"], "prio": r["prio"],
                                  "jito": r["jito"] + r["helius"] + r["other_tip"], "txfee": r["fee"],
                                  "bps": (t["lp_bps"] or 0) + (t["protocol_bps"] or 0) + (t["creator_bps"] or 0)
                                  + (t.get("buyback_bps") or 0), "virtual": t.get("virtual")})
        coins.append({"mint": c["mint"], "g": c["g"], "src": "nov8", "curve": curve_rows, "pool": pool_rows,
                      "curve_sigs": d["curve"]["sigs"], "pool_sigs": d["pool"]["sigs"],
                      "pool_reached": d["pool"]["reached"], "pool_last_slot": d["pool"].get("last_slot"),
                      "failed_txs": list(d["pool"]["failed_txs"].values())})
    return coins


def load_mev(mev: Path) -> list[dict]:
    """The MEV probe's per-pool records (research/mev_probe.py collect): its reduced transactions, the same windows."""
    coins = []
    for p in sorted(mev.glob("*.json")):
        try:
            d = json.loads(p.read_text())
        except ValueError:
            continue
        if not isinstance(d, dict) or "curve_txs" not in d or not d.get("create"):
            continue
        g = float(d["create"]["t"])
        curve_rows, pool_rows = [], []
        for sig, r in d["curve_txs"].items():
            for i, t in enumerate(r["trades"]):
                if t["kind"] != "curve" or t["mint"] != d["mint"]:
                    continue
                curve_rows.append({"slot": r["slot"], "i": i, "t": r["t"], "buy": t["buy"], "user": t["user"],
                                   "net": t["net"], "fee": abs(t["sol"] - t["net"]), "tok": t["tok"],
                                   "v_sol": t["v_sol"], "prio": r["prio"],
                                   "jito": r["jito"] + r["helius"] + r["other_tip"], "txfee": None,
                                   "signer": r["signer"]})
        for sig, r in d["txs"].items():
            if not (g + POOL_WINDOW[0] <= (r["t"] or 0) <= g + POOL_WINDOW[1]):
                continue
            for i, t in enumerate(r["trades"]):
                if t["kind"] != "pool":
                    continue
                pool_rows.append({"slot": r["slot"], "i": i, "t": r["t"], "buy": t["buy"], "user": t["user"],
                                  "tok": t["tok"], "pool_tok": t["pool_tok"], "pool_sol": t["pool_sol"],
                                  "gross": t["gross"], "sol": t["sol"], "agent": r["agent"], "prio": r["prio"],
                                  "jito": r["jito"] + r["helius"] + r["other_tip"], "txfee": None, "bps": None})
        if len(curve_rows) < 20:
            continue       # an instant coin: no curve stretch
        curve_slots = [r["slot"] for r in curve_rows]
        csigs = [{"slot": s["slot"], "t": s["t"], "ok": s["ok"], "err": None} for s in d["curve_sigs"]
                 if s.get("slot") and min(curve_slots) <= s["slot"] <= max(curve_slots)]
        psigs = [{"slot": s["slot"], "t": s["t"], "ok": s["ok"], "err": None} for s in d["sigs"]
                 if g + POOL_WINDOW[0] <= (s.get("t") or 0) <= g + POOL_WINDOW[1]]
        coins.append({"mint": d["mint"], "g": g, "src": "mev_nov6", "curve": curve_rows, "pool": pool_rows,
                      "curve_sigs": csigs, "pool_sigs": psigs, "pool_reached": True,
                      "pool_last_slot": max((r["slot"] for r in pool_rows), default=None), "failed_txs": []})
    return coins


def curve_marginal(v_sol: int) -> float:
    """The standard curve's marginal price (lamports a raw token) at virtual SOL `v_sol`: v_sol^2 / k."""
    return v_sol * v_sol / K_RAW


def pool_state(t: dict) -> tuple[float, float]:
    """(marginal price before, marginal price after) a PumpSwap trade, from its own amounts: the pool's effective
    SOL side (real plus virtual) follows from gross = Q x tok / (B + tok) selling, base = B x q / (Q + q) buying."""
    B, tok = t["pool_tok"], t["tok"]
    if B <= 0 or tok <= 0:
        return 0.0, 0.0
    if t["buy"]:
        q = t["gross"]
        if B - tok <= 0:
            return 0.0, 0.0
        Q = q * B / tok - q
        return Q / B, (Q + q) / (B - tok)
    Q = t["gross"] * (B + tok) / tok
    return Q / B, (Q - t["gross"]) / (B + tok)


def price_at(path: list[tuple[int, int, float]], slot: int, i: int, back_slots: int) -> float | None:
    """The marginal price after the last trade at or before `slot - back_slots` (the whole path sorted)."""
    last = None
    for s, _j, px in path:
        if s <= slot - back_slots:
            last = px
        else:
            break
    return last


def boot(vals: list[float], groups: list, n: int = 2000, seed: int = 8) -> tuple[float, float]:
    """90% interval of the mean, resampling groups (coins)."""
    by: dict = {}
    for v, g in zip(vals, groups):
        by.setdefault(g, []).append(v)
    keys = list(by)
    if len(keys) < 2:
        return float("nan"), float("nan")
    rng, means = random.Random(seed), []
    for _ in range(n):
        pick = [x for _ in keys for x in by[rng.choice(keys)]]
        means.append(st.mean(pick))
    means.sort()
    return means[int(0.05 * n)], means[int(0.95 * n) - 1]


def fmt(vals: list[float], groups: list, unit: str = "%") -> str:
    if not vals:
        return "n/a"
    lo, hi = boot(vals, groups)
    return (f"{st.mean(vals):+.3f}{unit} [{lo:+.3f}, {hi:+.3f}] (n={len(vals)}, median {st.median(vals):+.3f}, "
            f"p90 {sorted(vals)[int(0.9 * (len(vals) - 1))]:+.3f})")


def fee_line(prio: list[float], tips: list[float]) -> str:
    """Others' priority fees and tips (SOL) next to paper's 0.0001 SOL and no tip."""
    pr = sorted(prio)
    tipped = [x for x in tips if x > 0]
    return (f"median {st.median(pr) * 1e6:.0f} uSOL, p90 {pr[int(0.9 * (len(pr) - 1))] * 1e6:.0f} uSOL; tips: "
            f"{len(tipped)} of {len(tips)} tipped, median tip of those "
            f"{st.median(tipped) * 1e6 if tipped else 0:.0f} uSOL   paper: 100 uSOL, no tip")


def analyse_buys(coins: list[dict]) -> dict:
    fee, imp, d2, d5, prio, tips, refused8, grp = [], [], [], [], [], [], [], []
    g2 = []
    for c in coins:
        rows = sorted(c["curve"], key=lambda r: (r["slot"], r["i"]))
        path = [(r["slot"], r["i"], curve_marginal(r["v_sol"])) for r in rows]
        for r in rows:
            if not r["buy"] or not (OUR_SOL[0] * 1e9 <= r["net"] <= OUR_SOL[1] * 1e9):
                continue
            lvl = level_before({"buy": True, "v_sol": r["v_sol"], "net": r["net"]})
            if not (OUR_LEVEL[0] <= lvl <= OUR_LEVEL[1]) or r["tok"] <= 0:
                continue
            v_pre = r["v_sol"] - r["net"]
            pre = curve_marginal(v_pre)
            fill = r["net"] / r["tok"]
            fee.append(100.0 * r["fee"] / r["net"])
            imp.append(100.0 * (fill / pre - 1))
            grp.append(c["mint"])
            prio.append(r["prio"] / 1e9)
            tips.append(r["jito"] / 1e9)
            for back, acc in ((2, d2), (5, d5)):
                p0 = price_at(path, r["slot"], r["i"], back)
                if p0:
                    acc.append(100.0 * (pre / p0 - 1))
                    if back == 5:
                        g2.append(c["mint"])
                        refused8.append(fill / p0 - 1 > 0.08)
    failed = Counter()
    total = 0
    for c in coins:
        for s in c["curve_sigs"]:
            total += 1
            if not s["ok"]:
                failed["slippage (6002)" if s["err"] == 6002 else "curve complete (6005)" if s["err"] == 6005
                       else f"other ({s['err']})" if s["err"] is not None else "failed (code unknown)"] += 1
    return {"fee": fee, "impact": imp, "drift2": d2, "drift5": d5, "prio": prio, "tips": tips, "grp": grp,
            "grp5": g2, "refused8": refused8, "failed": failed, "sigs": total}


def analyse_sales(coins: list[dict]) -> dict:
    fee, imp, d2, d5, prio, tips, grp, g5, bps = [], [], [], [], [], [], [], [], []
    refused10: dict[int, list[bool]] = {2: [], 5: []}
    agent_path: dict[int, list[float]] = {k: [] for k in (2, 5, 8, 12, 25)}
    agent_grp: dict[int, list] = {k: [] for k in agent_path}
    for c in coins:
        rows = sorted(c["pool"], key=lambda r: (r["slot"], r["i"]))
        path = []
        for r in rows:
            pre, post = pool_state(r)
            if post > 0:
                path.append((r["slot"], r["i"], post))
        for r in rows:
            if r["buy"] or not (OUR_SOL[0] * 1e9 <= r["gross"] <= OUR_SOL[1] * 1e9):
                continue
            if not (c["g"] + SALE_WINDOW[0] <= r["t"] <= c["g"] + SALE_WINDOW[1]):
                continue
            pre, _post = pool_state(r)
            if pre <= 0:
                continue
            fee.append(100.0 * (r["gross"] - r["sol"]) / r["gross"])
            if r["bps"]:
                bps.append(r["bps"])
            imp.append(100.0 * r["tok"] / (r["pool_tok"] + r["tok"]))
            grp.append(c["mint"])
            prio.append(r["prio"] / 1e9)
            tips.append(r["jito"] / 1e9)
            for back, acc in ((2, d2), (5, d5)):
                p0 = price_at(path, r["slot"], r["i"], back)
                if p0:
                    acc.append(100.0 * (pre / p0 - 1))
                    # the sale's own fill against the price ~0.8 s (paper's latency) or ~2 s (live's, about) earlier:
                    # under 0.90x, our 10% limit fails it
                    refused10[back].append((pre / p0) * (1 - r["tok"] / (r["pool_tok"] + r["tok"])) < 0.90)
                    if back == 5:
                        g5.append(c["mint"])
        # the price path after each buyback purchase in the window: what each second of latency costs a seller
        for r in rows:
            if not (r["agent"] and r["buy"]) or not (c["g"] + SALE_WINDOW[0] <= r["t"] <= c["g"] + SALE_WINDOW[1]):
                continue
            _pre, post = pool_state(r)
            if post <= 0:
                continue
            for k in agent_path:
                later = [px for s, _i, px in path if r["slot"] < s <= r["slot"] + k]
                if later and r["slot"] + k <= (c["pool_last_slot"] or 0):
                    agent_path[k].append(100.0 * (later[-1] / post - 1))
                    agent_grp[k].append(c["mint"])
    failed = Counter()
    total = 0
    for c in coins:
        last = c["pool_last_slot"]
        for s in c["pool_sigs"]:
            if last is not None and s["slot"] is not None and s["slot"] > last:
                continue
            total += 1
            if not s["ok"]:
                failed["slippage (6004)" if s["err"] == 6004 else f"other ({s['err']})" if s["err"] is not None
                       else "failed (code unknown)"] += 1
    fsells = [f for c in coins for f in c["failed_txs"] if f.get("sell")]
    return {"fee": fee, "bps": bps, "impact": imp, "drift2": d2, "drift5": d5, "prio": prio, "tips": tips, "grp": grp,
            "grp5": g5, "agent_path": agent_path, "agent_grp": agent_grp, "failed": failed, "sigs": total,
            "failed_sells": fsells, "refused10": refused10}


def paper_side(size_sol: float, curve: bool, pool_sol_side: float = 100.0) -> dict:
    """Paper's charges for one side at this size, in % of the stake (memebot/execution/paper.py defaults)."""
    if curve:
        fee, impact = PAPER["curve_fee"], min(10.0, 100.0 * size_sol / 60.0)
    else:
        fee, impact = 1.25, 100.0 * size_sol / (pool_sol_side + size_sol)
    fixed = 100.0 * PAPER["tx_fee_sol"] / size_sol
    fail = 100.0 * PAPER["fail_rate"] * PAPER["tx_fee_sol"] / size_sol
    return {"fee": fee, "impact": impact, "slip": PAPER["slip_mean"], "fixed": fixed, "fail": fail}


def cmd_analyse(a: argparse.Namespace) -> None:
    out = Path(a.out)
    coins = load_mine(out) if out.exists() else []
    if a.mev:
        coins += load_mev(Path(a.mev))
    if not coins:
        print("no coins collected yet")
        return
    srcs = Counter(c["src"] for c in coins)
    print(f"{len(coins)} coins ({dict(srcs)}); graduated {utc(min(c['g'] for c in coins))} .. "
          f"{utc(max(c['g'] for c in coins))} UTC; pool window reached on {sum(c['pool_reached'] for c in coins)}")
    if any(c["g"] >= CUT for c in coins):
        print("BLINDING: coins at or after Oct 17: single trades' fees, impact and second-scale moves only; no price "
              "level, no buy-to-sale return.")
    b = analyse_buys(coins)
    print("\nCURVE BUYS of 0.05-0.10 SOL at 85-97% of the graduation price (the rule's buy)")
    print(f"  wallets' buys found: {len(b['fee'])} on {len(set(b['grp']))} coins")
    print(f"  fee charged (% of the curve SOL):            {fmt(b['fee'], b['grp'])}   paper: 1.250")
    print(f"  own impact (fill vs the marginal price):     {fmt(b['impact'], b['grp'])}   paper: size/60 = "
          f"{100 * 0.05 / 60:.3f}-{100 * 0.10 / 60:.3f}, plus 0.48 extra slippage")
    print(f"  curve's move in the 2 slots (~0.8 s) before: {fmt(b['drift2'], b['grp'][:len(b['drift2'])])}")
    print(f"  curve's move in the 5 slots (~2 s) before:   {fmt(b['drift5'], b['grp5'])}")
    if b["refused8"]:
        print(f"  fills over 8% above the price 5 slots before (our limit would refuse): "
              f"{sum(b['refused8'])} of {len(b['refused8'])}")
    if b["prio"]:
        print("  priority fee these buyers paid: " + fee_line(b["prio"], b["tips"]))
    nf = sum(b["failed"].values())
    print(f"  failed curve attempts in the stretch: {nf} of {b['sigs']} signatures "
          f"({100 * nf / max(1, b['sigs']):.1f}%): {dict(b['failed'])}   paper: 4% of orders")
    s = analyse_sales(coins)
    print("\nPUMPSWAP SALES of 0.05-0.10 SOL at g+280..320 s (the rule's sale)")
    print(f"  wallets' sales found: {len(s['fee'])} on {len(set(s['grp']))} coins")
    print(f"  fee charged (% of the gross SOL):            {fmt(s['fee'], s['grp'])}   paper: 1.25 (under 420 SOL "
          f"market cap) / 1.20; fee bps seen: {dict(Counter(s['bps']))}")
    print(f"  own impact (tokens / pool tokens + tokens):  {fmt(s['impact'], s['grp'])}   paper: size / (pool SOL + "
          f"size) = {100 * 0.05 / 100.05:.3f}-{100 * 0.1 / 100.1:.3f} at 100 SOL, plus 0.48 extra slippage")
    print(f"  pool's move in the 2 slots (~0.8 s) before:  {fmt(s['drift2'], s['grp'][:len(s['drift2'])])}")
    print(f"  pool's move in the 5 slots (~2 s) before:    {fmt(s['drift5'], s['grp5'])}")
    for back, lat in ((2, "paper's 0.9 s"), (5, "a live sale's ~2 s")):
        if s["refused10"][back]:
            print(f"  fills under 0.90x the price {back} slots before ({lat}: our 10% sale limit would fail): "
                  f"{sum(s['refused10'][back])} of {len(s['refused10'][back])}")
    print("  the pool's price after a buyback purchase, k slots later (what a sale landing then gets vs right after "
          "the purchase):")
    for k in s["agent_path"]:
        print(f"    +{k:2d} slots (~{0.4 * k:.1f} s): {fmt(s['agent_path'][k], s['agent_grp'][k])}")
    if s["prio"]:
        print("  priority fee these sellers paid: " + fee_line(s["prio"], s["tips"]))
    nf = sum(s["failed"].values())
    print(f"  failed pool attempts in the window: {nf} of {s['sigs']} signatures "
          f"({100 * nf / max(1, s['sigs']):.1f}%): {dict(s['failed'])}   paper: 4% of orders")
    if s["failed_sells"]:
        sizes = sorted(f["sell"]["min_sol"] / 1e9 for f in s["failed_sells"])
        ours = sum(OUR_SOL[0] * 0.9 <= x <= OUR_SOL[1] for x in sizes)
        print(f"  {len(sizes)} failed sells decoded: minimum SOL out asked median {st.median(sizes):.3f} SOL, "
              f"{ours} of our size (0.045-0.10); errors {dict(Counter(f['err'] for f in s['failed_sells']))}")
    print("\nPAPER vs CHAIN, points of the stake, a round trip (fee + own impact + paper's extra slippage; the price's "
          "own move is what paper's requote and live's landing both meet, so it is outside the comparison)")
    buy_var = [f + i for f, i in zip(b["fee"], b["impact"])]
    sale_var = [f + i for f, i in zip(s["fee"], s["impact"])]
    b_lo, b_hi = boot(buy_var, b["grp"]) if buy_var else (float("nan"),) * 2
    s_lo, s_hi = boot(sale_var, s["grp"]) if sale_var else (float("nan"),) * 2
    for size in (0.05, 0.075, 0.10):
        pb, ps = paper_side(size, True), paper_side(size, False)
        paper_rt = sum(pb.values()) + sum(ps.values()) + 100 * PAPER["account_sol"] / size
        fixed = 2 * 100 * PAPER["tx_fee_sol"] / size + 100 * PAPER["account_sol"] / size
        real_rt = (st.mean(buy_var) if buy_var else float("nan")) + (st.mean(sale_var) if sale_var else float("nan"))
        real_rt += fixed
        print(f"  {size:.3f} SOL: paper {paper_rt:.2f} (buy {sum(pb.values()):.2f}: fee {pb['fee']:.2f}, impact "
              f"{pb['impact']:.2f}, slip {pb['slip']:.2f}, fixed {pb['fixed'] + pb['fail']:.2f}; sell "
              f"{sum(ps.values()):.2f}); chain at our fees {real_rt:.2f} [{b_lo + s_lo + fixed:.2f}, "
              f"{b_hi + s_hi + fixed:.2f}] -> paper {paper_rt - real_rt:+.2f} points "
              f"{'pessimistic' if paper_rt > real_rt else 'optimistic'}")
    print("\nRead with the write-up: research/PAPER_REALISM_NOV08.md")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("collect")
    c.add_argument("--out", default="data/paper_realism")
    c.add_argument("--coins", type=int, default=8)
    c.add_argument("--hours", type=float, default=6.0)
    c.add_argument("--gap", type=float, default=3.4)
    c.add_argument("--rpc", default=RPC_URL)
    c.add_argument("--idl", default=None, help="a folder with pump.json, pump_amm.json, pump_fees.json")
    c.add_argument("--seed", type=int, default=8)
    c.add_argument("--curve-cap", type=int, default=MAX_CURVE_TX, help="curve transactions read a coin, at most")
    c.add_argument("--pool-cap", type=int, default=MAX_POOL_TX, help="pool transactions read a coin, at most")
    c.set_defaults(fn=cmd_collect)
    an = sub.add_parser("analyse")
    an.add_argument("--out", default="data/paper_realism")
    an.add_argument("--mev", default=None, help="the MEV probe's collect folder (research/mev_probe.py)")
    an.set_defaults(fn=cmd_analyse)
    a = ap.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
