"""Old-history backtest (Ideas #400, Nov 13; the owner: "can't you backtest over a huge period instead of me having
to wait weeks", then yes to the cost check and "go write that up").

Today's BOOST rule on the weeks before the bot recorded: every pump.fun coin that crossed 60% of the graduation price
from Jul 21 (BOOST began) to Oct 16, rebuilt from Dune's copy of every pump.fun trade (dex_solana.trades: the curve
and PumpSwap), then scored by the paper system's own code: the real ShadowBook (its candle replay, its second-by-second
replay, the 2 h curve sale and the 30 s hybrid) on a scratch journal, read as the certification reads it
(certify.eligible: the rule's buys, daytime only) at the audited costs.

WHAT IT CAN AND CAN'T SAY (research/HISTORY_BACKTEST_NOV13.md):
- Jul-Sep is NOT fresh for the rule: its 85% level and no stop were chosen on downloaded Jul-Sep climbs (the Sept 28
  sweep, research/entry_rules_study.py). This run adds every coin (not a downloaded sample), today's exits, week by
  week, so it answers "how does the rule do in a cold month", and gives V (its cut chosen on F) and night a second
  look on weeks they were never chosen on. It proves nothing about today's edge: that is the certification's job.
- Sep 25 - Oct 15 overlaps F (already read): the same days scored both ways check the method (`calibrate`).
- Not rebuilt: pump.fun's mayhem flag (no buyback: ~1 in 5 curves; graduated mayhem coins count here, so the result
  leans low), the creator fee check, the holders read, the slot limit and real fills.

BLINDING: no query reaches 2026-10-17 00:00 UTC (BLIND_FROM) or later; the last triggers are cut TAIL_S before it
so every exit the replay needs ends before it. Nothing here reads the bot's journal.

  python research/history_backtest.py discover              # which pump.fun tables Dune has (a few credits)
  python research/history_backtest.py fetch --day 2026-08-01  # one day: prints its size (the cost probe)
  python research/history_backtest.py fetch --from 2026-07-21 --to 2026-10-16 --every 3
  python research/history_backtest.py replay                # scores what was fetched; prints the weeks
  python research/history_backtest.py calibrate             # the F days, both ways

The Dune key: DUNE_API_KEY in the environment, or (in Claude's cloud session) injected by the network proxy for
api.dune.com, so it is never in this file, a log or the chat.
"""

from __future__ import annotations

import argparse
import asyncio
import bisect
import gzip
import json
import math
import os
import statistics
import sys
import time
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "research"))

from memebot.constants import (  # noqa: E402
    PUMP_AMM_PROGRAM,
    PUMP_CURVE_K,
    PUMP_PROGRAM,
    PUMP_TOTAL_SUPPLY_TOKENS,
)
from memebot.strategy.boost import GRAD_PRICE_SOL  # noqa: E402

DAY = 86400.0
SOL = "So11111111111111111111111111111111111111112"
API = "https://api.dune.com/api/v1"
OUT = ROOT / "research" / "history_backtest"
RAW = OUT / "raw"                 # the fetched days (large: not committed; .gitignore)
FIRST_DAY = "2026-07-21"          # pump.fun's BOOST buyback began (research/DEEP_RESEARCH.md #11)
F_FROM, F_UNTIL = "2026-09-25", "2026-10-16"   # F (research/shadow_oct16.csv): already read
BLIND_FROM = datetime(2026, 10, 17, tzinfo=timezone.utc).timestamp()
CREATED_LOOKBACK_S = 13 * 3600.0  # a coin's first trade is looked for this far back (the rule's max age is 12 h)
WAIT_S = 120 * 60.0               # buy_wait_minutes
TAIL_S = 6.25 * 3600.0            # after a trigger: the 2 h buy wait, the 2 h curve sale (+5 min), and margin
LAST_TRIGGER = BLIND_FROM - TAIL_S
SEC_LEAD_S = 240.0                # 1-second bars from this long before the first 85% (the path's 180 s lead)
MAX_MAX_AGE_H = 12.0
JACKPOT = 100.0


def utc(day: str) -> float:
    return datetime.strptime(day, "%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp()


def stamp(ts: float) -> str:
    return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def day_of(ts: float) -> str:
    return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%d")


class Blinded(ValueError):
    pass


def window(day: str) -> tuple[float, float, float, float]:
    """(lo, d0, d1, hi): the query's span and its triggers' day. Refuses a day whose data would reach the blind."""
    d0 = utc(day)
    if d0 < utc(FIRST_DAY):
        raise ValueError(f"{day} is before BOOST began ({FIRST_DAY})")
    d1 = min(d0 + DAY, LAST_TRIGGER)
    if d1 <= d0:
        raise Blinded(f"{day}: its trades would reach {stamp(BLIND_FROM)} UTC (the blinded window)")
    hi = d1 + TAIL_S
    if hi > BLIND_FROM + 1e-6:
        raise Blinded(f"{day}: the query would reach past {stamp(BLIND_FROM)} UTC")
    return d0 - CREATED_LOOKBACK_S, d0, d1, hi


def _months(lo: float, hi: float) -> str:
    out, d = set(), datetime.fromtimestamp(lo, tz=timezone.utc).replace(day=1, hour=0, minute=0, second=0)
    end = datetime.fromtimestamp(hi, tz=timezone.utc)
    while d <= end:
        out.add(d.strftime("%Y-%m-%d"))
        d = (d + timedelta(days=32)).replace(day=1)
    return ", ".join(f"DATE '{m}'" for m in sorted(out))


def day_sql(day: str, watch: float, buy: float) -> str:
    """One trigger day: a row a coin ('c': its trigger, first 85%, graduation, the 5-minute tape), 1-minute bars
    ('m') from 15 minutes before the trigger to the end of its hold, and 1-second bars ('s') around the buy and the
    sale, for the coins that reached the buy level within the wait. Prices in SOL a token, from each trade's amounts."""
    lo, d0, d1, hi = window(day)
    g_watch, g_buy = watch * GRAD_PRICE_SOL, buy * GRAD_PRICE_SOL
    return f"""
WITH t AS (
  SELECT block_time, block_slot * 1000000 + tx_index * 1000 + coalesce(outer_instruction_index, 0) AS k,
         project_program_id = '{PUMP_AMM_PROGRAM}' AS pool,
         IF(token_sold_mint_address = '{SOL}', token_bought_mint_address, token_sold_mint_address) AS mint,
         IF(token_sold_mint_address = '{SOL}', token_sold_amount, token_bought_amount) AS sol,
         IF(token_sold_mint_address = '{SOL}', token_bought_amount, token_sold_amount) AS tok
  FROM dex_solana.trades
  WHERE block_month IN ({_months(lo, hi)})
    AND block_time >= TIMESTAMP '{stamp(lo)}' AND block_time < TIMESTAMP '{stamp(hi)}'
    AND project_program_id IN ('{PUMP_PROGRAM}', '{PUMP_AMM_PROGRAM}')
    AND (token_sold_mint_address = '{SOL}' OR token_bought_mint_address = '{SOL}')
),
p AS (SELECT *, sol / tok AS px FROM t WHERE tok > 0 AND sol > 0),
coins AS (
  SELECT mint, min(block_time) FILTER (WHERE NOT pool) AS created,
         min(block_time) FILTER (WHERE NOT pool AND px >= {g_watch!r}) AS t60,
         min(block_time) FILTER (WHERE pool) AS first_pool
  FROM p GROUP BY mint
),
trig AS (SELECT * FROM coins WHERE t60 >= TIMESTAMP '{stamp(d0)}' AND t60 < TIMESTAMP '{stamp(d1)}'),
info AS (
  SELECT r.mint, r.created, r.t60, r.first_pool,
         min_by(p.px, p.k) FILTER (WHERE NOT p.pool AND p.px >= {g_watch!r}) AS px60,
         min(p.block_time) FILTER (WHERE NOT p.pool AND p.px >= {g_buy!r} AND p.block_time >= r.t60
                                   AND p.block_time < r.t60 + INTERVAL '{int(WAIT_S)}' SECOND) AS t85,
         max(p.block_time) FILTER (WHERE NOT p.pool) AS last_curve,
         sum(p.sol) FILTER (WHERE NOT p.pool AND p.block_time >= r.t60 - INTERVAL '300' SECOND
                            AND p.block_time < r.t60) AS tape_vol,
         count(*) FILTER (WHERE NOT p.pool AND p.block_time >= r.t60 - INTERVAL '300' SECOND
                          AND p.block_time < r.t60) AS tape_n
  FROM trig r JOIN p ON p.mint = r.mint
  GROUP BY r.mint, r.created, r.t60, r.first_pool
),
w AS (SELECT mint, t60, t85, IF(first_pool IS NOT NULL, last_curve) AS g FROM info WHERE t85 IS NOT NULL),
j AS (
  SELECT p.mint, p.block_time, p.k, p.pool, p.px, p.sol, w.t85, w.g FROM p JOIN w ON p.mint = w.mint
  WHERE p.block_time >= w.t60 - INTERVAL '15' MINUTE AND p.block_time < w.t85 + INTERVAL '245' MINUTE
),
mins AS (
  SELECT mint, date_trunc('minute', block_time) AS b, pool, min_by(px, k) AS o, max(px) AS h, min(px) AS l,
         max_by(px, k) AS c, sum(sol) AS vol, count(*) AS n
  FROM j GROUP BY 1, 2, 3
),
secs AS (
  SELECT mint, date_trunc('second', block_time) AS b, pool, min_by(px, k) AS o, max(px) AS h, min(px) AS l,
         max_by(px, k) AS c, sum(sol) AS vol, count(*) AS n
  FROM j
  WHERE block_time >= t85 - INTERVAL '{int(SEC_LEAD_S)}' SECOND
    AND block_time < IF(g IS NOT NULL AND g < t85 + INTERVAL '60' MINUTE, g + INTERVAL '420' SECOND,
                        t85 + INTERVAL '900' SECOND)
  GROUP BY 1, 2, 3
)
SELECT 'c' AS kind, mint, to_unixtime(t60) AS ts, false AS pool, px60 AS o, CAST(NULL AS DOUBLE) AS h,
       CAST(NULL AS DOUBLE) AS l, CAST(NULL AS DOUBLE) AS c, coalesce(tape_vol, 0) AS vol, tape_n AS n,
       to_unixtime(created) AS created, to_unixtime(t85) AS t85,
       to_unixtime(IF(first_pool IS NOT NULL, last_curve)) AS g
FROM info
UNION ALL
SELECT 'm', mint, to_unixtime(b), pool, o, h, l, c, vol, n, CAST(NULL AS DOUBLE), CAST(NULL AS DOUBLE),
       CAST(NULL AS DOUBLE) FROM mins
UNION ALL
SELECT 's', mint, to_unixtime(b), pool, o, h, l, c, vol, n, CAST(NULL AS DOUBLE), CAST(NULL AS DOUBLE),
       CAST(NULL AS DOUBLE) FROM secs
"""


def discover_sql(day: str = "2026-08-01") -> list[str]:
    """Cheap checks before any spend: does dex_solana.trades carry pump.fun's curve and PumpSwap on a Jul-Sep day,
    under which project names; and which decoded pump.fun tables exist (reserves, the mayhem flag)."""
    d = utc(day)
    window(day)
    return [f"""
SELECT project, project_program_id, count(*) AS trades, count(DISTINCT IF(token_sold_mint_address = '{SOL}',
       token_bought_mint_address, token_sold_mint_address)) AS coins, min(block_time) AS first, max(block_time) AS last
FROM dex_solana.trades
WHERE block_month = DATE '{day[:8]}01' AND block_date = DATE '{day}'
  AND project_program_id IN ('{PUMP_PROGRAM}', '{PUMP_AMM_PROGRAM}')
GROUP BY 1, 2""", "SHOW TABLES FROM pumpdotfun_solana LIKE '%create%'",
            f"-- {stamp(d)}: the day the checks read"]


# ---------------------------------------------------------------------------------------------------------- Dune

def _request(method: str, path: str, body: dict | None = None) -> dict:
    req = urllib.request.Request(f"{API}{path}", method=method,
                                 data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Content-Type": "application/json",
                                          # the proxy replaces it in Claude's cloud session; never printed
                                          "X-Dune-Api-Key": os.environ.get("DUNE_API_KEY", "injected-by-proxy")})
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.loads(r.read().decode())


def run_sql(sql: str, performance: str = "medium", poll_s: float = 5.0, limit: int = 50_000) -> tuple[list, dict]:
    """(rows, the execution's metadata): Dune's execute-SQL endpoint, polled, then every page of the result."""
    ex = _request("POST", "/sql/execute", {"sql": sql, "performance": performance})["execution_id"]
    while True:
        st = _request("GET", f"/execution/{ex}/status")
        state = st.get("state", "")
        if state.endswith("COMPLETED"):
            break
        if state.endswith(("FAILED", "CANCELLED", "EXPIRED")):
            raise RuntimeError(f"Dune: {state}: {st.get('error') or ''}")
        time.sleep(poll_s)
    rows, offset, meta = [], 0, {}
    while offset is not None:
        page = _request("GET", f"/execution/{ex}/results?limit={limit}&offset={offset}")
        res = page.get("result") or {}
        rows += res.get("rows") or []
        meta = res.get("metadata") or meta
        offset = page.get("next_offset")
    return rows, {**meta, **{k: st.get(k) for k in ("execution_cost_credits", "execution_started_at",
                                                      "execution_ended_at") if k in st}}


# -------------------------------------------------------------------------------------------------------- fetch

def raw_path(day: str) -> Path:
    return RAW / f"day_{day}.json.gz"


def fetch(days: list[str], watch: float, buy: float) -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    for day in days:
        path = raw_path(day)
        if path.exists():
            print(f"{day}: already fetched")
            continue
        t0 = time.time()
        rows, meta = run_sql(day_sql(day, watch, buy))
        blob = gzip.compress(json.dumps(rows, separators=(",", ":")).encode())
        path.write_bytes(blob)
        coins = sum(r["kind"] == "c" for r in rows)
        print(f"{day}: {coins} triggers, {len(rows):,} rows, {meta.get('result_set_bytes', 0) / 1e6:.1f} MB at Dune, "
              f"{len(blob) / 1e6:.1f} MB saved, credits {meta.get('execution_cost_credits', '?')}, "
              f"{time.time() - t0:.0f} s")


def days_between(a: str, b: str, every: int = 1) -> list[str]:
    out, d = [], utc(a)
    while d <= utc(b):
        out.append(day_of(d))
        d += every * DAY
    return out


# ------------------------------------------------------------------------------------------------------- replay

class HistoryApi:
    """The shadow book's lookups (pump.fun's swap-api shape: graduated_at, candles, trades_between, trades_before)
    answered from the fetched bars: a 1-second bar is one trade row at its close; outside the seconds kept, a
    minute's close stands for that minute."""

    def __init__(self, coins: dict[str, dict], minutes: dict[str, list], seconds: dict[str, list]):
        self.coins, self.minutes, self.seconds = coins, minutes, seconds
        self._ticks: dict[str, list] = {}

    async def graduated_at(self, mint: str) -> float | None:
        return self.coins[mint]["g"]

    async def candles(self, mint: str, created_ms: int, before_s: float, **_) -> list[tuple]:
        return [(b[0], b[1], b[2], b[3], b[4]) for b in self.minutes.get(mint, [])
                if created_ms / 1000 <= b[0] < before_s]

    def ticks(self, mint: str) -> list[list]:
        if mint not in self._ticks:
            secs = self.seconds.get(mint, [])
            covered = {s[0] - s[0] % 60 for s in secs}
            rows = [[s[0], "", True, s[5], 0.0, s[4]] for s in secs]
            rows += [[m[0] + 59, "", True, m[5], 0.0, m[4]] for m in self.minutes.get(mint, [])
                     if m[0] not in covered]
            self._ticks[mint] = sorted(rows, key=lambda r: r[0])
        return self._ticks[mint]

    async def trades_between(self, mint: str, since_s: float | None, before_s: float, pages: int = 10):
        rows = [r for r in self.ticks(mint) if (since_s is None or r[0] >= since_s) and r[0] < before_s]
        return (rows[-100 * pages:] if since_s is None else rows), True

    async def trades_before(self, mint: str, before_s: float, pages: int = 3):
        rows = [r for r in self.ticks(mint) if r[0] < before_s]
        return rows[-100 * pages:], True


def load_days(paths: list[Path]) -> tuple[dict, dict, dict]:
    coins: dict[str, dict] = {}
    minutes: dict[str, list] = {}
    seconds: dict[str, list] = {}
    for path in paths:
        for r in json.loads(gzip.decompress(path.read_bytes())):
            m = r["mint"]
            if r["kind"] == "c":
                # the first trade at the watch level; the level itself where the data lost that trade's order
                px60 = float(r["o"]) if r.get("o") is not None else WATCH_FALLBACK * GRAD_PRICE_SOL
                coins[m] = {"t60": float(r["ts"]), "px60": px60, "created": r.get("created"),
                            "t85": r.get("t85"), "g": r.get("g"), "tape_vol": float(r.get("vol") or 0.0),
                            "tape_n": int(r.get("n") or 0), "k": r.get("k"), "cfee": r.get("cfee")}
            else:
                bar = bar_of(r)
                if bar is not None:
                    (minutes if r["kind"] == "m" else seconds).setdefault(m, []).append(bar)
    for d in (minutes, seconds):
        for m, bars in d.items():
            d[m] = merged(bars)
    return coins, minutes, seconds


WATCH_FALLBACK = 0.60   # Config().strategies.boost.entry_frac


def bar_of(r: dict) -> list | None:
    """[ts, open, high, low, close, volume, pool] from a fetched row. An open or close the data couldn't order
    (Nov 14: rows without their place in the block) takes the bar's other end, else its low; a bar without a high or
    low is left out."""
    h, lo = r.get("h"), r.get("l")
    if h is None or lo is None:
        return None
    o = r["o"] if r.get("o") is not None else r.get("c")
    c = r["c"] if r.get("c") is not None else r.get("o")
    o, c = (lo if o is None else o), (lo if c is None else c)
    return [float(r["ts"]), float(o), float(h), float(lo), float(c), float(r.get("vol") or 0.0), bool(r.get("pool"))]


def merged(bars: list[list]) -> list[list]:
    """One bar a time stamp: the graduation's minute (or second) has a curve bar and a pool bar; the curve's comes
    first (it opens the bar), the pool's last (it closes it)."""
    out: list[list] = []
    for b in sorted(bars, key=lambda b: (b[0], b[6])):
        if out and out[-1][0] == b[0]:
            a = out[-1]
            out[-1] = [a[0], a[1], max(a[2], b[2]), min(a[3], b[3]), b[4], a[5] + b[5], b[6]]
        else:
            out.append(list(b))
    return out


POLL_S = 5.0   # the scanner looks every scan_interval_s (Config().strategies.boost.scan_interval_s)
STANDARD_K_TOL = 0.02   # memebot/strategy/boost.py standard_curve()


def sighting(c: dict, secs: list | None, entry: float = 0.60, top: float = 0.97,
             below_peak_pct: float = 15.0) -> tuple[float, float] | None:
    """(time, price) of the live scanner's trigger, looking every POLL_S as BoostScanner.scan judges a coin: ONCE, at
    the first look that finds it at `entry` or more of the graduation price; past `top` then, or more than
    `below_peak_pct` under its high since it first crossed `entry`, it is skipped for good. None for a coin it never
    triggers on: one that jumps past 97% or graduates between looks, or spikes and falls back before the look (Nov 15:
    the laptop's run counted ~1,400 coins a day crossing 60%, ~4x the home PC's scanner on full days). A coin still
    under the buy level minutes after its first 60% trade is judged at the first look after that trade."""
    t60, t85, g = c["t60"], c.get("t85"), c.get("g")
    first = math.ceil(t60 / POLL_S) * POLL_S
    if t85 is None or t85 - t60 > SEC_LEAD_S or not secs:
        return first, c["px60"]
    stamps = [b[0] for b in secs]
    end = min(g if g is not None else math.inf, t85 + 600.0)
    p = first
    while p < end:
        i = bisect.bisect_left(stamps, p) - 1          # the last second that ended by the look
        if i >= 0:
            bar = secs[i]
            if bar[6]:                                # already trading in its pool: graduated between looks
                return None
            x = bar[4] / GRAD_PRICE_SOL
            if x >= entry:                            # judged now, once
                high = max([b[2] for b in secs[:i + 1] if b[0] >= t60 - 1 and not b[6]] + [bar[4]])
                if x > top or (1 - bar[4] / high) * 100 > below_peak_pct:
                    return None
                return p, bar[4]
        p += POLL_S
    return None


def trigger_of(mint: str, c: dict):
    """The scanner's trigger: the coin first seen at 60%+ (its first trade there), if not older than the rule's
    12 h. The 5-minute tape is the chain's (tape_src "dune"). None for a coin the scanner would skip."""
    from memebot.strategy.boost import BoostTrigger

    created = c["created"] if c["created"] is not None else c["t60"]
    if c["t60"] - created > MAX_MAX_AGE_H * 3600:
        return None
    px = c["px60"]
    return BoostTrigger(mint, mint[:6], c["t60"], px * PUMP_TOTAL_SUPPLY_TOKENS, px / GRAD_PRICE_SOL, 0.0,
                        created, math.sqrt(PUMP_CURVE_K * px),
                        features={"tape_vol_5m_sol": round(c["tape_vol"], 3), "tape_n_trades": c["tape_n"],
                                  "tape_src": "dune", "rule_check": "pass", "history": "dune"})


async def replay(coins: dict, minutes: dict, seconds: dict, db: str):
    """The paper system's own scoring of each trigger: a scratch journal, the bot's ShadowBook with its default
    settings (the current rule and exits), fed by HistoryApi, day by day (its stages only look 14 days back)."""
    from memebot.cli import boost_book
    from memebot.config import Config
    from memebot.portfolio.store import Store

    cfg = Config()
    api = HistoryApi(coins, minutes, seconds)
    store = Store(db)
    book = boost_book(cfg, store, api=api, record_api=api)
    by_day: dict[str, list[str]] = {}
    for m, c in coins.items():
        by_day.setdefault(day_of(c["t60"]), []).append(m)
    boost = cfg.strategies.boost
    book.history_counts = counts = {"crossed": 0, "not standard": 0, "unseen": 0, "too old": 0, "creator fee": 0}
    for day in sorted(by_day):
        for m in sorted(by_day[day], key=lambda m: coins[m]["t60"]):
            c = coins[m]
            counts["crossed"] += 1
            # the scanner's standard_curve(): mayhem curves and other settings aren't triggers (unknown: kept)
            if c.get("k") is not None and abs(float(c["k"]) - 1) > STANDARD_K_TOL:
                counts["not standard"] += 1
                continue
            seen = sighting(c, seconds.get(m), boost.entry_frac, boost.max_frac, boost.max_below_peak_pct)
            if seen is None:
                counts["unseen"] += 1
                continue
            trig = trigger_of(m, {**c, "t60": seen[0], "px60": seen[1]})
            if trig is None:
                counts["too old"] += 1
                continue
            if c.get("cfee") is not None and float(c["cfee"]) > boost.max_creator_fee_bps:
                counts["creator fee"] += 1      # recorded, as live, but the rule doesn't buy it
                trig.features["rule_check"] = "creator fee"
            st = book.record(trig, traded=True)
            st.decision = "bought"
        now = utc(day) + 2 * DAY
        for _ in range(5):   # each stage over every trade of the day; a second pass only for what the first unlocked
            n = await book.resolve_once(now, max_checks=10**6)
            n += await book.paths_once(now, max_n=10**6) + await book.late_exits_once(now, max_n=10**6)
            if not n:
                break
        book.policy_once(now, max_n=10**6)
    return book, store


def scored(book) -> list[dict]:
    """The rule's buys as the certification counts them (certify.eligible), closed, at the audited costs."""
    from memebot.strategy.certify import eligible

    trades = book.all_trades()
    real, c0 = book.realistic_costs, book.costs
    out = []
    for t in eligible(book, trades):
        if not t.closed:
            continue
        grad = t.graduated_at is not None
        ret = real.renet(c0, book.result(t), grad) if real is not None and c0 is not None else book.result(t)
        fixed = real.renet(c0, t.ret_pct, grad) if real is not None and c0 is not None else t.ret_pct
        out.append({"ts": t.entry_ts or t.ts, "day": day_of(t.entry_ts or t.ts), "ret": ret, "grad": grad,
                    "jack": ret >= JACKPOT, "busy": (t.features.get("tape_vol_5m_sol") or 0.0) >= 100.6,
                    "mint": t.mint, "fixed": fixed, "reason": t.policy_reason or t.tick_reason or t.reason,
                    "entry_x": (t.entry_price or t.price_sol) / GRAD_PRICE_SOL})
    return sorted(out, key=lambda r: r["ts"])


def week_lines(rows: list[dict], triggers: dict[str, int]) -> list[str]:
    weeks: dict[str, list[dict]] = {}
    for r in rows:
        d = datetime.strptime(r["day"], "%Y-%m-%d")
        weeks.setdefault((d - timedelta(days=d.weekday())).strftime("%Y-%m-%d"), []).append(r)
    lines = [f"{'week of':10}  {'buys':>5}  {'mean a buy':>10}  {'median':>7}  {'graduated':>9}  {'jackpots':>8}"]
    for w in sorted(weeks):
        xs = weeks[w]
        rets = [x["ret"] for x in xs]
        lines.append(f"{w:10}  {len(xs):5}  {statistics.mean(rets):+9.1f}%  {statistics.median(rets):+6.1f}%  "
                     f"{sum(x['grad'] for x in xs) / len(xs):9.0%}  {sum(x['jack'] for x in xs) / len(xs):8.1%}")
    rets = [x["ret"] for x in rows]
    if rets:
        lines.append(f"{'all':10}  {len(rets):5}  {statistics.mean(rets):+9.1f}%  {statistics.median(rets):+6.1f}%  "
                     f"{sum(x['grad'] for x in rows) / len(rows):9.0%}  "
                     f"{sum(x['jack'] for x in rows) / len(rows):8.1%}")
        s = sorted(rets)
        trim = s[:max(1, len(s) - len(s) // 100)]
        lines.append(f"{'robust':10}  p10 {s[len(s) // 10]:+.1f}%  p25 {s[len(s) // 4]:+.1f}%  p75 "
                     f"{s[3 * len(s) // 4]:+.1f}%  p90 {s[9 * len(s) // 10]:+.1f}%  mean without the top 1% "
                     f"{statistics.mean(trim):+.1f}%  over +1,000%: {sum(r > 1000 for r in s)}")
    lines.append(f"triggers a day (seen in range by the scanner's look): {statistics.mean(triggers.values()):.0f}"
                 if triggers else "")
    return lines


def top_lines(rows: list[dict], n: int = 5) -> list[str]:
    """The biggest results, to check by hand (a broken price shows up here first)."""
    return [f"  top: {r['day']} {r['mint']} {r['ret']:+,.0f}% ({r['reason']}; bought at {r['entry_x']:.2f}x the "
            f"graduation price, graduated {r['grad']})" for r in sorted(rows, key=lambda r: -r["ret"])[:n]]


def match_f(rows: list[dict], coins: dict, days: set[str]) -> list[str]:
    """The same coins both ways: F's own shadow trades (research/shadow_oct16.csv, already read) against this replay,
    coin by coin, on the fixed 300 s sale at the audited costs. Also how many of F's triggers this data has."""
    import csv

    from memebot.config import Config
    from memebot.risk.costs import CostModel
    from memebot.strategy.boost import ShadowBook

    cfg = Config()   # the costs F's studies re-net with (research/jackpot_predictor_study.load)
    ref = ShadowBook(cfg.strategies.boost, None, costs=CostModel(cfg.execution))
    real, c0 = ref.realistic_costs, ref.costs
    mine = {r["mint"]: r for r in rows}
    f_trig, f_rows = set(), []
    with open(ROOT / "research" / "shadow_oct16.csv", newline="", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            if r["time_utc"][:10] not in days:
                continue
            f_trig.add(r["mint"])
            if r.get("bought_by_rule") == "True" and r.get("closed") == "True" and r.get("ret_pct") not in ("", None):
                grad = r.get("graduated") == "True"
                f_rows.append((r["mint"], real.renet(c0, float(r["ret_pct"]), grad), grad))
    both = [(m, f, g, mine[m]) for m, f, g in f_rows if m in mine]
    out = [f"F's triggers on these days: {len(f_trig):,}; in this data's triggers: {len(f_trig & set(coins)):,}; "
           f"F's closed rule buys: {len(f_rows)}, bought here too: {len(both)}"]
    if both:
        fs, hs = [b[1] for b in both], [b[3]["fixed"] for b in both]
        diffs = sorted(abs(a - b) for a, b in zip(fs, hs))
        out.append(f"  the same {len(both)} coins, fixed 300 s sale: F mean {statistics.mean(fs):+.1f}% (median "
                   f"{statistics.median(fs):+.1f}%), here {statistics.mean(hs):+.1f}% (median "
                   f"{statistics.median(hs):+.1f}%); gap a coin: median {diffs[len(diffs) // 2]:.1f} points, "
                   f"within 5 points {sum(d <= 5 for d in diffs) / len(diffs):.0%}; graduated agree "
                   f"{sum(b[2] == b[3]['grad'] for b in both) / len(both):.0%}")
        worst = sorted(both, key=lambda b: -abs(b[1] - b[3]["fixed"]))[:3]
        out += [f"  apart: {m} F {f:+.1f}% here {h['fixed']:+.1f}%" for m, f, _, h in worst]
    # Nov 15: the coins the home PC's scanner saw against the ones it didn't, on the same days (the rule's buys here)
    for lab, sub in (("the PC's scanner saw them", [r for r in rows if r["mint"] in f_trig]),
                     ("it never saw them", [r for r in rows if r["mint"] not in f_trig])):
        if sub:
            rs = [r["ret"] for r in sub]
            out.append(f"  {lab}: {len(sub)} buys here, mean {statistics.mean(rs):+.1f}% (median "
                       f"{statistics.median(rs):+.1f}%), graduated {sum(r['grad'] for r in sub) / len(sub):.0%}")
    return out


def daily_lines(book, days: set[str]) -> list[str]:
    """Day by day, this replay's triggers and rule buys (the buy level reached, any hour) against the home PC's
    shadow book on the same days (F: its triggers and bought_by_rule): the population check. The PC's scanner was down
    for parts of the early days; Oct 5 on it ran all day."""
    import csv

    f: dict[str, list[int]] = {}
    with open(ROOT / "research" / "shadow_oct16.csv", newline="", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            d = r["time_utc"][:10]
            if d in days:
                x = f.setdefault(d, [0, 0])
                x[0] += 1
                x[1] += r.get("bought_by_rule") == "True"
    h: dict[str, list[int]] = {}
    for t in book.all_trades():
        x = h.setdefault(day_of(t.ts), [0, 0])
        x[0] += 1
        x[1] += bool(t.closed and not t.no_entry)
    c = getattr(book, "history_counts", {})
    out = [f"coins crossing 60%: {c.get('crossed', 0):,}; not a standard curve (mayhem, other settings): "
           f"{c.get('not standard', 0):,}; judged out at the scanner's first look (past 97%, 15%+ under its high, or "
           f"graduated between looks): {c.get('unseen', 0):,}; older than {MAX_MAX_AGE_H:g} h: "
           f"{c.get('too old', 0):,}; creator fee over the cut: {c.get('creator fee', 0):,}",
           f"{'day':10}  {'triggers here':>13}  {'F':>5}  {'rule buys here':>14}  {'F':>5}"]
    for d in sorted(days):
        out.append(f"{d:10}  {h.get(d, [0, 0])[0]:13,}  {f.get(d, [0, 0])[0]:5,}  {h.get(d, [0, 0])[1]:14,}  "
                   f"{f.get(d, [0, 0])[1]:5,}")
    return out


def main(argv: list[str] | None = None) -> int:
    from memebot.config import Config

    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("discover")
    f = sub.add_parser("fetch")
    f.add_argument("--day")
    f.add_argument("--from", dest="since", default=FIRST_DAY)
    f.add_argument("--to", dest="until", default=day_of(LAST_TRIGGER))
    f.add_argument("--every", type=int, default=1, help="every Nth day (a cheaper, evenly spread sample)")
    sub.add_parser("replay")
    sub.add_parser("calibrate")
    a = ap.parse_args(argv)
    boost = Config().strategies.boost
    if a.cmd == "discover":
        for sql in discover_sql()[:2]:
            rows, meta = run_sql(sql, performance="medium")
            print(json.dumps(rows, indent=1, default=str)[:4000])
            print(f"  (credits {meta.get('execution_cost_credits', '?')})")
        return 0
    if a.cmd == "fetch":
        try:
            days = [a.day] if a.day else days_between(a.since, a.until, a.every)
            for d in days:
                window(d)
        except (Blinded, ValueError) as exc:
            print(f"REFUSED: {exc}")
            return 1
        fetch(days, boost.entry_frac, boost.buy_frac or boost.entry_frac)
        return 0
    paths = sorted(RAW.glob("day_*.json.gz"))
    if a.cmd == "calibrate":
        paths = [p for p in paths if F_FROM <= p.name[4:14] <= F_UNTIL]
    if not paths:
        print("nothing fetched yet: run fetch first")
        return 1
    coins, minutes, seconds = load_days(paths)
    db = str(OUT / "scratch_journal.db")
    Path(db).unlink(missing_ok=True)
    book, store = asyncio.run(replay(coins, minutes, seconds, db))
    rows = scored(book)
    triggers: dict[str, int] = {}
    for t in book.all_trades():
        triggers[day_of(t.ts)] = triggers.get(day_of(t.ts), 0) + 1
    hc = getattr(book, "history_counts", {})
    print(f"{len(paths)} days fetched, {len(coins):,} coins crossing 60%, {sum(triggers.values()):,} seen in range by "
          f"the scanner's look ({hc.get('unseen', 0):,} never), {len(rows):,} of the rule's buys scored (daytime, at "
          f"the audited costs; the paper system's own replay)")
    print("\n".join(week_lines(rows, triggers) + top_lines(rows)))
    if a.cmd == "calibrate":
        import jackpot_predictor_study as jp

        days = {p.name[4:14] for p in paths}
        f_rows = [b for b in jp.load() if b.look and F_FROM <= b.day <= F_UNTIL and b.day in days]
        if f_rows:
            rs = sorted(b.ret for b in f_rows)
            print(f"F on the same days (the home PC's shadow book): {len(f_rows)} look buys, mean "
                  f"{statistics.mean(rs):+.1f}% a buy (median {statistics.median(rs):+.1f}%), graduated "
                  f"{sum(b.grad for b in f_rows) / len(f_rows):.0%}")
        print("\n".join(match_f(rows, coins, days) + daily_lines(book, days)))
    store.conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
