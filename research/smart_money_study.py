"""Is there persistent skill among pump.fun wallets, and does following them pay after delay and costs? (Nov 6)

A walk-forward test across time (Ideas #70 split tokens inside one short period; this one ranks wallets on
September and measures them on October 1-14). Public RPC only (api.mainnet-beta.solana.com, one call at a time,
0.5 s apart at least and ~1 s per method: under 2 a second), read-only; no pump.fun API, no journal, no keys.
Results and the write-up: research/SMART_MONEY_NOV06.md.

PRE-REGISTERED (written Nov 6 2026, before any October wallet or coin was downloaded; `freeze` writes the ranking
to ranking.json and `test` refuses to run without it):

Blinding. Nothing at or after 2026-10-17 00:00 UTC is read for anything that computes returns: every history
query is bounded by an anchor signature from before the window's end, and any transaction or signature stamped at
or after the cutoff stops the run. Test buys are Oct 1 00:00 - Oct 15 00:00 and every outcome is read within 25 h
of the buy, so the last price read is before Oct 16 01:00. The BOOST check uses F (research/shadow_oct16.csv,
already read) and the chain before Oct 15.

Candidates. G ("general"): at 40 random times in September (seed 6), the pump.fun program's 1,000 signatures just
before; 10 of the successful ones at random per time, decoded (pump.fun's TradeEvent); every signer that made a
curve BUY of 0.02 SOL or more on a SOL-quoted curve. C ("climb", the wallets that trade where BOOST buys): 14 of
F's 123 September rule buys (Sept 25-30, already read) at random; on each, 6 random successful curve trades from
180 s before the rule's buy to 60 s after (F's early buy times are rounded to the minute); every signer that made
such a buy at 80%+ of the graduation price. Profiled in a seeded random order: up to 30 C and 40 G wallets.
"SOL-quoted curve" means pump.fun's standard curve (virtual reserves keeping k = 30 x 1.073e9): Mayhem coins, other
quote tokens and other curve settings (about half of September's curve trades) are left out, and a buy counts only
when its TradeEvent user signed.

Amended Nov 6, before any October data was downloaded (only September had been read, by a one-wallet trial): the C
candidates come from F's September climbs instead of the random sample (a 400-trade trial would hold ~10), the
floor is 0.02 SOL instead of 0.05 (most bot-sized buys are under 0.05), and 30 C + 40 G wallets instead of 40 + 60
(the public RPC allows ~1 transaction a second here, shared with other sessions).

Amended Nov 7 ~00:15 UTC, again before any October data was downloaded: after 26 September wallets only 7 had 4+
positions (the 3 random moments often fell where a wallet was idle), so every wallet-window is topped up to 6
positions from the wallet's newest 2,000 signatures in the window (up to 24 more reads, a separate seeded shuffle).
Both windows the same way. A very busy bot's top-up comes from the window's last days.

Fixed in the mechanics only (no rule changed): a leader that sold 99.9%+ was dropped for want of a 24 h price for its
dust (fixed Nov 6 ~23:53, before October; September redone from the cache); the positions file is written whole and
renamed; a node's "data allowance used" answer is waited out; the persistence bootstrap walks wallets in a fixed order
(it used a set, whose order changes between runs).

Positions (both windows, the same way). For a wallet and window: 3 random times in the window; at each, the
wallet's 150 signatures just before; up to 12 of those (in the window, successful) read at random until 2 first
buys are found (a curve buy of 0.02 SOL+ by the wallet into a token account it didn't hold before, a mint not yet
used for this wallet). Per position, from the wallet's token account history up to 25 h after the buy:
  leader result = (SOL from its sales + unsold tokens at the price 24-25 h later) / SOL it paid x (1 - 3%) - 1
  follower result at delay d = price when its sale lands / price when its buy lands x (1 - 3%) - 1, buying
    d s after the leader's buy (the curve's state after the last trade in the slots up to then) and selling
    everything d s after the leader's FIRST sale (curve or PumpSwap); no sale within 24 h: the 24-25 h price.
    The follower skips a buy when the leader sold first or the curve completed first. d = 2 s and 5 s.
  3% a round trip for everyone (research/COSTS.md; 4.7% reported as a sensitivity).
A wallet is SCORED with 4+ formation positions; in the test it counts with 3+ positions.

Ranking (frozen on September only). R1 "copyable skill": mean follower result at 2 s (wallets with 3+ copied
positions). R2 "smart-money label": mean leader result. Skilled = the top fifth by each.

The decisive copy test. The top fifth by R1, their October positions: the follower's mean result at 2 s, with a
90% interval resampling wallets (2,000 draws). COPY PAYS only if that interval is above 0 AND the 5 s mean is
above 0; otherwise NO. Reported beside it: the same for the top fifth by R2, the bottom fifth, all wallets, and
each stratum.

Persistence. Spearman correlation across scored wallets between September and October for R2 (leader) and R1
(follower at 2 s), with a 90% interval resampling wallets. Persistence is SHOWN when the interval is above 0.

The BOOST filter (F, exploratory: F was already read, so a pass is only a lead to register forward). K = the
skilled wallets of R1 and R2 together. For F's daytime rule buys (Oct 2-14, as research/tail_study.py loads them;
outcome: the fixed 300 s sale at audited costs; jackpot: +100% or more), is any K wallet's curve buy among the
coin's trades in the 300 s before the rule's buy? LEAD only if 30+ buys have one, their jackpot rate is higher
(one-sided Fisher p < 0.05) and their mean result is higher; otherwise NO LEAD.

  python research/smart_money_study.py --data DIR calibrate
  python research/smart_money_study.py --data DIR candidates
  python research/smart_money_study.py --data DIR formation
  python research/smart_money_study.py --data DIR freeze
  python research/smart_money_study.py --data DIR test
  python research/smart_money_study.py --data DIR boost
  python research/smart_money_study.py --data DIR analyze
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import random
import sqlite3
import statistics as st
import struct
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "research"))

import base58  # noqa: E402
from margin_study import BUY_EVENT, SELL_EVENT, event_payloads  # noqa: E402

from memebot.constants import PUMP_CURVE_K, PUMP_PROGRAM  # noqa: E402
from memebot.data.pool_price import bonding_curve_address, canonical_pool  # noqa: E402
from memebot.strategy.boost import GRAD_PRICE_SOL  # noqa: E402


def _ts(day: str) -> int:
    return int(datetime.fromisoformat(day).replace(tzinfo=timezone.utc).timestamp())


CUTOFF = _ts("2026-10-17")                    # nothing at or after this is ever read
FORM = (_ts("2026-09-01"), _ts("2026-10-01"))
TEST = (_ts("2026-10-01"), _ts("2026-10-15"))
F_DAYS = (_ts("2026-10-02"), _ts("2026-10-15"))
EXPORT = ROOT / "research/shadow_oct16.csv"
SEED = 6
RT, RT_HIGH = 0.03, 0.047
DELAYS = (2, 5)
MIN_SOL = 0.02
N_TIMES, PER_TIME = 40, 10
C_COINS, PER_COIN = 14, 6
MAX_C, MAX_G = 30, 40
METHOD_GAP = {"getTransaction": 1.05, "getSignaturesForAddress": 1.05, "getBlock": 1.7}   # the node's 10 / 6 per 10 s
ANCHORS, PER_ANCHOR, TRIES, WALLET_SIGS = 3, 2, 12, 150
TOPUP_TRIES = 24
HORIZON = 86400
MIN_FORM, MIN_TEST, MIN_COPIED = 4, 3, 3
CLIMB_FRAC = 0.80
LOOK_BACK_S = 300
TRADE_EVENT = hashlib.sha256(b"event:TradeEvent").digest()[:8]


class Blinded(RuntimeError):
    pass


class Rpc:
    """One call at a time, `gap` s apart (under 2 a second). The public node's per-method quotas are shared with
    other users of this address and differ between its backends, so a 429 is retried after 2 s, not 10."""

    def __init__(self, url: str = "https://api.mainnet-beta.solana.com", gap: float = 0.5) -> None:
        import httpx

        self.http = httpx.Client(timeout=40.0)
        self.url, self.gap, self.last, self.calls, self.limited, self.capped = url, gap, 0.0, 0, 0, 0

    def call(self, method: str, params: list):
        for attempt in range(12):
            wait = self.last + self.gap - time.time()
            if wait > 0:
                time.sleep(wait)
            self.last = time.time()
            self.calls += 1
            try:
                r = self.http.post(self.url, json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params})
            except Exception as exc:
                print(f"   ({method}: {exc}; retrying)", flush=True)
                time.sleep(2.0 * (attempt + 1))
                continue
            if r.status_code == 429 or r.status_code >= 500:
                self.limited += 1
                time.sleep(2.0 + attempt)
                continue
            d = r.json() if r.status_code != 413 else {"error": {"code": 413}}
            if "error" in d:
                if d["error"].get("code") in (-32005, 429):
                    self.limited += 1
                    time.sleep(2.0 + attempt)
                    continue
                if d["error"].get("code") == 413:        # the node's data allowance (shared address): wait it out
                    self.capped += 1
                    print(f"   ({method}: data allowance used; waiting 120 s)", flush=True)
                    time.sleep(120.0)
                    continue
                raise RuntimeError(f"{method}: {d['error']}")
            return d.get("result")
        raise RuntimeError(f"{method}: gave up")


# --------------------------------------------------------------------------------------------- RPC with a cache

class Chain:
    """Cached, paced public-RPC reads. Every signature and transaction is checked against the cutoff."""

    def __init__(self, data: Path) -> None:
        data.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(data / "cache.db")
        self.db.execute("CREATE TABLE IF NOT EXISTS c (k TEXT PRIMARY KEY, v TEXT)")
        self.rpc = Rpc(gap=0.5)
        self.last: dict[str, float] = {}
        self.calib = json.loads((data / "calib.json").read_text()) if (data / "calib.json").exists() else None

    def _cached(self, key: str, fn):
        row = self.db.execute("SELECT v FROM c WHERE k = ?", (key,)).fetchone()
        if row:
            return json.loads(row[0])
        val = fn()
        self.db.execute("INSERT OR REPLACE INTO c VALUES (?, ?)", (key, json.dumps(val)))
        self.db.commit()
        return val

    def call(self, method: str, params: list):
        wait = self.last.get(method, 0.0) + METHOD_GAP.get(method, 0.0) - time.time()
        if wait > 0:
            time.sleep(wait)
        self.last[method] = time.time()
        try:
            return self.rpc.call(method, params)
        except RuntimeError as exc:
            msg = str(exc)
            if any(c in msg for c in ("-32007", "-32009", "-32004", "skipped", "not available")):
                return None
            raise

    def block_time(self, slot: int) -> int | None:
        return self._cached(f"bt:{slot}", lambda: self.call("getBlockTime", [slot]))

    def slot_at(self, ts: float) -> int:
        pts = self.calib
        seg = next((i for i in range(len(pts) - 1) if ts <= pts[i + 1][1]), len(pts) - 2)
        (s0, t0), (s1, t1) = pts[seg], pts[seg + 1]
        return int(s0 + (ts - t0) * (s1 - s0) / (t1 - t0))

    def tau(self, slot: int) -> float:
        """Seconds per slot near `slot`."""
        pts = self.calib
        for (s0, t0), (s1, t1) in zip(pts, pts[1:]):
            if slot <= s1:
                return (t1 - t0) / (s1 - s0)
        (s0, t0), (s1, t1) = pts[-2], pts[-1]
        return (t1 - t0) / (s1 - s0)

    def anchor_slot(self, slot: int) -> tuple[str, int, int]:
        """(first signature of the first block at or after `slot`, its slot, its time)."""
        def fetch():
            for s in range(slot, slot + 30):
                b = self.call("getBlock", [s, {"encoding": "json", "transactionDetails": "signatures",
                                               "rewards": False, "maxSupportedTransactionVersion": 1}])
                if b and b.get("signatures"):
                    return [b["signatures"][0], s, b.get("blockTime")]
            raise RuntimeError(f"no block near slot {slot}")
        sig, s, t = self._cached(f"anchor:{slot}", fetch)
        if t is None or t >= CUTOFF:
            raise Blinded(f"anchor at slot {s} is at {t}")
        return sig, s, t

    def anchor_time(self, ts: float) -> tuple[str, int, int]:
        if ts >= CUTOFF:
            raise Blinded(f"anchor time {ts}")
        return self.anchor_slot(self.slot_at(ts))

    def sigs(self, addr: str, before: str | None = None, until: str | None = None, limit: int = 1000,
             pages: int = 1, stop_before: float | None = None) -> list[dict]:
        """Signatures newest first: {s: sig, slot, t, i: index in block, err}. `before` is an anchor (or a
        signature from an earlier page); paging stops at `pages` or once it reaches `stop_before`."""
        out: list[dict] = []
        cur = before
        for _ in range(pages):
            if stop_before is not None and out and (out[-1]["t"] or 0) < stop_before:
                break
            opts: dict = {"limit": limit}
            if cur:
                opts["before"] = cur
            if until:
                opts["until"] = until
            key = f"sigs:{addr}:{cur}:{until}:{limit}"
            rows = self._cached(key, lambda o=opts: [
                {"s": r["signature"], "slot": r["slot"], "t": r.get("blockTime"), "i": r.get("transactionIndex"),
                 "err": r.get("err") is not None} for r in (self.call("getSignaturesForAddress", [addr, o]) or [])])
            for r in rows:
                if r["t"] is not None and r["t"] >= CUTOFF:
                    raise Blinded(f"signature after the cutoff on {addr}")
            out += rows
            if len(rows) < limit:
                break
            cur = rows[-1]["s"]
        return out

    def tx(self, sig: str) -> dict | None:
        def fetch():
            t = self.call("getTransaction", [sig, {"encoding": "json", "maxSupportedTransactionVersion": 1,
                                                   "commitment": "confirmed"}])
            return tx_facts(t) if t else None
        f = self._cached(f"tx:{sig}", fetch)
        if f and f["t"] is not None and f["t"] >= CUTOFF:
            raise Blinded(f"transaction after the cutoff: {sig}")
        return f


def b58(raw: bytes) -> str:
    return base58.b58encode(raw).decode()


def decode_curve(raw: bytes) -> dict:
    """pump.fun TradeEvent: mint, SOL, tokens, side, user, then the curve's virtual and real reserves after it."""
    u = lambda off: struct.unpack_from("<Q", raw, off)[0]  # noqa: E731
    vsol, vtok = u(97) / 1e9, u(105) / 1e6
    return {"mint": b58(raw[8:40]), "sol": u(40) / 1e9, "tok": u(48) / 1e6, "buy": raw[56] == 1,
            "user": b58(raw[57:89]), "vsol": vsol, "vtok": vtok, "real_tok": u(121) / 1e6,
            "px": vsol / vtok if vtok else None}


def decode_amm(raw: bytes) -> dict:
    """PumpSwap BuyEvent / SellEvent: base and quote amounts, the pool and the user (the trade's own price)."""
    u = lambda off: struct.unpack_from("<Q", raw, off)[0]  # noqa: E731
    base, quote = u(16) / 1e6, u(64) / 1e9
    return {"buy": raw[:8] == BUY_EVENT, "tok": base, "sol": quote, "pool": b58(raw[120:152]),
            "user": b58(raw[152:184]), "px": quote / base if base else None}


def tx_facts(tx: dict) -> dict:
    meta = tx.get("meta") or {}
    msg = tx["transaction"]["message"]
    keys = [k if isinstance(k, str) else k["pubkey"] for k in msg["accountKeys"]]
    la = meta.get("loadedAddresses") or {}
    keys += la.get("writable", []) + la.get("readonly", [])
    nsig = (msg.get("header") or {}).get("numRequiredSignatures", 1)
    tb: dict[int, list] = {}
    for which, col in (("preTokenBalances", 3), ("postTokenBalances", 4)):
        for b in meta.get(which) or []:
            i = b["accountIndex"]
            row = tb.setdefault(i, [keys[i], b["mint"], b.get("owner"), None, None])
            amt = b["uiTokenAmount"]
            row[col] = int(amt["amount"]) / 10 ** amt["decimals"]
    curve, amm, seen = [], [], set()
    for raw in event_payloads(tx):
        if raw in seen:
            continue
        seen.add(raw)
        if raw[:8] == TRADE_EVENT and len(raw) >= 129:
            curve.append(decode_curve(raw))
        elif raw[:8] in (BUY_EVENT, SELL_EVENT) and len(raw) >= 184:
            amm.append(decode_amm(raw))
    return {"slot": tx["slot"], "t": tx.get("blockTime"), "err": meta.get("err") is not None,
            "signers": keys[:nsig], "keys": keys, "tb": list(tb.values()), "curve": curve, "amm": amm}


def sol_curve(e: dict) -> bool:
    """pump.fun's standard SOL curve (the kind BOOST trades): its virtual reserves keep the product k. Mayhem coins,
    other quote tokens and other curve settings (all seen in September) are left out."""
    return abs(e["vsol"] * e["vtok"] / PUMP_CURVE_K - 1) < 0.02


# ---------------------------------------------------------------------------------------------------- steps

def calibrate(ch: Chain, data: Path) -> None:
    pts = []
    for s in range(440_000_000, 460_000_001, 1_000_000):
        for k in range(20):
            t = ch.block_time(s + k)
            if t:
                pts.append([s + k, t])
                break
    pts.sort()
    (data / "calib.json").write_text(json.dumps(pts))
    for s, t in pts:
        print(s, datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%d %H:%M:%S"))
    ch.calib = pts
    if pts[-1][1] < TEST[1] + 2 * HORIZON:
        print("calibration ends early; extrapolating")


def f_september_buys() -> list[dict]:
    """F's rule buys of Sept 25-30 (already read): the September climbs the C candidates come from."""
    out = []
    with EXPORT.open(encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            if r["time_utc"] < "2026-10-01" and r.get("bought_by_rule") == "True":
                bt = r.get("buy_time_utc") or r["time_utc"]
                ts = datetime.strptime(bt, "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc).timestamp()
                out.append({"mint": r["mint"], "ts": ts})
    return sorted(out, key=lambda b: (b["ts"], b["mint"]))


def candidates(ch: Chain, data: Path) -> None:
    rng = random.Random(SEED)
    found: dict[str, dict] = {}

    def add(e: dict, f: dict, climb: bool) -> None:
        if e["buy"] and e["user"] in f["signers"] and e["sol"] >= MIN_SOL and sol_curve(e):
            if climb and (e["px"] or 0) / GRAD_PRICE_SOL < CLIMB_FRAC:
                return
            c = found.setdefault(e["user"], {"wallet": e["user"], "seen": 0, "climb": False})
            c["seen"] += 1
            c["climb"] |= climb
    for n in range(N_TIMES):
        t = rng.uniform(FORM[0] + 600, FORM[1])
        a, _, _ = ch.anchor_time(t)
        ok = [s for s in ch.sigs(PUMP_PROGRAM, before=a, limit=1000) if not s["err"]]
        for s in rng.sample(ok, min(PER_TIME, len(ok))):
            f = ch.tx(s["s"])
            if f and not f["err"]:
                for e in f["curve"]:
                    add(e, f, False)
        print(f"time {n + 1}/{N_TIMES}: {len(found)} candidates, {ch.rpc.calls} calls, {ch.rpc.limited} limited",
              flush=True)
    for n, b in enumerate(rng.sample(f_september_buys(), C_COINS)):
        a, _, _ = ch.anchor_time(b["ts"] + 61)
        curve = bonding_curve_address(b["mint"])
        ok = [s for s in ch.sigs(curve, before=a, limit=400) if not s["err"] and s["t"] and s["t"] >= b["ts"] - 180]
        for s in rng.sample(ok, min(PER_COIN, len(ok))):
            f = ch.tx(s["s"])
            if f and not f["err"]:
                for e in f["curve"]:
                    if e["mint"] == b["mint"]:
                        add(e, f, True)
        print(f"climb {n + 1}/{C_COINS}: {sum(c['climb'] for c in found.values())} climb candidates, "
              f"{ch.rpc.calls} calls, {ch.rpc.limited} limited", flush=True)
    rows = sorted(found.values(), key=lambda c: c["wallet"])
    random.Random(SEED + 1).shuffle(rows)
    cs = [c for c in rows if c["climb"]][:MAX_C]
    gs = [c for c in rows if not c["climb"]][:MAX_G]
    (data / "candidates.json").write_text(json.dumps({"all": len(rows), "C": cs, "G": gs}, indent=1))
    print(f"{len(rows)} candidates: {sum(c['climb'] for c in rows)} climb buyers; profiling {len(cs)} C + {len(gs)} G")


def price_curve_at(ch: Chain, mint: str, clist: list[dict], slot_limit: int) -> tuple[float | None, bool, int]:
    """The curve's price after the last trade at or before `slot_limit` among `clist` (oldest first), whether the
    curve had completed by then, and how many of `clist` were at or before the limit."""
    upto = [s for s in clist if s["slot"] <= slot_limit]
    for s in reversed(upto[-4:]):
        f = ch.tx(s["s"])
        ev = [e for e in (f or {}).get("curve", []) if e["mint"] == mint]
        if ev:
            return ev[-1]["px"], ev[-1]["real_tok"] <= 0.0, len(upto)
    return None, False, len(upto)


def price_pool_at(ch: Chain, pool: str, plist: list[dict], slot_limit: int) -> float | None:
    for s in reversed([s for s in plist if s["slot"] <= slot_limit][-4:]):
        f = ch.tx(s["s"])
        ev = [e for e in (f or {}).get("amm", []) if e["pool"] == pool and e["px"]]
        if ev:
            return ev[-1]["px"]
    return None


def price_after(ch: Chain, mint: str, curve: str, anchor24: str) -> tuple[float | None, str]:
    """The coin's price 24-25 h after the buy: the curve's last trade before then, or, if the curve had completed,
    the canonical PumpSwap pool's last trade."""
    last = None
    for s in [s for s in ch.sigs(curve, before=anchor24, limit=10) if not s["err"]]:
        f = ch.tx(s["s"])
        ev = [e for e in (f or {}).get("curve", []) if e["mint"] == mint]
        if ev:
            last = ev[-1]
            break
    if last and last["real_tok"] > 0.0:
        return last["px"], "curve"
    pool = canonical_pool(mint)
    for s in [s for s in ch.sigs(pool, before=anchor24, limit=10) if not s["err"]]:
        f = ch.tx(s["s"])
        ev = [e for e in (f or {}).get("amm", []) if e["pool"] == pool and e["px"]]
        if ev:
            return ev[-1]["px"], "pool"
    return (last["px"], "curve-complete") if last else (None, "none")


def window_after(ch: Chain, addr: str, sig: str, slot: int, bound: dict | None = None, span: int = 40) -> list[dict]:
    """`addr`'s successful transactions from `sig` to at least ~40 slots (~10 s) later, oldest first. A later
    signature of the leader's own (`bound`, within 600 slots) closes the window when it can; else an anchor block."""
    rows = None
    if bound and slot + span <= bound["slot"] <= slot + 600:
        rows = ch.sigs(addr, before=bound["s"], until=sig, limit=1000)
        rows = rows if len(rows) < 1000 else None
    if rows is None:
        a, _, _ = ch.anchor_slot(slot + span)
        rows = ch.sigs(addr, before=a, until=sig, limit=1000)
    return sorted((s for s in rows if not s["err"]), key=lambda s: (s["slot"], s["i"] or 0))


def build_position(ch: Chain, w: str, sig: str, f: dict, ev: dict) -> tuple[dict | None, str]:
    mint = ev["mint"]
    curve = bonding_curve_address(mint)
    if curve not in f["keys"]:
        return None, "curve not in the transaction"
    ata = next((r[0] for r in f["tb"] if r[1] == mint and r[2] == w), None)
    if ata is None:
        return None, "no token account"
    if next((r[3] for r in f["tb"] if r[0] == ata), None):
        return None, "not a first buy"
    t_b, s_b = f["t"], f["slot"]
    a24, _, _ = ch.anchor_time(math.ceil((t_b + HORIZON) / 3600) * 3600)
    # the leader's trades in this coin: its token account's history up to 24-25 h later
    sol_in, tok_in, sol_out, tok_out = ev["sol"], ev["tok"], 0.0, 0.0
    first_sell = None
    hist = sorted((s for s in ch.sigs(ata, before=a24, until=sig, limit=100) if not s["err"]),
                  key=lambda s: (s["slot"], s["i"] or 0))
    for s in hist[:12]:
        g = ch.tx(s["s"])
        if not g:
            continue
        for e in [x for x in g["curve"] if x["user"] == w and x["mint"] == mint] + \
                 [x for x in g["amm"] if x["user"] == w]:
            if e["buy"]:
                sol_in, tok_in = sol_in + e["sol"], tok_in + e["tok"]
            else:
                sol_out, tok_out = sol_out + e["sol"], tok_out + e["tok"]
                if first_sell is None:
                    kind = "curve" if "mint" in e else "pool"
                    first_sell = {"s": s["s"], "slot": g["slot"], "t": g["t"], "kind": kind, "px": e["px"],
                                  "pool": e.get("pool")}
    need_24 = first_sell is None or tok_out < tok_in * 0.999
    p24, p24_src = price_after(ch, mint, curve, a24) if need_24 else (None, "not needed")
    if tok_out > tok_in > 0:
        sol_out, tok_out = sol_out * tok_in / tok_out, tok_in
    left = max(0.0, tok_in - tok_out) if need_24 else 0.0      # under 0.1% left: dust, counted as sold
    if left > 0 and p24 is None:
        return None, "no price 24 h later"
    value = sol_out + left * (p24 or 0.0)
    pos = {"wallet": w, "mint": mint, "sig": sig, "t": t_b, "slot": s_b, "frac": ev["px"] / GRAD_PRICE_SOL,
           "sol": ev["sol"], "sol_in": sol_in, "value": value, "leader": value / sol_in * (1 - RT) - 1,
           "leader_gross": value / sol_in - 1, "sold": first_sell is not None,
           "hold_s": (first_sell["t"] - t_b) if first_sell else None, "exit_kind": first_sell["kind"] if first_sell
           else "24h", "p24_src": p24_src, "follow": {}}
    tau = ch.tau(s_b)
    elist = xlist = None
    nxt = None
    if first_sell:
        later = [s for s in hist if s["slot"] > first_sell["slot"]]
        nxt = {"s": later[0]["s"], "slot": later[0]["slot"]} if later else None
    for d in DELAYS:
        k = math.ceil(d / tau)
        s_e = s_b + k
        if first_sell and first_sell["slot"] <= s_e:
            pos["follow"][str(d)] = {"skip": "leader sold first"}
            continue
        if ev["real_tok"] <= 0.0:
            pos["follow"][str(d)] = {"skip": "curve completed first"}
            continue
        if elist is None:
            elist = window_after(ch, curve, sig, s_b, first_sell)
        p_e, done, _ = price_curve_at(ch, mint, elist, s_e)
        if done:
            pos["follow"][str(d)] = {"skip": "curve completed first"}
            continue
        p_e = p_e or ev["px"]
        if first_sell is None:
            p_x = p24
        elif first_sell["kind"] == "curve":
            if xlist is None:
                xlist = window_after(ch, curve, first_sell["s"], first_sell["slot"], nxt)
            p_x = price_curve_at(ch, mint, xlist, first_sell["slot"] + k)[0] or first_sell["px"]
        else:
            pool = first_sell["pool"]
            if xlist is None:
                xlist = window_after(ch, pool, first_sell["s"], first_sell["slot"], nxt)
            p_x = price_pool_at(ch, pool, xlist, first_sell["slot"] + k) or first_sell["px"]
        if not p_x or not p_e:
            pos["follow"][str(d)] = {"skip": "no price"}
            continue
        pos["follow"][str(d)] = {"entry_px": p_e, "exit_px": p_x, "entry_vs_leader": p_e / ev["px"] - 1,
                                 "net": p_x / p_e * (1 - RT) - 1, "gross": p_x / p_e - 1}
    return pos, "ok"


def try_sigs(ch: Chain, w: str, lst: list[dict], rec: dict, used: set, want: int, tries: int) -> None:
    """Read signatures of `lst` in order until `want` more positions are found or `tries` are spent."""
    got = 0
    why = rec["why"]
    for s in lst[:tries]:
        if got >= want:
            break
        f = ch.tx(s["s"])
        if not f or f["err"]:
            continue
        ev = next((e for e in f["curve"] if e["buy"] and e["user"] == w and e["sol"] >= MIN_SOL
                   and sol_curve(e) and e["mint"] not in used), None)
        if ev is None:
            why["not a buy"] = why.get("not a buy", 0) + 1
            continue
        used.add(ev["mint"])
        try:
            pos, reason = build_position(ch, w, s["s"], f, ev)
        except RuntimeError as exc:          # an RPC that gave up (Blinded is not caught: it stops the run)
            if isinstance(exc, Blinded):
                raise
            pos, reason = None, "rpc error"
        why[reason] = why.get(reason, 0) + 1
        if pos:
            pos["stratum"] = rec["stratum"]
            rec["positions"].append(pos)
            got += 1


def profile(ch: Chain, data: Path, window: tuple[int, int], name: str, wallets: list[dict]) -> None:
    out = data / f"positions_{name}.jsonl"
    recs = load_positions(data, name)
    for n, c in enumerate(wallets):
        w = c["wallet"]
        if recs.get(w, {}).get("topup"):
            continue
        rec = recs.get(w)
        if rec is None:
            # stage 1: 3 random moments in the window, up to 2 first buys from the 150 signatures before each
            rec = {"wallet": w, "stratum": "C" if c["climb"] else "G", "positions": [], "why": {}}
            rng = random.Random(f"{SEED}:{name}:{w}")
            used: set = set()
            for _ in range(ANCHORS):
                a, _, _ = ch.anchor_time(rng.uniform(window[0] + 43200, window[1]))
                lst = [s for s in ch.sigs(w, before=a, limit=WALLET_SIGS)
                       if not s["err"] and s["t"] and window[0] <= s["t"] < window[1]]
                rng.shuffle(lst)
                try_sigs(ch, w, lst, rec, used, PER_ANCHOR, TRIES)
        # stage 2 (the Nov 7 amendment): top up to 6 from the wallet's newest 2,000 signatures in the window
        rec["stage1"] = len(rec["positions"])
        used = {p["mint"] for p in rec["positions"]}
        if len(rec["positions"]) < ANCHORS * PER_ANCHOR:
            a, _, _ = ch.anchor_time(window[1])
            tried = {p["sig"] for p in rec["positions"]}
            lst = [s for s in ch.sigs(w, before=a, limit=1000, pages=2, stop_before=window[0])
                   if not s["err"] and s["t"] and window[0] <= s["t"] < window[1] and s["s"] not in tried]
            random.Random(f"{SEED}:{name}:{w}:topup").shuffle(lst)
            try_sigs(ch, w, lst, rec, used, ANCHORS * PER_ANCHOR - len(rec["positions"]), TOPUP_TRIES)
        rec["topup"] = True
        recs[w] = rec
        tmp = out.with_suffix(".tmp")                      # written whole, then renamed: a kill can't truncate it
        tmp.write_text("".join(json.dumps(r) + "\n" for r in recs.values()))
        tmp.replace(out)
        print(f"{name} {n + 1}/{len(wallets)} {w[:6]} {rec['stratum']}: {len(rec['positions'])} positions "
              f"({rec['stage1']} at the random moments) {rec['why']}; {ch.rpc.calls} calls, {ch.rpc.limited} limited",
              flush=True)


def load_positions(data: Path, name: str) -> dict[str, dict]:
    p = data / f"positions_{name}.jsonl"
    return {r["wallet"]: r for r in (json.loads(x) for x in p.read_text().splitlines() if x.strip())} if p.exists() \
        else {}


def wallet_scores(rec: dict, rt: float = RT) -> dict:
    ps = rec["positions"]
    def renet(net: float) -> float:
        return (1 + net) / (1 - RT) * (1 - rt) - 1
    lead = [renet(p["leader"]) for p in ps]
    out = {"n": len(ps), "leader": st.mean(lead) if lead else None}
    for d in DELAYS:
        fol = [renet(p["follow"][str(d)]["net"]) for p in ps if "net" in p["follow"].get(str(d), {})]
        out[f"f{d}"] = st.mean(fol) if len(fol) >= MIN_COPIED else None
        out[f"f{d}_n"] = len(fol)
    return out


def freeze(data: Path) -> None:
    form = load_positions(data, "formation")
    scored = {w: wallet_scores(r) | {"stratum": r["stratum"]} for w, r in form.items()
              if len(r["positions"]) >= MIN_FORM}
    r1 = sorted((w for w, s in scored.items() if s["f2"] is not None), key=lambda w: -scored[w]["f2"])
    r2 = sorted(scored, key=lambda w: -scored[w]["leader"])
    top = lambda xs: xs[:max(1, round(len(xs) / 5))]  # noqa: E731
    bottom = lambda xs: xs[-max(1, round(len(xs) / 5)):]  # noqa: E731
    out = {"frozen_utc": time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime()), "scored": scored,
           "R1_top": top(r1), "R1_bottom": bottom(r1), "R2_top": top(r2), "R2_bottom": bottom(r2)}
    (data / "ranking.json").write_text(json.dumps(out, indent=1))
    print(f"{len(form)} profiled, {len(scored)} scored (4+ positions); R1 ranks {len(r1)}, R2 ranks {len(r2)}")
    print(f"R1 top fifth {len(out['R1_top'])}, R2 top fifth {len(out['R2_top'])}, overlap "
          f"{len(set(out['R1_top']) & set(out['R2_top']))}")
    print("ranking.json sha256", hashlib.sha256((data / "ranking.json").read_bytes()).hexdigest()[:16])


# --------------------------------------------------------------------------------------------- the BOOST check

def f_buys() -> list[dict]:
    """F's daytime rule buys on its whole days (research/tail_study.py's population), re-costed to audited costs."""
    from memebot.config import Config
    from memebot.risk.costs import CostModel
    from memebot.strategy.boost import ShadowBook

    cfg = Config()
    book = ShadowBook(cfg.strategies.boost, None, costs=CostModel(cfg.execution))
    real, c0 = book.realistic_costs, book.costs
    days = [f"2026-10-{d:02d}" for d in range(2, 15)]
    out = []
    with EXPORT.open(encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            if r["time_utc"] >= "2026-10-17":
                raise SystemExit("F holds a trigger on or after Oct 17: refusing")
            if r.get("bought_by_rule") != "True" or r.get("closed") != "True":
                continue
            try:
                ret = float(r["ret_pct"])
            except ValueError:
                continue
            bt = r.get("buy_time_utc") or r["time_utc"]
            if bt[:10] not in days or int(bt[11:13]) < 6:
                continue
            grad = r["graduated"] == "True"
            ts = datetime.strptime(bt, "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc).timestamp()
            out.append({"mint": r["mint"], "ts": ts, "ret": real.renet(c0, ret, grad), "grad": grad})
    return sorted(out, key=lambda b: b["ts"])


def boost(ch: Chain, data: Path) -> None:
    rk = json.loads((data / "ranking.json").read_text())
    k = sorted(set(rk["R1_top"]) | set(rk["R2_top"]))
    buys = f_buys()
    print(f"F: {len(buys)} daytime rule buys, {sum(b['ret'] >= 100 for b in buys)} jackpots; K = {len(k)} wallets")
    sig_owner: dict[str, str] = {}
    cover: dict[str, list[int]] = {}
    a_end, _, _ = ch.anchor_time(F_DAYS[1])
    for w in k:
        got = ch.sigs(w, before=a_end, limit=1000, pages=30, stop_before=F_DAYS[0])
        rows = [r for r in got if r["t"] and r["t"] >= F_DAYS[0]]
        for r in rows:
            sig_owner[r["s"]] = w
        full = len(got) < 30_000 or (got[-1]["t"] or 0) < F_DAYS[0]
        cover[w] = [F_DAYS[0] if full else (rows[-1]["t"] if rows else F_DAYS[1]), F_DAYS[1]]
        print(f"  {w[:6]}: {len(rows)} signatures Oct 2-14 ({'complete' if full else 'capped'})", flush=True)
    res = []
    for n, b in enumerate(buys):
        curve = bonding_curve_address(b["mint"])
        a, _, _ = ch.anchor_time(b["ts"] + 1)
        rows = [r for r in ch.sigs(curve, before=a, limit=1000, pages=3, stop_before=b["ts"] - LOOK_BACK_S)
                if r["t"] and r["t"] >= b["ts"] - LOOK_BACK_S]
        hits = {}
        for r in rows:
            w = sig_owner.get(r["s"])
            if w and not r["err"]:
                f = ch.tx(r["s"])
                if any(e["buy"] and e["user"] == w and e["mint"] == b["mint"] for e in (f or {}).get("curve", [])):
                    hits[w] = hits.get(w, 0) + 1
        covered = sum(1 for w in k if cover[w][0] <= b["ts"] <= cover[w][1])
        res.append(b | {"trades_5m": len(rows), "k_buyers": sorted(hits), "covered": covered})
        if (n + 1) % 50 == 0:
            print(f"  F buy {n + 1}/{len(buys)}: {sum(bool(x['k_buyers']) for x in res)} with a K buyer; "
                  f"{ch.rpc.calls} calls, {ch.rpc.limited} limited", flush=True)
    (data / "boost.json").write_text(json.dumps({"k": k, "cover": cover, "buys": res}))


# ------------------------------------------------------------------------------------------------------ analysis

def boot_mean(groups: list[list[float]], rng: random.Random, n: int = 2000) -> tuple[float, float, float]:
    """Pooled mean of the positions and its 90% interval resampling wallets (each group = one wallet)."""
    groups = [g for g in groups if g]
    flat = [x for g in groups for x in g]
    if not flat:
        return float("nan"), float("nan"), float("nan")
    ms = []
    for _ in range(n):
        pick = [groups[rng.randrange(len(groups))] for _ in groups]
        v = [x for g in pick for x in g]
        ms.append(sum(v) / len(v))
    ms.sort()
    return sum(flat) / len(flat), ms[int(0.05 * n)], ms[int(0.95 * n) - 1]


def spearman(xs: list[float], ys: list[float]) -> float:
    def ranks(v):
        order = sorted(range(len(v)), key=lambda i: v[i])
        r = [0.0] * len(v)
        i = 0
        while i < len(order):
            j = i
            while j + 1 < len(order) and v[order[j + 1]] == v[order[i]]:
                j += 1
            for k in range(i, j + 1):
                r[order[k]] = (i + j) / 2
            i = j + 1
        return r
    rx, ry = ranks(xs), ranks(ys)
    mx, my = st.mean(rx), st.mean(ry)
    num = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    den = math.sqrt(sum((a - mx) ** 2 for a in rx) * sum((b - my) ** 2 for b in ry))
    return num / den if den else float("nan")


def spearman_ci(xs, ys, rng, n=2000):
    idx = list(range(len(xs)))
    vals = []
    for _ in range(n):
        pick = [idx[rng.randrange(len(idx))] for _ in idx]
        vals.append(spearman([xs[i] for i in pick], [ys[i] for i in pick]))
    vals = sorted(v for v in vals if not math.isnan(v))
    return spearman(xs, ys), vals[int(0.05 * len(vals))], vals[int(0.95 * len(vals)) - 1]


def pct(x: float) -> str:
    return f"{x * 100:+.1f}%"


def fisher_greater(a: int, b: int, c: int, d: int) -> float:
    """One-sided Fisher exact p that the first row's rate (a of a+b) exceeds the second's (c of c+d)."""
    n1, n2, m = a + b, c + d, a + c
    tot = math.comb(n1 + n2, m)
    return sum(math.comb(n1, x) * math.comb(n2, m - x) for x in range(a, min(n1, m) + 1)) / tot


def summarize_group(label: str, recs: list[dict], rng: random.Random, rt: float = RT) -> dict:
    def renet(net):
        return (1 + net) / (1 - RT) * (1 - rt) - 1
    out = {"wallets": len(recs), "positions": sum(len(r["positions"]) for r in recs)}
    lead = [[renet(p["leader"]) for p in r["positions"]] for r in recs]
    out["leader"] = boot_mean(lead, rng)
    line = f"  {label:34s} {out['wallets']:3d} wallets {out['positions']:4d} pos | leader {pct(out['leader'][0])} " \
           f"[{pct(out['leader'][1])}, {pct(out['leader'][2])}]"
    for d in DELAYS:
        fol = [[renet(p["follow"][str(d)]["net"]) for p in r["positions"] if "net" in p["follow"].get(str(d), {})]
               for r in recs]
        flat = [x for g in fol for x in g]
        out[f"f{d}"] = boot_mean(fol, rng)
        out[f"f{d}_n"] = len(flat)
        out[f"f{d}_median"] = st.median(flat) if flat else float("nan")
        out[f"f{d}_win"] = sum(x > 0 for x in flat) / len(flat) if flat else float("nan")
        line += f" | {d} s {pct(out[f'f{d}'][0])} [{pct(out[f'f{d}'][1])}, {pct(out[f'f{d}'][2])}] n {len(flat)}"
    print(line)
    ps = [p for r in recs for p in r["positions"]]
    if ps:
        lv = sorted(renet(p["leader"]) for p in ps)
        f2 = [out["f2_median"], out["f2_win"]]
        holds = [p["hold_s"] for p in ps if p["hold_s"] is not None]
        print(f"  {'':34s} leader median {pct(st.median(lv))}, wins {sum(x > 0 for x in lv) / len(lv):.0%}, "
              f"without its top 2% {pct(st.mean(lv[:len(lv) - max(1, len(lv) // 50)]))} | 2 s median {pct(f2[0])}, "
              f"wins {f2[1]:.0%} | hold median {st.median(holds) if holds else float('nan'):.0f} s, buy level "
              f"{st.median(p['frac'] for p in ps):.0%}, size {st.median(p['sol'] for p in ps):.2f} SOL")
    return out


def analyze(data: Path) -> None:
    rng = random.Random(SEED)
    rk = json.loads((data / "ranking.json").read_text())
    form, test = load_positions(data, "formation"), load_positions(data, "test")
    scored = rk["scored"]
    allpos = [p for r in form.values() for p in r["positions"]] + [p for r in test.values() for p in r["positions"]]
    print(f"ranking frozen {rk['frozen_utc']} UTC; sha256 "
          f"{hashlib.sha256((data / 'ranking.json').read_bytes()).hexdigest()[:16]}")
    print(f"positions: formation {sum(len(r['positions']) for r in form.values())} "
          f"({len(form)} wallets), test {sum(len(r['positions']) for r in test.values())} ({len(test)} wallets)")
    late = [p for p in allpos if p["t"] >= TEST[1]]
    assert not late, "a test position after Oct 15"
    # mechanics
    for name, recs in (("formation", form), ("test", test)):
        ps = [p for r in recs.values() for p in r["positions"]]
        if not ps:
            continue
        holds = [p["hold_s"] for p in ps if p["hold_s"] is not None]
        print(f"\n{name}: {len(ps)} positions; sold within 24 h {sum(p['sold'] for p in ps) / len(ps):.0%}; "
              f"hold median {st.median(holds):.0f} s (p25 {sorted(holds)[len(holds) // 4]:.0f} s); "
              f"buy level median {st.median(p['frac'] for p in ps):.0%} of graduation; "
              f"exit on the pool {sum(p['exit_kind'] == 'pool' for p in ps) / len(ps):.0%}")
        for d in DELAYS:
            fs = [p["follow"][str(d)] for p in ps]
            skips: dict[str, int] = {}
            for x in fs:
                if "skip" in x:
                    skips[x["skip"]] = skips.get(x["skip"], 0) + 1
            ent = [x["entry_vs_leader"] for x in fs if "net" in x]
            print(f"  {d} s: copied {len(ent)} of {len(fs)} ({skips}); the follower's buy price vs the leader's: "
                  f"median {pct(st.median(ent)) if ent else 'n/a'}, mean {pct(st.mean(ent)) if ent else 'n/a'}")
    print("\n== who stays active: scored wallets with 3+ October positions")
    active = [w for w in scored if w in test and len(test[w]["positions"]) >= MIN_TEST]   # a list: the order is fixed
    print(f"  {len(active)} of {len(scored)} scored wallets ({sum(w in test for w in scored)} profiled in October)")
    for key in ("R1_top", "R2_top"):
        print(f"  {key}: {sum(w in active for w in rk[key])} of {len(rk[key])} active")
    print("\n== September (formation) results of the scored wallets")
    summarize_group("all scored", [form[w] for w in scored], rng)
    for key in ("R1_top", "R1_bottom", "R2_top", "R2_bottom"):
        summarize_group(key, [form[w] for w in rk[key]], rng)
    print("\n== October (test) results, by the September ranking  [the decisive line: R1_top at 2 s]")
    groups = {}
    for key, ws in (("all scored", list(scored)), ("R1_top", rk["R1_top"]), ("R1_bottom", rk["R1_bottom"]),
                    ("R2_top", rk["R2_top"]), ("R2_bottom", rk["R2_bottom"]),
                    ("stratum C", [w for w in scored if scored[w]["stratum"] == "C"]),
                    ("stratum G", [w for w in scored if scored[w]["stratum"] == "G"])):
        recs = [test[w] for w in ws if w in active]
        groups[key] = summarize_group(key, recs, rng)
    print(f"\n  at {RT_HIGH:.1%} a round trip:")
    for key, ws in (("all scored", list(scored)), ("R1_top", rk["R1_top"]), ("R2_top", rk["R2_top"])):
        summarize_group(key, [test[w] for w in ws if w in active], rng, rt=RT_HIGH)
    g = groups["R1_top"]
    pays = g["f2"][1] > 0 and g["f5"][0] > 0
    print(f"\n  VERDICT (pre-registered): {'COPY PAYS' if pays else 'NO'}: R1_top in October at 2 s "
          f"{pct(g['f2'][0])} [{pct(g['f2'][1])}, {pct(g['f2'][2])}], at 5 s {pct(g['f5'][0])}")
    print("\n== persistence across wallets (Spearman, September vs October, 90% interval resampling wallets)")
    for key, lab in (("leader", "R2 leader result"), ("f2", "R1 follower at 2 s"), ("f5", "follower at 5 s")):
        xs, ys = [], []
        for w in active:
            a, b = wallet_scores(form[w]), wallet_scores(test[w])
            if a[key] is not None and b[key] is not None:
                xs.append(a[key])
                ys.append(b[key])
        if len(xs) >= 8:
            r, lo, hi = spearman_ci(xs, ys, rng)
            print(f"  {lab:24s} {len(xs):3d} wallets: rho {r:+.2f} [{lo:+.2f}, {hi:+.2f}] -> "
                  f"{'SHOWN' if lo > 0 else 'not shown'}")
    # win-rate persistence (less noisy than means)
    xs, ys = [], []
    for w in active:
        a = [p["leader"] > 0 for p in form[w]["positions"]]
        b = [p["leader"] > 0 for p in test[w]["positions"]]
        xs.append(sum(a) / len(a))
        ys.append(sum(b) / len(b))
    if len(xs) >= 8:
        r, lo, hi = spearman_ci(xs, ys, rng)
        print(f"  {'leader win rate':24s} {len(xs):3d} wallets: rho {r:+.2f} [{lo:+.2f}, {hi:+.2f}] (reported)")
    bpath = data / "boost.json"
    if bpath.exists():
        bj = json.loads(bpath.read_text())
        rows = bj["buys"]
        withk = [b for b in rows if b["k_buyers"]]
        without = [b for b in rows if not b["k_buyers"]]
        jw, jo = sum(b["ret"] >= 100 for b in withk), sum(b["ret"] >= 100 for b in without)
        print(f"\n== the BOOST filter on F ({len(rows)} daytime rule buys, K = {len(bj['k'])} wallets)")
        print(f"  coins with a K wallet's buy in the 300 s before the rule's buy: {len(withk)}; "
              f"K wallets' histories cover {st.mean(b['covered'] for b in rows):.1f} of {len(bj['k'])} on average")
        for lab, grp, j in (("with a K buyer", withk, jw), ("without", without, jo)):
            if grp:
                print(f"  {lab:16s} {len(grp):4d} buys: jackpots {j} ({j / len(grp):.1%}), mean "
                      f"{st.mean(b['ret'] for b in grp):+.1f}%, median {st.median(b['ret'] for b in grp):+.1f}%, "
                      f"graduated {sum(b['grad'] for b in grp) / len(grp):.0%}")
        if withk and without:
            p = fisher_greater(jw, len(withk) - jw, jo, len(without) - jo)
            higher = st.mean(b["ret"] for b in withk) > st.mean(b["ret"] for b in without)
            lead = len(withk) >= 30 and p < 0.05 and higher
            print(f"  one-sided Fisher p {p:.3f} -> {'LEAD' if lead else 'NO LEAD'} (pre-registered)")
        by_w: dict[str, int] = {}
        for b in withk:
            for w in b["k_buyers"]:
                by_w[w] = by_w.get(w, 0) + 1
        print(f"  K wallets seen: {len(by_w)}; coins per wallet: {sorted(by_w.values(), reverse=True)[:10]}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True, type=Path)
    ap.add_argument("step", choices=["calibrate", "candidates", "formation", "freeze", "test", "boost", "analyze"])
    args = ap.parse_args()
    data = args.data
    if args.step in ("freeze", "analyze"):
        (freeze if args.step == "freeze" else analyze)(data)
        return
    ch = Chain(data)
    if args.step == "calibrate":
        calibrate(ch, data)
        return
    if ch.calib is None:
        raise SystemExit("run calibrate first")
    if args.step == "candidates":
        candidates(ch, data)
    elif args.step == "formation":
        cj = json.loads((data / "candidates.json").read_text())
        profile(ch, data, FORM, "formation", cj["C"] + cj["G"])
    elif args.step == "test":
        if not (data / "ranking.json").exists():
            raise SystemExit("freeze the ranking first (pre-registration)")
        rk = json.loads((data / "ranking.json").read_text())
        form = load_positions(data, "formation")
        wallets = [{"wallet": w, "climb": form[w]["stratum"] == "C"} for w in rk["scored"]]
        profile(ch, data, TEST, "test", wallets)
    elif args.step == "boost":
        boost(ch, data)


if __name__ == "__main__":
    main()
