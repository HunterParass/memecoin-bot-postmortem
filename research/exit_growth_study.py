"""Which exit grows the bankroll fastest? Exits judged by growth (mean log), not by the mean gain a trade (Oct 11).

QUESTION
Every exit study so far ranked the exits after graduation (g) by the MEAN gain a trade. But research/
pause_rule_study.py and research/bankroll_floor_study.py showed that at ~+0.8% a trade the bankroll's GROWTH depends
on how much the trades swing: 5% of the bankroll a trade shrinks it in most two-month runs, 1-2% grows it. An exit
that swings less (sells part early, part late) could grow the bankroll faster even if its average trade is a little
lower. So: judged by growth, which exit is best? Growth here means the mean of log(1 + f x trade return), "log
growth" for short: the rate at which a bankroll that stakes a share f of itself on every trade compounds. It
punishes big swings, which the plain mean ignores.

PRE-REGISTERED DESIGN (written before any result below was computed)
Candidates (9). "x" is the close over the nominal graduation price GRAD_PRICE_SOL; every sale fills at the close 2 s
after its decision second (the bot's rule: a decision at the close of g+30 fills at the close of g+32).
  1  300 s sale      everything at g+300 (fill g+302)
  2  hybrid 30/1.1   today's exit (Ideas #265): at the close of g+30, under 1.1x sell everything (fill g+32), else
                     hold all to the 300 s sale
  3  hybrid 15/1.1   the same judged at g+15 (fill g+17): boost.py's HYBRID_EARLY_S line; history said ~+2 points
  4  hybrid 30/1.0   bar 1.0x;     hybrid 30/1.2   bar 1.2x
  5  split 2         half at g+30 (fill g+32), half at g+300 (fill g+302), every coin
     split 3         a third each at g+30 / g+150 / g+300 (fills g+32 / g+152 / g+302), every coin
  6  half-hybrid     today's hybrid but a coin under 1.1x at g+30 sells only HALF then, the rest at g+300. Reason:
                     the hybrid's losses against the 300 s sale come from the few coins it sells that triple after
                     g+30 (research/adaptive_exit_study.py: Oct 9's -65 points were 3 of 7 coins at 2.4-3.8x).
                     Per coin it is exactly the average of exits 1 and 2, so it is the swing-cutting middle of the
                     two exits the bot has used. Log growth is concave, so an average can beat both.
     all at g+30     everything at g+30 (fill g+32). Reason: the lowest-swing exit we have (it sells before most of
                     the slide and before the jackpots). It marks the far end of the trade-off. If growth rewarded
                     cutting swings at any price, this would win.
Coins.
  B (primary): the coins our rule actually buys. October: research/skip_oct_study.bought() (the bot's full rule,
    research/longwin_study.py V4; cliff / cliff_oct6 / cliff_oct7, Oct 4-6), the 2 coins sold by the 120-min time
    stop left out; entry = the close at the replay's fill second. Plus the live watches' graduates (data/nongrad,
    research/stop_loss_study.watches(): the bot's scan buys Oct 6-8, entry = the replay's fill). One row per mint,
    ordered by g.
  A (second opinion): research/adaptive_exit_study.py's loader (~1,094 SOL-paired graduations with the buyback,
    60 s+ on the curve; data/cliff*, flow_fresh, postgrad_fresh study files; Oct 4-10). Not all of them are coins our
    rule would buy, so A's entry is a stand-in, 0.89x GRAD_PRICE_SOL (the bot's typical fill). Its absolute growth is
    therefore not the bot's; read A for the DIFFERENCES between exits.
  Never-graduates: the live watches' 9 (sold by the 120-min time stop, -67% on average), the same for every exit.
Costs. 3% of the stake a round trip (curve fee, PumpSwap fee, drift; research/bankroll_floor_study.py). Splitting a
  sale doesn't change it (the fees are a share of what is sold). Fixed network fees at a 0.05 SOL stake
  (risk.min_position_sol, what the paper bot trades): a round trip 0.000215 SOL = 0.43% of the stake; every EXTRA
  sale (split 2 and the half-hybrid when it splits: +1; split 3: +2) adds 0.000105 SOL = 0.21%. As a check, the same
  at a 0.1 SOL stake (fees halved).
Walk-forward. Each population is cut by graduation time: TRAIN = the earliest third, TEST = the later two thirds.
  The only thing tuned is the choice of exit: on TRAIN, the candidate with the best log growth at each f (85%
  graduating) is "the pick". Every candidate is reported on TEST, not just the pick.
Measures (TEST, every candidate):
  (a) mean points a trade against the 300 s sale (graduates, after the extra-sale fees); the graduates' median and
      standard deviation (the spread of a trade).
  (b) log growth G(f, s) = s x mean over graduates of log(1 + f x (r - cost)) + (1 - s) x mean over the 9
      never-graduates of log(1 + f x (r - cost)), at f = 1 / 2 / 5% of the bankroll and s = 82 / 85 / 88% of buys
      graduating. Shown as % a day: 70 trades x G x 100 (the bankroll's typical growth per day of 70 trades). The
      never-graduates are the same under every exit, so the ORDER of the exits by G cannot depend on s.
  (c) the 8-week simulation, pause_rule_study style: 2,000 runs of 56 days of 70 trades, one at a time, f of the
      bankroll each; the bot's daily loss limit (8%) and weekly rule (3 limit days within 7 days -> 3 days paused);
      independent days; a trade graduates with chance s (a TEST graduate drawn at random), else one of the 9
      never-graduates. Common random numbers: in each run every exit sees the same coins in the same order. Median
      and worst 10% (10th percentile) of the ending bankroll as a multiple of the start; share ending below the start.
Noise. Per coin, the paired difference against today's hybrid (exit 2) on TEST, in mean points and in G at f = 1 /
  2 / 5% (85%); a 90% interval from 5,000 bootstrap draws of the TEST coins (seed 1); and the difference by TEST day
  (UTC date; a day with under 20 coins merged into its neighbour, adaptive_exit_study.merged_days).
Verdict rule. An exit "beats today's hybrid beyond noise" only if, on B's TEST, its 90% interval of the difference in
  G at 2% is above 0 AND A's TEST difference at 2% is also above 0. The answer is about the walk-forward pick first,
  then any other candidate that meets the rule.

  python research/exit_growth_study.py        # local data only, no download; ~1 min

RESULTS (Oct 11; the design above was not changed after the first run. Four "added after the run" lines in the
checks only explain or calibrate: the swing cost, the two big spikes on A, the 1.1-1.2x band, the calibration.)
Coins. B: 315 graduates our rule bought (cliff 157, cliff_oct6 75, cliff_oct7 38, live watches 45), Oct 4 16:47 -
  Oct 8 13:40; TRAIN 105 (to Oct 5 06:11), TEST 210. A: 1,094 graduations, Oct 4 16:43 - Oct 10 20:01; TRAIN 364 (to
  Oct 5 16:08), TEST 730. Never-graduates: 9, -67.4% before costs.
The walk-forward pick (best log growth on TRAIN, 85%): on B the hybrid judged at g+15, at all three sizes; on A
  today's hybrid, at all three.
TEST, population B (our coins). A graduate's trade after costs: mean %, against the 300 s sale (points), spread
  (standard deviation, points); log growth at 1 / 2 / 5% of the bankroll, 85% graduating, % a day; the 8-week
  simulation at 85%: median / worst 10% of the ending bankroll (x the start) at 1 / 2 / 5%.
     exit              mean  vs300   sd   G 1% /  2% /  5%         8 weeks 1%    2%            5%
     300 s sale        +5.9   0.0    72   -4.11 / -8.58 / -24.09   0.20 / 0.14   0.17 / 0.11   0.11 / 0.06
     hybrid 30/1.1    +12.6  +6.7    58   -0.05 / -0.37 /  -2.84   0.96 / 0.60   0.84 / 0.41   0.61 / 0.20  today
     hybrid 15/1.1    +13.2  +7.3    50   +0.30 / +0.38 /  -0.63   1.17 / 0.76   1.12 / 0.55   0.81 / 0.27  pick
     hybrid 30/1.0     +8.7  +2.8    62   -2.40 / -5.08 / -14.79   0.30 / 0.21   0.26 / 0.16   0.16 / 0.08
     hybrid 30/1.2    +14.8  +8.9    57   +1.27 / +2.28 /  +3.84   1.99 / 1.26   2.49 / 1.08   1.97 / 0.45
     split 2           +9.3  +3.4    45   -2.02 / -4.21 / -11.89   0.34 / 0.23   0.26 / 0.17   0.18 / 0.10
     split 3           +7.7  +1.8    43   -2.92 / -6.01 / -16.34   0.22 / 0.16   0.18 / 0.12   0.12 / 0.08
     half-hybrid       +9.1  +3.2    62   -2.15 / -4.58 / -13.55   0.34 / 0.22   0.28 / 0.17   0.18 / 0.09
     all at g+30      +13.0  +7.1    30   +0.26 / +0.40 /  +0.05   1.16 / 0.83   1.20 / 0.64   0.95 / 0.36
  At 82% every exit shrinks the bankroll (best: 1.2x 0.74 / 0.47 at 1%; today's 0.39 / 0.25). At 88%, 1% / 2%:
  today's 2.57 / 1.58, 3.83 / 1.51; g+15 3.13 / 2.02, 6.35 / 2.57; 1.2x 5.52 / 3.40, 17.75 / 6.58; the splits 0.37-0.83.
Paired difference against today's hybrid on TEST, 90% interval (coins resampled): mean points | log growth at 2%,
  %/day. B: 300 s -6.7 [-11.3, -1.9] | -8.2 [-13.6, -2.2]; g+15 +0.6 [-4.0, +4.4] | +0.75 [-4.35, +5.22]; 1.0x -3.9
  [-6.4, -1.6] | -4.7; 1.2x +2.2 [+0.4, +4.2] | +2.65 [+0.43, +5.00]; split 2 -3.4 [-7.2, +0.2] | -3.8 [-8.2, +0.6];
  split 3 -4.9 [-9.0, -0.9] | -5.6; half-hybrid -3.5 [-5.9, -1.1] | -4.2; all at g+30 +0.4 [-5.7, +6.0] | +0.8 [-6.2,
  +7.4]. By TEST day (Oct 5 / Oct 6 / Oct 7-8: 121 / 61 / 28 coins), log growth at 2%: g+15 +3.9 / -5.4 / +0.7; 1.2x
  +3.5 / +2.0 / +0.1; split 2 -4.1 / -3.4 / -3.7; all at g+30 +2.4 / +1.0 / -6.9.
  A (second opinion): 300 s -3.6 [-6.6, -0.3] | -4.6; g+15 +0.8 [-1.8, +3.3] | +1.0 [-2.1, +4.0]; 1.0x -0.1 | -0.2;
  1.2x +0.0 [-1.5, +1.5] | +0.08 [-1.70, +1.87]; split 2 +0.4 [-2.9, +4.1] | +0.3; split 3 -0.9 | -1.1; half-hybrid
  -1.9 [-3.4, -0.3] | -2.4; all at g+30 +4.8 [-0.9, +11.3] | +5.1 [-0.8, +11.6]. Two coins our rule did not buy, at
  25x and 16x the graduation price at g+32, carry most of that: without them all at g+30 +0.9 | +1.4, split 2 -1.6.
  By A's TEST day (Oct 5 / 6 / 7-8 / 9-10): all at g+30 +7.2 / +9.6 / -3.7 / +15.6; split 2 +0.8 / +2.0 / -3.9 / +7.5.
Growth against the mean. On both populations the order by log growth is the order by the mean at 1%. At 2-5%
  the only change is one swap of two neighbours. Why: the swing that hurts growth most is the never-graduates' -70%,
  and no exit changes it. The graduates' own swing costs today's hybrid 0.10 / 0.41 / 2.47 %/day at 1 / 2 / 5% (B
  TEST).
  The splits' smaller swing (sd 45 against 58) is worth only +0.07 / +0.14 / +0.33 points of mean gain a trade, while
  they give up 3.4-4.9 points of it. All at g+30 cuts the swing most (sd 30; worth +0.12 / +0.24 / +0.57 points). On A
  the splits don't cut the swing at all (sd 96 against 82: half of every coin stays in to g+300).
The 1.2x bar's lead comes from the 27 B TEST coins that were 1.1-1.2x at g+30 (+2.2 points a trade). The same band
  lost on B's TRAIN (15 coins, -2.8) and A's TRAIN (-0.8), and is +0.0 on A's TEST.
Checks. Fees at a 0.1 SOL stake move no difference by more than 0.25 %/day (split 3, two extra sales). All coins
  (TRAIN + TEST), log growth at 2% against today's: B g+15 +1.07, 1.2x +0.66, all at g+30 -1.97, split 2 -3.63; A
  g+15 +0.16, 1.2x -0.23, all at g+30 +1.84, split 2 -1.35.
  Calibration: on pause_rule_study's own pool this simulation gives 1.23 / 0.73, 1.13 /
  0.49, 0.74 / 0.22 (pause_rule_study printed 1.21 / 0.71, 1.11 / 0.51, 0.76 / 0.24). Every 8-week number above is
  lower than pause_rule_study's, for three reasons: the TEST two thirds miss Oct 4's jackpots (B's TEST trade at 85%
  is ~+0.1% after costs, not +0.8%); the 0.43% fixed fees; and the 2 s fill on the held coins (pause_rule_study sells
  them at g+300 exactly: 0.2 points a trade more, which alone moves its 1% median from 1.12 to 1.21). That shows how
  touchy the 8-week median is. 0.2 points of mean a trade is ~8% of the ending bankroll at 1%, so the simulation's
  gaps between exits are exactly as uncertain as the mean-point intervals above.

ANSWER
Judged by growth, the exits rank the same as by the mean gain. At 1-5% of the bankroll a trade, the swing that hurts
growth is the never-graduates' loss, which no exit changes. The split exits' smaller swing is worth only 0.1-0.3
points a trade, against the 3-5 points of gain they give up on our coins. So no split beats today's hybrid, on
either population. Nothing beats today's hybrid convincingly:
- The walk-forward pick (judging at g+15) is +0.75 %/day at 2%, with a 90% interval of -4.4 to +5.2. That is noise:
  about +1 point a trade on both populations, in line with history's "~2 points, within noise".
- The 1.2x bar passes the pre-registered rule as written (B TEST +2.65 [+0.43, +5.00], A TEST +0.08). But it lost
  on both earlier thirds, ties on the 1,094 graduations (-0.23 overall) and rests on ~27 coins. With 8 exits
  compared, a pass like this comes by luck roughly one time in five.
Keep today's hybrid. If anything is worth measuring live, it is the 1.2x bar next to the g+15 look the report
already shows.
Caveats: B's TEST is 210 coins over ~3 days and A's misses Oct 8 01:00 - Oct 9 22:45; the coin bootstrap ignores
day clustering (only 3-4 TEST days). The 9 never-graduates set every absolute level (but not the ranking). A's entry
is a stand-in and A holds coins our rule would not buy. The splits' smaller sales would cost slightly less in price
impact (not modelled; a few tenths of a point at most). The simulation assumes independent days and one position
at a time.
"""

from __future__ import annotations

import bisect
import json
import random
import statistics as st
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "research"))
import adaptive_exit_study as ae  # noqa: E402
import bankroll_floor_study as bf  # noqa: E402
import pause_rule_study  # noqa: E402
import stop_loss_study as sl  # noqa: E402
from skip_oct_study import bought  # noqa: E402
from memebot.strategy.boost import GRAD_PRICE_SOL, HYBRID_AT_S, HYBRID_EARLY_S, HYBRID_HOLD_X  # noqa: E402

DELAY = 2                       # a sale fills at the close 2 s after its decision second
SALE_S, MID_S = 300, 150
ENTRY_A = 0.89                  # population A's stand-in entry, x GRAD_PRICE_SOL
SECONDS = (15, 15 + DELAY, 30, 30 + DELAY, MID_S + DELAY, SALE_S + DELAY)
PROP = 0.03                     # proportional round trip
STAKE, STAKE_CHECK = 0.05, 0.10  # SOL a trade the fixed fees are spread over
_FC = bf.fixed_costs()
RT_FIXED, SALE_FIXED = sum(_FC.values()), _FC["sale"]
FRACS = (0.01, 0.02, 0.05)
SHARES = (0.82, 0.85, 0.88)
S_MAIN, F_MAIN = 0.85, 0.02
TRADES, DAYS, RUNS = 70, 56, 2000
LIMIT = bf.RISK.daily_loss_limit_pct / 100
WEEKLY, WINDOW, PAUSE = bf.RISK.weekly_limit_hits, bf.RISK.weekly_window_days, bf.RISK.weekly_pause_days
BOOT, SEED = 5000, 1
GP = GRAD_PRICE_SOL


# ---------------------------------------------------------------- the exits

def hybrid(at_s: float, bar: float):
    def f(p: dict, e: float) -> tuple[float, int]:
        if p[at_s] >= bar * GP:
            return p[SALE_S + DELAY] / e - 1, 0
        return p[at_s + DELAY] / e - 1, 0
    return f


def split2(p, e):
    return (p[30 + DELAY] + p[SALE_S + DELAY]) / 2 / e - 1, 1


def split3(p, e):
    return (p[30 + DELAY] + p[MID_S + DELAY] + p[SALE_S + DELAY]) / 3 / e - 1, 2


def half_hybrid(p, e):
    if p[HYBRID_AT_S] >= HYBRID_HOLD_X * GP:
        return p[SALE_S + DELAY] / e - 1, 0
    return split2(p, e)


EXITS = [
    ("300 s sale", lambda p, e: (p[SALE_S + DELAY] / e - 1, 0)),
    ("hybrid 30/1.1 (today)", hybrid(HYBRID_AT_S, HYBRID_HOLD_X)),
    ("hybrid 15/1.1", hybrid(HYBRID_EARLY_S, HYBRID_HOLD_X)),
    ("hybrid 30/1.0", hybrid(HYBRID_AT_S, 1.0)),
    ("hybrid 30/1.2", hybrid(HYBRID_AT_S, 1.2)),
    ("split 2 (30/300)", split2),
    ("split 3 (30/150/300)", split3),
    ("half-hybrid", half_hybrid),
    ("all at g+30", lambda p, e: (p[30 + DELAY] / e - 1, 0)),
]
NAMES = [n for n, _ in EXITS]
TODAY = 1


def cost(extra: np.ndarray, stake: float = STAKE) -> np.ndarray:
    return PROP + (RT_FIXED + extra * SALE_FIXED) / stake


# ---------------------------------------------------------------- the coins

def prices(at, g: float) -> dict | None:
    p = {s: at(g + s) for s in SECONDS}
    return p if all(p.values()) else None


def watch_trades() -> tuple[list[dict], list[float]]:
    """The live watches' buys (research/stop_loss_study.watches(), kept with their mints): graduates with their
    price paths, and the never-graduates' returns at the 120-min time stop."""
    rows = [json.loads(x) for x in open(ROOT / "data/nongrad/replay.jsonl")]
    first: dict[str, dict] = {}
    for r in sorted((r for r in rows if r.get("t85") and r.get("why") == "bought" and r.get("source") == "scan"
                     and not r.get("pending")), key=lambda r: r["t85"]):
        first.setdefault(r["mint"], r)
    grads, nongrads = [], []
    for r in first.values():
        f = ROOT / r["watch"] / "coins" / f"{r['mint']}.json"
        if not f.exists():
            continue
        d = json.loads(f.read_text())
        path = sl.Path1s([(c[0], c[1], c[2]) for c in d.get("candles") or []])
        g = d.get("g")
        _, p_exit, grad = sl.exit_of(path, g, r["fill_ts"])
        if p_exit is None:
            continue
        if not grad:
            nongrads.append(p_exit / r["fill"] - 1)
            continue
        p = prices(path.at, g)
        if p:
            grads.append({"mint": r["mint"], "set": "watch", "g": g, "entry": r["fill"], "p": p})
    return grads, nongrads


def population_b() -> tuple[list[dict], list[float]]:
    out, seen = [], set()
    for c, r in bought():
        if r.get("time_stop"):
            continue
        e, p = c.at(r["fill_t"]), prices(c.at, c.g)
        if e and p:
            out.append({"mint": c.mint, "set": c.set, "g": c.g, "entry": e, "p": p})
            seen.add(c.mint)
    wg, nongrads = watch_trades()
    out += [w for w in wg if w["mint"] not in seen]
    return finish(out), nongrads


def population_a() -> list[dict]:
    """research/adaptive_exit_study.load_all's coins and filters, keeping the prices this study needs."""
    out, seen = [], set()
    for folder in ae.SETS:
        for f in sorted((ROOT / folder).glob("*.json")):
            try:
                d = json.loads(f.read_text())
            except ValueError:
                continue
            g = d.get("g")
            if d.get("skipped") or d.get("study") is False or not g or not d.get("candles"):
                continue
            if (d.get("quote_mint") or ae.SOL_MINT) != ae.SOL_MINT or d.get("boost_mode") == "NONE":
                continue
            if g - d["created_ms"] / 1000 < ae.CLIMB_S or d["mint"] in seen:
                continue
            cs = sorted({c[0]: c for c in d["candles"]}.values())
            if cs[-1][0] < g + SALE_S:
                continue
            p = prices(ae.price_fn(cs), g)
            if p is None:
                continue
            seen.add(d["mint"])
            out.append({"mint": d["mint"], "set": Path(folder).name, "g": g, "entry": ENTRY_A * GP, "p": p})
    return finish(out)


def finish(coins: list[dict]) -> list[dict]:
    coins.sort(key=lambda c: c["g"])
    seg = 0
    for i, c in enumerate(coins):
        if i and c["g"] - coins[i - 1]["g"] >= ae.GAP_S:
            seg += 1
        c["seg"] = seg
    return coins


def returns(coins: list[dict], stake: float = STAKE) -> np.ndarray:
    """Net return a trade, [exit, coin], after the proportional cost and the fixed fees (extra sales included)."""
    R = np.zeros((len(EXITS), len(coins)))
    for k, (_, fn) in enumerate(EXITS):
        for i, c in enumerate(coins):
            r, extra = fn(c["p"], c["entry"])
            R[k, i] = r - cost(np.float64(extra), stake)
    return R


# ---------------------------------------------------------------- growth

def growth(R: np.ndarray, ng: np.ndarray, f: float, s: float) -> np.ndarray:
    """Mean log growth a trade, one value per exit."""
    return s * np.log1p(f * R).mean(axis=1) + (1 - s) * np.log1p(f * ng).mean()


def per_day(g_trade: np.ndarray) -> np.ndarray:
    return g_trade * TRADES * 100


def draws(n_grads: int, n_nongrads: int):
    rng = np.random.default_rng(SEED)
    u = rng.random((RUNS, DAYS, TRADES), dtype=np.float32)
    ig = rng.integers(0, n_grads, (RUNS, DAYS, TRADES))
    ing = rng.integers(0, n_nongrads, (RUNS, DAYS, TRADES))
    return u, ig, ing


def simulate(dr, g: np.ndarray, n: np.ndarray, s: float, f: float) -> dict:
    """pause_rule_study's run(), vectorised over runs: the bot's 8% daily limit and its weekly rule."""
    u, ig, ing = dr
    eq = np.ones(RUNS)
    paused_until = np.full(RUNS, -1)
    hits = np.zeros((RUNS, DAYS), dtype=bool)
    for d in range(DAYS):
        r = np.where(u[:, d] < s, g[ig[:, d]], n[ing[:, d]])
        open_ = d > paused_until
        start = eq.copy()
        for t in range(TRADES):
            eq = np.where(open_, eq * (1 + f * r[:, t]), eq)
            hit = open_ & (eq <= start * (1 - LIMIT))
            if hit.any():
                open_ = open_ & ~hit
                hits[hit, d] = True
                fire = hit & (hits[:, max(0, d - WINDOW + 1): d + 1].sum(1) >= WEEKLY)
                paused_until = np.where(fire, d + PAUSE, paused_until)
                hits[fire] = False
    end = np.sort(eq)
    return {"median": float(np.median(end)), "p10": float(end[RUNS // 10]), "below": float((end < 1).mean())}


# ---------------------------------------------------------------- noise

def boot_diff(D: np.ndarray, rng: np.random.Generator) -> tuple[float, float]:
    """90% interval of the mean of per-coin differences D, coins resampled."""
    idx = rng.integers(0, len(D), (BOOT, len(D)))
    m = np.sort(D[idx].mean(axis=1))
    return float(m[int(0.05 * BOOT)]), float(m[int(0.95 * BOOT) - 1])


def day_groups(coins: list[dict]) -> list[list[int]]:
    return ae.merged_days(coins)


# ---------------------------------------------------------------- report

def hhmm(t: float) -> str:
    return time.strftime("%m-%d %H:%M", time.gmtime(t))


def table_growth(title: str, R: np.ndarray, ng: np.ndarray, base_mean: bool = True) -> None:
    print(f"\n   {title}")
    print(f"   {'exit':<22} {'mean pts':>8} {'vs 300s':>7} {'median':>7} {'sd':>6}  "
          + "  ".join(f"G {f:.0%} @82/85/88 (%/day)" for f in FRACS))
    for k, name in enumerate(NAMES):
        r = R[k]
        cells = []
        for f in FRACS:
            cells.append(" / ".join(f"{per_day(growth(R[k:k + 1], ng, f, s))[0]:+5.2f}" for s in SHARES))
        print(f"   {name:<22} {r.mean() * 100:+8.1f} {(r - R[0]).mean() * 100:+7.1f} {np.median(r) * 100:+7.1f} "
              f"{r.std() * 100:6.0f}  " + "  ".join(f"{c:<24}" for c in cells))


def walk_forward(label: str, coins: list[dict], R: np.ndarray, ng: np.ndarray) -> dict:
    n = len(coins)
    cut = n // 3
    tr, te = slice(0, cut), slice(cut, n)
    print(f"\n== {label}: {n} graduates, {hhmm(coins[0]['g'])} .. {hhmm(coins[-1]['g'])}; TRAIN {cut} "
          f"(to {hhmm(coins[cut - 1]['g'])}), TEST {n - cut} (from {hhmm(coins[cut]['g'])})")
    table_growth("TRAIN (for the pick only)", R[:, tr], ng)
    picks = {}
    for f in FRACS:
        gtr = growth(R[:, tr], ng, f, S_MAIN)
        picks[f] = int(np.argmax(gtr))
    print("   the pick on TRAIN (best G at 85%): " + ", ".join(f"{f:.0%} {NAMES[picks[f]]}" for f in FRACS))
    table_growth("TEST (every candidate)", R[:, te], ng)
    Rte = R[:, te]
    rng = np.random.default_rng(SEED)
    print(f"\n   TEST, paired difference against today's hybrid, 90% interval (coins resampled {BOOT}x): mean "
          f"points; G at 1 / 2 / 5% of the bankroll, 85% graduating (%/day)")
    out = {}
    for k, name in enumerate(NAMES):
        dm = (Rte[k] - Rte[TODAY]) * 100
        lo, hi = boot_diff(dm, rng)
        cells = [f"{name:<22} pts {dm.mean():+5.1f} [{lo:+5.1f}, {hi:+5.1f}]"]
        for f in FRACS:
            dg = S_MAIN * (np.log1p(f * Rte[k]) - np.log1p(f * Rte[TODAY])) * TRADES * 100
            glo, ghi = boot_diff(dg, rng)
            cells.append(f"{f:.0%} {dg.mean():+5.2f} [{glo:+5.2f}, {ghi:+5.2f}]")
            out[(k, f)] = (dg.mean(), glo, ghi)
        tag = " <- pick" if k in picks.values() else ""
        print("   " + "  ".join(cells) + tag)
    te_coins = coins[cut:]
    groups = day_groups(te_coins)
    print(f"   by TEST day (merged to 20+ coins): G difference at 2% vs today's hybrid, %/day [mean points]")
    print(f"   {'exit':<22} " + " ".join(f"{ae.label(te_coins, gr) + f' ({len(gr)})':>18}" for gr in groups))
    for k, name in enumerate(NAMES):
        row = []
        for gr in groups:
            idx = np.array(gr)
            dg = S_MAIN * (np.log1p(F_MAIN * Rte[k, idx]) - np.log1p(F_MAIN * Rte[TODAY, idx])).mean() * TRADES * 100
            dm = (Rte[k, idx] - Rte[TODAY, idx]).mean() * 100
            row.append(f"{dg:+6.2f} [{dm:+5.1f}]")
        print(f"   {name:<22} " + " ".join(f"{c:>18}" for c in row))
    return {"picks": picks, "diff": out, "cut": cut}


def main() -> None:
    t0 = time.time()
    B, nongrads = population_b()
    A = population_a()
    ng = np.array(nongrads) - cost(np.float64(0))
    print(f"never-graduates (live watches): {len(nongrads)}, mean {st.mean(nongrads):+.1%} before costs")
    print(f"costs: {PROP:.0%} + fixed {RT_FIXED:.6f} SOL a round trip ({RT_FIXED / STAKE:.2%} of a {STAKE} SOL stake), "
          f"+{SALE_FIXED:.6f} SOL ({SALE_FIXED / STAKE:.2%}) an extra sale")
    print(f"population B: {len(B)} graduates the rule buys ("
          + ", ".join(f"{s} {sum(c['set'] == s for c in B)}" for s in sorted({c['set'] for c in B}))
          + f"); population A: {len(A)} graduations ("
          + ", ".join(f"{s} {sum(c['set'] == s for c in A)}" for s in sorted({c['set'] for c in A})) + ")")

    RB, RA = returns(B), returns(A)
    wb = walk_forward("population B, the coins our rule buys (real entries)", B, RB, ng)
    wa = walk_forward(f"population A, all buyback graduations (entry {ENTRY_A}x stand-in; read the differences)",
                      A, RA, ng)

    # the 8-week simulation on B's TEST graduates
    cut = wb["cut"]
    gte = RB[:, cut:]
    dr = draws(gte.shape[1], len(ng))
    print(f"\n== 8-week simulation on population B's TEST graduates ({gte.shape[1]}) and the 9 never-graduates: "
          f"{RUNS} runs x {DAYS} days x {TRADES} trades, the 8% daily limit + weekly rule. Ending bankroll x start: "
          f"median / worst 10% (share below start)")
    for s in SHARES:
        print(f"\n   -- {s:.0%} graduating")
        print(f"   {'exit':<22} " + " ".join(f"{f'{f:.0%} of the bankroll':>24}" for f in FRACS))
        for k, name in enumerate(NAMES):
            cells = []
            for f in FRACS:
                r = simulate(dr, gte[k], ng, s, f)
                cells.append(f"{r['median']:6.2f} / {r['p10']:5.2f} ({r['below']:4.0%})")
            print(f"   {name:<22} " + " ".join(f"{c:>24}" for c in cells), flush=True)

    # checks
    print(f"\n== checks (not used for the verdict)")
    R2 = returns(B, STAKE_CHECK)
    d = [S_MAIN * (np.log1p(F_MAIN * R2[k, cut:]) - np.log1p(F_MAIN * R2[TODAY, cut:])).mean() * TRADES * 100
         for k in range(len(NAMES))]
    print(f"   B TEST, fees at a {STAKE_CHECK} SOL stake: G difference at 2% vs today's hybrid (%/day): "
          + ", ".join(f"{n} {x:+.2f}" for n, x in zip(NAMES, d)))
    for lab, R in (("B", RB), ("A", RA)):
        d = [S_MAIN * (np.log1p(F_MAIN * R[k]) - np.log1p(F_MAIN * R[TODAY])).mean() * TRADES * 100
             for k in range(len(NAMES))]
        print(f"   {lab} all coins (TRAIN + TEST): G difference at 2% vs today's hybrid (%/day): "
              + ", ".join(f"{n} {x:+.2f}" for n, x in zip(NAMES, d)))
    for lab, R in (("B", RB[:, cut:]), ("A", RA[:, wa['cut']:])):
        for f in FRACS:
            order_g = list(np.argsort(-growth(R, ng, f, S_MAIN)))
            order_m = list(np.argsort(-R.mean(axis=1)))
            print(f"   {lab} TEST order at {f:.0%}: by G " + " > ".join(NAMES[k].split(' (')[0] for k in order_g[:4])
                  + " ...; by mean " + " > ".join(NAMES[k].split(' (')[0] for k in order_m[:4]) + " ...")

    # added after the first run, to explain and calibrate (nothing is chosen from these)
    print("\n   swing cost (added after the first run, explanation only): how much of the growth the graduates' swings "
          "eat, s x (f x mean - mean log(1 + f r)), %/day at 85%; in brackets what the smaller swing is worth "
          "against today's hybrid, in points of mean gain a trade")
    for lab, R in (("B", RB[:, cut:]), ("A", RA[:, wa['cut']:])):
        print(f"   {lab} TEST")
        for k, name in enumerate(NAMES):
            cells = []
            for f in FRACS:
                sc = S_MAIN * (f * R.mean(axis=1) - np.log1p(f * R).mean(axis=1)) * TRADES * 100
                worth = (sc[TODAY] - sc[k]) / (S_MAIN * f * TRADES)
                cells.append(f"{f:.0%} {sc[k]:5.2f} [{worth:+5.2f}]")
            print(f"     {name:<22} " + "  ".join(cells))
    te_a = A[wa["cut"]:]
    spikes = set(sorted(range(len(te_a)), key=lambda i: -te_a[i]["p"][30 + DELAY])[:2])
    keep = np.array([i not in spikes for i in range(len(te_a))])
    Ra = RA[:, wa["cut"]:]
    print("   A TEST without its two biggest spikes at g+32 (added after the run: "
          + ", ".join(f"{te_a[i]['mint'][:8]} {te_a[i]['p'][32] / GP:.1f}x" for i in sorted(spikes))
          + "; our rule bought neither): difference vs today's hybrid, mean points / G at 2% (%/day): "
          + ", ".join(f"{n} {((Ra[k] - Ra[TODAY])[keep]).mean() * 100:+.1f} / "
                      f"{(S_MAIN * (np.log1p(F_MAIN * Ra[k]) - np.log1p(F_MAIN * Ra[TODAY]))[keep]).mean() * 7000:+.2f}"
                      for k, n in enumerate(NAMES) if k != TODAY))
    band = {}
    for lab, coins in (("B", B), ("A", A)):
        c3 = len(coins) // 3
        for part, cs in (("TRAIN", coins[:c3]), ("TEST", coins[c3:])):
            d = [(c["p"][30 + DELAY] - c["p"][SALE_S + DELAY]) / c["entry"] * 100 for c in cs
                 if HYBRID_HOLD_X * GP <= c["p"][HYBRID_AT_S] < 1.2 * GP]
            band[(lab, part)] = f"{len(d)} coins, {sum(d) / len(cs):+.1f}"
    print("   the coins 1.1-1.2x at g+30 (the only ones where the 1.2x bar differs from today's; added after the run): "
          "their points a trade of the whole set, " + "; ".join(f"{k[0]} {k[1]} {v}" for k, v in band.items()))
    octo = np.array([c["set"] != "watch" for c in B])
    pr_g, pr_n = pause_rule_study.outcome_pools()
    for lab, gpool in (("pause_rule_study's own pool", np.array(pr_g) - PROP),
                       ("this study's fills (held coins at g+302, not g+300)", RB[TODAY, octo] + RT_FIXED / STAKE)):
        dr_cal = draws(len(gpool), len(pr_n))
        cells = []
        for f in FRACS:
            r = simulate(dr_cal, gpool, np.array(pr_n) - PROP, S_MAIN, f)
            cells.append(f"{f:.0%} {r['median']:.2f} / {r['p10']:.2f}")
        print(f"   calibration (added after the first run), the 270 October graduates under today's hybrid, 3% costs "
              f"only, 85%, {lab} (mean {(gpool.mean() + PROP) * 100:+.1f}% before costs): " + ", ".join(cells))
    print("   (pause_rule_study with the weekly rule: 1% 1.21 / 0.71, 2% 1.11 / 0.51, 5% 0.76 / 0.24)")
    print(f"\nrun time {time.time() - t0:.0f} s")


if __name__ == "__main__":
    main()
