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
import collections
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
        write_whole(path, blob)
        coins = sum(r["kind"] == "c" for r in rows)
        print(f"{day}: {coins} triggers, {len(rows):,} rows, {meta.get('result_set_bytes', 0) / 1e6:.1f} MB at Dune, "
              f"{len(blob) / 1e6:.1f} MB saved, credits {meta.get('execution_cost_credits', '?')}, "
              f"{time.time() - t0:.0f} s")


def write_whole(path: Path, blob: bytes) -> None:
    """A file that is either complete or absent: an interrupted run (Ctrl-C, a full disk) left half a day file that
    the next run took for a finished one and then couldn't read."""
    tmp = path.with_name(path.name + ".part")
    tmp.write_bytes(blob)
    replace(tmp, path)


def replace(src: Path | str, dst: Path | str, tries: int = 40, wait_s: float = 0.25) -> None:
    """os.replace, retried on Windows' "Access is denied": an antivirus or the search indexer briefly holds a file
    that was just written (Nov 21: the laptop's fresh-data pack stopped on pack_stamps.json). ~10 s at most."""
    for i in range(tries):
        try:
            os.replace(src, dst)
            return
        except PermissionError:
            if i == tries - 1:
                raise
            time.sleep(wait_s)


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
    minute's close stands for that minute (stamped at its last second, so it is never read before it happened).
    Every stretch reads as complete: live, a coin with over 3,000 trades between its buy and its sale is scored on
    pump.fun's 1-second candles instead (ShadowBook.hybrid_seconds_once): the same prices by another road."""

    def __init__(self, coins: dict[str, dict], minutes: dict[str, list], seconds: dict[str, list]):
        self.set(coins, minutes, seconds)

    def set(self, coins: dict[str, dict], minutes: dict[str, list], seconds: dict[str, list]) -> None:
        """One day's coins and bars at a time (Nov 16: every day at once was several GB on the laptop)."""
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

    def curve_closes(self, mint: str) -> list[tuple[float, float]]:
        """(second, last curve price in it), for the look where the day file doesn't carry it (Dune's rows)."""
        g = self.coins[mint].get("g")
        secs = self.seconds.get(mint, [])
        covered = {s[0] - s[0] % 60 for s in secs}
        rows = [(s[0], s[4]) for s in secs if not s[6]]
        rows += [(m[0] + 59, m[4]) for m in self.minutes.get(mint, []) if m[0] not in covered and not m[6]]
        return sorted(r for r in rows if g is None or r[0] < g)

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
                # Nov 16 (history_v2's rows): the scanner's first look that finds the coin, from every trade, and
                # the bot's own look at the buy level. Absent from Dune's rows: worked out from the bars instead
                for key in ("seen", "look"):
                    if key in r:
                        coins[m][key] = r[key]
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
LOOK_LAG_S = 1.0   # a look sees the trades of the seconds that are over (block times are whole seconds)
STANDARD_K_TOL = 0.02   # memebot/strategy/boost.py standard_curve()
# Nov 16 (two real trade files against F, Oct 5): live, the shadow book looks a coin up as it happens. One that
# graduates seconds into the minute after its first 85% close is mostly found graduated before pump.fun serves that
# minute's candle, and is then "never bought" for good (replay_variant: no next candle, graduation known). On 37 such
# coins F entered 11 of the 26 that graduated under 20 s into that minute and 20 of the 21 later ones. A replay with
# every candle in hand buys them all, at the top; the cut below drops as many as it wrongly keeps on those coins.
RACE_S = 10.0


def sighting(c: dict, secs: list | None, entry: float = 0.60, top: float = 0.97,
             below_peak_pct: float = 15.0) -> tuple[float, float] | None:
    """(time, price) of the live scanner's trigger, looking every POLL_S as BoostScanner.scan judges a coin: ONCE, at
    the first look that finds it at `entry` or more of the graduation price; past `top` then, or more than
    `below_peak_pct` under its high since it first crossed `entry`, it is skipped for good. None for a coin it never
    triggers on: one that jumps past 97% or graduates between looks, or spikes and falls back before the look (Nov 15:
    the laptop's run counted ~1,400 coins a day crossing 60%, ~4x the home PC's scanner on full days). A coin still
    under the buy level minutes after its first 60% trade is judged at the first look after that trade.
    Only for day files without the curve pass's own sighting (Dune's rows): history_v2 works it out from every trade
    (`seen`), since these 1-second bars start at the first 85%, minutes after the trigger for most coins."""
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


def first_look(closes: list[tuple[float, float]], g: float | None, entry: float = 0.60
               ) -> tuple[float, float, float] | None:
    """(time, price, high so far) at the scanner's first look that finds the coin at `entry` or more of the graduation
    price and still on its curve; `closes` are (second, last curve price in it) from its first trade at that level on.
    A look at p sees the seconds over by then (LOOK_LAG_S) and nothing of a coin that has completed. The plain-Python
    twin of history_v2's SQL (which reads every trade, so its high is each trade's, not each second's close)."""
    high = 0.0
    for i, (ts, px) in enumerate(closes):
        high = max(high, px)
        p = math.ceil((ts + LOOK_LAG_S) / POLL_S) * POLL_S
        if px < entry * GRAD_PRICE_SOL or (i + 1 < len(closes) and closes[i + 1][0] + LOOK_LAG_S <= p):
            continue
        if g is not None and g + LOOK_LAG_S <= p:
            return None
        return p, px, high
    return None


def look(closes: list[tuple[float, float]], p0: float, g: float | None, buy: float = 0.85, top: float = 0.97,
         check_s: float = 15.0, wait_s: float = 7200.0) -> tuple[str, float]:
    """(decision, time) of the bot's own look at the buy level, as Engine._boost_pending_check makes it on its scans
    (every POLL_S from the trigger at `p0`): the coin is watched for `wait_s`; the first scan that finds it at `buy` or
    more starts the clock, the scan `check_s` later buys it if it is at `buy`..`top` then, else the bot looks again
    every 60 s; a coin that completes its curve first can't be bought ("graduated before 85%", "graduated during the
    15s wait at 85%"). `closes`: (second, last curve price in it) from the trigger's own second on. The decision's
    words are the engine's, so memebot.strategy.boost.decision_class reads them as it reads the journal's.
    Nov 16: without this every shadow entry counted as the rule's buy. On F (Oct 9-14) the bot's look refused 161 of
    the shadow book's 540 entries, and those lost 20% a trade against +4% for the 379 it bought."""
    stamps = [c[0] for c in closes]
    first = due = None
    p = p0 + POLL_S                                   # the trigger's own scan checks the watched coins before it
    while True:
        if p - p0 > wait_s:
            return (f"never reached {buy:.0%}" if first is None else "no look in range before the wait ran out"), p
        if g is not None and g + LOOK_LAG_S <= p:
            return (f"graduated during the {check_s:.0f}s wait at {buy:.0%}" if first is not None
                    else f"graduated before {buy:.0%}"), p
        i = bisect.bisect_right(stamps, p - LOOK_LAG_S) - 1
        x = closes[i][1] / GRAD_PRICE_SOL if i >= 0 else 0.0
        if x >= buy and first is None:
            first, due = p, p + check_s
        if check_s > 0:
            if first is not None and p >= due:
                if buy <= x <= top:
                    return "bought", p
                while due <= p:                       # not in range at the look: again in a minute
                    due += 60.0
        elif x >= buy:
            return ("bought" if x <= top else f"past {top:.0%} before the bot saw it"), p
        # nothing changes before the next trade, the graduation, the next look due or the end of the wait
        nxt = [p0 + wait_s + POLL_S]
        if i + 1 < len(stamps):
            nxt.append(stamps[i + 1] + LOOK_LAG_S)
        if g is not None:
            nxt.append(g + LOOK_LAG_S)
        if first is not None and check_s > 0:
            nxt.append(due)
        p = max(p + POLL_S, p0 + math.ceil((min(nxt) - p0) / POLL_S - 1e-9) * POLL_S)


def trigger_of(mint: str, c: dict, below_peak_pct: float = 0.0):
    """The scanner's trigger: the coin first seen at 60%+ (its first trade there), if not older than the rule's
    12 h. The 5-minute tape is the chain's (tape_src "dune"). None for a coin the scanner would skip."""
    from memebot.strategy.boost import BoostTrigger

    created = c["created"] if c["created"] is not None else c["t60"]
    if c["t60"] - created > MAX_MAX_AGE_H * 3600:
        return None
    px = c["px60"]
    return BoostTrigger(mint, mint[:6], c["t60"], px * PUMP_TOTAL_SUPPLY_TOKENS, px / GRAD_PRICE_SOL, below_peak_pct,
                        created, math.sqrt(PUMP_CURVE_K * px),
                        features={"tape_vol_5m_sol": round(c["tape_vol"], 3), "tape_n_trades": c["tape_n"],
                                  "tape_src": "dune", "rule_check": "pass", "history": "dune", "mayhem": False})


NO_POOL = "waiting for its pool's trades (history: none in the data)"   # decision_class: unknown, never a buy
RACE = "graduated before the candle after its close at the buy level (history)"   # decision_class: look
COUNTS = ("crossed", "seen on an earlier day", "not standard", "unseen", "past the top", "under its high", "too old",
          "creator fee", "no pool data", "race")


class Replay:
    """The paper system's own scoring of each trigger: a scratch journal, the bot's ShadowBook with its default
    settings (the current rule and exits), fed by HistoryApi, a day at a time (its stages only look 14 days back;
    a day's bars are dropped once it is scored)."""

    def __init__(self, db: str):
        from memebot.cli import boost_book
        from memebot.config import Config
        from memebot.portfolio.store import Store

        self.cfg = Config()
        self.api = HistoryApi({}, {}, {})
        self.store = Store(db)
        # a scratch journal: no need to sync every one of its ~10 writes a trigger to the disk (minutes on a laptop)
        self.store.conn.execute("PRAGMA synchronous=OFF")
        self.book = boost_book(self.cfg, self.store, api=self.api, record_api=self.api)
        self.book.history_counts = self.counts = dict.fromkeys(COUNTS, 0)
        self.book.history_looks = self.looks = collections.Counter()
        self.book.history_coins = self.seen_coins = {}      # mint -> its first 60% trade, every day so far
        self.judged: set[str] = set()                       # the scanner judges a coin once (BoostScanner.seen)

    def judge(self, m: str, c: dict, seconds: dict):
        """(trigger, the bot's look decision) for a coin, or None with the reason counted."""
        boost, counts = self.cfg.strategies.boost, self.counts
        counts["crossed"] += 1
        if m in self.judged:
            # an old coin back at 60% after a quiet stretch longer than the day's look-back: the scanner saw it then
            counts["seen on an earlier day"] += 1
            return None
        # the scanner's standard_curve(): mayhem curves and other settings aren't triggers (unknown: kept)
        if c.get("k") is not None and abs(float(c["k"]) - 1) > STANDARD_K_TOL:
            counts["not standard"] += 1
            return None
        below = 0.0
        if "seen" in c:
            if c["seen"] is None:                 # no look ever found it at 60%+ on its curve
                counts["unseen"] += 1
                return None
            ts, px, high = (float(x) for x in c["seen"])
            self.judged.add(m)
            below = max(0.0, (1 - px / high) * 100) if high > 0 else 0.0
            if px / GRAD_PRICE_SOL > boost.max_frac:
                counts["past the top"] += 1
                return None
            if below > boost.max_below_peak_pct:
                counts["under its high"] += 1
                return None
        else:
            seen = sighting(c, seconds.get(m), boost.entry_frac, boost.max_frac, boost.max_below_peak_pct)
            if seen is None:
                counts["unseen"] += 1
                return None
            ts, px = seen
            self.judged.add(m)
        trig = trigger_of(m, {**c, "t60": ts, "px60": px}, below)
        if trig is None:
            counts["too old"] += 1
            return None
        if c.get("cfee") is not None and float(c["cfee"]) > boost.max_creator_fee_bps:
            counts["creator fee"] += 1      # recorded, as live, but the rule doesn't buy it
            trig.features["rule_check"] = "creator fee"
        if c.get("look"):
            decision = str(c["look"][0])
        elif c.get("t85") is None:
            decision = f"never reached {boost.buy_frac or boost.entry_frac:.0%}"
        else:
            closes = [r for r in self.api.curve_closes(m) if r[0] >= c["t60"]]
            decision = look(closes, ts, c.get("g"), boost.buy_frac or boost.entry_frac, boost.max_buy_frac,
                            boost.buy_check_s, boost.buy_wait_minutes * 60)[0]
        return trig, decision

    async def day(self, coins: dict, minutes: dict, seconds: dict) -> None:
        from memebot.strategy.boost import decision_class

        book, boost = self.book, self.cfg.strategies.boost
        self.api.set(coins, minutes, seconds)
        by_day: dict[str, list[str]] = {}
        for m, c in coins.items():
            by_day.setdefault(day_of(c["t60"]), []).append(m)
            self.seen_coins.setdefault(m, c["t60"])
        for day in sorted(by_day):
            today = []
            for m in sorted(by_day[day], key=lambda m: coins[m]["t60"]):
                res = self.judge(m, coins[m], seconds)
                if res is None:
                    continue
                trig, decision = res
                st = book.record(trig, traded=True)
                st.decision = decision
                today.append(st)
            now = utc(day) + 2 * DAY
            for _ in range(5):   # each stage over the day's trades; a second pass only for what the first unlocked
                n = await book.resolve_once(now, max_checks=10**6)
                n += await book.paths_once(now, max_n=10**6) + await book.late_exits_once(now, max_n=10**6)
                if not n:
                    break
            book.policy_once(now, max_n=10**6)
            hold_s = book.curve_time_stop_s or 6 * 3600.0
            for st in today:
                g, entry = coins[st.mint].get("g"), st.entry_ts or st.ts
                if g is not None and not any(b[6] for b in minutes.get(st.mint, [])) and (
                        not st.done or st.closed and entry <= g <= entry + hold_s + 120):
                    # held through its graduation with no pool trade in the data: its sale can't be priced (the
                    # replay would sell it at its last curve price, or leave it open)
                    self.counts["no pool data"] += 1
                    st.decision = NO_POOL
                elif (st.closed and decision_class(st.decision) in ("bought", "account") and g is not None
                      and st.frac < (boost.buy_frac or 0.0) and boost.buy_check_s > 0
                      and g - entry // 60 * 60 < RACE_S):     # the candle the replay bought at the open of
                    self.counts["race"] += 1
                    st.decision = RACE
                self.looks[(decision_class(st.decision), st.done and not st.no_entry)] += 1
            book._persist(today)
        self.api.set({}, {}, {})


async def replay(coins: dict, minutes: dict, seconds: dict, db: str):
    """Every coin given, in one go (the tests, a few days): (the book, its journal)."""
    r = Replay(db)
    await r.day(coins, minutes, seconds)
    return r.book, r.store


async def replay_paths(paths: list[Path], db: str):
    """The fetched days in order, one in memory at a time."""
    r = Replay(db)
    for path in sorted(paths):
        await r.day(*load_days([path]))
    return r.book, r.store


def scored(book, every_entry: bool = False) -> list[dict]:
    """The rule's buys as the certification counts them (certify.eligible: the bot's own look bought it or only its
    account refused, daytime, the rule's checks passed; certify.final_result), closed, at the audited costs. With
    `every_entry`, every trade the shadow book's candle rule bought, at any hour, whatever the bot's look said
    (F's "bought_by_rule")."""
    from memebot.strategy.certify import eligible, final_result

    trades = book.all_trades()
    real, c0 = book.realistic_costs, book.costs
    out = []
    for t in ([t for t in trades if not t.no_entry] if every_entry else eligible(book, trades)):
        if not t.closed or t.decision == NO_POOL:
            continue
        grad = t.graduated_at is not None
        res = final_result(book, t)
        ret = real.renet(c0, res, grad) if real is not None and c0 is not None else res
        fixed = real.renet(c0, t.ret_pct, grad) if real is not None and c0 is not None else t.ret_pct
        out.append({"ts": t.entry_ts or t.ts, "day": day_of(t.entry_ts or t.ts), "ret": ret, "grad": grad,
                    "jack": ret >= JACKPOT, "busy": (t.features.get("tape_vol_5m_sol") or 0.0) >= 100.6,
                    "mint": t.mint, "fixed": fixed, "reason": t.policy_reason or t.tick_reason or t.reason,
                    "entry_x": (t.entry_price or t.price_sol) / GRAD_PRICE_SOL, "decision": t.decision})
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


def summary(rows: list[dict]) -> str:
    if not rows:
        return "none"
    rs = [r["ret"] for r in rows]
    return (f"{len(rows):,} buys, mean {statistics.mean(rs):+.1f}% (median {statistics.median(rs):+.1f}%), graduated "
            f"{sum(r['grad'] for r in rows) / len(rows):.0%}")


def look_lines(book, rows: list[dict], entries: list[dict]) -> list[str]:
    """What the scanner and the bot's own look made of the coins, and what the look is worth: the rule's buys
    against every entry of the shadow book's candle rule (the look ignored)."""
    c = getattr(book, "history_counts", {})
    looks = getattr(book, "history_looks", {})
    seen = sum(looks.values())
    out = [f"coins crossing 60%: {c.get('crossed', 0):,}; not a standard curve (mayhem, other settings): "
           f"{c.get('not standard', 0):,}; no look found them at 60%+ on the curve (bought to graduation at once, a "
           f"spike between looks): {c.get('unseen', 0):,}; first seen past the top: {c.get('past the top', 0):,}; "
           f"first seen 15%+ under their high: {c.get('under its high', 0):,}; older than {MAX_MAX_AGE_H:g} h: "
           f"{c.get('too old', 0):,}; seen on an earlier day: {c.get('seen on an earlier day', 0):,}; triggers: "
           f"{seen:,} (creator fee over the cut: {c.get('creator fee', 0):,})",
           f"the bot's own look at 85% (15 s after it first sees the level, every 5 s scan): bought "
           f"{sum(v for (k, _), v in looks.items() if k in ('bought', 'account')):,} of the triggers; of the shadow "
           f"book's {sum(v for (_, e), v in looks.items() if e):,} candle entries the look bought "
           f"{sum(v for (k, e), v in looks.items() if e and k in ('bought', 'account')):,}; left out as live would "
           f"mostly miss them (graduated within {RACE_S:g} s of the buy candle's start): {c.get('race', 0):,}; no "
           f"pool trade in the data: {c.get('no pool data', 0):,}"]
    if entries:
        kept = {x["mint"] for x in rows}
        rest = [r for r in entries if r["mint"] not in kept]
        out.append(f"every candle entry, any hour, the look ignored: {summary(entries)}; the ones the rule leaves "
                   f"out (the look refused, night, the checks): {summary(rest)}")
        hours = set(getattr(getattr(book, "cfg", None), "skip_hours_utc", []) or [])
        raced = [r for r in entries if r["decision"] == RACE
                 and datetime.fromtimestamp(r["ts"], tz=timezone.utc).hour not in hours]
        if raced:
            out.append(f"the rule's buys with those {len(raced)} daytime ones kept in: "
                       f"{summary(sorted(rows + raced, key=lambda r: r['ts']))}")
    return out


def f_time(s: str) -> float:
    return datetime.strptime(s, "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc).timestamp()


def match_f(rows: list[dict], coins, days: set[str], entries: list[dict] | None = None,
            skip_hours: tuple = (0, 1, 2, 3, 4, 5)) -> list[str]:
    """The same coins both ways: F's own shadow trades (research/shadow_oct16.csv, already read) against this replay,
    coin by coin, on the fixed 300 s sale at the audited costs. Also how many of F's triggers this data has, F's
    own look buys on these days, and whether the bot's look here decides as F's bot did. `entries`: every candle
    entry here (scored(book, every_entry=True)); `rows`: the rule's buys."""
    import csv

    from memebot.config import Config
    from memebot.risk.costs import CostModel
    from memebot.strategy.boost import ShadowBook, decision_class

    cfg = Config()   # the costs F's studies re-net with (research/jackpot_predictor_study.load)
    ref = ShadowBook(cfg.strategies.boost, None, costs=CostModel(cfg.execution))
    real, c0 = ref.realistic_costs, ref.costs
    entries = rows if entries is None else entries
    mine = {r["mint"]: r for r in entries}
    f_trig, f_rows, f_look, f_dec = set(), [], [], {}
    with open(ROOT / "research" / "shadow_oct16.csv", newline="", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            if r["time_utc"][:10] not in days:
                continue
            f_trig.add(r["mint"])
            d = r.get("decision") or ""
            f_dec[r["mint"]] = decision_class(d) in ("bought", "account") or d.startswith("small-buy climb")
            if r.get("bought_by_rule") == "True" and r.get("closed") == "True" and r.get("ret_pct") not in ("", None):
                grad = r.get("graduated") == "True"
                f_rows.append((r["mint"], real.renet(c0, float(r["ret_pct"]), grad), grad))
                hour = int((r.get("buy_time_utc") or r["time_utc"])[11:13])
                if f_dec[r["mint"]] and hour not in skip_hours:
                    f_look.append({"ret": f_rows[-1][1], "grad": grad})
    both = [(m, f, g, mine[m]) for m, f, g in f_rows if m in mine]
    out = [f"F's triggers on these days: {len(f_trig):,}; in this data's coins: {len(f_trig & set(coins)):,}; "
           f"F's closed candle entries: {len(f_rows)}, entered here too: {len(both)}",
           f"F's own look buys on these days, daytime (its bot bought, or only its account refused): {summary(f_look)}"]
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
        # the bot's look, both ways, on the coins both books entered (F's bot watched through pump.fun's old list
        # until Oct 16 and its look changed on Oct 9: before that it missed far more)
        yy = sum(f_dec[m] and decision_class(h["decision"]) in ("bought", "account") for m, _, _, h in both)
        yn = sum(f_dec[m] and decision_class(h["decision"]) not in ("bought", "account") for m, _, _, h in both)
        ny = sum(not f_dec[m] and decision_class(h["decision"]) in ("bought", "account") for m, _, _, h in both)
        out.append(f"  the bot's look on those coins: bought both ways {yy}, only F's bot {yn}, only here {ny}, "
                   f"neither {len(both) - yy - yn - ny}")
    # Nov 15: the coins the home PC's scanner saw against the ones it didn't, on the same days (the rule's buys here)
    for lab, sub in (("the PC's scanner saw them", [r for r in rows if r["mint"] in f_trig]),
                     ("it never saw them", [r for r in rows if r["mint"] not in f_trig])):
        if sub:
            out.append(f"  the rule's buys here, {lab}: {summary(sub)}")
    return out


def daily_lines(book, days: set[str]) -> list[str]:
    """Day by day, this replay's triggers and candle entries (the buy level reached, any hour) against the home PC's
    shadow book on the same days (F: its triggers and bought_by_rule): the population check. The PC's scanner was down
    for parts of the early days; Oct 5 on it ran all day. Nov 16 (two real trade files, Oct 5): F's scanner read
    pump.fun's old list of the 100 most recently traded coins and found ~65% of the coins a 5 s look at the curve
    finds (10% of those at 60%+ for under 5 s, 70-80% of those there for minutes), a median 15 s after their first 60%
    trade; so more triggers and entries here than in F is expected (about 1.5x), not a fault."""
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
    out = [f"{'day':10}  {'triggers here':>13}  {'F':>5}  {'candle entries here':>19}  {'F':>5}   (F's scanner found "
           f"about two thirds of what a 5 s look at the curve finds: ~1.5x here is expected)"]
    for d in sorted(days):
        out.append(f"{d:10}  {h.get(d, [0, 0])[0]:13,}  {f.get(d, [0, 0])[0]:5,}  {h.get(d, [0, 0])[1]:19,}  "
                   f"{f.get(d, [0, 0])[1]:5,}")
    return out


def scratch(db: str) -> None:
    """A fresh scratch journal: SQLite's side files too (a run stopped half way leaves its write-ahead log, and a new
    database opened next to it would take the old run's trades back in)."""
    for suffix in ("", "-wal", "-shm", "-journal"):
        Path(db + suffix).unlink(missing_ok=True)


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
    try:
        for p in paths:
            window(p.name[4:14])    # the blinding guard on what is read, too: a day file past it is never scored
    except (Blinded, ValueError) as exc:
        print(f"REFUSED: {exc}")
        return 1
    if a.cmd == "calibrate":
        paths = [p for p in paths if F_FROM <= p.name[4:14] <= F_UNTIL]
    if not paths:
        print("nothing fetched yet: run fetch first")
        return 1
    db = str(OUT / "scratch_journal.db")
    scratch(db)
    t0 = time.time()
    book, store = asyncio.run(replay_paths(paths, db))
    rows, entries = scored(book), scored(book, every_entry=True)
    triggers: dict[str, int] = {}
    for t in book.all_trades():
        triggers[day_of(t.ts)] = triggers.get(day_of(t.ts), 0) + 1
    hc = getattr(book, "history_counts", {})
    print(f"{len(paths)} days fetched, {hc.get('crossed', 0):,} coins crossing 60%, {sum(triggers.values()):,} seen in "
          f"range by the scanner's look ({hc.get('unseen', 0):,} never), {len(rows):,} of the rule's buys scored "
          f"(the bot's own look, daytime, at the audited costs; the paper system's own replay; "
          f"{time.time() - t0:.0f} s)")
    print("\n".join(week_lines(rows, triggers) + top_lines(rows) + look_lines(book, rows, entries)))
    if a.cmd == "calibrate":
        days = {p.name[4:14] for p in paths}
        print("\n".join(match_f(rows, book.history_coins, days, entries, tuple(boost.skip_hours_utc))
                        + daily_lines(book, days)))
    store.conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
