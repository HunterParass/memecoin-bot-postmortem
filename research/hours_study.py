"""Is 00-06 UTC a bad time to buy? The hour effect on the BOOST rule, on every local set (Oct 10)

QUESTION
The home PC's shadow book, last 7 days, by the UTC hour of the buy: 00-06 -21% a trade (118 trades) against +2%
(06-12, 90), +3% (12-18, 260), +3% (18-24, 216) (research/ROUND3.md 23; the Oct 9 report had 00-06 at -24%, 110
trades). On the 272 October graduates the bot's full rule buys (research/skip_oct_study.py bought(), longwin V4)
00-06 was also the worst: mean +1.0% (median -13.4%, 53 buys) against +18.6% / +26.0% / +6.5%. Those sets hold
graduates only. Is "don't buy 00-06 UTC" a real, stable effect worth a rule, and if so why?

PRE-REGISTERED DESIGN (written before any split below was computed; the only numbers seen before were the two
quoted above)
- Hour = the UTC hour of the buy (the fill). NIGHT = 00:00-05:59 UTC; REST = the other 18 hours. Day = the UTC
  date of the buy (a night is never split).
- Sets (local files only, nothing downloaded):
  O  the 272 October graduates the bot's full rule buys (skip_oct_study.bought(): longwin V4 on data/cliff,
     cliff_oct6, cliff_oct7, graduations Oct 4 16:34 - Oct 6 14:01); trade = sale at g+300 (or the time stop) / fill
     - 1, gross, graduates only.
  W  the 21 live watches Oct 6-8 (data/nongrad and data/nongrad/watch*; research/nongrad_study.replay recomputed in
     memory, data/nongrad/replay.jsonl is not rewritten): the coins the scan saw that the rule buys, without the
     small-buy skip (as O), each coin once at its earliest 85% crossing, resolved buys only. Outcomes: graduated
     while held (0/1) and the trade (graduates at g+300, the rest at the 120-min time stop), gross.
  S  support, the bot's own paper week before the 7 days: research/shadow_oct2.csv, the 169 closed shadow trades
     the rule bought (Sep 25 - Oct 2, never-graduates included); ret_pct is after that week's book costs; buy time =
     time_utc + minutes_to_buy. Independent of the 7-day numbers in the question.
  T  the market: every SOL-paired graduation in data/cliff, cliff_oct6, cliff_oct7, cliff_oct7b (Oct 4 16:34 - Oct 6
     21:34, contiguous) and data/flow_fresh (Oct 7 05:45 - Oct 8 01:11), 1-s candles to g+900; the pool tapes of
     the BOOST graduates (data/flow, g-2 .. g+31 s); PumpPortal's migration feed inside each watch (W).
- PRIMARY, two tests, each NIGHT minus REST with a 90% interval from a DAY-BLOCK bootstrap (the UTC days are drawn
  with replacement 5,000 times, every trade of a drawn day comes along; draws without a NIGHT or a REST trade are
  dropped and counted). The ordinary bootstrap (trades resampled within each group) is shown next to it.
    P1  O: the mean trade.
    P2  W: the graduation share.
- DECISION, fixed in advance:
    REAL AND STABLE  P1 and P2 both below 0 with their day-block 90% intervals below 0, AND NIGHT below the same
                     day's REST on every day that has both (O, W and S), AND a market-wide mechanism in T that is
                     also worse at night.
    PLAUSIBLE        the same sign in O, W and S and on most days, intervals across 0.
    NOISE            the signs disagree between sets or days, or one night makes the effect.
- SECONDARY: 4-hour bins (00-04 ... 20-24) and the quoted 6-hour bins; weekday vs weekend (Sat/Sun UTC); a per-day
  table (each UTC day: NIGHT and REST n, mean, median, graduation share); P1 / P2 on S and the trade on W; medians
  and the mean without each group's best coin.
- MECHANISM, NIGHT vs REST (day-block intervals): graduations an hour (all, BOOST climbed, one-buy launches, no
  buyback; T in whole UTC hours from 3 h after a listing's oldest creation to its last graduation, and the watches'
  feed); the BOOST agent's buys in the pool's first 30 s (found or not, buys, SOL a buy) and the rest of the pool's
  first 30 s (trades, buyers, SOL share sold) from data/flow; the price slide = the 1-s close at g+300 / the
  nominal graduation price, and wipe-outs (under 0.3x), for every BOOST climbed graduate (T) and for O; on O the buy
  level, the wait from buy to graduation, and the climb (data/skip_oct: climb_avg_buy, climb_buyers); O's trade
  split exactly into log(slide) - log(buy level).
- WHAT A SKIP WOULD DO, on O, W and S: trades lost, mean a trade and total with and without the NIGHT buys, gross
  and after a 4.6% round trip (nongrad_study.COSTS[1]; S is already after costs).

RESULTS (Oct 10; NIGHT = 00-06 UTC, REST = the other 18 h)
- Sets: O 272 buys (53 NIGHT) on 3 days, 2 nights (Oct 5, Oct 6); W 54 buys (18 NIGHT; 17 of them on Oct 8, 1 on
  Oct 7); S 169 trades (83 NIGHT) on 8 days, 6 nights; T 1,004 BOOST climbed graduates with g+300 (165 NIGHT), 61
  complete whole hours of graduation counts (11 NIGHT).
- PRIMARY. P1 (O, mean trade): NIGHT +1.0% (median -13.4%) vs REST +15.5% (+6.2%): -14.4%, day-block 90%
  [-39.7%, -4.4%], trades resampled [-30.4%, +2.3%]. P2 (W, graduation share): 14/18 = 77.8% vs 31/36 = 86.1%:
  -8.3%, day-block [-86.4%, -3.1%], trades resampled [-27.8%, +8.3%]. Both day-block intervals rest on 3 days
  with 2 nights: a block bootstrap on 2-3 clusters has only a handful of distinct draws (P2's -86% end is the
  draw "Oct 7 only": 1 night buy, which failed) and is not a usable interval. S, the only set with enough days:
  graduation share 88% vs 93%, -5.1% [-12.4%, +1.5%]; trade (after costs) +0.3% vs +29.0% (median -4.8% vs +2.9%),
  -28.7% [-59.2%, +4.9%]. W's trade: -11.5% vs +23.6% (median -20.5% vs +11.0%).
- Per day (NIGHT vs the same day's REST, mean / median): O Oct 5 +9.8/-7.3 vs +9.7/+6.0 (a tie in the mean),
  Oct 6 -13.4/-25.5 vs -0.7/-2.0; W Oct 8 -8.5/-15.1 vs +42.2/+48.4 (graduated 82% vs 87%), Oct 7 1 buy vs 1;
  S Sep 29 -56.8/-64.4 vs +57.8/-14.9, Sep 30 +7.3/+2.5 vs +30.3/+38.2, Oct 1 +13.8/-19.7 vs +20.0/+7.6 (Sep 28:
  15 vs 1). On the 6 days with 3+ trades a side the NIGHT median is lower on 6, the mean on 5 (O Oct 5 ties).
  Day-matched NIGHT - REST: O -4.8% (vs the pooled -14.4%: Oct 4's +30.9% evening has no night in it), W -50.7%
  (one day), S -38.7% (jackpot-driven means). The pooled splits mix in big day-to-day swings.
- Bins: 00-06 is not uniquely bad. O by 4 h: 00-04 +5.2%, 04-08 +3.6%, 08-12 +17.8%, 12-16 +1.5%, 16-20 +40.4%,
  20-24 -5.0%. T's slide is worst at 04-08 (median 0.76), then 00-04 (0.89) and 20-24 (0.90); 16-20 is the best
  bin in O, S and T. Weekend vs weekday: no information (O's weekend is Oct 4 evening alone; S says the opposite).
- MECHANISM. Not the buyback: the agent is found on 95% vs 94% of night/day tapes, 2.86 vs 2.83 buys in the first
  30 s, 0.579 vs 0.578 SOL a buy. Not the graduation count: 42.5 vs 47.6 an hour in T (BOOST climbed 12.2 vs 14.2,
  interval across 0), 43 vs 45 on the watches' feed, and 08-12 UTC is quieter still (35 / 8.5 an hour) and fine.
  It is the slide after graduation and a thinner crowd: T's BOOST graduates at g+300 0.985x vs 1.058x (median
  0.85 vs 0.95; -0.073, day-block [-0.11, -0.02]); the median is lower on both nights with a same-day comparison
  (Oct 5 0.83 vs 0.93, Oct 6 0.85 vs 0.91; Oct 8's partial night 0.91 vs Oct 7's day 0.99); wipe-outs the same
  (19% vs 17%). The pool's first 30 s has fewer buyers (118 vs 140, [-36, -9]) at the same SOL share sold. O's whole gap
  is the slide: log(sale / buy) -0.126 = log(slide) -0.133 + buy level +0.004 (bought at 0.895x vs 0.892x). The
  climbs are thinner too: median 15 climb buyers vs 22 (mean 19 vs 39), and only 10% of NIGHT buys are small-buy
  crowd climbs vs 41% (research/skip_oct_study.py: those do better). Exploratory: NIGHT is still worse inside each
  climb group (the other climbs -4.5% vs +9.4%, median -16% vs -4%), so the mix explains part, not all.
- A "skip 00-06 UTC" rule: O loses 53 of 272 trades (19%); mean +12.6% -> +15.5%; total -0.55 stakes gross,
  +1.89 after 4.6% costs (+21.9 -> +23.8). W loses 18 of 54 (33%); after costs +7.3% -> +19.0%, total +3.9 -> +6.8;
  graduated 83.3% -> 86.1%. S loses 83 of 169 (49%); +14.9% -> +29.0% a trade but the total is unchanged (+25.1 ->
  +24.9: its night trades broke even after costs). The 7-day book in the question: -1.3% -> about +2.8% a trade.

VERDICT: PLAUSIBLE, not real-and-stable by the rule fixed above. The sign agrees everywhere (O, W, S, and the
7-day book; means, medians and graduation shares) and there is a market-wide mechanism (a deeper slide after
graduation, fewer buyers on the climb and in the pool, the buyback unchanged). But it fails "every day" (O's Oct 5
night ties its day), O and W hold two nights each, and they overlap the 7-day book in time (Oct 4-8 inside Oct 3-10),
so only S is an independent check, and S's intervals cross 0. The size is unstable (day-matched -5 points on
October's graduates, -24 on the 7-day book), and the 00-06 boundary was chosen from the data that flagged it (04-08
and 20-24 look as weak in places). Not worth a hard rule yet; the "skip 00-06 UTC" shadow variant keeps measuring
it. A rule is justified if, on new nights only, the NIGHT median trails the same day's REST on most days and the
NIGHT mean after costs is below 0 with a day-block interval (10+ nights) below 0.

  python research/hours_study.py          # local files only, ~2 min
"""

from __future__ import annotations

import calendar
import csv
import json
import math
import os
import random
import statistics as st
import sys
import time
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "research"))
import flow_study as fs  # noqa: E402
import nongrad_study as ng  # noqa: E402
import skip_oct_study as so  # noqa: E402
from memebot.strategy.boost import GRAD_PRICE_SOL  # noqa: E402

NIGHT = (0, 6)
BOOT, SEED = 5000, 1
COST = 0.046
TAPE_SETS = ("data/cliff", "data/cliff_oct6", "data/cliff_oct7", "data/cliff_oct7b", "data/flow_fresh")
LIST_LAG_S = 3 * 3600.0          # a listing by creation misses coins created before it: counts start 3 h in
SHADOW = ROOT / "research/shadow_oct2.csv"
WIPE = 0.3
BINS4 = tuple((h, h + 4) for h in range(0, 24, 4))
BINS6 = tuple((h, h + 6) for h in range(0, 24, 6))


# ------------------------------------------------------------------------------------------------ helpers

def hour(t: float) -> int:
    return time.gmtime(t).tm_hour


def is_night(t: float) -> bool:
    return NIGHT[0] <= hour(t) < NIGHT[1]


def day(t: float) -> str:
    return time.strftime("%m-%d %a", time.gmtime(t))


def weekend(t: float) -> bool:
    return time.gmtime(t).tm_wday >= 5


def mean(xs) -> float:
    xs = list(xs)
    return st.mean(xs) if xs else math.nan


def med(xs) -> float:
    xs = list(xs)
    return st.median(xs) if xs else math.nan


def no_best(xs) -> float:
    xs = sorted(xs)
    return st.mean(xs[:-1]) if len(xs) > 1 else math.nan


def p(x: float, d: int = 1) -> str:
    return "  n/a" if x is None or math.isnan(x) else f"{x:+.{d}%}"


def diff(rows: list[dict], key: str, sel=is_night) -> float:
    a = [r[key] for r in rows if r.get(key) is not None and sel(r["t"])]
    b = [r[key] for r in rows if r.get(key) is not None and not sel(r["t"])]
    return mean(a) - mean(b) if a and b else math.nan


def day_boot(rows: list[dict], key: str, sel=is_night, seed: int = SEED) -> dict:
    """NIGHT minus REST of `key`'s mean, with the UTC days resampled (block bootstrap)."""
    by: dict[str, list] = defaultdict(list)
    for r in rows:
        if r.get(key) is not None:
            by[day(r["t"])].append(r)
    days = sorted(by)
    rng, ds, dropped = random.Random(seed), [], 0
    for _ in range(BOOT):
        pick = [r for d in rng.choices(days, k=len(days)) for r in by[d]]
        x = diff(pick, key, sel)
        if math.isnan(x):
            dropped += 1
        else:
            ds.append(x)
    ds.sort()
    nights = sum(1 for d in days if any(sel(r["t"]) for r in by[d]))
    out = {"d": diff(rows, key, sel), "days": len(days), "nights": nights, "dropped": dropped / BOOT}
    if ds:
        out.update(lo=ds[int(0.05 * len(ds))], hi=ds[int(0.95 * len(ds)) - 1], below=sum(x < 0 for x in ds) / len(ds))
    return out


def coin_boot(rows: list[dict], key: str, sel=is_night, seed: int = SEED) -> tuple[float, float]:
    a = [r[key] for r in rows if r.get(key) is not None and sel(r["t"])]
    b = [r[key] for r in rows if r.get(key) is not None and not sel(r["t"])]
    if len(a) < 2 or len(b) < 2:
        return math.nan, math.nan
    rng = random.Random(seed)
    ds = sorted(mean(rng.choices(a, k=len(a))) - mean(rng.choices(b, k=len(b))) for _ in range(BOOT))
    return ds[int(0.05 * BOOT)], ds[int(0.95 * BOOT) - 1]


def test_line(name: str, rows: list[dict], key: str, pct: bool = True, sel=is_night) -> str:
    b = day_boot(rows, key, sel)
    lo, hi = coin_boot(rows, key, sel)
    f = (lambda x: p(x)) if pct else (lambda x: "  n/a" if math.isnan(x) else f"{x:+.3g}")
    if "lo" not in b:
        return f"   {name}: {f(b['d'])} (no valid day-block draw)"
    return (f"   {name}: {f(b['d'])}  day-block 90% [{f(b['lo'])}, {f(b['hi'])}] ({b['days']} days, {b['nights']} "
            f"with a night; {b['dropped']:.0%} of draws had no night or no rest; {b['below']:.0%} of draws below 0)"
            f"  | trade-resampled 90% [{f(lo)}, {f(hi)}]")


# --------------------------------------------------------------------------------------------------- sets

def oct_rows() -> list[dict]:
    rows = []
    for c, r in so.bought():
        f = ROOT / "data/skip_oct" / f"{c.mint}.json"
        climb = json.loads(f.read_text())["climb"] if f.exists() else {}
        seen = bool(climb.get("climb_seen"))
        s300 = c.at(c.g + 300)
        rows.append({"mint": c.mint, "set": c.set, "t": r["fill_t"], "g": c.g, "ret": r["ret"] - 1, "grad": 1.0,
                     "slide": s300 / GRAD_PRICE_SOL, "entry": r["entry_nom"], "wait": (c.g - r["fill_t"]) / 60,
                     "lr": math.log(r["ret"]), "lslide": math.log(s300 / GRAD_PRICE_SOL),
                     "lentry": math.log(r["entry_nom"]), "wipe": float(s300 / GRAD_PRICE_SOL < WIPE),
                     "avg_buy": climb.get("climb_avg_buy") if seen else None,
                     "buyers": climb.get("climb_buyers") if seen else None})
    return rows


def watch_sets() -> tuple[list[dict], list[dict], list[dict]]:
    """W's buys, every coin first at 85% inside a watch, and the watch windows with PumpPortal's graduations."""
    base = ROOT / "data/nongrad"
    outs = [base] + sorted(x for x in base.glob("watch*") if (x / "watch.json").exists())
    rows, windows = [], []
    for out in outs:
        _meta, start, end = ng.window(out)
        migs = [m["ts"] for m in ng._read(out / "migrations.jsonl") if start <= m["ts"] <= end]
        windows.append({"watch": out.name, "t": (start + end) / 2, "start": start, "end": end,
                        "rate": len(migs) / (end - start) * 3600, "n": len(migs)})
        for f in sorted((out / "coins").glob("*.json")):
            rows.append(ng.replay(json.loads(f.read_text()), start, end) | {"watch": out.name})
    inside = [r for r in rows if r.get("t85") and r["why"] != "first at 85% outside the watch"]
    first: dict[str, dict] = {}
    for r in sorted(inside, key=lambda r: r["t85"]):
        first.setdefault(r["mint"], r)
    reach = [{"t": r["t85"], "grad": float(bool(r["g"])), "why": r["why"]} for r in first.values()]
    buys = [{"t": r["fill_ts"], "ret": r["ret"], "grad": float(r["grad"]), "small": r["small_climb"],
             "watch": r["watch"], "avg_buy": r.get("climb_avg_buy")}
            for r in first.values() if r["why"] == "bought" and r["source"] == "scan" and not r.get("pending")]
    return buys, reach, windows


def shadow_rows() -> list[dict]:
    rows = []
    for r in csv.DictReader(SHADOW.open()):
        if r["bought_by_rule"] != "True" or r["closed"] != "True" or not r["ret_pct"]:
            continue
        t0 = calendar.timegm(time.strptime(r["time_utc"], "%Y-%m-%d %H:%M:%S"))
        rows.append({"t": t0 + float(r["minutes_to_buy"] or 0) * 60, "ret": float(r["ret_pct"]) / 100,
                     "grad": float(r["graduated"] == "True")})
    return rows


def tape_sets() -> tuple[list[dict], list[tuple[float, float]]]:
    """Every SOL-paired graduation of the tape sets, and the spans whose graduation counts are complete."""
    rows, spans = [], []
    for folder in TAPE_SETS:
        created, gs = [], []
        for f in sorted((ROOT / folder).glob("*.json")):
            d = json.loads(f.read_text())
            g = d.get("g")
            created.append(d["created_ms"] / 1000)
            if d.get("skipped") or not g:
                continue
            gs.append(g)
            kind = ("one-buy launch" if g - d["created_ms"] / 1000 < 60 else
                    "no buyback" if d.get("boost_mode") == "NONE" else "BOOST climbed")
            cs, at = fs.candles_of(d)
            s300 = at(g + 300) if cs and cs[-1][0] >= g + 300 else None
            rows.append({"mint": d["mint"], "t": g, "kind": kind, "set": Path(folder).name,
                         "slide": s300 / GRAD_PRICE_SOL if s300 else None,
                         "wipe": float(s300 / GRAD_PRICE_SOL < WIPE) if s300 else None})
        spans.append((max(min(created) + LIST_LAG_S, min(gs)), max(gs)))
    return rows, spans


def hour_counts(rows: list[dict], spans: list[tuple[float, float]]) -> list[dict]:
    """Graduations in each whole UTC hour inside a complete span, by kind."""
    out = []
    for a, b in spans:
        h = math.ceil(a / 3600) * 3600
        while h + 3600 <= b:
            sel = [r for r in rows if h <= r["t"] < h + 3600]
            row = {"t": h, "all": float(len(sel))}
            for k in ("BOOST climbed", "one-buy launch", "no buyback"):
                row[k] = float(sum(r["kind"] == k for r in sel))
            out.append(row)
            h += 3600
    return out


def flow_rows() -> list[dict]:
    rows = []
    for f in sorted((ROOT / "data/flow").glob("*.json")):
        tp = json.loads(f.read_text())
        g = tp["g"]
        if not tp.get("complete"):
            continue
        got = fs.pool_of(tp, g)
        if got is None:
            continue
        pool, agent = got
        ag = [x for x in pool if x["wallet"] == agent and x["is_buy"]]
        other = [x for x in pool if x["wallet"] != agent and x["ts"] <= g + 30]
        sold = sum(x["sol"] for x in other if not x["is_buy"])
        bought = sum(x["sol"] for x in other if x["is_buy"])
        rows.append({"mint": tp["mint"], "t": g, "agent": float(agent is not None),
                     "agent_buys": float(len([x for x in ag if x["ts"] <= g + 30])) if agent else None,
                     "agent_sol": mean(x["sol"] for x in ag) if ag else None,
                     "agent_first": (ag[0]["ts"] - g) if ag else None,
                     "pool_n": float(len(other)), "pool_buyers": float(len({x["wallet"] for x in other if x["is_buy"]})),
                     "pool_sol": sold + bought, "sell": sold / (sold + bought) if sold + bought else None})
    return rows


# --------------------------------------------------------------------------------------------- reporting

def bins_table(name: str, rows: list[dict], bins, grad: bool = False) -> None:
    cells = []
    for a, b in bins:
        sel = [r for r in rows if a <= hour(r["t"]) < b]
        xs = [r["ret"] for r in sel]
        g = f" grad {mean(r['grad'] for r in sel):.0%}" if grad and sel else ""
        cells.append(f"{a:02d}-{b:02d} n {len(sel):>3} mean {p(mean(xs))} med {p(med(xs))}{g}")
    print(f"   {name}:\n      " + "\n      ".join(cells))


def per_day(name: str, rows: list[dict], grad: bool = False) -> None:
    by: dict[str, list] = defaultdict(list)
    for r in rows:
        by[day(r["t"])].append(r)
    print(f"   {name} (NIGHT | REST: n, mean, median" + (", graduated" if grad else "") + "; NIGHT - REST)")
    for d in sorted(by):
        cells = []
        for s in (True, False):
            sel = [r for r in by[d] if is_night(r["t"]) == s]
            xs = [r["ret"] for r in sel]
            cells.append(f"{len(sel):>3} {p(mean(xs))} {p(med(xs))}" +
                         (f" {mean(r['grad'] for r in sel):>4.0%}" if grad and sel else "     " if grad else ""))
        dd = diff(by[d], "ret")
        dg = diff(by[d], "grad") if grad else math.nan
        print(f"      {d}: {cells[0]} | {cells[1]} ; {p(dd)}" + (f", grad {p(dg, 0)}" if grad and not math.isnan(dg)
                                                                     else ""))


def within_day(name: str, rows: list[dict], key: str = "ret", min_n: int = 3) -> None:
    """Added after the first run (a summary of the per-day table, not pre-registered): on the days with min_n+ trades
    on both sides, how often NIGHT is below the same day's REST, and the day-matched difference (each day's NIGHT -
    REST, weighted by its NIGHT trades), which removes the day-to-day swings a pooled split mixes in."""
    by: dict[str, list] = defaultdict(list)
    for r in rows:
        by[day(r["t"])].append(r)
    ds, below_m, below_med, w = [], 0, 0, 0
    for d in sorted(by):
        a = [r[key] for r in by[d] if is_night(r["t"])]
        b = [r[key] for r in by[d] if not is_night(r["t"])]
        if len(a) < min_n or len(b) < min_n:
            continue
        ds.append(d)
        below_m += mean(a) < mean(b)
        below_med += med(a) < med(b)
        w += len(a) * (mean(a) - mean(b))
    n_night = sum(sum(is_night(r["t"]) for r in by[d]) for d in ds)
    print(f"   {name}: {len(ds)} days with {min_n}+ trades on both sides; NIGHT mean below REST on {below_m}, median "
          f"below on {below_med}; day-matched NIGHT - REST {p(w / n_night) if n_night else '  n/a'}")


def skip_line(name: str, rows: list[dict], cost: float, grad: bool = False) -> None:
    keep = [r for r in rows if not is_night(r["t"])]
    lost = len(rows) - len(keep)
    a = [r["ret"] - cost for r in rows]
    k = [r["ret"] - cost for r in keep]
    print(f"   {name}: {len(rows)} trades -> {len(keep)} ({lost} lost, {lost / len(rows):.0%}); mean {p(mean(a))} -> "
          f"{p(mean(k))} ({p(mean(k) - mean(a))}); total {sum(a):+.2f} -> {sum(k):+.2f} stakes ({sum(k) - sum(a):+.2f})"
          + (f"; graduated {mean(r['grad'] for r in rows):.1%} -> {mean(r['grad'] for r in keep):.1%}" if grad else ""))


def group_line(name: str, rows: list[dict], key: str, fmt=lambda x: f"{x:.3g}", sel=is_night) -> str:
    a = [r[key] for r in rows if r.get(key) is not None and sel(r["t"])]
    b = [r[key] for r in rows if r.get(key) is not None and not sel(r["t"])]
    bb = day_boot(rows, key, sel)
    ci = f" day-block 90% of the difference [{bb['lo']:+.3g}, {bb['hi']:+.3g}]" if "lo" in bb else ""
    return (f"   {name}: NIGHT n {len(a)} mean {fmt(mean(a))} median {fmt(med(a))} | REST n {len(b)} mean "
            f"{fmt(mean(b))} median {fmt(med(b))} | diff {mean(a) - mean(b):+.3g}{ci}")


def main() -> None:
    os.chdir(ROOT)                    # the imported studies read data/ relative to the repo
    O = oct_rows()
    W, reach, windows = watch_sets()
    S = shadow_rows()
    T, spans = tape_sets()
    H = hour_counts(T, spans)
    F = flow_rows()
    boost = [r for r in T if r["kind"] == "BOOST climbed" and r["slide"] is not None]

    print("== sets")
    for name, rows in (("O  October graduates the rule buys", O), ("W  live watches, rule's buys", W),
                       ("S  shadow week Sep 25 - Oct 2", S), ("T  BOOST climbed graduates with g+300", boost)):
        n = sum(is_night(r["t"]) for r in rows)
        print(f"   {name}: {len(rows)} ({n} NIGHT), days {', '.join(sorted({day(r['t']) for r in rows}))}")
    print("   T complete-count spans: " + ", ".join(f"{time.strftime('%m-%d %H:%M', time.gmtime(a))} - "
                                                     f"{time.strftime('%m-%d %H:%M', time.gmtime(b))}" for a, b in spans)
          + f"; {len(H)} whole hours ({sum(is_night(h['t']) for h in H)} NIGHT)")

    print("\n== PRIMARY (NIGHT 00-06 UTC minus REST)")
    print(test_line("P1  O, mean trade (graduates, gross)", O, "ret"))
    print(test_line("P2  W, graduation share", W, "grad"))
    print("   secondary on the same footing:")
    print(test_line("W, mean trade (gross)", W, "ret"))
    print(test_line("S, graduation share", S, "grad"))
    print(test_line("S, mean trade (after book costs)", S, "ret"))
    for name, rows in (("O", O), ("W", W), ("S", S)):
        a = [r["ret"] for r in rows if is_night(r["t"])]
        b = [r["ret"] for r in rows if not is_night(r["t"])]
        print(f"   {name}: NIGHT n {len(a)} mean {p(mean(a))} median {p(med(a))} without the best {p(no_best(a))} | "
              f"REST n {len(b)} mean {p(mean(b))} median {p(med(b))} without the best {p(no_best(b))}")

    print("\n== per day")
    per_day("O", O)
    per_day("W", W, grad=True)
    per_day("S", S, grad=True)
    print("   T, BOOST climbed graduates, slide (g+300 / graduation price) by day: NIGHT | REST (n, mean, median)")
    by: dict[str, list] = defaultdict(list)
    for r in boost:
        by[day(r["t"])].append(r)
    for d in sorted(by):
        a = [r["slide"] for r in by[d] if is_night(r["t"])]
        b = [r["slide"] for r in by[d] if not is_night(r["t"])]
        print(f"      {d}: {len(a):>3} {mean(a):.2f} {med(a):.2f} | {len(b):>3} {mean(b):.2f} {med(b):.2f}")
    print("   within-day summary (added after the first run):")
    within_day("O trade", O)
    within_day("W trade", W)
    within_day("S trade", S)
    within_day("T slide", boost, "slide")

    print("\n== bins")
    bins_table("O, 6-hour bins (reproduces the quoted split)", O, BINS6)
    bins_table("O, 4-hour bins", O, BINS4)
    bins_table("W, 4-hour bins", W, BINS4, grad=True)
    bins_table("S, 4-hour bins", S, BINS4, grad=True)
    bins_table("S, 6-hour bins", S, BINS6, grad=True)
    print("   weekend (Sat/Sun UTC) minus weekday:")
    for name, rows in (("O", O), ("W", W), ("S", S)):
        print("   " + test_line(f"{name} mean trade", rows, "ret", sel=weekend).strip())

    print("\n== mechanism (NIGHT vs REST)")
    for k in ("all", "BOOST climbed", "one-buy launch", "no buyback"):
        print(group_line(f"T graduations an hour, {k}", H, k, fmt=lambda x: f"{x:.1f}"))
    print(group_line("watches' PumpPortal graduations an hour", windows, "rate", fmt=lambda x: f"{x:.1f}"))
    print(group_line("T slide, BOOST climbed graduates", boost, "slide", fmt=lambda x: f"{x:.3f}"))
    print(group_line("T wipe-outs (<0.3x at g+300), BOOST climbed", boost, "wipe", fmt=lambda x: f"{x:.1%}"))
    print(group_line("flow: agent found in the tape", F, "agent", fmt=lambda x: f"{x:.1%}"))
    print(group_line("flow: agent buys in g..g+30", F, "agent_buys", fmt=lambda x: f"{x:.2f}"))
    print(group_line("flow: agent SOL a buy", F, "agent_sol", fmt=lambda x: f"{x:.3f}"))
    print(group_line("flow: agent's first buy (s after g)", F, "agent_first", fmt=lambda x: f"{x:.1f}"))
    print(group_line("flow: other pool trades g..g+30", F, "pool_n", fmt=lambda x: f"{x:.1f}"))
    print(group_line("flow: other pool buyers g..g+30", F, "pool_buyers", fmt=lambda x: f"{x:.1f}"))
    print(group_line("flow: SOL traded g..g+30 (others)", F, "pool_sol", fmt=lambda x: f"{x:.1f}"))
    print(group_line("flow: SOL share sold g..g+30", F, "sell", fmt=lambda x: f"{x:.3f}"))
    print(group_line("O slide (g+300 / graduation price)", O, "slide", fmt=lambda x: f"{x:.3f}"))
    print(group_line("O wipe-outs", O, "wipe", fmt=lambda x: f"{x:.1%}"))
    print(group_line("O buy level (fill / graduation price)", O, "entry", fmt=lambda x: f"{x:.3f}"))
    print(group_line("O wait, buy to graduation (min)", O, "wait", fmt=lambda x: f"{x:.1f}"))
    print(group_line("O climb_avg_buy (SOL)", O, "avg_buy", fmt=lambda x: f"{x:.3f}"))
    print(group_line("O climb_buyers", O, "buyers", fmt=lambda x: f"{x:.1f}"))
    print(group_line("O log(sale / buy)", O, "lr", fmt=lambda x: f"{x:+.3f}"))
    print(group_line("O   = log(slide)", O, "lslide", fmt=lambda x: f"{x:+.3f}"))
    print(group_line("O   - log(buy level)", O, "lentry", fmt=lambda x: f"{x:+.3f}"))
    print("   T graduations an hour by 4-hour bin (all / BOOST climbed), and T slide by bin:")
    for a, b in BINS4:
        hs = [h for h in H if a <= hour(h["t"]) < b]
        sl = [r["slide"] for r in boost if a <= hour(r["t"]) < b]
        print(f"      {a:02d}-{b:02d}: {len(hs):>2} h, {mean(h['all'] for h in hs):5.1f} / "
              f"{mean(h['BOOST climbed'] for h in hs):4.1f} an hour; slide n {len(sl):>3} mean {mean(sl):.3f} "
              f"median {med(sl):.3f}")
    print("   watch windows (graduations an hour on PumpPortal's feed; W buys / graduated):")
    for w in windows:
        wb = [r for r in W if r["watch"] == w["watch"]]
        print(f"      {w['watch']:<8} {time.strftime('%m-%d %H:%M', time.gmtime(w['start']))}-"
              f"{time.strftime('%H:%M', time.gmtime(w['end']))} {w['rate']:5.1f}/h  buys {len(wb)} graduated "
              f"{sum(r['grad'] for r in wb):.0f}")
    print(group_line("W: coins first at 85% inside a watch that graduated", reach, "grad", fmt=lambda x: f"{x:.1%}"))
    print("   EXPLORATORY (added after the first run): is it the climb mix? O's trade by climb, NIGHT vs REST")
    for lab, f in (("small-buy climbs (avg < 0.3 SOL)", lambda r: r["avg_buy"] is not None and r["avg_buy"] < 0.3),
                   ("the other climbs (avg 0.3+)", lambda r: r["avg_buy"] is not None and r["avg_buy"] >= 0.3),
                   ("20+ climb buyers", lambda r: r["buyers"] is not None and r["buyers"] >= 20),
                   ("under 20 climb buyers", lambda r: r["buyers"] is not None and r["buyers"] < 20)):
        a = [r for r in O if f(r) and is_night(r["t"])]
        b = [r for r in O if f(r) and not is_night(r["t"])]
        print(f"      {lab}: NIGHT n {len(a)} mean {p(mean(r['ret'] for r in a))} median {p(med(r['ret'] for r in a))}"
              f" slide {med(r['slide'] for r in a):.2f} | REST n {len(b)} mean {p(mean(r['ret'] for r in b))} median "
              f"{p(med(r['ret'] for r in b))} slide {med(r['slide'] for r in b):.2f}")

    print("\n== a 'skip 00-06 UTC' rule")
    for name, rows, cost, g in (("O gross", O, 0.0, False), (f"O after {COST:.1%}", O, COST, False),
                                ("W gross", W, 0.0, True), (f"W after {COST:.1%}", W, COST, True),
                                ("S (after the week's book costs)", S, 0.0, True)):
        skip_line(name, rows, cost, g)


if __name__ == "__main__":
    main()
