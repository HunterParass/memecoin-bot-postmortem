"""The bot's outbound requests in simulated time, counted (Oct 26, round 4; research/RPC_BUDGET_OCT26.md).

The paper bot's BOOST engine, its real loops and its real clients (SolanaRpc, PumpFunApi, PumpSwapApi, DexScreener,
Jupiter, GeckoTerminal, wired as `memebot run` wires them), runs against a synthetic market for a few simulated days.
No network: every client's HTTP goes to one fake (httpx.MockTransport) that answers like the RPC node and the web
APIs would, and the usage meter (memebot/utils/usage.py) counts each request by client and method, retries included,
exactly as it does in the running bot.

The market: BOOST triggers at `--triggers` a day (Poisson), each one a shadow trade from research/shadow_oct16.csv
drawn at random (3,914 triggers, Sep 25 - Oct 16): whether the rule could buy it, whether and when it graduated, when
its largest holders sold (the insider watch). Its curve follows a path through those moments. `--grads` graduations
a day in all (PumpPortal's migration stream: the buyback monitor's sample, the follow-ups, the migration curves). A
coin falls off pump.fun's board once it's under `--board-floor` of the graduation market cap.

  python research/rpc_budget_study.py                       # 3 days at 70 triggers and 600 graduations a day
  python research/rpc_budget_study.py --triggers 300 --days 2   # early October's pace
  python research/rpc_budget_study.py --public              # the public RPC (no holder/insider reads)
  python research/rpc_budget_study.py --chain --triggers 280 --days 2   # Nov 8: pump.fun blocked, coins found on-chain

Prints requests per hour and per 30-day month by client and method, and the RPC's Helius credits a month.

`--chain` (Nov 8, round 6; research/RPC_CUT_NOV08.md) is the home PC since Oct 30: pump.fun's web APIs answer 403,
the scanner reads the curve feed (data/curve_feed.py) on a fake websocket that pushes each coin's curve writes (a
trade every few seconds while it moves, lognormal gaps calibrated on research/rpc_cut_ws_probe.json), half the
coins' launches come from PumpPortal and the rest are looked up, the tape and the crowd come from
getTransactionsForAddress. The websocket's own bytes are the measured stream (`--ws-kbps`), not the sim's coins.
`--set strategies.boost.feed_reads=false --set strategies.boost.quiet_pool_reads=false` is the code before the cut.
"""

from __future__ import annotations

import argparse
import asyncio
import base64
import contextvars
import csv
import functools
import heapq
import json
import math
import random
import struct
import sys
import types
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

import httpx
import yaml
from solders.keypair import Keypair
from solders.pubkey import Pubkey

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from memebot.config import Config  # noqa: E402
from memebot.constants import (  # noqa: E402
    PUMP_AMM_PROGRAM,
    PUMP_CURVE_K,
    PUMP_GRADUATION_MCAP_SOL,
    PUMP_PROGRAM,
    SOL_MINT,
    TOKEN_2022_PROGRAM,
    TOKEN_PROGRAM,
)
from memebot.data.chain_tape import TRADE_EVENT  # noqa: E402
from memebot.data.pool_price import bonding_curve_address, canonical_pool  # noqa: E402
from memebot.data.solana_rpc import derive_ata  # noqa: E402
from memebot.strategy.buyback_watch import boost_vault  # noqa: E402
from memebot.utils.clock import SimClock  # noqa: E402
from memebot.utils.usage import UsageMeter, label  # noqa: E402

PROBE_PATH = ROOT / "research" / "rpc_cut_ws_probe.json"
# writes to a curve (trades) as lognormal gaps by the curve's level, (median s, p90 s): the Nov 8 probe's defaults
WRITE_GAPS = {"low": (2.0, 30.0), "watched": (3.0, 40.0), "top": (1.5, 15.0)}
ZONE_FLOOR = 0.25   # the subscriptions' lower edge: a write under it isn't delivered (byte 6 of the reserves is 2+)
LAUNCH_KNOWN = 0.5  # the share of coins whose launch PumpPortal reported (the rest are looked up on the RPC)

CSV_PATH = ROOT / "research" / "shadow_oct16.csv"
START = datetime(2026, 10, 19, tzinfo=timezone.utc).timestamp()   # a Monday, 00:00 UTC
RPC_URL = "https://mainnet.helius-rpc.com/?api-key=SIMULATED"
GRAD_PRICE_SOL = PUMP_GRADUATION_MCAP_SOL / 1e9
MONTH_H = 30 * 24
BOARD_ROWS = 150
FILL_BELOW = 0.60   # the board's other rows: coins under the trigger level (entry_frac), never watched
FEATURE: contextvars.ContextVar[str] = contextvars.ContextVar("feature", default="other")
# the engine's and the shadow book's steps that make requests, each counted apart from the loop that runs it
ENGINE_STEPS = ("_scan_curves", "_boost_pending_onchain", "_boost_order", "_opp_prices", "_price_after_buy",
                "_paper_requote", "_confirm_graduation", "_find_pool", "_curve_price_jobs", "_arm_insider_alarm",
                "_mint_problem")
SHADOW_STEPS = ("holders_at_trigger", "entities_at_buy", "crowd_at_buy", "climb_at_buy", "resolve_once", "tapes_once",
                "paths_once", "runners_once", "late_exits_once", "decision_paths_once", "hybrid_seconds_once")


def iso(ts: float) -> str:
    return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")


def pubkey() -> str:
    return str(Keypair().pubkey())


def _f(r: dict, k: str) -> float | None:
    try:
        return float(r[k])
    except (KeyError, TypeError, ValueError):
        return None


def load_rows(path: Path = CSV_PATH) -> list[dict]:
    """The shadow trades' moments: (frac at the trigger, bought by the rule, graduated, minutes to the buy and to the
    graduation, seconds from the look to the insiders' 120 s alarm, armed)."""
    out = []
    with open(path, newline="") as fh:
        for r in csv.DictReader(fh):
            out.append({"frac": _f(r, "frac") or 0.62, "bought": r.get("bought_by_rule") == "True",
                        "graduated": r.get("graduated") == "True", "mtb": _f(r, "minutes_to_buy"),
                        "mtg": _f(r, "minutes_to_graduation"), "alarm120": _f(r, "alarm120_at_s"),
                        "armed": _f(r, "insider_watch_pct") is not None})
    return out


# ------------------------------------------------------------------------------------------------- the synthetic market

@dataclass
class Coin:
    mint: str
    t0: float                                   # first on the board (the trigger)
    points: list[tuple[float, float]]           # (time, share of the graduation market cap), straight lines between
    grad_at: float | None
    insider_drop_at: float | None = None        # the largest holders sell 20% of their bag then
    post_x: float = 1.0                          # the pool's price after graduation, x the graduation price
    mayhem: bool = False
    curve: str = ""
    pool: str = ""
    holders: list[tuple[str, str, int]] = field(default_factory=list)   # (token account, wallet, raw amount)
    curve_ata: str = ""
    launch_known: bool = True                   # PumpPortal named its curve (else the feed looks the mint up)

    def frac(self, t: float) -> float:
        pts = self.points
        if t <= pts[0][0]:
            return pts[0][1]
        for (a, fa), (b, fb) in zip(pts, pts[1:]):
            if t <= b:
                return fa + (fb - fa) * (t - a) / max(1e-9, b - a)
        return pts[-1][1]

    def complete(self, t: float) -> bool:
        return self.grad_at is not None and t >= self.grad_at


class World:
    """The coins, their accounts on the fake chain, and the graduations the stream reports."""

    def __init__(self, rng: random.Random, start: float, days: float, triggers_per_day: float,
                 grads_per_day: float, rows: list[dict], board_floor: float = 0.40, wallet_pool: int = 400,
                 repeat_share: float = 0.5) -> None:
        self.rng, self.board_floor = rng, board_floor
        # pump.fun's board always lists the ~150 curve coins nearest graduation: the rows the triggers' coins leave are
        # coins between the board's floor and the trigger level, which no rule watches. Without them the board was
        # empty most of the time, as the real one never is (Oct 26: the off-board read reads every coin every 10 s
        # while the board is empty or failing). Drawn apart from `rng`, so the market is the same as before.
        self.filler = [{"mint": pubkey(), "symbol": "FILL", "complete": False, "market_cap": mcap,
                        "usd_market_cap": mcap * 150.0, "ath_market_cap": mcap * 150.0,
                        "created_timestamp": (start - 1200) * 1000, "program": "pump", "total_supply": 10**15,
                        "quote_mint": "11111111111111111111111111111111", "creator": pubkey()}
                       for i in range(BOARD_ROWS) if board_floor < FILL_BELOW
                       for mcap in [(board_floor + (FILL_BELOW - board_floor) * (i + 0.5) / BOARD_ROWS)
                                    * PUMP_GRADUATION_MCAP_SOL]]
        self.coins: dict[str, Coin] = {}
        self.addr: dict[str, tuple[str, object]] = {}          # address -> (kind, coin or data)
        self.wallets = [pubkey() for _ in range(wallet_pool)]  # traders seen on many coins (funders cached)
        self.repeat_share = repeat_share
        # the insiders' 120 s alarm (or none) of the coins the watch was armed on, by whether they graduated: every
        # bought coin draws from its class (the older rows were recorded before the watch existed)
        self.alarms = {g: [r["alarm120"] for r in rows if r["armed"] and r["graduated"] == g] or [None]
                       for g in (True, False)}
        self.migrations: list[tuple[float, str, str]] = []     # (ts, mint, pool)
        self.sigs: dict[str, dict] = {}
        self.blocked = False      # pump.fun's web APIs answer 403 (the home PC since Oct 30; --chain)
        self.gaps = dict(WRITE_GAPS)
        self.writes: list[tuple[float, str, Coin]] = []        # (ts, curve, coin): the websocket's notifications
        end = start + days * 86400
        t = start
        while True:
            t += rng.expovariate(triggers_per_day / 86400)
            if t >= end:
                break
            self._coin(t, rng.choice(rows))
        own = sum(1 for c in self.coins.values() if c.grad_at is not None and c.grad_at < end)
        rate = max(0.0, grads_per_day - own / days)
        t = start
        while True:
            t += rng.expovariate(rate / 86400) if rate > 0 else end
            if t >= end:
                break
            mint = pubkey()
            pool = canonical_pool(mint)
            mayhem = rng.random() < 0.5   # Mayhem or another quote: half of the others (buyback_watch.py)
            self.addr[pool] = ("pool", {"mayhem": mayhem, "ts": t})
            self.addr[boost_vault(pool)] = ("vault", {"ts": t})
            self.migrations.append((t, mint, pool))
        for c in self.coins.values():
            if c.grad_at is not None and c.grad_at < end:
                self.migrations.append((c.grad_at, c.mint, c.pool))
        self.migrations.sort()

    def make_writes(self, rng: random.Random, gaps: dict | None = None) -> None:
        """Each coin's curve writes: a renewal process with lognormal gaps by the curve's level while its path moves
        (no trades, no writes, on a flat path), the completion and the migration's zeroed reserves. Writes under
        ZONE_FLOOR aren't delivered, as the subscriptions' filters don't. Drawn from `rng` after the market."""
        self.gaps = dict(gaps or WRITE_GAPS)
        out = []
        for c in self.coins.values():
            t = c.points[0][0]
            end_t = c.grad_at if c.grad_at is not None else c.points[-1][0]
            while t < end_t:
                f = c.frac(t)
                moving = any(a <= t < b and fa != fb for (a, fa), (b, fb) in zip(c.points, c.points[1:]))
                if f >= ZONE_FLOOR and moving:
                    out.append((t, c.curve, c))
                med, p90 = self.gaps["top" if f >= 0.85 else "watched" if f >= 0.6 else "low"]
                t += rng.lognormvariate(math.log(med), math.log(p90 / med) / 1.2816)
            if c.grad_at is not None:
                out.append((c.grad_at, c.curve, c))          # the last buy: complete
                out.append((c.grad_at + 5.0, c.curve, c))    # the migration zeroes the reserves
            c.launch_known = rng.random() < LAUNCH_KNOWN
        out.sort(key=lambda w: w[0])
        self.writes = out

    def notification(self, curve: str, coin: Coin, t: float) -> str:
        """A programNotification as the node sends it (its size matters: Helius bills the bytes)."""
        slot = int((t - START) * 2.5) + 300_000_000
        return json.dumps({"jsonrpc": "2.0", "method": "programNotification", "params": {"subscription": 1, "result": {
            "context": {"slot": slot}, "value": {"pubkey": curve, "account": {
                "lamports": 1_600_000, "data": [self.curve_data(coin, t), "base64"], "owner": PUMP_PROGRAM,
                "executable": False, "rentEpoch": 18446744073709551615, "space": 166}}}}})

    def _coin(self, t0: float, r: dict) -> None:
        rng, f0 = self.rng, min(0.97, max(0.60, r["frac"]))
        mtb = r["mtb"] if r["mtb"] is not None else rng.uniform(1, 5)
        mtg = r["mtg"] if r["mtg"] is not None else mtb + rng.uniform(1, 5)
        if r["bought"]:
            tb = t0 + max(5.0, mtb * 60 - 30) if f0 < 0.85 else t0
            pts = [(t0, f0), (tb, max(f0, 0.86))]
            if r["graduated"]:
                tg = max(tb + 25.0, t0 + mtg * 60)
                pts.append((tg, 0.95))
            else:
                tg = None
                pts += [(tb + 90, 0.87), (tb + 300, 0.5), (tb + 1500, 0.15)]
        else:
            if r["graduated"]:
                tg = t0 + max(10.0, mtg * 60)
                pts = [(t0, min(f0, 0.84)), (tg - 8, 0.84)] if tg - 8 > t0 else [(t0, min(f0, 0.84))]
            else:
                tg, peak = None, rng.uniform(min(f0, 0.84), 0.84)
                pts = [(t0, min(f0, 0.84)), (t0 + 120, peak), (t0 + 420, 0.5), (t0 + 1500, 0.15)]
        c = Coin(pubkey(), t0, pts, tg, post_x=math.exp(rng.gauss(0.0, 0.35)))
        alarm = rng.choice(self.alarms[r["graduated"]]) if r["bought"] else None
        if alarm is not None:
            look = pts[1][0] + 15.0
            c.insider_drop_at = look + max(5.0, alarm - 60.0)   # first over 10% sold before the 120 s mark
        c.curve = bonding_curve_address(c.mint)
        c.pool = canonical_pool(c.mint)
        c.curve_ata = pubkey()
        for _ in range(20):
            w = rng.choice(self.wallets) if rng.random() < self.repeat_share else pubkey()
            c.holders.append((pubkey(), w, int(rng.uniform(5e12, 3e13))))   # 0.5-3% of the supply each
        self.coins[c.mint] = c
        self.addr[c.mint] = ("mint", c)
        self.addr[c.curve] = ("curve", c)
        self.addr[c.curve_ata] = ("curve_ata", c)
        for acc, _, _ in c.holders:
            self.addr[acc] = ("holder", c)
        self.addr[c.pool] = ("pool", c)
        self.addr[derive_ata(c.pool, c.mint, TOKEN_2022_PROGRAM)] = ("base_vault", c)
        self.addr[derive_ata(c.pool, SOL_MINT, TOKEN_PROGRAM)] = ("quote_vault", c)
        self.addr[boost_vault(c.pool)] = ("vault", {"ts": tg or 0.0})

    def board(self, t: float) -> list[dict]:
        """pump.fun's graduating board: the coins nearest graduation, no reserves (as since Oct 16)."""
        rows = []
        for c in self.coins.values():
            if c.t0 <= t and not c.complete(t) and c.frac(t) >= self.board_floor:
                mcap = c.frac(t) * PUMP_GRADUATION_MCAP_SOL
                rows.append({"mint": c.mint, "symbol": c.mint[:5], "complete": False, "market_cap": mcap,
                             "usd_market_cap": mcap * 150.0, "ath_market_cap": mcap * 150.0,
                             "created_timestamp": (c.t0 - 1200) * 1000, "program": "pump", "total_supply": 10**15,
                             "quote_mint": "11111111111111111111111111111111", "creator": c.holders[0][1]})
        rows.sort(key=lambda r: -r["market_cap"])
        rows = rows[:BOARD_ROWS]
        return rows + self.filler[:BOARD_ROWS - len(rows)]

    # --- the fake chain ---------------------------------------------------------------------------------------------

    def curve_data(self, c: Coin, t: float) -> str:
        complete = c.complete(t)
        if complete:
            v_tok = v_sol = 0
        else:
            price = c.frac(t) * GRAD_PRICE_SOL
            v_sol_f = (PUMP_CURVE_K * price) ** 0.5
            v_sol, v_tok = int(v_sol_f * 1e9), int(v_sol_f / price * 1e6)
        raw = bytearray(123)
        raw[0:8] = bytes(8)
        struct.pack_into("<5Q", raw, 8, v_tok, v_sol, 0, 0, 10**15)
        raw[48] = 1 if complete else 0
        raw[81] = 1 if c.mayhem else 0
        return base64.b64encode(bytes(raw)).decode()

    def pool_data(self, mayhem: bool) -> str:
        raw = bytearray(300)
        raw[75:107] = bytes(Pubkey.from_string(SOL_MINT))
        raw[243] = 1 if mayhem else 0
        struct.pack_into("<q", raw, 245, int(17.585e9))
        return base64.b64encode(bytes(raw)).decode()

    def account(self, a: str, enc: str, t: float) -> dict | None:
        kind, obj = self.addr.get(a, (None, None))
        if kind == "curve":
            return {"owner": PUMP_PROGRAM, "data": [self.curve_data(obj, t), "base64"], "lamports": 1}
        if kind == "pool":
            mayhem = obj.mayhem if isinstance(obj, Coin) else obj["mayhem"]
            live = obj.complete(t) if isinstance(obj, Coin) else t >= obj["ts"]
            return {"owner": PUMP_AMM_PROGRAM, "data": [self.pool_data(mayhem), "base64"]} if live else None
        if kind == "mint":
            supply = 10**15 - (int((t - obj.grad_at) // 12) * 10**9 if obj.complete(t) else 0)   # the agent burns
            info = {"decimals": 6, "supply": str(supply), "mintAuthority": None, "freezeAuthority": None,
                    "extensions": [{"extension": "metadataPointer"}, {"extension": "tokenMetadata", "state": {}}]}
            return {"owner": TOKEN_2022_PROGRAM,
                    "data": {"program": "spl-token-2022", "parsed": {"type": "mint", "info": info}}}
        if kind in ("holder", "curve_ata"):
            c = obj
            if kind == "curve_ata":
                wallet, amount = c.curve, int(4e14)
            else:
                _, wallet, amount = next(h for h in c.holders if h[0] == a)
                if c.insider_drop_at is not None and t >= c.insider_drop_at:
                    amount = int(amount * 0.8)
            return {"owner": TOKEN_2022_PROGRAM, "data": {"program": "spl-token-2022", "parsed": {"type": "account",
                    "info": {"mint": c.mint, "owner": wallet, "tokenAmount": {
                        "amount": str(amount), "decimals": 6, "uiAmount": amount / 1e6}}}}}
        if kind in ("base_vault", "quote_vault"):
            c = obj
            if not c.complete(t):
                return None
            if kind == "base_vault":
                amount, mint = int(2.06e14), c.mint
            else:   # SOL in the pool: the price is (SOL + virtual SOL) / tokens
                amount, mint = int(max(1.0, c.post_x * GRAD_PRICE_SOL * 2.06e8 - 17.585) * 1e9), SOL_MINT
            return {"owner": TOKEN_2022_PROGRAM if kind == "base_vault" else TOKEN_PROGRAM, "data": {"parsed": {
                    "type": "account", "info": {"mint": mint, "owner": c.pool, "tokenAmount": {
                        "amount": str(amount), "decimals": 6 if kind == "base_vault" else 9,
                        "uiAmount": amount / (1e6 if kind == "base_vault" else 1e9)}}}}}
        return None   # the vault after its last buy (closed), program accounts, configs, wallets

    def rpc(self, method: str, params: list, t: float):
        slot = int((t - START) * 2.5) + 300_000_000
        if method == "getMultipleAccounts":
            enc = (params[1] if len(params) > 1 else {}).get("encoding", "base64")
            return {"context": {"slot": slot}, "value": [self.account(a, enc, t) for a in params[0]]}
        if method == "getAccountInfo":
            enc = (params[1] if len(params) > 1 else {}).get("encoding", "base64")
            return {"context": {"slot": slot}, "value": self.account(params[0], enc, t)}
        if method == "getTokenLargestAccounts":
            c = self.coins.get(params[0])
            if c is None:
                return {"value": []}
            rows = [(c.curve_ata, int(4e14))] + [(acc, amt) for acc, _, amt in c.holders]
            return {"context": {"slot": slot}, "value": [{"address": a, "amount": str(n), "decimals": 6,
                                                          "uiAmount": n / 1e6} for a, n in rows[:20]]}
        if method == "getSignaturesForAddress":
            kind, obj = self.addr.get(params[0], (None, None))
            if kind == "vault":
                g = int(obj["ts"])
                times = [g] + [g + 2 + 12 * i for i in range(29)]
                return [{"signature": f"S{params[0][:8]}{i}", "slot": slot - 1000 + i, "blockTime": x, "err": None}
                        for i, x in enumerate(times)][::-1]
            return [{"signature": f"W{params[0][:8]}{i}", "slot": slot - 10 - i, "blockTime": int(t) - 3600 * i,
                     "err": None} for i in range(3)]
        if method == "getTransaction":
            return None
        if method == "getTokenAccountsByOwner":   # the curve feed's mint lookup: the curve's own token account
            kind, obj = self.addr.get(params[0], (None, None))
            program = (params[1] or {}).get("programId")
            if kind != "curve" or program != TOKEN_2022_PROGRAM:
                return {"context": {"slot": slot}, "value": []}
            return {"context": {"slot": slot}, "value": [{"pubkey": obj.curve_ata, "account": {
                "data": {"parsed": {"info": {"mint": obj.mint, "owner": obj.curve}}}}}]}
        if method == "getTransactionsForAddress":   # the chain tape: full transactions, 10 credits per 100
            kind, obj = self.addr.get(params[0], (None, None))
            n = int((params[1] or {}).get("limit") or 100)
            if kind != "curve":
                return {"data": [], "paginationToken": None}
            return {"data": [self.trade_tx(obj, t - 3.0 * i) for i in range(n)], "paginationToken": None}
        return None

    def trade_tx(self, c: Coin, ts: float) -> dict:
        """One curve trade as the tape decodes it (data/chain_tape.py): a TradeEvent in the logs."""
        raw = bytearray(120)
        raw[0:8] = TRADE_EVENT
        raw[8:40] = bytes(Pubkey.from_string(c.mint))
        struct.pack_into("<QQ", raw, 40, int(0.5e9), int(1e12))
        raw[56] = 1
        raw[57:89] = bytes(Pubkey.from_string(self.wallets[int(ts) % 50]))
        struct.pack_into("<q", raw, 89, int(ts))
        return {"blockTime": int(ts), "slot": int((ts - START) * 2.5) + 300_000_000, "transactionIndex": 0,
                "meta": {"logMessages": ["Program data: " + base64.b64encode(bytes(raw)).decode()]}}


# ------------------------------------------------------------------------------------------------- the web APIs

def make_handler(world: World, clock: SimClock):
    def handler(request: httpx.Request) -> httpx.Response:
        t, host, path = clock.now(), request.url.host, request.url.path
        q = dict(request.url.params)
        if host == "mainnet.helius-rpc.com" or "solana.com" in host:
            body = json.loads(request.content)
            return httpx.Response(200, json={"jsonrpc": "2.0", "id": body.get("id"),
                                             "result": world.rpc(body["method"], body.get("params") or [], t)})
        if world.blocked and host.endswith("pump.fun"):
            return httpx.Response(403, text="<html>Just a moment...</html>")   # Cloudflare, as at home since Oct 30
        if host == "frontend-api-v3.pump.fun":
            if path.startswith("/coins/boards/"):
                return httpx.Response(200, json={"coins": world.board(t)})
            if path.startswith("/coins-v2/"):
                c = world.coins.get(path.rsplit("/", 1)[-1])
                done = c is not None and c.complete(t)
                return httpx.Response(200, json={"complete": done, "boost_mode": "ACTIVE" if done else "NONE"})
            return httpx.Response(200, json={"coins": [], "count": 0})
        if host == "swap-api.pump.fun":
            if path == "/v1/pools/pump-pool":
                c = world.coins.get(q.get("base", ""))
                if c is None or not c.complete(t):
                    return httpx.Response(404)
                return httpx.Response(200, json={"address": c.pool, "timestamp": iso(c.grad_at)})
            if path.endswith("/trades"):
                mint = path.split("/")[3]
                cur = q.get("cursor", "")
                page = int(cur.split("p")[-1]) if "p" in cur else 0
                rows = [{"timestamp": iso(t - 600 - 3 * (page * 100 + i)), "userAddress": world.wallets[i % 50],
                         "type": "buy" if i % 3 else "sell", "amountSol": "0.5", "baseAmount": "1000000",
                         "priceSol": "0.0000004", "slotIndexId": f"{300_000_000 - i}-{i}", "tx": f"T{i}"}
                        for i in range(100)]
                more = page < 4 and mint in world.coins
                return httpx.Response(200, json={"trades": rows, "pagination": {
                    "hasMore": more, "nextCursor": f"{cur.split('p')[0]}p{page + 1}"}})
            if path.endswith("/candles"):
                c = world.coins.get(path.split("/")[3])
                before = float(q.get("beforeTs", t))
                start = float(q.get("createdTs", 0)) / 1000
                rows = []
                x = max(start, before - 3600 * 6)
                while x < before and len(rows) < 1000:
                    px = (c.frac(x) if c else 1.0) * GRAD_PRICE_SOL
                    rows.append({"timestamp": int(x * 1000), "open": px, "high": px, "low": px, "close": px})
                    x += 60
                return httpx.Response(200, json=rows)
            return httpx.Response(404)
        if host == "api.dexscreener.com":
            mints = path.rsplit("/", 1)[-1].split(",")
            return httpx.Response(200, json=[{"chainId": "solana", "dexId": "pumpswap", "pairAddress": m[:8],
                                              "baseToken": {"address": m}, "priceUsd": "0.00006",
                                              "liquidity": {"usd": 30000}} for m in mints])
        if host == "api.jup.ag":
            return httpx.Response(200, json={SOL_MINT: {"usdPrice": 150.0, "priceChange24h": 0.5}})
        if host == "api.geckoterminal.com":
            return httpx.Response(200, json={"data": []})
        return httpx.Response(404)
    return handler


# ------------------------------------------------------------------------------------------------- the bot, wired

class SimSleep:
    """asyncio.sleep in simulated time, for the engine's own waits (the ledger's price reads, the pool lookups)."""

    def __init__(self, clock: SimClock) -> None:
        self.clock, self.heap, self.n = clock, [], 0

    async def sleep(self, delay: float = 0.0, result=None):
        if delay <= 0:
            await asyncio.sleep(0)
            return result
        fut = asyncio.get_running_loop().create_future()
        self.n += 1
        heapq.heappush(self.heap, (self.clock.now() + delay, self.n, fut))
        await fut
        return result

    def due(self) -> float | None:
        return self.heap[0][0] if self.heap else None

    def wake(self, now: float) -> None:
        while self.heap and self.heap[0][0] <= now:
            _, _, fut = heapq.heappop(self.heap)
            if not fut.done():
                fut.set_result(None)


class SimWs:
    """The node's websocket in simulated time: subscription acks, then the world's writes as they come due."""

    def __init__(self, world: World, clock: SimClock, sim: SimSleep) -> None:
        self.world, self.clock, self.sim, self.acks, self.i = world, clock, sim, [], 0

    async def send(self, payload: str) -> None:
        self.acks.append(json.dumps({"jsonrpc": "2.0", "result": len(self.acks) + 1, "id": json.loads(payload)["id"]}))

    async def recv(self) -> str:
        if self.acks:
            return self.acks.pop(0)
        while True:
            if self.i >= len(self.world.writes):
                await self.sim.sleep(10 * 365 * 86400)   # nothing more: the sim ends first
                continue
            t, curve, coin = self.world.writes[self.i]
            now = self.clock.now()
            if t <= now:
                self.i += 1
                return self.world.notification(curve, coin, t)
            await self.sim.sleep(t - now)


class SimConnect:
    def __init__(self, ws: SimWs) -> None:
        self.ws = ws

    def __call__(self, url, **kw):
        ws = self.ws

        class Ctx:
            async def __aenter__(self):
                return ws

            async def __aexit__(self, *a):
                return False
        return Ctx()


def build(cfg: Config, world: World, clock: SimClock, meter: UsageMeter, store, sim: SimSleep | None = None):
    """The engine as `memebot run` wires it for BOOST (cli._run), every client on the fake transport."""
    from memebot.cli import boost_book, build_live_components
    from memebot.config import PUBLIC_RPC_HOST, Secrets
    from memebot.data.geckoterminal import GeckoTerminal
    from memebot.data.pool_price import PoolPriceWatcher
    from memebot.data.pumpfun import PumpFunApi, PumpSwapApi
    from memebot.data.solana_rpc import SolanaRpc
    from memebot.engine import Engine
    from memebot.execution.paper import PaperExecutor
    from memebot.risk.costs import CostModel
    from memebot.strategy.boost import BoostScanner
    from memebot.strategy.buyback_watch import BuybackWatch
    from memebot.strategy.insider_alarm import InsiderAlarm
    from memebot.utils.ratelimit import RateLimiter

    market, dex, jup, rpc, creators, clients = build_live_components(cfg, Secrets(), store)
    ex = PaperExecutor(cfg.paper, cfg.execution, clock=clock, sleep_for_latency=False)
    engine = Engine(cfg, market, ex, store, clock=clock, creators=creators, reputation=market.reputation)
    private = PUBLIC_RPC_HOST not in cfg.api.rpc_url
    if cfg.exits.fast_price:
        engine.pool_prices = PoolPriceWatcher(rpc, clock=clock.now)
    if cfg.crowd.pool_trades:
        gt = GeckoTerminal(cfg.api.geckoterminal_base_url, rate_per_s=cfg.crowd.rps)
        clients.append(gt)
        engine.pool_feed = gt
    bc = cfg.strategies.boost
    scan_api = PumpFunApi(rate_per_s=0.5)
    scan_api.max_retries = 0
    swap_api, record_api = PumpSwapApi(), PumpSwapApi(rate_per_s=0.5)
    scan_api.meter_tag, record_api.meter_tag = "pumpfun:scan", "pumpswap-api:record"
    clients += [scan_api, swap_api, record_api]
    holder_rpc = None
    if bc.record_trigger_context and private:
        holder_rpc = SolanaRpc(cfg.api.rpc_url, 2.0, max_retries=0)
        holder_rpc.meter_tag = "rpc:holders"
        clients.append(holder_rpc)
    engine.boost_api, engine.pumpswap = scan_api, swap_api
    engine.shadow = boost_book(cfg, store, api=swap_api, costs=CostModel(cfg.execution), rpc=holder_rpc,
                               record_api=record_api)
    engine.boost_scanner = BoostScanner(bc, already_seen=engine.shadow.seen())
    if bc.buyback_watch:
        bb_rpc = SolanaRpc(cfg.api.rpc_url, 1.0, max_retries=0)
        bb_rpc.meter_tag = "rpc:buyback"
        clients.append(bb_rpc)
        engine.buyback_watch = BuybackWatch(store, bb_rpc, bc.buyback_watch_per_hour)
    if (bc.insider_alarm or bc.insider_alarm_watch) and private:
        alarm_rpc = SolanaRpc(cfg.api.rpc_url, 5.0, max_retries=0)
        alarm_rpc.meter_tag = "rpc:insider"
        clients.append(alarm_rpc)
        engine.insider_alarm = InsiderAlarm(alarm_rpc, bc.insider_alarm_share, bc.insider_alarm_top_k)
    if bc.chain_tape and private:   # Nov 6: the tape and the crowd at the buy from the chain (cli._run)
        from memebot.data.chain_tape import ChainTape

        tape_rpc = SolanaRpc(cfg.api.rpc_url, 1.0, max_retries=0)
        tape_rpc.meter_tag = ChainTape.meter_tag
        clients.append(tape_rpc)
        engine.shadow.tape_chain = ChainTape(tape_rpc)
    if bc.buyback_watch and bc.crowd_watch and private:   # Nov 7: crowding watch D
        from memebot.data.chain_tape import ChainTape
        from memebot.strategy.crowd_watch import CrowdWatch

        cw_rpc = SolanaRpc(cfg.api.rpc_url, 0.5, max_retries=0)
        cw_rpc.meter_tag = "rpc:crowd"
        clients.append(cw_rpc)
        engine.crowd_watch = CrowdWatch(store, cw_rpc, ChainTape(cw_rpc))
    feed = None
    if bc.scan_source != "board":
        from memebot.data.curve_feed import LOOKUP_MARGIN, CurveFeed, ScanSources, ws_url
        from memebot.data.pumpportal import PumpCreate

        feed_rpc = SolanaRpc(cfg.api.rpc_url, 2.0, max_retries=0)
        feed_rpc.meter_tag = "rpc:curve_feed"
        clients.append(feed_rpc)
        lookup = max(0.3, bc.entry_frac - LOOKUP_MARGIN)
        feed = CurveFeed(ws_url(cfg.api.rpc_url), feed_rpc, entry_frac=bc.entry_frac, lookup_frac=lookup,
                         max_age_s=bc.max_age_hours * 3600, clock=clock.now,
                         connect=SimConnect(SimWs(world, clock, sim)), from_frac=lookup if bc.feed_narrow else None)
        for c in world.coins.values():   # the launches PumpPortal reported, before the bot started
            if c.launch_known:
                feed.note_event(PumpCreate(c.mint, c.holders[0][1], c.mint[:5], c.mint[:5], None, 0.0, 0.0, None,
                                           None, None, "pump", "sig", ts=c.t0 - 1200))
        engine.boost_api = ScanSources(scan_api, feed, bc.scan_source, bc.chain_fallback_after_s, clock=clock.now)
        if bc.feed_reads and engine.pool_prices is not None:
            from memebot.data.feed_prices import FeedCurvePrices

            engine.pool_prices = FeedCurvePrices(engine.pool_prices, feed)
    engine.feed = feed
    transport = httpx.MockTransport(make_handler(world, clock))
    for c in clients:
        c.client = httpx.AsyncClient(transport=transport)
        c.limiter = RateLimiter(1e9)   # counts, not pacing: simulated time doesn't wait for a token bucket
    return engine, clients


def loops(engine, cfg: Config) -> list[tuple[str, object, float]]:
    """engine.run()'s loops on these settings (the PumpPortal stream is replaced by the world's migrations)."""
    out = [("positions", engine.manage_positions_once, cfg.exits.check_interval_s),
           ("fast_exits", engine.fast_exits_once, cfg.exits.fast_price_interval_s),
           ("regime", engine.update_regime_once, cfg.regime.update_interval_s),
           ("equity", engine.record_equity_once, 60.0), ("outcomes", engine.update_outcomes_once, 60.0),
           ("pool_tapes", engine.refresh_pool_tapes_once, cfg.crowd.loop_interval_s),
           ("migration_curves", engine.record_migration_curves_once, 20.0),
           ("boost", engine.boost_once, cfg.strategies.boost.scan_interval_s),
           ("boost_shadow", engine.boost_shadow_once, 60.0), ("boost_mode", engine.boost_mode_once, 10.0),
           ("boost_watch", engine.boost_watch_once, 3600.0), ("program_watch", engine.program_watch_once, 3600.0)]
    if cfg.strategies.boost.record_trigger_context:
        out.append(("boost_record", engine.boost_record_once, 30.0))
    if engine.buyback_watch is not None:
        out.append(("buyback_watch", engine.buyback_watch_once, 60.0))
    if engine.insider_alarm is not None:
        out.append(("insider_alarm", engine.insider_alarm_once, engine._insider_poll_s()))
    if getattr(engine, "crowd_watch", None) is not None:
        out.append(("crowd_watch", engine.crowd_watch_once, 300.0))
    return out


def tagged(name: str, fn):
    """`fn` with its requests counted under `name` (and the tasks it starts, which copy the context)."""
    @functools.wraps(fn)
    async def run(*a, **kw):
        token = FEATURE.set(name)
        try:
            return await fn(*a, **kw)
        finally:
            FEATURE.reset(token)
    return run


def attribute(engine, meter: UsageMeter) -> tuple[Counter, list]:
    """Count each request by feature too: (feature, client, method) -> n. Returns the counter and undo steps."""
    import memebot.engine as engine_mod

    by_feature: Counter = Counter()
    count = meter.request

    def request(client, method, path, body=None, url=""):
        count(client, method, path, body, url)
        by_feature[(FEATURE.get(), client, label(method, path, body))] += 1
    meter.request = request
    for name in ENGINE_STEPS:
        setattr(engine, name, tagged(name, getattr(engine, name)))
    for name in SHADOW_STEPS:
        setattr(engine.shadow, name, tagged("shadow." + name, getattr(engine.shadow, name)))
    undo = [(engine_mod, "followups_once", engine_mod.followups_once)]
    engine_mod.followups_once = tagged("followups", engine_mod.followups_once)
    return by_feature, undo


def patch_clocks(clock: SimClock, sim: SimSleep) -> list:
    """The modules that read the wall clock or sleep in real seconds, on simulated time. Returns undo steps."""
    import time as _time

    import memebot.analysis.entities as entities
    import memebot.data.curve_feed as curve_feed
    import memebot.data.provider as provider
    import memebot.data.pumpfun as pumpfun
    import memebot.engine as engine_mod
    import memebot.strategy.boost as boost

    fake_time = types.SimpleNamespace(**{k: getattr(_time, k) for k in dir(_time) if not k.startswith("__")})
    fake_time.time = clock.now
    fake_asyncio = types.SimpleNamespace(**{k: getattr(asyncio, k) for k in dir(asyncio) if not k.startswith("__")})
    fake_asyncio.sleep = sim.sleep
    undo = []
    # the feed's lookup loop runs every 10 simulated seconds here, not every second: a lookup for a coin at 45% is
    # still done long before 60%, and a 3-day run otherwise spends its time pruning
    for mod, name, value in ((provider, "time", fake_time), (pumpfun, "time", fake_time),
                             (entities, "time", fake_time), (boost, "time", fake_time),
                             (engine_mod, "asyncio", fake_asyncio), (curve_feed, "asyncio", fake_asyncio),
                             (curve_feed, "RESOLVE_EVERY_S", 10.0)):
        undo.append((mod, name, getattr(mod, name)))
        setattr(mod, name, value)
    return undo


async def run_sim(days: float = 3.0, triggers: float = 70.0, grads: float = 600.0, board_floor: float = 0.40,
                  seed: int = 7, public: bool = False, cfg: Config | None = None, rows: list[dict] | None = None,
                  meter: UsageMeter | None = None, tight: bool = False, chain: bool = False,
                  ws_kbps: float | None = None, gaps: dict | None = None) -> dict:
    """Count every request of `days` simulated days (`tight`: as if over the month's RPC budget from the start, the
    throttles on; `chain`: pump.fun blocked, the scanner on the curve feed, the websocket's stream at `ws_kbps`).
    Returns {"hours", "counts": Counter((client, method) -> n), "billed", "credits", "by_feature", ...}."""
    import memebot.data.chain_tape as chain_tape_mod
    import memebot.data.curve_feed as curve_feed_mod
    from memebot.data.pumpportal import PumpMigration
    from memebot.portfolio.store import Store
    from memebot.utils import usage

    rng = random.Random(seed)
    clock = SimClock(start=START)
    cfg = cfg or Config()
    cfg.api.rpc_url = "https://api.mainnet-beta.solana.com" if public else RPC_URL
    cfg.paper.seed = seed
    if chain:   # the home PC since Oct 30 (ideas.md): the board blocked, coins from the feed, results from Gecko
        cfg.strategies.boost.scan_source = "chain"
        cfg.strategies.boost.shadow_data_source = "fallback"
    world = World(rng, START, days, triggers, grads, rows or load_rows(), board_floor)
    if chain:
        world.blocked = True
        world.make_writes(rng, gaps)
    meter = meter or UsageMeter(clock=clock.now)
    meter.configure(cfg.api.rpc_url, cfg.api.rpc_monthly_credits, cfg.api.rpc_cycle_day, cfg.api.rpc_throttle)
    meter.tight = tight
    saved_meter = usage.METER
    import memebot.utils.http as http_mod
    http_mod.METER = meter
    usage.METER = meter
    saved_feed_meter, saved_tape_meter = curve_feed_mod.METER, chain_tape_mod.METER
    curve_feed_mod.METER = chain_tape_mod.METER = meter
    sim = SimSleep(clock)
    undo = patch_clocks(clock, sim)
    store = Store(":memory:")
    feed_task = None
    try:
        engine, clients = build(cfg, world, clock, meter, store, sim)
        by_feature, more = attribute(engine, meter)
        undo += more
        engine.restore_state()
        if engine.feed is not None:
            feed_task = asyncio.get_running_loop().create_task(engine.feed.run())
        sched = [(START + 0.001 * i, i, name, fn, every) for i, (name, fn, every) in enumerate(loops(engine, cfg))]
        heapq.heapify(sched)
        running: dict[str, asyncio.Task] = {}
        ran: Counter = Counter()
        migr = list(world.migrations)
        end = START + days * 86400
        mi = 0
        while sched and sched[0][0] < end:
            nxt = min(sched[0][0], sim.due() or math.inf, migr[mi][0] if mi < len(migr) else math.inf)
            if nxt > clock.now():
                clock.advance(nxt - clock.now())
            sim.wake(clock.now())
            while mi < len(migr) and migr[mi][0] <= clock.now():
                ts, mint, pool = migr[mi]
                mi += 1
                await engine.on_pump_event(PumpMigration(mint, pool, f"sig{mi}", ts))
            while sched and sched[0][0] <= clock.now():
                due, i, name, fn, every = heapq.heappop(sched)
                prev = running.get(name)
                if prev is None or prev.done():   # a loop waits for its last pass, as engine._loop does
                    ctx = contextvars.copy_context()
                    ctx.run(FEATURE.set, name)
                    running[name] = asyncio.get_running_loop().create_task(fn(), context=ctx)
                    ran[name] += 1
                heapq.heappush(sched, (due + every, i, name, fn, every))
            for _ in range(30):   # let the passes and the tasks they spawned run until they wait on the clock
                await asyncio.sleep(0)
        if feed_task is not None:
            engine.feed.stop()
            feed_task.cancel()
            await asyncio.gather(feed_task, return_exceptions=True)
        for task in list(running.values()) + list(engine._bg_tasks):
            task.cancel()
        await asyncio.gather(*running.values(), *engine._bg_tasks, return_exceptions=True)
        for c in clients:
            await c.client.aclose()
        sim_ws_bytes = sum(meter.ws_bytes.values())
        if chain:
            # the websocket carries the whole program's curves, not only this market's: the measured stream stands in
            # for the sim's few coins (research/rpc_cut_ws_probe.py; Helius: 2 credits per 0.1 MB)
            kbps = ws_kbps if ws_kbps is not None else probe_kbps()
            meter.ws_bytes.clear()
            meter.ws_bytes["curve_feed"] = int(kbps * 1024 * days * 86400)
        counts = Counter(meter.counts)
        billed = Counter(meter.billed)
        closed = [p for p in engine.store.closed_positions()]
        served = dict(getattr(engine.pool_prices, "served", {}) or {})
        feed_stats = engine.feed.stats.__dict__ if engine.feed is not None else {}
        return {"hours": days * 24, "counts": counts, "billed": billed, "credits": meter.credits, "loops": ran,
                "by_feature": by_feature, "ws_bytes": dict(meter.ws_bytes), "sim_ws_bytes": sim_ws_bytes,
                "served": served, "feed": feed_stats,
                "triggers": len(engine.shadow.trades), "closed": len(closed), "world": world,
                "peak_rps": meter.peak_rps}
    finally:
        for mod, name, value in undo:
            setattr(mod, name, value)
        http_mod.METER = saved_meter
        usage.METER = saved_meter
        curve_feed_mod.METER, chain_tape_mod.METER = saved_feed_meter, saved_tape_meter
        store.close()


def probe_kbps() -> float:
    """The websocket's measured rate (research/rpc_cut_ws_probe.json), or the Oct 26 note's 4 KB/s."""
    try:
        return float(json.loads(PROBE_PATH.read_text())["kb_per_s"])
    except (OSError, ValueError, KeyError):
        return 4.0


def table(res: dict) -> str:
    h = res["hours"]
    lines = [f"{'client':<22} {'method':<44} {'/hour':>8} {'/month':>11} {'credits/mo':>11}"]
    for (client, method), n in sorted(res["counts"].items(), key=lambda kv: -kv[1]):
        cr = res["billed"].get((client, method), 0.0)
        lines.append(f"{client:<22} {method[:44]:<44} {n / h:>8.1f} {n / h * MONTH_H:>11,.0f} "
                     f"{cr / h * MONTH_H:>11,.0f}")
    total = sum(res["billed"].values())
    ws = sum(res.get("ws_bytes", {}).values()) / 100_000 * 2.0
    if ws:
        lines.append(f"{'websocket':<22} {'curve feed (measured stream)':<44} {'':>8} {'':>11} "
                     f"{ws / h * MONTH_H:>11,.0f}")
    lines.append(f"RPC credits a 30-day month: {(total + ws) / h * MONTH_H:,.0f} (Helius free: 1,000,000); triggers "
                 f"{res['triggers']}, positions closed {res['closed']}, peak {res['peak_rps']} billed requests in a "
                 f"simulated second")
    if res.get("served"):
        lines.append(f"curve prices served: {res['served']}; feed: {res.get('feed')}")
    return "\n".join(lines)


def feature_table(res: dict, billed_only: bool = True) -> str:
    """Requests a 30-day month by feature (the loop, or the step inside it), RPC credits first."""
    h, rows = res["hours"], Counter()
    for (feat, client, method), n in res["by_feature"].items():
        rpc = client.startswith("rpc")
        if billed_only and not rpc:
            continue
        rows[(feat, client if not rpc else "rpc", method)] += n
    lines = [f"{'feature':<30} {'client':<20} {'method':<34} {'/hour':>7} {'/month':>10}"]
    for (feat, client, method), n in sorted(rows.items(), key=lambda kv: -kv[1]):
        lines.append(f"{feat:<30} {client:<20} {method[:34]:<34} {n / h:>7.1f} {n / h * MONTH_H:>10,.0f}")
    return "\n".join(lines)


def by_client(res: dict) -> dict[str, float]:
    """RPC credits a 30-day month per client (the RPC's clients: rpc, rpc:holders, rpc:insider, rpc:buyback ...)."""
    out: Counter = Counter()
    for (client, method), cr in res["billed"].items():
        out[client] += cr / res["hours"] * MONTH_H
    return dict(out)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--days", type=float, default=3.0)
    ap.add_argument("--triggers", type=float, default=70.0, help="BOOST triggers a day")
    ap.add_argument("--grads", type=float, default=600.0, help="graduations a day (all of pump.fun)")
    ap.add_argument("--board-floor", type=float, default=0.40, help="the board's last row, x graduation market cap")
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--public", action="store_true", help="the public RPC (no holder, insider or credit counts)")
    ap.add_argument("--tight", action="store_true", help="over the RPC budget from the start: the throttles on")
    ap.add_argument("--chain", action="store_true", help="pump.fun blocked, coins found on-chain (the PC since Oct 30)")
    ap.add_argument("--ws-kbps", type=float, default=None, help="the curve feed's stream (default: the probe's)")
    ap.add_argument("--set", action="append", default=[], metavar="KEY=VALUE",
                    help="a setting, as `memebot set` takes it (e.g. strategies.boost.insider_alarm_watch=false)")
    ap.add_argument("--json", help="also write the counts here")
    a = ap.parse_args()
    import logging
    logging.basicConfig(level=logging.ERROR)
    cfg = Config()
    for item in a.set:
        key, _, value = item.partition("=")
        *path, last = key.split(".")
        node = cfg
        for part in path:
            node = node[part] if isinstance(node, dict) else getattr(node, part)
        if isinstance(node, dict):   # exit_overrides.boost.<exit setting>
            node[last] = yaml.safe_load(value)
        else:
            setattr(node, last, yaml.safe_load(value))
    res = asyncio.run(run_sim(a.days, a.triggers, a.grads, a.board_floor, a.seed, a.public, cfg=cfg, tight=a.tight,
                              chain=a.chain, ws_kbps=a.ws_kbps))
    print(table(res))
    print("credits a month by RPC client:", {k: round(v) for k, v in sorted(by_client(res).items(),
                                                                                key=lambda kv: -kv[1])})
    print("loop passes:", dict(res["loops"]))
    print()
    print(feature_table(res))
    print()
    print(feature_table(res, billed_only=False))
    if a.json:
        Path(a.json).write_text(json.dumps({"hours": res["hours"], "credits": res["credits"],
                                            "counts": {f"{c} {m}": n for (c, m), n in res["counts"].items()},
                                            "billed": {f"{c} {m}": v for (c, m), v in res["billed"].items()}},
                                           indent=1))


if __name__ == "__main__":
    main()
