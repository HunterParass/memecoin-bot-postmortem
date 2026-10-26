"""Is providing liquidity (market making) on Solana DEXs profitable for a 1-10 SOL account? (Oct 26, 2026)

The mechanism: LPs earn the swap fees traders pay and lose to price moves (loss-versus-rebalancing, LVR: arbitrageurs
trade against stale pool prices). For any liquidity sitting at the current price, both scale with the same thing, the
liquidity's depth D (value per unit of log-price):  fees = volume * fee * D_ours/(D_pool + D_ours)  and
LVR = sigma^2/2 * D_ours per unit time (Milionis et al. 2022; with fees and fast blocks the LP's net is still
"all fees minus LVR", Milionis-Moallemi-Roughgarden 2023). So a pool's fee-to-LVR ratio R = fees/(sigma^2/2 * D_pool)
is what every small in-range LP gets, whatever range it picks; the range and the rebalance rule only decide how much
of the time it is in range and what it pays to re-center.

METHOD
  Part A (snapshot): ~150 pools (Orca/Raydium/Meteora top by volume, the LST-SOL pools, PumpSwap pools created before
    the blinding date). Depth at the current price read on chain / from the DEX API (Orca: active liquidity L,
    D = L*sqrt(P)/2; Raydium CLMM: pool state liquidity at offset 237; Meteora DLMM: the 7 bins around the active bin,
    value per bin / ln(1+bin step); PumpSwap: constant product, D = TVL/4). Fees to LPs over the last 7 days (protocol
    share removed; Meteora's hourly fees include its dynamic fee; PumpSwap's LP rate read from swap events on chain).
    Realized variance from 5-minute GeckoTerminal closes of the same pool over the same 7 days.
  Part B (backtest): 12 pools (SOL-USDC x4, JitoSOL-SOL, 7 large tokens vs SOL), 25 weeks of 5-minute candles
    (May 4 - Oct 25, 2026). A concentrated position (half-width w, uniform liquidity like Uniswap v3 / DLMM "spot")
    earns volume * LP fee rate * (share of the bar's high-low range inside our range) * D_ours/(D_pool + D_ours) and
    books, each bar, V(close) - V(prev) - x(prev)*(close - prev), i.e. minus its LVR (hedged P&L). Re-centering pays
    the swap of the imbalance (pool fee + 0.02% slippage) and 0.0003 SOL of transactions (stress: 0.002 SOL);
    refundable rent is held aside (0.006 SOL Orca/Raydium, 0.057 SOL a DLMM position). In-range liquidity of the
    pool: today's measured depth, scaled back in time by the pool's daily TVL (DefiLlama) in the quote token; for the
    two Meteora pools, which have no TVL history, today's USD depth is held fixed (flagged). Sensitivity: pool depth
    halved (fees ~2x) and doubled. Each week starts with the position resized to the account size, so the 25 weeks
    are blocks. Variants: 9 widths (+-0.05% to +-25%) x 5 rules (re-center at the first close outside, after 1 h,
    6 h, 24 h outside, or weekly only) = 45 per class, chosen on weeks 1-17 (to Aug 30) at 5 SOL, realistic costs,
    then read once on weeks 18-25 (Aug 31 - Oct 25). 95% intervals: bootstrap over test weeks.
  Part C (real LPs): wallets holding an open position today in seed DLMM pools (SOL-USDC, LSTs, large tokens,
    memecoin pools created 2+ weeks before Oct 17); their closed positions in the last 180 days, per pool, from
    Meteora's records (deposits, withdrawals and claimed fees per token). LP vs holding = (withdrawn + fees) /
    (deposited tokens at the withdrawal prices) - 1; for SOL pairs also P&L in SOL (vs keeping the SOL).
  Blinding: memecoin pools created on/after Oct 17, 2026, or whose pump.fun coin graduated then, are left out.

DATA  GeckoTerminal (5-min candles, 180 days back, 30 req/min), Meteora DLMM data API (pools, hourly
  volume/fees, wallet portfolios), Orca and Raydium APIs, DefiLlama yields (TVL history), Jupiter price API, the public
  Solana RPC (pool states, bins, position owners, PumpSwap swap events). Saved under data/lp/.

  python research/lp_study.py snapshot   # Part A data (~20 min)
  python research/lp_study.py simdata    # Part B data (~25 min)
  python research/lp_study.py lpdata     # Part C data (~1 h)
  python research/lp_study.py report     # everything below, from the saved files

  python research/lp_study.py report d   # the fee-share check alone (also part of `report`)

RESULTS (Oct 26; research/LP_MARKET_MAKING_OCT26.md has the tables). Verdict: NO for a 1-10 SOL account.
  Part A, 7 days to Oct 26, fee/LVR ratio R (median over pools): SOL-USD 0.89 (13 pools), large tokens 0.62 (30),
    Meteora memecoin DLMM 0.51 (5, created before Oct 17; fees 3.7% of TVL a day against sigma 45%/day), LST-SOL 17
    and stables 5 but on fees of 0.001-0.008% of TVL a day. PumpSwap, 11 coins graduated Oct 1-15, first week: the LP
    gets 0.02% of volume (fees read on chain: 2 bp LP, 93 bp protocol, 30 bp creator; one pool 20/5/95), R 0.02,
    a full-range LP lost a median 84% vs keeping SOL.
  Part B, 135 variants (45 per class), frozen on May 4 - Aug 30, read once on Aug 31 - Oct 25 (8 weeks):
    no variant of any class had a positive mean on train, and none on test (SOL-USD 0/45, large 0/45; the LST's
    "positive" ones earn ~0). Chosen rules, test, 5 SOL, realistic costs, mean weekly net (95% CI):
      SOL-USD ±25% weekly re-center: -0.145% (-0.235 to -0.079) = -0.007 / -0.032 / -0.062 SOL a month at 1/5/10 SOL
      large ±25% re-center after 24 h: -0.419% (-0.720 to -0.165) = -0.018 / -0.091 / -0.183 SOL a month
      JitoSOL-SOL ±2% after 1 h: -0.002% (fee share ~0: the pool's liquidity sits within ~0.1% of the price);
        and 0.061%/week behind simply holding JitoSOL.
    Weekly R (median): SOL-USDC pools 0.63-0.95, large-token pools 0.30-1.12 (BONK-SOL Orca the exception, 1.4-1.6).
    Narrow ranges lose fastest (±0.05% re-centered on exit: -47%/week). Sensitivity: pool depth halved (fees x2)
    turns SOL-USD and large positive; but the fee-share check says the model already over-predicts fees.
  Fee-share check, 1,319 real closed Meteora SOL-USDC positions: actual fees / model fees = 0.90 (bin 4) and 0.45
    (bin 10). The backtest is optimistic on fees, not pessimistic.
  Sampling: SOL-USDC realized sigma/day 3.28% at 1-min, 2.56% at 5-min, 2.02% at 60-min (3 days): short-term mean
    reversion. A weekly-hedged view (vs holding each week's starting mix) is noisier but no better: SOL-USD -0.59%
    train, +0.11% test (CI -0.21 to +0.42); large -0.39% / -0.50%.
  Post-hoc lead (not a survivor): LP a pool only while its last-4-weeks R > 1 (walk-forward): +0.64%/week on test
    (CI +0.21 to +1.31), but 13 pool-weeks, 72% of it from 2 weeks, mostly BONK-SOL, and -0.14% if pool depth is 2x.
  Part C, 999 wallets active today on Meteora (survivors) and their last 180 days: closed + open, in SOL, after
    selling the other token back: SOL-USD -0.06% of deposits, large +0.38%, memecoins +0.28%, before transaction
    fees. At 1-5 SOL per wallet and pool, memecoin LPs lost 1.4% of deposits despite fees of 5.7%; only wallets
    putting 30+ SOL per pool came out ahead (+0.1 to +0.4%).
"""

from __future__ import annotations

import argparse
import base64
import json
import math
import random
import struct
import time
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

import httpx
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "lp"

SOL = "So11111111111111111111111111111111111111112"
USDC = "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"
USDT = "Es9vMFrzaCERmJfrF4H2FYD4KCoNkY11McCe8BenwNYB"
DLMM_PROGRAM = "LBUZKhRxPF3XUpBCjp4YzTKgLccjZhTSDM9YuVaPwxo"
PUMPSWAP_PROGRAM = "pAMMBay6oceH9fJKBRHGP5D4bD4sWpmSwMn52FMfXEA"
RPC = "https://api.mainnet-beta.solana.com"
GT = "https://api.geckoterminal.com/api/v2"
MET = "https://dlmm.datapi.meteora.ag"

BLIND_TS = datetime(2026, 10, 17, tzinfo=timezone.utc).timestamp()  # memecoin pools must be created before this
NOW_TS = None  # set from the snapshot, so the analysis is reproducible from the saved files

# Large Solana tokens (not LSTs, not stables): the "majors" class besides SOL itself
LARGE = {
    "JUP",
    "JTO",
    "RAY",
    "PYTH",
    "BONK",
    "WIF",
    "TRUMP",
    "PENGU",
    "PUMP",
    "W",
    "RENDER",
    "HNT",
    "ORCA",
    "MET",
    "KMNO",
    "DRIFT",
    "HYPE",
    "ZEC",
    "JLP",
    "POPCAT",
    "FARTCOIN",
    "cbBTC",
    "WBTC",
    "whETH",
    "zBTC",
    "xBTC",
    "MEW",
    "BOME",
    "GIGA",
    "SPX",
    "AI16Z",
    "GRASS",
    "TNSR",
    "CLOUD",
    "MOODENG",
    "GOAT",
    "PNUT",
    "XRP",
    "wNEAR",
    "NEAR",
    "ENA",
    "SYRUP",
    "USELESS",
    "MOTHER",
    "CHILLGUY",
    "ACT",
    "FWOG",
    "MANEKI",
}
LAUNCHPAD_SUFFIXES = ("pump", "bonk", "BAGS", "moon", "daos", "jups", "bLV")


# ----------------------------------------------------------------------------------------------------------- http
class Http:
    """One client, a minimum gap per host, retries with backoff on 429/5xx/timeouts."""

    GAP = {
        "api.geckoterminal.com": 2.15,
        "api.mainnet-beta.solana.com": 0.6,
        "dlmm.datapi.meteora.ag": 0.25,
        "api.orca.so": 0.3,
        "api-v3.raydium.io": 0.3,
        "yields.llama.fi": 0.5,
    }

    def __init__(self):
        self.c = httpx.Client(timeout=60, headers={"accept": "application/json"})
        self.last: dict[str, float] = {}

    def _wait(self, host):
        gap = self.GAP.get(host, 0.3)
        dt = time.time() - self.last.get(host, 0)
        if dt < gap:
            time.sleep(gap - dt)
        self.last[host] = time.time()

    def get(self, url, params=None, ok404=False):
        host = httpx.URL(url).host
        for attempt in range(8):
            self._wait(host)
            try:
                r = self.c.get(url, params=params)
            except httpx.HTTPError:
                time.sleep(3 * (attempt + 1))
                continue
            if r.status_code == 200:
                return r.json()
            if r.status_code in (404, 400) and ok404:
                return None
            if r.status_code in (429, 500, 502, 503, 504):
                time.sleep(min(60, 5 * (attempt + 1)))
                continue
            raise RuntimeError(f"{url} {params} -> {r.status_code} {r.text[:200]}")
        raise RuntimeError(f"{url} {params}: gave up")

    def rpc(self, method, params, tries: int = 8):
        for attempt in range(tries):
            self._wait("api.mainnet-beta.solana.com")
            try:
                r = self.c.post(RPC, json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params})
            except httpx.HTTPError:
                time.sleep(3 * (attempt + 1))
                continue
            if r.status_code == 200 and "result" in r.json():
                return r.json()["result"]
            time.sleep(min(60, 5 * (attempt + 1)))
        raise RuntimeError(f"rpc {method}: gave up")

    def accounts(self, keys):
        out = []
        for i in range(0, len(keys), 100):
            vals = self.rpc("getMultipleAccounts", [keys[i : i + 100], {"encoding": "base64"}])["value"]
            out += [None if v is None else base64.b64decode(v["data"][0]) for v in vals]
        return out


def jload(path: Path, default=None):
    return json.loads(path.read_text()) if path.exists() else default


def jsave(path: Path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(obj))
    tmp.replace(path)


# ----------------------------------------------------------------------------------------------------------- fetchers
def gt_ohlcv(http: Http, pool: str, start: float, end: float, agg: int = 5) -> list[list[float]]:
    """GeckoTerminal 5-minute candles [ts, o, h, l, c, volume] in the quote token (currency=token), ascending.
    Cached per pool and extended on later calls. The free API serves the last 180 days."""
    path = DATA / "gt" / f"{pool}_{agg}m.json"
    have = {int(r[0]): r for r in jload(path, [])}
    floor = time.time() - 179.5 * 86400
    start = max(start, floor)
    spans = []
    if not have:
        spans.append((start, end))
    else:
        lo, hi = min(have), max(have)
        if start < lo - agg * 60:
            spans.append((start, lo))
        if end > hi + agg * 60:
            spans.append((hi, end))
    for s, e in spans:
        before = int(e)
        while before > s:
            d = http.get(
                f"{GT}/networks/solana/pools/{pool}/ohlcv/minute",
                {"aggregate": agg, "limit": 1000, "before_timestamp": before, "currency": "token"},
                ok404=True,
            )
            rows = (d or {}).get("data", {}).get("attributes", {}).get("ohlcv_list", [])
            if not rows:
                break
            for r in rows:
                have[int(r[0])] = r
            nb = int(min(r[0] for r in rows))
            if nb >= before:
                break
            before = nb
        jsave(path, sorted(have.values()))
    return sorted(have.values())


def gt_pool(http: Http, pool: str) -> dict:
    path = DATA / "gt_pool" / f"{pool}.json"
    d = jload(path)
    if d is None:
        d = (http.get(f"{GT}/networks/solana/pools/{pool}", ok404=True) or {}).get("data")
        if d is None:
            return None
        jsave(path, d)
    return d


def met_history(http: Http, pool: str, kind: str, start: float, end: float, tf: str = "1h") -> list[dict]:
    """Meteora DLMM hourly 'ohlcv' or 'volume/history' (volume, fees, protocol_fees in USD). ~4 days a request."""
    path = DATA / "met" / f"{pool}_{kind.replace('/', '_')}_{tf}.json"
    have = {r["timestamp"]: r for r in jload(path, [])}
    step = {"1h": 4 * 86400 - 3600, "24h": 90 * 86400, "4h": 15 * 86400}[tf]
    t = start
    changed = False
    while t < end:
        e = min(end, t + step)
        if not any(t <= k < e for k in have) or e > max(have, default=0):
            d = http.get(
                f"{MET}/pools/{pool}/{kind}", {"timeframe": tf, "start_time": int(t), "end_time": int(e)}, ok404=True
            )
            for r in (d or {}).get("data", []):
                have[r["timestamp"]] = r
            changed = True
        t = e
    if changed:
        jsave(path, sorted(have.values(), key=lambda r: r["timestamp"]))
    return sorted(have.values(), key=lambda r: r["timestamp"])


def llama_chart(http: Http, uuid: str) -> list[dict]:
    path = DATA / "llama" / f"{uuid}.json"
    d = jload(path)
    if d is None:
        d = http.get(f"https://yields.llama.fi/chart/{uuid}")["data"]
        jsave(path, d)
    return d


# ----------------------------------------------------------------------------------------------------------- depth
# "Depth" D = the value of the liquidity per unit of log-price at the current price (USD). A concentrated position
# with liquidity L holds L*sqrt(P)/2 of value per unit of log-price; so does a whole pool at its active tick.
# Two facts make D the right denominator:
#   our share of each swap's fee = D_ours / (D_pool + D_ours)       (fees go to liquidity at the traded price)
#   the loss-versus-rebalancing rate of any liquidity = sigma^2/2 * D    (Milionis et al. 2022, for a CL position)
# so a pool's own fee-to-LVR ratio  R = LP fees / (sigma^2/2 * D_pool)  is the ratio every small in-range LP gets.


def raydium_state(data: bytes) -> dict:
    d0, d1 = data[233], data[234]
    return {
        "dec0": d0,
        "dec1": d1,
        "tick_spacing": struct.unpack_from("<H", data, 235)[0],
        "liquidity": int.from_bytes(data[237:253], "little"),
        "sqrt_price": int.from_bytes(data[253:269], "little") / 2**64,
    }


def dlmm_bins(http: Http, lb_pair: str, around: int = 3) -> dict:
    """Active bin and the token amounts in bins active-around..active+around, read on chain."""
    from solders.pubkey import Pubkey

    acc = http.accounts([lb_pair])[0]
    active = struct.unpack_from("<i", acc, 76)[0]
    bs = struct.unpack_from("<H", acc, 80)[0]
    prog = Pubkey.from_string(DLMM_PROGRAM)
    lbp = bytes(Pubkey.from_string(lb_pair))
    idxs = sorted({(active + k) // 70 for k in range(-around, around + 1)})
    keys = [str(Pubkey.find_program_address([b"bin_array", lbp, struct.pack("<q", i)], prog)[0]) for i in idxs]
    bins = {}
    for i, b in zip(idxs, http.accounts(keys)):
        if b is None:
            continue
        assert b[24:56] == lbp
        for j in range(70):
            ax, ay = struct.unpack_from("<QQ", b, 56 + j * 144)
            bins[i * 70 + j] = (ax, ay)
    return {
        "active": active,
        "bin_step": bs,
        "bins": {k: bins.get(k, (0, 0)) for k in range(active - around, active + around + 1)},
    }


# ----------------------------------------------------------------------------------------------------------- snapshot
LST_SYMBOLS = ("SOL", "INF")
LST_MINTS = {
    "J1toso1uCk3RLmjorhTtrVwY9HJ7X8V9yYac6Y7kGCPn": "JitoSOL",
    "mSoLzYCxHdYgdzU16g5QSh3i5K3z3KZK7ytfqcJm7So": "mSOL",
    "jupSoLaHXQiZZTSfEWMTRRgpnyFm8f6sZdosWBjx93v": "JupSOL",
    "BNso1VUJnh4zcfpZa6986Ea66P6TCp59hvtNJ8b1X85": "BNSOL",
    "bSo13r4TkiE4KumL71LsHTPpL2euBYLFx6h9HP3piy1": "bSOL",
    "5oVNBeEEQvYi1cX3ir8Dx5n1P7pdxydbGF2X4TxVusJm": "INF",
    "he1iusmfkpAdwvxLNGV8Y1iSbj4rUy6yMhEA3fotn9A": "hSOL",
    "Dso1bDeDjCQxTrWHqUUi63oBvV7Mdm6WaobLbQ7gnPQ": "dSOL",
}


def jup_prices(http: Http, mints) -> dict[str, float]:
    out = {}
    mints = list(dict.fromkeys(mints))
    for i in range(0, len(mints), 50):
        d = http.get("https://lite-api.jup.ag/price/v3", {"ids": ",".join(mints[i : i + 50])}) or {}
        for m, v in d.items():
            if v and v.get("usdPrice"):
                out[m] = float(v["usdPrice"])
    return out


def classify(r: dict, sol_usd: float) -> str:
    def stable(p):
        return p is not None and 0.97 < p < 1.03

    if stable(r["x_usd"]) and stable(r["y_usd"]):
        return "stable"
    if SOL in (r["x_mint"], r["y_mint"]):
        xo = r["x_mint"] == SOL
        po, so, mo = (r["y_usd"], r["y_sym"], r["y_mint"]) if xo else (r["x_usd"], r["x_sym"], r["x_mint"])
        if stable(po):
            return "sol_usd"
        if mo in LST_MINTS or (po and 0.98 * sol_usd < po < 2.0 * sol_usd and so.upper().endswith(LST_SYMBOLS)):
            return "lst"
    syms = {r["x_sym"], r["y_sym"]} - {"SOL", "WSOL", "USDC", "USDT"}
    if syms and all(s in LARGE for s in syms) and not r.get("launchpad"):
        return "large"
    if any(m.endswith(LAUNCHPAD_SUFFIXES) for m in (r["x_mint"], r["y_mint"])) or r.get("launchpad"):
        return "memecoin"
    return "other"


def pump_graduation_ts(http: Http, mint: str) -> float | None:
    """When a pump.fun coin graduated = when its PumpSwap pool was created (GeckoTerminal), cached."""
    path = DATA / "grad" / f"{mint}.json"
    d = jload(path)
    if d is None:
        res = http.get(f"{GT}/networks/solana/tokens/{mint}/pools", {"page": 1}, ok404=True) or {"data": []}
        ts = [
            datetime.fromisoformat(p["attributes"]["pool_created_at"].replace("Z", "+00:00")).timestamp()
            for p in res["data"]
            if p["relationships"]["dex"]["data"]["id"] == "pumpswap" and p["attributes"].get("pool_created_at")
        ]
        d = {"ts": min(ts) if ts else None}
        jsave(path, d)
    return d["ts"]


def pumpswap_fee_bps(http: Http, pool: str) -> dict | None:
    """LP / protocol / creator fee rates actually charged, read from the pool's recent swap events on chain
    (PumpSwap emits Buy/SellEvent by self-CPI; lp_fee_basis_points is the 9th u64 after the 16-byte tags)."""
    import base58

    path = DATA / "pumpfee" / f"{pool}.json"
    if path.exists():
        return jload(path)
    try:
        sigs = http.rpc("getSignaturesForAddress", [pool, {"limit": 12}], tries=3)
    except RuntimeError:
        return None
    found = []
    for s in sigs:
        if len(found) >= 1:
            break
        if s.get("err"):
            continue
        time.sleep(1.0)  # the public RPC limits getTransaction harder
        try:
            tx = http.rpc(
                "getTransaction", [s["signature"], {"encoding": "json", "maxSupportedTransactionVersion": 0}], tries=2
            )
        except RuntimeError:
            continue
        if not tx:
            continue
        la = tx["meta"].get("loadedAddresses") or {}
        keys = tx["transaction"]["message"]["accountKeys"] + la.get("writable", []) + la.get("readonly", [])
        for inner in tx["meta"].get("innerInstructions") or []:
            for ix in inner["instructions"]:
                if keys[ix["programIdIndex"]] != PUMPSWAP_PROGRAM:
                    continue
                raw = base58.b58decode(ix["data"])
                if raw[:8] != bytes.fromhex("e445a52e51cb9a1d") or len(raw) < 360:
                    continue
                found.append(
                    {
                        "lp_bps": struct.unpack_from("<Q", raw, 16 + 8 * 8)[0],
                        "protocol_bps": struct.unpack_from("<Q", raw, 16 + 8 * 10)[0],
                        "creator_bps": struct.unpack_from("<Q", raw, 352)[0],
                    }
                )
    if not found:
        return None  # not cached: the next run tries again
    d = dict(found[0], n=len(found), all=found)
    jsave(path, d)
    return d


def realized_var_per_day(candles, t0, t1, raw: bool = False) -> tuple[float, int]:
    """Realized variance per day of the pool's 5-minute closes, despiked (robust_ref) unless raw."""
    c = [(r[0], r[4]) for r in candles if t0 <= r[0] < t1 and r[4] > 0]
    if len(c) < 50:
        return float("nan"), len(c)
    x = np.array([v for _, v in c])
    lp = np.log(x if raw else robust_ref(x))
    return float(np.sum(np.diff(lp) ** 2)) / ((t1 - t0) / 86400), len(c)


def snapshot(http: Http) -> list[dict]:
    """Part A's pool records: fees, TVL, depth at the current price, for a broad set of pools across classes.
    Each DEX's listing is saved as it completes, so a failed run resumes."""
    recs = []
    for name, fn in (("orca", snap_orca), ("raydium", snap_raydium), ("meteora", snap_meteora)):
        path = DATA / f"snap_{name}.json"
        part = jload(path)
        if part is None:
            part = fn(http)
            jsave(path, part)
        print(f"  {name}: {len(part)} pools", flush=True)
        recs += part
    return recs


def snap_orca(http: Http, n_orca=35) -> list[dict]:
    """Orca whirlpools: top by 24h volume + the main LST-SOL pool of each LST."""
    recs = []
    orca = http.get(
        "https://api.orca.so/v2/solana/pools", {"size": 100, "sortBy": "volume24h", "sortDirection": "desc"}
    )["data"]
    orca = orca[:n_orca]
    for m in LST_MINTS:
        d = http.get(
            "https://api.orca.so/v2/solana/pools", {"size": 10, "token": m, "sortBy": "tvl", "sortDirection": "desc"}
        )["data"]
        orca += [p for p in d if SOL in (p["tokenA"]["address"], p["tokenB"]["address"])][:1]
    seen = set()
    for p in orca:
        if p["address"] in seen:
            continue
        seen.add(p["address"])
        L, sp = int(p["liquidity"]), int(p["sqrtPrice"]) / 2**64
        recs.append(
            {
                "dex": "orca",
                "address": p["address"],
                "x_mint": p["tokenA"]["address"],
                "y_mint": p["tokenB"]["address"],
                "x_sym": p["tokenA"]["symbol"],
                "y_sym": p["tokenB"]["symbol"],
                "fee_rate": p["feeRate"] / 1e6,
                "lp_share": 1 - p["protocolFeeRate"] / 1e4,
                "adaptive": bool(p.get("adaptiveFeeEnabled")),
                "tvl": float(p["tvlUsdc"]),
                "fees7d_total": float(p["stats"]["7d"]["fees"] or 0),
                "vol7d_api": float(p["stats"]["7d"]["volume"] or 0),
                "depth_y": L * sp / 2 / 10 ** p["tokenB"]["decimals"],
                "created": None,
            }
        )
    return recs


def snap_raydium(http: Http, n_ray=25) -> list[dict]:
    """Raydium CLMM: top by 24h volume + LST-SOL pools; liquidity and price read on chain."""
    recs = []
    ray = http.get(
        "https://api-v3.raydium.io/pools/info/list",
        {"poolType": "concentrated", "poolSortField": "volume24h", "sortType": "desc", "pageSize": 100, "page": 1},
    )["data"]["data"][:n_ray]
    for m in LST_MINTS:
        d = http.get(
            "https://api-v3.raydium.io/pools/info/mint",
            {
                "mint1": m,
                "mint2": SOL,
                "poolType": "concentrated",
                "poolSortField": "liquidity",
                "sortType": "desc",
                "pageSize": 5,
                "page": 1,
            },
            ok404=True,
        )
        ray += [p for p in ((d or {}).get("data") or {}).get("data", []) if p["id"] not in {q["id"] for q in ray}][:1]
    states = http.accounts([p["id"] for p in ray])
    for p, acc in zip(ray, states):
        if acc is None:
            continue
        st = raydium_state(acc)
        cfg = p["config"]
        recs.append(
            {
                "dex": "raydium",
                "address": p["id"],
                "x_mint": p["mintA"]["address"],
                "y_mint": p["mintB"]["address"],
                "x_sym": p["mintA"]["symbol"].replace("WSOL", "SOL"),
                "y_sym": p["mintB"]["symbol"].replace("WSOL", "SOL"),
                "fee_rate": p["feeRate"],
                "lp_share": 1 - (cfg["protocolFeeRate"] + cfg["fundFeeRate"]) / 1e6,
                "adaptive": bool(p.get("hasDynamicFee")),
                "tvl": p["tvl"],
                "fees7d_total": p["week"]["volumeFee"],
                "vol7d_api": p["week"]["volume"],
                "depth_y": st["liquidity"] * st["sqrt_price"] / 2 / 10 ** st["dec1"],
                "created": float(p["openTime"]),
            }
        )
    return recs


def snap_meteora(http: Http, n_met=50) -> list[dict]:
    """Meteora DLMM: top by 24h volume (TVL > $20k) + LST-SOL pools; depth from the 7 bins around the active bin."""
    recs = []
    met = http.get(f"{MET}/pools", {"page_size": 200, "sort_by": "volume_24h:desc", "filter_by": "tvl>20000"})["data"][
        :n_met
    ]
    for sym in LST_MINTS.values():
        d = http.get(f"{MET}/pools", {"page_size": 20, "query": sym, "sort_by": "tvl:desc"})["data"]
        met += [
            p
            for p in d
            if SOL in (p["token_x"]["address"], p["token_y"]["address"])
            and sym in (LST_MINTS.get(p["token_x"]["address"]), LST_MINTS.get(p["token_y"]["address"]))
            and p["address"] not in {q["address"] for q in met}
        ][:1]
    for p in met:
        b = dlmm_bins(http, p["address"])
        dx, dy = p["token_x"]["decimals"], p["token_y"]["decimals"]
        g = 1 + b["bin_step"] / 1e4
        vals = [ax / 10**dx * g**k * 10 ** (dx - dy) + ay / 10**dy for k, (ax, ay) in b["bins"].items()]
        recs.append(
            {
                "dex": "meteora",
                "address": p["address"],
                "x_mint": p["token_x"]["address"],
                "y_mint": p["token_y"]["address"],
                "x_sym": p["token_x"]["symbol"],
                "y_sym": p["token_y"]["symbol"],
                "fee_rate": p["pool_config"]["base_fee_pct"] / 100,
                "lp_share": 1 - p["pool_config"]["protocol_fee_pct"] / 100,
                "adaptive": True,
                "bin_step": b["bin_step"],
                "tvl": p["tvl"],
                "launchpad": p.get("launchpad") or "",
                "depth_y": float(np.mean(vals)) / math.log(g),
                "created": p["created_at"] / 1000,
            }
        )
    return recs


def token_pools(http: Http, mint: str) -> list[dict]:
    path = DATA / "gt_token" / f"{mint}.json"
    d = jload(path)
    if d is None:
        d = (http.get(f"{GT}/networks/solana/tokens/{mint}/pools", {"page": 1}, ok404=True) or {}).get("data", [])
        jsave(path, d)
    return d


def pump_cohort(http: Http, n: int = 16) -> list[dict]:
    """PumpSwap LPs in recently graduated memecoins: pump.fun coins that graduated Oct 1-15, 2026 (found through the
    DLMM pools real LPs used, Part C), each coin's PumpSwap pool over its first 7 days from graduation + 1 h.
    Constant product, so a small LP's share is its value over the pool's; the pool's value along the way is today's
    reserves moved along the price path (V ~ sqrt(P) at fixed k). LP fee rate read from the pool's swap events."""
    lo = datetime(2026, 10, 1, tzinfo=timezone.utc).timestamp()
    mints = sorted(
        (jload(f)["ts"], f.stem)
        for f in (DATA / "grad").glob("*.json")
        if jload(f)["ts"] and lo <= jload(f)["ts"] < BLIND_TS - 86400 and f.stem.endswith("pump")
    )
    random.Random(3).shuffle(mints)
    sol_usd = jup_prices(http, [SOL])[SOL]
    out = []
    for ts, m in mints[:n]:
        ps = [
            p
            for p in token_pools(http, m)
            if p["relationships"]["dex"]["data"]["id"] == "pumpswap"
            and p["relationships"]["quote_token"]["data"]["id"].endswith(SOL)
        ]
        if not ps:
            continue
        p = min(ps, key=lambda p: p["attributes"]["pool_created_at"])
        a = p["attributes"]
        created = datetime.fromisoformat(a["pool_created_at"].replace("Z", "+00:00")).timestamp()
        fee = pumpswap_fee_bps(http, a["address"])
        if not fee:
            continue
        t0, t1 = created + 3600, created + 3600 + 7 * 86400
        cs = gt_ohlcv(http, a["address"], t0 - 600, t1)
        cs = [r for r in cs if t0 <= r[0] < t1]
        if len(cs) < 100:
            continue
        t, _, _, _, c, v = grid_candles(cs, t0, t1)
        path = robust_ref(c)
        p_now = float(a["base_token_price_quote_token"] or 0) or path[-1]
        v_now = float(a["reserve_in_usd"] or 0) / sol_usd  # pool value today, SOL
        vpool = v_now * np.sqrt(path / p_now)  # value along the path at today's k
        r = np.diff(np.log(path), prepend=math.log(path[0]))
        lp = fee["lp_bps"] / 1e4
        fee_yield = float(np.sum(v * lp / np.maximum(vpool, 1e-9)))  # per unit of LP capital, 7 days
        lvr = float(np.sum(r**2) / 8)  # constant product: sigma^2/8 a unit
        out.append(
            {
                "mint": m,
                "pool": a["address"],
                "name": a["name"],
                "grad": created,
                "fee_bps": fee,
                "fee_yield_7d": fee_yield,
                "lvr_7d": lvr,
                "R": fee_yield / lvr if lvr > 0 else float("nan"),
                "hold_sol_7d": float(path[-1] / path[0] - 1),
                "lp_unhedged_7d": float(math.sqrt(path[-1] / path[0]) - 1 + fee_yield),
                "vol_7d_sol": float(v.sum()),
                "tvl_now_sol": v_now,
                "sigma_day": math.sqrt(float(np.sum(r**2)) / 7),
            }
        )
        print(
            f"    {a['name'][:24]:24s} lp {fee['lp_bps']}bp  fee yield 7d {fee_yield * 100:7.2f}%  LVR 7d "
            f"{lvr * 100:7.2f}%  R {out[-1]['R']:5.2f}",
            flush=True,
        )
    return out


def snap_pump(http: Http, n_pump=20) -> list[dict]:
    """PumpSwap (constant product, full range): GeckoTerminal's busiest pools created before the blinding date.
    (Not used: on Oct 26 its busiest 200 pools held only 3 created before the blinding date, none of them a
    memecoin-SOL pool; pump_cohort measures recently graduated coins instead.)"""
    recs = []
    pump = []
    for page in range(1, 11):
        d = http.get(
            f"{GT}/networks/solana/dexes/pumpswap/pools", {"page": page, "sort": "h24_volume_usd_desc"}, ok404=True
        )
        for p in (d or {}).get("data", []):
            a = p["attributes"]
            ts = datetime.fromisoformat(a["pool_created_at"].replace("Z", "+00:00")).timestamp()
            if ts < BLIND_TS and float(a["reserve_in_usd"] or 0) > 20000:
                pump.append((p, ts))
        print(f"    pumpswap page {page}: {len(pump)} pools created before the blinding date", flush=True)
        if len(pump) >= n_pump:
            break
    for k, (p, ts) in enumerate(pump[:n_pump]):
        print(f"    pumpswap fees {k + 1}/{min(n_pump, len(pump))}", flush=True)
        a = p["attributes"]
        base = p["relationships"]["base_token"]["data"]["id"].split("_", 1)[1]
        quote = p["relationships"]["quote_token"]["data"]["id"].split("_", 1)[1]
        fee = pumpswap_fee_bps(http, a["address"])
        if not fee:
            continue
        recs.append(
            {
                "dex": "pumpswap",
                "address": a["address"],
                "x_mint": base,
                "y_mint": quote,
                "x_sym": a["name"].split(" / ")[0],
                "y_sym": a["name"].split(" / ")[1].replace("WSOL", "SOL"),
                "fee_rate": (fee["lp_bps"] + fee["protocol_bps"] + fee["creator_bps"]) / 1e4,
                "lp_rate": fee["lp_bps"] / 1e4,
                "fee_bps": fee,
                "adaptive": False,
                "tvl": float(a["reserve_in_usd"]),
                "depth_usd": float(a["reserve_in_usd"]) / 4,
                "created": ts,
            }
        )
    return recs


def snapshot_finish(http: Http, recs: list[dict], t_end: float) -> list[dict]:
    """Prices, classes, blinding, 7-day realized variance and fees, and the fee-to-LVR ratio R."""
    t0 = t_end - 7 * 86400
    px = jup_prices(http, [r[k] for r in recs for k in ("x_mint", "y_mint")])
    sol_usd = px[SOL]
    out = []
    for r in recs:
        r["x_usd"], r["y_usd"] = px.get(r["x_mint"]), px.get(r["y_mint"])
        if r["x_usd"] is None or r["y_usd"] is None:
            continue
        r["cls"] = classify(r, sol_usd)
        gp = gt_pool(http, r["address"])  # GeckoTerminal's candles are in its quote token
        if gp is None:
            continue
        if r["cls"] == "memecoin":
            if r["created"] is None:
                g = gp["attributes"].get("pool_created_at")
                r["created"] = datetime.fromisoformat(g.replace("Z", "+00:00")).timestamp() if g else None
            if r["created"] is None or r["created"] >= BLIND_TS:
                continue
            if any(
                m.endswith("pump") and (pump_graduation_ts(http, m) or BLIND_TS) >= BLIND_TS
                for m in (r["x_mint"], r["y_mint"])
            ):
                continue  # a pump.fun coin that graduated on/after the blinding date (or not found): left out
        if "depth_usd" not in r:
            r["depth_usd"] = r["depth_y"] * r["y_usd"]
        cs = gt_ohlcv(http, r["address"], t0 - 600, t_end)
        r["rv_day"], r["n_candles"] = realized_var_per_day(cs, t0, t_end)
        r["rv_day_raw"], _ = realized_var_per_day(cs, t0, t_end, raw=True)
        q = gp["relationships"]["quote_token"]["data"]["id"].split("_", 1)[1]
        q_usd = px.get(q) or jup_prices(http, [q]).get(q) or float("nan")
        r["vol7d_gt"] = sum(c[5] for c in cs if t0 <= c[0] < t_end) * q_usd
        if r["dex"] == "meteora":
            h = [
                x for x in met_history(http, r["address"], "volume/history", t0, t_end) if t0 <= x["timestamp"] < t_end
            ]
            r["fees_lp_7d"] = sum(x["fees"] - x["protocol_fees"] for x in h)
            r["vol7d_api"] = sum(x["volume"] for x in h)
        elif r["dex"] == "pumpswap":
            r["fees_lp_7d"] = r["vol7d_gt"] * r["lp_rate"]
            r["vol7d_api"] = r["vol7d_gt"]
        else:
            r["fees_lp_7d"] = r["fees7d_total"] * r["lp_share"]
        fee_day = r["fees_lp_7d"] / 7
        r["fee_on_depth_day"] = fee_day / r["depth_usd"] if r["depth_usd"] > 0 else float("nan")
        r["lvr_on_depth_day"] = r["rv_day"] / 2
        r["R"] = r["fee_on_depth_day"] / r["lvr_on_depth_day"] if r["lvr_on_depth_day"] > 0 else float("nan")
        r["fee_tvl_day"] = fee_day / r["tvl"] if r["tvl"] > 0 else float("nan")
        r["conc"] = r["depth_usd"] / r["tvl"] if r["tvl"] > 0 else float("nan")
        out.append(r)
        print(
            f"  {r['cls']:9s} {r['dex']:8s} {r['x_sym'][:10]:>10s}-{r['y_sym'][:8]:8s} fee/TVL/day "
            f"{r['fee_tvl_day'] * 100:7.3f}%  depth/TVL {r['conc']:7.1f}  R {r['R']:6.2f}",
            flush=True,
        )
    return out


# ----------------------------------------------------------------------------------------------------------- Part B
# Pools simulated over 25 weeks of 5-minute candles. Chosen before any simulation, by size and fee tier, from the
# biggest pools of each class (snapshot listing of Oct 26); adaptive-fee Orca pools are avoided (their fee isn't the
# tier).
SIM_POOLS = [
    ("sol_usd", "orca", "Czfq3xZZDmsdGdUyrNLtRhGc47cXcZtLG4crryfu44zE", "SOL-USDC Orca 0.04%"),
    ("sol_usd", "raydium", "3ucNos4NbumPLZNWztqGHNFFgkHeRMBQAVemeeomsUxv", "SOL-USDC Raydium 0.04%"),
    ("sol_usd", "meteora", "5rCf1DM8LjKTw4YqhnoLcngyZYeNnQqztScTogYHAS6", "SOL-USDC Meteora bin 4"),
    ("sol_usd", "meteora", "BGm1tav58oGcsQJehL9WXBFXF7D27vZsKefj4xJKD5Y", "SOL-USDC Meteora bin 10"),
    ("lst", "orca", "Hp53XEtt4S8SvPCXarsLSdGfZBuUr5mMmZmX2DRNXQKp", "JitoSOL-SOL Orca 0.01%"),
    ("large", "orca", "HktfL7iwGKT5QHjywQkcDnZXScoh811k7akrMZJkCcEF", "ETH-SOL Orca 0.05%"),
    ("large", "orca", "B5EwJVDuAauzUEEdwvbuXzbFFgEYnUqqS37TUM1c4PQA", "WBTC-SOL Orca 0.05%"),
    ("large", "orca", "C1MgLojNLWBKADvu9BHdtgzz1oZX4dZ5zGdGcgvvW8Wz", "JUP-SOL Orca 0.05%"),
    ("large", "orca", "5zpyutJu9ee6jFymDGoK7F6S5Kczqtc9FomP3ueKuyA9", "BONK-SOL Orca 0.05%"),
    ("large", "orca", "Ckp1kwZqosaLU1h3zWtuaMBubyWM7LX3cxYezRVin7p2", "TRUMP-SOL Orca 0.05%"),
    ("large", "raydium", "2AXXcN6oN9bBT5owwmTH53C7QHUXvhLeu718Kqt8rvY2", "RAY-SOL Raydium 0.05%"),
    ("large", "orca", "BofA2ViUSudPBTUms2KRuG6AHNeMawjNfwqTJDgx5BKW", "PUMP-SOL Orca 0.16%"),
]
SOL_USD_POOL = "Czfq3xZZDmsdGdUyrNLtRhGc47cXcZtLG4crryfu44zE"
WEEK0 = datetime(2026, 5, 4, tzinfo=timezone.utc).timestamp()  # a Monday; GeckoTerminal's 180 days start Apr 29
N_WEEKS, N_TRAIN = 25, 17  # train May 4 - Aug 30, test Aug 31 - Oct 25
WEEK = 7 * 86400
BAR = 300
WIDTHS = [0.0005, 0.001, 0.0025, 0.005, 0.01, 0.02, 0.05, 0.10, 0.25]  # half-width: range [P/(1+w), P*(1+w)]
DELAYS_H = [0, 1, 6, 24, None]  # re-center after the close has been outside the range this long; None = weekly only
SIZES = [1.0, 5.0, 10.0]  # SOL
TX_SOL = {"realistic": 0.0003, "stress": 0.002}  # all transactions of one rebalance (close+claim, swap, open+add)
SLIPPAGE = 0.0002  # on the rebalancing swap, on top of the pool's fee
RENT_LOCK = {"orca": 0.006, "raydium": 0.006, "meteora": 0.0574}  # refundable rent held while a position is open


def orca_rec(p: dict) -> dict:
    L, sp = int(p["liquidity"]), int(p["sqrtPrice"]) / 2**64
    return {
        "dex": "orca",
        "address": p["address"],
        "x_mint": p["tokenA"]["address"],
        "y_mint": p["tokenB"]["address"],
        "x_sym": p["tokenA"]["symbol"],
        "y_sym": p["tokenB"]["symbol"],
        "fee_rate": p["feeRate"] / 1e6,
        "lp_share": 1 - p["protocolFeeRate"] / 1e4,
        "adaptive": bool(p.get("adaptiveFeeEnabled")),
        "tick": p["tickSpacing"] * 1e-4,
        "tvl": float(p["tvlUsdc"]),
        "depth_y": L * sp / 2 / 10 ** p["tokenB"]["decimals"],
    }


def pool_meta(http: Http, dex: str, addr: str) -> dict:
    """Current fee terms, TVL and depth of one pool (cached: the depth snapshot is taken once, at download)."""
    path = DATA / "meta" / f"{addr}.json"
    m = jload(path)
    if m is not None:
        return m
    if dex == "orca":
        m = orca_rec(http.get(f"https://api.orca.so/v2/solana/pools/{addr}")["data"])
    elif dex == "raydium":
        p = http.get("https://api-v3.raydium.io/pools/info/ids", {"ids": addr})["data"][0]
        st = raydium_state(http.accounts([addr])[0])
        cfg = p["config"]
        m = {
            "dex": dex,
            "address": addr,
            "x_mint": p["mintA"]["address"],
            "y_mint": p["mintB"]["address"],
            "x_sym": p["mintA"]["symbol"],
            "y_sym": p["mintB"]["symbol"],
            "fee_rate": p["feeRate"],
            "lp_share": 1 - (cfg["protocolFeeRate"] + cfg["fundFeeRate"]) / 1e6,
            "adaptive": bool(p.get("hasDynamicFee")),
            "tick": st["tick_spacing"] * 1e-4,
            "tvl": p["tvl"],
            "depth_y": st["liquidity"] * st["sqrt_price"] / 2 / 10 ** st["dec1"],
        }
    else:
        p = http.get(f"{MET}/pools/{addr}")
        b = dlmm_bins(http, addr)
        dx, dy = p["token_x"]["decimals"], p["token_y"]["decimals"]
        g = 1 + b["bin_step"] / 1e4
        vals = [ax / 10**dx * g**k * 10 ** (dx - dy) + ay / 10**dy for k, (ax, ay) in b["bins"].items()]
        m = {
            "dex": dex,
            "address": addr,
            "x_mint": p["token_x"]["address"],
            "y_mint": p["token_y"]["address"],
            "x_sym": p["token_x"]["symbol"],
            "y_sym": p["token_y"]["symbol"],
            "fee_rate": p["pool_config"]["base_fee_pct"] / 100,
            "lp_share": 1 - p["pool_config"]["protocol_fee_pct"] / 100,
            "adaptive": True,
            "tick": b["bin_step"] * 1e-4,
            "tvl": p["tvl"],
            "depth_y": float(np.mean(vals)) / math.log(g),
        }
    px = jup_prices(http, [m["x_mint"], m["y_mint"]])
    m.update(x_usd=px[m["x_mint"]], y_usd=px[m["y_mint"]], t=time.time())
    m["depth_usd"] = m["depth_y"] * m["y_usd"]
    jsave(path, m)
    return m


def llama_tvl(http: Http, m: dict) -> list[tuple[float, float]] | None:
    """Daily TVL history from DefiLlama's yields API, matched by the two mints, fee tier and today's TVL."""
    if m["dex"] not in ("orca", "raydium"):
        return None
    path = DATA / "llama_pools.json"
    pools = jload(path)
    if pools is None:
        pools = [
            p
            for p in http.get("https://yields.llama.fi/pools")["data"]
            if p["chain"] == "Solana" and p["project"] in ("orca-dex", "raydium-amm")
        ]
        jsave(path, pools)
    proj = {"orca": "orca-dex", "raydium": "raydium-amm"}[m["dex"]]
    want = {m["x_mint"], m["y_mint"]}
    cands = [p for p in pools if p["project"] == proj and set(p.get("underlyingTokens") or []) == want]
    if m["dex"] == "raydium":
        cands = [p for p in cands if (p.get("poolMeta") or "") == f"Concentrated - {m['fee_rate'] * 100:g}%"]
    cands = [p for p in cands if p["tvlUsd"] and abs(math.log(p["tvlUsd"] / m["tvl"])) < math.log(1.3)]
    if not cands:
        return None
    best = min(cands, key=lambda p: abs(math.log(p["tvlUsd"] / m["tvl"])))
    ch = llama_chart(http, best["pool"])
    return [
        (datetime.fromisoformat(x["timestamp"].replace("Z", "+00:00")).timestamp(), float(x["tvlUsd"] or 0)) for x in ch
    ]


def grid_candles(cs, t0, t1):
    """Regular 5-minute grid; a bar without trades keeps the previous close and has no volume."""
    n = int((t1 - t0) // BAR)
    t = t0 + BAR * np.arange(n)
    o = np.full(n, np.nan)
    h = o.copy()
    low = o.copy()
    c = o.copy()
    v = np.zeros(n)
    for r in cs:
        i = int((r[0] - t0) // BAR)
        if 0 <= i < n:
            o[i], h[i], low[i], c[i], v[i] = r[1], r[2], r[3], r[4], r[5]
    first = next((r[4] for r in cs if r[0] < t0), None)
    last = first if first is not None else c[~np.isnan(c)][0]
    for i in range(n):
        if np.isnan(c[i]):
            o[i] = h[i] = low[i] = c[i] = last
        last = c[i]
    return t, o, h, low, c, v


def _cmedian(x: np.ndarray, k: int) -> np.ndarray:
    from numpy.lib.stride_tricks import sliding_window_view

    pad = np.concatenate([np.full(k // 2, x[0]), x, np.full(k // 2, x[-1])])
    return np.median(sliding_window_view(pad, k), axis=1)


def robust_ref(c: np.ndarray, k: int = 7, mult: float = 6.0, floor: float = 0.003) -> np.ndarray:
    """The price path the simulation follows: the pool's 5-minute closes with brief dislocations removed. A big swap can
    push a thin pool far for a few minutes before arbitrage brings it back (JitoSOL-SOL printed 1.20 between two 1.29
    closes); an LP's holdings go out and come back unchanged, so the round trip costs it nothing, but marking the
    position at that close would book a loss. A close is replaced by the centered 7-bar median only when it is more than
    max(6 x the local 5-minute volatility, 0.3%) away from it. A real jump that stays is kept (the median follows
    it)."""
    med = _cmedian(c, k)
    r = np.abs(np.diff(np.log(c), prepend=math.log(c[0])))
    sig = 1.4826 * _cmedian(r, 289)
    dev = np.abs(np.log(c / med))
    return np.where(dev > np.maximum(mult * sig, floor), med, c)


def sim_inputs(http: Http, cls: str, dex: str, addr: str, sol_usd: np.ndarray | None) -> dict:
    t0, t1 = WEEK0, WEEK0 + N_WEEKS * WEEK
    m = pool_meta(http, dex, addr)
    cs = gt_ohlcv(http, addr, t0 - 3600, t1)
    t, o, h, low, c, v = grid_candles(cs, t0, t1)
    if cls == "lst":
        # an LST's market value is its slowly rising redemption rate; pool prints away from it are noise trades that
        # arbitrage reverses, which the LP earns on rather than loses: positions follow the pool, inventory is
        # valued at a one-day centered median (the rate moves ~0.02% a day, so this looks ahead by nothing material)
        path, mark = c, _cmedian(c, 289)
    else:
        path = mark = robust_ref(c)
    ref = mark
    gp = gt_pool(http, addr)
    base = gp["relationships"]["base_token"]["data"]["id"].split("_", 1)[1]
    quote = gp["relationships"]["quote_token"]["data"]["id"].split("_", 1)[1]
    if quote == SOL:
        qsol = np.ones_like(c)
    elif base == SOL:
        qsol = 1 / ref
    else:
        raise ValueError(f"{addr}: no SOL side")
    if sol_usd is None:
        sol_usd = ref if (base == SOL and quote in (USDC, USDT)) else None
    q_usd = qsol * sol_usd
    q_usd_now = m["y_usd"] if quote == m["y_mint"] else m["x_usd"]
    d_q_now = m["depth_usd"] / q_usd_now
    tvl = llama_tvl(http, m)
    if tvl:
        ts = np.array([x[0] for x in tvl])
        tv = np.array([x[1] for x in tvl])
        tvl_usd = tv[np.clip(np.searchsorted(ts, t) - 1, 0, len(ts) - 1)]
        depth = d_q_now * (tvl_usd / q_usd) / (m["tvl"] / q_usd_now)
    else:
        depth = m["depth_usd"] / q_usd  # no history: the same USD depth throughout (flagged in the report)
    fr = np.full_like(c, m["fee_rate"] * m["lp_share"])
    if dex == "meteora":  # actual hourly LP fee rate, dynamic fee included
        hist = met_history(http, addr, "volume/history", t0 - 3600, t1)
        rate = {x["timestamp"]: (x["fees"] - x["protocol_fees"]) / x["volume"] for x in hist if x["volume"] > 0}
        hours = (t // 3600 * 3600).astype(int)
        fr = np.array([rate.get(int(hh), m["fee_rate"] * m["lp_share"]) for hh in hours])
    return {
        "cls": cls,
        "dex": dex,
        "addr": addr,
        "meta": m,
        "t": t,
        "o": o,
        "h": h,
        "l": low,
        "c": c,
        "path": path,
        "mark": mark,
        "ref": ref,
        "v": v,
        "fr": fr,
        "depth": depth,
        "qsol": qsol,
        "sol_usd": sol_usd,
        "base": base,
        "quote": quote,
        "tvl_hist": bool(tvl),
        "swap_rate": m["fee_rate"] + SLIPPAGE,
        "rent": RENT_LOCK[dex],
        "tick": m["tick"],
    }


def lanes():
    rows = [(w, d, s, k) for w in WIDTHS for d in DELAYS_H for s in SIZES for k in TX_SOL]
    return {
        "w": np.array([r[0] for r in rows]),
        "delay": [r[1] for r in rows],
        "size": np.array([r[2] for r in rows]),
        "tx": np.array([TX_SOL[r[3]] for r in rows]),
        "cost": [r[3] for r in rows],
        "rows": rows,
    }


def simulate(P: dict, LN: dict) -> dict:
    """Every lane (width x delay x size x cost) of one pool over the 25 weeks, in one pass over the bars.

    Per bar: our fee = volume * LP fee rate * (share of the bar's range inside ours) * D_ours / (D_pool + D_ours);
    the hedged P&L of the liquidity = the trades the pool made for us valued at the market price `mark`:
    (x(p1) - x(p0)) * mark + y(p1) - y(p0), with p the pool price path. With mark = path this is
    V(p1) - V(p0) - x(p0) * (p1 - p0), minus the loss-versus-rebalancing of the bar. Path and mark are the despiked
    closes for volatile pairs; for LSTs the path is the pool's closes and the mark its one-day median. `inc_raw`: path
    = mark = raw closes, the most pessimistic reading. The rule re-centers (swap to the new mix, pay fee + slippage +
    transactions). Each week starts with the position resized to `size` SOL (rent held aside), so weeks are blocks."""
    t, h, low, c_raw, v, fr, D, qsol = P["t"], P["h"], P["l"], P["c"], P["v"], P["fr"], P["depth"], P["qsol"]
    c, mk = P["path"], P["mark"]
    n = len(t)
    W = np.maximum(LN["w"], P["tick"])
    g = 1 + W
    m = len(W)
    delay_bars = np.array([np.inf if d is None else max(1, int(d * 3600 / BAR)) for d in LN["delay"]])
    weekly_only = np.array([d is None for d in LN["delay"]])
    size, tx = LN["size"], LN["tx"]
    deploy = size - P["rent"]
    sr = P["swap_rate"]
    shape = (m, N_WEEKS)
    acc = {
        k: np.zeros(shape)
        for k in (
            "fee",
            "fee_d05",
            "fee_d2",
            "inc",
            "inc_raw",
            "cost",
            "reb",
            "inrange",
            "v0",
            "v1",
            "hodl1",
            "cost_ws",
        )
    }
    hx = np.zeros(m)  # the week's starting mix, held (quote units)
    hy = np.zeros(m)
    pa = np.zeros(m)
    pb = np.zeros(m)
    L = np.zeros(m)
    timer = np.zeros(m)

    def value(P_, pa_, pb_, L_):
        sp, sa, sb = math.sqrt(P_), np.sqrt(pa_), np.sqrt(pb_)
        inr = L_ * (2 * sp - sa - P_ / sb)
        return np.where(P_ < pa_, L_ * P_ * (1 / sa - 1 / sb), np.where(P_ > pb_, L_ * (sb - sa), inr))

    def xq(P_, pa_, pb_, L_):
        sa, sb = np.sqrt(pa_), np.sqrt(pb_)
        return np.where(P_ < pa_, L_ * (1 / sa - 1 / sb), np.where(P_ > pb_, 0.0, L_ * (1 / math.sqrt(P_) - 1 / sb)))

    def center(P_, Vq, idx):
        pa[idx] = P_ / g[idx]
        pb[idx] = P_ * g[idx]
        L[idx] = Vq / (2 * math.sqrt(P_) - np.sqrt(pa[idx]) - P_ / np.sqrt(pb[idx]))

    prev = c[0]
    allidx = np.arange(m)
    center(prev, deploy / qsol[0], allidx)
    wk_prev = -1
    for i in range(n):
        wk = int((t[i] - WEEK0) // WEEK)
        if wk != wk_prev:  # week start: resize to `size` SOL; weekly-only lanes re-center
            if wk_prev >= 0:
                acc["v1"][:, wk_prev] = (value(prev, pa, pb, L) + xq(prev, pa, pb, L) * (mk[i - 1] - prev)) * qsol[
                    i - 1
                ]
                acc["hodl1"][:, wk_prev] = (hx * mk[i - 1] + hy) * qsol[i - 1]
            vq = value(prev, pa, pb, L)
            target = deploy / qsol[i]  # quote units, per lane
            idx = allidx[weekly_only]
            if len(idx):
                x_old = xq(prev, pa[idx], pb[idx], L[idx]) * target[idx] / np.maximum(vq[idx], 1e-300)
                center(prev, target[idx], idx)
                x_new = xq(prev, pa[idx], pb[idx], L[idx])
                cq = np.minimum(np.abs(x_new - x_old) * prev * sr + tx[idx] / qsol[i], target[idx])
                acc["cost"][idx, wk] += cq * qsol[i]
                acc["cost_ws"][idx, wk] += cq * qsol[i]
                acc["reb"][idx, wk] += 1
                L[idx] *= (target[idx] - cq) / target[idx]
            rest = allidx[~weekly_only]
            dead = rest[vq[rest] <= 1e-12 * target[rest]]  # a lane its costs wiped out last week: re-fund it
            if len(dead):
                center(prev, target[dead], dead)
            alive = rest[vq[rest] > 1e-12 * target[rest]]
            L[alive] *= target[alive] / vq[alive]
            acc["v0"][:, wk] = deploy  # SOL put to work this week (costs then come out of it)
            hx[:] = xq(prev, pa, pb, L)
            hy[:] = value(prev, pa, pb, L) - hx * prev
            timer[:] = 0
            wk_prev = wk
        ci, hi, li = c[i], h[i], low[i]
        # fees
        if hi > li:
            phi = np.clip((np.minimum(hi, pb) - np.maximum(li, pa)) / (hi - li), 0, 1)
        else:
            phi = ((ci >= pa) & (ci <= pb)).astype(float)
        if v[i] > 0:
            pm = np.clip(ci, pa, pb)
            do = L * np.sqrt(pm) / 2
            base = v[i] * fr[i] * phi * qsol[i]
            acc["fee"][:, wk] += base * do / (D[i] + do)
            acc["fee_d05"][:, wk] += base * do / (0.5 * D[i] + do)
            acc["fee_d2"][:, wk] += base * do / (2 * D[i] + do)
        acc["inrange"][:, wk] += phi
        # hedged P&L (minus LVR) over the bar, at the market mark; and (sensitivity) on the raw closes
        v0_, v1_ = value(prev, pa, pb, L), value(ci, pa, pb, L)
        x0_, x1_ = xq(prev, pa, pb, L), xq(ci, pa, pb, L)
        acc["inc"][:, wk] += ((x1_ - x0_) * mk[i] + (v1_ - x1_ * ci) - (v0_ - x0_ * prev)) * qsol[i]
        if i > 0 and (c_raw[i] != ci or c_raw[i - 1] != prev):
            r0, r1 = c_raw[i - 1], c_raw[i]
            acc["inc_raw"][:, wk] += (
                value(r1, pa, pb, L) - value(r0, pa, pb, L) - xq(r0, pa, pb, L) * (r1 - r0)
            ) * qsol[i]
        else:
            acc["inc_raw"][:, wk] += (v1_ - v0_ - x0_ * (ci - prev)) * qsol[i]
        prev = ci
        # rule
        out = (ci < pa) | (ci > pb)
        timer = np.where(out, timer + 1, 0)
        trig = out & (timer >= delay_bars)
        if trig.any():
            idx = allidx[trig]
            vq = value(ci, pa[idx], pb[idx], L[idx])
            x_old = xq(ci, pa[idx], pb[idx], L[idx])
            center(ci, vq, idx)
            x_new = xq(ci, pa[idx], pb[idx], L[idx])
            cq = np.minimum(np.abs(x_new - x_old) * ci * sr + tx[idx] / qsol[i], vq)
            L[idx] *= np.where(vq > 0, (vq - cq) / np.where(vq > 0, vq, 1), 0)
            acc["cost"][idx, wk] += cq * qsol[i]
            acc["reb"][idx, wk] += 1
            timer[idx] = 0
    acc["v1"][:, wk_prev] = (value(prev, pa, pb, L) + xq(prev, pa, pb, L) * (mk[-1] - prev)) * qsol[-1]
    acc["hodl1"][:, wk_prev] = (hx * mk[-1] + hy) * qsol[-1]
    bars_per_week = WEEK / BAR
    acc["inrange"] /= bars_per_week
    # weekly results as a fraction of `size` SOL
    acc["net"] = (acc["fee"] + acc["inc"] - acc["cost"]) / size[:, None]
    acc["net_d05"] = (acc["fee_d05"] + acc["inc"] - acc["cost"]) / size[:, None]
    acc["net_d2"] = (acc["fee_d2"] + acc["inc"] - acc["cost"]) / size[:, None]
    acc["net_raw"] = (acc["fee"] + acc["inc_raw"] - acc["cost"]) / size[:, None]
    acc["unhedged"] = (acc["v1"] - acc["v0"] + acc["fee"]) / size[:, None]  # vs keeping the SOL; costs are in v1
    # vs holding the week's starting mix for the week: fees + impermanent loss over the week, hedged once a week (immune
    # to short-horizon mean reversion inflating 5-minute LVR); all costs included
    acc["vs_hodl"] = (acc["v1"] + acc["fee"] - acc["hodl1"] - acc["cost_ws"]) / size[:, None]
    return acc


def pool_weekly_R(P: dict, parts: bool = False):
    """Pool-level fee-to-LVR ratio per week: sum(volume * LP fee rate) / sum(r^2/2 * D_pool), both in quote units."""
    wk = ((P["t"] - WEEK0) // WEEK).astype(int)
    r = np.diff(np.log(P["ref"]), prepend=math.log(P["ref"][0]))
    fee = P["v"] * P["fr"]
    lvr = r**2 / 2 * P["depth"]
    f = np.array([fee[wk == k].sum() for k in range(N_WEEKS)])
    lv = np.array([lvr[wk == k].sum() for k in range(N_WEEKS)])
    R = f / np.maximum(lv, 1e-300)
    return (R, f, lv) if parts else R


def cmd_simdata(args):
    http = Http()
    t0, t1 = WEEK0, WEEK0 + N_WEEKS * WEEK
    for cls, dex, addr, label in SIM_POOLS:
        print(f"{label}: meta", flush=True)
        pool_meta(http, dex, addr)
        print(f"{label}: candles", flush=True)
        gt_ohlcv(http, addr, t0 - 3600, t1)
        gt_pool(http, addr)
        if dex == "meteora":
            met_history(http, addr, "volume/history", t0 - 3600, t1)
        llama_tvl(http, pool_meta(http, dex, addr))
    print("done")


# ----------------------------------------------------------------------------------------------------------- Part C
# What real DLMM LPs got: wallets that hold an open position in a seed pool today, and every pool in which they closed
# positions in the last 180 days (Meteora's portfolio records: deposits, withdrawals and claimed fees per token, valued
# at the time of each event). Biased toward LPs still active today; memecoin pools are subject to the blinding rule.
SEED_POOLS = {  # address: label; memecoin seeds are added from the snapshot (Meteora pools classed memecoin)
    "5rCf1DM8LjKTw4YqhnoLcngyZYeNnQqztScTogYHAS6": "SOL-USDC bin 4",
    "BGm1tav58oGcsQJehL9WXBFXF7D27vZsKefj4xJKD5Y": "SOL-USDC bin 10",
    "HTvjzsfX3yU6BUodCjZ5vZkUrAxMDTrBs3CJaq43ashR": "SOL-USDC bin 1",
    "BVRbyLjjfSBcoyiYFuxbgKYnWuiFaF9CSXEa5vdSZ9Hh": "SOL-USDC bin 20",
}
OWNERS_PER_POOL = 15


def position_owners(http: Http, pool: str) -> Counter:
    import base58

    path = DATA / "owners" / f"{pool}.json"
    d = jload(path)
    if d is None:
        res = http.rpc(
            "getProgramAccounts",
            [
                DLMM_PROGRAM,
                {
                    "encoding": "base64",
                    "dataSlice": {"offset": 40, "length": 32},
                    "filters": [{"memcmp": {"offset": 8, "bytes": pool}}],
                },
            ],
        )
        d = dict(Counter(base58.b58encode(base64.b64decode(a["account"]["data"][0])).decode() for a in res))
        jsave(path, d)
    return Counter(d)


def wallet_portfolio(http: Http, wallet: str) -> list[dict]:
    path = DATA / "portfolio" / f"{wallet}.json"
    d = jload(path)
    if d is None:
        d, page = [], 1
        while page <= 20:
            r = http.get(
                f"{MET}/portfolio", {"user": wallet, "page": page, "page_size": 100, "days_back": 180}, ok404=True
            )
            if not r:
                break
            d += r.get("pools", [])
            if not r.get("hasNext"):
                break
            page += 1
        jsave(path, d)
    return d


def wallet_open(http: Http, wallet: str) -> list[dict]:
    """The wallet's positions still open today, per pool: deposits, current balances + unclaimed fees, P&L in USD and
    SOL (Meteora's valuation at today's prices). Losing positions are often left open, so closed-only results
    flatter."""
    path = DATA / "portfolio_open" / f"{wallet}.json"
    d = jload(path)
    if d is None:
        d, page = [], 1
        while page <= 10:
            r = http.get(f"{MET}/portfolio/open", {"user": wallet, "page": page, "page_size": 100}, ok404=True)
            if not r:
                break
            d += r.get("pools", [])
            if not r.get("hasNext"):
                break
            page += 1
        jsave(path, d)
    return d


def met_pool_info(http: Http, addr: str) -> dict | None:
    path = DATA / "met_pool" / f"{addr}.json"
    if path.exists():
        return jload(path)
    p = http.get(f"{MET}/pools/{addr}", ok404=True)
    d = (
        None
        if not p
        else {
            "created": p["created_at"] / 1000,
            "x_mint": p["token_x"]["address"],
            "y_mint": p["token_y"]["address"],
            "x_sym": p["token_x"]["symbol"],
            "y_sym": p["token_y"]["symbol"],
            "x_usd": p["token_x"].get("price"),
            "y_usd": p["token_y"].get("price"),
            "bin_step": p["pool_config"]["bin_step"],
            "base_fee": p["pool_config"]["base_fee_pct"],
            "launchpad": p.get("launchpad") or "",
            "tvl": p["tvl"],
        }
    )
    jsave(path, d)
    return d


def cmd_lpdata(args):
    http = Http()
    seeds = dict(SEED_POOLS)
    for r in jload(DATA / "snap_meteora.json", []):  # the snapshot's Meteora listing
        mints = (r["x_mint"], r["y_mint"])
        if any(m in LST_MINTS for m in mints) and SOL in mints and r["tvl"] > 20000:
            cls = "lst"
        elif {r["x_sym"], r["y_sym"]} - {"SOL", "USDC", "USDT"} <= LARGE:
            cls = "large"
        elif (r.get("launchpad") or any(m.endswith(LAUNCHPAD_SUFFIXES) for m in mints)) and r[
            "created"
        ] < BLIND_TS - 14 * 86400:
            cls = "memecoin"  # seeds: memecoin pools created at least two weeks before the blinding date
        else:
            continue
        seeds[r["address"]] = f"{cls} {r['x_sym']}-{r['y_sym']}"
    # more memecoin seeds: the 300 Meteora pools with the most fees in the last 24 h, launchpad tokens, created >2 weeks
    # before the blinding date (where DLMM "farmers" are today)
    path = DATA / "met_fee_top.json"
    top = jload(path)
    if top is None:
        top = http.get(f"{MET}/pools", {"page_size": 300, "sort_by": "fee_24h:desc", "filter_by": "tvl>5000"})["data"]
        jsave(path, top)
    for p in top:
        mints = (p["token_x"]["address"], p["token_y"]["address"])
        if (
            SOL in mints
            and (p.get("launchpad") or any(m.endswith(LAUNCHPAD_SUFFIXES) for m in mints))
            and p["created_at"] / 1000 < BLIND_TS - 14 * 86400
        ):
            seeds.setdefault(p["address"], f"memecoin {p['name']}")
    rng = random.Random(20261026)
    wallets = {}
    for pool, label in seeds.items():
        own = position_owners(http, pool)
        pick = sorted(own)
        rng.shuffle(pick)
        for w in pick[:OWNERS_PER_POOL]:
            wallets.setdefault(w, label)
        print(f"{label}: {len(own)} owners", flush=True)
    print(f"{len(wallets)} wallets", flush=True)
    for k, w in enumerate(sorted(wallets)):
        wallet_portfolio(http, w)
        if k % 50 == 0:
            print(f"  portfolios {k}/{len(wallets)}", flush=True)
    from concurrent.futures import ThreadPoolExecutor

    workers = [Http() for _ in range(6)]
    wl = sorted(wallets)
    with ThreadPoolExecutor(6) as ex:
        list(ex.map(lambda kw: wallet_open(workers[kw[0] % 6], kw[1]), enumerate(wl)))
    print("open positions fetched", flush=True)
    pools = {p["poolAddress"] for w in wallets for p in wallet_portfolio(http, w) + wallet_open(http, w)}
    todo = sorted(a for a in pools if not (DATA / "met_pool" / f"{a}.json").exists())
    print(f"{len(pools)} pools, {len(todo)} to look up (6 at a time)", flush=True)
    with ThreadPoolExecutor(6) as ex:
        for k, _ in enumerate(ex.map(lambda ka: met_pool_info(workers[ka[0] % 6], ka[1]), enumerate(todo))):
            if k % 500 == 0:
                print(f"  pools {k}/{len(todo)}", flush=True)
    # pump.fun coins in pools created within two weeks of the blinding date: check when they graduated
    for a in sorted(pools):
        info = met_pool_info(http, a)
        if info and BLIND_TS - 14 * 86400 <= info["created"] < BLIND_TS:
            for m in (info["x_mint"], info["y_mint"]):
                if m.endswith("pump"):
                    pump_graduation_ts(http, m)
    jsave(DATA / "lp_wallets.json", wallets)
    print("done")


# ----------------------------------------------------------------------------------------------------------- fee check
# Does the fee-share model earn what real positions earned? For closed positions in the two Meteora SOL-USDC pools of
# Part B (real ranges, deposits and claimed fees from Meteora's records), predict the fees from the same inputs Part B
# uses (5-minute volume, hourly LP fee rate, pool depth held at today's) and compare. actual/predicted ~1 means the
# depth denominator is right; ~2 would mean the pool's in-range liquidity is half of what Part B assumes.
FEECHECK_POOLS = ["5rCf1DM8LjKTw4YqhnoLcngyZYeNnQqztScTogYHAS6", "BGm1tav58oGcsQJehL9WXBFXF7D27vZsKefj4xJKD5Y"]


def pool_positions(http: Http, pool: str, wallet: str) -> list[dict]:
    path = DATA / "positions" / pool / f"{wallet}.json"
    d = jload(path)
    if d is None:
        d, page = [], 1
        while page <= 10:
            r = http.get(
                f"{MET}/positions/{pool}/pnl",
                {"user": wallet, "status": "closed", "page": page, "page_size": 100},
                ok404=True,
            )
            if not r:
                break
            d += r.get("positions", [])
            if not r.get("hasNext"):
                break
            page += 1
        jsave(path, d)
    return d


def feecheck(http: Http, n_owners: int = 80) -> None:
    sol = sim_inputs(http, "sol_usd", "orca", SOL_USD_POOL, None)
    print("\n=== fee-share check: fees real Meteora SOL-USDC positions earned vs what the Part B model predicts ===")
    for pool in FEECHECK_POOLS:
        P = sim_inputs(http, "sol_usd", "meteora", pool, sol["c"])
        own = sorted(position_owners(http, pool))
        random.Random(7).shuffle(own)
        rows = []
        for w in own[:n_owners]:
            for p in pool_positions(http, pool, w):
                if not p.get("createdAt") or not p.get("closedAt"):
                    continue
                t0, t1 = p["createdAt"], p["closedAt"]
                if t0 < WEEK0 or t1 > WEEK0 + N_WEEKS * WEEK or t1 - t0 < 3600:
                    continue
                dep = float(p["allTimeDeposits"]["total"]["usd"])
                fee = float(p["allTimeFees"]["total"]["usd"])
                pa, pb = float(p["minPrice"]), float(p["maxPrice"])
                if dep < 50 or not 0 < pa < pb:
                    continue
                i0, i1 = int((t0 - WEEK0) // BAR), int((t1 - WEEK0) // BAR)
                Pc = P["c"][i0]
                sa, sb, sp = math.sqrt(pa), math.sqrt(pb), math.sqrt(Pc)
                per_L = (2 * sp - sa - Pc / sb) if pa <= Pc <= pb else (Pc * (1 / sa - 1 / sb) if Pc < pa else sb - sa)
                L = dep / per_L
                h, low, c = P["h"][i0:i1], P["l"][i0:i1], P["c"][i0:i1]
                phi = np.where(
                    h > low,
                    np.clip((np.minimum(h, pb) - np.maximum(low, pa)) / np.maximum(h - low, 1e-300), 0, 1),
                    ((c >= pa) & (c <= pb)).astype(float),
                )
                do = L * np.sqrt(np.clip(c, pa, pb)) / 2
                pred = float(np.sum(P["v"][i0:i1] * P["fr"][i0:i1] * phi * do / (P["depth"][i0:i1] + do)))
                rows.append(
                    {
                        "dep": dep,
                        "fee": fee,
                        "pred": pred,
                        "width": math.log(pb / pa) / 2,
                        "days": (t1 - t0) / 86400,
                        "inrange": float(phi.mean()),
                    }
                )
        if not rows:
            print(f"  {pool[:6]}: no usable positions")
            continue
        act, pre = sum(r["fee"] for r in rows), sum(r["pred"] for r in rows)
        ratios = [r["fee"] / r["pred"] for r in rows if r["pred"] > 0.01]
        print(
            f"  {P['meta']['x_sym']}-{P['meta']['y_sym']} bin {round(P['tick'] * 1e4)}: {len(rows)} closed positions "
            f"(May 4 - Oct 25, >1 h, >$50) of {min(n_owners, len(own))} sampled owners; deposits "
            f"${sum(r['dep'] for r in rows) / 1e3:.0f}k; "
            f"fees actual ${act:,.0f} vs predicted ${pre:,.0f}: ratio {act / pre:.2f} (median per position "
            f"{np.median(ratios):.2f}, IQR {np.percentile(ratios, 25):.2f}-{np.percentile(ratios, 75):.2f}); "
            f"median half-width {np.median([r['width'] for r in rows]) * 100:.1f}%, median "
            f"{np.median([r['days'] for r in rows]):.1f} days"
        )
        for lo, hi in ((0, 0.01), (0.01, 0.05), (0.05, 10)):
            g = [r for r in rows if lo <= r["width"] < hi]
            if g:
                print(
                    f"    half-width {lo * 100:g}-{hi * 100:g}%: {len(g)} positions, actual/predicted "
                    f"{sum(r['fee'] for r in g) / max(sum(r['pred'] for r in g), 1e-9):.2f}"
                )


def cmd_snapshot(args):
    http = Http()
    path = DATA / "snapshot_raw.json"
    raw = jload(path)
    if raw is None:
        t_end = math.floor(time.time() / 300) * 300
        raw = {"t_end": t_end, "recs": snapshot(http)}
        jsave(path, raw)
        print(f"{len(raw['recs'])} pools listed", flush=True)
    if not (DATA / "snapshot.json").exists():
        recs = snapshot_finish(http, raw["recs"], raw["t_end"])
        jsave(DATA / "snapshot.json", {"t_end": raw["t_end"], "recs": recs})
        print(f"{len(recs)} pools measured", flush=True)
    print("PumpSwap cohort (graduated Oct 1-15), first week:", flush=True)
    jsave(DATA / "pump_cohort.json", pump_cohort(http))


# ----------------------------------------------------------------------------------------------------------- report
def boot_ci(x, n=20000, seed=7):
    x = np.asarray(x, float)
    rng = np.random.default_rng(seed)
    m = rng.choice(x, (n, len(x)), replace=True).mean(1)
    return np.percentile(m, [2.5, 97.5])


def best_share(x, k=2):
    x = np.asarray(x, float)
    tot = x.sum()
    return float(np.sort(x)[::-1][:k].sum() / tot) if tot > 0 else float("nan")


def max_drawdown(x):
    cum = np.concatenate([[0.0], np.cumsum(x)])
    return float((np.maximum.accumulate(cum) - cum).max())


def report_part_a():
    snap = jload(DATA / "snapshot.json")
    if not snap:
        print("Part A: no snapshot")
        return
    recs = [r for r in snap["recs"] if np.isfinite(r.get("R", np.nan)) and r["n_candles"] >= 300]
    t_end = datetime.fromtimestamp(snap["t_end"], timezone.utc)
    # classes again with the final classifier, and the blinding rule again (a pump.fun coin named "BTC" was first
    # classed as a large token by its symbol)
    sol_usd = next((r["x_usd"] for r in recs if r["x_mint"] == SOL), None) or next(
        r["y_usd"] for r in recs if r["y_mint"] == SOL
    )
    keep = []
    for r in recs:
        r["cls"] = classify(r, sol_usd)
        if r["cls"] in ("memecoin", "other") and not r.get("created"):
            g = (jload(DATA / "gt_pool" / f"{r['address']}.json") or {}).get("attributes", {}).get("pool_created_at")
            r["created"] = datetime.fromisoformat(g.replace("Z", "+00:00")).timestamp() if g else None
        if r["cls"] == "other" and (r["created"] or BLIND_TS) >= BLIND_TS:
            continue  # unclassified tokens in pools from the blinding date on may be new memecoins: left out
        if r["cls"] == "memecoin":
            if not r.get("created") or r["created"] >= BLIND_TS:
                continue
            # as in Part C: a pump.fun coin's graduation is checked when its pool is less than 2 weeks older than the
            # blinding date (a pool older than that belongs to a coin that graduated long before)
            if r["created"] >= BLIND_TS - 14 * 86400 and any(
                m.endswith("pump") and (jload(DATA / "grad" / f"{m}.json", {"ts": None})["ts"] or BLIND_TS) >= BLIND_TS
                for m in (r["x_mint"], r["y_mint"])
            ):
                continue
        keep.append(r)
    recs = keep
    # stable and LST pairs: their fair value is a slow rate, prints around it are noise the LP earns on (as in Part B):
    # the variance is that of the one-day median, not of the pool's closes
    for r in recs:
        if r["cls"] in ("lst", "stable"):
            cs = jload(DATA / "gt" / f"{r['address']}_5m.json", [])
            x = np.array([c[4] for c in cs if snap["t_end"] - 7 * 86400 <= c[0] < snap["t_end"] and c[4] > 0])
            if len(x) > 300:
                r["rv_day"] = float(np.sum(np.diff(np.log(_cmedian(x, 289))) ** 2)) / 7
                r["lvr_on_depth_day"] = r["rv_day"] / 2
                r["R"] = r["fee_on_depth_day"] / r["lvr_on_depth_day"] if r["rv_day"] > 0 else float("inf")
    print(
        f"\n=== Part A: fee income vs loss-versus-rebalancing per unit of in-range liquidity "
        f"(7 days to {t_end:%Y-%m-%d %H:%M} UTC) ==="
    )
    print(
        "R = LP fees / (realized variance/2 x depth at the current price). R > 1: in-range LPs beat LVR before costs."
    )
    print(
        f"{'class':9s} {'pools':>5s} {'R median':>8s} {'R pooled':>8s} {'R>1':>5s} {'fee/TVL/day':>11s} "
        f"{'depth/TVL':>9s} {'sigma/day':>9s}"
    )
    order = ["sol_usd", "lst", "stable", "large", "memecoin", "other"]
    for cls in order:
        rs = [r for r in recs if r["cls"] == cls]
        if not rs:
            continue
        R = np.array([r["R"] for r in rs])
        pooled = sum(r["fee_on_depth_day"] * r["depth_usd"] for r in rs) / sum(
            r["lvr_on_depth_day"] * r["depth_usd"] for r in rs
        )
        print(
            f"{cls:9s} {len(rs):5d} {np.median(R):8.2f} {pooled:8.2f} {np.mean(R > 1) * 100:4.0f}% "
            f"{np.median([r['fee_tvl_day'] for r in rs]) * 100:10.3f}% {np.median([r['conc'] for r in rs]):9.1f} "
            f"{np.median([math.sqrt(r['rv_day']) for r in rs]) * 100:8.2f}%"
        )
    print("\nby DEX within the main classes (median R, pools):")
    for cls in order:
        for dex in ("orca", "raydium", "meteora", "pumpswap"):
            rs = [r for r in recs if r["cls"] == cls and r["dex"] == dex]
            if rs:
                print(
                    f"  {cls:9s} {dex:8s} {len(rs):3d} pools  R median {np.median([r['R'] for r in rs]):6.2f}  "
                    f"fee/TVL/day median {np.median([r['fee_tvl_day'] for r in rs]) * 100:.3f}%"
                )
    print("\nevery pool (TVL > $50k), by class then R:")
    print(
        f"  {'class':9s} {'dex':8s} {'pair':22s} {'fee':>6s} {'TVL $k':>8s} {'fee/TVL/d':>9s} {'depth/TVL':>9s} "
        f"{'sig/day':>7s} {'R':>6s} {'vol GT/API':>10s}"
    )
    for r in sorted(recs, key=lambda r: (order.index(r["cls"]) if r["cls"] in order else 9, -r["R"])):
        if r["tvl"] < 50000:
            continue
        pair = f"{r['x_sym'][:10]}-{r['y_sym'][:10]}"
        vr = r["vol7d_gt"] / r["vol7d_api"] if r.get("vol7d_api") else float("nan")
        print(
            f"  {r['cls']:9s} {r['dex']:8s} {pair:22s} {r['fee_rate'] * 100:5.2f}% {r['tvl'] / 1e3:8.0f} "
            f"{r['fee_tvl_day'] * 100:8.3f}% {r['conc']:9.1f} {math.sqrt(r['rv_day']) * 100:6.2f}% {r['R']:6.2f} "
            f"{vr:10.2f}"
        )
    raw = [r for r in recs if np.isfinite(r.get("rv_day_raw", np.nan)) and r["rv_day"] > 0]
    if raw:
        print(
            f"\nvariance from raw closes / despiked closes, median over pools: "
            f"{np.median([r['rv_day_raw'] / r['rv_day'] for r in raw]):.2f} (LSTs: "
            f"{np.median([r['rv_day_raw'] / r['rv_day'] for r in raw if r['cls'] == 'lst'] or [np.nan]):.2f})"
        )
    coh = jload(DATA / "pump_cohort.json", [])
    if coh:
        c = Counter((r["fee_bps"]["lp_bps"], r["fee_bps"]["protocol_bps"], r["fee_bps"]["creator_bps"]) for r in coh)
        print(
            f"\nPumpSwap, recently graduated pump.fun coins (graduated Oct 1-15), first 7 days from graduation + 1 h, "
            f"{len(coh)} pools (a full-range LP; per unit of LP capital):"
        )
        print(
            "  fees read from swap events (lp, protocol, creator bps): "
            + ", ".join(f"{k}: {v}" for k, v in c.most_common())
        )
        R = np.array([r["R"] for r in coh])
        print(
            f"  fee yield 7d median {np.median([r['fee_yield_7d'] for r in coh]) * 100:.2f}%, LVR 7d median "
            f"{np.median([r['lvr_7d'] for r in coh]) * 100:.2f}%, R median {np.median(R):.2f}, R > 1 in "
            f"{np.mean(R > 1) * 100:.0f}%; sigma/day median {np.median([r['sigma_day'] for r in coh]) * 100:.0f}%"
        )
        net = np.array([r["fee_yield_7d"] - r["lvr_7d"] for r in coh])
        unh = np.array([r["lp_unhedged_7d"] for r in coh])
        hold = np.array([r["hold_sol_7d"] for r in coh])
        print(
            f"  hedged net (fees - LVR) 7d: mean {net.mean() * 100:+.2f}%, median {np.median(net) * 100:+.2f}%; "
            f"unhedged LP vs keeping SOL: mean {unh.mean() * 100:+.1f}%, median {np.median(unh) * 100:+.1f}%, "
            f"worst {unh.min() * 100:+.0f}% (holding the coin instead: mean {hold.mean() * 100:+.0f}%, median "
            f"{np.median(hold) * 100:+.0f}%)"
        )


def signature_check(http: Http, t_end: float):
    """Realized variance per day at 1/5/15/60-minute sampling over 3 days: does 5-minute sampling miss variance
    (and so understate LVR)? Uses 1-minute candles of SOL-USDC (Orca) and JitoSOL-SOL (Orca)."""
    print("\nsampling check, realized sigma per day over the last 3 days at 1 / 5 / 15 / 60-minute sampling:")
    for addr, label in (
        (SOL_USD_POOL, "SOL-USDC Orca"),
        ("Hp53XEtt4S8SvPCXarsLSdGfZBuUr5mMmZmX2DRNXQKp", "JitoSOL-SOL Orca"),
    ):
        t0 = t_end - 3 * 86400
        cs = gt_ohlcv(http, addr, t0 - 120, t_end, agg=1)
        n = int((t_end - t0) // 60)
        closes = np.full(n, np.nan)
        for r in cs:
            i = int((r[0] - t0) // 60)
            if 0 <= i < n:
                closes[i] = r[4]
        last = closes[~np.isnan(closes)][0]
        for i in range(n):
            if np.isnan(closes[i]):
                closes[i] = last
            last = closes[i]
        out = []
        for k in (1, 5, 15, 60):
            lp = np.log(closes[::k])
            out.append(math.sqrt(np.sum(np.diff(lp) ** 2) / 3))
        print(f"  {label:18s} " + "  ".join(f"{k:2d}m {s * 100:.3f}%" for k, s in zip((1, 5, 15, 60), out)))


def run_sims(http: Http):
    LN = lanes()
    sol = sim_inputs(http, "sol_usd", "orca", SOL_USD_POOL, None)
    out = []
    for cls, dex, addr, label in SIM_POOLS:
        path = DATA / "sim" / f"{addr}.npz"
        P = sol if addr == SOL_USD_POOL else sim_inputs(http, cls, dex, addr, sol["c"])
        if path.exists():
            z = np.load(path)
            acc = {k: z[k] for k in z.files}
        else:
            t = time.time()
            acc = simulate(P, LN)
            path.parent.mkdir(parents=True, exist_ok=True)
            np.savez_compressed(path, **acc)
            print(f"  simulated {label} in {time.time() - t:.0f} s", flush=True)
        R, fee_w, lvr_w = pool_weekly_R(P, parts=True)
        hold = np.array(
            [
                P["c"][(((P["t"] - WEEK0) // WEEK) == k)][-1] / P["o"][(((P["t"] - WEEK0) // WEEK) == k)][0] - 1
                for k in range(N_WEEKS)
            ]
        )
        out.append(
            {
                "cls": cls,
                "label": label,
                "addr": addr,
                "acc": acc,
                "R": R,
                "fee_w": fee_w,
                "lvr_w": lvr_w,
                "tvl_hist": P["tvl_hist"],
                "hold": hold,
                "base_is_sol": P["base"] == SOL,
            }
        )
    return LN, out


def report_part_b(http: Http):
    LN, sims = run_sims(http)
    rows = LN["rows"]
    tr, te = np.arange(N_TRAIN), np.arange(N_TRAIN, N_WEEKS)
    print(
        "\n=== Part B: simulated positions, 5-minute bars, weeks from "
        f"{datetime.fromtimestamp(WEEK0, timezone.utc):%Y-%m-%d}; "
        f"train = weeks 1-{N_TRAIN}, test = weeks {N_TRAIN + 1}-{N_WEEKS} ==="
    )
    print(
        f"variants per class: {len(WIDTHS)} widths x {len(DELAYS_H)} rebalance rules = {len(WIDTHS) * len(DELAYS_H)}, "
        f"chosen on train at 5 SOL, realistic costs; sizes {SIZES} SOL and a cost stress reported for the chosen one"
    )
    print("\npool-level fee/LVR ratio R by week (median over weeks), and data notes:")
    for s in sims:
        print(
            f"  {s['label']:26s} R train {np.median(s['R'][tr]):5.2f}  test {np.median(s['R'][te]):5.2f}  "
            f"(min {s['R'].min():5.2f}, max {s['R'].max():5.2f})  TVL history: "
            f"{'DefiLlama' if s['tvl_hist'] else 'none (depth held at today)'}"
        )
    key = {r: j for j, r in enumerate(rows)}
    verdicts = {}
    for cls in ("sol_usd", "lst", "large"):
        group = [s for s in sims if s["cls"] == cls]
        if not group:
            continue
        print(f"\n--- class {cls}: {', '.join(s['label'] for s in group)}")
        score = {}
        for w in WIDTHS:
            for d in DELAYS_H:
                j = key[(w, d, 5.0, "realistic")]
                wk = np.mean([s["acc"]["net"][j] for s in group], axis=0)
                score[(w, d)] = wk
        ranked = sorted(score, key=lambda k: -score[k][tr].mean())
        print(
            "  top 5 on train (mean weekly net, % of capital, 5 SOL):  "
            + "; ".join(
                f"±{w * 100:g}% {('weekly' if d is None else f'{d}h')}: {score[(w, d)][tr].mean() * 100:+.3f}%"
                for w, d in ranked[:5]
            )
        )
        print(
            "  worst on train: "
            + "; ".join(
                f"±{w * 100:g}% {('weekly' if d is None else f'{d}h')}: {score[(w, d)][tr].mean() * 100:+.3f}%"
                for w, d in ranked[-3:]
            )
        )
        n_pos_tr = sum(score[k][tr].mean() > 0 for k in score)
        n_pos_te = sum(score[k][te].mean() > 0 for k in score)
        print(f"  variants with a positive mean: train {n_pos_tr}/{len(score)}, test {n_pos_te}/{len(score)}")
        w, d = ranked[0]
        print(
            f"  CHOSEN on train: ±{w * 100:g}%, re-center {'weekly only' if d is None else f'after {d} h out of range'}"
        )
        res = {}
        for size in SIZES:
            for cost in TX_SOL:
                j = key[(w, d, size, cost)]
                net = np.mean([s["acc"]["net"][j] for s in group], axis=0)
                res[(size, cost)] = net
        j5 = key[(w, d, 5.0, "realistic")]
        for name, arr in (("train", tr), ("test", te)):
            x = res[(5.0, "realistic")][arr]
            lo, hi = boot_ci(x)
            print(
                f"  {name:5s} mean weekly net {x.mean() * 100:+.3f}% (95% CI {lo * 100:+.3f}% to {hi * 100:+.3f}%), "
                f"weeks positive {np.mean(x > 0) * 100:.0f}%, worst week {x.min() * 100:+.2f}%, "
                f"best-2-weeks share of profit {best_share(x):.2f}, max drawdown {max_drawdown(x) * 100:.2f}%"
            )
        x_te = res[(5.0, "realistic")][te]
        fee = np.mean([s["acc"]["fee"][j5] for s in group], axis=0)[te] / 5
        inc = np.mean([s["acc"]["inc"][j5] for s in group], axis=0)[te] / 5
        cost = np.mean([s["acc"]["cost"][j5] for s in group], axis=0)[te] / 5
        reb = np.mean([s["acc"]["reb"][j5] for s in group], axis=0)[te]
        inr = np.mean([s["acc"]["inrange"][j5] for s in group], axis=0)[te]
        print(
            f"  test decomposition per week: fees {fee.mean() * 100:+.3f}%, LVR {inc.mean() * 100:+.3f}%, "
            f"costs {-cost.mean() * 100:+.3f}%; {reb.mean():.1f} rebalances/week, in range {inr.mean() * 100:.0f}% "
            "of the time"
        )
        for size in SIZES:
            for cost_k in TX_SOL:
                x = res[(size, cost_k)][te]
                lo, hi = boot_ci(x)
                print(
                    f"    {size:4.0f} SOL, {cost_k:9s} costs: test {x.mean() * 100:+.3f}%/week = "
                    f"{x.mean() * size * 52 / 12:+.4f} SOL/month (95% CI {lo * size * 52 / 12:+.4f} to "
                    f"{hi * size * 52 / 12:+.4f})"
                )
        for dk, nm in (("net_d05", "pool depth half (fees ~2x)"), ("net_d2", "pool depth double")):
            x = np.mean([s["acc"][dk][j5] for s in group], axis=0)
            print(f"    sensitivity, {nm}: train {x[tr].mean() * 100:+.3f}%/week, test {x[te].mean() * 100:+.3f}%/week")
        rw = np.mean([s["acc"]["net_raw"][j5] for s in group], axis=0)
        print(
            "    sensitivity, raw 5-minute closes as the market price (no despiking; LSTs not valued at the day's "
            "median): "
            f"train {rw[tr].mean() * 100:+.3f}%/week, test {rw[te].mean() * 100:+.3f}%/week"
        )
        vh = np.mean([s["acc"]["vs_hodl"][j5] for s in group], axis=0)
        lo_, hi_ = boot_ci(vh[te])
        print(
            f"    vs holding each week's starting mix (fees + impermanent loss, all costs; a once-a-week hedge, so "
            f"short-term mean reversion can't inflate the loss): train {vh[tr].mean() * 100:+.3f}%, test "
            f"{vh[te].mean() * 100:+.3f}%/week (95% CI {lo_ * 100:+.3f}% to {hi_ * 100:+.3f}%)"
        )
        unh = np.mean([s["acc"]["unhedged"][j5] for s in group], axis=0)
        print(
            f"    unhedged (what the SOL balance does, vs keeping SOL): test mean {unh[te].mean() * 100:+.2f}%/week, "
            f"worst week {unh[te].min() * 100:+.2f}%, whole period worst {unh.min() * 100:+.2f}%"
        )
        if cls == "lst":
            hold = np.mean([s["hold"] for s in group], axis=0)
            print(
                f"    holding the LST instead (vs SOL): {hold[te].mean() * 100:+.3f}%/week on test; "
                f"LP unhedged minus LST holding {(unh[te] - hold[te]).mean() * 100:+.3f}%/week"
            )
        for s in group:
            x = s["acc"]["net"][j5]
            print(
                f"    {s['label']:26s} train {x[tr].mean() * 100:+.3f}%  test {x[te].mean() * 100:+.3f}%/week  "
                f"(fees {s['acc']['fee'][j5][te].mean() / 5 * 100:.3f}%, LVR "
                f"{s['acc']['inc'][j5][te].mean() / 5 * 100:+.3f}%)"
            )
        # the best variant in hindsight on test, to show what selection can and cannot find
        bt = max(score, key=lambda k: score[k][te].mean())
        print(
            f"  hindsight best on test: ±{bt[0] * 100:g}% {('weekly' if bt[1] is None else f'{bt[1]}h')}: "
            f"{score[bt][te].mean() * 100:+.3f}%/week (train {score[bt][tr].mean() * 100:+.3f}%)"
        )
        verdicts[cls] = (w, d, x_te.mean())
    # A pool-picking rule instead of a class: LP a pool in a week only if its own fee/LVR ratio over the previous four
    # weeks was above a threshold fixed in advance (1.0 and 1.2), ±25% range re-centered after 24 h out (the large-class
    # train choice). Walk-forward: each week uses only earlier weeks. Volatile pools only (the LST pays nothing).
    print("\n--- walk-forward pool picking: LP a pool next week if its R over the last 4 weeks > threshold")
    j = key[(0.25, 24, 5.0, "realistic")]
    vol = [s for s in sims if s["cls"] != "lst"]
    for thr in (1.0, 1.2):
        for name, arr in (("train", range(4, N_TRAIN)), ("test", range(N_TRAIN, N_WEEKS))):
            picks, who = [], Counter()
            weekly, weekly_d2, weekly_raw, weekly_vh = [], [], [], []
            for k in arr:
                chosen = [
                    s for s in vol if np.sum(s["fee_w"][k - 4 : k]) / max(np.sum(s["lvr_w"][k - 4 : k]), 1e-300) > thr
                ]
                picks += [s["acc"]["net"][j][k] for s in chosen]
                who.update(s["label"].split(" ")[0] for s in chosen)
                vals = {
                    key_: np.mean([s["acc"][key_][j][k] for s in chosen]) if chosen else 0.0
                    for key_ in ("net", "net_d2", "net_raw", "vs_hodl")
                }
                weekly.append(vals["net"])
                weekly_d2.append(vals["net_d2"])
                weekly_raw.append(vals["net_raw"])
                weekly_vh.append(vals["vs_hodl"])
            weekly = np.array(weekly)
            lo, hi = boot_ci(weekly)
            print(
                f"  R > {thr}: {name:5s} {len(picks):3d} pool-weeks picked, mean "
                f"{np.mean(picks) * 100 if picks else float('nan'):+.3f}% "
                f"a pool-week; portfolio {weekly.mean() * 100:+.3f}%/week (95% CI {lo * 100:+.3f}% to "
                f"{hi * 100:+.3f}%), "
                f"best-2-weeks share {best_share(weekly):.2f}; depth doubled {np.mean(weekly_d2) * 100:+.3f}%, raw "
                "closes "
                f"{np.mean(weekly_raw) * 100:+.3f}%, vs holding the mix {np.mean(weekly_vh) * 100:+.3f}%; picked: "
                f"{dict(who)}"
            )
    rt = np.array([np.median(s["R"][tr]) for s in vol])
    rs_ = np.array([np.median(s["R"][te]) for s in vol])

    def rank(a):
        return np.argsort(np.argsort(a))

    print(
        f"  pool R, train vs test, rank correlation over {len(vol)} pools: "
        f"{np.corrcoef(rank(rt), rank(rs_))[0, 1]:+.2f}"
    )
    bonk = [s for s in vol if s["label"].startswith("BONK")]
    for s in bonk:  # the one pool positive in both halves: how robust is it?
        jb = key[(0.25, 24, 5.0, "realistic")]
        x = s["acc"]["net"][jb]
        print(
            f"  {s['label']} at ±25%/24h: weeks positive {np.mean(x > 0) * 100:.0f}%, best-2-weeks share of all 25 "
            "weeks "
            f"{best_share(x):.2f}, depth doubled {s['acc']['net_d2'][jb].mean() * 100:+.3f}%/week, raw closes "
            f"{s['acc']['net_raw'][jb].mean() * 100:+.3f}%/week, unhedged worst week "
            f"{s['acc']['unhedged'][jb].min() * 100:+.2f}%"
        )
    return verdicts


def report_part_c(http: Http):
    wallets = jload(DATA / "lp_wallets.json")
    if not wallets:
        print("\nPart C: no data")
        return
    sol_usd = jup_prices(http, [SOL])[SOL]

    def pool_cls(addr):
        info = met_pool_info(http, addr)
        if not info or info["x_usd"] is None or info["y_usd"] is None:
            return None, info
        cls = classify(
            {k: info[k] for k in ("x_mint", "y_mint", "x_sym", "y_sym", "x_usd", "y_usd", "launchpad")}, sol_usd
        )
        if cls == "memecoin":
            if info["created"] >= BLIND_TS:
                return None, info
            if info["created"] >= BLIND_TS - 14 * 86400 and any(
                m.endswith("pump") and (jload(DATA / "grad" / f"{m}.json", {"ts": None})["ts"] or BLIND_TS) >= BLIND_TS
                for m in (info["x_mint"], info["y_mint"])
            ):
                return None, info
        return cls, info

    rows, opens = [], []
    for w, seed in wallets.items():
        for p in wallet_open(http, w):
            cls, info = pool_cls(p["poolAddress"])
            if cls is None or SOL not in (info["x_mint"], info["y_mint"]) or float(p.get("totalDepositSol") or 0) <= 0:
                continue
            opens.append(
                {
                    "cls": cls,
                    "wallet": w,
                    "dep_sol": float(p["totalDepositSol"]),
                    "pnl_sol": float(p["pnlSol"]),
                    "out": bool(p.get("outOfRange")),
                }
            )
        for p in wallet_portfolio(http, w):
            cls, info = pool_cls(p["poolAddress"])
            if cls is None:
                continue

            def f(k, p=p):
                return float(p.get(k) or 0)

            dep, wd, fee = f("totalDeposit"), f("totalWithdrawal"), f("totalFee")
            if dep < 10:
                continue
            sol_side = SOL in (info["x_mint"], info["y_mint"])
            other = "X" if info["y_mint"] == SOL else "Y"
            # selling the other token back to SOL costs about the pool's base fee
            unwind = f(f"totalWithdrawalToken{other}Sol") * info["base_fee"] / 100 if sol_side else 0.0

            # LP vs holding the deposited tokens, at the prices of the withdrawals (fees valued the same way)
            def px(side):
                amt = f(f"totalWithdrawalToken{side}") + f(f"totalFeeToken{side}")
                usd = f(f"totalWithdrawalToken{side}Usd") + f(f"totalFeeToken{side}Usd")
                return usd / amt if amt > 0 else None

            pxx, pyy = px("X"), px("Y")
            hodl = None
            if (pxx is not None or f("totalDepositTokenX") == 0) and (pyy is not None or f("totalDepositTokenY") == 0):
                hodl = f("totalDepositTokenX") * (pxx or 0) + f("totalDepositTokenY") * (pyy or 0)
            rows.append(
                {
                    "cls": cls,
                    "seed": seed,
                    "wallet": w,
                    "pool": p["poolAddress"],
                    "dep": dep,
                    "wd": wd,
                    "fee": fee,
                    "pnl_usd": f("pnlUsd"),
                    "dep_sol": f("totalDepositSol"),
                    "pnl_sol": f("pnlSol") if sol_side else None,
                    "unwind_sol": unwind,
                    "fee_sol": f("totalFeeSol"),
                    "vs_hodl": (wd + fee) / hodl - 1 if hodl else None,
                    "n": p.get("totalPositions"),
                    "bin_step": info["bin_step"],
                }
            )
    print(
        f"\n=== Part C: what real Meteora DLMM LPs got (last 180 days; {len(wallets)} wallets with an open position "
        f"today in a seed pool; per-pool totals, so deposits count every re-deposit) ==="
    )
    print("closed positions:")
    print(
        f"  {'class':9s} {'wallet-pools':>12s} {'deposits SOL':>12s} {'fees/dep':>8s} {'LP vs hold':>10s} {'>0':>4s} "
        f"{'P&L SOL':>8s} {'>0':>4s} {'after unwind':>12s}  under 30 SOL deposits: P&L SOL after unwind (n)"
    )
    for cls in ("sol_usd", "lst", "stable", "large", "memecoin", "other"):
        rs = [r for r in rows if r["cls"] == cls]
        if not rs:
            continue
        h = [r for r in rs if r["vs_hodl"] is not None]
        vh = sum(r["vs_hodl"] * r["dep"] for r in h) / sum(r["dep"] for r in h) if h else float("nan")
        sp = [r for r in rs if r["pnl_sol"] is not None and r["dep_sol"] > 0]
        dsol = sum(r["dep_sol"] for r in sp)
        ps = sum(r["pnl_sol"] for r in sp) / dsol if sp else float("nan")
        pu = sum(r["pnl_sol"] - r["unwind_sol"] for r in sp) / dsol if sp else float("nan")
        small = [r for r in sp if r["dep_sol"] < 30]
        su = (
            sum(r["pnl_sol"] - r["unwind_sol"] for r in small) / sum(r["dep_sol"] for r in small)
            if small
            else float("nan")
        )
        print(
            f"  {cls:9s} {len(rs):12d} {dsol:12.0f} "
            f"{sum(r['fee'] for r in rs) / sum(r['dep'] for r in rs) * 100:7.2f}% "
            f"{vh * 100:+9.2f}% {np.mean([r['vs_hodl'] > 0 for r in h]) * 100 if h else float('nan'):3.0f}% "
            f"{ps * 100:+7.2f}% {np.mean([r['pnl_sol'] > 0 for r in sp]) * 100 if sp else float('nan'):3.0f}% "
            f"{pu * 100:+11.2f}%  {su * 100:+.2f}% ({len(small)})"
        )
    print(
        "closed positions by size (SOL deposited per wallet and pool): P&L in SOL after unwind / deposits, "
        "fees / deposits, share ahead"
    )
    for cls in ("sol_usd", "large", "memecoin", "other"):
        sp = [r for r in rows if r["cls"] == cls and r["pnl_sol"] is not None and r["dep_sol"] > 0]
        cells = []
        for lo, hi in ((0, 1), (1, 5), (5, 30), (30, 300), (300, 1e12)):
            g = [r for r in sp if lo <= r["dep_sol"] < hi]
            if g:
                d = sum(r["dep_sol"] for r in g)
                cells.append(
                    f"{lo:g}-{hi:g}: {sum(r['pnl_sol'] - r['unwind_sol'] for r in g) / d * 100:+.2f}% "
                    f"(fees {sum(r['fee_sol'] for r in g) / d * 100:.1f}%, "
                    f"{np.mean([r['pnl_sol'] - r['unwind_sol'] > 0 for r in g]) * 100:.0f}%, n {len(g)})"
                )
        print(f"  {cls:9s} " + "; ".join(c.replace("1e+12", "+") for c in cells))
    print("still open today (Meteora's valuation at today's prices; SOL pairs):")
    for cls in ("sol_usd", "lst", "large", "memecoin", "other"):
        os_ = [r for r in opens if r["cls"] == cls]
        if os_:
            d = sum(r["dep_sol"] for r in os_)
            print(
                f"  {cls:9s} {len(os_):5d} wallet-pools, deposits {d:9.0f} SOL, P&L "
                f"{sum(r['pnl_sol'] for r in os_) / d * 100:+7.2f}%, "
                f"out of range {np.mean([r['out'] for r in os_]) * 100:.0f}%"
            )
    print("closed + open, P&L in SOL after unwind, SOL pairs:")
    for cls in ("sol_usd", "large", "memecoin", "other"):
        sp = [r for r in rows if r["cls"] == cls and r["pnl_sol"] is not None]
        os_ = [r for r in opens if r["cls"] == cls]
        d = sum(r["dep_sol"] for r in sp) + sum(r["dep_sol"] for r in os_)
        if d > 0:
            p = sum(r["pnl_sol"] - r["unwind_sol"] for r in sp) + sum(r["pnl_sol"] for r in os_)
            print(f"  {cls:9s} {p / d * 100:+.2f}% of deposits ({p:+.0f} SOL on {d:.0f} SOL)")
    # per wallet, all SOL-pair pools together
    by_w = defaultdict(lambda: [0.0, 0.0])
    for r in rows:
        if r["pnl_sol"] is not None:
            by_w[r["wallet"]][0] += r["pnl_sol"] - r["unwind_sol"]
            by_w[r["wallet"]][1] += r["dep_sol"]
    for r in opens:
        by_w[r["wallet"]][0] += r["pnl_sol"]
        by_w[r["wallet"]][1] += r["dep_sol"]
    rets = np.array([p / d for p, d in by_w.values() if d > 0.5])
    small = np.array([p / d for p, d in by_w.values() if 0.5 < d < 100])
    print(
        f"per wallet (closed + open, SOL pairs, after unwind): {len(rets)} wallets, {np.mean(rets > 0) * 100:.0f}% "
        "ahead, "
        f"median {np.median(rets) * 100:+.2f}% of deposits; wallets with under 100 SOL of deposits: {len(small)}, "
        f"{np.mean(small > 0) * 100:.0f}% ahead, median {np.median(small) * 100:+.2f}%"
    )
    jsave(DATA / "partc_rows.json", rows)


def cmd_report(args):
    http = Http()
    parts = args.parts or "abcd"
    if "a" in parts:
        report_part_a()
        snap = jload(DATA / "snapshot.json")
        if snap:
            signature_check(http, snap["t_end"])
    if "b" in parts:
        report_part_b(http)
    if "c" in parts:
        report_part_c(http)
    if "d" in parts:
        feecheck(http)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("snapshot", help="Part A data: pools across classes, depth now, 7-day fees and variance")
    sub.add_parser(
        "simdata", help="Part B data: 25 weeks of 5-minute candles, fee rates and TVL for the simulated pools"
    )
    sub.add_parser("lpdata", help="Part C data: real Meteora LP wallets and their closed positions")
    rp = sub.add_parser("report", help="all results from the saved data")
    rp.add_argument("parts", nargs="?", help="any of a, b, c (default all)")
    args = ap.parse_args()
    {"snapshot": cmd_snapshot, "simdata": cmd_simdata, "lpdata": cmd_lpdata, "report": cmd_report}[args.cmd](args)


if __name__ == "__main__":
    main()
