"""Does the 90-second window bias our October BOOST replay? The bot's full buy rule on 30-minute 1-second candles (Oct 6)

Our October numbers (+33% / +24% / +41% a trade before costs on data/cliff, data/cliff_oct6, data/cliff_oct7;
research/day_compare_study.py) come from 1-second candles fetched from 90 s before graduation (research/
boost_cliff_study.py), and a simplified rule (research/holdout_check.rule_coins): the first second at 85%+ of the
graduation price WITHIN the last 90 s, filled 22 s later, sold at g+300. The bot (memebot/engine.py
_boost_pending_check, memebot/strategy/boost.py BoostScanner) does something else:

  trigger  the first time it sees a coin at 60%+ (entry_frac); judged once: skipped for good if it is then past
           97% (max_frac), older than 12 h (max_age_hours) or more than 15% below its high (max_below_peak_pct,
           pump.fun's ath_market_cap; checked at the trigger only, not while waiting)
  look     the first sight at 85%+ (buy_frac) starts a 15 s clock (buy_check_s); at the look it buys only at
           85-97% (max_buy_frac), else it looks again every 60 s, until the coin graduates or 120 min after the
           trigger (buy_wait_minutes)
  fill     ~7 s after the look; sale 300 s after graduation; no stop, but a buy still on the curve 120 min later
           is sold then (exit_overrides.boost time_stop_minutes; the gain bar is out of reach, so it always fires)
  level    the bot's 85% is of the NOMINAL graduation price (PUMP_GRADUATION_MCAP_SOL); the replays use the last
           curve close before g, which is under the nominal price whenever the curve's last trades land in the
           graduation second (q10 0.83x, two coins 0.07x: a coin at 7% bought out in one trade)

This downloads 1-second candles from 30 min before graduation (or creation) to g+310 s for every climbed BOOST coin
(buyback, 60 s+ from creation to graduation) of the three sets, the replay's coins and the rest, into data/longwin/
(order: Oct 6 set; a third of Oct 4-5's rule and other coins, seeded; Oct 5-6; the rest of Oct 4-5). For a coin
older than that it also reads 1-minute candles from creation (the trigger, its high) and, if a minute before the
window touched 85%, pages the 1-second candles back to it. One-buy launches (under 60 s) are read from the old
files, which reach their creation. Then the rule is rebuilt step by step on the same candles, each step one change:

  V0   the 90-s replay as quoted (first 85% of the last curve close in the last 90 s, fill +22 s, no look check)
  V1   first 85% at any time (the window alone)
  V2   + the look at +15 s must be at 85-97%, else again every 60 s (the look)
  V3   + the trigger's filters, the 120-min wait and the time stop (the full rule, on the replay's level)
  V4   V3 on the nominal graduation price: the full rule as the bot runs it
  V5   V4 with the bot's 5-second scans (sight and looks on a 5 s grid, averaged over the 5 phases)
  and the same steps on the nominal level (V0n, V0Ln, V1n, V2n; L = with the look check): the replay's level is
  polluted by coins whose last curve close is far under the graduation price (a 7%-of-graduation coin "bought" at
  85% of 7% makes 18-21x), so the window's own effect is read on the bot's level

For each set: trades, mean / median / mean without the best 2% (gross, graduates only), per-coin entry, hold and
return of V0 vs V3 and V4 (same fill, earlier, later, dropped and why, new entrants), a bootstrap 90% CI of each
step's change in the mean (coins resampled), and V0 / V4 under the bot's 2-position cap (max_positions).

Result (Oct 6; all 617 climbed BOOST coins and 1,084 one-buy launches; V0 reproduces the old files' replay on 617
of 617): the window itself is not the problem. More than half the bot's buys (145 of 272) start from an 85% sight
more than 90 s before graduation (median 3.7 min), but buying there instead moves the mean by -3 to +3 points
(on the bot's level: -3.3 [-7.2, +0.5] with the look check, +3.2 [+0.4, +6.1] without) and holds stay ~6 min
(33 of 272 over 10 min, 2 time stops). The replay is biased UP by two other simplifications: it never checks the
price at the +15 s look (127 of its 417 coins were under 85% then, 44 past 97%), and its 85% is of the last curve
close, not the bot's nominal level (169 fills under 85% of nominal, and the two 18-20x coins that carry the Oct
5-6 and Oct 6 means were at 7% of graduation: the bot never sees them). The bot's full rule (V4), pooled: 272
trades, mean +12.6%, median +5.3%, without the best 2% +4.5%, vs the replay's 417, +31.8%, +12.9%, +16.6% (mean
-19.1 points, 90% CI -31.6 .. -8.5); per set +21.5% / +3.7% / -5.3% vs the quoted +33% / +24% / +41% (5-s scans,
V5: +24.9% / +10.3% / +1.0%). Graduates only, before costs: both books still miss the coins that never graduate.

  python research/longwin_study.py --download --rate 0.5     # resumable; then
  python research/longwin_study.py
"""

from __future__ import annotations

import argparse
import asyncio
import bisect
import json
import random
import statistics as st
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from memebot.data.pumpfun import PumpSwapApi  # noqa: E402
from memebot.strategy.boost import GRAD_PRICE_SOL  # noqa: E402

SETS = ("data/cliff", "data/cliff_oct6", "data/cliff_oct7")
SOL_MINT = "11111111111111111111111111111111"
BEFORE_S, AFTER_S, PAGE = 1800.0, 310.0, 1000
REPLAY_S, LOOK_S, FILL_S, RETRY_S, SALE_S = 90.0, 15.0, 7.0, 60.0, 300.0
TRIGGER_FRAC, BUY_FRAC, MAX_FRAC = 0.60, 0.85, 0.97
WAIT_S, MAX_AGE_S, MAX_BELOW_PEAK = 120 * 60.0, 12 * 3600.0, 0.15
TIME_STOP_S = 120 * 60.0       # exit_overrides.boost time_stop_minutes: a buy still on the curve after 2 h is sold
CLIMB_S = 60.0                 # a "one-buy launch" graduated within this of creation (holdout_check's cut)
SCAN_S = 5.0                   # the bot's scan interval (scan_interval_s)
SEED, BOOT = 1, 2000


# ---------------------------------------------------------------- the old 90-s files and the selection

def old_coin(d: dict) -> dict | None:
    """A data/cliff* file as (t, high, low, close) candles (those files keep no high: the close stands in)."""
    cs = sorted({c[0]: c for c in d.get("candles") or []}.values())
    g = d.get("g")
    if not cs or not g:
        return None
    return {"mint": d["mint"], "symbol": d.get("symbol"), "created": d["created_ms"] / 1000, "g": g,
            "boost": d.get("boost_mode") != "NONE", "candles": [(c[0], c[2], c[1], c[2]) for c in cs],
            "s1_from": d["created_ms"] / 1000 if cs[0][0] <= d["created_ms"] / 1000 + 2 else cs[0][0], "m1": []}


def replay90(cs: list[tuple], g: float) -> float | None:
    """holdout_check.rule_coins' trade (sale / buy), or None: the first close at 85%+ of the last curve close in
    the last 90 s, filled 22 s later, sold at g+300."""
    curve = [c for c in cs if c[0] < g]
    if not curve:
        return None
    gp, ts = curve[-1][3], [c[0] for c in cs]

    def at(t):
        i = bisect.bisect_right(ts, t) - 1
        return cs[i][3] if i >= 0 else None
    t85 = next((c[0] for c in curve if c[0] >= g - REPLAY_S and c[3] >= BUY_FRAC * gp), None)
    if t85 is None or g - t85 < LOOK_S + FILL_S:
        return None
    e, s = at(t85 + LOOK_S + FILL_S), at(g + SALE_S)
    return s / e if e and s else None


def selection(sets: list[str]) -> tuple[list[dict], dict]:
    """Every climbed BOOST coin of each set (the download list, in download order) and the old files by mint."""
    rng = random.Random(SEED)
    old, groups = {}, {}
    for folder in sets:
        rule, other = [], []
        for f in sorted(Path(folder).glob("*.json")):
            d = json.loads(f.read_text())
            if (d.get("quote_mint") or SOL_MINT) != SOL_MINT:
                continue
            c = old_coin(d)
            if c is None or not c["boost"]:
                continue
            c["set"] = Path(folder).name
            c["ret90"] = replay90(c["candles"], c["g"]) if c["g"] - c["created"] >= CLIMB_S else None
            c["rule90"] = c["ret90"] is not None
            old[c["mint"]] = c
            if c["g"] - c["created"] >= CLIMB_S:
                (rule if c["rule90"] else other).append({k: d[k] for k in ("mint", "symbol", "created_ms", "g")}
                                                        | {"set": c["set"], "rule90": c["rule90"]})
        rng.shuffle(rule)
        rng.shuffle(other)
        groups[Path(folder).name] = (rule, other)
    order = []
    if "cliff_oct7" in groups:
        order += groups["cliff_oct7"][0] + groups["cliff_oct7"][1]
    if "cliff" in groups:   # a third of each stratum first, so a partial download is a fair sample
        r, o = groups["cliff"]
        order += r[:75] + o[:round(75 * len(o) / max(1, len(r)))]
    if "cliff_oct6" in groups:
        order += groups["cliff_oct6"][0] + groups["cliff_oct6"][1]
    if "cliff" in groups:
        r, o = groups["cliff"]
        order += r[75:] + o[round(75 * len(o) / max(1, len(r))):]
    for name, (r, o) in groups.items():
        if name not in ("cliff", "cliff_oct6", "cliff_oct7"):
            order += r + o
    return order, old


# ---------------------------------------------------------------- download

async def candles_1s(api: PumpSwapApi, mint: str, start: float, before: float, max_pages: int,
                     seen: dict) -> tuple[float | None, int]:
    """Page 1-second candles backwards from `before` until `start` (the newest PAGE candles before beforeTs come
    back; createdTs doesn't page). Adds to `seen` {t: row}. Returns (the earliest time covered without a gap, or
    None if the pages ran out first; reaching the coin's first candle returns -inf), pages read."""
    b = int(before)
    for n in range(1, max_pages + 1):
        page = await api.get(f"/v2/coins/{mint}/candles", params={
            "interval": "1s", "currency": "SOL", "limit": PAGE, "createdTs": int(start * 1000), "beforeTs": b})
        rows = [[int(x["timestamp"]) / 1000, float(x["open"]), float(x["high"]), float(x["low"]), float(x["close"]),
                 float(x.get("volume") or 0)] for x in page or []]
        fresh = sum(r[0] not in seen for r in rows)
        seen.update((r[0], r) for r in rows)
        if len(rows) < PAGE:
            return float("-inf"), n
        lo = min(r[0] for r in rows)
        if lo <= start:
            return lo, n
        if not fresh:
            return None, n
        b = int(lo)
    return None, max_pages


async def download(coins: list[dict], out: Path, rate: float, limit: int | None) -> None:
    api = PumpSwapApi(rate_per_s=rate)
    api.max_retry_wait_s, api.max_retries = 180.0, 8
    done, t0 = 0, time.time()
    try:
        for i, c in enumerate(coins):
            if limit is not None and done >= limit:
                break
            f = out / f"{c['mint']}.json"
            if f.exists():
                continue
            g, created = c["g"], c["created_ms"] / 1000
            start = max(created, g - BEFORE_S)
            try:
                seen: dict = {}
                cover, pages = await candles_1s(api, c["mint"], start, g + AFTER_S + 1, 12, seen)
                m1, ext = [], 0
                if cover is not None and cover > created:
                    # an older coin: its minutes before the window (the trigger, its high, an earlier 85%)
                    rows = await api.get(f"/v2/coins/{c['mint']}/candles", params={
                        "interval": "1m", "currency": "SOL", "limit": PAGE, "createdTs": int(created * 1000),
                        "beforeTs": int(cover)})
                    m1 = sorted([int(x["timestamp"]) / 1000, float(x["open"]), float(x["high"]), float(x["low"]),
                                 float(x["close"])] for x in rows or [])
                    curve = sorted(r for r in seen.values() if r[0] < g)
                    # the lower of the two levels the study uses (the last curve close, the nominal price)
                    level = BUY_FRAC * min(curve[-1][4], GRAD_PRICE_SOL) if curve else None
                    first = next((r[0] for r in m1 if level and r[0] + 60 <= cover and r[2] >= level), None)
                    if first is not None:   # touched 85% before the window: page the seconds back to it
                        cover2, ext = await candles_1s(api, c["mint"], first - 120, cover, 25, seen)
                        cover = cover2 if cover2 is not None else min(seen)
                        pages += ext
                s1_from = created if cover is not None and cover == float("-inf") else (
                    cover if cover is not None else min(seen) if seen else g)
            except Exception as exc:
                print(f"{c['mint'][:8]}: {exc}", flush=True)
                continue
            f.write_text(json.dumps({**c, "start": start, "s1_from": max(s1_from, created), "pages": pages,
                                     "s1": sorted(seen.values()), "m1": m1}))
            done += 1
            if done % 10 == 0:
                print(f"{done} coins ({i + 1}/{len(coins)} of the list), {time.time() - t0:.0f} s", flush=True)
    finally:
        await api.close()


# ---------------------------------------------------------------- the rule

class Coin:
    def __init__(self, d: dict) -> None:
        self.mint, self.set, self.g, self.created = d["mint"], d["set"], d["g"], d["created"]
        self.rule90 = d.get("rule90", False)
        self.cs = d["candles"]                        # (t, high, low, close), 1 s
        self.ts = [c[0] for c in self.cs]
        self.s1_from = d["s1_from"]
        self.m1 = d.get("m1") or []                   # (t, open, high, low, close), 1 min, before s1_from
        curve = [c for c in self.cs if c[0] < self.g]
        self.gp = curve[-1][3] if curve else None
        self.peak = []                                # running high of the 1-s candles
        hi = max((m[2] for m in self.m1 if m[0] < self.s1_from), default=0.0)
        for c in self.cs:
            hi = max(hi, c[1])
            self.peak.append(hi)

    def at(self, t: float) -> float | None:
        i = bisect.bisect_right(self.ts, t) - 1
        return self.cs[i][3] if i >= 0 else None

    def sight(self, level: float, after: float, before: float, grid: tuple[float, float] | None) -> float | None:
        """The first time in [after, before) the bot would see the price at `level`+: the first 1-s close there,
        or on a (step, phase) scan grid the first grid time whose last close is there."""
        i = bisect.bisect_left(self.ts, after)
        if grid is not None and i > 0 and self.cs[i - 1][3] >= level:
            i -= 1                                    # the price standing at `after` counts on a grid
        for c in self.cs[i:]:
            if c[0] >= before:
                return None
            if c[3] < level:
                continue
            t = max(c[0], after)
            if grid is not None:
                step, ph = grid
                t = ph + step * -(-(t - ph) // step)
                if t >= before:
                    return None
                p = self.at(t)
                if p is None or p < level:
                    continue
            return t
        return None

    def on_grid(self, t: float, grid) -> float:
        if grid is None:
            return t
        step, ph = grid
        return ph + step * -(-(t - ph) // step)


def run(c: Coin, *, den: str = "gp", window: bool = False, look: bool = True, filters: bool = True,
        grid: tuple[float, float] | None = None) -> dict:
    """One coin under one version of the rule: {"trade": bool, "why", "fill_t", "entry" (x the denominator),
    "ret" (sale / buy), "hold" (s), "looks"}. `window`: the 90-s replay's first sight (and its climbed-only cut)."""
    g = c.g
    if c.gp is None:
        return {"trade": False, "why": "no curve candle"}
    if window and g - c.created < CLIMB_S:
        return {"trade": False, "why": "one-buy launch (the replay skips them)"}
    d = c.gp if den == "gp" else GRAD_PRICE_SOL
    lo, hi = BUY_FRAC * d, MAX_FRAC * d
    trig, deadline = c.created, float("inf")
    if filters:
        trig = None
        if c.s1_from > c.created + 1:                 # the trigger may sit in the minutes before the 1-s window
            for m in c.m1:
                if m[0] + 60 <= c.s1_from and m[4] >= TRIGGER_FRAC * d:
                    trig, price = m[0] + 59, m[4]
                    ath = max(x[2] for x in c.m1 if x[0] <= m[0])
                    break
        if trig is None:
            trig = c.sight(TRIGGER_FRAC * d, c.s1_from, g, grid)
            if trig is None:
                return {"trade": False, "why": "never at 60%"}
            price = c.at(trig)
            ath = c.peak[bisect.bisect_right(c.ts, trig) - 1]
        if price > MAX_FRAC * d:
            return {"trade": False, "why": "first seen past 97%"}
        if trig - c.created > MAX_AGE_S:
            return {"trade": False, "why": "older than 12 h"}
        if ath > 0 and 1 - price / ath > MAX_BELOW_PEAK:
            return {"trade": False, "why": "15%+ below its high"}
        deadline = trig + WAIT_S
    after = max(trig, g - REPLAY_S if window else c.s1_from)
    # a first 85% in the minutes before the 1-s window can't be timed: flagged, not guessed
    if not window and c.s1_from > c.created + 1 and any(m[0] + 60 > trig and m[0] < c.s1_from and m[2] >= lo
                                                         for m in c.m1):
        return {"trade": False, "why": "uncovered"}
    first = c.sight(lo, after, g, grid)
    if first is None:
        return {"trade": False, "why": "never at 85%" if not window else "no 85% in the last 90 s"}
    if not look:
        dec, looks = first + LOOK_S, 1
    else:
        due, dec, looks = first + LOOK_S, None, 0
        while True:
            t = c.on_grid(due, grid)
            if t >= g:
                return {"trade": False, "why": "graduated before a look in range" if looks else
                        "graduated before the look", "looks": looks}
            if t - deadline > 0:
                return {"trade": False, "why": "120 min passed", "looks": looks}
            looks += 1
            p = c.at(t)
            if p is not None and lo <= p <= hi:
                dec = t
                break
            due += RETRY_S
    fill_t = dec + FILL_S
    if fill_t > g:
        return {"trade": False, "why": "graduated before the fill", "looks": looks}
    sell_t = g + SALE_S
    if filters and g > fill_t + TIME_STOP_S:
        sell_t = fill_t + TIME_STOP_S                 # still on the curve 120 min after the buy: the time stop sells
    e, s = c.at(fill_t), c.at(sell_t)
    if not e or not s:
        return {"trade": False, "why": "no price"}
    return {"trade": True, "why": "", "first_t": first, "fill_t": fill_t, "entry": e / d, "entry_nom": e / GRAD_PRICE_SOL,
            "ret": s / e, "hold": sell_t - fill_t, "looks": looks, "time_stop": sell_t < g}


def run_grid(c: Coin, **kw) -> dict:
    """V5: the rule on the bot's 5 s scans, averaged over the five phases (a trade counts as the share of
    phases that buy it; its return is the average over those)."""
    rs = [run(c, grid=(SCAN_S, (c.g + k) % SCAN_S), **kw) for k in range(int(SCAN_S))]
    tr = [r for r in rs if r["trade"]]
    if not tr:
        return {"trade": False, "why": rs[0]["why"]}
    return {"trade": True, "w": len(tr) / len(rs), "ret": st.mean(r["ret"] for r in tr),
            "entry": st.mean(r["entry"] for r in tr), "entry_nom": st.mean(r["entry_nom"] for r in tr),
            "hold": st.mean(r["hold"] for r in tr), "fill_t": tr[0]["fill_t"], "why": "",
            "time_stop": st.mean(bool(r.get("time_stop")) for r in tr)}


VARIANTS = {
    "V0   90-s replay (as quoted)": lambda c: run(c, window=True, look=False, filters=False),
    "V1   first 85% at any time": lambda c: run(c, look=False, filters=False),
    "V2   + look at 85-97%, retries": lambda c: run(c, filters=False),
    "V3   + trigger filters, 120-min limits": lambda c: run(c),
    "V4   V3 on the nominal level: the bot": lambda c: run(c, den="nominal"),
    "V5   V4 on 5-s scans": lambda c: run_grid(c, den="nominal"),
    "V0L  90-s replay + look check": lambda c: run(c, window=True, filters=False),
    "V0n  90-s replay, nominal level": lambda c: run(c, den="nominal", window=True, look=False, filters=False),
    "V0Ln 90-s + look check, nominal": lambda c: run(c, den="nominal", window=True, filters=False),
    "V1n  first 85% any time, nominal": lambda c: run(c, den="nominal", look=False, filters=False),
    "V2n  + look check, nominal": lambda c: run(c, den="nominal", filters=False),
}
# (from, to, what changes) as indexes into VARIANTS: first on the bot's level, then on the replay's
STEPS = ((0, 7, "the nominal level (90-s replay)"), (7, 9, "the window alone, no look check"),
         (8, 10, "the window, with the look check"), (9, 10, "the look check at 85-97%"),
         (10, 4, "trigger filters, 120-min wait and time stop"), (4, 5, "5-s scans"),
         (0, 4, "TOTAL: the full rule as the bot runs it"), (0, 5, "TOTAL, on 5-s scans"),
         (0, 1, "replay's level: the window alone, no look"), (6, 2, "replay's level: the window, with the look"),
         (1, 2, "replay's level: the look check"), (2, 3, "replay's level: filters and limits"),
         (0, 3, "replay's level: total"))


# ---------------------------------------------------------------- analysis

def load(out: Path, old: dict) -> list[Coin]:
    coins = []
    for m, o in old.items():
        f = out / f"{m}.json"
        if f.exists():
            d = json.loads(f.read_text())
            cs = sorted({r[0]: r for r in d["s1"]}.values())
            coins.append(Coin({"mint": m, "set": o["set"], "g": o["g"], "created": o["created"], "rule90": o["rule90"],
                               "candles": [(r[0], r[2], r[3], r[4]) for r in cs], "s1_from": d["s1_from"],
                               "m1": d.get("m1") or []}))
        elif o["g"] - o["created"] < CLIMB_S and o["s1_from"] <= o["created"] + 1:
            coins.append(Coin(o))                     # a one-buy launch: the old file reaches its creation
    return coins


def stats(rows: list[tuple[float, float]]) -> tuple:
    """(n, mean, median, mean without the best 2%) of (weight, sale / buy) rows; weights only scale counts."""
    if not rows:
        return 0, None, None, None
    rows = sorted(rows, key=lambda x: x[1])
    ws, xs = [w for w, _ in rows], [r - 1 for _, r in rows]
    n = sum(ws)
    mean = sum(w * x for w, x in zip(ws, xs)) / n
    acc, med = 0.0, xs[-1]
    for w, x in zip(ws, xs):
        acc += w
        if acc >= n / 2:
            med = x
            break
    keep = max(1, int(len(xs) * 0.98))
    trim = sum(w * x for w, x in zip(ws[:keep], xs[:keep])) / sum(ws[:keep])
    return n, mean, med, trim


def fmt(s: tuple) -> str:
    n, mean, med, trim = s
    if not n:
        return "  0 trades"
    return f"{n:6.1f} trades  mean {mean:+6.1%}  median {med:+6.1%}  w/o best 2% {trim:+6.1%}"


def boot_diff(res: dict, coins: list[Coin], a: str, b: str, rng: random.Random) -> tuple[float, float, float]:
    """Bootstrap 90% CI (coins resampled) of book b's mean minus book a's."""
    def arr(v):   # per coin: (weight, weight x (sale / buy - 1)), zeros when not bought
        out = []
        for c in coins:
            r = res[v][c.mint]
            w = r.get("w", 1.0) if r["trade"] else 0.0
            out.append((w, w * (r["ret"] - 1) if w else 0.0))
        return out
    A, B = arr(a), arr(b)

    def mean(idx, X):
        n = sum(X[i][0] for i in idx)
        return sum(X[i][1] for i in idx) / n if n else 0.0
    every = range(len(coins))
    point = mean(every, B) - mean(every, A)
    vals = []
    for _ in range(BOOT):
        idx = rng.choices(every, k=len(coins))
        vals.append(mean(idx, B) - mean(idx, A))
    vals.sort()
    return point, vals[int(0.05 * BOOT)], vals[int(0.95 * BOOT) - 1]


def two_slots(results: list[dict], slots: int = 2) -> list[tuple[float, float]]:
    """(weight, sale / buy) of the trades a book with `slots` positions takes, first come first served by buy time;
    a position is held from the look that bought it to its sale."""
    busy, kept = [], []
    for r in sorted((r for r in results if r["trade"]), key=lambda r: r["fill_t"]):
        start = r["fill_t"] - FILL_S
        busy = [e for e in busy if e > start]
        if len(busy) < slots:
            busy.append(r["fill_t"] + r["hold"])
            kept.append((r.get("w", 1.0), r["ret"]))
    return kept


def analyse(out: Path, old: dict) -> None:
    coins = load(out, old)
    totals = {}
    for m, o in old.items():
        if o["g"] - o["created"] >= CLIMB_S:
            totals.setdefault(o["set"], [0, 0])[0 if o["rule90"] else 1] += 1
    res = {v: {c.mint: f(c) for c in coins} for v, f in VARIANTS.items()}
    names = list(VARIANTS)
    rng = random.Random(SEED)
    groups = [(s, [c for c in coins if c.set == s]) for s in ("cliff", "cliff_oct6", "cliff_oct7")]
    groups = [(s, cs) for s, cs in groups if cs] + [("all three", coins)]
    for name, cs in groups:
        climbed = [c for c in cs if c.g - c.created >= CLIMB_S]
        cov = ""
        if name in totals:
            cov = (f": {sum(c.rule90 for c in climbed)} of {totals[name][0]} replay coins, "
                   f"{sum(not c.rule90 for c in climbed)} of {totals[name][1]} other climbed BOOST coins downloaded")
        print(f"\n== {name}{cov}; {len(cs) - len(climbed)} one-buy launches from the old files")
        unc = sum(res['V3   + trigger filters, 120-min limits'][c.mint]["why"] == "uncovered" for c in cs)
        if unc:
            print(f"   {unc} coins touched 85% before their 1-s candles reach (V3: left out, counted as no trade)")
        # V0 here vs the old files
        same = sum(1 for c in climbed if c.rule90 == res[names[0]][c.mint]["trade"]
                   and (not c.rule90 or abs(res[names[0]][c.mint]["ret"] / old[c.mint]["ret90"] - 1) < 0.01))
        print(f"   V0 on the new candles matches the old files' replay (same coin, trade within 1%) on {same} of "
              f"{len(climbed)} climbed coins")
        for v in names:
            rows = [(r.get("w", 1.0), r["ret"]) for c in cs if (r := res[v][c.mint])["trade"]]
            line = f"   {v:<40}{fmt(stats(rows))}"
            ent = [res[v][c.mint] for c in cs if res[v][c.mint]["trade"]]
            if ent:
                line += (f"  entry {st.median(r['entry_nom'] for r in ent):.2f}x nominal (median), "
                         f"hold {st.median(r['hold'] for r in ent) / 60:4.1f} min (median), "
                         f"{sum(r['hold'] > 600 for r in ent)} over 10 min, max {max(r['hold'] for r in ent) / 60:.0f}"
                         + (f", {sum(r.get('time_stop', 0) for r in ent):g} time stops"
                            if any(r.get('time_stop') for r in ent) else ""))
            print(line)
        bot = [(c, res[names[4]][c.mint]) for c in cs if res[names[4]][c.mint]["trade"]]
        if bot:
            pre = [(c, r) for c, r in bot if r["first_t"] < c.g - REPLAY_S]
            again = [r for _, r in bot if r["looks"] > 1]
            print(f"   V4's buys: {len(pre)} of {len(bot)} first seen at 85% more than 90 s before graduation "
                  f"(median {st.median(c.g - r['first_t'] for c, r in pre) / 60 if pre else 0:.1f} min before; trade mean "
                  f"{st.mean(r['ret'] for _, r in pre) - 1 if pre else 0:+.1%}, median "
                  f"{st.median(r['ret'] for _, r in pre) - 1 if pre else 0:+.1%}); {len(again)} bought on a later look")
        if name != "all three":
            print("   with the bot's 2-position cap (max_positions; graduates only, so slots are freer than live):")
            for v in (names[0], names[4]):
                print(f"      {v[:4].strip():<5}{fmt(stats(two_slots([res[v][c.mint] for c in cs])))}")
        v0 = [c for c in cs if res[names[0]][c.mint]["trade"]]
        if v0:
            look = [c.at(res[names[0]][c.mint]["first_t"] + LOOK_S) / c.gp for c in v0]
            hi_ = [c for c, p in zip(v0, look) if p > MAX_FRAC]
            lo_ = [c for c, p in zip(v0, look) if p < BUY_FRAC]
            print(f"   V0's coins at the +15 s look: {len(v0) - len(hi_) - len(lo_)} at 85-97%, {len(hi_)} past 97% "
                  f"(V0 trade mean {st.mean(res[names[0]][c.mint]['ret'] for c in hi_) - 1 if hi_ else 0:+.1%}), "
                  f"{len(lo_)} under 85% (mean {st.mean(res[names[0]][c.mint]['ret'] for c in lo_) - 1 if lo_ else 0:+.1%}); "
                  f"{sum(c.gp < 0.95 * GRAD_PRICE_SOL for c in v0)} with a last curve close under "
                  f"0.95x nominal, {sum(res[names[0]][c.mint]['entry_nom'] < BUY_FRAC for c in v0)} filled under 85% "
                  f"of nominal")
        print("   change in the mean trade, step by step (bootstrap 90% CI, coins resampled):")
        for a_, b_, lab in STEPS:
            p, a, b = boot_diff(res, cs, names[a_], names[b_], rng)
            print(f"      {names[a_][:4].strip():>4} -> {names[b_][:4].strip():<5}{lab:<46}{p:+7.1%}  ({a:+.1%} .. {b:+.1%})")
        # coin by coin: V0 vs V3 (the window and the look, on the same level) and vs V4 (the bot)
        for v in (names[3], names[4]):
            both = [c for c in cs if res[names[0]][c.mint]["trade"] and res[v][c.mint]["trade"]]
            dt = [res[v][c.mint]["fill_t"] - res[names[0]][c.mint]["fill_t"] for c in both]
            same_t = sum(abs(x) < 1 for x in dt)
            earlier = [c for c, x in zip(both, dt) if x <= -1]
            later = [c for c, x in zip(both, dt) if x >= 1]
            dropped = [c for c in cs if res[names[0]][c.mint]["trade"] and not res[v][c.mint]["trade"]]
            entered = [c for c in cs if not res[names[0]][c.mint]["trade"] and res[v][c.mint]["trade"]]
            whys = {}
            for c in dropped:
                whys[res[v][c.mint]["why"]] = whys.get(res[v][c.mint]["why"], 0) + 1
            why_s = ", ".join(f"{k} {n}" for k, n in sorted(whys.items(), key=lambda x: -x[1]))
            print(f"   V0 -> {v[:3].strip()}: {len(both)} coins in both ({same_t} same fill second, {len(earlier)} "
                  f"earlier, {len(later)} later), {len(dropped)} dropped ({why_s}), {len(entered)} entered")
            for lab, sel in (("earlier", earlier), ("later", later)):
                if sel:
                    a = [res[names[0]][c.mint] for c in sel]
                    b = [res[v][c.mint] for c in sel]
                    print(f"      {lab} ({len(sel)}): fill {st.median(x['entry_nom'] for x in a):.2f} -> "
                          f"{st.median(x['entry_nom'] for x in b):.2f}x nominal, hold "
                          f"{st.median(x['hold'] for x in a) / 60:.1f} -> {st.median(x['hold'] for x in b) / 60:.1f} min, "
                          f"mean trade {st.mean(x['ret'] for x in a) - 1:+.1%} -> "
                          f"{st.mean(x['ret'] for x in b) - 1:+.1%}, median {st.median(x['ret'] for x in a) - 1:+.1%} -> "
                          f"{st.median(x['ret'] for x in b) - 1:+.1%}")
            if dropped:
                x = [res[names[0]][c.mint]["ret"] for c in dropped]
                print(f"      dropped coins' V0 trade: mean {st.mean(x) - 1:+.1%}, median {st.median(x) - 1:+.1%}; "
                      f"best {max(x) - 1:+.0%}")
            if entered:
                x = [res[v][c.mint]["ret"] for c in entered]
                launches = sum(c.g - c.created < CLIMB_S for c in entered)
                print(f"      entrants' trade ({len(entered) - launches} climbed, {launches} one-buy launches): mean "
                      f"{st.mean(x) - 1:+.1%}, median {st.median(x) - 1:+.1%}; hold median "
                      f"{st.median(res[v][c.mint]['hold'] for c in entered) / 60:.1f} min")
    big = sorted(((res[names[0]][c.mint]["ret"], c) for c in coins if res[names[0]][c.mint]["trade"]),
                 key=lambda x: -x[0])[:6]
    print("\n== the replay's biggest trades: V0 vs V3 vs V4 (sale / buy; entry x nominal)")
    for r, c in big:
        cells = []
        for v in (names[0], names[3], names[4]):
            x = res[v][c.mint]
            cells.append(f"{x['ret']:.2f}x at {x['entry_nom']:.2f}" if x["trade"] else f"none ({x['why']})")
        print(f"   {c.set:<11} {c.mint[:8]}  last curve close {c.gp / GRAD_PRICE_SOL:.2f}x nominal:  " + "  |  ".join(cells))


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--sets", nargs="+", default=list(SETS))
    ap.add_argument("--out", default="data/longwin")
    ap.add_argument("--download", action="store_true")
    ap.add_argument("--rate", type=float, default=0.5)
    ap.add_argument("--limit", type=int, default=None, help="download at most this many coins")
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    order, old = selection(args.sets)
    if args.download:
        print(f"{len(order)} climbed BOOST coins to fetch ({sum(1 for c in order if (out / (c['mint'] + '.json')).exists())} "
              f"already there)", flush=True)
        await download(order, out, min(args.rate, 0.5), args.limit)
        return
    analyse(out, old)


if __name__ == "__main__":
    asyncio.run(main())
