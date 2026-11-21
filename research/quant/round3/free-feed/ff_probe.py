"""Free trade streams, mechanism only (round 3, free-feed).

Listens to free live streams for a few minutes and prints counts, rates, bytes, fields and lags, then checks a
handful of coins against the chain (counts of transactions only). No key, no account, nothing about the owner or the
project is sent. Prices, market caps and reserves in the messages are never kept, printed or written: BLINDING (no
BOOST outcomes after 2026-10-17) allows mechanism only.

Streams:
- pumpapi: wss://stream.pumpapi.io/ (free, no key, one connection a client): every event of pump.fun, PumpSwap and
  ~10 other Solana DEXes, all of them, no server-side filter.
- logs: the public Solana RPC's logsSubscribe mentioning the pump.fun program, and a second one on PumpSwap.
- pumpportal (optional): PumpPortal's free launch and migration streams (its trade streams need a funded key and
  are metered, so they are not tried).
- pool_subs (optional): one logsSubscribe per busy PumpSwap pool on the public RPC (B's design: one subscription a
  graduate's pool for its 330 s).

Usage (home PC or cloud, ~10 min, ~1-3 MB/s down while it runs):
  python research/quant/round3/free-feed/ff_probe.py --secs 600 --check 10
  python research/quant/round3/free-feed/ff_probe.py --secs 300 --no-logs          # the free all-events stream only
Writes out/probe_<utc>.json (counts only: no mint, wallet or signature, no price).
"""

from __future__ import annotations

import argparse
import asyncio
import base64
import collections
import hashlib
import json
import os
import ssl
import time
from datetime import datetime, timezone
from pathlib import Path

import httpx
from solders.pubkey import Pubkey
from websockets.asyncio.client import ClientConnection, connect

PUMPAPI_WS = "wss://stream.pumpapi.io/"
PUMPPORTAL_WS = "wss://pumpportal.fun/api/data"
PUBLIC_WS = "wss://api.mainnet-beta.solana.com"
PUBLIC_HTTP = "https://api.mainnet-beta.solana.com"
PUMP = "6EF8rrecthR5Dkzon8Nwu78hRvfCKubJ14M5uBEwF6P"
PUMP_AMM = "pAMMBay6oceH9fJKBRHGP5D4bD4sWpmSwMn52FMfXEA"
SOL = "So11111111111111111111111111111111111111112"
OUT = Path(__file__).resolve().parent / "out"


def disc(name: str) -> bytes:
    return hashlib.sha256(f"event:{name}".encode()).digest()[:8]


EVENTS = {disc(n): n for n in ("TradeEvent", "CreateEvent", "CompleteEvent", "BuyEvent", "SellEvent",
                               "CreatePoolEvent", "CompletePumpAmmMigrationEvent")}
TRADE, BUY, SELL = disc("TradeEvent"), disc("BuyEvent"), disc("SellEvent")
# the trade fields whose presence is counted (values are never kept)
PA_FIELDS = ("signature", "txSigner", "mint", "poolId", "action", "tokenAmount", "quoteAmount", "quoteMint",
             "vTokensInBondingCurve", "vQuoteInBondingCurve", "tokensInPool", "quoteInPool", "breakdown",
             "tradersInvolved", "block", "timestamp", "priorityFee", "preBalances", "postBalances")
IX_TRADE = ("Instruction: Buy", "Instruction: Sell", "Instruction: BuyExactSolIn", "Instruction: BuyExactQuoteIn",
            "Instruction: SellExactQuoteOut")


def tls() -> ssl.SSLContext:
    cafile = os.environ.get("SSL_CERT_FILE")
    if not cafile:
        try:
            import certifi

            cafile = certifi.where()
        except ImportError:
            cafile = None
    return ssl.create_default_context(cafile=cafile)


class Meter:
    """One connection's mechanism counters."""

    def __init__(self, name: str) -> None:
        self.name = name
        self.wire = 0            # bytes off the socket (after TLS, before websocket decompression)
        self.raw = 0             # message bytes after decompression
        self.msgs = 0
        self.connects = 0
        self.drops = 0
        self.errors: list[str] = []
        self.ext: str | None = None
        self.first_msg_s: list[float] = []   # connect -> first message, each connect
        self.last_at: float | None = None
        self.max_gap = 0.0
        self.gaps_over_5s = 0
        self.up_s = 0.0
        self.ws = None

    def tick(self, now: float, n: int) -> None:
        self.msgs += 1
        self.raw += n
        if self.last_at is not None:
            gap = now - self.last_at
            self.max_gap = max(self.max_gap, gap)
            self.gaps_over_5s += gap > 5
        self.last_at = now

    def summary(self, wall: float) -> dict:
        return {
            "msgs": self.msgs, "msgs_per_s": round(self.msgs / wall, 1),
            "raw_bytes": self.raw, "raw_kb_per_s": round(self.raw / wall / 1e3, 1),
            "wire_bytes": self.wire, "wire_kb_per_s": round(self.wire / wall / 1e3, 1),
            "wire_gb_per_day": round(self.wire / wall * 86400 / 1e9, 2),
            "raw_gb_per_day": round(self.raw / wall * 86400 / 1e9, 2),
            "compression": self.ext, "connects": self.connects, "drops": self.drops,
            "errors": self.errors[:5], "first_msg_s": [round(x, 2) for x in self.first_msg_s],
            "max_gap_s": round(self.max_gap, 2), "gaps_over_5s": self.gaps_over_5s,
            "up_share": round(self.up_s / wall, 3),
        }


def counted(meter: Meter) -> type[ClientConnection]:
    class Counted(ClientConnection):
        def data_received(self, data: bytes) -> None:
            meter.wire += len(data)
            super().data_received(data)

    return Counted


def pct(xs: list[float], q: float) -> float | None:
    if not xs:
        return None
    xs = sorted(xs)
    return round(xs[min(len(xs) - 1, int(q * len(xs)))], 3)


class State:
    def __init__(self) -> None:
        self.kinds: collections.Counter = collections.Counter()
        self.kind_bytes: collections.Counter = collections.Counter()
        self.fields = {p: collections.Counter() for p in ("pump", "pump-amm")}
        self.trades = collections.Counter()
        self.breakdown_len = {p: collections.Counter() for p in ("pump", "pump-amm")}
        self.non_sol_quote = collections.Counter()
        self.pa_lag_ms: list[float] = []
        self.pa_sigs = {"pump": collections.defaultdict(dict), "pump-amm": collections.defaultdict(dict)}
        self.pa_arrival: dict[str, float] = {}
        self.pa_slots = [None, None]
        self.pa_slot_msgs: collections.Counter = collections.Counter()   # every message's slot (holes)
        self.pa_first: tuple | None = None
        self.pa_last: tuple | None = None
        self.pa_dup = collections.Counter()
        self.chain: collections.Counter = collections.Counter()
        self.chain_last: dict[str, float] = {}       # each coin's last reserve only (the break count needs it)
        self.chain_breaks: collections.Counter = collections.Counter()
        self.creates: dict[str, float] = {}
        # logs
        self.lg = {PUMP: collections.Counter(), PUMP_AMM: collections.Counter()}
        self.lg_events = {PUMP: collections.Counter(), PUMP_AMM: collections.Counter()}
        self.lg_sigs = {PUMP: collections.defaultdict(dict), PUMP_AMM: collections.defaultdict(dict)}
        self.lg_slots = {PUMP: [None, None], PUMP_AMM: [None, None]}
        self.lg_bytes = {PUMP: [], PUMP_AMM: []}
        self.trade_check = collections.Counter()
        self.cross_lag: list[float] = []
        # per-pool log subscriptions (B's design: one subscription a graduate's pool)
        self.ps_pools: list[str] = []
        self.ps_subs: dict[int, str] = {}
        self.ps_sigs: dict[str, dict] = collections.defaultdict(dict)
        self.ps_slots = [None, None]
        self.ps = collections.Counter()
        # pumpportal
        self.pp = collections.Counter()
        self.pp_creates: dict[str, float] = {}
        self.pp_fields: collections.Counter = collections.Counter()
        self.pp_notes: list[str] = []

    @staticmethod
    def _slots(span: list, slot: int) -> None:
        span[0] = slot if span[0] is None else min(span[0], slot)
        span[1] = slot if span[1] is None else max(span[1], slot)

    def on_pumpapi(self, d: object, now: float, n: int) -> None:
        if not isinstance(d, dict):
            self.kinds[("<non-dict>", "")] += 1
            return
        pool, action = d.get("pool"), d.get("action")
        self.kinds[(pool, action)] += 1
        self.kind_bytes[(pool, action)] += n
        if isinstance(d.get("block"), int):
            self.pa_slot_msgs[d["block"]] += 1
            if self.pa_first is None:
                self.pa_first = (now, d["block"])
            self.pa_last = (now, d["block"])
        if pool == "pump" and action == "create" and d.get("mint"):
            self.creates.setdefault(d["mint"], now)
        if pool not in ("pump", "pump-amm") or action not in ("buy", "sell"):
            return
        self.trades[pool] += 1
        f = self.fields[pool]
        for k in PA_FIELDS:
            v = d.get(k)
            f[k] += v is not None and v != "" and v != []
        bd = d.get("breakdown")
        self.breakdown_len[pool][len(bd) if isinstance(bd, list) else -1] += 1
        if d.get("quoteMint") not in (None, SOL):
            self.non_sol_quote[pool] += 1
        ts = d.get("timestamp")
        if isinstance(ts, (int, float)):
            self.pa_lag_ms.append(now * 1000 - ts)
        if pool == "pump" and d.get("mint"):
            self._chain(d, action)
        sig, slot = d.get("signature"), d.get("block")
        key = d.get("mint") if pool == "pump" else d.get("poolId")
        if sig and isinstance(slot, int) and key:
            self._slots(self.pa_slots, slot)
            if sig in self.pa_sigs[pool][key]:
                self.pa_dup[pool] += 1
            self.pa_sigs[pool][key][sig] = slot
            self.pa_arrival.setdefault(sig, now)

    def _chain(self, d: dict, action: str) -> None:
        """The free gap check: each curve trade carries the curve's virtual token reserve after it, so the last
        reserve, moved by this trade's tokens, must give this one's. A break means a trade the stream did not send
        (or one sent out of order). Only the last reserve of each coin is held, to count breaks; nothing is kept."""
        v = d.get("vTokensInBondingCurve")
        if not isinstance(v, (int, float)):
            return
        bd = d.get("breakdown")
        legs = bd if isinstance(bd, list) and len(bd) > 1 else [{"action": action, "tokenAmount": d.get("tokenAmount")}]
        try:
            net = sum((-1.0 if x.get("action") == "buy" else 1.0) * float(x.get("tokenAmount") or 0) for x in legs)
        except (TypeError, ValueError, AttributeError):
            return
        mint = d["mint"]
        prev = self.chain_last.get(mint)
        if prev is not None:
            self.chain["pairs"] += 1
            if abs(prev + net - v) > max(1.0, 1e-9 * abs(v)):
                self.chain["breaks"] += 1
                self.chain_breaks[mint] += 1
        self.chain_last[mint] = v

    def on_logs(self, program: str, d: dict, now: float, n: int) -> None:
        res = (d.get("params") or {}).get("result") or {}
        v, slot = res.get("value") or {}, (res.get("context") or {}).get("slot")
        sig, logs = v.get("signature"), v.get("logs") or []
        c = self.lg[program]
        c["notifications"] += 1
        self.lg_bytes[program].append(n)
        if isinstance(slot, int):
            self._slots(self.lg_slots[program], slot)
        if v.get("err") is not None:
            c["failed"] += 1
            return
        c["ok"] += 1
        if any("Log truncated" in x for x in logs):
            c["truncated"] += 1
        has_ix = any(x.startswith(f"Program {program} invoke") for x in logs) and any(
            any(t in x for t in IX_TRADE) for x in logs)
        found = False
        for line in logs:
            if not line.startswith("Program data: "):
                continue
            try:
                b = base64.b64decode(line[14:])
            except ValueError:
                continue
            name = EVENTS.get(b[:8])
            if name is None:
                continue
            self.lg_events[program][name] += 1
            key = None
            if program == PUMP and b[:8] == TRADE and len(b) >= 97:
                # layout check only: mint, side byte, user, timestamp (amounts and reserves are not read)
                ts = int.from_bytes(b[89:97], "little", signed=True)
                self.trade_check["side_ok"] += b[56] in (0, 1)
                self.trade_check["ts_ok"] += abs(ts - now) < 900
                self.trade_check["n"] += 1
                key = str(Pubkey.from_bytes(b[8:40]))
            elif program == PUMP_AMM and b[:8] in (BUY, SELL) and len(b) >= 184:
                key = str(Pubkey.from_bytes(b[120:152]))     # the pool (after 14 u64s)
            if key and sig:
                found = True
                self.lg_sigs[program][key][sig] = slot
                if sig in self.pa_arrival:
                    self.cross_lag.append((now, now - self.pa_arrival[sig]))
        c["trade_ix"] += has_ix
        c["trade_ix_no_event"] += has_ix and not found

    def on_pool_logs(self, d: dict, now: float, n: int) -> None:
        if "result" in d and isinstance(d.get("id"), int) and 0 < d["id"] <= len(self.ps_pools):
            self.ps_subs[d["result"]] = self.ps_pools[d["id"] - 1]
            return
        if d.get("method") != "logsNotification":
            return
        p = d.get("params") or {}
        pool = self.ps_subs.get(p.get("subscription"))
        res = p.get("result") or {}
        v, slot = res.get("value") or {}, (res.get("context") or {}).get("slot")
        self.ps["notifications"] += 1
        if pool is None or v.get("err") is not None or not isinstance(slot, int):
            self.ps["failed_or_unknown"] += 1
            return
        self._slots(self.ps_slots, slot)
        for line in v.get("logs") or []:
            if line.startswith("Program data: "):
                try:
                    b = base64.b64decode(line[14:])
                except ValueError:
                    continue
                if b[:8] in (BUY, SELL):
                    self.ps_sigs[pool][v.get("signature")] = slot
                    self.ps["trade_notifications"] += 1
                    break

    def on_pumpportal(self, d: dict, now: float) -> None:
        if "txType" not in d:
            self.pp["other"] += 1
            if len(self.pp_notes) < 4:
                self.pp_notes.append(str(d.get("message") or d.get("errors") or list(d))[:160])
            return
        t = d.get("txType")
        self.pp[t] += 1
        if t == "create" and d.get("mint"):
            self.pp_creates.setdefault(d["mint"], now)
            for k in ("signature", "mint", "traderPublicKey", "initialBuy", "solAmount", "bondingCurveKey",
                      "vTokensInBondingCurve", "vSolInBondingCurve", "pool"):
                self.pp_fields[k] += d.get(k) is not None


async def run_stream(name: str, url: str, meter: Meter, stop: asyncio.Event, on_open, on_msg) -> None:
    while not stop.is_set():
        t0 = time.time()
        got_first = False
        try:
            async with connect(url, ssl=tls(), max_size=2**24, open_timeout=20, ping_interval=20, ping_timeout=30,
                               create_connection=counted(meter)) as ws:
                meter.connects += 1
                meter.ws = ws
                meter.ext = ws.response.headers.get("Sec-WebSocket-Extensions")
                await on_open(ws)
                up0 = time.time()
                try:
                    async for raw in ws:
                        now = time.time()
                        if not got_first:
                            meter.first_msg_s.append(now - t0)
                            got_first = True
                        n = len(raw)
                        meter.tick(now, n)
                        try:
                            on_msg(json.loads(raw), now, n)
                        except (ValueError, TypeError, KeyError) as exc:
                            meter.errors.append(f"parse: {type(exc).__name__}")
                        if stop.is_set():
                            break
                finally:
                    meter.up_s += time.time() - up0
        except asyncio.CancelledError:
            raise
        except Exception as exc:  # a drop: count it, back off, reconnect
            meter.errors.append(f"{type(exc).__name__}: {str(exc)[:120]}")
        if not stop.is_set():
            meter.drops += 1
            await asyncio.sleep(1)


async def rpc(client: httpx.AsyncClient, method: str, params: list, pace: float = 0.5) -> object:
    await asyncio.sleep(pace)
    for attempt in range(3):
        try:
            r = await client.post(PUBLIC_HTTP, json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params})
            if r.status_code == 429:
                await asyncio.sleep(5 * (attempt + 1))
                continue
            j = r.json()
            if "error" in j:
                return {"error": j["error"].get("message", "")[:120]}
            return j.get("result")
        except (httpx.HTTPError, ValueError):
            await asyncio.sleep(3)
    return {"error": "no answer"}


async def chain_sigs(client: httpx.AsyncClient, address: str, lo: int, hi: int, pages: int = 6) -> dict:
    """Every signature touching `address` with a slot in [lo, hi]: {sig: (ok, slot)}; `_error` when it can't be read
    whole."""
    out: dict = {}
    before = None
    for _ in range(pages):
        opts = {"limit": 1000, "commitment": "confirmed"}
        if before:
            opts["before"] = before
        page = await rpc(client, "getSignaturesForAddress", [address, opts])
        if not isinstance(page, list):
            return {"_error": str(page)}
        for s in page:
            if lo <= s["slot"] <= hi:
                out[s["signature"]] = (s.get("err") is None, s["slot"])
        if len(page) < 1000 or page[-1]["slot"] < lo:
            return out
        before = page[-1]["signature"]
    return {"_error": "too many pages", **out}


async def is_trade_tx(client: httpx.AsyncClient, sig: str, program: str, info: dict | None = None) -> bool | None:
    """Whether a transaction trades on `program` (a Buy/Sell instruction under it). `info` gets the transaction's
    top-level programs, its version and whether its logs were truncated (mechanism only)."""
    res = None
    for version in (1, 0):
        res = await rpc(client, "getTransaction", [sig, {"encoding": "json", "commitment": "confirmed",
                                                         "maxSupportedTransactionVersion": version}])
        if not (isinstance(res, dict) and "error" in res):
            break
    if not isinstance(res, dict) or "meta" not in res:
        return None
    logs = (res.get("meta") or {}).get("logMessages") or []
    if info is not None:
        info["top"] = sorted({x.split()[1] for x in logs if x.endswith("invoke [1]")})
        info["version"] = res.get("version")
        info["truncated"] = any("Log truncated" in x for x in logs)
        info["direct"] = any(x == f"Program {program} invoke [1]" for x in logs)
    return any(x.startswith(f"Program {program} invoke") for x in logs) and any(
        any(t in x for t in IX_TRADE) for x in logs)


KNOWN = {PUMP: "pump", PUMP_AMM: "pumpswap", "ComputeBudget111111111111111111111111111111": "compute_budget",
         "11111111111111111111111111111111": "system"}


async def slot_holes(client: httpx.AsyncClient, st: State, lo: int, hi: int) -> dict:
    """Blocks the chain produced in [lo, hi] against the slots the free stream sent anything in: at ~130 messages a
    block, a produced block with no message at all is a hole in the stream."""
    blocks = await rpc(client, "getBlocks", [lo, hi, {"commitment": "confirmed"}])
    if not isinstance(blocks, list):
        return {"error": str(blocks)[:120]}
    seen = st.pa_slot_msgs
    longest = run = 0
    prev_i = None
    holes = 0
    for i, b in enumerate(blocks):
        if seen.get(b, 0):
            continue
        holes += 1
        run = run + 1 if prev_i == i - 1 else 1
        longest, prev_i = max(longest, run), i
    per_block = sorted(seen.get(b, 0) for b in blocks)
    return {"blocks": len(blocks), "skipped_slots": hi - lo + 1 - len(blocks), "blocks_with_no_message": holes,
            "longest_run_of_empty_blocks": longest,
            "messages_per_block_p10_p50": [per_block[len(per_block) // 10], per_block[len(per_block) // 2]]
            if per_block else None}


def spread(cands: list, k: int) -> list:
    if len(cands) <= k:
        return cands
    return [cands[round(i * (len(cands) - 1) / (k - 1))] for i in range(k)]


async def completeness(st: State, n_coins: int, n_pools: int, use_logs: bool, amm_logs: bool) -> dict:
    """Counts a few coins' curves and pools against the chain over the same slots: every successful signature that
    touches the account, how many each stream caught, and what a sample of the missed ones are."""
    spans = [st.pa_slots] + ([st.lg_slots[PUMP]] if use_logs else [])
    if any(s[0] is None for s in spans):
        return {"error": "a stream saw no trade"}
    lo0 = max(s[0] for s in spans) + 25          # ~10 s after both were up
    hi = min(s[1] for s in spans) - 100          # ~40 s before the end, for late arrivals
    out: dict = {"slots": hi - lo0 + 1, "coins": [], "pools": []}
    missed_top: collections.Counter = collections.Counter()
    async with httpx.AsyncClient(timeout=30, verify=tls(), headers={"User-Agent": "python-httpx"}) as client:
        checked = 0
        for kind, program, n in (("coins", PUMP, n_coins), ("pools", PUMP_AMM, n_pools)):
            pa_map = st.pa_sigs["pump" if program == PUMP else "pump-amm"]
            lg_map = st.lg_sigs[program] if (use_logs and (program == PUMP or amm_logs)) else None
            per_pool = program == PUMP_AMM and bool(st.ps_pools) and st.ps_slots[0] is not None
            lo = max(lo0, st.ps_slots[0] + 25) if per_pool else lo0
            hi_k = min(hi, st.ps_slots[1] - 100) if per_pool else hi
            if per_pool:     # the pools with their own subscription, from when those were up
                keys = st.ps_pools[:n]
            else:
                cands = sorted(((sum(lo <= s <= hi for s in m.values()), key) for key, m in pa_map.items()),
                               reverse=True)
                keys = [key for c, key in spread([c for c in cands if 5 <= c[0] <= 1500][:80], n)]
            for i, key in enumerate(keys):
                address = key if program == PUMP_AMM else str(Pubkey.find_program_address(
                    [b"bonding-curve", bytes(Pubkey.from_string(key))], Pubkey.from_string(PUMP))[0])
                chain = await chain_sigs(client, address, lo, hi_k, pages=6 if program == PUMP else 12)
                if "_error" in chain:
                    out[kind].append({"id": f"{kind[0]}{i + 1}", "error": chain["_error"]})
                    continue
                ok = {s for s, (good, _) in chain.items() if good}
                chain_slot = {s: slot for s, (_, slot) in chain.items()}
                seen = {"pumpapi": {s for s, slot in pa_map.get(key, {}).items() if lo <= slot <= hi_k}}
                if lg_map is not None:
                    seen["logs"] = {s for s, slot in lg_map.get(key, {}).items() if lo <= slot <= hi_k}
                if per_pool:
                    seen["pool_sub"] = {s for s, slot in st.ps_sigs.get(key, {}).items() if lo <= slot <= hi_k}
                row = {"id": f"{kind[0]}{i + 1}", "slots": hi_k - lo + 1, "chain_ok": len(ok),
                       "chain_failed": len(chain) - len(ok)}
                for name, got in seen.items():
                    row.update({name: len(got), f"{name}_on_chain": len(got & ok), f"{name}_missed": len(ok - got)})
                row["all_missed"] = len(ok - set().union(*seen.values()))
                if program == PUMP:   # the free gap check over the whole run, for comparison with the misses
                    row["reserve_chain_breaks"] = st.chain_breaks.get(key, 0)
                # what the missed transactions are: a trade, or one that only touches the account
                cls = collections.Counter()
                for name, got in seen.items():
                    for s in sorted(ok - got)[:10 if name == "pumpapi" else 3]:
                        if checked >= 90:
                            break
                        checked += 1
                        info: dict = {}
                        t = await is_trade_tx(client, s, program, info)
                        cls[f"{name}:" + {True: "trade", False: "no_trade", None: "unread"}[t]] += 1
                        if t and name == "pumpapi":    # a trade the free stream missed: in a hole, or alone?
                            busy = st.pa_slot_msgs.get(chain_slot.get(s), 0)
                            cls["pumpapi_trade_missed_in_" + ("busy_block" if busy > 20 else "quiet_block")] += 1
                            for p in info.get("top", []):
                                if p not in KNOWN or KNOWN[p] in ("pump", "pumpswap"):
                                    missed_top[KNOWN.get(p, "other_program")] += 1
                            missed_top["direct_call" if info.get("direct") else "via_another_program"] += 1
                            missed_top[f"tx_version_{info.get('version')}"] += 1
                            missed_top["logs_truncated"] += bool(info.get("truncated"))
                row["missed_sample"] = dict(cls)
                out[kind].append(row)
        out["pumpapi_missed_trades_by_route"] = dict(missed_top)
        out["stream_holes"] = await slot_holes(client, st, lo0, hi)
    return out


def selftest() -> None:
    """Synthetic messages: a chained tape, one trade withheld, a two-leg transaction and one out of order."""
    st = State()

    def msg(action: str, tok: float, v: float, legs: list | None = None) -> dict:
        d = {"pool": "pump", "action": action, "mint": "M", "tokenAmount": tok, "vTokensInBondingCurve": v,
             "signature": f"s{v}", "block": 1, "timestamp": 0, "quoteMint": SOL}
        if legs:
            d["breakdown"] = legs
        return d

    v = 1_000_000_000.0
    tape = [("buy", 5e6), ("buy", 2e6), ("sell", 1e6), ("buy", 3e6), ("sell", 4e6)]
    states = []
    for action, tok in tape:
        v += -tok if action == "buy" else tok
        states.append(msg(action, tok, v))
    for d in states[:2] + states[3:]:            # the sell of 1e6 withheld
        st.on_pumpapi(d, 0.0, 0)
    assert st.chain["breaks"] == 1 and st.chain["pairs"] == 3, st.chain
    st2 = State()
    v2 = 900_000_000.0
    st2.on_pumpapi(msg("buy", 1e6, v2), 0.0, 0)
    v2 += -2e6 + 5e5
    st2.on_pumpapi(msg("buy", 2e6, v2, [{"action": "buy", "tokenAmount": 2e6}, {"action": "sell", "tokenAmount": 5e5}]),
                   0.0, 0)
    assert st2.chain["breaks"] == 0 and st2.chain["pairs"] == 1, st2.chain
    print("selftest ok: a withheld trade is one break; a two-leg transaction chains")


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--secs", type=float, default=600)
    ap.add_argument("--no-pumpapi", action="store_true")
    ap.add_argument("--no-logs", action="store_true")
    ap.add_argument("--no-amm-logs", action="store_true", help="skip the PumpSwap log subscription")
    ap.add_argument("--pumpportal", action="store_true", help="also PumpPortal's free launch/migration streams")
    ap.add_argument("--check", type=int, default=10, help="coins to count against the chain (0: none)")
    ap.add_argument("--pools", type=int, default=5, help="PumpSwap pools to count against the chain")
    ap.add_argument("--pool-subs", type=int, default=0,
                    help="after 30 s, one logsSubscribe on each of the N busiest PumpSwap pools (B's design)")
    ap.add_argument("--reconnect-at", type=float, default=0, help="close the pumpapi connection once at this second")
    ap.add_argument("--selftest", action="store_true", help="check the reserve-chain counter offline, then exit")
    a = ap.parse_args()
    if a.selftest:
        selftest()
        return

    st, stop = State(), asyncio.Event()
    meters: dict[str, Meter] = {}
    tasks = []
    t_start, cpu0 = time.time(), time.process_time()

    async def nothing(ws) -> None:
        return None

    if not a.no_pumpapi:
        meters["pumpapi"] = Meter("pumpapi")
        tasks.append(run_stream("pumpapi", PUMPAPI_WS, meters["pumpapi"], stop, nothing, st.on_pumpapi))
    if not a.no_logs:
        for program, tag in ((PUMP, "logs_pump"), (PUMP_AMM, "logs_pumpswap")):
            if program == PUMP_AMM and a.no_amm_logs:
                continue
            meters[tag] = Meter(tag)

            async def sub(ws, program=program) -> None:
                await ws.send(json.dumps({"jsonrpc": "2.0", "id": 1, "method": "logsSubscribe",
                                          "params": [{"mentions": [program]}, {"commitment": "confirmed"}]}))

            def on(d, now, n, program=program) -> None:
                if d.get("method") == "logsNotification":
                    st.on_logs(program, d, now, n)

            tasks.append(run_stream(tag, PUBLIC_WS, meters[tag], stop, sub, on))
    if a.pumpportal:
        meters["pumpportal"] = Meter("pumpportal")

        async def pp_sub(ws) -> None:     # the free streams only: trade streams need a funded key (metered)
            await ws.send(json.dumps({"method": "subscribeNewToken"}))
            await ws.send(json.dumps({"method": "subscribeMigration"}))

        tasks.append(run_stream("pumpportal", PUMPPORTAL_WS, meters["pumpportal"], stop, pp_sub,
                                lambda d, now, n: st.on_pumpportal(d, now) if isinstance(d, dict) else None))

    if a.pool_subs and not a.no_pumpapi:
        meters["pool_subs"] = Meter("pool_subs")

        async def pool_sub(ws) -> None:
            if not st.ps_pools:
                await asyncio.sleep(30)       # let the free stream name the busiest pools first
                busiest = sorted(st.pa_sigs["pump-amm"].items(), key=lambda kv: -len(kv[1]))
                st.ps_pools = [k for k, _ in spread(busiest[2:80], a.pool_subs)]   # busy, not the very busiest
            st.ps_subs.clear()
            for i, pool in enumerate(st.ps_pools, 1):
                await ws.send(json.dumps({"jsonrpc": "2.0", "id": i, "method": "logsSubscribe",
                                          "params": [{"mentions": [pool]}, {"commitment": "confirmed"}]}))

        tasks.append(run_stream("pool_subs", PUBLIC_WS, meters["pool_subs"], stop, pool_sub, st.on_pool_logs))

    reconnect: dict = {}

    async def force_reconnect() -> None:
        await asyncio.sleep(a.reconnect_at)
        m = meters["pumpapi"]
        if m.ws is not None:
            before = len(m.first_msg_s)
            reconnect["closed_at_s"] = round(time.time() - t_start, 1)
            t0 = time.time()
            await m.ws.close()
            while len(m.first_msg_s) == before and time.time() - t0 < 60:
                await asyncio.sleep(0.05)
            reconnect["back_after_s"] = round(time.time() - t0, 2) if len(m.first_msg_s) > before else None

    running = [asyncio.create_task(t) for t in tasks]
    if a.reconnect_at and "pumpapi" in meters:
        running.append(asyncio.create_task(force_reconnect()))
    await asyncio.sleep(a.secs)
    stop.set()
    await asyncio.sleep(3)
    for t in running:
        t.cancel()
    await asyncio.gather(*running, return_exceptions=True)
    wall = time.time() - t_start
    cpu = time.process_time() - cpu0

    res: dict = {"utc": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M"), "secs": round(wall, 1),
                 "cpu_share_of_one_core": round(cpu / wall, 3),
                 "streams": {k: m.summary(wall) for k, m in meters.items()}}
    if "pumpapi" in meters:
        tot = sum(st.kinds.values()) or 1
        res["pumpapi"] = {
            "kinds_per_s": {f"{p}/{x}": round(c / wall, 2) for (p, x), c in st.kinds.most_common(25)},
            "share_of_raw_bytes": {f"{p}/{x}": round(b / max(1, meters["pumpapi"].raw), 3)
                                   for (p, x), b in st.kind_bytes.most_common(8)},
            "pump_related_msg_share": round(sum(c for (p, _), c in st.kinds.items() if p in ("pump", "pump-amm"))
                                            / tot, 3),
            "trades_per_day": {p: round(c / wall * 86400) for p, c in st.trades.items()},
            "creates_per_day": round(len(st.creates) / wall * 86400),
            "field_present_share": {p: {k: round(v / max(1, st.trades[p]), 3) for k, v in f.items()}
                                    for p, f in st.fields.items()},
            "breakdown_len": {p: dict(sorted(c.items())) for p, c in st.breakdown_len.items()},
            "non_sol_quote_share": {p: round(c / max(1, st.trades[p]), 3) for p, c in st.non_sol_quote.items()},
            "duplicate_sig_msgs": dict(st.pa_dup),
            "lag_ms_arrival_minus_timestamp": {q: pct(st.pa_lag_ms, q) for q in (0.1, 0.5, 0.9, 0.99)},
            "distinct_coins_traded": len(st.pa_sigs["pump"]), "distinct_pools_traded": len(st.pa_sigs["pump-amm"]),
        }
        res["pumpapi"]["reserve_chain"] = {**dict(st.chain), "coins_with_a_break": len(st.chain_breaks)}
        if st.pa_first and st.pa_last and st.pa_last[0] > st.pa_first[0]:
            dt = st.pa_last[0] - st.pa_first[0]
            res["pumpapi"]["slots_per_s"] = round((st.pa_last[1] - st.pa_first[1]) / dt, 2)
    if not a.no_logs:
        res["logs"] = {}
        for program, tag in ((PUMP, "pump"), (PUMP_AMM, "pumpswap")):
            c = st.lg[program]
            if not c:
                continue
            res["logs"][tag] = {
                "counts": dict(c), "failed_share": round(c["failed"] / max(1, c["notifications"]), 3),
                "events_per_s": {k: round(v / wall, 2) for k, v in st.lg_events[program].items()},
                "bytes_per_notification_p50": pct(st.lg_bytes[program], 0.5),
                "trade_ix_without_event_share": round(c["trade_ix_no_event"] / max(1, c["trade_ix"]), 3),
                "distinct_keys": len(st.lg_sigs[program]),
            }
        res["logs"]["trade_event_layout_check"] = dict(st.trade_check)
        lags = [x for _, x in st.cross_lag]
        res["logs"]["seconds_logs_after_pumpapi"] = {q: pct(lags, q) for q in (0.1, 0.5, 0.9)}
        # the same by thirds of the run: a lag that grows is a node falling behind
        if st.cross_lag:
            t0, t1 = st.cross_lag[0][0], st.cross_lag[-1][0]
            third = (t1 - t0) / 3 or 1
            res["logs"]["median_lag_by_third"] = [
                pct([x for t, x in st.cross_lag if t0 + k * third <= t <= t0 + (k + 1) * third], 0.5) for k in range(3)]
    if reconnect:
        res["reconnect_test"] = reconnect
    if "pool_subs" in meters:
        res["pool_subs"] = {"pools": len(st.ps_pools), "acked": len(st.ps_subs), **dict(st.ps)}
    if a.pumpportal:
        both = set(st.pp_creates) & set(st.creates)
        res["pumpportal"] = {"counts": dict(st.pp), "create_fields": dict(st.pp_fields), "notes": st.pp_notes,
                             "creates_pp": len(st.pp_creates), "creates_pumpapi": len(st.creates),
                             "creates_in_both": len(both)}
    if a.check and "pumpapi" in meters:
        res["completeness"] = await completeness(st, a.check, a.pools, not a.no_logs,
                                                 not (a.no_logs or a.no_amm_logs))
    OUT.mkdir(exist_ok=True)
    path = OUT / f"probe_{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M')}.json"
    path.write_text(json.dumps(res, indent=1))
    print(json.dumps(res, indent=1))
    print("written", path)


if __name__ == "__main__":
    asyncio.run(main())
