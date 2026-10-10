"""Is the hybrid exit's (30 s, 1.1x) a robust choice or a lucky cell? October graduates, 1-second candles (Oct 10).

Ideas #265 runs in paper now: 30 s after graduation the bot looks at the price and sells unless the coin is already at
1.1x the nominal graduation price (GRAD_PRICE_SOL), else it holds to the normal sale 300 s after graduation
(memebot/portfolio/exits.py; boost_hybrid_at_s / boost_hybrid_hold_x). On the bot's own 317 coins the plain sale at
g+15 made +17 points a trade over the 300 s sale and the hybrid +10. On October's 1-second candles the hybrid was ahead
on all three sets (+3.8 / +5.8 / +5.8) and a plain early sale -1.0 / +11.8 / +12.0. This checks whether 30 s and 1.1x
came from a flat plateau or a peak, on the coins the bot's full rule buys (research/skip_oct_study.bought(): V4 of
research/longwin_study.py, three sets cliff (~Oct 1-5), cliff_oct6, cliff_oct7; coins sold by the time stop are left
out). (research/exit_timing_study.py is a different, older study: fixed sale times of 150-400 s, Ideas #210.)

Fixed before any result was computed:

  rules    hybrid (H, X): look at the close of second g+H; if it is >= X x GRAD_PRICE_SOL hold to the 300 s sale, else
           sell. H in 15 / 20 / 30 / 45 / 60 s, X in 1.0 / 1.05 / 1.1 / 1.2 / 1.3 (25 cells). Plain sales at
           g+5 / 15 / 30 / 60 s (4 rules). 29 rules in all.
  fill     every sale (the early ones and the 300 s sale they are scored against) fills at the close D seconds after
           the decision second; D = 2 s (the bot's TICK_DELAY_S), D = 1 s shown as a check, not chosen from.
  metric   points of the trade = (sale price - the 300 s sale's price) / entry price x 100 per coin (0 for a coin
           the hybrid holds); entry = the close at the replay's fill. Mean and median, a bootstrap 90% interval of the
           mean (coins resampled, 5000 draws, seed 1), share of coins sold early, and of the jackpots (300 s sale
           >= 3x the entry) how many the rule keeps (holds to 300 s).
  walk-fwd primary: on each set pick the rule with the best mean (all 29), then report it on the other two sets
           next to (30 s, 1.1x) on the same coins, with the paired difference (picked minus fixed) and its bootstrap
           90% interval. Secondary: the same with the 25 hybrid cells only, and in time order (pick on cliff, test on
           cliff_oct6; pick on cliff + cliff_oct6, test on cliff_oct7). The fixed choice (30 s, 1.1x) is reported on
           every set.
  verdict  a cell "beats (30 s, 1.1x) by more than noise" only if its out-of-sample paired difference has a 90%
           interval above 0. "Near the robust optimum": (30 s, 1.1x)'s worst-set mean is within the noise (the
           paired 90% interval covers 0, pooled) of the cell with the best worst-set mean.
  slide    the price at g+0 / 15 / 30 / 60 / 120 / 180 / 240 / 300 s as x GRAD_PRICE_SOL, median and mean, by set.
  level    the hybrid on the coin's own graduation price (its last curve close, Coin.gp) instead of GRAD_PRICE_SOL:
           the coins whose decision changes at (30 s, 1.1x) and the change in the mean, and the largest change in
           any cell's pooled mean.

Result (Oct 10; 270 coins: cliff 157, cliff_oct6 75, cliff_oct7 38; the 300 s sale makes +20.6% / +1.2% / -4.2% a
trade; 6 jackpots, all on cliff). The slide: the median coin is at 1.00x at g, peaks ~1.03-1.05x at g+15 (cliff_oct7
already 0.97x), is back to 1.00x by g+60 and 0.94x at g+300 (cliff 0.99, cliff_oct6 0.95, cliff_oct7 0.80); the
cliff mean climbs to 1.09x on its jackpots. At g+30 a third of coins are at 1.1x+ (37% / 32% / 21%).
(30 s, 1.1x): +3.3 / +6.1 / +5.2 points a trade, pooled +4.4 [90% -0.2, +8.6], sells 67%, keeps 5 of 6 jackpots.
The surface tilts one way on every set: an earlier look (15-20 s) and a higher bar (1.2-1.3x) are worth ~2 points
more (15 s, 1.1x: +4.5 / +11.4 / +5.8, pooled +6.6, +2.2 [-0.2, +4.6] paired over the fixed); 45-60 s looks are worse
(-2 .. +3). (30 s, 1.1x) ranks 7th of 25 by worst-set mean, within the noise of the 1st (15 s, 1.05x: +2.2 [-0.9,
+5.6]). Walk-forward: no pick beats the fixed choice on the held-out sets beyond noise (picked on cliff: 15 s 1.05x,
+2.4 [-1.8, +6.6]; on cliff_oct6 or cliff_oct7: a plain sale at 5 s, -3.2 and -0.9, because a plain sale loses on
cliff's jackpots (-2.7); in time order +2.7 [-2.1, +7.6] and -1.1 [-6.1, +3.4]). A plain sale wins big on cliff_oct6
and cliff_oct7 (+13-16) and loses on cliff (-0.3 at 15 s): the hybrid is never far behind the better one. A 1 s
delay moves no cell more than ~1 point. The coin's own graduation price (always at or under nominal, 40 coins under
0.95x) holds 15 more coins at (30 s, 1.1x) and costs -1.4 [-2.6, -0.3] points: keep the nominal level. Graduates only.

  python research/hybrid_exit_study.py           # reads data/longwin and the data/cliff* sets; no download
"""

from __future__ import annotations

import random
import statistics as st
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import longwin_study as lw  # noqa: E402
from skip_oct_study import bought  # noqa: E402
from memebot.strategy.boost import GRAD_PRICE_SOL  # noqa: E402

HOLDS, LEVELS, PLAIN = (15, 20, 30, 45, 60), (1.0, 1.05, 1.1, 1.2, 1.3), (5, 15, 30, 60)
FIXED = ("hyb", 30, 1.1)
SALE_S, DELAY, DELAY_CHECK = 300, 2, 1
JACKPOT_X = 3.0
PATH_S = (0, 15, 30, 60, 120, 180, 240, 300)
SETS = ("cliff", "cliff_oct6", "cliff_oct7")
BOOT, SEED = 5000, 1
RULES = [("hyb", h, x) for h in HOLDS for x in LEVELS] + [("plain", t, None) for t in PLAIN]


def name(rule: tuple) -> str:
    kind, t, x = rule
    return f"{t}s<{x:g}x" if kind == "hyb" else f"plain {t}s"


def score(c: lw.Coin, r: dict, rule: tuple, delay: int, level: str = "nominal") -> tuple[float, bool]:
    """(points vs the 300 s sale, sold early?) for one coin under one rule."""
    e, g = c.at(r["fill_t"]), c.g
    base = c.at(g + SALE_S + delay)
    kind, t, x = rule
    if kind == "hyb":
        ref = GRAD_PRICE_SOL if level == "nominal" else c.gp
        if c.at(g + t) >= x * ref:
            return 0.0, False
    return (c.at(g + t + delay) - base) / e * 100, True


def boot(xs: list[float], rng: random.Random) -> tuple[float, float]:
    ms = sorted(st.mean(rng.choices(xs, k=len(xs))) for _ in range(BOOT))
    return ms[int(0.05 * BOOT)], ms[int(0.95 * BOOT) - 1]


def table(coins: list, delay: int, level: str = "nominal") -> dict:
    """{rule: [(points, sold early), ...]} in coin order."""
    return {rule: [score(c, r, rule, delay, level) for c, r in coins] for rule in RULES}


def describe(rule: tuple, rows: list, jack: list[bool], rng: random.Random) -> str:
    pts = [p for p, _ in rows]
    lo, hi = boot(pts, rng)
    sold = sum(s for _, s in rows)
    kept = sum(j and not s for (_, s), j in zip(rows, jack))
    return (f"{name(rule):>11} {len(pts):4d} {st.mean(pts):+7.1f} {st.median(pts):+7.1f}  [{lo:+6.1f}, {hi:+6.1f}]"
            f"  {sold / len(rows):5.0%}   {kept}/{sum(jack)}")


def paired(a: list, b: list, rng: random.Random) -> tuple[float, float, float]:
    d = [x - y for (x, _), (y, _) in zip(a, b)]
    lo, hi = boot(d, rng)
    return st.mean(d), lo, hi


def grid_print(res: dict, idx: list[int], label: str) -> None:
    print(f"   {label}: mean points a trade (rows hold time, columns threshold x GRAD_PRICE_SOL)")
    print("          " + "".join(f"{x:>8g}x" for x in LEVELS))
    for h in HOLDS:
        print(f"     {h:>3} s " + "".join(f"{st.mean(res[('hyb', h, x)][i][0] for i in idx):+9.1f}" for x in LEVELS))
    print("     plain " + "  ".join(f"{t}s {st.mean(res[('plain', t, None)][i][0] for i in idx):+.1f}" for t in PLAIN))


def main() -> None:
    coins = [(c, r) for c, r in bought() if not r.get("time_stop")]
    by_set = {s: [i for i, (c, _) in enumerate(coins) if c.set == s] for s in SETS}
    every = list(range(len(coins)))
    jack = [c.at(c.g + SALE_S + DELAY) / c.at(r["fill_t"]) >= JACKPOT_X for c, r in coins]
    res = table(coins, DELAY)
    rng = random.Random(SEED)
    base = [c.at(c.g + SALE_S + DELAY) / c.at(r["fill_t"]) - 1 for c, r in coins]
    print(f"== {len(coins)} October graduates the bot's rule buys, time stops left out; "
          + ", ".join(f"{s} {len(by_set[s])}" for s in SETS))
    for s, idx in [*by_set.items(), ("all three", every)]:
        b = [base[i] for i in idx]
        print(f"   {s}: the 300 s sale makes mean {st.mean(b):+.1%}, median {st.median(b):+.1%}; "
              f"{sum(jack[i] for i in idx)} jackpots (3x+ at 300 s)")

    print("\n== the slide: price after graduation as x GRAD_PRICE_SOL, median / mean")
    print("   " + " " * 11 + "".join(f"{t:>12d}s" for t in PATH_S))
    for s, idx in [*by_set.items(), ("all three", every)]:
        cells = []
        for t in PATH_S:
            v = [coins[i][0].at(coins[i][0].g + t) / GRAD_PRICE_SOL for i in idx]
            cells.append(f"{st.median(v):6.2f}/{st.mean(v):<6.2f}")
        print(f"   {s:<11}" + "".join(f"{x:>13}" for x in cells))
    for s, idx in [*by_set.items(), ("all three", every)]:
        a30 = [coins[i][0].at(coins[i][0].g + 30) / GRAD_PRICE_SOL for i in idx]
        print(f"   {s}: at g+30 {sum(x >= 1.1 for x in a30) / len(a30):.0%} of coins at 1.1x+, "
              f"{sum(x >= 1.0 for x in a30) / len(a30):.0%} at 1.0x+")

    print(f"\n== grids, points a trade vs the 300 s sale (sale delay {DELAY} s)")
    for s, idx in [*by_set.items(), ("all three", every)]:
        grid_print(res, idx, s)

    print("\n== every rule, pooled: rule, n, mean, median, bootstrap 90% of the mean, sold early, jackpots kept")
    for rule in RULES:
        print("   " + describe(rule, res[rule], jack, rng))
    print("   the fixed choice (30 s, 1.1x) by set:")
    for s, idx in by_set.items():
        print(f"   {s:<11}" + describe(FIXED, [res[FIXED][i] for i in idx], [jack[i] for i in idx], rng))
    print("   plain 15 s by set:")
    for s, idx in by_set.items():
        r15 = ("plain", 15, None)
        print(f"   {s:<11}" + describe(r15, [res[r15][i] for i in idx], [jack[i] for i in idx], rng))

    def walk(pool: list, train: list[int], test: list[int], label: str) -> None:
        best = max(pool, key=lambda q: st.mean(res[q][i][0] for i in train))
        a = [res[best][i] for i in test]
        f = [res[FIXED][i] for i in test]
        d, lo, hi = paired(a, f, rng)
        print(f"   {label:<34} picks {name(best):>11} (in-sample {st.mean(res[best][i][0] for i in train):+5.1f}, "
              f"fixed {st.mean(res[FIXED][i][0] for i in train):+5.1f}); out of sample "
              f"{st.mean(p for p, _ in a):+5.1f} vs fixed {st.mean(p for p, _ in f):+5.1f}: "
              f"{d:+5.1f} [{lo:+.1f}, {hi:+.1f}]")

    print("\n== walk-forward: best mean on one set, scored on the others (paired difference vs (30 s, 1.1x), 90%)")
    hyb = [q for q in RULES if q[0] == "hyb"]
    for pool, tag in ((RULES, "all 29"), (hyb, "hybrids only")):
        for s in SETS:
            rest = [i for i in every if coins[i][0].set != s]
            walk(pool, by_set[s], rest, f"[{tag}] pick on {s}, test on the others")
            for o in SETS:
                if o != s:
                    walk(pool, by_set[s], by_set[o], f"[{tag}]   ... test on {o} alone")
        walk(pool, by_set["cliff"], by_set["cliff_oct6"], f"[{tag}] in time: cliff -> oct6")
        walk(pool, by_set["cliff"] + by_set["cliff_oct6"], by_set["cliff_oct7"], f"[{tag}] in time: cliff+oct6 -> oct7")

    print("\n== robustness: hybrid cells by worst-set mean (the mean on each set; pooled paired difference vs fixed)")
    ranked = sorted(hyb, key=lambda q: -min(st.mean(res[q][i][0] for i in by_set[s]) for s in SETS))
    for q in ranked[:8] + ([FIXED] if FIXED not in ranked[:8] else []):
        per = [st.mean(res[q][i][0] for i in by_set[s]) for s in SETS]
        d, lo, hi = paired(res[q], res[FIXED], rng)
        print(f"   {name(q):>11} worst {min(per):+5.1f}  sets " + " / ".join(f"{x:+5.1f}" for x in per)
              + f"  pooled {st.mean(p for p, _ in res[q]):+5.1f}  vs fixed {d:+5.1f} [{lo:+.1f}, {hi:+.1f}]"
              + f"  rank {ranked.index(q) + 1}")
    for q in (("plain", 15, None), ("plain", 30, None)):
        per = [st.mean(res[q][i][0] for i in by_set[s]) for s in SETS]
        d, lo, hi = paired(res[q], res[FIXED], rng)
        print(f"   {name(q):>11} worst {min(per):+5.1f}  sets " + " / ".join(f"{x:+5.1f}" for x in per)
              + f"  pooled {st.mean(p for p, _ in res[q]):+5.1f}  vs fixed {d:+5.1f} [{lo:+.1f}, {hi:+.1f}]")

    print(f"\n== the check: sale delay {DELAY_CHECK} s instead of {DELAY} s")
    res1 = table(coins, DELAY_CHECK)
    grid_print(res1, every, "all three")
    for s, idx in by_set.items():
        print(f"   {s}: fixed {st.mean(res1[FIXED][i][0] for i in idx):+.1f}, plain 15 s "
              f"{st.mean(res1[('plain', 15, None)][i][0] for i in idx):+.1f}")

    print("\n== the coin's own graduation price (last curve close, Coin.gp) instead of GRAD_PRICE_SOL")
    gq = sorted(c.gp / GRAD_PRICE_SOL for c, _ in coins)
    print("   gp / GRAD_PRICE_SOL quantiles q05 q25 q50 q75 q95: "
          + " ".join(f"{gq[int(q * (len(gq) - 1))]:.3f}" for q in (0.05, 0.25, 0.5, 0.75, 0.95))
          + f"; under 0.95x {sum(x < 0.95 for x in gq)}, over 1.05x {sum(x > 1.05 for x in gq)}")
    resg = table(coins, DELAY, level="gp")
    flips = [i for i in every if res[FIXED][i][1] != resg[FIXED][i][1]]
    d, lo, hi = paired(resg[FIXED], res[FIXED], rng)
    print(f"   (30 s, 1.1x): {len(flips)} of {len(coins)} decisions change "
          f"({sum(resg[FIXED][i][1] for i in flips)} sold instead of held, {sum(res[FIXED][i][1] for i in flips)} "
          f"held instead of sold); mean {st.mean(p for p, _ in resg[FIXED]):+.1f} vs {st.mean(p for p, _ in res[FIXED]):+.1f}"
          f" nominal: {d:+.1f} [{lo:+.1f}, {hi:+.1f}]; jackpots kept "
          f"{sum(j and not s for (_, s), j in zip(resg[FIXED], jack))} vs "
          f"{sum(j and not s for (_, s), j in zip(res[FIXED], jack))}")
    for s, idx in by_set.items():
        print(f"   {s}: {sum(res[FIXED][i][1] != resg[FIXED][i][1] for i in idx)} changed, mean "
              f"{st.mean(resg[FIXED][i][0] for i in idx):+.1f} (own) vs {st.mean(res[FIXED][i][0] for i in idx):+.1f}")
    worst = max(hyb, key=lambda q: abs(st.mean(p for p, _ in resg[q]) - st.mean(p for p, _ in res[q])))
    nflip = max(sum(res[q][i][1] != resg[q][i][1] for i in every) for q in hyb)
    print(f"   largest change in any cell's pooled mean: {name(worst)} "
          f"{st.mean(p for p, _ in resg[worst]) - st.mean(p for p, _ in res[worst]):+.1f} points; "
          f"most decisions changed in one cell: {nflip}")


if __name__ == "__main__":
    main()
