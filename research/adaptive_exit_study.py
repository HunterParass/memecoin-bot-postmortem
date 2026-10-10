"""Can the bot tell from the graduations it has just seen whether the g+30 hybrid or the 300 s sale is the better exit,
and switch between them? An adaptive exit, walk-forward on October's graduations (Oct 10).

QUESTION
Two exits compete after graduation (g): the 300 s sale (sell at g+300 into pump.fun's buyback) and the hybrid (Ideas
#265, on in paper: at g+30 sell unless the close is 1.1x+ the nominal graduation price GRAD_PRICE_SOL, else hold to
the 300 s sale). Which one wins depends on the period: on October's 1-second candles the hybrid was about level with
the 300 s sale early in the month, +12 points a trade on Oct 6-7 (coins slid after graduation) and -10 on the first 8
coins of Oct 10 (prices recovered after g+30); research/hybrid_exit_study.py, research/ROUND3.md 23-24. If the regime
persists, the last few dozen graduations tell the bot which exit to use for the next coin. Does that beat always
using the hybrid, out of sample, by more than noise? And how much does the hybrid's daily gain carry over from one day
to the next?

PRE-REGISTERED DESIGN (written before any result below was computed)
- Coins (population A, used for the signal AND the evaluation): every SOL-paired graduation with pump.fun's buyback
  (boost_mode not NONE) that spent 60 s+ on the curve (one-buy launches left out), from data/cliff, cliff_oct6,
  cliff_oct7, cliff_oct7b (Oct 4 16:43 - Oct 6 21:33, every graduation), data/flow_fresh (Oct 7 05:45 - Oct 8 00:58,
  every graduation) and data/postgrad_fresh (files with "study": true; a random sample of the period's graduations,
  Oct 9 22:46 onward, still downloading: whatever is there when run). 1-s candles [t, low, close]; the price at t is
  the last close at or before t. Ordered by g; a mint seen twice is kept once.
- Each coin's trade: entry 0.9 x GRAD_PRICE_SOL (a fair stand-in for the bot's ~0.89x). Decision at the close of
  g+30; every sale fills at the close 2 s after its decision second (hybrid sale g+32, the 300 s sale g+302).
  hybrid gain = 0 if the close at g+30 >= 1.1 x GRAD_PRICE_SOL (held), else (p(g+32) - p(g+302)) / (0.9 x GRAD) x 100
  points. Metric: mean points a trade against the 300 s sale (always-300 is 0 by definition).
- Information at decision time only: graduation j is "resolved" for coin i if g_j + 302 <= g_i + 30. The window is
  the last K resolved graduations (by g), K = 25 / 50 / 100.
- Signals and the switch rule (use the hybrid when the window says the hybrid has been winning; at the threshold, or
  with fewer than K resolved graduations, keep the hybrid, the bot's current exit):
    M (primary)    median over the window of p(g+302) / p(g+32) (the user's x300/x30, at the fill seconds);
                   hybrid if M <= 1 (the typical coin fell from g+30 to g+300), else the 300 s sale.
    G (secondary)  mean of the hybrid's gain over the window; hybrid if G >= 0, else the 300 s sale. (A median of
                   the gain is 0 whenever half the window is held, so the mean is used.)
- Walk-forward: the first 100 graduations are history only (so every K has a full window). The rest, in g order:
  TRAIN = the first third by count, TEST = the last two thirds. K is chosen on TRAIN (best mean; a tie goes to the
  larger K) separately for M and for G. The verdict uses M with its chosen K; G with its chosen K is the second
  opinion; all six (signal, K) cells are shown on TEST for transparency, not chosen from.
- Reported on TRAIN and TEST: always-300 (0), always-hybrid, adaptive, and an oracle that picks the better exit for
  each day in hindsight (max(0, the day's hybrid mean), weighted by the day's coins), for scale.
- Days: the UTC date of g; a day with fewer than 20 coins in the set being scored is merged into its neighbour in the
  same data stretch (stretches split at gaps of 3 h+ between graduations; previous neighbour first), else the
  nearest one in time.
- Noise: paired difference per coin (adaptive minus always-hybrid; also adaptive minus always-300), mean over TEST,
  bootstrap by day (merged TEST days resampled with replacement, 5000 draws, seed 1), 90% interval. "Beats
  always-hybrid by more than noise" only if that interval is above 0. A coin-level bootstrap is shown as a check
  (it ignores the clustering by day, so it is too narrow if regimes are real).
- Persistence: the daily series of the hybrid's gain (date, n, mean; population A, all coins incl. the first 100)
  and its lag-1 autocorrelation over consecutive merged days (Pearson; permutation p, day order shuffled 10,000
  times, one-sided for r > 0); the same on 6-hour UTC blocks with 10+ coins (pairs of blocks exactly 6 h apart);
  and on consecutive non-overlapping blocks of K coins (K = 25 / 50 / 100), the coin-count version of what the
  switch rule uses.
- The bot's own coins (population B, a second opinion, nothing chosen on it): the October graduates the bot's full
  rule buys (research/skip_oct_study.bought(), longwin V4; time stops left out; Oct 4-6), their real entry (the close
  at the replay's fill), the same hybrid / 300 s sale legs; the signal from population A's resolved graduations, the
  K chosen on A's TRAIN; split at the same time as A's TRAIN / TEST.
- Checks (reported, not used for the verdict): (a) the window resets at a 3 h+ gap (the first K of a stretch use the
  hybrid), since across the Oct 6-7 and Oct 8-9 gaps the window is older than the bot's would be; (b)
  data/postgrad_fresh left out.

RESULTS (Oct 10, run after the download had its 90 study coins; nothing in the design was changed)
- Coins: 1,094 (cliff 342, cliff_oct6 159, cliff_oct7 116, cliff_oct7b 119, flow_fresh 268, postgrad_fresh 90 of
  its 90 study files, Oct 9 22:46 - Oct 10 20:01). Three stretches: Oct 4 16:43 - Oct 6 21:33 (736), Oct 7 05:49 -
  Oct 8 00:58 (268), Oct 9 22:46 - (90). History to Oct 4 21:26; TRAIN 331 coins to Oct 5 20:07; TEST 663 after.
- The hybrid's gain by UTC day (n, mean points vs the 300 s sale, median x302/x32): Oct 4 143 +1.3 (0.96); Oct 5
  344 +4.8 (0.88); Oct 6 249 +4.7 (0.85); Oct 7 251 +2.4 (0.94); Oct 8 17 +15.5 (0.64); Oct 9 7 -65.3 (0.89); Oct 10
  83 +5.9 (0.90). Merged: Oct 7-8 +3.2, Oct 9-10 +0.3. The median coin fell from g+32 to g+302 on every day. The
  hybrid lost on no merged day, so the per-day oracle equals always-hybrid on TEST. Oct 9's -65 is 3 of 7 coins
  that went 2.4-3.8x after g+30; the first 8 postgrad coins by g (to Oct 10 00:14) -57, the same 3 recoveries.
- Persistence: lag-1 autocorrelation of the daily mean -0.07 (4 pairs, permutation p 0.36); 6-h blocks +0.02 (14
  pairs, p 0.38); consecutive blocks of 25 / 50 / 100 coins -0.12 / +0.10 / -0.07 (p 0.74 / 0.25 / 0.44). None.
- Walk-forward, population A, TEST (points a trade vs the 300 s sale; minus always-hybrid, 90% bootstrap by day):
    always-300 0; always-hybrid +3.1 (vs 300 s, [+0.4, +4.2]); oracle by day +3.1.
    M, K chosen on TRAIN = 100: +3.1, identical to always-hybrid. On TEST the trailing 100-coin median of x302/x32
      ranged 0.80-0.99, never above 1, so it never switched. M K=25 / 50: -0.9 [-1.5, -0.3] / -0.8 [-1.6, 0.0].
    G, chosen K = 100: +2.6, -0.5 [-0.9, +0.1] (on the 300 s sale for 30% of coins). G K=25 / 50: -3.0 [-4.7, -2.3]
      / -0.5 [-1.5, +0.4].
  Exploratory (not registered): an oracle on 6-h blocks would make +4.7, so perfect regime timing is worth ~+1.6.
- Population B (the bot's 270 buys; TEST is only 67 coins over 2 days): always-hybrid +8.6 (TRAIN +3.0); M K=100
  identical; G K=100 -2.4 vs always-hybrid; M K=25 +1.0 (coin bootstrap [-3.4, +5.9]).
- Checks: (a) resetting the window at gaps changes no choice and no TEST mean by more than 0.3; (b) without
  postgrad_fresh: always-hybrid +3.6 on TEST, M chosen K=100 identical, G K=100 -0.7 [-0.8, -0.3].
- A note on the premise: the "-1 early in October, +12 on Oct 6-7" swing in research/hybrid_exit_study.py is the
  plain 15 s sale (-1.0 / +11.8 / +12.0), not the hybrid (+3.3 / +6.1 / +5.2 on the same coins). The hybrid keeps
  the coins that pop, which is why it swings little.
VERDICT: no. No adaptive exit beats always-hybrid out of sample. The walk-forward's best choice is never to switch,
and every variant that does switch lost 0.5-3 points a trade. There is no regime signal to read: the trailing
median says "coins slide" at every point from Oct 4 to Oct 10, the hybrid's gain does not carry over from one block
to the next, and its bad stretches (Oct 4 evening, Oct 9 late) come from a few coins that triple after g+30, not
from a shift in the typical coin. Keep the hybrid as it is.
Caveats: only 4 TEST day-clusters, so the day bootstrap is coarse. Oct 8 01:00 - Oct 9 22:45 is missing.
postgrad_fresh is a random ~third of its period's graduations, so its windows span more time than the bot's would.
The 0.9x entry is a stand-in. No fees (the same on both legs).

  python research/adaptive_exit_study.py        # local data only; no download
"""

from __future__ import annotations

import bisect
import json
import random
import statistics as st
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "research"))
from memebot.strategy.boost import GRAD_PRICE_SOL  # noqa: E402

SETS = ("data/cliff", "data/cliff_oct6", "data/cliff_oct7", "data/cliff_oct7b", "data/flow_fresh",
        "data/postgrad_fresh")
SOL_MINT = "11111111111111111111111111111111"
CLIMB_S = 60.0
HOLD_AT, HOLD_X, SALE_S, DELAY = 30, 1.1, 300, 2
ENTRY_X = 0.9
KS = (25, 50, 100)
SIGNALS = ("M", "G")
WARMUP = 100
MIN_DAY, MIN_BLOCK, BLOCK_S = 20, 10, 6 * 3600
GAP_S = 3 * 3600
BOOT, PERM, SEED = 5000, 10000, 1


# ---------------------------------------------------------------- data

def price_fn(cs: list):
    ts = [c[0] for c in cs]

    def at(t: float):
        i = bisect.bisect_right(ts, t) - 1
        return cs[i][2] if i >= 0 else None
    return at


def legs(at, g: float) -> tuple[float, float, float] | None:
    """(close at the decision g+30, the hybrid's fill g+32, the 300 s sale's fill g+302), or None."""
    p30, p32, p302 = at(g + HOLD_AT), at(g + HOLD_AT + DELAY), at(g + SALE_S + DELAY)
    return (p30, p32, p302) if p30 and p32 and p302 else None


def load_all(sets=SETS) -> tuple[list[dict], dict]:
    out, seen, why = [], set(), {}
    for folder in sets:
        for f in sorted((ROOT / folder).glob("*.json")):
            try:
                d = json.loads(f.read_text())
            except ValueError:                      # a file being written by the running download
                why["unreadable"] = why.get("unreadable", 0) + 1
                continue
            g = d.get("g")
            reason = None
            if d.get("skipped") or d.get("study") is False or not g or not d.get("candles"):
                reason = "not a study coin / no candles"
            elif (d.get("quote_mint") or SOL_MINT) != SOL_MINT or d.get("boost_mode") == "NONE":
                reason = "not SOL / no buyback"
            elif g - d["created_ms"] / 1000 < CLIMB_S:
                reason = "one-buy launch"
            elif d["mint"] in seen:
                reason = "duplicate"
            if reason:
                why[reason] = why.get(reason, 0) + 1
                continue
            cs = sorted({c[0]: c for c in d["candles"]}.values())
            if cs[-1][0] < g + SALE_S:
                why["candles short of g+300"] = why.get("candles short of g+300", 0) + 1
                continue
            lg = legs(price_fn(cs), g)
            if lg is None:
                why["no price"] = why.get("no price", 0) + 1
                continue
            seen.add(d["mint"])
            p30, p32, p302 = lg
            held = p30 >= HOLD_X * GRAD_PRICE_SOL
            out.append({"mint": d["mint"], "set": Path(folder).name, "g": g, "held": held, "r": p302 / p32,
                        "hyb": 0.0 if held else (p32 - p302) / (ENTRY_X * GRAD_PRICE_SOL) * 100})
    out.sort(key=lambda c: c["g"])
    seg = 0
    for i, c in enumerate(out):
        if i and c["g"] - out[i - 1]["g"] >= GAP_S:
            seg += 1
        c["seg"] = seg
    return out, why


def bot_coins(segs_from: list[dict]) -> list[dict]:
    """Population B: the bot's October buys (longwin V4), real entry, same legs."""
    from skip_oct_study import bought

    gs = [c["g"] for c in segs_from]
    out = []
    for c, r in bought():
        if r.get("time_stop"):
            continue
        lg = legs(c.at, c.g)
        e = c.at(r["fill_t"])
        if lg is None or not e:
            continue
        p30, p32, p302 = lg
        held = p30 >= HOLD_X * GRAD_PRICE_SOL
        i = max(0, bisect.bisect_right(gs, c.g) - 1)
        out.append({"mint": c.mint, "set": c.set, "g": c.g, "held": held, "r": p302 / p32,
                    "hyb": 0.0 if held else (p32 - p302) / e * 100, "seg": segs_from[i]["seg"]})
    out.sort(key=lambda c: c["g"])
    return out


# ---------------------------------------------------------------- the signal and the rule

def decide(hist: list[dict], coins: list[dict], sig: str, k: int, reset: bool = False) -> list[bool]:
    """For each coin: True = the hybrid, False = the 300 s sale, from the last k graduations of `hist` resolved by
    the coin's decision second (g_j + 302 <= g_i + 30)."""
    gs = [h["g"] for h in hist]
    out = []
    for c in coins:
        n = bisect.bisect_right(gs, c["g"] + HOLD_AT - SALE_S - DELAY)
        win = hist[max(0, n - k):n]
        if reset:
            win = [h for h in win if h["seg"] == c["seg"]]
        if len(win) < k:
            out.append(True)
        elif sig == "M":
            out.append(st.median(h["r"] for h in win) <= 1.0)
        else:
            out.append(st.mean(h["hyb"] for h in win) >= 0.0)
    return out


def adaptive(coins: list[dict], use: list[bool]) -> list[float]:
    return [c["hyb"] if u else 0.0 for c, u in zip(coins, use)]


# ---------------------------------------------------------------- days, bootstrap, autocorrelation

def day(c: dict) -> str:
    return time.strftime("%m-%d", time.gmtime(c["g"]))


def merged_days(coins: list[dict]) -> list[list[int]]:
    """Index groups by UTC date, small days merged (see the design)."""
    groups: list[list[int]] = []
    for i, c in enumerate(coins):
        if groups and day(coins[groups[-1][-1]]) == day(c) and coins[groups[-1][-1]]["seg"] == c["seg"]:
            groups[-1].append(i)
        else:
            groups.append([i])
    while len(groups) > 1:
        small = [j for j, gr in enumerate(groups) if len(gr) < MIN_DAY]
        if not small:
            break
        j = min(small, key=lambda q: len(groups[q]))
        seg = coins[groups[j][0]]["seg"]
        prev_ok = j > 0 and coins[groups[j - 1][-1]]["seg"] == seg
        next_ok = j + 1 < len(groups) and coins[groups[j + 1][0]]["seg"] == seg
        if prev_ok:
            t = j - 1
        elif next_ok:
            t = j + 1
        elif j == 0:
            t = 1
        elif j == len(groups) - 1:
            t = j - 1
        else:
            gap_p = coins[groups[j][0]]["g"] - coins[groups[j - 1][-1]]["g"]
            gap_n = coins[groups[j + 1][0]]["g"] - coins[groups[j][-1]]["g"]
            t = j - 1 if gap_p <= gap_n else j + 1
        a, b = sorted((j, t))
        groups[a:b + 1] = [groups[a] + groups[b]]
    return groups


def label(coins: list[dict], gr: list[int]) -> str:
    a, b = day(coins[gr[0]]), day(coins[gr[-1]])
    return a if a == b else f"{a}..{b[3:]}"


def boot_day(d: list[float], groups: list[list[int]], rng: random.Random) -> tuple[float, float]:
    sums = [(sum(d[i] for i in gr), len(gr)) for gr in groups]
    ms = []
    for _ in range(BOOT):
        pick = rng.choices(sums, k=len(sums))
        ms.append(sum(s for s, _ in pick) / sum(n for _, n in pick))
    ms.sort()
    return ms[int(0.05 * BOOT)], ms[int(0.95 * BOOT) - 1]


def boot_coin(d: list[float], rng: random.Random) -> tuple[float, float]:
    ms = sorted(st.mean(rng.choices(d, k=len(d))) for _ in range(BOOT))
    return ms[int(0.05 * BOOT)], ms[int(0.95 * BOOT) - 1]


def pearson(a: list[float], b: list[float]) -> float:
    ma, mb = st.mean(a), st.mean(b)
    num = sum((x - ma) * (y - mb) for x, y in zip(a, b))
    den = (sum((x - ma) ** 2 for x in a) * sum((y - mb) ** 2 for y in b)) ** 0.5
    return num / den if den else float("nan")


def lag1(vals: list[float], pairs: list[tuple[int, int]], rng: random.Random) -> tuple[float, float, int]:
    """Lag-1 correlation over the given (earlier, later) index pairs; one-sided permutation p (values shuffled)."""
    if len(pairs) < 3:
        return float("nan"), float("nan"), len(pairs)
    r = pearson([vals[i] for i, _ in pairs], [vals[j] for _, j in pairs])
    hit, v = 0, list(vals)
    for _ in range(PERM):
        rng.shuffle(v)
        if pearson([v[i] for i, _ in pairs], [v[j] for _, j in pairs]) >= r:
            hit += 1
    return r, (hit + 1) / (PERM + 1), len(pairs)


# ---------------------------------------------------------------- report

def mean(xs: list[float]) -> float:
    return st.mean(xs) if xs else float("nan")


def oracle(coins: list[dict]) -> float:
    groups = merged_days(coins)
    return sum(max(0.0, sum(coins[i]["hyb"] for i in gr)) for gr in groups) / len(coins)


def evaluate(hist: list[dict], coins: list[dict], train_n: int, chosen: dict | None, title: str,
             reset: bool = False, verbose: bool = True) -> dict:
    """Score always-300 / always-hybrid / the six adaptive cells / the oracle on TRAIN = coins[:train_n] and
    TEST = coins[train_n:]; choose K on TRAIN unless `chosen` is given. Returns the chosen K by signal."""
    rng = random.Random(SEED)
    tr, te = coins[:train_n], coins[train_n:]
    cells = {(s, k): adaptive(coins, decide(hist, coins, s, k, reset)) for s in SIGNALS for k in KS}
    if chosen is None:
        chosen = {s: max(KS, key=lambda k: (round(mean(cells[(s, k)][:train_n]), 9), k)) for s in SIGNALS}
    hyb = [c["hyb"] for c in coins]
    groups = merged_days(te)
    print(f"\n== {title}: TRAIN {len(tr)} coins ({day(tr[0])} .. {day(tr[-1])}), TEST {len(te)} "
          f"({day(te[0])} .. {day(te[-1])}); TEST days for the bootstrap: "
          + ", ".join(f"{label(te, gr)} ({len(gr)})" for gr in groups))
    print("   rule                     TRAIN    TEST   TEST minus always-hybrid [90% by day] [by coin]   "
          "minus always-300 [by day]   on hybrid")
    rows = [("always-300", [0.0] * len(coins), [False] * len(coins)),
            ("always-hybrid", hyb, [True] * len(coins))]
    for s in SIGNALS:
        for k in KS:
            tag = " *" if chosen[s] == k else "  "
            use = decide(hist, coins, s, k, reset)
            rows.append((f"adaptive {s} K={k:<3}{tag}", cells[(s, k)], use))
    for name, pts, use in rows:
        d = [p - h for p, h in zip(pts[train_n:], hyb[train_n:])]
        lo, hi = boot_day(d, groups, rng)
        clo, chi = boot_coin(d, rng)
        d0 = pts[train_n:]
        lo0, hi0 = boot_day(d0, groups, rng)
        print(f"   {name:<22} {mean(pts[:train_n]):+7.1f} {mean(pts[train_n:]):+7.1f}   {mean(d):+6.1f} "
              f"[{lo:+6.1f}, {hi:+6.1f}] [{clo:+5.1f}, {chi:+5.1f}]   {mean(d0):+6.1f} [{lo0:+6.1f}, {hi0:+6.1f}]"
              f"   {sum(use[train_n:]) / len(te):5.0%}")
    print(f"   oracle (best exit a day)  {oracle(tr):+7.1f} {oracle(te):+7.1f}")
    if verbose:
        best = {s: cells[(s, chosen[s])] for s in SIGNALS}
        uses = {s: decide(hist, coins, s, chosen[s], reset) for s in SIGNALS}
        print(f"   by TEST day: n, always-hybrid, adaptive M K={chosen['M']} (share on hybrid), adaptive G "
              f"K={chosen['G']} (share), oracle")
        for gr in groups:
            idx = [train_n + i for i in gr]
            h = mean([hyb[i] for i in idx])
            print(f"     {label(te, gr):<9} {len(gr):4d} {h:+7.1f}   M {mean([best['M'][i] for i in idx]):+7.1f} "
                  f"({mean([uses['M'][i] for i in idx]):4.0%})   G {mean([best['G'][i] for i in idx]):+7.1f} "
                  f"({mean([uses['G'][i] for i in idx]):4.0%})   {max(0.0, h):+7.1f}")
    return chosen


def main() -> None:
    coins, why = load_all()
    ev = coins[WARMUP:]
    train_n = len(ev) // 3
    print(f"== population A: {len(coins)} SOL-paired buyback graduations, 60 s+ on the curve; left out: "
          + ", ".join(f"{k} {v}" for k, v in sorted(why.items())))
    for s in SETS:
        cs = [c for c in coins if c["set"] == Path(s).name]
        if cs:
            print(f"   {Path(s).name:<14} {len(cs):4d}  {time.strftime('%m-%d %H:%M', time.gmtime(cs[0]['g']))} .. "
                  f"{time.strftime('%m-%d %H:%M', time.gmtime(cs[-1]['g']))}")
    print(f"   stretches (3 h+ gaps): " + ", ".join(
        f"{time.strftime('%m-%d %H:%M', time.gmtime(min(c['g'] for c in coins if c['seg'] == s)))} .. "
        f"{time.strftime('%m-%d %H:%M', time.gmtime(max(c['g'] for c in coins if c['seg'] == s)))} "
        f"({sum(c['seg'] == s for c in coins)})" for s in sorted({c['seg'] for c in coins})))
    print(f"   history only: the first {WARMUP} (to {time.strftime('%m-%d %H:%M', time.gmtime(coins[WARMUP - 1]['g']))});"
          f" TRAIN/TEST cut at {time.strftime('%m-%d %H:%M', time.gmtime(ev[train_n]['g']))}")

    # the daily series and persistence
    rng = random.Random(SEED)
    print("\n== the hybrid's gain by UTC day, population A (points a trade vs the 300 s sale, entry 0.9x GRAD): "
          "date, n, mean, median x302/x32, sold at g+30")
    for dd in sorted({day(c) for c in coins}):
        cs = [c for c in coins if day(c) == dd]
        print(f"   {dd}  {len(cs):4d}  {mean([c['hyb'] for c in cs]):+7.1f}  {st.median(c['r'] for c in cs):6.3f}  "
              f"{sum(not c['held'] for c in cs) / len(cs):4.0%}")
    groups = merged_days(coins)
    dm = [mean([coins[i]["hyb"] for i in gr]) for gr in groups]
    r, p, n = lag1(dm, [(i, i + 1) for i in range(len(dm) - 1)], rng)
    print("   merged days: " + ", ".join(f"{label(coins, gr)} {len(gr)} {m:+.1f}" for gr, m in zip(groups, dm)))
    print(f"   lag-1 autocorrelation of the daily mean: r = {r:+.2f} over {n} pairs of consecutive days "
          f"(permutation p = {p:.3f}, one-sided)")
    blocks: dict[int, list[float]] = {}
    for c in coins:
        blocks.setdefault(int(c["g"] // BLOCK_S), []).append(c["hyb"])
    keys = sorted(b for b, v in blocks.items() if len(v) >= MIN_BLOCK)
    bm = [mean(blocks[b]) for b in keys]
    pairs = [(i, i + 1) for i in range(len(keys) - 1) if keys[i + 1] == keys[i] + 1]
    r, p, n = lag1(bm, pairs, rng)
    print(f"   6-h UTC blocks ({len(keys)} with {MIN_BLOCK}+ coins): lag-1 r = {r:+.2f} over {n} adjacent pairs "
          f"(p = {p:.3f}); block means " + " ".join(f"{m:+.0f}" for m in bm))
    for k in KS:
        km = [mean([c["hyb"] for c in coins[i:i + k]]) for i in range(0, len(coins) - k + 1, k)]
        r, p, n = lag1(km, [(i, i + 1) for i in range(len(km) - 1)], rng)
        print(f"   consecutive blocks of {k} coins: lag-1 r = {r:+.2f} over {n} pairs (p = {p:.3f})")

    # the walk-forward
    chosen = evaluate(coins, ev, train_n, None, "population A, walk-forward (K chosen on TRAIN, * = chosen)")
    print(f"   chosen on TRAIN: M K={chosen['M']}, G K={chosen['G']}")

    # the bot's coins
    bot = bot_coins(coins)
    cut = ev[train_n]["g"]
    bn = sum(c["g"] < cut for c in bot)
    print(f"\n== population B, the bot's buys ({len(bot)} coins, real entries); hybrid by set: "
          + ", ".join(f"{s} {sum(c['set'] == s for c in bot)} {mean([c['hyb'] for c in bot if c['set'] == s]):+.1f}"
                      for s in ("cliff", "cliff_oct6", "cliff_oct7")))
    if 0 < bn < len(bot):
        evaluate(coins, bot, bn, chosen, "population B, same cut, K from A's TRAIN")

    # checks
    evaluate(coins, ev, train_n, None, "check (a): the window resets at 3 h+ gaps", reset=True, verbose=False)
    nopg, _ = load_all(SETS[:-1])
    ev2 = nopg[WARMUP:]
    evaluate(nopg, ev2, len(ev2) // 3, None, "check (b): without data/postgrad_fresh", verbose=False)


if __name__ == "__main__":
    main()
