"""Jackpot days: what drives the day-to-day swings in BOOST's rate of big winners? (Oct 26)

BOOST's profit is ~1 buy in 13 at +100% or more, and on F (research/shadow_oct16.csv, Oct 2-16) those jackpots cluster
by day (research/TAILS_OCT26.md). F's 13 days are too few to look for what makes a jackpot-rich day. This builds an
87-day panel of every-graduate behaviour before the blind period, validates a day-level jackpot-rate proxy against F,
and tests a pre-specified list of day-level drivers out of sample. The plain-English write-up is
research/JACKPOT_DAYS_OCT26.md.

DATA (blinding: nothing at or after 2026-10-17 00:00 UTC is read; the loader refuses a candle at or after it)
  - Graduations: every signature of pump.fun's main migration wallet (day_after_study's MIGRATOR; it signs ~3 in 4
    migrations), paged BACKWARDS from an Oct 16 22:19 migration to Jul 14 (public Solana RPC): 57,659 in the panel,
    Jul 22 (BOOST's first whole day) - Oct 16. Per UTC day a fixed random order (seed: the day); 19,020 read as
    transactions (mint, quote) and their curves' Mayhem flag (byte 81, read now; flagged coins dump to ~0.000x at
    once, checked on 8 July/August ones), round-robin over days.
  - Prices: GeckoTerminal 1-minute candles (SOL per token) of each SOL-quoted, non-Mayhem coin's canonical PumpSwap
    pool, g-2 min to g+10 min (day_after_study's downloads reused where the same coin came up). 2,653 coins, 30-31 a
    day on 87 days; all had candles; the first candle opens at a median 1.00-1.01x GRAD_PRICE_SOL in every month.
  - Market (cut at Oct 16): Binance's public data API (SOLUSDT, BTCUSDT daily and hourly), DefiLlama's pump.fun daily
    revenue (the API returns the whole series; anything from Oct 17 is dropped on download); launches a day from
    pump.fun's mint authority (it signs every create): the 1,000 creates before the migration nearest 02, 06 ... 22
    UTC, rate = 1,000 / their time span, a day = the mean of six rates.
  - F: tail_study's ALL / FIXED population (957 daytime rule buys on Oct 2-14, audited costs, 75 jackpots).
  NOT reachable: pump.fun's own APIs (a Cloudflare challenge from this network; not routed around). GeckoTerminal
  allowed ~8-15 requests a minute, not 30, which set the panel's 30 coins a day (STOPPING below).

PRE-SPECIFIED (written before any outcome was computed; the market series had been downloaded, not analysed)
  OUTCOME: a UTC day's jackpot-rate proxy = the share of its sampled graduates (SOL-quoted, not Mayhem) whose price at
    g+300 s (the last 1-min close at or before it, followup.summarize's rule) is 2x+ the graduation price
    (GRAD_PRICE_SOL). Days with fewer than 30 priced coins are dropped. Secondary (descriptive only): the 1.8x line;
    the daily mean of ln x5.
  VALIDATION on F's days (Oct 2-14): the proxy against F's own daily jackpot rate, Pearson and Spearman over the 13
    days, with the proxy with and without F's own coins; coin by coin on F's bought graduates with candles (F's
    jackpot flag against x5 >= 2.0 / 1.8).
  DRIVERS (11; for day d): 1 SOL's return on d-1; 2 SOL's realised volatility on d-1 (24 hourly log returns);
    3 BTC's return on d-1; 4 BTC's volatility on d-1; 5 pump.fun's revenue on d-1, ln minus the mean ln of d-8..d-2;
    6 launches on d-1, the same transform; 7 graduations on d-1 (the main wallet's migrations), the same; 8 weekday;
    9 the buyback in USD (SOL's open on d x 17.58); 10 weekend or US holiday (Sat, Sun, Sep 7); 11 persistence (the
    proxy on d-1).
  TESTS: OLS of the day's proxy (points) on the standardised driver, Newey-West standard errors (lag 7); weekday a
    Wald chi2(6) (CHANGED before the final data, on a dry run with ~4 coins a day: the HAC Wald on 6 dummies over the
    36 test days gave p 0.000 on noise, so weekday uses the classical one-way F test). Train Jul 22 - Sep 10, test
    Sep 11 - Oct 16. A driver SURVIVES only if: train p < 0.10 (a lenient screen), then on the test half the slope has
    the train's sign with one-sided p < 0.05 after Holm over the screened drivers, and the train fit beats the train
    mean out of sample (R2_oos > 0). Also reported for all 11: the full-panel slope (points of the proxy a standard
    deviation of the driver) with its 95% interval, Holm-adjusted p and a circular-shift permutation p.
  STOPPING (fixed at 16:20 UTC Oct 26, with ~16 coins a day downloaded and no outcome looked at since the dry run):
    the download stops when every panel day has 30 priced coins (MIN_N), whatever the results. Done 18:30 UTC.

RESULTS (Oct 26; deterministic)
  THE PROXY: 10.4% of graduates at 2x+ at g+300 s (13.4% at 1.8x+). Days DO differ beyond sampling: dispersion 1.34
    a df (p 0.018), the days' own sd 3.3 points around 10.4% (sampling 5.5 at 30 coins: reliability 0.27). No day to
    day memory (autocorrelation lag 1 +0.02, lags 1-7 within +-0.21). A slow rise: +1.8 points a month [+0.7, +3.0];
    Jul 7.4%, Aug 9.8%, Sep 10.4%, Oct 1-16 13.5% (October minus before +3.8 points [-0.7, +8.2], days resampled).
  VALIDATION: coin by coin the g+300 s candle price matches F's jackpots (245 bought graduates, 17 jackpots: x5 >= 1.8
    catches 14 with 4 false, 97% agreement; >= 2.0 catches 9 with none false). Day by day it does NOT track F: r with
    F's daily jackpot rate -0.37 [-0.77, +0.23] (without F's own coins -0.07, 06-24 UTC -0.34; the 1.8x line -0.36,
    the mean ln x5 +0.11), where one shared day factor would give about +0.34. F's jackpot days are not visibly the
    market's.
  DRIVERS (primary): NONE SURVIVES. Weekday (train p 0.011) and weekend/holiday (train p 0.020, -1.6 points) passed the
    screen and failed the test half (p 0.18 / 0.50; R2_oos -0.15 / -0.04). Full panel (points a SD, 95%): SOL return
    -0.7 [-1.5, +0.1], SOL vol +0.7 [-0.7, +2.0], BTC return -0.3 [-1.0, +0.4], BTC vol -0.1 [-1.3, +1.1], pump.fun
    revenue -0.6 [-2.3, +1.0], launches -0.8 [-2.3, +0.7], graduations -0.5 [-1.8, +0.8], the buyback in USD +1.0
    [+0.2, +1.9] (p 0.016, Holm 0.18; train +0.2, p 0.64: not screened), weekend -0.9 [-2.0, +0.1], persistence +0.1
    [-1.0, +1.2]; weekday F p 0.046 (Holm 0.46). Power: only a driver explaining ~60% of the days' own spread (r 0.40
    with the noisy daily proxy) was likely to be seen.
  SECONDARY (descriptive): on the 1.8x line nothing survives. On the day's mean ln x5 (the typical coin, not the
    jackpots) two pass the same rule: pump.fun's revenue vs the week before (a hot day, then weaker pops: test slope
    -14.5 ln-points x100 a SD, Holm p 0.001, R2_oos +0.08, test Spearman -0.47 p 0.004; on the 2x proxy -0.6, p 0.45)
    and BTC's prior-day return (fragile: test Spearman -0.06, p 0.73). 33 looks: leads, not findings.
  WHAT A DAY FORECAST COULD BE WORTH (F's numbers, skipping forecast-negative days): perfect +1.8 points a buy (+38%),
    r 0.7 +0.9 (+19%), r 0.5 +0.4 (+8%), r 0.3 +0.05 (+1%). Nothing here comes near r 0.5 with the bot's own days.
  VERDICT: a clean NO. No sizing by day, no pause; the day-to-day spread is noise to be carried (tail_study's model).

  python research/jackpot_days_study.py --sigs          # migration signatures (public RPC)
  python research/jackpot_days_study.py --txs 100       # read them round-robin until 100 eligible a day
  python research/jackpot_days_study.py --prices 100    # GeckoTerminal candles round-robin (stopped at 30 a day)
  python research/jackpot_days_study.py --market        # Binance, DefiLlama
  python research/jackpot_days_study.py --launches      # launches a day (public RPC)
  python research/jackpot_days_study.py                 # the report from the cache (/tmp/jackpot_days_cache), ~5 s
"""

from __future__ import annotations

import argparse
import base64
import json
import math
import os
import random
import sys
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from memebot.constants import PUMP_PROGRAM  # noqa: E402
from memebot.data.pool_price import bonding_curve_address, canonical_pool  # noqa: E402
from memebot.data.solana_rpc import derive_pda  # noqa: E402
from memebot.strategy.boost import GRAD_PRICE_SOL  # noqa: E402

UTC = timezone.utc
CUT = datetime(2026, 10, 17, tzinfo=UTC).timestamp()        # nothing at or after this is read (blinding)
SIG_FROM = datetime(2026, 7, 14, tzinfo=UTC).timestamp()    # migrations listed back to here (a week before BOOST)
PANEL_START = "2026-07-22"                                  # BOOST went live Jul 21: its first whole day is the 22nd
MARKET_FROM = datetime(2026, 7, 1, tzinfo=UTC)
DAY = 86400.0
WSOL = "So11111111111111111111111111111111111111112"
MIGRATOR = "9C4nRvhhVquCKATjDCx5FKvNS9PNgNqgyWy9AcoDjYv5"  # pump.fun's main migration wallet (day_after_study)
MINT_AUTHORITY = derive_pda([b"mint-authority"], PUMP_PROGRAM)  # signs every create: the launches
OLD_CACHE = Path("/tmp/day_after_cache")                     # day_after_study's downloads, reused read-only
RPC = "https://api.mainnet-beta.solana.com"
GT = "https://api.geckoterminal.com/api/v2/networks/solana/pools/{pool}/ohlcv/minute"
BUYBACK_SOL = 17.58
SALE_S = 300.0               # the fixed sale, 300 s after graduation
JACKPOT_X = 2.0              # the proxy's line: the price at g+300 s at 2x+ the graduation price
LAUNCH_POINTS = (2, 6, 10, 14, 18, 22)   # UTC hours at which a day's launch rate is sampled


def day_of(t: float) -> str:
    return datetime.fromtimestamp(t, tz=UTC).strftime("%Y-%m-%d")


def day_ts(d: str) -> float:
    return datetime.strptime(d, "%Y-%m-%d").replace(tzinfo=UTC).timestamp()


def save(path: Path, obj) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(obj))
    os.replace(tmp, path)


# ------------------------------------------------------------------------------------------------ downloads

class Http:
    """A paced client with backoff (GeckoTerminal's free tier: 30 a minute; the public RPC: a few a second)."""

    def __init__(self, gap_s: float):
        import threading

        import httpx
        self.httpx, self.gap, self.last, self.lock, self.waits = httpx, gap_s, 0.0, threading.Lock(), 0
        self.client = httpx.Client(timeout=60, headers={"Accept": "application/json"})

    def call(self, method: str, url: str, **kw):
        for k in range(25):
            with self.lock:                       # threads share the pace
                slot = max(time.time(), self.last + self.gap)
                self.last = slot
            if slot > time.time():
                time.sleep(slot - time.time())
            try:
                r = self.client.request(method, url, **kw)
            except self.httpx.TransportError:
                time.sleep(5)
                continue
            if r.status_code == 429 or r.status_code >= 500:
                self.waits += 1
                time.sleep(min(60, 4 + 3 * k))
                continue
            if r.status_code == 404:
                return None
            r.raise_for_status()
            return r.json()
        raise RuntimeError(f"gave up on {url}")


def rpc(http: Http, method: str, params: list):
    for k in range(10):
        j = http.call("POST", RPC, json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params})
        if j is not None and "error" not in j:
            return j["result"]
        time.sleep(3 + 3 * k)          # the public RPC answers an overload with an error body, not a 429
    raise RuntimeError(f"{method}: {j and j.get('error')}")


def cmd_sigs(cache: Path) -> None:
    """The main migration wallet's signatures, paged backwards from the oldest one day_after_study listed (Oct 2)
    to SIG_FROM, plus that study's Oct 2-16 list. Only backwards from Oct 16: nothing after the cut is listed."""
    out = cache / "sigs.json"
    old = json.loads((OLD_CACHE / "migrator_sigs.json").read_text())
    res = json.loads(out.read_text()) if out.exists() else []
    seen = {s["sig"] for s in res}
    res += [s for s in old if s["sig"] not in seen and s["bt"] < CUT]
    http = Http(0.6)
    before = min(res, key=lambda s: s["bt"])["sig"]
    while min(s["bt"] for s in res) >= SIG_FROM:
        page = rpc(http, "getSignaturesForAddress", [MIGRATOR, {"limit": 1000, "before": before}])
        if not page:
            break
        res += [{"sig": s["signature"], "bt": s["blockTime"], "ok": s["err"] is None} for s in page
                if s["blockTime"] is not None and s["blockTime"] < CUT]
        before = page[-1]["signature"]
        save(out, res)
    save(out, res)


def migrate_of(t: dict | None) -> tuple[str, str] | None:
    """(mint, quote) of a successful MigrateV2 transaction, else None (day_after_study's reading)."""
    if not t or not t.get("meta") or t["meta"].get("err") is not None:
        return None
    if not any("Instruction: MigrateV2" in x for x in t["meta"].get("logMessages") or []):
        return None
    bal = {b["mint"] for b in t["meta"].get("postTokenBalances") or []}
    mints = sorted(bal - {WSOL})
    pump = [m for m in mints if m.endswith("pump")]
    mint = pump[0] if len(pump) == 1 else (mints[0] if len(mints) == 1 else None)
    if mint is None:
        return None
    return mint, (WSOL if WSOL in bal else "other")


def day_order(sigs: list[dict]) -> dict[str, list[dict]]:
    """Each UTC day's successful migration signatures in a fixed random order (seed: the day), panel days only."""
    by: dict[str, list[dict]] = defaultdict(list)
    for s in sigs:
        if s["ok"] and s["bt"] < CUT:
            by[day_of(s["bt"])].append(s)
    out = {}
    for d, v in by.items():
        if d >= PANEL_START:
            v = sorted(v, key=lambda s: s["sig"])
            random.Random(d).shuffle(v)
            out[d] = v
    return out


def cmd_txs(cache: Path, target: int) -> None:
    """Read each day's migrations in its random order, round-robin over days in rounds of 12, until `target` are
    eligible (SOL-quoted, not Mayhem: the curve's byte 81, read now) or the day runs out. Reuses day_after_study's
    reads of the same signatures."""
    http = Http(0.3)
    order = day_order(json.loads((cache / "sigs.json").read_text()))
    f = cache / "sample.json"
    res = json.loads(f.read_text()) if f.exists() else {}
    old = json.loads((OLD_CACHE / "migrator_sample.json").read_text()) if (OLD_CACHE / "migrator_sample.json") \
        .exists() else {}
    old_may = json.loads((OLD_CACHE / "mayhem.json").read_text()) if (OLD_CACHE / "mayhem.json").exists() else {}

    def eligible(d: str) -> int:
        return sum(1 for s in order[d] if (v := res.get(s["sig"])) and v.get("ok_coin"))

    while True:
        todo = [d for d in sorted(order) if eligible(d) < target and any(s["sig"] not in res for s in order[d])]
        if not todo:
            break
        new = []
        batch = [(d, s) for d in todo for s in [s for s in order[d] if s["sig"] not in res][:12]]

        def read(item):
            d, s = item
            if s["sig"] in old:
                o = old[s["sig"]]
                return d, s, ((o["mint"], o["quote"]) if o["migrate"] else None)
            return d, s, migrate_of(rpc(http, "getTransaction", [s["sig"], {"maxSupportedTransactionVersion": 1,
                                                                            "encoding": "json"}]))

        with ThreadPoolExecutor(4) as pool:
            for d, s, info in pool.map(read, batch):
                res[s["sig"]] = {"bt": s["bt"], "day": d, "mint": info[0] if info else None,
                                 "quote": info[1] if info else None}
                if info and info[1] == WSOL:
                    new.append(s["sig"])
        mints = [res[s]["mint"] for s in new if res[s]["mint"] not in old_may]
        flags = dict((m, old_may[m]) for m in (res[s]["mint"] for s in new) if m in old_may)
        for i in range(0, len(mints), 100):
            chunk = mints[i:i + 100]
            accs = rpc(http, "getMultipleAccounts", [[bonding_curve_address(m) for m in chunk],
                                                     {"encoding": "base64", "dataSlice": {"offset": 81, "length": 1}}])
            for m, a in zip(chunk, accs["value"]):
                flags[m] = None if a is None else base64.b64decode(a["data"][0])[:1] == b"\x01"
        for s in new:
            res[s]["mayhem"] = flags.get(res[s]["mint"])
            res[s]["ok_coin"] = res[s]["mayhem"] is False
        save(f, res)
        print(f"{time.strftime('%H:%M')} read {len(res)}; days short of {target}: {len(todo)}", flush=True)


def cmd_prices(cache: Path, cap: int) -> None:
    """GeckoTerminal 1-minute candles (SOL per token) of each eligible coin's canonical PumpSwap pool from 2 minutes
    before graduation to 10 after, round-robin over days (the emptiest day first) up to `cap` a day. Re-reads the
    sample as cmd_txs adds to it. A window that would reach the cut is never requested."""
    http = Http(3.5)            # GeckoTerminal let this run ~16 calls a minute (429s at 2 s)
    gt = cache / "gt"
    gt.mkdir(parents=True, exist_ok=True)
    while True:
        res = json.loads((cache / "sample.json").read_text())
        by: dict[str, list[dict]] = defaultdict(list)
        for sig, v in sorted(res.items()):
            if v.get("ok_coin") and v["bt"] + 600 < CUT:
                by[v["day"]].append({"sig": sig, **v})
        have = {p.stem for p in gt.glob("*.json")}
        count = {d: sum(1 for x in v if x["mint"] in have) for d, v in by.items()}
        todo = sorted((count[d], d) for d, v in by.items() if count[d] < cap and any(x["mint"] not in have for x in v))
        if not todo:
            print("prices: nothing left to fetch", flush=True)
            time.sleep(120)
            res2 = json.loads((cache / "sample.json").read_text())
            if len(res2) == len(res):
                return
            continue
        for _, d in todo[:20]:
            it = next(x for x in by[d] if x["mint"] not in have)
            g = float(it["bt"])
            old = OLD_CACHE / "gt" / f"{it['mint']}.json"
            if old.exists():
                o = json.loads(old.read_text())
                candles, status = [c for c in o.get("candles") or [] if g - 120 <= c[0] < min(g + 600, CUT)], \
                    o.get("status")
            else:
                dd = http.call("GET", GT.format(pool=canonical_pool(it["mint"])),
                               params={"aggregate": 1, "before_timestamp": int(min(g + 600, CUT)), "limit": 14,
                                       "currency": "token"})
                status = "404" if dd is None else "ok"
                lst = [] if dd is None else dd["data"]["attributes"]["ohlcv_list"]
                candles = sorted([int(c[0])] + [float(x) for x in c[1:5]] for c in lst
                                 if g - 120 <= int(c[0]) < min(g + 600, CUT))
            save(gt / f"{it['mint']}.json", {"mint": it["mint"], "g": g, "day": d, "sig": it["sig"],
                                             "status": status, "candles": candles})
            have.add(it["mint"])
        done = sum(1 for _ in gt.glob("*.json"))
        print(f"{time.strftime('%H:%M')} candles {done}; emptiest day {todo[0][1]} ({todo[0][0]}); waits "
              f"{http.waits}", flush=True)


def cmd_market(cache: Path) -> None:
    """SOL and BTC (Binance's public data API: daily and hourly USDT candles), pump.fun's daily revenue (DefiLlama),
    all cut at Oct 16 (a later point is never kept)."""
    import httpx
    cl = httpx.Client(timeout=60)
    start, end = int(MARKET_FROM.timestamp() * 1000), int(CUT * 1000) - 1
    out = {}
    for sym in ("SOLUSDT", "BTCUSDT"):
        for iv in ("1d", "1h"):
            rows, t = [], start
            while t < end:
                r = cl.get("https://data-api.binance.vision/api/v3/klines",
                           params={"symbol": sym, "interval": iv, "startTime": t, "endTime": end, "limit": 1000})
                r.raise_for_status()
                page = r.json()
                if not page:
                    break
                rows += [[int(k[0]) / 1000, float(k[1]), float(k[2]), float(k[3]), float(k[4]), float(k[7])]
                         for k in page if int(k[0]) < end]
                t = int(page[-1][0]) + 1
            out[f"{sym}_{iv}"] = rows
    r = cl.get("https://api.llama.fi/summary/fees/pump.fun", params={"dataType": "dailyRevenue"})
    r.raise_for_status()
    out["pumpfun_revenue"] = [[t, v] for t, v in r.json()["totalDataChart"] if t < CUT]
    save(cache / "market.json", out)


def cmd_launches(cache: Path) -> None:
    """Launches a day: at each of LAUNCH_POINTS' hours, the 1,000 creates (pump.fun's mint authority signs every one)
    before the migration nearest that hour; the rate is 1,000 over the time they span, a day's launches the mean
    rate x 24 h."""
    http = Http(1.5)
    sigs = sorted((s for s in json.loads((cache / "sigs.json").read_text()) if s["ok"]), key=lambda s: s["bt"])
    f = cache / "launches.json"
    res = json.loads(f.read_text()) if f.exists() else {}
    days = sorted({day_of(s["bt"]) for s in sigs if s["bt"] >= SIG_FROM})
    bts = [s["bt"] for s in sigs]
    import bisect
    for d in days:
        for h in LAUNCH_POINTS:
            key = f"{d} {h:02d}"
            if key in res:
                continue
            t = day_ts(d) + h * 3600
            i = min(max(bisect.bisect_left(bts, t), 0), len(bts) - 1)
            ref = sigs[i]
            if abs(ref["bt"] - t) > 3600 or ref["bt"] >= CUT:
                continue
            page = rpc(http, "getSignaturesForAddress", [MINT_AUTHORITY, {"limit": 1000, "before": ref["sig"]}])
            ok = [p for p in page if p["blockTime"]]
            if len(ok) < 100:
                continue
            span = ok[0]["blockTime"] - ok[-1]["blockTime"]
            res[key] = {"t": ref["bt"], "n": len(ok), "ok": sum(1 for p in ok if p["err"] is None), "span": span}
        save(f, res)
        print(d, flush=True)


# ------------------------------------------------------------------------------------------------ the analysis

SHADOW = ROOT / "research" / "shadow_oct16.csv"
F_DAYS = [f"2026-10-{d:02d}" for d in range(2, 15)]   # F's 13 whole days (tail_study.WHOLE_DAYS)
TRAIN_END = "2026-09-11"     # train: PANEL_START .. Sep 10; test: Sep 11 .. Oct 16
HOLIDAYS = {"2026-09-07"}    # Labor Day (the only US market holiday in the panel)
MIN_N = 30
NW_LAG = 7
DRAWS = 4000
DRIVERS = ("sol_ret", "sol_vol", "btc_ret", "btc_vol", "pf_revenue", "launches", "graduations", "weekday",
           "buyback_usd", "weekend_holiday", "persistence")
LABEL = {"sol_ret": "SOL's return, d-1", "sol_vol": "SOL's volatility, d-1", "btc_ret": "BTC's return, d-1",
         "btc_vol": "BTC's volatility, d-1", "pf_revenue": "pump.fun revenue, d-1 (vs the week before)",
         "launches": "launches, d-1 (vs the week before)", "graduations": "graduations, d-1 (vs the week before)",
         "weekday": "weekday (6 dummies)", "buyback_usd": "the buyback in USD (SOL x 17.58)",
         "weekend_holiday": "weekend or holiday", "persistence": "the proxy on d-1"}


def x_at(candles: list, g: float, t: float) -> float | None:
    """The price at t as a multiple of the graduation price: the last 1-minute close at or before t (a candle closes
    at its start + 60 s), candles from the minute before graduation on (followup.summarize's rule)."""
    best = None
    for c in sorted(candles):
        if c[0] >= g - 60 and c[0] + 60 <= t:
            best = c[4]
    return None if best is None else best / GRAD_PRICE_SOL


def load_coins(cache: Path) -> list[dict]:
    res = json.loads((cache / "sample.json").read_text())
    out = []
    for f in sorted((cache / "gt").glob("*.json")):
        d = json.loads(f.read_text())
        g = float(d["g"])
        if g + SALE_S >= CUT or any(c[0] >= CUT for c in d["candles"]):
            raise SystemExit(f"{d['mint']}: data at or after the cut in the cache, stop")
        v = res.get(d["sig"], {})
        if not v.get("ok_coin"):
            continue
        cs = d["candles"]
        out.append({"mint": d["mint"], "g": g, "day": d["day"], "hour": int(datetime.fromtimestamp(g, UTC).hour),
                    "status": d["status"], "n_candles": len(cs), "x5": x_at(cs, g, g + SALE_S),
                    "x1": x_at(cs, g, g + 60), "x0": cs[0][1] / GRAD_PRICE_SOL if cs else None})
    return out


def daily(coins: list[dict], line: float = JACKPOT_X, keep=None) -> dict[str, tuple[int, int]]:
    by: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    for c in coins:
        if c["x5"] is None or (keep is not None and not keep(c)):
            continue
        by[c["day"]][1] += 1
        by[c["day"]][0] += c["x5"] >= line
    return {d: (k, n) for d, (k, n) in sorted(by.items())}


def f_buys() -> list[dict]:
    """F's closed daytime rule buys on its 13 whole days, re-costed to the audited costs (tail_study.load's ALL /
    FIXED population), with the mint."""
    import csv

    from memebot.config import Config
    from memebot.risk.costs import CostModel
    from memebot.strategy.boost import ShadowBook

    cfg = Config()
    book = ShadowBook(cfg.strategies.boost, None, costs=CostModel(cfg.execution))
    real, c0 = book.realistic_costs, book.costs
    out = []
    with SHADOW.open(encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            if r["time_utc"] >= "2026-10-17":
                raise SystemExit("F holds a trigger on or after Oct 17: stop")
            if r.get("bought_by_rule") != "True" or r.get("closed") != "True" or not r["ret_pct"]:
                continue
            bt = r.get("buy_time_utc") or r["time_utc"]
            if bt[:10] not in F_DAYS or int(bt[11:13]) < 6:
                continue
            grad = r["graduated"] == "True"
            out.append({"mint": r["mint"], "day": bt[:10], "grad": grad,
                        "ret": real.renet(c0, float(r["ret_pct"]), grad)})
    return out


def f_mints() -> set[str]:
    import csv
    with SHADOW.open(encoding="utf-8") as fh:
        return {r["mint"] for r in csv.DictReader(fh)}


def prior_week_dev(series: dict[str, float], d: str) -> float | None:
    """ln of d-1 minus the mean ln of d-8 .. d-2 (None if any is missing)."""
    t = datetime.strptime(d, "%Y-%m-%d")
    vals = [series.get((t - timedelta(days=k)).strftime("%Y-%m-%d")) for k in range(1, 9)]
    if any(v is None or v <= 0 for v in vals):
        return None
    lv = [math.log(v) for v in vals]
    return lv[0] - sum(lv[1:]) / 7


def drivers(cache: Path, days: list[str], proxy: dict[str, float]) -> dict[str, dict[str, float]]:
    """Each pre-specified driver's value for each panel day (only from before the day, except the weekday flags)."""
    import numpy as np

    m = json.loads((cache / "market.json").read_text())
    prev = {d: (datetime.strptime(d, "%Y-%m-%d") - timedelta(days=1)).strftime("%Y-%m-%d") for d in days}
    out: dict[str, dict[str, float]] = {k: {} for k in DRIVERS}
    for sym, key in (("SOLUSDT", "sol"), ("BTCUSDT", "btc")):
        dd = {day_of(r[0]): r for r in m[f"{sym}_1d"]}
        hh: dict[str, list[float]] = defaultdict(list)
        for r in sorted(m[f"{sym}_1h"]):
            hh[day_of(r[0])].append(r[4])
        for d in days:
            p = prev[d]
            if p in dd:
                out[f"{key}_ret"][d] = dd[p][4] / dd[p][1] - 1
            pp = (datetime.strptime(p, "%Y-%m-%d") - timedelta(days=1)).strftime("%Y-%m-%d")
            if len(hh.get(p, [])) == 24 and hh.get(pp):
                closes = np.array([hh[pp][-1]] + hh[p])
                out[f"{key}_vol"][d] = float(np.std(np.diff(np.log(closes)), ddof=1) * np.sqrt(24))
            if key == "sol" and d in dd:
                out["buyback_usd"][d] = dd[d][1] * BUYBACK_SOL
    rev = {day_of(t): v for t, v in m["pumpfun_revenue"]}
    sigs = json.loads((cache / "sigs.json").read_text())
    grads: dict[str, float] = defaultdict(float)
    for s in sigs:
        if s["ok"]:
            grads[day_of(s["bt"])] += 1
    lf = cache / "launches.json"
    launches: dict[str, float] = {}
    if lf.exists():
        per: dict[str, list[float]] = defaultdict(list)
        for k, v in json.loads(lf.read_text()).items():
            if v["span"] > 0:
                per[k[:10]].append(v["ok"] / v["span"] * DAY)
        launches = {d: float(np.mean(v)) for d, v in per.items() if len(v) >= 4}
    for d in days:
        for name, ser in (("pf_revenue", rev), ("launches", launches), ("graduations", grads)):
            v = prior_week_dev(ser, d)
            if v is not None:
                out[name][d] = v
        wd = datetime.strptime(d, "%Y-%m-%d").weekday()
        out["weekday"][d] = wd
        out["weekend_holiday"][d] = float(wd >= 5 or d in HOLIDAYS)
        if prev[d] in proxy:
            out["persistence"][d] = proxy[prev[d]]
    return out


def ols_hac(y, X, lag: int = NW_LAG):
    """OLS coefficients and their Newey-West covariance (Bartlett weights) for rows in time order."""
    import numpy as np

    y, X = np.asarray(y, float), np.asarray(X, float)
    xtx_inv = np.linalg.pinv(X.T @ X)
    b = xtx_inv @ X.T @ y
    u = y - X @ b
    xu = X * u[:, None]
    s = xu.T @ xu
    for k in range(1, min(lag, len(y) - 1) + 1):
        w = 1 - k / (lag + 1)
        g = xu[k:].T @ xu[:-k]
        s += w * (g + g.T)
    return b, xtx_inv @ s @ xtx_inv


def design(name: str, xs: list[float], mu=None, sd=None):
    """The design matrix for a driver: a constant and the standardised driver, or 6 weekday dummies (Monday base)."""
    import numpy as np

    xs = np.asarray(xs, float)
    if name == "weekday":
        return np.column_stack([np.ones(len(xs))] + [(xs == k).astype(float) for k in range(1, 7)]), None, None
    mu = xs.mean() if mu is None else mu
    sd = xs.std(ddof=1) if sd is None else sd
    return np.column_stack([np.ones(len(xs)), (xs - mu) / sd]), mu, sd


def test_driver(name: str, days: list[str], y: dict[str, float], x: dict[str, float]) -> dict:
    """Full panel, train and test fits for one driver."""
    import numpy as np
    from scipy import stats

    use = [d for d in days if d in y and d in x]
    tr = [d for d in use if d < TRAIN_END]
    te = [d for d in use if d >= TRAIN_END]
    out = {"n": len(use), "n_train": len(tr), "n_test": len(te)}

    def fit(ds, mu=None, sd=None):
        X, m_, s_ = design(name, [x[d] for d in ds], mu, sd)
        b, v = ols_hac([y[d] for d in ds], X)
        return X, b, v, m_, s_

    def anova(ds):      # weekday: the classical one-way F test (a HAC Wald on 6 dummies is unstable at 36 days)
        groups = [[y[d] for d in ds if x[d] == k] for k in range(7)]
        f, p = stats.f_oneway(*[g for g in groups if len(g) >= 2])
        return float(f), float(p)

    X, b, v, _, _ = fit(use)
    if name == "weekday":
        f, p = anova(use)
        out.update(stat=f, p=p)
        means = {k: float(np.mean([y[d] for d in use if x[d] == k])) for k in range(7)}
        out["means"] = means
    else:
        se = float(np.sqrt(v[1, 1]))
        out.update(slope=float(b[1]), lo=float(b[1] - 1.96 * se), hi=float(b[1] + 1.96 * se),
                   p=float(2 * stats.norm.sf(abs(b[1] / se))),
                   rho=float(stats.spearmanr([x[d] for d in use], [y[d] for d in use])[0]))
        # a check for anything that survives: the driver's series shifted in a circle against the outcome's (each
        # keeps its own autocorrelation), shifts of 7 days or more
        xv, yy = np.array([x[d] for d in use]), np.array([y[d] for d in use])
        r0 = abs(np.corrcoef(xv, yy)[0, 1])
        null = [abs(np.corrcoef(np.roll(xv, k), yy)[0, 1]) for k in range(7, len(use) - 6)]
        out["p_shift"] = float((1 + sum(r >= r0 for r in null)) / (1 + len(null)))
    Xtr, btr, vtr, mu, sd = fit(tr)
    if name == "weekday":
        out["p_train"] = anova(tr)[1]
    else:
        out["slope_train"] = float(btr[1])
        out["p_train"] = float(2 * stats.norm.sf(abs(btr[1] / np.sqrt(vtr[1, 1]))))
    Xte, _, _ = design(name, [x[d] for d in te], mu, sd)
    yte = np.array([y[d] for d in te])
    pred = Xte @ btr
    base = np.mean([y[d] for d in tr])
    out["r2_oos"] = float(1 - np.sum((yte - pred) ** 2) / np.sum((yte - base) ** 2))
    _, bte, vte, _, _ = fit(te, mu, sd)
    if name == "weekday":
        out["p_test"] = anova(te)[1]
    else:
        z = bte[1] / np.sqrt(vte[1, 1])
        out["slope_test"] = float(bte[1])
        out["p_test"] = float(stats.norm.sf(z if btr[1] > 0 else -z))      # one-sided, the train's direction
    return out


def holm(ps: list[float]) -> list[float]:
    order = sorted(range(len(ps)), key=lambda i: ps[i])
    adj, run = [0.0] * len(ps), 0.0
    for r, i in enumerate(order):
        run = max(run, min(1.0, (len(ps) - r) * ps[i]))
        adj[i] = run
    return adj


def fisher_ci(r: float, n: int) -> tuple[float, float]:
    z, h = math.atanh(max(min(r, 0.999), -0.999)), 1.96 / math.sqrt(max(n - 3, 1))
    return math.tanh(z - h), math.tanh(z + h)


def forecast_value(fb: list[dict]) -> None:
    """What a day forecast could be worth at best, on F's own numbers: the day's mean a buy = the edge + a day effect
    (its sd net of the buys' own sampling spread) + noise. A forecast correlated r with the day effect lets the bot
    skip the days it forecasts below zero; the gain a buy (over all days, skipped days at zero) is E[max(0, mu + r
    sigma Z)] - mu for a normal day effect."""
    import numpy as np
    from scipy import stats

    by: dict[str, list[float]] = defaultdict(list)
    for b in fb:
        by[b["day"]].append(b["ret"])
    m = np.array([np.mean(v) for v in by.values()])
    n = np.array([len(v) for v in by.values()], float)
    within = float(np.mean([np.var(v, ddof=1) for v in by.values()]))
    mu = float(np.concatenate([np.array(v) for v in by.values()]).mean())
    tv = max(0.0, float(np.var(m, ddof=1)) - within * float(np.mean(1 / n)))
    sig = math.sqrt(tv)
    out = []
    for r in (1.0, 0.7, 0.5, 0.3, 0.2):
        s = r * sig
        e = mu * stats.norm.cdf(mu / s) + s * stats.norm.pdf(mu / s) if s > 0 else max(mu, 0.0)
        skip = stats.norm.cdf(-mu / s) if s > 0 else 0.0
        out.append(f"r {r:.1f}: +{e - mu:.2f} points a buy ({(e - mu) / mu:+.0%}), {skip:.0%} of days skipped")
    print(f"  the most a day forecast is worth (F, ALL / FIXED: {mu:+.2f}% a buy; the day effect's sd {sig:.1f} "
          f"points net of sampling, days' means sd {np.std(m, ddof=1):.1f}): skipping forecast-negative days, "
          + "; ".join(out))


def report(cache: Path) -> None:
    import numpy as np
    from scipy import stats

    res = json.loads((cache / "sample.json").read_text())
    sigs = json.loads((cache / "sigs.json").read_text())
    coins = load_coins(cache)
    pd_ = {}

    # ---- 1. the data
    print("1. DATA")
    n_sigs = sum(1 for s in sigs if s["ok"] and PANEL_START <= day_of(s["bt"]))
    read = [v for v in res.values() if v["day"] >= PANEL_START]
    mig = [v for v in read if v["mint"]]
    sol = [v for v in mig if v["quote"] == WSOL]
    print(f"  the main wallet's migrations {PANEL_START} - Oct 16: {n_sigs:,}; read at random {len(read):,}; "
          f"migrations {len(mig):,}; SOL-quoted {len(sol):,} ({len(sol) / len(mig):.0%})")
    by_month: dict[str, list] = defaultdict(list)
    for v in sol:
        by_month[v["day"][:7]].append(v)
    for mo, vs in sorted(by_month.items()):
        known = [v for v in vs if v.get("mayhem") is not None]
        print(f"    {mo}: SOL-quoted read {len(vs)}, Mayhem {sum(v['mayhem'] for v in known) / max(len(known), 1):.0%}"
              f", curve gone {sum(v.get('mayhem') is None for v in vs)}")
    priced = [c for c in coins if c["x5"] is not None]
    print(f"  eligible coins with a candle request: {len(coins):,}; priced at g+300 s {len(priced):,}; no candles "
          f"{sum(c['n_candles'] == 0 for c in coins)} (404 {sum(c['status'] == '404' for c in coins)}), candles but "
          f"none closed by g+300 s {sum(c['n_candles'] > 0 and c['x5'] is None for c in coins)}")
    for mo in sorted({c["day"][:7] for c in priced}):
        cs = [c for c in priced if c["day"][:7] == mo]
        x0 = [c["x0"] for c in cs if c["x0"]]
        x5 = np.array([c["x5"] for c in cs])
        print(f"    {mo}: {len(cs)} coins; first candle's open median {np.median(x0):.2f}x the graduation price; x5 "
              f"median {np.median(x5):.2f}, 1.8x+ {np.mean(x5 >= 1.8):.1%}, 2x+ {np.mean(x5 >= 2):.1%}, "
              f"3x+ {np.mean(x5 >= 3):.1%}")

    # ---- 2. the proxy, day by day
    print("\n2. THE PROXY: the share of a day's graduates at 2x+ at g+300 s")
    kd = daily(coins)
    days = [d for d, (k, n) in kd.items() if n >= MIN_N and d >= PANEL_START]
    for d in days:
        pd_[d] = kd[d][0] / kd[d][1]
    ks = np.array([kd[d][0] for d in days], float)
    ns = np.array([kd[d][1] for d in days], float)
    ps = ks / ns
    pbar = ks.sum() / ns.sum()
    chi = float(np.sum((ks - ns * pbar) ** 2 / (ns * pbar * (1 - pbar))))
    binom_var = float(np.mean(ps * (1 - ps) / (ns - 1)))
    true_var = max(0.0, float(np.var(ps, ddof=1)) - binom_var)
    print(f"  {len(days)} days with {MIN_N}+ priced coins (coins a day: min {ns.min():.0f}, median "
          f"{np.median(ns):.0f}, max {ns.max():.0f}); pooled {pbar:.2%}; daily sd {np.std(ps, ddof=1):.2%}, "
          f"of which sampling "
          f"{math.sqrt(binom_var):.2%}, the days' own {math.sqrt(true_var):.2%} (reliability "
          f"{true_var / np.var(ps, ddof=1):.2f})")
    print(f"  dispersion chi2 {chi:.0f} on {len(days) - 1} df ({chi / (len(days) - 1):.2f} a df), p "
          f"{stats.chi2.sf(chi, len(days) - 1):.2g}")
    # slow drift against day-to-day: deviations from a centred 15-day mean (the day itself left out)
    dev = []
    for i in range(len(days)):
        lo, hi = max(0, i - 7), min(len(days), i + 8)
        nb = [j for j in range(lo, hi) if j != i]
        dev.append(ps[i] - ks[nb].sum() / ns[nb].sum())
    dev = np.array(dev)
    tv_dev = max(0.0, float(np.var(dev, ddof=1)) - binom_var * (1 + 1 / 14))
    print(f"  around a centred 15-day mean: sd {np.std(dev, ddof=1):.2%}, the days' own {math.sqrt(tv_dev):.2%}; the "
          f"15-day mean itself ranges {min(ps[max(0, i - 7):i + 8].mean() for i in range(len(days))):.1%} - "
          f"{max(ps[max(0, i - 7):i + 8].mean() for i in range(len(days))):.1%}")
    acf = [float(stats.pearsonr(ps[:-k], ps[k:])[0]) for k in range(1, 8)]
    print("  autocorrelation of the daily proxy, lags 1-7: " + ", ".join(f"{a:+.2f}" for a in acf)
          + f" (white noise: +-{1.96 / math.sqrt(len(days)):.2f})")
    for mo in sorted({d[:7] for d in days}):
        idx = [i for i, d in enumerate(days) if d[:7] == mo]
        print(f"    {mo}: {len(idx)} days, {ks[idx].sum() / ns[idx].sum():.1%} (days {ps[idx].min():.0%} - "
              f"{ps[idx].max():.0%})")
    weeks: dict[str, list[int]] = defaultdict(list)
    for i, d in enumerate(days):
        weeks[datetime.strptime(d, "%Y-%m-%d").strftime("%G-W%V")].append(i)
    print("  by ISO week: " + ", ".join(f"{w[-3:]} {ks[i].sum() / ns[i].sum():.1%}" for w, i in sorted(weeks.items())))
    # the secondary outcomes
    k18 = daily(coins, 1.8)
    lnx = defaultdict(list)
    for c in priced:
        lnx[c["day"]].append(math.log(max(c["x5"], 0.01)))
    p18 = {d: k18[d][0] / k18[d][1] for d in days}
    mlx = {d: float(np.mean(lnx[d])) for d in days}
    print(f"  the 1.8x line: pooled {sum(k18[d][0] for d in days) / sum(k18[d][1] for d in days):.2%}, r with the 2x "
          f"proxy {stats.pearsonr([p18[d] for d in days], ps)[0]:+.2f}; the day's mean ln x5 r "
          f"{stats.pearsonr([mlx[d] for d in days], ps)[0]:+.2f}")

    # ---- 3. validation on F's days
    print("\n3. VALIDATION on F's 13 whole days (Oct 2-14)")
    fb = f_buys()
    fm = f_mints()
    fj = {d: (sum(b["ret"] >= 100 for b in fb if b["day"] == d), sum(1 for b in fb if b["day"] == d)) for d in F_DAYS}
    print(f"  F (ALL / FIXED, audited): {len(fb)} buys, {sum(k for k, _ in fj.values())} jackpots; a day "
          + ", ".join(f"{k}/{n}" for k, n in fj.values()))
    # coin by coin: F's bought graduates with candles (this study's sample or day_after_study's downloads)
    xs = {}
    for c in coins:
        xs[c["mint"]] = c["x5"]
    for f in (OLD_CACHE / "gt").glob("*.json"):
        if f.stem in xs:
            continue
        d = json.loads(f.read_text())
        g = float(d["g"])
        if g + SALE_S >= CUT:
            continue
        cs = [c for c in d.get("candles") or [] if c[0] < min(g + 600, CUT)]
        xs[f.stem] = x_at(cs, g, g + SALE_S) if cs else None
    pairs = [(b["ret"] >= 100, xs[b["mint"]]) for b in fb if b["grad"] and xs.get(b["mint"]) is not None]
    for line in (1.8, 2.0, 2.2):
        tp = sum(j and x >= line for j, x in pairs)
        fp = sum((not j) and x >= line for j, x in pairs)
        fn = sum(j and x < line for j, x in pairs)
        print(f"  coin by coin ({len(pairs)} of F's bought graduates with candles, {sum(j for j, _ in pairs)} "
              f"jackpots): x5 >= {line}: catches {tp} of {tp + fn} jackpots, {fp} false; agreement "
              f"{1 - (fp + fn) / len(pairs):.1%}")
    fr = np.array([fj[d][0] / fj[d][1] for d in F_DAYS])
    for label, keep in (("all", None), ("without F's coins", lambda c: c["mint"] not in fm),
                        ("06-24 UTC", lambda c: c["hour"] >= 6)):
        kk = daily(coins, JACKPOT_X, keep)
        pr = np.array([kk[d][0] / kk[d][1] if d in kk and kk[d][1] else np.nan for d in F_DAYS])
        nn = [kk.get(d, (0, 0))[1] for d in F_DAYS]
        ok = ~np.isnan(pr)
        r = float(stats.pearsonr(fr[ok], pr[ok])[0])
        lo, hi = fisher_ci(r, int(ok.sum()))
        print(f"  the proxy ({label}; coins a day {min(nn)}-{max(nn)}): "
              + ", ".join(f"{p:.0%}" for p in pr) + f"\n    r with F's daily jackpot rate {r:+.2f} [{lo:+.2f}, "
              f"{hi:+.2f}], Spearman {stats.spearmanr(fr[ok], pr[ok])[0]:+.2f}")
    # the ceiling: both noisy measures of one day factor
    nf = np.array([fj[d][1] for d in F_DAYS], float)
    pf = sum(k for k, _ in fj.values()) / nf.sum()
    rel_f = max(0.0, float(np.var(fr, ddof=1)) - float(np.mean(pf * (1 - pf) / nf))) / float(np.var(fr, ddof=1))
    rel_p = true_var / float(np.var(ps, ddof=1))
    print(f"  ceiling if both measured the same day factor: r ~ sqrt({rel_f:.2f} x {rel_p:.2f}) = "
          f"{math.sqrt(rel_f * rel_p):.2f} (F's reliability from its own 13 days, the proxy's from the panel)")
    pr_all = np.array([kd[d][0] / kd[d][1] if d in kd else np.nan for d in F_DAYS])
    ok = ~np.isnan(pr_all)
    slope = np.polyfit(pr_all[ok], fr[ok], 1)[0]
    print(f"  F's daily rate on the proxy: {slope:+.2f} a point (OLS, 13 days)")
    forecast_value(fb)

    # ---- 4. the drivers
    print("\n4. THE DRIVERS (y = the day's proxy, in points; slope a standard deviation of the driver; Newey-West, "
          f"lag {NW_LAG})")
    yv = {d: 100 * pd_[d] for d in days}
    rows = driver_table(cache, days, yv)
    sd_y = float(np.std([yv[d] for d in days], ddof=1))
    n_te = len([d for d in days if d >= TRAIN_END])
    r_star = (stats.norm.ppf(0.95) + stats.norm.ppf(0.8)) / math.sqrt(n_te - 2)
    r_full = (stats.norm.ppf(1 - 0.025 / len(rows)) + stats.norm.ppf(0.8)) / math.sqrt(len(days) - 2)
    print(f"  power: the daily proxy's sd is {sd_y:.2f} points; the test half ({n_te} days) sees a slope of "
          f"{r_star * sd_y:.1f} points a SD 80% of the time (r {r_star:.2f}); the full panel after Holm "
          f"{r_full * sd_y:.1f} (r {r_full:.2f}). Against the days' own spread "
          f"({100 * math.sqrt(true_var):.1f} points), a driver must explain ~"
          f"{min(1, r_full ** 2 / max(rel_p, 1e-9)):.0%} of it to be seen.")
    print("\n  SECONDARY (descriptive, not the survival test): the 1.8x line, in points")
    driver_table(cache, days, {d: 100 * p18[d] for d in days})
    print("\n  SECONDARY: the day's mean ln x5 (x 100)")
    sec = driver_table(cache, days, {d: 100 * mlx[d] for d in days})

    # ---- 5. exploratory (after the results above; not pre-specified)
    print("\n5. EXPLORATORY (not pre-specified)")
    fmean = np.array([np.mean([b["ret"] for b in fb if b["day"] == d]) for d in F_DAYS])
    for label, series in (("the 2x proxy", pd_), ("the 1.8x line", p18), ("mean ln x5", mlx)):
        v = np.array([series[d] for d in F_DAYS])
        for tgt, arr in (("F's jackpot rate", fr), ("F's mean a buy", fmean)):
            r = float(stats.pearsonr(v, arr)[0])
            lo, hi = fisher_ci(r, len(F_DAYS))
            print(f"  F's days: {label} against {tgt}: r {r:+.2f} [{lo:+.2f}, {hi:+.2f}]")
    rng = np.random.default_rng(26)
    early = [d for d in days if d < "2026-10-01"]
    late = [d for d in days if d >= "2026-10-01"]
    fdays = [d for d in days if d in F_DAYS]

    def pooled(ds):
        return sum(kd[d][0] for d in ds) / sum(kd[d][1] for d in ds)

    boots = []
    for _ in range(DRAWS):
        a = list(rng.choice(early, len(early)))
        b = list(rng.choice(late, len(late)))
        boots.append(pooled(b) - pooled(a))
    lo, hi = np.percentile(boots, [2.5, 97.5])
    print(f"  the level: Jul 22 - Sep 30 {pooled(early):.1%} ({len(early)} days), Oct 1-16 {pooled(late):.1%} "
          f"({len(late)} days; F's 13 days {pooled(fdays):.1%}); October minus before "
          f"{pooled(late) - pooled(early):+.1%} [{lo:+.1%}, {hi:+.1%}] (days resampled)")
    t = np.arange(len(days), dtype=float)
    b, v = ols_hac([100 * pd_[d] for d in days], np.column_stack([np.ones(len(days)), t / 30]))
    se = math.sqrt(v[1, 1])
    print(f"  a linear trend over the panel: {b[1]:+.2f} points a month [{b[1] - 1.96 * se:+.2f}, "
          f"{b[1] + 1.96 * se:+.2f}] (Newey-West)")
    dv = drivers(cache, days, {d: 100 * mlx[d] for d in days})
    te = [d for d in days if d >= TRAIN_END]
    for k in ("btc_ret", "pf_revenue"):
        r = sec[k]
        rho, p_rho = stats.spearmanr([dv[k][d] for d in te], [mlx[d] for d in te])
        print(f"  secondary '{LABEL[k]}': R2_oos {r['r2_oos']:+.2f}, i.e. a forecast correlated ~"
              f"{math.sqrt(max(r['r2_oos'], 0)):.2f} with the day's typical pop (see the forecast's value above); test "
              f"half Spearman {rho:+.2f} (p {p_rho:.3f} two-sided); on the 2x proxy the full-panel slope is "
              f"{rows[k]['slope']:+.2f} points (p {rows[k]['p']:.2f})")


def driver_table(cache: Path, days: list[str], yv: dict[str, float]) -> dict[str, dict]:
    dv = drivers(cache, days, yv)
    rows = {k: test_driver(k, days, yv, dv[k]) for k in DRIVERS if len(dv[k]) >= 20}
    adj = dict(zip(rows, holm([r["p"] for r in rows.values()])))
    screened = [k for k, r in rows.items() if r["p_train"] < 0.10]
    adj_test = dict(zip(screened, holm([rows[k]["p_test"] for k in screened]))) if screened else {}
    print("  driver | days | full panel: slope [95%], p, Holm p, Spearman, circular-shift p | train: slope, p | test: "
          "slope, p (1-sided) | R2 oos | verdict")
    for k, r in rows.items():
        surv = k in screened and adj_test[k] < 0.05 and r["r2_oos"] > 0
        r["verdict"] = "SURVIVES" if surv else ("screened, not confirmed" if k in screened else "no")
        if k == "weekday":
            print(f"  {LABEL[k]} | {r['n']} | F(6) {r['stat']:.2f}, p {r['p']:.3f}, Holm {adj[k]:.2f} | train p "
                  f"{r['p_train']:.3f} | test p {r['p_test']:.3f} | {r['r2_oos']:+.2f} | {r['verdict']}")
            print("    means Mon..Sun: " + ", ".join(f"{v:.1f}" for v in r["means"].values()))
        else:
            print(f"  {LABEL[k]} | {r['n']} | {r['slope']:+.2f} [{r['lo']:+.2f}, {r['hi']:+.2f}], p {r['p']:.3f}, "
                  f"Holm {adj[k]:.2f}, rho {r['rho']:+.2f}, shift p {r['p_shift']:.2f} | {r['slope_train']:+.2f}, p "
                  f"{r['p_train']:.3f} | "
                  f"{r['slope_test']:+.2f}, p {r['p_test']:.3f}"
                  + (f" (Holm {adj_test[k]:.3f})" if k in adj_test else "") + f" | {r['r2_oos']:+.2f} | "
                  + r["verdict"])
    return rows


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--cache", default="/tmp/jackpot_days_cache")
    ap.add_argument("--sigs", action="store_true")
    ap.add_argument("--txs", type=int, metavar="N")
    ap.add_argument("--prices", type=int, metavar="N")
    ap.add_argument("--market", action="store_true")
    ap.add_argument("--launches", action="store_true")
    a = ap.parse_args()
    cache = Path(a.cache)
    cache.mkdir(parents=True, exist_ok=True)
    if a.sigs:
        cmd_sigs(cache)
    elif a.txs:
        cmd_txs(cache, a.txs)
    elif a.prices:
        cmd_prices(cache, a.prices)
    elif a.market:
        cmd_market(cache)
    elif a.launches:
        cmd_launches(cache)
    else:
        report(cache)


if __name__ == "__main__":
    main()
