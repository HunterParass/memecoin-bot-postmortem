"""The wipe-outs: BOOST graduates already under 0.3x the graduation price at our 300 s sale (Ideas #264, Oct 7)

Ideas #264 counted 8-12% of the BOOST rule's graduates under 0.3x the graduation price at our 300 s sale and read
them as dumps "at or right after graduation". This study takes them apart. Four questions: when and how they crash
and who sells; whether anything at our buy warns of them; whether a fast exit after graduation saves part of them,
and at what cost on the normal graduates; what the bot's emergency exits do today. Local data only, no downloads.

METHOD
- Wipe-out: under 0.3x the nominal graduation price P (GRAD_PRICE_SOL) at g+300. Graduates only, before costs.
- Candles: the corrected rule's 297 graduates of the four sets (holdout_check.rule_coins; data/cliff, cliff_oct6,
  cliff_oct7, cliff_oct7b; 1-s closes to g+340), plus all 736 climbed BOOST graduates for the crash timing.
- Tapes: the 55 complete trade tapes (data/wallets, data/agent; -120..+450 s) with the pool rebuilt trade by trade
  (research/margin_study.py, exact to ~0.01%). Roles: the agent; on the 23 coins with a full curve tape from creation
  (data/grouppump) the creator, launch crowd (creation slot + 2) and earlier holders, elsewhere 'held before g-120'
  (sold more than it bought in the tape, a lower bound); late curve buyers (first buy in the last 120 s of the
  curve); post-graduation buyers. The crash = the last trade at 0.8x+ P to the first under 0.3x.
- Warnings: (a) entry_edge_study's 20 features at the look and at the fill on the bot's full rule (longwin V4, 319
  graduates, 37 wipe-outs): cut at the training half's median, the side with more wipe-outs there is 'risky', scored
  on the other half (A = sets 1+2, B = sets 3+4, both ways); STRICT = same side both ways and z >= 1 on both test
  halves; plus one unit-weighted score of all 20 (signs from the training half); 1000 within-set shuffles of the
  wipe-outs as the chance baseline. (b) group_pump_study's 12 markers (71 coins, 9 wipe-outs): AUC per set, counted
  'consistent' if on the same side on all three sets; 1000 shuffles.
- Escape (candles): the bot reads the pool every 2 s from g+2 (two phases); a sale fills at the close 2-3 s after
  the read (1.5-2.5 s to land). 167 variants in 9 families: A check once at g+k (5-60 s) under x P (0.7-1.1); B price
  under x P (0.3-0.7); C fell y% since the last read (the 'first big sell' as 2 s reads see it); D fell y% in 10 s;
  E under x P on two reads running; F under x P and falling fast; G y% under the post-graduation high; H and I = B
  and A on #262's choppy coins only (1.5%+ under the 30-min high at the look). Each with windows to g+60 / g+120 /
  297 s. Walk-forward: the best mean gain on sets 1+2 tested on 3+4 and the reverse; PASS = both test halves gain.
  Chance: each coin's rule and 300 s results swapped at random, the whole walk-forward rerun 500 times. Fixed, not
  fitted: the bot's emergency rules at their defaults (X, Y) and the built hybrid exit (Z, #265).
- Escape (tapes, real fills): our 0.053 SOL buy's tokens sold into the rebuilt pool (impact and fee tier included),
  reads every 2 s at 4 phases, landing 1.5 / 2.0 / 2.5 s later, against today's sale on the first read at 300 s+.
  The tapes hold 20% wipe-outs (set 2 was a bad day), so results are also reweighted to the sets' 10.8%. Plus a
  hypothetical trade-stream rule (sell 0.4 s after the first pool sale of 2/3/5+ SOL) and perfect foresight.

RESULTS (Oct 7-8)
1. Anatomy: not at graduation, a stampede during the buyback, mostly a cascade.
   - 32 of 297 graduates (10.8%; 16/141, 8/71, 4/32, 4/53). They cost -8.9 points a trade (each -83% on average;
     the rest +29.2%). All 32 have boost_mode COMPLETED; on all 11 tape wipe-outs the agent made its usual 28-30
     buys, 17.58 SOL, first at ~2 s, last at ~339 s, buying through and after the crash. Not Mayhem (no buyback),
     not a different mode that slipped through.
   - When: first close under 0.5x P a median 88 s after graduation [IQR 64-147], under 0.3x at 138 s [77-205]; only
     1 of 32 is under 0.5x within 10 s and 4 within 30 s (on all 736 climbed graduates: 129 wipe-outs, under 0.5x at
     96 s, 18 within 30 s). They are weak from the start, though: median 0.98x P at g+2 vs 1.04x, 0.94x vs 1.04x at
     g+15, 0.93x vs 1.05x at g+30; on the tapes the pool's first 25-50 trades (to ~2-5 s) are 60% sells by SOL vs
     45% (AUC 0.81-0.82, in sample, 11 vs 44 coins). 17 of 32 first rose to 1.1x+ (5 to 1.5x+).
   - How: from the last 0.8x to the first 0.3x a median 24 s on candles [8-81] (1-2 s on 5 of 32, 3-10 s 5, 11-60 s
     14, over 60 s 8). On the tapes: 27 s, 121 sells from ~117 wallets (16-297); the biggest single sale is 12% of
     the log drop (max 22%), the 3 biggest 31%, the steepest slot 24%. One coin (email) fell in one burst: 16
     wallets in 2 slots (78% of the drop in one slot), a coordinated bundle. Never one giant sale.
   - Who: from graduation to 300 s everyone but the agent sold 61% of the curve's 793M tokens into the pool on the
     wipe-outs vs 5% on the others. The excess is the holders: wallets holding before g-120 (the farm and earlier
     buyers) +60% vs +23%, late curve buyers (the flippers who bought with us) +23% vs +7%; post-graduation buyers
     absorb about as usual (-22% vs -27%); the creator ~0, the launch crowd +0.2-0.4%. In the crash itself: earlier
     holders and late curve buyers ~60-75% of the SOL, post-graduation bounce buyers 10-42%; the top wallet 4-18%;
     44-88% of the tokens sold in it were already held at our fill. The agent's 0.6 SOL every 12 s can't absorb it.
2. Warning at the buy: yes, the 'choppy' family of #262, but it marks volatility, not a skip.
   - At the look: 5 of 20 features STRICT vs 1.0 by chance (as many or more 1.8% of shuffles): 60-s volatility,
     SOL traded in the last 60 s, the drawdown while waiting, the slip from the 30-min high, the 30-min high itself
     (one correlated family). One score of all 20: test AUC 0.74 (B) and 0.71 (A); shuffles reach 0.71 in 0.0% of
     1000 (median 0.48). At the fill: 6 STRICT (0.9%), AUC 0.68 / 0.63.
   - Out of sample (both test halves pooled), the score's riskier half: 160 trades, 29 of the 37 wipe-outs (18% vs
     5%), mean +7.5% vs +18.0%; without the wipe-outs it makes +27.4% vs +23.4%: at the rest's wipe-out rate it would
     make +21.8%. The riskier coins are the volatile ones both ways (vol60's risky half: 20% wipe-outs, but +33.9%
     without them vs +19.0%). Skipping the riskier half costs -3.7 points per candidate before costs (about -0.7
     after book costs) and halves the trades. #262's steady cut: choppy 14% wipe-outs vs steady 9%.
   - Live (20 buys, nothing fitted): the one wiped-out graduate was on the volatile side; the never-graduates 1 vs 2.
   - Group markers (#256): 5 of 12 consistent on all three sets vs 2.9 by chance (17%): nothing (3 wipe-outs a set).
3. Escape after graduation: nothing beats the 300 s sale beyond chance.
   - The prize: selling exactly the wipe-outs at the first read would add +9.6 points a trade (+89 each).
   - Walk-forward: 2 of 9 families pass (A: at g+10-15 under 1.0x P, both test halves +1.45 [90% -2.47, +5.10];
     I: the same on choppy coins only, +1.33 [-2.55, +4.86]); swapping each coin's results at random gives 2.00
     passes on average, as many or more 58% of the time. Every stop family fails (B -1.37 [-3.09, +0.34], C -3.08,
     D -6.00, E -0.66, F -0.44, G -0.11, H -0.92 points a trade out of sample). The A pick is #261's knife-edge
     "g+15 under 1.1x" again (exit_edge_study), not a crash detector.
   - Why stops lose: a cascade is slow enough to get out (a stop under 0.5x P fills at 0.42x P on the wipe-outs,
     +22 points each; real fills on the tapes +22) but 49 of the 265 other graduates also close under 0.5x before
     300 s and come back (0.65x at 300 s on average; -20 points each sold). At the moment it fires the two look
     alike (fired at 88 vs 108 s, at 0.42x vs 0.47x).
   - Real fills on the tapes, reweighted to 10.8% wipe-outs (points a trade): under 0.3x P -1.49, 0.4x -0.65, 0.5x
     -1.74, 0.6x -0.82, 0.7x -0.18; fell 20% in one read -3.99, 30% -2.61, 45% +0.51; the trade stream's first 2+ /
     3+ / 5+ SOL sale -1.16 / -4.06 / -6.66 (it sells nearly every coin); the hybrid -0.06 (it gets 11 of 11 tape
     wipe-outs out at 0.4-1.06 of the stake instead of 0.08-0.33, and costs -12 points on 27 of 44 others); perfect
     foresight +8.74. What the bot could have got on each tape wipe-out (share of the stake: 0.5x stop / 0.7x stop
     / 45% crash rule / hybrid / 300 s): e.g. BONDY 0.53 / 0.63 / 0.12 / 1.06 / 0.12; email 0.12 / 0.12 / 0.12 /
     0.91 / 0.12 (one 0.3 s burst: no stop can help).
4. The bot today: exit_overrides.boost sets emergency_price_crash_pct and emergency_liquidity_drop_pct to 1e9 (off),
   stop_loss_pct 100, exit_on_creator_sell False; the hybrid, the agent-timed sale and the insider alarm's selling
   are off. A BOOST coin is held to 300 s whatever happens. Switched on at their defaults:
   - crash 45% between two reads (never on the first pool read: the curve -> pool feed change): it fires late, at
     the bottom of a cascade: 14 of 32 wipe-outs (+4 points each), 9.5 others (-14 each); +0.01 points a trade in
     all (+0.85 | -2.08 by half; tapes +0.51 reweighted). Harmless and useless.
   - liquidity drop 50%: entry liquidity is 2x the curve's virtual SOL (~106-113 at our fill), the pool's 2x its SOL
     incl. the 17.6 virtual BOOST SOL (85 at the start): the hand-over is only a 20-25% drop, so 50% is a price stop
     at ~0.39-0.44x P. It sells all 32 wipe-outs (+15 each) and 35 others (-20 each): -0.81 points a trade (-0.74 |
     -0.98 by half; tapes -2.09 reweighted). It would hurt.

VERDICT: keep both emergency rules off for BOOST, and no stop. The wipe-outs are a stampede of the coin's own holders
during the buyback (median ~1.5-2 min after graduation, 10-110 s of cascade), not one dump at graduation; dips that
come back look the same at any level a stop could use. The real warning is the #262 choppy family at the look
(18% vs 5% wipe-outs, out of sample, p ~0.02), already split in the report; it does not justify skipping (the
volatile coins also pop) but it does say half-size on choppy coins is the lever to test in paper if any is. The
g+30 hybrid (built, off) is the only exit that gets most wipe-outs out (25 of 32 on candles, 11 of 11 tapes), at
about zero net (+1.32 in sample, -1.01 | +7.12 by half; -0.06 on the reweighted tapes): its case stays #265's
(less gamble), not the wipe-outs. Rule count: 40 feature tests + 2 scores, 12 group markers, 167 + 3 + 16 exit
rules, each against its own chance baseline.

  python research/grad_dump_study.py                       # ~60 s, local data only (--reps 500, --shuffles 1000)
  python research/grad_dump_study.py --skip 2a,2b          # skip the warning sections (~15 s)
"""

from __future__ import annotations

import argparse
import bisect
import json
import math
import statistics as st
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "research"))
import margin_study as ms  # noqa: E402
from holdout_check import rule_coins  # noqa: E402
from memebot.config import StrategyExitOverrides  # noqa: E402
from memebot.strategy.boost import GRAD_PRICE_SOL  # noqa: E402

P = GRAD_PRICE_SOL
SETS = (("1", "data/cliff"), ("2", "data/cliff_oct6"), ("3", "data/cliff_oct7"), ("4", "data/cliff_oct7b"))
HALVES = (("1", "2"), ("3", "4"))
SOL_MINT = "11111111111111111111111111111111"
WIPE = 0.3            # a wipe-out: under 0.3x the nominal graduation price at the 300 s sale (#264)
SALE = 300
H = 340               # candle paths kept to g+H
CURVE_TOKENS = 793.1e6
CURVE_K = ms.CURVE_K                  # pump.fun's curve: 30 virtual SOL x 1.073B virtual tokens
POOL_K0 = ms.X0 * ms.Y0              # the PumpSwap pool at migration (84.99 effective SOL x 206.9M tokens)
GROUPPUMP = ROOT / "data/grouppump"
# the bot's exit timing (memebot/config.py exits.fast_price_interval_s; margin_study's measured send path)
POLL_S = 2.0
CANDLE_PHASES = (0, 1)               # 2 s pool reads on 1 s candles: two phases
CANDLE_LAGS = (2, 3)                 # decide on the read at g+t, fill at the close of g+t+2 or g+t+3 (1.5-2.5 s to land)
TAPE_PHASES = (0.0, 0.5, 1.0, 1.5)
TAPE_LAGS = (1.5, 2.0, 2.5)
FIRST_READ = 2.0                     # the first pool read comes ~2 s after graduation (the curve read sees it complete)
STREAM_REACT = 0.4                   # a trade-stream reaction (hypothetical: the bot has no trade stream on held coins)
CRASH_PCT = 45.0                     # ExitConfig.emergency_price_crash_pct default
LIQ_PCT = 50.0                       # ExitConfig.emergency_liquidity_drop_pct default
SEED = 20261007
POP_WIPE = 32 / 297                  # wipe-outs among the four sets' rule graduates (section 1a)
N_NULL = 500
N_SHUFFLE = 1000


# ============================================================================================== data

def candle_coins() -> list[dict]:
    """The corrected rule's graduates of the four sets (holdout_check.rule_coins: 85-97% of the nominal graduation price
    at the +15 s look, fill 7 s later, sale at g+300): 1-s closes from g to g+H over P (last close carried forward),
    seconds with trades, the fill over P, and the 300 s level."""
    out = []
    for sid, folder in SETS:
        for r in rule_coins(ROOT / folder):
            d = json.loads((ROOT / folder / f"{r['mint']}.json").read_text())
            cs = sorted({c[0]: c for c in d["candles"]}.values())
            ts = [c[0] for c in cs]
            g = r["g"]

            def at(t: float) -> float:
                i = bisect.bisect_right(ts, t) - 1
                return cs[i][2]
            have = {c[0] for c in cs}
            path = np.array([at(g + k) / P for k in range(H + 1)])
            out.append({"set": sid, "mint": r["mint"], "symbol": d.get("symbol") or "", "g": g, "te": r["te"],
                        "fill": at(r["te"]) / P, "path": path, "act": np.array([g + k in have for k in range(H + 1)]),
                        "boost_mode": d.get("boost_mode"), "k300": path[SALE]})
    for c in out:
        c["wipe"] = c["k300"] < WIPE
    return out


def add_look_marks(cc: list[dict]) -> None:
    """off_high and vol60 at the rule's own look (fill - 7 s), as entry_edge_study and risk_reward_study compute them
    (sets 1-3 from data/longwin's 30 minutes of 1-s candles, set 4 from its own file); 'choppy' = #262's cut, 1.5%+
    under the 30-minute high at the look (the report's steady/choppy line)."""
    import risk_reward_study as rr
    for c in cc:
        folder = dict(SETS)[c["set"]]
        d0 = json.loads((ROOT / folder / f"{c['mint']}.json").read_text())
        r = {"mint": c["mint"], "te": c["te"], "g": c["g"]}
        oh, _ = rr.look_off_high(c["set"], r, d0)
        c["off_high"] = oh
        c["choppy"] = oh >= rr.STEADY_CUT


def climbed_coins() -> list[dict]:
    """Every climbed BOOST graduate of the four sets (buyback, SOL pair, 60 s+ on the curve), bought or not: the
    bigger sample for the crash timing."""
    out = []
    for sid, folder in SETS:
        for f in (ROOT / folder).glob("*.json"):
            if f.name.endswith(".jsonl"):
                continue
            d = json.loads(f.read_text())
            g = d.get("g")
            if not g or d.get("boost_mode") == "NONE" or (d.get("quote_mint") or SOL_MINT) != SOL_MINT \
                    or g - d["created_ms"] / 1000 < 60 or not d.get("candles"):
                continue
            cs = sorted({c[0]: c for c in d["candles"]}.values())
            ts = [c[0] for c in cs]
            if ts[-1] < g + SALE:
                continue

            def at(t: float) -> float:
                i = bisect.bisect_right(ts, t) - 1
                return cs[i][2] if i >= 0 else math.nan
            out.append({"set": sid, "path": np.array([at(g + k) / P for k in range(H + 1)])})
    return out


def first_under(path: np.ndarray, x: float, upto: int = SALE) -> int | None:
    idx = np.nonzero(path[:upto + 1] < x)[0]
    return int(idx[0]) if len(idx) else None


# ---------------------------------------------------------------------------------------------- tapes

def split_tape(path: Path) -> tuple[dict, list[dict], list[dict]] | None:
    """A complete -120..+450 s tape as (file, curve trades, pool trades), split exactly where margin_study.load_coin
    starts its pool (after the buy that completes the curve), so the pool trades line up with its rebuilt rows."""
    d = json.loads(path.read_text())
    if not d.get("complete"):
        return None
    g = d["g"]
    tr = sorted((t for t in d["trades"] if t["sol"] > 0 and t["tokens"] > 0), key=lambda t: (t["slot"], t["idx"]))
    start = None
    for i, t in enumerate(tr):
        if abs(t["ts"] - g) <= 6 and t["is_buy"] and abs(ms.curve_v(t) + t["sol"] - ms.CURVE_DONE_SOL) < 5e-4:
            start = i + 1
            break
    if start is None:
        start = next((i for i, t in enumerate(tr) if t["ts"] >= g), None)
    if start is None:
        return None
    return d, tr[:start], tr[start:]


def our_fills() -> dict[str, float]:
    """The bot's full rule (longwin V4) fill time, seconds from graduation, for the coins of sets 1-3."""
    import group_pump_study as gp
    return {m: r["fill_t"] - r["g"] for m, r in gp.corrected().items()}


def tape_coins(fills: dict[str, float]) -> list[dict]:
    """The 55 complete tapes (margin_study.load_all: pool rebuilt trade by trade) with each wallet's role.

    Roles (first match): the agent; with a full curve tape from creation (data/grouppump, 25 of the coins): the
    creator (first buyer), the launch crowd (other buyers in the creation slot or the 2 after) and other earlier
    holders (holding at the tape's start, g-120 s); without it, 'held before g-120' (sold more in the tape than it
    bought there: a lower bound); late curve buyers (first buy on the curve in the last 120 s); post-graduation
    buyers (first buy in the pool); 'transfers' (sold, never bought, and no holding seen)."""
    full = {}
    for f in GROUPPUMP.glob("*.json"):
        d = json.loads(f.read_text())
        if "trades" in d and d.get("complete"):
            full[d["mint"]] = d
    out = []
    for c in ms.load_all():
        folder = ROOT / ("data/wallets" if c["src"] == "wallets" else "data/agent")
        sp = split_tape(folder / f"{c['mint']}.json")
        if sp is None:
            continue
        d, curve, pool = sp
        if len(pool) != len(c["t"]):
            print(f"   (skipped {c['symbol']}: pool rows don't line up)")
            continue
        s_first = min((t["slot"] for t in curve + pool), default=0)
        creator, launch, early_net = None, set(), defaultdict(float)
        fd = full.get(c["mint"])
        if fd is not None:
            rows = fd["trades"]
            s0 = rows[0][0]
            creator = rows[0][2] if rows[0][3] else None
            launch = {t[2] for t in rows if t[0] <= s0 + 2 and t[3] and t[2] != creator}
            for t in rows:
                if t[0] < s_first:
                    early_net[t[2]] += t[5] if t[3] else -t[5]
        bought, sold, first_buy = defaultdict(float), defaultdict(float), {}
        for t in curve:
            if t["is_buy"]:
                bought[t["wallet"]] += t["tokens"]
                first_buy.setdefault(t["wallet"], "curve")
            else:
                sold[t["wallet"]] += t["tokens"]
        for i, t in enumerate(pool):
            if t["is_buy"]:
                bought[t["wallet"]] += t["tokens"]
                first_buy.setdefault(t["wallet"], "pool")
            else:
                sold[t["wallet"]] += t["tokens"]
        role = {}
        for w in set(bought) | set(sold):
            if w == c["agent"]:
                role[w] = "agent"
            elif fd is not None and w == creator:
                role[w] = "creator"
            elif fd is not None and w in launch:
                role[w] = "launch crowd"
            elif fd is not None and early_net.get(w, 0.0) > 1.0:
                role[w] = "earlier holders"
            elif fd is None and sold[w] > bought[w] + 1.0:
                role[w] = "held before g-120"
            elif first_buy.get(w) == "curve":
                role[w] = "late curve buyers"
            elif first_buy.get(w) == "pool":
                role[w] = "post-grad buyers"
            else:
                role[w] = "transfers"
        # holdings at our fill (the V4 rule's fill time where known, else 20 s before graduation)
        tf = fills.get(c["mint"], -20.0)
        hold = defaultdict(float)
        if fd is not None:
            for w, v in early_net.items():
                hold[w] += v
        else:   # the bag held before the tape starts, at least what was sold beyond what was bought in it
            for w, r in role.items():
                if r == "held before g-120":
                    hold[w] += sold[w] - bought[w]
        for t in curve:
            if t["ts"] - c["g"] <= tf:
                hold[t["wallet"]] += t["tokens"] if t["is_buy"] else -t["tokens"]
        out.append({**c, "curve": curve, "pool": pool, "role": role, "full": fd is not None, "fill_rel": tf,
                    "hold_fill": hold, "k300": ms.price_at(c, SALE) / P})
    for c in out:
        c["wipe"] = c["k300"] < WIPE
    return out


# ============================================================================================== stats helpers

def boot_mean(x: np.ndarray, reps: int = 2000, seed: int = 7, q: tuple = (0.05, 0.95)) -> tuple[float, float, float]:
    rng = np.random.default_rng(seed)
    if len(x) == 0:
        return math.nan, math.nan, math.nan
    idx = rng.integers(0, len(x), (reps, len(x)))
    m = x[idx].mean(axis=1)
    return float(x.mean()), float(np.quantile(m, q[0])), float(np.quantile(m, q[1]))


def auc(x: np.ndarray, y: np.ndarray) -> float:
    """P(x of a positive > x of a negative), ties half."""
    pos, neg = x[y], x[~y]
    if len(pos) == 0 or len(neg) == 0:
        return math.nan
    allv = np.concatenate([pos, neg])
    order = allv.argsort(kind="mergesort")
    ranks = np.empty(len(allv))
    sv = allv[order]
    i = 0
    while i < len(sv):
        j = i
        while j + 1 < len(sv) and sv[j + 1] == sv[i]:
            j += 1
        ranks[order[i:j + 1]] = (i + j) / 2 + 1
        i = j + 1
    return float((ranks[:len(pos)].sum() - len(pos) * (len(pos) + 1) / 2) / (len(pos) * len(neg)))


def buckets(vals: list[int | None], edges=(10, 30, 60, 120, 180, 240, 300)) -> str:
    lo, parts = -1, []
    for e in edges:
        n = sum(1 for v in vals if v is not None and lo < v <= e)
        parts.append(f"{lo + 1}-{e} s {n}")
        lo = e
    return ", ".join(parts)


def q3(v: list[float]) -> str:
    v = sorted(x for x in v if x is not None)
    if not v:
        return "-"
    return f"median {st.median(v):.0f} [{v[len(v) // 4]:.0f}-{v[(3 * len(v)) // 4]:.0f}]"


# ============================================================================================== 1. anatomy

def section_timing(cc: list[dict], climbed: list[dict]) -> None:
    n = len(cc)
    W = [c for c in cc if c["wipe"]]
    print(f"\n== 1a. WHEN THEY CRASH (1-s candles; the corrected rule's {n} graduates of the four sets)")
    print("   wipe-outs (under 0.3x the nominal graduation price at 300 s): " + ", ".join(
        f"set {s} {sum(c['wipe'] for c in cc if c['set'] == s)} of {sum(c['set'] == s for c in cc)}" for s, _ in SETS)
        + f"; all {len(W)} of {n} ({len(W) / n:.1%}). pump.fun's boost_mode on all of them: "
        + ", ".join(f"{k} {v}" for k, v in sorted(_count(c["boost_mode"] for c in W).items())))
    for name, group in (("our rule's wipe-outs", [c["path"] for c in W]),
                        ("every climbed BOOST graduate's wipe-outs", [c["path"] for c in climbed if c["path"][SALE] < WIPE])):
        print(f"   {name} ({len(group)}; of {n if name.startswith('our') else len(climbed)} graduates): first close under")
        for x in (0.7, 0.5, 0.3):
            v = [first_under(p, x) for p in group]
            print(f"      {x:.1f}x: {q3(v)} s after graduation; {buckets(v)}")
    # the fall itself: from the last close at 0.8x+ before the first close under 0.3x
    falls, peaks = [], []
    for c in W:
        p = c["path"]
        t3 = first_under(p, 0.3)
        above = np.nonzero(p[:t3] >= 0.8)[0]
        t8 = int(above[-1]) if len(above) else 0
        falls.append(t3 - t8)
        peaks.append(p[:t3 + 1].max())
    print(f"   the fall (last close at 0.8x+ -> first under 0.3x): {q3(falls)} s; in 1-2 s on {sum(f <= 2 for f in falls)}, "
          f"3-10 s {sum(2 < f <= 10 for f in falls)}, 11-60 s {sum(10 < f <= 60 for f in falls)}, over 60 s "
          f"{sum(f > 60 for f in falls)} of {len(W)}")
    print(f"   before it: the high since graduation {q3([100 * x for x in peaks])} % of the graduation price; "
          f"{sum(x >= 1.1 for x in peaks)} of {len(W)} were at 1.1x+ first, {sum(x >= 1.5 for x in peaks)} at 1.5x+")
    rows = []
    for k in (0, 2, 5, 10, 15, 30, 60):
        a = [c["path"][k] for c in W]
        b = [c["path"][k] for c in cc if not c["wipe"]]
        rows.append(f"g+{k}: {st.median(a):.2f} vs {st.median(b):.2f}")
    print("   price over P, wipe-outs vs the rest (medians): " + "; ".join(rows))
    a = [c["fill"] for c in W]
    b = [c["fill"] for c in cc if not c["wipe"]]
    print(f"   our fill over P: wipe-outs {st.median(a):.3f} vs the rest {st.median(b):.3f} (medians); 300 s trade: "
          f"wipe-outs {st.mean(c['k300'] / c['fill'] for c in W) - 1:+.1%} on average, the rest "
          f"{st.mean(c['k300'] / c['fill'] for c in cc if not c['wipe']) - 1:+.1%}; they cost "
          f"{sum(c['k300'] / c['fill'] - 1 for c in W) / n * 100:+.1f} points a trade over all graduates")
    # dips that came back: graduates that touched each level before 300 s and were not wiped out
    nw = [c for c in cc if not c["wipe"]]
    parts = []
    for x in (0.7, 0.5, 0.4, 0.3):
        hit = [c for c in nw if first_under(c["path"], x, SALE - 1) is not None]
        parts.append(f"{x:.1f}x {len(hit)} ({st.mean(c['k300'] for c in hit) if hit else math.nan:.2f}x at 300 s)")
    print(f"   the rest ({len(nw)}) closed under ... before 300 s and came back: " + "; ".join(parts))


def _count(it) -> dict:
    out: dict = defaultdict(int)
    for x in it:
        out[x] += 1
    return out


ROLES = ("creator", "launch crowd", "earlier holders", "held before g-120", "late curve buyers", "post-grad buyers",
         "transfers")


def crash_window(c: dict) -> tuple[int, int] | None:
    """Pool row indexes (i8, i3): the last trade at 0.8x+ before the first trade under 0.3x of P, and that trade."""
    t, p = c["t"], c["p"]
    i3 = next((i for i in range(len(p)) if t[i] >= 0 and p[i] < WIPE * P), None)
    if i3 is None:
        return None
    above = [i for i in range(i3) if p[i] >= 0.8 * P]
    return (above[-1] if above else 0), i3


def section_tapes(tc: list[dict]) -> None:
    W = [c for c in tc if c["wipe"]]
    rest = [c for c in tc if not c["wipe"]]
    print(f"\n== 1b. THE CRASH TRADE BY TRADE ({len(tc)} complete tapes, pools rebuilt trade by trade "
          f"(research/margin_study.py); {len(W)} wipe-outs, {len(rest)} others; full curve tapes from creation for "
          f"{sum(c['full'] for c in W)} wipe-outs and {sum(c['full'] for c in rest)} others)")
    print(f"   {'coin':>10} {'300 s':>5} {'0.8x->0.3x':>16} {'secs':>5} {'slots':>5} {'sells':>5} {'wallets':>7} "
          f"{'top sell':>8} {'top 3':>5} {'top slot':>8} {'agent buys before/in/after':>27}")
    agg = defaultdict(list)
    for c in sorted(W, key=lambda c: crash_window(c)[1] if crash_window(c) else 0):
        i8, i3 = crash_window(c)
        t, p, slot = c["t"], c["p"], c["slot"]
        drop = math.log(p[i8] / p[i3])
        sells = [i for i in range(i8 + 1, i3 + 1) if not c["is_buy"][i]]
        dl = sorted((math.log(p[i - 1] / p[i]) for i in sells), reverse=True)
        by_slot = defaultdict(float)
        for i in range(i8 + 1, i3 + 1):
            by_slot[slot[i]] += math.log(p[i - 1] / p[i])
        top_slot = max(by_slot.values()) / drop
        ag = c["agent_t"]
        n_before = sum(a < t[i8] for a in ag)
        n_in = sum(t[i8] <= a <= t[i3] for a in ag)
        n_after = sum(a > t[i3] for a in ag)
        wallets = {c["wallet"][i] for i in sells}
        print(f"   {c['symbol'][:10]:>10} {c['k300']:5.2f} {t[i8]:6.1f}->{t[i3]:6.1f} s {t[i3] - t[i8]:5.1f} "
              f"{len(by_slot):5d} {len(sells):5d} {len(wallets):7d} {dl[0] / drop:8.0%} {sum(dl[:3]) / drop:5.0%} "
              f"{top_slot:8.0%} {n_before:9d}/{n_in}/{n_after} ({c['agent_sol']:.2f} SOL)")
        agg["secs"].append(t[i3] - t[i8])
        agg["top"].append(dl[0] / drop)
        agg["top3"].append(sum(dl[:3]) / drop)
        agg["slot"].append(top_slot)
        agg["sells"].append(len(sells))
        agg["t3"].append(t[i3])
    print(f"   medians: the fall {st.median(agg['secs']):.1f} s, {st.median(agg['sells']):.0f} sells; the biggest single sale "
          f"{st.median(agg['top']):.0%} of the log drop (max {max(agg['top']):.0%}), the 3 biggest {st.median(agg['top3']):.0%}, "
          f"the steepest slot {st.median(agg['slot']):.0%}; under 0.3x at {st.median(agg['t3']):.0f} s after graduation "
          f"(range {min(agg['t3']):.0f}-{max(agg['t3']):.0f})")
    ag_all = [c for c in tc if len(c["agent_i"]) >= 20]
    print(f"   the buyback agent: on every wipe-out {min(len(c['agent_i']) for c in W)}-{max(len(c['agent_i']) for c in W)} "
          f"buys, {st.median(c['agent_sol'] for c in W):.2f} SOL, first at {st.median(c['agent_t'][0] for c in W):.1f} s, last at "
          f"{st.median(c['agent_t'][-1] for c in W):.0f} s (others: {st.median(len(c['agent_i']) for c in rest):.0f} buys, "
          f"{st.median(c['agent_sol'] for c in rest):.2f} SOL, last at {st.median(c['agent_t'][-1] for c in rest):.0f} s); "
          f"{len(ag_all)} of {len(tc)} tapes show it. Not Mayhem (no buyback) and not a different boost_mode: "
          f"the agent keeps buying through and after the crash, into a pool that is already gone")
    # trade order around graduation: the curve's last trades and the pool's first ones
    print("   trade order around graduation (medians, wipe-outs vs others; AUC for a wipe-out, over 0.5 = higher in "
          "wipe-outs):")
    def ordr(c, n):
        tr = c["pool"][:n]
        sold = sum(t["sol"] for t in tr if not t["is_buy"])
        tot = sum(t["sol"] for t in tr) or 1e-9
        return sold / tot, c["p"][min(n, len(c["p"])) - 1] / P, c["t"][min(n, len(c["t"])) - 1]
    def last_curve(c, n=30):
        tr = c["curve"][-n:]
        return sum(t["sol"] for t in tr if not t["is_buy"]) / (sum(t["sol"] for t in tr) or 1e-9)
    y = np.array([c["wipe"] for c in tc])
    v = np.array([last_curve(c) for c in tc])
    print(f"      the curve's last 30 trades, SOL share sold: {np.median(v[y]):.0%} vs {np.median(v[~y]):.0%} "
          f"(AUC {auc(v, y):.2f})")
    for n in (10, 25, 50, 100):
        o = np.array([ordr(c, n) for c in tc])
        print(f"      the pool's first {n:3d} trades (to {np.median(o[:, 2]):4.1f} s): SOL share sold {np.median(o[y, 0]):.0%} vs "
              f"{np.median(o[~y, 0]):.0%} (AUC {auc(o[:, 0], y):.2f}); price after them {np.median(o[y, 1]):.2f}x vs "
              f"{np.median(o[~y, 1]):.2f}x P (AUC {auc(o[:, 1], y):.2f})")
    # who sells, g..g+300, net tokens into the pool, by role (% of the curve's tokens), wipe-outs vs others
    print("   net tokens sold into the pool from graduation to 300 s, by role (% of the curve's 793M tokens; mean a coin; "
          "the roles with full curve tapes only on those coins):")

    def flows(c, a, b):
        f = defaultdict(float)
        for i in range(len(c["t"])):
            if a <= c["t"][i] <= b:
                tr = c["pool"][i]
                r = c["role"].get(tr["wallet"], "transfers")
                f[r] += -tr["tokens"] if tr["is_buy"] else tr["tokens"]
        return f
    for name, grp in (("wipe-outs", W), ("others", rest)):
        tot = defaultdict(float)
        for c in grp:
            for r, v in flows(c, 0.0, SALE).items():
                tot[r] += v / CURVE_TOKENS * 100 / len(grp)
        net = sum(v for r, v in tot.items() if r != "agent")
        print(f"      {name:>9} ({len(grp)}): all but the agent {net:+.1f}%; " + ", ".join(
            f"{r} {tot[r]:+.1f}%" for r in ("agent",) + ROLES if abs(tot.get(r, 0.0)) >= 0.05))
    for name, grp in (("wipe-outs", [c for c in W if c["full"]]), ("others", [c for c in rest if c["full"]])):
        if not grp:
            continue
        tot = defaultdict(float)
        for c in grp:
            for r, v in flows(c, 0.0, SALE).items():
                tot[r] += v / CURVE_TOKENS * 100 / len(grp)
        print(f"      full tapes, {name} ({len(grp)}): " + ", ".join(
            f"{r} {tot[r]:+.1f}%" for r in ("agent",) + ROLES if abs(tot.get(r, 0.0)) >= 0.05))
    # the crash's own sellers
    print("   who sells in the crash itself (the fall from 0.8x to 0.3x), share of its SOL sold:")
    for c in sorted(W, key=lambda c: crash_window(c)[1]):
        i8, i3 = crash_window(c)
        by_role, by_w = defaultdict(float), defaultdict(float)
        held_fill, sold_tok = 0.0, defaultdict(float)
        for i in range(i8 + 1, i3 + 1):
            tr = c["pool"][i]
            if tr["is_buy"]:
                continue
            by_role[c["role"].get(tr["wallet"], "transfers")] += tr["sol"]
            by_w[tr["wallet"]] += tr["sol"]
            sold_tok[tr["wallet"]] += tr["tokens"]
        tot = sum(by_role.values())
        for w, v in sold_tok.items():
            held_fill += min(v, max(0.0, c["hold_fill"].get(w, 0.0)))
        top_w, top_v = max(by_w.items(), key=lambda kv: kv[1])
        print(f"      {c['symbol'][:10]:>10}{' (full tape)' if c['full'] else '':12} {tot:5.1f} SOL from {len(by_w)} wallets: "
              + ", ".join(f"{r} {v / tot:.0%}" for r, v in sorted(by_role.items(), key=lambda kv: -kv[1]) if v / tot >= 0.03)
              + f"; top wallet {top_v / tot:.0%} ({c['role'].get(top_w)}); tokens held at our fill "
                f"{held_fill / sum(sold_tok.values()):.0%} of those sold")


# ============================================================================================== 2. warnings

def wf_binary(X: dict[str, np.ndarray], y: np.ndarray, half: np.ndarray, min_n: int = 5) -> dict:
    """Each feature: cut at the training half's median, the side with more wipe-outs there is 'risky'; the other half
    scores it (risky share minus the other's, two-proportion z). Both directions. Returns name -> result."""
    out = {}
    for name, x in X.items():
        res = {}
        for tr, te in ((0, 1), (1, 0)):
            mtr, mte = (half == tr) & np.isfinite(x), (half == te) & np.isfinite(x)
            if mtr.sum() < 2 * min_n or mte.sum() < 2 * min_n:
                res = None
                break
            cut = float(np.median(x[mtr]))
            side_hi = x >= cut
            if side_hi[mtr].all() or (~side_hi[mtr]).all():
                side_hi = x > cut                     # a marker mostly at one value: that value vs above it
            a, b = y[mtr & side_hi], y[mtr & ~side_hi]
            if len(a) < min_n or len(b) < min_n:
                res = None
                break
            risky_hi = a.mean() >= b.mean()
            risky = side_hi if risky_hi else ~side_hi
            ra, rb = y[mte & risky], y[mte & ~risky]
            if len(ra) < min_n or len(rb) < min_n:
                res = None
                break
            pp = y[mte].mean()
            se = math.sqrt(max(pp * (1 - pp), 1e-9) * (1 / len(ra) + 1 / len(rb)))
            res[tr] = {"hi": risky_hi, "d": ra.mean() - rb.mean(), "z": (ra.mean() - rb.mean()) / se,
                       "n": (len(ra), len(rb)), "w": (int(ra.sum()), int(rb.sum()))}
        if res:
            res["same"] = res[0]["hi"] == res[1]["hi"] and res[0]["d"] > 0 and res[1]["d"] > 0
            res["strict"] = res["same"] and res[0]["z"] >= 1 and res[1]["z"] >= 1
            out[name] = res
    return out


def score_test(X: dict[str, np.ndarray], y: np.ndarray, half: np.ndarray, tr: int) -> np.ndarray:
    """One unit-weighted score of every feature on the test half: each feature's percentile rank within that half,
    turned the way the training half's AUC points (no weights fitted, no feature chosen)."""
    te = 1 - tr
    mtr, mte = half == tr, half == te
    score = np.zeros(int(mte.sum()))
    for x in X.values():
        xt, xe = x[mtr], x[mte]
        ok = np.isfinite(xt)
        if ok.sum() < 10 or not np.isfinite(xe).any():
            continue
        a = auc(xt[ok], y[mtr][ok])
        if not np.isfinite(a) or a == 0.5:
            continue
        r = np.where(np.isfinite(xe), xe, np.nanmedian(xe))
        pr = r.argsort(kind="mergesort").argsort() / max(len(r) - 1, 1)
        score += pr if a > 0.5 else 1 - pr
    return score


def wf_score_auc(X: dict[str, np.ndarray], y: np.ndarray, half: np.ndarray) -> tuple[float, float]:
    """The score's AUC for a wipe-out on each test half (fit A test B, fit B test A)."""
    return auc(score_test(X, y, half, 0), y[half == 1]), auc(score_test(X, y, half, 1), y[half == 0])


def side_stats(ret: np.ndarray, y: np.ndarray) -> str:
    """n, wipe-outs, mean trade, mean trade without the wipe-outs."""
    if len(ret) == 0:
        return "-"
    return (f"{len(ret):3d} trades, {int(y.sum()):2d} wipe-outs ({y.mean():4.0%}), mean {ret.mean() - 1:+6.1%}, "
            f"without the wipe-outs {ret[~y].mean() - 1:+6.1%}")


def section_entry(shuffles: int) -> None:
    import os
    os.chdir(ROOT)
    import entry_edge_study as ee
    rows = ee.replay_sets123() + ee.replay_set4()[0]
    y = np.array([r["k"] < WIPE for r in rows])
    ret = np.array([r["ret"] for r in rows])
    half = np.array([0 if r["set"] in ("cliff", "cliff_oct6") else 1 for r in rows])
    sets = np.array([r["set"] for r in rows])
    names = [n for n in ee.FEATURES if n != "young"]
    print(f"\n== 2a. WARNING AT THE BUY? 20 of entry_edge_study's features at the look and at the fill (the bot's full rule, "
          f"longwin V4, {len(rows)} graduates of the four sets; wipe-outs {int(y.sum())}: halves A sets 1+2 "
          f"{int(y[half == 0].sum())} of {int((half == 0).sum())}, B sets 3+4 {int(y[half == 1].sum())} of "
          f"{int((half == 1).sum())})")
    print("   test: cut at the training half's median, the side with more wipe-outs there is 'risky'; scored on the other "
          "half (risky share minus the other's, z); fit A test B and the reverse. SAME = both fits pick the same side and "
          "both tests agree; STRICT = and z >= 1 on both. Baseline: the wipe-outs shuffled within each set, whole test "
          f"rerun {shuffles} times")
    rng = np.random.default_rng(SEED)
    perms = []
    for _ in range(shuffles):
        ys = y.copy()
        for s_ in np.unique(sets):
            m = sets == s_
            ys[m] = rng.permutation(ys[m])
        perms.append(ys)
    out = {}
    for key, label in (("f_look", "at the look"), ("f", "at the fill")):
        X = {n: np.array([r[key].get(n, math.nan) for r in rows], dtype=float) for n in names}
        res = wf_binary(X, y, half)
        strict = [n for n, r in res.items() if r["strict"]]
        same = [n for n, r in res.items() if r["same"]]
        sa, sb = wf_score_auc(X, y, half)
        null_s, null_m, null_auc = [], [], []
        for ys in perms:
            rr = wf_binary(X, ys, half)
            null_s.append(sum(r["strict"] for r in rr.values()))
            null_m.append(sum(r["same"] for r in rr.values()))
            null_auc.append(min(wf_score_auc(X, ys, half)))
        print(f"   {label}: {len(res)} features testable; SAME {len(same)} (shuffled: mean {st.mean(null_m):.1f}, as many "
              f"or more {np.mean(np.array(null_m) >= len(same)):.1%} of the time), STRICT {len(strict)} (mean "
              f"{st.mean(null_s):.1f}, {np.mean(np.array(null_s) >= len(strict)):.1%}); one score of all 20 features: test "
              f"AUC B {sa:.2f}, A {sb:.2f} (shuffled: the weaker half reaches {min(sa, sb):.2f} "
              f"{np.mean(np.array(null_auc) >= min(sa, sb)):.1%} of the time, median {np.median(null_auc):.2f})")
        for n in sorted(res, key=lambda n: -min(res[n][0]["z"], res[n][1]["z"]))[:7]:
            r = res[n]
            print(f"      {n:>12}: risky side {'high' if r[0]['hi'] else 'low'} / {'high' if r[1]['hi'] else 'low'}; "
                  f"test B {r[0]['w'][0]}/{r[0]['n'][0]} vs {r[0]['w'][1]}/{r[0]['n'][1]} (z {r[0]['z']:+.1f}), "
                  f"test A {r[1]['w'][0]}/{r[1]['n'][0]} vs {r[1]['w'][1]}/{r[1]['n'][1]} (z {r[1]['z']:+.1f})"
                  + ("  STRICT" if r["strict"] else "  same way" if r["same"] else ""))
        out[key] = (X, res)
    # what the look's signal is worth: the score's riskier half (out of sample, both test halves pooled)
    X, res = out["f_look"]
    risky = np.zeros(len(rows), bool)
    for tr in (0, 1):
        sc = score_test(X, y, half, tr)
        risky[half == 1 - tr] = sc >= np.median(sc)
    print("   the look's score, riskier half vs the rest of each test half (pooled), before costs:")
    print(f"      riskier half: {side_stats(ret[risky], y[risky])}")
    print(f"      the rest:     {side_stats(ret[~risky], y[~risky])}")
    skip = (ret[risky] - 1).sum() / len(rows)
    w_rest = y[~risky].mean()
    cf = (1 - w_rest) * ret[risky & ~y].mean() + w_rest * ret[risky & y].mean() - 1
    print(f"      skipping the riskier half changes the total by {-skip * 100:+.1f} points per candidate trade before costs "
          f"(it halves the trades); with the rest's wipe-out rate the riskier half would make {cf:+.1%} a trade: its whole "
          f"deficit is the wipe-outs")
    for n in ("vol60", "dd_wait", "off_high"):
        if n not in res:
            continue
        x = X[n]
        rk = np.zeros(len(rows), bool)
        for tr in (0, 1):
            mtr = (half == tr) & np.isfinite(x)
            cut = float(np.median(x[mtr]))
            hi = res[n][tr]["hi"]
            m = half == 1 - tr
            rk[m] = (x[m] >= cut) if hi else (x[m] < cut)
        print(f"      {n} (median cut of the other half): risky {side_stats(ret[rk], y[rk])} | rest "
              f"{side_stats(ret[~rk], y[~rk])}")
    # #262's steady cut, fixed beforehand on these sets: is its gap the wipe-outs?
    oh = X["off_high"]
    steady = oh < 0.015
    print(f"   #262's steady cut (within 1.5% of the 30-min high at the look; fitted on these sets in #262): steady "
          f"{side_stats(ret[steady], y[steady])} | choppy {side_stats(ret[~steady], y[~steady])}")
    # the live watches (nothing fitted there)
    try:
        live = ee.live_buys()
    except Exception as exc:          # the live folders are optional
        print(f"   live watches: not read ({exc})")
        return
    cut = float(np.nanmedian(X["vol60"]))
    lg = [b for b in live if b["grad"]]
    lw_ = [b for b in lg if b["ret"] * b["level"] < WIPE]
    hi_ = [b for b in live if b["f_look"].get("vol60", 0) >= cut]
    print(f"   live watches ({len(live)} buys, {len(lg)} graduated, {len(lw_)} wiped out at 300 s): vol60 at the look over "
          f"the four sets' median ({cut:.4f}): {len(hi_)} buys, of them {sum(1 for b in hi_ if b in lw_)} wipe-outs and "
          f"{sum(1 for b in hi_ if not b['grad'])} never-graduates; under it {len(live) - len(hi_)} buys, "
          f"{sum(1 for b in lw_ if b not in hi_)} wipe-outs, {sum(1 for b in live if b not in hi_ and not b['grad'])} "
          f"never-graduates")


def section_groups(shuffles: int) -> None:
    import group_pump_study as gp
    tapes = gp.load_tapes(GROUPPUMP)
    preset = gp.presets(tapes)
    rule = gp.corrected()
    rows = []
    for mint, d in tapes.items():
        c = rule.get(mint)
        if c is None or c["dec_t"] > gp.tape_end(d):
            continue
        m = gp.markers({**d, "look_t": c["dec_t"], "t85": c["first_t"]}, preset)
        if not m or (d["complete"] and not m.get("tape_ok")):
            continue
        rows.append({**c, **m, "wipe": c["sale"] * c["entry_nom"] < WIPE})
    names = [n for n in gp.MARKERS if n != "cluster_pct"]
    y = np.array([r["wipe"] for r in rows])
    sets = sorted({r["set"] for r in rows})
    print(f"\n== 2b. GROUP MARKERS (research/group_pump_study.py: full curve tapes from creation, {len(rows)} of the corrected "
          f"rule's graduates; wipe-outs " + ", ".join(f"{s} {sum(r['wipe'] for r in rows if r['set'] == s)} of "
                                                     f"{sum(r['set'] == s for r in rows)}" for s in sets) + ")")
    print("   per marker: AUC for a wipe-out on each set (over 0.5: higher values wipe out more); 'consistent' = the same "
          "side of 0.5 on all three sets")

    def tally(yy):
        n = 0
        detail = {}
        for name in names:
            a = []
            for s in sets:
                m = np.array([r["set"] == s and r.get(name) is not None for r in rows])
                x = np.array([float(r[name]) if r.get(name) is not None else math.nan for r in rows])[m]
                a.append(auc(x, yy[m]))
            ok = all(np.isfinite(a)) and (all(v > 0.5 for v in a) or all(v < 0.5 for v in a))
            n += ok
            detail[name] = (a, ok)
        return n, detail
    n_obs, detail = tally(y)
    for name, (a, ok) in detail.items():
        print(f"      {name:>16}: " + "  ".join(f"{s} {v:.2f}" for s, v in zip(sets, a)) + ("  consistent" if ok else ""))
    rng = np.random.default_rng(SEED)
    null = []
    for _ in range(shuffles):
        ys = y.copy()
        for s in sets:
            m = np.array([r["set"] == s for r in rows])
            ys[m] = rng.permutation(ys[m])
        null.append(tally(ys)[0])
    print(f"   consistent on all three sets: {n_obs} of {len(names)} markers; with the wipe-outs shuffled within each set "
          f"{st.mean(null):.1f} on average, as many or more {np.mean(np.array(null) >= n_obs):.0%} of the time "
          f"(3 wipe-outs a set: a weak test either way)")


# ============================================================================================== 3. escape

class Rule:
    """An escape rule on 1-s candles: on each 2 s pool read from g+2 to g+end, sell if cond(path, t) holds."""

    def __init__(self, family: str, label: str, cond, end: int = SALE - 3, start: int = 2, fixed: bool = False,
                 mask: np.ndarray | None = None):
        self.family, self.label, self.cond, self.end, self.start, self.fixed = family, label, cond, end, start, fixed
        self.mask = mask                 # the coins it may sell (None: all)


def candle_rules(cc: list[dict]) -> list[Rule]:
    rules = []
    ends = ((60, "to g+60"), (120, "to g+120"), (SALE - 3, "to 297 s"))
    for k in (5, 10, 15, 20, 30, 45, 60):
        for x in (0.7, 0.8, 0.9, 1.0, 1.1):
            rules.append(Rule("A check once at g+k", f"at g+{k} under {x:.1f}x P",
                              (lambda K, t, k=k, x=x: (t == k) & (K[:, t] < x)), end=k, start=k))
    for x in (0.3, 0.35, 0.4, 0.45, 0.5, 0.55, 0.6, 0.7):
        for e, el in ends:
            rules.append(Rule("B price under x P", f"under {x:.2f}x P {el}", (lambda K, t, x=x: K[:, t] < x), end=e))
    for y in (0.15, 0.2, 0.25, 0.3, 0.35, 0.45, 0.55):
        for e, el in ends:
            rules.append(Rule("C drop in one 2 s read", f"fell {y:.0%} since the last read {el}",
                              (lambda K, t, y=y: K[:, t] < (1 - y) * K[:, t - 2]), end=e, start=4))
    for y in (0.2, 0.3, 0.4, 0.5, 0.6):
        for e, el in ends:
            rules.append(Rule("D drop over 10 s", f"fell {y:.0%} in 10 s {el}",
                              (lambda K, t, y=y: K[:, t] < (1 - y) * K[:, max(t - 10, 0)]), end=e))
    for x in (0.4, 0.5, 0.6, 0.7):
        for e, el in ends:
            rules.append(Rule("E under x P on two reads running", f"under {x:.1f}x P twice {el}",
                              (lambda K, t, x=x: (K[:, t] < x) & (K[:, t - 2] < x)), end=e, start=4))
    for x in (0.5, 0.6, 0.7):
        for y in (0.2, 0.3, 0.4):
            for e, el in ends:
                rules.append(Rule("F under x P and falling fast", f"under {x:.1f}x P and fell {y:.0%} in 10 s {el}",
                                  (lambda K, t, x=x, y=y: (K[:, t] < x) & (K[:, t] < (1 - y) * K[:, max(t - 10, 0)])),
                                  end=e))
    for y in (0.4, 0.5, 0.6, 0.7):
        for e, el in ends:
            rules.append(Rule("G off the post-graduation high", f"{y:.0%} under the high since g {el}",
                              (lambda K, t, y=y: K[:, t] < (1 - y) * K[:, :t + 1].max(axis=1)), end=e))
    # conditioned on the warning at the buy: only coins #262 calls choppy (1.5%+ under their 30-min high at the look)
    choppy = np.array([c["choppy"] for c in cc])
    for x in (0.4, 0.5, 0.6, 0.7):
        for e, el in ends:
            rules.append(Rule("H under x P, choppy coins only", f"choppy and under {x:.1f}x P {el}",
                              (lambda K, t, x=x: K[:, t] < x), end=e, mask=choppy))
    for k in (10, 15, 30):
        for x in (0.9, 1.0, 1.1):
            rules.append(Rule("I check once at g+k, choppy only", f"choppy and at g+{k} under {x:.1f}x P",
                              (lambda K, t, k=k, x=x: (t == k) & (K[:, t] < x)), end=k, start=k, mask=choppy))
    # fixed, nothing fitted: the bot's own switches
    rules.append(Rule("X emergency price crash (default 45%)", "fell 45%+ between two pool reads",
                      (lambda K, t: K[:, t] < (1 - CRASH_PCT / 100) * K[:, t - 2]), start=4, fixed=True))
    liq = np.array([liq_level(c["fill"]) for c in cc])
    rules.append(Rule("Y emergency liquidity drop (default 50%)", "pool SOL under half the curve's at our buy "
                      "(= under 0.39-0.44x P)", (lambda K, t, liq=liq: K[:, t] < liq), fixed=True))
    rules.append(Rule("Z hybrid exit (#265, built, off)", "at g+30 unless 1.1x P",
                      (lambda K, t: (t == 30) & (K[:, t] < 1.1)), end=30, start=30, fixed=True))
    return rules


def liq_level(fill_over_p: float) -> float:
    """emergency_liquidity_drop_pct on a BOOST coin: entry liquidity = 2 x the curve's virtual SOL at our buy
    (engine._boost_pending_check), pool liquidity = 2 x the pool's SOL, virtual BOOST SOL included (pool_price.py):
    it fires when the pool's SOL, sqrt(price x k), is under half the curve's sqrt(fill x CURVE_K): a price level."""
    v_entry = math.sqrt(fill_over_p * P * CURVE_K)
    return (1 - LIQ_PCT / 100) ** 2 * v_entry ** 2 / POOL_K0 / P


def apply_candles(rule: Rule, K: np.ndarray, F: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Gain over the 300 s sale (in stakes), share of the 4 timing cases in which it sold, and the mean decision time,
    per coin. Reads every 2 s (two phases), the sale fills at the close 2 or 3 s after the read."""
    n = len(K)
    gains, sold, when = np.zeros(n), np.zeros(n), np.zeros(n)
    for ph in CANDLE_PHASES:
        first = rule.start + ((ph - rule.start) % 2) if rule.start != rule.end else rule.start
        if rule.start == rule.end and ph == 1:
            first = rule.start          # a one-off check happens on the read at (or just after) g+k: same second
        dec = np.full(n, -1)
        for t in range(first, rule.end + 1, 2):
            hit = rule.cond(K, t) & (dec < 0)
            if rule.mask is not None:
                hit &= rule.mask
            dec[hit] = t
        for lag in CANDLE_LAGS:
            s = dec >= 0
            out = K[:, SALE].copy()
            out[s] = K[s, np.minimum(dec[s] + lag, H)]
            gains += (out - K[:, SALE]) / F
            sold += s
            when += np.where(s, dec, 0)
    m = len(CANDLE_PHASES) * len(CANDLE_LAGS)
    return gains / m, sold / m, np.where(sold > 0, when / np.maximum(sold, 1e-9), math.nan)


def walk_forward(rules: list[Rule], G: np.ndarray, sets: np.ndarray) -> dict:
    """Per family: the variant with the best mean gain on sets 1+2 tested on 3+4, and the reverse. PASS: both
    picks gain on their test half (mean)."""
    fam = defaultdict(list)
    for i, r in enumerate(rules):
        if not r.fixed:
            fam[r.family].append(i)
    ha = np.isin(sets, HALVES[0])
    out = {}
    for f, idx in fam.items():
        pa = max(idx, key=lambda i: G[i, ha].mean())
        pb = max(idx, key=lambda i: G[i, ~ha].mean())
        ta, tb = G[pa, ~ha].mean(), G[pb, ha].mean()
        out[f] = {"pick_a": pa, "pick_b": pb, "test_b": ta, "test_a": tb, "pass": ta > 0 and tb > 0,
                  "oos": np.concatenate([G[pa, ~ha], G[pb, ha]])}
    return out


def section_escape(cc: list[dict], reps: int) -> tuple[list[Rule], dict, np.ndarray]:
    K = np.array([c["path"] for c in cc])
    F = np.array([c["fill"] for c in cc])
    W = np.array([c["wipe"] for c in cc])
    sets = np.array([c["set"] for c in cc])
    rules = candle_rules(cc)
    G, S, T = [], [], []
    for r in rules:
        g, s, t = apply_candles(r, K, F)
        G.append(g)
        S.append(s)
        T.append(t)
    G, S, T = np.array(G), np.array(S), np.array(T)
    n_fit = sum(not r.fixed for r in rules)
    print(f"\n== 3a. ESCAPE AFTER GRADUATION ON 1-S CANDLES ({len(cc)} graduates, {int(W.sum())} wipe-outs; pool read every "
          f"2 s from g+2, sale fills at the close 2-3 s after the read; gain over the 300 s sale in points of the stake)")
    # the size of the prize
    best = np.zeros(len(cc))
    for ph in CANDLE_PHASES:
        for lag in CANDLE_LAGS:
            t = FIRST_READ + ph + lag
            best += np.where(W, (K[:, int(t)] - K[:, SALE]) / F, 0.0)
    best /= len(CANDLE_PHASES) * len(CANDLE_LAGS)
    print(f"   the prize: selling exactly the wipe-outs at the first pool read (perfect foresight) would add "
          f"{best.mean() * 100:+.1f} points a trade ({best[W].mean() * 100:+.0f} on each wipe-out); the wipe-outs cost "
          f"{((K[W, SALE] / F[W]) - 1).sum() / len(cc) * 100:+.1f} points a trade at 300 s")
    print(f"   {n_fit} variants in {len({r.family for r in rules if not r.fixed})} families (A-I) + 3 fixed rules "
          f"(X-Z); choppy at the look (#262): {sum(c['choppy'] for c in cc)} coins with {sum(c['choppy'] and c['wipe'] for c in cc)} "
          f"of the {int(W.sum())} wipe-outs. In sample, all {len(cc)} coins, the best of "
          f"each family and the fixed rules:")
    fam_best = {}
    for i, r in enumerate(rules):
        if r.fixed or r.family not in fam_best or G[i].mean() > G[fam_best[r.family]].mean():
            fam_best[r.family if not r.fixed else r.label] = i
    for key, i in fam_best.items():
        print("      " + describe_rule(rules[i], G[i], S[i], T[i], W))
    wf = walk_forward(rules, G, sets)
    print("   walk-forward (best mean gain on sets 1+2 tested on 3+4, and the reverse; PASS = both test halves gain):")
    for f, r in wf.items():
        ci = boot_mean(r["oos"])
        print(f"      {f:>34}: 1+2 picks '{rules[r['pick_a']].label}' -> 3+4 {r['test_b'] * 100:+.2f}; 3+4 picks "
              f"'{rules[r['pick_b']].label}' -> 1+2 {r['test_a'] * 100:+.2f}; both test halves {ci[0] * 100:+.2f} "
              f"[90% {ci[1] * 100:+.2f}, {ci[2] * 100:+.2f}]  {'PASS' if r['pass'] else 'fail'}")
    n_pass = sum(r["pass"] for r in wf.values())
    # chance: each coin's rule and 300 s results swapped at random (no rule has an edge), whole walk-forward rerun
    rng = np.random.default_rng(SEED)
    null = []
    for _ in range(reps):
        flip = rng.choice((-1.0, 1.0), len(cc))
        null.append(sum(r["pass"] for r in walk_forward(rules, G * flip, sets).values()))
    print(f"   {n_pass} of {len(wf)} families pass; with each coin's results swapped at random (no edge), "
          f"{st.mean(null):.2f} pass on average, as many or more {np.mean(np.array(null) >= n_pass):.0%} of the time")
    print("   the fixed rules by half (nothing fitted; sets 1+2 | 3+4):")
    ha = np.isin(sets, HALVES[0])
    for i, r in enumerate(rules):
        if r.fixed:
            print(f"      {r.family:>40}: {G[i, ha].mean() * 100:+.2f} | {G[i, ~ha].mean() * 100:+.2f} points a trade")
    # what separates a wipe-out from a dip that comes back, at the moment a stop at 0.5x would fire
    i50 = next(i for i, r in enumerate(rules) if r.label == "under 0.50x P to 297 s")
    print("   why stops lose: at the moment 'under 0.5x P' fires, the wipe-outs and the dips that come back look alike:")
    for name, m in (("wipe-outs", W), ("came back", ~W)):
        sel = np.nonzero(m & (S[i50] > 0))[0]
        if len(sel):
            print(f"      {name:>9}: {len(sel)} coins, fired at {np.nanmedian(T[i50, sel]):.0f} s (median), the fill "
                  f"{np.median(K[sel, np.clip(np.nan_to_num(T[i50, sel]).astype(int) + 2, 0, H)]):.2f}x P, at 300 s "
                  f"{np.median(K[sel, SALE]):.2f}x P; gain {G[i50, sel].mean() * 100:+.1f} points each")
    return rules, wf, G


def describe_rule(r: Rule, g: np.ndarray, s: np.ndarray, t: np.ndarray, W: np.ndarray) -> str:
    n = len(g)
    m90 = boot_mean(g)
    nw = ~W
    fs = s[nw].sum()
    return (f"{r.family[:1]} {r.label:<42} {g.mean() * 100:+6.2f} pts a trade [90% {m90[1] * 100:+.2f}, {m90[2] * 100:+.2f}]; "
            f"sells {s[W].sum():4.1f} of {int(W.sum())} wipe-outs ({g[W].sum() / n * 100:+.2f} pts a trade, "
            f"{g[W].mean() * 100:+.0f} each) and {fs:5.1f} of {int(nw.sum())} others ({g[nw].sum() / n * 100:+.2f}, "
            f"{(g[nw].sum() / fs * 100) if fs else 0:+.0f} each)")


# ---------------------------------------------------------------------------------------------- tapes

def tape_sale(c: dict, cond, tokens: float, start: float = FIRST_READ, end: float = SALE - 3,
              stream: tuple | None = None) -> tuple[float, float, float]:
    """(SOL of our sale under the rule, SOL of today's 300 s sale, share of the timing cases that sold early),
    averaged over 4 read phases x 3 landing delays, on the rebuilt pool. cond(c, t, prev_t) on the read at t.
    stream = (min SOL,): sell STREAM_REACT s after the first pool sale of that size (a trade stream; hypothetical)."""
    tot_r, tot_b, sold, n = 0.0, 0.0, 0.0, 0
    for ph in TAPE_PHASES:
        reads = [start + ph + POLL_S * j for j in range(int((SALE + 10) / POLL_S))]
        base_read = next(t for t in reads if t >= SALE)
        dec = None
        if stream is not None:
            i = next((i for i in range(len(c["t"])) if c["t"][i] >= start and not c["is_buy"][i]
                      and c["sol"][i] >= stream[0] and c["t"][i] <= end), None)
            dec = c["t"][i] + STREAM_REACT if i is not None else None
        else:
            prev = None
            for t in reads:
                if t > end:
                    break
                if cond(c, t, prev):
                    dec = t
                    break
                prev = t
        for lat in TAPE_LAGS:
            b = ms.sale_at(c, base_read + lat, tokens)
            r = ms.sale_at(c, dec + lat, tokens) if dec is not None else b
            tot_r += r
            tot_b += b
            sold += dec is not None
            n += 1
    return tot_r / n, tot_b / n, sold / n


def tape_conds(c: dict) -> dict:
    """The candle rules that make sense on the tapes, as cond(c, t, prev_t) on the pool price at each read."""
    pr = lambda t: ms.price_at(c, t) / P  # noqa: E731
    out = {}
    for x in (0.3, 0.4, 0.5, 0.6, 0.7):
        out[f"B under {x:.1f}x P to 297 s"] = lambda c, t, p, x=x: pr(t) < x
    for y in (0.2, 0.3, 0.45):
        out[f"C fell {y:.0%} since the last read"] = lambda c, t, p, y=y: p is not None and pr(t) < (1 - y) * pr(p)
    out["X emergency crash 45% (prev read, same feed)"] = lambda c, t, p: p is not None and pr(t) < 0.55 * pr(p)
    liq = liq_level(0.91)
    out[f"Y emergency liquidity 50% (= {liq:.2f}x P at a 0.91x fill)"] = \
        lambda c, t, p: math.sqrt(c["k"][max(ms.idx_at(c, t), 0)] * ms.price_at(c, t)) < \
        (1 - LIQ_PCT / 100) * math.sqrt(0.91 * P * CURVE_K)
    out["F under 0.6x P and fell 30% in 10 s"] = lambda c, t, p: pr(t) < 0.6 and pr(t) < 0.7 * pr(max(t - 10, 0))
    out["Z hybrid at g+30 unless 1.1x P"] = lambda c, t, p: 30 <= t < 32 and pr(t) < 1.1
    return out


def section_escape_tapes(tc: list[dict]) -> None:
    tokens = ms.our_tokens()
    W = [c for c in tc if c["wipe"]]
    print(f"\n== 3b. REAL FILLS ON THE TAPES ({len(tc)} coins, {len(W)} wipe-outs): our {ms.TRADE_SOL} SOL buy's tokens sold "
          f"into the rebuilt pool (impact and fee tier included), reads every 2 s from g+2 at 4 phases, landing 1.5-2.5 s "
          f"after the read; today's 300 s sale decided on the first read at 300 s+. Points of the stake a trade (all coins), "
          f"what it gets the wipe-outs, what it costs the rest")
    rules = tape_conds(tc[0])
    rows = []
    for label in rules:
        g = np.zeros(len(tc))
        s = np.zeros(len(tc))
        for i, c in enumerate(tc):
            cond = tape_conds(c)[label]
            r, b, sold = tape_sale(c, cond, tokens)
            g[i] = (r - b) / ms.TRADE_SOL
            s[i] = sold
        rows.append((label, g, s))
    for z in (2.0, 3.0, 5.0):
        g = np.zeros(len(tc))
        s = np.zeros(len(tc))
        for i, c in enumerate(tc):
            r, b, sold = tape_sale(c, None, tokens, stream=(z,))
            g[i] = (r - b) / ms.TRADE_SOL
            s[i] = sold
        rows.append((f"S first pool sale of {z:.0f}+ SOL (trade stream, +{STREAM_REACT} s)", g, s))
    # perfect foresight: the wipe-outs sold at the first read
    g = np.zeros(len(tc))
    for i, c in enumerate(tc):
        if c["wipe"]:
            r, b, _ = tape_sale(c, lambda c, t, p: True, tokens)
            g[i] = (r - b) / ms.TRADE_SOL
    rows.append(("perfect foresight: sell the wipe-outs at the first read", g, np.array([c["wipe"] for c in tc], float)))
    Wm = np.array([c["wipe"] for c in tc])
    share = POP_WIPE
    print(f"   (the tapes hold {Wm.mean():.0%} wipe-outs against {share:.1%} on the four sets: the last column reweights "
          f"to {share:.1%})")
    for label, g, s in rows:
        ci = boot_mean(g)
        fs = s[~Wm].sum()
        rw = share * g[Wm].mean() + (1 - share) * g[~Wm].mean()
        print(f"   {label:<52} {g.mean() * 100:+6.2f} [90% {ci[1] * 100:+.2f}, {ci[2] * 100:+.2f}]; wipe-outs sold "
              f"{s[Wm].sum():4.1f}/{int(Wm.sum())}, {g[Wm].mean() * 100:+5.1f} each; others sold {fs:4.1f}/{int((~Wm).sum())}, "
              f"{(g[~Wm].sum() / fs * 100) if fs else 0:+5.1f} each; at {share:.1%} wipe-outs {rw * 100:+5.2f}")
    # one example: how much of a wipe-out the 0.5x stop gets, coin by coin
    print("   coin by coin, the wipe-outs: what the bot could have got back (share of the 0.053 SOL stake, real pool):")
    print(f"      {'coin':>10} {'under 0.5x at':>13} {'0.5x stop':>9} {'0.7x stop':>9} {'45% crash':>9} {'hybrid':>7} "
          f"{'first read':>10} {'300 s':>6}")
    for c in sorted(W, key=lambda c: crash_window(c)[1]):
        cs = tape_conds(c)
        vals = [tape_sale(c, cs[k], tokens)[0] / ms.TRADE_SOL for k in (
            "B under 0.5x P to 297 s", "B under 0.7x P to 297 s", "X emergency crash 45% (prev read, same feed)",
            "Z hybrid at g+30 unless 1.1x P")]
        first = tape_sale(c, lambda c, t, p: True, tokens)[0] / ms.TRADE_SOL
        base = tape_sale(c, lambda c, t, p: False, tokens)[1] / ms.TRADE_SOL
        t50 = next((t for t in c["t"] if t >= 2 and ms.price_at(c, t) < 0.5 * P), math.nan)
        print(f"      {c['symbol'][:10]:>10} {t50:11.1f} s " + " ".join(f"{v:9.2f}" for v in vals[:3])
              + f" {vals[3]:7.2f} {first:10.2f} {base:6.2f}")


# ============================================================================================== 4. the bot today

def section_bot() -> None:
    o = StrategyExitOverrides().boost
    print("\n== 4. WHAT THE BOT DOES TODAY (memebot/config.py exit_overrides.boost, memebot/portfolio/exits.py decide_exit)")
    print(f"   emergency_price_crash_pct {o.get('emergency_price_crash_pct'):g}, emergency_liquidity_drop_pct "
          f"{o.get('emergency_liquidity_drop_pct'):g}, stop_loss_pct {o.get('stop_loss_pct'):g}, exit_on_creator_sell "
          f"{o.get('exit_on_creator_sell')}: all off for BOOST; the sale is boost_sell_after_s {o.get('boost_sell_after_s'):g} s "
          f"(exits.boost_hybrid_at_s and boost_sell_on_agent_buy default off; strategies.boost.insider_alarm off, "
          f"watch only). A BOOST position is held to 300 s whatever the price does")
    print("   if switched on at their defaults (rules X and Y above): the one-read crash (45% between two 2 s reads, same "
          "price feed, so never on the first pool read after the curve) and the liquidity drop (entry liquidity is 2 x "
          "the curve's virtual SOL, the pool's is 2 x its SOL incl. the 17.6 virtual BOOST SOL; the hand-over itself is "
          "only a ~20-25% drop, so a 50% drop is a price stop at ~0.39-0.44x P depending on our fill)")


# ============================================================================================== main

def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--reps", type=int, default=N_NULL, help="swap-null repetitions for the escape walk-forward")
    ap.add_argument("--shuffles", type=int, default=N_SHUFFLE, help="label shuffles for the warning tests")
    ap.add_argument("--skip", default="", help="sections to skip, e.g. 2a,2b")
    args = ap.parse_args()
    skip = set(args.skip.split(",")) if args.skip else set()
    cc = candle_coins()
    if "1" not in skip:
        section_timing(cc, climbed_coins())
    tc = None
    if "1b" not in skip or "3b" not in skip:
        tc = tape_coins(our_fills())
    if "1b" not in skip:
        section_tapes(tc)
    if "2a" not in skip:
        section_entry(args.shuffles)
    if "2b" not in skip:
        section_groups(args.shuffles)
    if "3a" not in skip:
        add_look_marks(cc)
        section_escape(cc, args.reps)
    if "3b" not in skip:
        section_escape_tapes(tc)
    section_bot()


if __name__ == "__main__":
    main()
