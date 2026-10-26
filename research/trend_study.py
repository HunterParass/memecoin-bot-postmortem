"""Trend following on SOL, BTC and ETH: hold the coin while its daily price is in an uptrend, USDC otherwise. Does
the timing add anything beyond the exposure it carries, at Solana DEX costs? (Oct 26;
research/BEYOND_MEMECOINS_OCT26.md, candidate "trend")

MECHANISM (published): time-series momentum in large coins over days to weeks, from slow-moving capital and herding
(Han, Kang & Ryu; Liu & Tsyvinski; Quantpedia's BTC 10-50 day highs out of sample 2022-24). Who pays: late buyers in
an uptrend and late sellers in a crash; the trend follower is mostly paid by avoiding the long declines. The
documented benefit is a smaller drawdown more than a higher return, so the test is the timing itself.

DATA: Binance spot 1-hour candles (data.binance.vision) BTCUSDT, ETHUSDT, SOLUSDT, Jan 2020 - Sep 2026; the daily
price is the 00:00 UTC open.

THE RULE FAMILY (long or flat, decided on day d's 00:00 price, held from that price to the next day's):
  SMA N:      in while the price is above its N-day simple average, N in {10, 20, 50, 100, 200};
  BREAKOUT N: in from a close at the N-day high until a close at the N/2-day low, N in {20, 50}: 7 versions.
COSTS: 0.10% a round trip (Jupiter), charged on the days the position switches; stress 0.80% (Kraken maker).
MEASURED: each coin's daily strategy return r_s against the coin's own r_c: r_s = alpha + beta x r_c + noise.
  alpha is what the timing earned beyond holding the coin a fixed fraction (beta) of the time. Pooled: the three
  coins' daily alphas averaged (each coin's alpha series = r_s - beta x r_c with that coin's beta).
PRE-REGISTERED (written before any result was read, Oct 26):
  TRAIN  Jan 2020 - Dec 2023 (SOL from Sep 2020; a 200-day warm-up inside the data): all 7 versions; the pick is the
         highest pooled alpha a day after costs, frozen in FROZEN.
  TEST   Jan 2024 - Sep 2026, read once with TEST's own betas: EDGE if the pooled daily alpha's 95% interval
         (resampling whole calendar weeks) is above 0; otherwise NO EDGE.
  After the verdict, deciding nothing: the other versions, the return and worst drawdown against holding, trades a
  year, the best weeks' share.

  python research/trend_study.py --train | --test

RESULTS (run Oct 26; FROZEN written before --test ran; nothing committed, per the task)
  TRAIN (2020-2023), 7 versions at 0.10%: pooled alpha +6 to +13 bps a day; three with intervals above 0 (SMA 50
  +13.0 [+2.6, +23.3], SMA 200, BREAKOUT 20). Pick SMA 50 (+48% a year): in the coin ~50% of days, beta ~0.5,
  worst drawdowns -57% to -69% against holding's -77% to -96%.
  TEST (Jan 2024 - Sep 2026), frozen SMA 50: pooled alpha +5.35 bps [-3.01, +13.68] a day = +19.5% a year
  [-11.0, +49.9] -> NO EDGE. SOL +1.5% a year (return +12% vs holding +17%, drawdown -59% vs -76%); BTC +17.4%
  (+126% vs +98%; -26% vs -53%); ETH +39.7% (+220% vs +17%; -37% vs -68%). 15-24 switches a year. At 0.80%
  +12.3% a year [-18, +43]. The best 5 weeks hold 95% of the alpha (crashes sat out).
  After the verdict, deciding nothing: all 7 versions positive on TEST (+4.9% to +19.5% a year), none with an
  interval above 0.
  What it means: as published, trend timing cut the worst drawdown of holding by a fifth (SOL) to a half (BTC) at
  a similar return; its extra return can't be told from zero in 2.75 years, and it comes from a handful of crash
  weeks. A way to hold SOL/BTC/ETH more safely if the owner wants them, not a profit engine. Variants tried: 7.
"""

from __future__ import annotations

import argparse
import sys

import numpy as np

sys.path.insert(0, "research")
from beyond_common import ci_str, concentration, load_spot, ts, week_ci  # noqa: E402

COINS = ("SOLUSDT", "BTCUSDT", "ETHUSDT")
TRAIN = (ts(2020), ts(2024))
TEST = (ts(2024), ts(2026, 10))
COST, STRESS = 0.0010, 0.0080
VERSIONS = [("SMA", n) for n in (10, 20, 50, 100, 200)] + [("BREAKOUT", n) for n in (20, 50)]
FROZEN: tuple[str, int] | None = ("SMA", 50)   # TRAIN's pick (Oct 26)


def daily(sym: str):
    a = load_spot(sym, "1h")
    t, o = a[:, 0], a[:, 1]
    m = (t % 86400) == 0
    return t[m], o[m]


def positions(p: np.ndarray, kind: str, n: int) -> np.ndarray:
    """pos[d] = 1 if in the coin from day d's price to day d+1's, decided on prices up to day d."""
    pos = np.zeros(len(p))
    if kind == "SMA":
        cs = np.cumsum(np.insert(p, 0, 0))
        for d in range(n, len(p)):
            pos[d] = 1.0 if p[d] > (cs[d + 1] - cs[d + 1 - n]) / n else 0.0
    else:
        inn = 0.0
        for d in range(n, len(p)):
            hi, lo = p[d - n:d].max(), p[d - n // 2:d].min()
            if inn == 0 and p[d] >= hi:
                inn = 1.0
            elif inn == 1 and p[d] <= lo:
                inn = 0.0
            pos[d] = inn
    return pos


def coin_series(sym: str, kind: str, n: int, lo: float, hi: float, cost: float):
    t, p = daily(sym)
    pos = positions(p, kind, n)
    rc = p[1:] / p[:-1] - 1
    ok = (t[1:] - t[:-1]) == 86400
    sw = np.abs(np.diff(np.insert(pos, 0, 0)))[:-1]      # a switch on day d costs half a round trip
    rs = pos[:-1] * rc - sw * cost / 2
    m = ok & (t[:-1] >= lo) & (t[1:] < hi) & (np.arange(len(rc)) >= 200)
    return t[:-1][m], rs[m], rc[m], pos[:-1][m], sw[m]


def pooled(kind, n, lo, hi, cost=COST):
    tt, aa, info = [], [], {}
    for s in COINS:
        t, rs, rc, pos, sw = coin_series(s, kind, n, lo, hi, cost)
        if len(t) < 100:
            continue
        b = np.polyfit(rc, rs, 1)[0]
        alpha = rs - b * rc
        tt.append(t)
        aa.append(alpha)
        eq, hold = np.cumprod(1 + rs), np.cumprod(1 + rc)
        dd = lambda x: (x / np.maximum.accumulate(x) - 1).min()  # noqa: E731
        info[s] = {"beta": b, "alpha": alpha.mean(), "ret": eq[-1] - 1, "hold": hold[-1] - 1, "dd": dd(eq),
                   "dd_hold": dd(hold), "in": pos.mean(), "switches_yr": sw.sum() / (len(t) / 365)}
    return np.concatenate(tt), np.concatenate(aa), info


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--train", action="store_true")
    ap.add_argument("--test", action="store_true")
    a = ap.parse_args()
    if a.train:
        res = []
        print(f"TRAIN (Jan 2020 - Dec 2023), pooled daily alpha after {COST * 100:.2f}% a round trip:")
        for kind, n in VERSIONS:
            t, al, info = pooled(kind, n, *TRAIN)
            ci = week_ci(t, al)
            res.append((ci[0], (kind, n)))
            print(f"   {kind} {n:3d}: alpha {ci_str(ci, 1e4, ' bps')} a day = {ci[0] * 365 * 100:+.0f}% a year; "
                  + "; ".join(f"{s[:3]} in {v['in']:.0%} beta {v['beta']:.2f} ret {v['ret']:+.0%} (hold "
                              f"{v['hold']:+.0%}) dd {v['dd']:.0%} ({v['dd_hold']:.0%})" for s, v in info.items()))
        print(f"PICK: {max(res)[1]}")
        return
    if a.test:
        assert FROZEN is not None
        kind, n = FROZEN
        t, al, info = pooled(kind, n, *TEST)
        ci = week_ci(t, al)
        print(f"TEST (Jan 2024 - Sep 2026), frozen {kind} {n}: pooled alpha {ci_str(ci, 1e4, ' bps')} a day = "
              f"{ci[0] * 365 * 100:+.1f}% a year [{ci[1] * 365 * 100:+.1f}, {ci[2] * 365 * 100:+.1f}] -> "
              f"{'EDGE' if ci[1] > 0 else 'NO EDGE'}")
        for s, v in info.items():
            print(f"   {s}: in the coin {v['in']:.0%} of days, beta {v['beta']:.2f}, alpha "
                  f"{v['alpha'] * 365 * 100:+.1f}% a year; return {v['ret']:+.0%} (holding {v['hold']:+.0%}), "
                  f"worst drawdown {v['dd']:.0%} (holding {v['dd_hold']:.0%}); {v['switches_yr']:.0f} switches a year")
        t2, al2, _ = pooled(kind, n, *TEST, cost=STRESS)
        c2 = week_ci(t2, al2)
        print(f"   at {STRESS * 100:.2f}%: alpha {c2[0] * 365 * 100:+.1f}% a year [{c2[1] * 365 * 100:+.1f}, "
              f"{c2[2] * 365 * 100:+.1f}]")
        c = concentration(t, al)
        print(f"   best 5 weeks' share of the total alpha: {c['share_top']:.0%}")
        print("AFTER THE VERDICT, deciding nothing: every version on TEST")
        for k2, n2 in VERSIONS:
            tt, aa, _ = pooled(k2, n2, *TEST)
            cc = week_ci(tt, aa)
            print(f"   {k2} {n2:3d}: alpha {cc[0] * 365 * 100:+.1f}% a year [{cc[1] * 365 * 100:+.1f}, "
                  f"{cc[2] * 365 * 100:+.1f}]")


if __name__ == "__main__":
    main()
