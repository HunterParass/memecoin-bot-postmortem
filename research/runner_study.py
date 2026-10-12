"""Let the jackpots run? Holding BOOST graduates for hours instead of selling at the buyback (Oct 11, Ideas #308)

Your observation: the paper journal's +1,220% coin was held almost 24 h (time-stopped at the next start-up, the
computer had been off) and another coin held ~6 h made ~+200%. Is that luck, or would holding winners longer pay?

What we already knew (read before this):
  #177 selling 420 s-1 h after graduation is worse than 300 s; #189 a 20% runner slice for 1-4 h: noise, mostly
  worse (Sept); #249 "2x+ at the sale, 20% trail" to 900 s: +9/+4 in sample, -2.8 out of sample; #244 the cliff:
  ~6 min after graduation the farmers dump (median coin 0.11x the graduation price at 30 min, 0.07x at 6 h,
  BEYOND_BOOST.md 2); the Oct 9 report: 11 trades left open while the computer slept lost 0.27 SOL net. And the first
  week's 10x coin, SI, made +1,593% in the shadow book, which sells at 300 s: that jackpot was made by 300 s.

PRE-REGISTERED (Oct 11, before any 24 h result for these policies was computed)
  Sets
    O24  the rule's buys among the Oct 4-5 graduates with 24 h of 1-minute prices (data/market_map) and 1-second
         prices around graduation (the October rule sets, research/longwin_study / skip_oct_study)
    S24  the home PC's shadow book graduates, Sept 25 - Oct 2 (research/shadow_oct2.csv, 153), and the live watches'
         graduates (46), with 24 h of 1-minute prices downloaded for this study (data/runner/)
  Baseline B   today's exit: at graduation + 30 s sell unless at 1.1x+ the graduation price, then sell at + 300 s
               (research/stop_loss_study.exit_of), filled 2 s late
  Policies     all start at B's sale (time t_s, price p_s); the held part sells at a 1-minute close
    H(h)       hold 100% to h after graduation, h = 1 h, 6 h, 24 h (the "computer was off" case)
    S20(h)     sell 80% at t_s, hold 20% to h = 1 h, 6 h, 24 h
    C20(k)     as S20(24 h), but only on coins with p_s >= k x the graduation price, k = 1.5, 2, 3
    T20        as C20(2), plus a 50% trailing stop on 1-minute closes from the slice's high, at the latest 24 h
  Costs        the held part pays one more sale: 1.25% fee + 1% slippage (2.25 points of the part)
  Metrics      change in points a graduate vs B (and per buy at 85% graduating); median change; slices ending at
               3x+ / 10x+ their sale price; bootstrap 90% interval (coins resampled); each half by graduation time;
               growth: mean log(1 + f x r) at f = 2% and 5% of the bankroll vs B
  Descriptive  the runner rate: share of graduates whose best 1-minute close in 24 h is 3x+ / 10x+ p_s, and the
               share still there at 24 h (a hold gets the close, not the best)
  Verdict      a policy is a lead only if it gains in both halves of O24 with the interval's low end above 0, AND
               doesn't lose on S24. Otherwise B stays.
  Second question (features at the sale, research/runner_features_study.py): fixed in that script's docstring.

ADDED AFTER THE O24 RUN, BEFORE ANY S24 DATA EXISTED (Oct 11, 23:30 UTC): O24 showed the runners were cheap at the
  sale (0.8-1.2x the graduation price) and peaked ~1 h later, so every price cut above misses them. One more policy:
    U20    sell 80% at t_s, hold 20% on EVERY coin with T20's 50% trailing stop on 1-minute closes, at the latest 24 h
  (#189 tried this to 1-4 h on September data: noise.) Found on O24, so O24 can't test it: it is a lead only if on S24
  it gains with the 90% interval's low end above 0. Its O24 row is shown, marked exploratory.

RESULTS: below, after the runs.

RESULTS (O24, Oct 11): every policy loses, in both halves, with the whole 90% interval below 0. B stays.
  Set: 157 trades, all of the rule's 157 Oct 4-5 buys (data/cliff, V4); the Oct 5-6 / 6-7 buys (115) have no
  market_map file. DATA PROBLEM: market_map was fetched on Oct 5 (15:13 / 22:14 UTC), so only 2 of the 157 files
  reach 24 h after graduation (1.2-22.3 h, median 14.0 h; 17 of all 1,049). The minutes after each file's fetch were
  fetched on Oct 11 with the same request (data/runner_o24/, --download-o24); on the 21,462 minutes both have the
  two agree exactly. Units: the 1-minute closes equal the 1-second close at the minute's end on all 3,193 minutes
  inside the 1-second windows (ratio 1.0000). B: +24.0% a graduate (median +8.8%); 99 sold at g+32, 58 at g+300.
  Change vs B in points a graduate [bootstrap 90%] (half 1 / half 2; a buy at 85% graduating = 0.85x):
    H(1 h)   -50.9 [-84.0, -12.5] (-58.1 / -43.7)    S20(1 h)  -10.2 [-16.6, -2.5] (-11.6 / -8.7)
    H(6 h)   -59.4 [-98.5, -10.2] (-93.8 / -24.5)    S20(6 h)  -11.9 [-19.6, -1.9] (-18.8 / -4.9)
    H(24 h) -104.2 [-120.8, -84.3] (-116.6 / -91.6)  S20(24 h) -20.8 [-24.1, -17.1] (-23.3 / -18.3)
    C20(1.5) -7.0 [-9.7, -4.5] (20 held)   C20(2) -5.2 [-7.8, -2.9] (13)   C20(3) -3.0 [-5.4, -1.1] (5)
    T20      -2.1 [-3.7, -0.7] (13 held); growth (mean log(1 + f r)) is lower than B for every policy at f = 2% and 5%
  Medians: -95 to -104 points for H, -19 to -21 for S20 (the median coin is 0.07x its sale price at 1 h, 0.06x at
  6 h and 24 h). Slices ending 3x+ / 10x+ their sale price: 7 / 1 at 1 h, 6 / 2 at 6 h, 1 / 1 at 24 h; none under the
  C20 cuts or T20. Not a cost effect: with no extra sale cost every interval is still below 0.
  Runner rate: 21 of 157 (13.4%) had a 1-minute close 3x+ p_s within 24 h and 5 (3.2%) 10x+, peaking 0-7 h after
  graduation (median ~1 h); 1 (0.6%) was still 3x+ (and 10x+) at 24 h: BACKERS, sold by B at g+32 at 0.80x the
  graduation price, 15.9x p_s at 24 h. The runners mostly looked like nothing at the sale: 12 of 21 were sold at
  g+32 (under 1.1x at g+30), and none of the five 10x runners was at 1.5x+ the graduation price at its sale
  (0.80-1.23x), so the C20 / T20 cuts never hold them. The coins already 2x+ at the sale had made their move: all 13
  were at 0.01-0.32x p_s at 24 h.
  U20 (added after this run, exploratory here): -13.1 [-15.6, -10.3] (-13.2 / -13.0), 2 slices ended 3x+. Even on the
  set it was found on it loses: the runners crash with the rest at the cliff (~6 min) before they run, so a 50% trail
  sells them in the crash. Catching them means holding through a -90% fall on every coin, which is H: -51 to -104.

RESULTS (S24, Oct 12): the same. Every policy loses on our own coins, and U20 is not a lead.
  Set: 198 of 199 graduates (153 from the home PC's shadow book Sept 25 - Oct 2, 45 from the live watches; 1 not
  fetched), 24 h of 1-minute prices downloaded Oct 11-12 (research/runner_download.py, after g + 24 h for every coin;
  a coin's last candle is its last trade). DEVIATION: 129 shadow coins have no recorded fill, so their entry is the
  bot's average 0.89x the graduation price; the 69 with a recorded fill alone give the same answer (below). The
  shadow coins' 1-second prices come from trade pages around the anchors (gaps between), so the unit check is looser
  (within 1% on 61% of minutes; 89% on the 69). B: +28.4% a graduate (median +9.3%); 124 sold at g+32, 74 at g+300.
  Change vs B in points a graduate [bootstrap 90%] (half 1 / half 2):
    H(1 h)   -76.1 [-99.6, -51.5] (-60.2 / -91.9)     S20(1 h)  -15.2 [-19.9, -10.6]
    H(6 h)  -104.5 [-123.0, -89.5]                    S20(6 h)  -20.9 [-24.6, -17.9]
    H(24 h) -116.6 [-134.4, -103.0]                   S20(24 h) -23.3 [-26.9, -20.6]
    C20(1.5) -7.3 (25 held)   C20(2) -5.1 (12)   C20(3) -2.7 (3)   T20 -3.5 (12)
    U20     -12.8 [-17.2, -9.0] (-11.4 / -14.2): not a lead
  The 69 with a recorded fill: H -89 / -102 / -109, S20 -18 / -20 / -22, U20 -13.3 [-15.9, -10.6].
  Runner rate: 18 of 198 (9%) had a 1-minute close 3x+ p_s within 24 h, 2 (1%) 10x+; none was still 3x+ at 24 h. The
  median coin is at 0.09x its sale price at 1 h, 0.06x at 24 h; 4 of 198 were above it at 24 h.
  Our four biggest (x the graduation price): SI 16.47x at g+300 (the shadow book's +1,593%), 0.05x at 1 h; cNFTs 8.14x
  at g+300, 21.3x at 37 min, 12.4x at 1 h, 0.21x at 24 h; ANTI 2.72x, 0.25x at 1 h; WLEE 2.56x, 5.80x at 7 min, 1.46x
  at 1 h, 0.05x at 6 h. Our jackpots were made inside the buyback; holding them gave it back.
ANSWER: no. On both sets every way of holding past the buyback loses, in both halves, with every interval below 0.
  About 1 coin in 10 runs 3x+ after our sale, but on the way it crashes with the rest at the ~6-minute cliff and
  almost none is still up 24 h later, so a held slice pays the crash on every coin for a run it rarely keeps.

  python research/runner_study.py --download-o24 --rate 0.2   # the O24 top-up into data/runner_o24/ (resumable)
  python research/runner_study.py --set O24
  python research/runner_study.py --set S24                    # data/runner/*.json, once downloaded
  Notes: B is stop_loss_study.exit_of as is (the g+30 decision filled at g+32, the g+300 sale at g+300). "At h" is
  the close of the last 1-minute candle that ended by g+h (carried forward). The extra sale costs 2.25 points of the
  held part's stake. Halves: by graduation time, the median coin in half 1 (79 / 78).
"""

from __future__ import annotations

import argparse
import asyncio
import bisect
import json
import math
import random
import statistics as st
import sys
import time
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import stop_loss_study as sl  # noqa: E402  (Path1s, exit_of: baseline B)
from memebot.strategy.boost import GRAD_PRICE_SOL  # noqa: E402

DAY = 86400.0
HOURS = (3600.0, 6 * 3600.0, DAY)
SLICE, CUTS, TRAIL_CUT, TRAIL = 0.20, (1.5, 2.0, 3.0), 2.0, 0.50
COST = 0.0125 + 0.01            # the held part's extra sale: fee + slippage, points of the part
GRAD_SHARE = 0.85               # "per buy at 85% graduating": the policies only act after graduation
FS = (0.02, 0.05)
BOOT, SEED = 5000, 1
MARKET_MAP, RUNNER = Path("data/market_map"), Path("data/runner")
TOP_UP = Path("data/runner_o24")   # 1-minute prices for the hours after market_map's fetch (see download_o24)
O24_SET = "cliff"                  # the Oct 4-5 rule set of research/longwin_study


class Minutes:
    """1-minute candles (t = the minute's start, close). The price at T is the close of the last minute that ended
    by T (no look-ahead), carried forward through minutes without trades."""

    def __init__(self, rows):
        self.rows = sorted((float(t), float(p)) for t, p in rows)
        self.ts = [t for t, _ in self.rows]

    def at(self, T: float) -> float | None:
        i = bisect.bisect_right(self.ts, T - 60.0) - 1
        return self.rows[i][1] if i >= 0 else None

    def closes(self, a: float, b: float) -> list[tuple[float, float]]:
        """(end time, close) of the minutes ending in (a, b]."""
        i, j = bisect.bisect_right(self.ts, a - 60.0), bisect.bisect_right(self.ts, b - 60.0)
        return [(t + 60.0, p) for t, p in self.rows[i:j]]


# ---------------------------------------------------------------- policies (each returns (return, slice end / p_s))

def held(tr: dict, frac: float, p_end: float) -> float:
    """The trade's return when `frac` is held from B's sale and sold at p_end (paying the extra sale)."""
    e = tr["entry"]
    return (1 - frac) * tr["r_b"] + frac * (p_end / e - 1 - COST)


def hold_to(h: float, frac: float):
    def f(tr):
        p = tr["mins"].at(tr["g"] + h)
        return held(tr, frac, p), p / tr["p_s"]
    return f


def cut(k: float, inner):
    def f(tr):
        return inner(tr) if tr["p_s"] >= k * GRAD_PRICE_SOL else (tr["r_b"], None)
    return f


def trail(tr):
    """The slice's sale under a 50% trailing stop on 1-minute closes from its high (from p_s), at the latest 24 h."""
    hi, end = tr["p_s"], tr["g"] + DAY
    for _, p in tr["mins"].closes(tr["t_s"], end):
        if p <= (1 - TRAIL) * hi:
            return held(tr, SLICE, p), p / tr["p_s"]
        hi = max(hi, p)
    p = tr["mins"].at(end)
    return held(tr, SLICE, p), p / tr["p_s"]


def hname(h: float) -> str:
    return f"{h / 3600:.0f} h"


POLICIES = ([(f"H({hname(h)})", hold_to(h, 1.0)) for h in HOURS]
            + [(f"S20({hname(h)})", hold_to(h, SLICE)) for h in HOURS]
            + [(f"C20({k:g})", cut(k, hold_to(DAY, SLICE))) for k in CUTS]
            + [("T20", cut(TRAIL_CUT, trail))]
            + [("U20*", trail)])   # added after O24 (exploratory there), tested on S24


# ---------------------------------------------------------------- the table (any set)

def unit_check(trades: list[dict]) -> str:
    """Each 1-minute close inside the 1-second window against the 1-second close at the end of that minute."""
    ratios, coins = [], 0
    for tr in trades:
        p = tr["path1s"]
        if not p.ts:
            continue
        a, b = p.ts[0], p.ts[-1] + 1.0
        rs = [m / s for t, m in tr["mins"].rows if a <= t and t + 60.0 <= b and (s := p.at(t + 59.0))]
        coins += bool(rs)
        ratios += rs
    if not ratios:
        return "   unit check: no minute inside a 1-second window"
    ratios.sort()
    off = [abs(r - 1) for r in ratios]
    return (f"   unit check (1-minute close / 1-second close at the minute's end, {len(ratios)} minutes of {coins} "
            f"coins): median {st.median(ratios):.4f}, within 0.1% {sum(x <= 0.001 for x in off) / len(off):.0%}, "
            f"within 1% {sum(x <= 0.01 for x in off) / len(off):.0%}, range {ratios[0]:.3f} .. {ratios[-1]:.3f}")


def boot_ci(xs: list[float], rng: random.Random) -> tuple[float, float]:
    ms = sorted(st.mean(rng.choices(xs, k=len(xs))) for _ in range(BOOT))
    return ms[int(0.05 * BOOT)], ms[int(0.95 * BOOT) - 1]


def growth(rs: list[float], f: float) -> float:
    return st.mean(math.log(1 + f * r) for r in rs)


def table(name: str, trades: list[dict], verdict_on: str = "O24") -> None:
    """The pre-registered table for one set. trades: {mint, sym?, entry, fill_t, g, path1s (stop_loss_study.Path1s),
    minute_candles [(t, price)], half (1 or 2)}."""
    rows, drop = [], Counter()
    for tr in trades:
        t_s, p_s, grad = sl.exit_of(tr["path1s"], tr["g"], tr["fill_t"])
        if p_s is None:
            drop["no 1-second price at B's sale"] += 1
            continue
        mins = Minutes(tr["minute_candles"])
        if mins.at(tr["g"] + DAY) is None:
            drop["no 1-minute price at 24 h"] += 1
            continue
        rows.append({**tr, "t_s": t_s, "p_s": p_s, "grad_sale": grad, "mins": mins, "r_b": p_s / tr["entry"] - 1})
    n = len(rows)
    print(f"\n== {name}: {n} trades" + (f" (dropped: {dict(drop)})" if drop else ""))
    if not n:
        return
    halves = Counter(r["half"] for r in rows)
    print(f"   halves by graduation time: {halves[1]} / {halves[2]}; B sold at g+32 s on "
          f"{sum(r['t_s'] < r['g'] + 100 for r in rows)}, at g+300 s on {sum(r['t_s'] >= r['g'] + 100 for r in rows)}"
          f", on the curve (time stop) on {sum(not r['grad_sale'] for r in rows)}")
    print(unit_check(rows))
    rb = [r["r_b"] for r in rows]
    print(f"   B (today's exit): mean {st.mean(rb):+.1%} a graduate, median {st.median(rb):+.1%}; growth mean "
          f"log(1+f r): f=2% {growth(rb, 0.02) * 1e4:+.1f} bp, f=5% {growth(rb, 0.05) * 1e4:+.1f} bp a trade")
    rng = random.Random(SEED)
    print(f"\n   {'policy':<10}{'held':>5}  {'vs B a grad.':>12}{'a buy@85%':>10}{'median':>8}  {'90% interval':<17}"
          f"{'half 1':>8}{'half 2':>8}  {'3x+':>4}{'10x+':>5}  {'growth f=2%':>12}{'f=5%':>9}  verdict ({verdict_on})")
    for pname, pol in POLICIES:
        res = [pol(r) for r in rows]
        rp = [x[0] for x in res]
        d = [a - b for a, b in zip(rp, rb)]
        ends = [x[1] for x in res if x[1] is not None]
        lo, hi = boot_ci(d, rng)
        h = {k: [x for x, r in zip(d, rows) if r["half"] == k] for k in (1, 2)}
        hm = {k: st.mean(v) if v else float("nan") for k, v in h.items()}
        mean = st.mean(d)
        if pname.endswith("*"):   # added after O24: exploratory there, its test is S24's interval
            verdict = ("exploratory (found here)" if verdict_on == "O24"
                       else "LEAD" if lo > 0 else "not a lead (B stays)")
        elif verdict_on == "O24":
            lead = hm[1] > 0 and hm[2] > 0 and lo > 0
            verdict = "lead if S24 doesn't lose" if lead else "not a lead (B stays)"
        else:
            verdict = "doesn't lose" if mean >= 0 else "loses"
        g2, g5 = (growth(rp, f) - growth(rb, f) for f in FS)
        print(f"   {pname:<10}{len(ends):>5}  {mean * 100:>+10.1f}pt{mean * GRAD_SHARE * 100:>+8.1f}pt"
              f"{st.median(d) * 100:>+6.1f}pt  [{lo * 100:+6.1f}, {hi * 100:+6.1f}]"
              f"{hm[1] * 100:>+7.1f}{hm[2] * 100:>+8.1f}   {sum(x >= 3 for x in ends):>4}{sum(x >= 10 for x in ends):>5}"
              f"  {g2 * 1e4:>+9.1f} bp{g5 * 1e4:>+6.1f} bp  {verdict}")
    print("   (vs B: mean change in points of the stake a graduate; held: trades with a slice held; 3x+/10x+: slices "
          "ending at 3x+/10x+ their sale price p_s; growth: change in mean log(1 + f r) vs B, basis points a trade)")

    # descriptive: the runner rate, from B's sale to 24 h after graduation
    best, last = [], []
    for r in rows:
        cs = r["mins"].closes(r["t_s"], r["g"] + DAY)
        b = max(cs, key=lambda x: x[1]) if cs else (r["t_s"], r["p_s"])
        best.append((b[1] / r["p_s"], (b[0] - r["g"]) / 3600))
        last.append(r["mins"].at(r["g"] + DAY) / r["p_s"])
    for k in (3, 10):
        hit = [i for i, (b, _) in enumerate(best) if b >= k]
        still = [i for i in hit if last[i] >= k]
        print(f"   runner rate {k}x+ p_s: best 1-minute close in 24 h {len(hit)} of {n} ({len(hit) / n:.1%}); still "
              f"{k}x+ at 24 h {sum(x >= k for x in last)} ({sum(x >= k for x in last) / n:.1%}), {len(still)} of them "
              f"also among the {len(hit)}")
    for h in HOURS:
        xs = [r["mins"].at(r["g"] + h) / r["p_s"] for r in rows]
        print(f"   price at {hname(h):>4} / p_s: median {st.median(xs):.2f}x, above p_s {sum(x > 1 for x in xs)} of {n}, "
              f"mean {st.mean(xs):.2f}x")
    run = sorted((i for i, (b, _) in enumerate(best) if b >= 3), key=lambda i: -best[i][0])
    if run:
        print("   the runners (best close 3x+ p_s), at B's sale and after:")
        for i in run:
            r = rows[i]
            print(f"     {r.get('sym') or r['mint'][:6]:<12} half {r['half']}  sold at g+{r['t_s'] - r['g']:.0f} s, "
                  f"B {r['r_b']:+.0%}, p_s {r['p_s'] / GRAD_PRICE_SOL:.2f}x grad.; best {best[i][0]:.1f}x p_s at "
                  f"{best[i][1]:.1f} h; at 1 h {r['mins'].at(r['g'] + 3600) / r['p_s']:.2f}x, 6 h "
                  f"{r['mins'].at(r['g'] + 6 * 3600) / r['p_s']:.2f}x, 24 h {last[i]:.2f}x")


# ---------------------------------------------------------------- the sets

def halve(trades: list[dict]) -> list[dict]:
    """half 1: the earlier half by graduation time (the median coin goes to half 1)."""
    gs = sorted(t["g"] for t in trades)
    mid = gs[(len(gs) - 1) // 2] if gs else 0
    for t in trades:
        t["half"] = 1 if t["g"] <= mid else 2
    return trades


def o24_buys():
    """The October rule buys (V4) of the Oct 4-5 set, as stop_loss_study.october() builds them, with their mint."""
    import skip_oct_study
    out, drop = [], Counter()
    for c, r in skip_oct_study.bought():
        if c.set != O24_SET:
            drop[f"not an Oct 4-5 graduate ({c.set})"] += 1
            continue
        entry = c.at(r["fill_t"])
        if not entry:
            drop["no 1-second price at the fill"] += 1
            continue
        out.append({"mint": c.mint, "entry": entry, "fill_t": r["fill_t"], "g": c.g,
                    "path1s": sl.Path1s([(x[0], x[2], x[3]) for x in c.cs])})
    return out, drop


def o24(top_up: Path = TOP_UP) -> list[dict]:
    """O24: the rule's buys among the Oct 4-5 graduates, 1-second prices around graduation (data/longwin) joined by
    mint with data/market_map's 1-minute prices. market_map was fetched on Oct 5 (15:13 / 22:14 UTC), so most coins
    reach only 1-22 h after graduating: the minutes after its fetch come from `top_up` (download_o24, the same
    pump.fun endpoint and request a week later)."""
    buys, drop = o24_buys()
    out = []
    for b in buys:
        f = MARKET_MAP / f"{b['mint']}.json"
        if not f.exists():
            drop["no market_map file"] += 1
            continue
        d = json.loads(f.read_text())
        if d.get("g") != b["g"]:
            drop["graduation time differs"] += 1
            continue
        fetched = d["fetched"]
        mins = [(t, p) for t, p in d["candles"] if t + 60.0 <= fetched]     # complete minutes at its fetch
        if fetched < b["g"] + DAY:
            tf = top_up / f"{b['mint']}.json"
            if not tf.exists():
                drop["market_map short of 24 h, no top-up file"] += 1
                continue
            u = json.loads(tf.read_text())
            if u["fetched"] < b["g"] + DAY:
                drop["top-up short of 24 h"] += 1
                continue
            mins += [(t, p) for t, p in u["candles"] if t + 60.0 > fetched]
            b["top_up_from_h"] = (fetched - b["g"]) / 3600
        out.append({**b, "sym": d.get("symbol"), "minute_candles": mins})
    up = [t["top_up_from_h"] for t in out if "top_up_from_h" in t]
    print(f"O24: {len(out)} trades of {len(buys)} Oct 4-5 rule buys; left out: {dict(drop)}; {len(up)} topped up "
          f"after market_map's fetch (it reached {min(up or [0]):.1f}-{max(up or [0]):.1f} h after graduation, "
          f"median {st.median(up or [0]):.1f} h)")
    return halve(out)


def top_up_check(top_up: Path = TOP_UP) -> None:
    """market_map's complete minutes against the top-up's same minutes (same endpoint, a week apart)."""
    n = same = 0
    worst = 0.0
    for tf in top_up.glob("*.json"):
        u = json.loads(tf.read_text())
        f = MARKET_MAP / tf.name
        if not f.exists():
            continue
        d = json.loads(f.read_text())
        a = {t: p for t, p in d["candles"] if t + 60.0 <= d["fetched"]}
        for t, p in u["candles"]:
            if t in a:
                n += 1
                x = abs(p / a[t] - 1)
                same += x <= 1e-6
                worst = max(worst, x)
    print(f"   top-up vs market_map on the minutes both have: {n} minutes, identical {same} ({same / max(n, 1):.1%}), "
          f"largest difference {worst:.2%}")


DEFAULT_ENTRY_FRAC = 0.89   # the bot's average fill (memebot.portfolio.capacity.BUY_FRAC) for shadow coins without one


def s24(folder: Path = RUNNER, recorded_only: bool = False) -> list[dict]:
    """S24 (stub until data/runner/ is complete): one JSON per graduate {mint, symbol, g, entry_frac (entry / the
    graduation price), fill_t (may be null), sec_candles [[t, low, close]...] around graduation, min_candles
    [[t, price]...] for 24 h, fetched (optional)}. entry = entry_frac x GRAD_PRICE_SOL (the nominal graduation price,
    the bot's level). With no fill_t the buy is taken as made within 2 h of graduation (the hybrid applies)."""
    out, drop = [], Counter()
    for f in sorted(folder.glob("*.json")):
        d = json.loads(f.read_text())
        if not d.get("g") or (recorded_only and not d.get("entry_frac")):
            drop["no graduation time or entry"] += 1
            continue
        if not d.get("entry_frac"):
            drop["(kept) entry taken as 0.89x the graduation price"] += 1
            d["entry_frac"] = DEFAULT_ENTRY_FRAC
        if not d.get("sec_candles"):
            drop["no 1-second prices"] += 1
            continue
        if not d.get("min_candles"):
            drop["no 1-minute prices"] += 1
            continue
        if d.get("fetched") and d["fetched"] < d["g"] + DAY:
            drop["1-minute prices short of 24 h"] += 1
            continue
        out.append({"mint": d["mint"], "sym": d.get("symbol"), "entry": d["entry_frac"] * GRAD_PRICE_SOL,
                    "fill_t": d["fill_t"] if d.get("fill_t") is not None else d["g"], "g": d["g"],
                    "path1s": sl.Path1s([(r[0], r[1], r[2]) for r in d["sec_candles"]]),
                    "minute_candles": [(r[0], r[1]) for r in d["min_candles"]]})
    print(f"S24: {len(out)} graduates from {folder}; left out: {dict(drop)}")
    return halve(out)


async def download_o24(top_up: Path, rate: float) -> None:
    """1-minute candles from g-120 s to g+24 h for the O24 coins whose market_map file stops short of 24 h, with
    market_map_study's request (pages backwards from beforeTs)."""
    from memebot.data.pumpfun import PumpSwapApi
    top_up.mkdir(parents=True, exist_ok=True)
    buys, _ = o24_buys()
    todo = []
    for b in buys:
        f = MARKET_MAP / f"{b['mint']}.json"
        if f.exists() and json.loads(f.read_text())["fetched"] < b["g"] + DAY and not (top_up / f.name).exists():
            todo.append(b)
    print(f"{len(todo)} coins to fetch", flush=True)
    api = PumpSwapApi(rate_per_s=rate)
    api.max_retry_wait_s, api.max_retries = 90.0, 8
    try:
        for i, b in enumerate(todo, 1):
            g, now = b["g"], time.time()
            if now < g + DAY:
                continue
            try:
                seen, before = {}, int(g + DAY)
                for _ in range(4):
                    page = await api.get(f"/v2/coins/{b['mint']}/candles", params={
                        "interval": "1m", "currency": "SOL", "limit": 1000, "createdTs": int((g - 120) * 1000),
                        "beforeTs": before})
                    page = [[int(x["timestamp"]) / 1000, float(x["close"])] for x in page or []]
                    seen.update((t, [t, p]) for t, p in page)
                    if len(page) < 1000 or min(t for t, _ in page) <= g - 120:
                        break
                    before = int(min(t for t, _ in page))
            except Exception as exc:          # retried on the next run
                print(f"{b['mint'][:8]}: {exc}", flush=True)
                continue
            (top_up / f"{b['mint']}.json").write_text(json.dumps({"mint": b["mint"], "g": g, "fetched": now,
                                                                  "candles": sorted(seen.values())}))
            if i % 25 == 0:
                print(f"{i}/{len(todo)}", flush=True)
    finally:
        await api.close()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--set", choices=("O24", "S24"), default="O24")
    ap.add_argument("--top-up", type=Path, default=TOP_UP, help="O24's 1-minute prices after market_map's fetch")
    ap.add_argument("--download-o24", action="store_true", help="fetch the O24 top-up first")
    ap.add_argument("--rate", type=float, default=0.2)
    args = ap.parse_args()
    if args.download_o24:
        asyncio.run(download_o24(args.top_up, args.rate))
    if args.set == "O24":
        trades = o24(args.top_up)
        top_up_check(args.top_up)
        table("O24  Oct 4-5 graduates the rule buys, 24 h after graduation", trades, "O24")
    else:
        table("S24  shadow book and live-watch graduates, 24 h after graduation", s24(), "S24")
        table("S24, only the coins with a recorded fill (a check on the 0.89x entry)", s24(recorded_only=True), "S24")


if __name__ == "__main__":
    main()
