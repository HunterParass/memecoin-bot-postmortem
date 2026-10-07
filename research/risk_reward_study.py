"""Where is the risk/reward sweet spot for BOOST: exit policy, entry filter and bet size, by jackpot rate? (Oct 7)

The question: "Low risk is low reward. Our jackpot rate should cover most of the month's risk." Which exit (and entry
filter) and which bet size balance growth against a bad month or a tripped kill switch, and how does that depend on
how often jackpots come? Builds on exit_edge_study (#261: a 30 s sale has about the same mean, a third of the spread
and no 2x+ coins; nothing beats 300 s out of sample, one marginal pass "sell at g+15 if under 1.1x graduation"),
entry_edge_study (#262: "steady" coins), bankroll_sim_study (#254) and nongrad_study (the live graduation share).

Data (local only): the corrected rule's 297 graduates (holdout_check.rule_coins on data/cliff, cliff_oct6, cliff_oct7,
cliff_oct7b: 85-97% of the nominal graduation price at the +15 s look, filled 7 s later; 1-s closes to g+305; prices
x our fill, before costs). "Steady" at the rule's own look: within 1.5% of the highest 1-s close of the 30 minutes
before it (#262's cut; data/longwin for sets 1-3, set 4's own candles, 21 of whose 53 coins reach back only 2-25 min).
The live watches (data/nongrad + watch2: 20 buys, 17 graduated; the other 3 -90 / -92 / -32% at the time stop) give
the never-graduates' share and loss only.

Method, fixed before the results except the Monte Carlo's four policies (picked after part 3, reasons below) and the
wider visibility check (added after part 1); every variant counted:
  1 pop visibility: of the coins at 2x+ / 3x+ at the 300 s sale, the share at >= 1.0-1.3x the nominal graduation price
    at g+15 / 30 / 60 (Wilson 95%); as a wider check the same on every climbed BOOST graduate of the four sets
  2 policies, 15 exits x 2 entries (every coin / steady coins only) = 30:
      P0 sell at 300 s;  P1 sell at 30 s;  P2 sell f = 25 / 50 / 75% at 30 s, the rest at 300 s (+0.0001 SOL fee);
      P3 sell at g+15 / g+30 unless the price is >= X = 1.0 / 1.05 / 1.1 / 1.2 / 1.3x the graduation price, else hold
      to 300 s. An early sale fills at the close 3 s after the decision x 0.998 (the measured fill gap, worst case)
    per set and pooled: the graduates' mean, median, sd, downside deviation (below 0), losers, 2x+; then one trade
    with the never-graduates mixed in (85% graduate; 80 / 90%) at -71% (the 3 live losses) or -88% (Jul-Sep, 0.04-0.22x
    gross), book 6.1% or realistic 4.6% costs + 0.00022 SOL a round trip and our own price impact (bankroll_sim_study
    .back_per_sol): the net mean, its sd, the expected log-growth of the bankroll per trade at bets of 1-10% of
    0.8 SOL, and the growth-optimal bet (Kelly; the fixed fee makes small bets dearer)
    walk-forward for f and (t, X): the variant with the best log-growth at a 5% bet (85%, -71%, book) on sets 1+2
    tested on 3+4 against P0 on the same coins, and the reverse; PASS = better on both test halves. Bootstrap 90%
    intervals of the pooled gains over P0; the Kelly bet's own spread (coins resampled)
  3 jackpots: 10x+ coins (11 / 14 / 17x at 300 s) at 0 / 0.1 / 0.36 / 0.7 per 100 trades, in place of ordinary
    graduates. ASSUMPTION: a jackpot behaves like one of our 10 3x+ coins (drawn at random) until the policy decides:
    kept if that coin was held, else sold at its early price. So 10x+ coins are taken as visible exactly as early as
    3x+ coins (if they show earlier, which the wider check hints, a hybrid keeps more: this is its floor). The steady
    filter is taken to keep the jackpot rate per trade (5 of the 10 3x+ coins are steady vs 40% of all coins)
  4 30 days from 0.8 SOL, 1000 runs: bankroll_sim_study's hour-block bootstrap (small-buy skip at random, 2 slots, a
    never-graduate holds its slot 2 h: 80-87 trades a day on every coin, 55 steady), the bot's sizing (bet x the
    trading account, at most 15% and 0.12 SOL, floor lowered to 0.005 SOL, 0.032 reserve, profit vault on) and the
    0.8 SOL profile's limits: kill switch 30% from the peak, daily loss limit 10%, both obeyed; every policy trades
    the same paths and jackpot draws. Policies: P0, P1, P3 g+15 under 1.1x (exit_edge's pass, chosen before this
    study) and P3 g+30 under 1.1x (the 1.1x hybrid that keeps the most jackpot; P2 is dominated in part 3 and the
    in-sample best hybrid fails the walk-forward); bets 1 / 2 / 3 / 5%; 85% graduating at book costs, 88% book, 88%
    realistic. Then the kill switch at 30 / 40 / 50% / off and the daily limit at 10 / 15% at 1-2% bets

Results (Oct 7; 297 graduates with 10 at 3x+ and none at 10x+, and 20 live buys: thin. No parameter picked here holds
out of sample, and nothing below is a proven edge):
  1 Pop visibility, our rule's coins, at >= 1.05 / 1.1 / 1.2 / 1.3x graduation (Wilson intervals +-20-30 points):
      3x+ (10)  g+15 80 / 70 / 40 / 30%   g+30 90 / 80 / 70 / 60%   g+60 90 / 90 / 80 / 80%
      2x+ (30)  g+15 77 / 63 / 43 / 20%   g+30 87 / 80 / 53 / 43%   g+60 83 / 77 / 70 / 57%
    every coin: 46 / 34 / 19 / 11% at g+15, 48 / 38 / 23 / 14% at g+30 (a 1.1x hybrid sells ~2 coins in 3). Wider
    check, 689 climbed BOOST graduates by their own 300 s price: 3x+ (23) 57 / 48 / 35 / 26% at g+15 but 83 / 78 / 70
    / 52% at g+30; all three 5x+ were at 1.3x by g+30. Pops show by g+30; g+15 misses a third to a half of them.
  2 Graduates before costs, pooled, mean / median / sd / downside dev. / losers / 2x+:
      P0 300 s            +17.1 / +5.7 / 82 / 34 / 44% / 10%     P1 30 s             +15.4 / +10.4 / 31 / 13 / 28% / 1%
      P2 50% at 30 s      +16.2 / +9.4 / 50 / 19 / 37% / 5%      P3 g+15 under 1.1x  +18.4 / +6.7 / 65 / 19 / 32% / 6%
      P3 g+30 under 1.1x  +18.3 / +5.0 / 69 / 20 / 37% / 8%      steady coins (120), P0: +23.6 / +8.3 / 88 / 31 / 39% / 12%
    One trade with the never-graduates (85% graduate, -71%, book costs, at 5%): P0 -2.5%, P1 -3.9%, P2 -3.0 to -3.7%,
    P3 -0.1 to -4.0% (1.1x: -1.4 / -1.5%). Its sd: P0 78%, P1 41%, hybrids 65-68%: the never-graduates keep half the
    spread whatever the exit. On every coin no exit grows the bankroll at any bet (Kelly 0); steady P0 +2.7%, Kelly
    4.9%. At 90% graduating P0 +1.7% (Kelly 3.8%), P1 +0.2% (0), the 1.1x hybrids +2.7-2.8% (7.7-8.9%); at 80% all
    lose 6-8%; -88% never-graduates cost ~2 more points. The ranking flips by set (net at 5%: P0 is best on set 1, P1 and
    the g+30 hybrid on set 4; sets 2-3 lose under every policy).
    Walk-forward: 0 of 6 families pass (P2, P3, any of the 15; every coin and steady). 1+2 picks g+15 >= 1.0x (3+4:
    +5.0 bp), 3+4 picks g+30 >= 1.1x (1+2: -2.8 bp). Pooled gains over P0 at 5%, 90% bootstrap: P1 -1.8 bp [-28.8,
    +25.8] (mean -1.8 points [-8.8, +5.4]); g+15 under 1.1x +7.6 [-11.1, +25.6] (+1.3 [-3.5, +5.9]); g+30 under 1.1x
    +6.6 [-10.8, +23.5] (+1.2 [-3.3, +5.5]). Steady minus choppy at P0 +10.8 points [-4.8, +27.4] (per set +13.0 /
    -4.2 / +24.1 / +36.8; it holds on set 4's 32 fully covered coins), but the 1.5% cut came from these same sets.
  3 Jackpots. Share of a 14x coin kept: P0 100%, P1 12%, P2 50% 56%, g+15 under 1.1x 73%, g+30 under 1.1x 82%. Net a
    trade at 5% / Kelly bet at 0 / 0.1 / 0.36 / 0.7 per 100 trades, book costs, every coin:
      85%  P0 -2.5 / -1.3 / +1.9 / +6.0%, Kelly 0 / 0 / 2.4 / 5.3%    g+30 under 1.1x -1.5 / -0.6 / +2.0 / +5.2%, 0 / 0 /
           3.3 / 6.3%    P1 -3.9 / -3.8 / -3.7 / -3.6%, Kelly 0 at every rate
      88%  P0 +0.0 / +1.2 / +4.4 / +8.5%, Kelly 0 / 0 / 5.4 / 8.2%    g+30 under 1.1x +1.0 / +2.0 / +4.5 / +7.8%, 3.6 /
           5.0 / 7.8 / 10.7%    P1 -1.4% at every rate
    With few jackpots a lower-spread hybrid edges P0; from ~0.36 per 100, P0 and the 1.1x hybrids are equal in mean and
    the hybrid grows a little faster at 2-5% (less spread); P1 never grows. The Kelly bet is poorly pinned: P0 at 88%
    and 0.36 per 100, 5th-95th percentile 0-14% (median 5.2%); g+30 under 1.1x 0-18% (8.5%). At ~2,600 trades a month
    0.1 per 100 is ~2.6 jackpots (7% chance of none), 0.36 ~9. October had 0 in ~349 trades (28% likely at 0.36, 9% at
    0.7); pooled with the earlier 3 in ~820, ~0.26 per 100.
  4 30 days, kill switch 30% and daily limit 10% obeyed; median SOL (kill-switch trips) at 0 / 0.1 / 0.36 / 0.7 per 100:
      85% book, every coin, 1-5%: every cell loses (best medians 0.66 / 0.67 / 0.75 / 0.94); the kill switch trips in
           77-100% of months for every policy and bet, by day 3-14
      88% book, every coin, 1%: P0 0.61 / 0.63 / 0.82 / 1.48 (99 / 98 / 85 / 57%); g+30 under 1.1x 0.62 / 0.65 / 0.95 /
           1.66 (95 / 89 / 63 / 33%); g+15 under 1.1x 0.61 / 0.64 / 0.93 / 1.57; P1 0.56-0.57 (100%) at every rate.
           At 2% g+30 0.70 / 0.76 / 1.01 / 1.50 (87-99%); at 3-5% 74-100% trips in every case
      88% realistic, every coin, 1%: g+15 under 1.1x 0.69 / 0.83 / 1.31 / 1.94 (69 / 55 / 29 / 12%); P0 0.63 / 0.69 /
           1.06 / 1.96
      88% book, steady coins only (55 trades a day), 1%: P0 1.14 / 1.31 / 1.73 / 2.31 (20 / 16 / 7 / 3%; losing months
           14 / 9 / 3 / 1%): the only setup where the kill switch rarely trips. At 85%: 0.76 / 0.89 / 1.32 / 1.87
    Why: ~2,600 trades a month at a 40-80% spread a trade make a 2% bet's month swing 40-80% of the account, so a 30%
    fall from a peak is routine even with an edge, and P1's spread is mostly never-graduates. The kill switch is a bet
    on the jackpot rate: at 0.1 per 100 it protects (88%, P0 2%: 10th percentile month 0.56 vs 0.25 with it off), at
    0.36 it costs (g+15 hybrid 2%: median 1.00 at 30% / 10% vs 1.52 at 50% / 15%, 1.61 off). At 1% the 0.005 SOL floor
    stops trading near 0.5 SOL anyway (a 40% switch trips in 0-23% of months there). The 10% daily limit fires on
    0-3 days a month at 1% (fewest with the hybrids and steady coins), 1-4.5 at 2%.
Sweet spot, in plain words:
  - At the live 85% graduation share no exit, bet or jackpot rate up to 0.36 per 100 makes the typical month positive
    on every coin. The 30 s sale is not low risk: it keeps the never-graduates' losses, gives up the jackpots and loses
    in every case. The real risk/reward knob is the bet size against the kill switch, and the jackpot rate decides it.
  - Paper now: keep 300 s. Measure the graduation share (>= 88% needed), the 10x+ rate per 100 trades (a month at
    ~2,600 trades tells 0.1 from 0.36), each 2x+ / 3x+ / 10x+ coin's price at g+15 / g+30 against graduation (does a
    g+30 hybrid keep them?), the steady / choppy line with its graduation shares, and a shadow "sell at g+30 unless
    >= 1.1x graduation".
  - First real-money month, only if paper shows >= 88% graduating: 300 s, or the g+30 hybrid if paper shows its pops
    at 1.1x by g+30; 1% a trade (risk_per_trade_pct 0.3 at the 30% sizing stop, min_position_sol 0.005); kill switch
    30% and daily limit 10% as in the profile. It bets on >= ~0.36 jackpots per 100 (median month 0.82-0.95 SOL at book
    costs, 1.06-1.33 realistic); at 0.1 per 100 it loses (0.63-0.83). 2% or a 40% kill switch only once paper shows
    >= 0.36 per 100; steady-only entry at 1% if paper confirms steady coins graduate as often and beat choppy ones.

  python research/risk_reward_study.py            # ~8 min (Monte Carlo 1000 runs a cell); --no-mc for parts 1-3 (~1 min)
"""

from __future__ import annotations

import argparse
import bisect
import json
import math
import sys
from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "research"))
import bankroll_sim_study as bs  # noqa: E402
import entry_edge_study as en  # noqa: E402
import longwin_study as lw  # noqa: E402
import nongrad_study as ng  # noqa: E402
from holdout_check import rule_coins  # noqa: E402
from memebot.strategy.boost import GRAD_PRICE_SOL  # noqa: E402

SEED = 20261007
SETS = (("1", "data/cliff"), ("2", "data/cliff_oct6"), ("3", "data/cliff_oct7"), ("4", "data/cliff_oct7b"))
LIVE = ("data/nongrad", "data/nongrad/watch2")      # the live watches (watch3+ is a job still running: not read)
LONGWIN = "data/longwin"
SALE = 300            # the bot's sale, seconds after graduation (the close at g+300, as every study since Oct 4)
LAG = 3               # an early sale decided at g+t fills at the close at g+t+3 (runner_exit's lag)
H = SALE + 5          # price paths kept to g+H
EARLY_PEN = 0.998     # an early sale's fill vs the 300 s sale: 0-0.2 points measured (exit_edge_study); the worst
EXTRA_SOL = 0.0001    # a partial exit's second sale: one more transaction fee (SOL)
BANKROLL = 0.8
STEADY_CUT = 0.015    # "steady": within 1.5% of the 30-minute high close at the look (Ideas #262, fixed beforehand)
SIZES = (0.01, 0.02, 0.03, 0.05, 0.07, 0.10)
KGRID = np.round(np.arange(0.001, 0.601, 0.001), 3)    # bet sizes searched for the growth-optimal (Kelly) one
GRAD_MAIN, GRAD_SENS = 0.85, (0.80, 0.85, 0.90)
NG_HIST = (bs.NG_LO, bs.NG_HI)                     # Jul-Sep never-graduates: gross 0.04-0.22x (~-88%)
JP_RATES = (0.0, 0.1, 0.36, 0.7)                   # 10x+ coins per 100 trades
JP_MULTS = (11.0, 14.0, 17.0)
WF_SIZE = 0.05        # walk-forward score: expected log-growth per trade at a 5% bet (85%, -71%, book costs)


# ---------------------------------------------------------------------------------------------- data

def look_off_high(sid: str, r: dict, d0: dict) -> tuple[float, bool]:
    """1 - price at the look / highest 1-s close of the 30 minutes before it (entry_edge_study's off_high, at the
    rule's own look = fill - 7 s). Sets 1-3 from data/longwin (1-s candles from 30 min before graduation, 1-min
    candles back to creation); set 4 from its own file. Returns (off_high, whether the candles cover the window)."""
    look = r["te"] - lw.FILL_S
    created = d0["created_ms"] / 1000
    f = ROOT / LONGWIN / f"{r['mint']}.json"
    if sid != "4" and f.exists():
        d = json.loads(f.read_text())
        cs = sorted({x[0]: x for x in d["s1"]}.values())          # t, open, high, low, close, volume
        tp = en.Tape([(x[0], x[3], x[4], x[5]) for x in cs], d["s1_from"], created, r["g"], d.get("m1") or [])
    else:
        o = lw.old_coin(d0)                                         # t, high (= close), low, close
        tp = en.Tape([(x[0], x[2], x[3], None) for x in o["candles"]], o["s1_from"], created, r["g"])
    lo30 = max(look - 1800, tp.created)
    highs = [tp.cl[i] for i in tp.span(max(lo30, tp.s1_from), look + 1)]
    highs += [m[4] for m in tp.m1 if m[0] >= lo30 - 60 and m[0] + 60 <= tp.s1_from]
    pf = tp.price(look)
    return 1 - pf / max(highs + [pf]), bool(tp.full or tp.s1_from <= lo30 or tp.m1)


def load() -> dict:
    """The corrected rule's graduates of the four sets (holdout_check.rule_coins): R[i, k] = 1-s close at g+k / our
    fill (last close carried forward), the fill's level against the nominal graduation price, the set, the fill and
    graduation times, and the steady feature at the look."""
    rows, Rs = [], []
    for sid, folder in SETS:
        for r in rule_coins(ROOT / folder):
            d0 = json.loads((ROOT / folder / f"{r['mint']}.json").read_text())
            cs = sorted({c[0]: c for c in d0["candles"]}.values())
            ts = [c[0] for c in cs]

            def at(t: float) -> float:
                return cs[max(bisect.bisect_right(ts, t) - 1, 0)][2]
            e = at(r["te"])
            path = [at(r["g"] + k) / e for k in range(H + 1)]
            assert abs(path[SALE] - r["sale"]) < 1e-9
            oh, full = look_off_high(sid, r, d0)
            rows.append({"mint": r["mint"], "set": sid, "g": r["g"], "te": r["te"], "level": r["level"],
                         "off_high": oh, "full": full})
            Rs.append(path)
    return {"rows": rows, "R": np.array(Rs), "level": np.array([x["level"] for x in rows]),
            "set": np.array([x["set"] for x in rows]), "steady": np.array([x["off_high"] < STEADY_CUT for x in rows]),
            "full": np.array([x["full"] for x in rows]), "off_high": np.array([x["off_high"] for x in rows])}


def live_never_graduates() -> tuple[np.ndarray, int, int]:
    """The live watches' buys (nongrad_study.replay): gross multiples of the never-graduates at the 120-min time stop,
    and (buys, graduated). Used for the never-graduate share and loss only."""
    loss, n, k = [], 0, 0
    for folder in LIVE:
        w = ROOT / folder
        _meta, start, end = ng.window(w)
        for f in sorted((w / "coins").glob("*.json")):
            r = ng.replay(json.loads(f.read_text()), start, end)
            if r["why"] != "bought" or r["source"] != "scan" or r.get("pending"):
                continue
            n += 1
            k += bool(r["grad"])
            if not r["grad"]:
                loss.append(1 + r["ret"])
    return np.array(loss), n, k


# ---------------------------------------------------------------------------------------------- the policies

@dataclass
class Exit:
    """One exit policy: m = each coin's value at the sale(s), x our fill (before costs); early = sold (some of it)
    before 300 s; extra = SOL of extra fees a trade; for a 10x+ jackpot, which behaves like 3x+ coin a until the
    decision: hold_a (held in full, else sold at its early price early_a) and keep (the share held to 300 s)."""
    name: str
    family: str
    m: np.ndarray
    early: np.ndarray
    extra: float
    hold_a: np.ndarray
    early_a: np.ndarray
    keep: float = 1.0

    def jackpot(self, mult: np.ndarray, a: np.ndarray) -> np.ndarray:
        """Gross value of a jackpot of `mult`x (held to 300 s) with 3x+ analog `a`, under this policy."""
        held = self.keep * mult + (1 - self.keep) * self.early_a[a]
        return np.where(self.hold_a[a], held, self.early_a[a])


def build_exits(c: dict) -> list[Exit]:
    """P0-P3, pre-registered: 15 exit policies (1 + 1 + 3 + 10)."""
    R, lv, base = c["R"], c["level"], c["R"][:, SALE]
    big = np.where(base >= 3)[0]                              # the 3x+ coins stand in for the jackpots
    e30 = R[:, 30 + LAG] * EARLY_PEN
    out = [Exit("P0 300 s", "P0", base, np.zeros(len(base), bool), 0.0, np.ones(len(big), bool), base[big]),
           Exit("P1 30 s", "P1", e30, np.ones(len(base), bool), 0.0, np.zeros(len(big), bool), e30[big])]
    for f in (0.25, 0.5, 0.75):
        out.append(Exit(f"P2 {f:.0%} at 30 s", "P2", f * e30 + (1 - f) * base, np.ones(len(base), bool), EXTRA_SOL,
                        np.ones(len(big), bool), e30[big], keep=1 - f))
    for t in (15, 30):
        et = R[:, t + LAG] * EARLY_PEN
        for x in (1.0, 1.05, 1.1, 1.2, 1.3):
            sell = R[:, t] * lv < x                               # under x the nominal graduation price at g+t
            out.append(Exit(f"P3 g+{t} unless >= {x:g}x", "P3", np.where(sell, et, base), sell, 0.0, ~sell[big],
                            et[big]))
    return out


# ---------------------------------------------------------------------------------------------- one trade's odds

@dataclass
class Case:
    """The trade mix: graduation share, the never-graduates' model ('live' = the 3 live losses, 'hist' = uniform
    0.04-0.22x), costs, and 10x+ jackpots per 100 trades."""
    grad: float = GRAD_MAIN
    loss: str = "live"
    cost: str = "book"
    jp: float = 0.0

    @property
    def label(self) -> str:
        return f"{self.grad:.0%} graduate, never-grads {self.loss}, {self.cost} costs, jackpots {self.jp:g}/100"


class Odds:
    """Every outcome of one trade with its weight: the policy's graduates (equal weights), the never-graduates and
    the jackpots (each multiple x each 3x+ analog)."""

    def __init__(self, ex: Exit, mask: np.ndarray, c: dict, case: Case, ng_live: np.ndarray) -> None:
        lv = c["level"]
        big = np.where(c["R"][:, SALE] >= 3)[0]
        ngm = ng_live if case.loss == "live" else np.linspace(*NG_HIST, 41)
        j = case.jp / 100
        mult, a = np.meshgrid(np.array(JP_MULTS), np.arange(len(big)), indexing="ij")
        jm, ja = ex.jackpot(mult.ravel(), a.ravel()), a.ravel()
        sel = np.where(mask)[0] if mask.dtype == bool else mask       # a mask, or coin indexes (a resample)
        n = len(sel)
        self.m = np.concatenate([ex.m[sel], ngm, jm])
        self.level = np.concatenate([lv[sel], np.full(len(ngm), bs.NG_LEVEL), lv[big][ja]])
        self.ng = np.concatenate([np.zeros(n), np.ones(len(ngm)), np.zeros(len(jm))])
        self.w = np.concatenate([np.full(n, (case.grad - j) / n), np.full(len(ngm), (1 - case.grad) / len(ngm)),
                                 np.full(len(jm), j / len(jm))])
        self.extra = np.where(self.ng > 0, 0.0, ex.extra)
        self.c = bs.costs("book" if case.cost == "book" else "realistic")

    def net(self, f) -> np.ndarray:
        """Net return per SOL bet (every cost) at a bet of f x the 0.8 SOL bankroll; f scalar or (F, 1)."""
        size = np.asarray(f, float) * BANKROLL
        return bs.back_per_sol(self.m, self.level, self.ng, size, self.c) - 1 - self.extra / size

    def mean(self, f: float = 0.05) -> float:
        return float(self.net(f) @ self.w)

    def sd(self, f: float = 0.05) -> float:
        """Standard deviation of one trade's net return, never-graduates and jackpots included."""
        x = self.net(f)
        return float(math.sqrt(max(0.0, (x * x) @ self.w - (x @ self.w) ** 2)))

    def growth(self, f) -> np.ndarray:
        """Expected log-growth of the bankroll per trade at bet f (array)."""
        f = np.atleast_1d(np.asarray(f, float))[:, None]
        return np.log(np.maximum(1 + f * self.net(f), 1e-12)) @ self.w

    def kelly(self) -> tuple[float, float]:
        """(growth-optimal bet, its growth per trade); (0, 0) when no bet grows the bankroll."""
        g = self.growth(KGRID)
        i = int(np.argmax(g))
        return (float(KGRID[i]), float(g[i])) if g[i] > 0 else (0.0, 0.0)


def gross_stats(x: np.ndarray) -> dict:
    """Graduates before costs (x = value / fill): mean, median, sd, downside deviation (below 0), losers, 2x+."""
    r = x - 1
    return {"n": len(r), "mean": r.mean() * 100, "median": np.median(r) * 100, "sd": r.std() * 100,
            "dd": math.sqrt(np.mean(np.minimum(r, 0) ** 2)) * 100, "losers": np.mean(r < 0) * 100,
            "pop": np.mean(x >= 2) * 100}


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return float("nan"), float("nan")
    p = k / n
    d = 1 + z * z / n
    mid, half = (p + z * z / (2 * n)) / d, z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return mid - half, mid + half


# ---------------------------------------------------------------------------------------------- sections

def pop_visibility(c: dict) -> None:
    R, lv, base = c["R"], c["level"], c["R"][:, SALE]
    print("== 1. POP VISIBILITY: of the coins at 2x+ / 3x+ at the 300 s sale, the share already at X x the nominal "
          "graduation price at g+t (the close then)")
    for thr in (2, 3):
        m = base >= thr
        per = ", ".join(f"set {s} {int((m & (c['set'] == s)).sum())}" for s in "1234")
        print(f"   {thr}x+ at 300 s: {m.sum()} of {len(base)} coins ({per})")
        print(f"     {'X':>5} | " + " | ".join(f"{'g+' + str(t) + ' s':^22}" for t in (15, 30, 60)))
        for x in (1.0, 1.05, 1.1, 1.2, 1.3):
            cells = []
            for t in (15, 30, 60):
                k = int((R[m, t] * lv[m] >= x).sum())
                lo, hi = wilson(k, int(m.sum()))
                cells.append(f"{k:2d}/{m.sum():2d} {k / m.sum():4.0%} [{lo:3.0%}-{hi:3.0%}]")
            print(f"     {x:5.2f} | " + " | ".join(f"{s:^22}" for s in cells))
    print("   every coin (what a hybrid holds): " + "; ".join(
        f"g+{t}: " + " / ".join(f"{np.mean(R[:, t] * lv >= x):.0%}" for x in (1.0, 1.05, 1.1, 1.2, 1.3))
        for t in (15, 30, 60)) + "  (at 1.0 / 1.05 / 1.1 / 1.2 / 1.3x)")
    # a wider check: every climbed BOOST graduate of the four sets whose last curve close is 0.85-1.05x the nominal
    # price (bought or not), by its 300 s price against the graduation price
    rows = []
    for _sid, folder in SETS:
        for f in (ROOT / folder).glob("*.json"):
            d = json.loads(f.read_text())
            cs = sorted({x[0]: x for x in d.get("candles") or []}.values())
            g = d.get("g")
            if (not cs or not g or d.get("boost_mode") == "NONE" or g - d["created_ms"] / 1000 < 60
                    or (d.get("quote_mint") or lw.SOL_MINT) != lw.SOL_MINT):
                continue
            ts = [x[0] for x in cs]
            curve = [x for x in cs if x[0] < g]
            if not curve or ts[-1] < g + SALE or not 0.85 <= curve[-1][2] / GRAD_PRICE_SOL <= 1.05:
                continue
            rows.append([cs[max(bisect.bisect_right(ts, g + t) - 1, 0)][2] / GRAD_PRICE_SOL for t in (SALE, 15, 30, 60)])
    a = np.array(rows)
    print(f"   wider check, {len(a)} climbed BOOST graduates (any, bought or not; last curve close 0.85-1.05x nominal), "
          "share at >= 1.05 / 1.1 / 1.2 / 1.3x graduation at g+15 | g+30 | g+60, by their 300 s price over graduation:")
    for thr in (2, 3, 5, 10):
        m = a[:, 0] >= thr
        cells = " | ".join("/".join(f"{np.mean(a[m, j] >= x):.0%}" for x in (1.05, 1.1, 1.2, 1.3))
                           for j in (1, 2, 3)) if m.any() else "none"
        print(f"     {thr:2d}x+: {m.sum():3d} coins  {cells}")
    big = np.where(base >= 3)[0]
    print("   the 3x+ coins (sale x fill; price / nominal graduation price at g+15 / 30 / 60; value of a sale at g+33):")
    for i in big[np.argsort(-base[big])]:
        print(f"     set {c['set'][i]}  {base[i]:4.2f}x   {R[i, 15] * lv[i]:4.2f} / {R[i, 30] * lv[i]:4.2f} / "
              f"{R[i, 60] * lv[i]:4.2f}   {R[i, 33] * EARLY_PEN:4.2f}x")


def stats_section(c: dict, exits: list[Exit], ng_live: np.ndarray) -> None:
    sets, st_ = c["set"], c["steady"]
    entries = (("all", np.ones(len(sets), bool)), ("steady", st_))
    print(f"\n== 2. THE POLICIES ({len(exits)} exits x 2 entries = {2 * len(exits)}), graduates, before costs")
    print("   entry 'steady': within 1.5% of the 30-min high close at the look; "
          + ", ".join(f"set {s} {int((st_ & (sets == s)).sum())}/{int((sets == s).sum())}" for s in "1234")
          + f", all {int(st_.sum())}/{len(sets)}; set 4: {int((~c['full'] & (sets == '4')).sum())} coins' candles "
            f"start 2-25 min before the look (their high is of the window they have)")
    for title, keys in (("mean / median, %", ("mean", "median")), ("standard deviation / downside deviation, points",
                                                                     ("sd", "dd")),
                        ("losers (under the fill) / 2x+, % of coins", ("losers", "pop"))):
        print(f"\n   {title}")
        print(f"   {'policy':<26} {'entry':<6} | " + " | ".join(f"{'set ' + s:^13}" for s in "1234")
              + f" | {'pooled':^13} | sold early")
        for name, mask in entries:
            for ex in exits:
                cells = []
                for s in ("1", "2", "3", "4", None):
                    mm = mask & (sets == s) if s else mask
                    g = gross_stats(ex.m[mm])
                    cells.append(f"{g[keys[0]]:+6.1f}/{g[keys[1]]:+6.1f}" if keys[0] == "mean" else
                                 f"{g[keys[0]]:5.0f} /{g[keys[1]]:5.0f} ")
                print(f"   {ex.name:<26} {name:<6} | " + " | ".join(cells) + f" | {ex.early[mask].mean():5.0%}")

    case = Case()
    print(f"\n   Expected log-growth of the bankroll per trade, basis points (0.01%), at a bet of 1-10% of equity "
          f"(0.8 SOL), {case.label};")
    print("   net / sd = average trade after every cost at 5% and its standard deviation, never-graduates included; "
          "Kelly = the growth-optimal bet (0 = no bet grows the bankroll) and its growth (bp a trade)")
    print(f"   {'policy':<26} {'entry':<6} {'net':>6} {'sd':>5} | " + " ".join(f"{f:>6.0%}" for f in SIZES)
          + f" | {'Kelly':>6} {'bp':>6}")
    for name, mask in entries:
        for ex in exits:
            o = Odds(ex, mask, c, case, ng_live)
            g = o.growth(SIZES) * 1e4
            k, gk = o.kelly()
            print(f"   {ex.name:<26} {name:<6} {o.mean():+6.1%} {o.sd():5.0%} | " + " ".join(f"{x:+6.1f}" for x in g)
                  + f" | {k:6.1%} {gk * 1e4:+6.1f}")

    print("\n   Per set (the same case): net a trade at 5% / Kelly bet")
    print(f"   {'policy':<26} {'entry':<6} | " + " | ".join(f"{'set ' + s:^15}" for s in "1234"))
    for name, mask in entries:
        for ex in exits:
            cells = []
            for s in "1234":
                o = Odds(ex, mask & (sets == s), c, case, ng_live)
                cells.append(f"{o.mean():+6.1%} / {o.kelly()[0]:5.1%}")
            print(f"   {ex.name:<26} {name:<6} | " + " | ".join(cells))

    print("\n   Sensitivity: net a trade at 5% / Kelly bet, by graduation share, never-graduates' loss (live -71% or "
          "Jul-Sep -88%) and costs (book 6.1%, realistic 4.6%); no jackpots")
    combos = [Case(gs, loss, cost) for cost in ("book", "realistic") for loss in ("live", "hist") for gs in GRAD_SENS]
    print(f"   {'policy':<26} {'entry':<6} | " + " | ".join(
        f"{f'{k.grad:.0%} {k.loss[:4]} {k.cost[:4]}':^14}" for k in combos))
    for name, mask in entries:
        for ex in exits:
            if ex.family == "P3" and ex.name not in KEY_P3:
                continue
            cells = []
            for k in combos:
                o = Odds(ex, mask, c, k, ng_live)
                cells.append(f"{o.mean():+5.1%}/{o.kelly()[0]:4.1%}")
            print(f"   {ex.name:<26} {name:<6} | " + " | ".join(f"{x:^14}" for x in cells))


KEY_P3 = ("P3 g+15 unless >= 1.1x", "P3 g+30 unless >= 1.05x", "P3 g+30 unless >= 1.1x", "P3 g+30 unless >= 1.2x")


def walk_forward(c: dict, exits: list[Exit], ng_live: np.ndarray, reps: int, rng) -> None:
    sets, st_ = c["set"], c["steady"]
    halves = {"1+2": np.isin(sets, ["1", "2"]), "3+4": np.isin(sets, ["3", "4"])}
    case = Case()

    def score(ex: Exit, mask: np.ndarray) -> float:
        return float(Odds(ex, mask, c, case, ng_live).growth(WF_SIZE)[0])
    fams = {"P2 partial (f)": [e for e in exits if e.family == "P2"],
            "P3 hybrid (t, X)": [e for e in exits if e.family == "P3"],
            "any of the 15 exits": exits}
    print(f"\n== WALK-FORWARD: pick on one half by expected log-growth per trade at a {WF_SIZE:.0%} bet ({case.label}), "
          "test on the other; gains over P0 (300 s) on the same coins: growth bp a trade / gross mean, points; "
          "PASS = beats P0 on growth on both test halves")
    p0 = exits[0]
    for ename, emask in (("all", np.ones(len(sets), bool)), ("steady", st_)):
        for fname, vs in fams.items():
            line, ok = [], True
            for tr, te in (("1+2", "3+4"), ("3+4", "1+2")):
                mtr, mte = emask & halves[tr], emask & halves[te]
                best = max(vs, key=lambda v: score(v, mtr))
                dg = (score(best, mte) - score(p0, mte)) * 1e4
                dm = (best.m[mte].mean() - p0.m[mte].mean()) * 100
                dmed = (np.median(best.m[mte]) - np.median(p0.m[mte])) * 100
                ok &= dg > 0
                line.append(f"{tr} -> {best.name:<24} test {te}: {dg:+5.1f} bp, mean {dm:+5.1f}, median {dmed:+5.1f}")
            print(f"   {ename:<6} {fname:<20} {'PASS' if ok else 'fail'} | " + " | ".join(line))
    # the steady filter itself, at P0 and P1: the test half's steady coins against all its coins
    for ex in exits[:2]:
        cells = []
        for te in ("3+4", "1+2"):
            m = halves[te]
            dg = (score(ex, m & st_) - score(ex, m)) * 1e4
            cells.append(f"test {te}: steady {score(ex, m & st_) * 1e4:+5.1f} vs all {score(ex, m) * 1e4:+5.1f} bp "
                         f"({dg:+.1f}); mean {(ex.m[m & st_].mean() - 1) * 100:+.1f}% vs {(ex.m[m].mean() - 1) * 100:+.1f}%")
        print(f"   steady filter (cut fixed at 1.5%), {ex.name}: " + " | ".join(cells))
    # bootstrap of the pooled gains over P0
    print(f"   pooled gains over P0, 90% bootstrap ({reps} resamples of the coins): growth bp a trade at "
          f"{WF_SIZE:.0%} / gross mean, points")
    n = len(sets)
    idx = rng.integers(0, n, (reps, n))
    o0 = Odds(p0, np.ones(n, bool), c, case, ng_live)
    l0 = np.log(np.maximum(1 + WF_SIZE * o0.net(WF_SIZE)[:n], 1e-12))
    for ex in [e for e in exits if e.name in ("P1 30 s", "P2 50% at 30 s") + KEY_P3]:
        o = Odds(ex, np.ones(n, bool), c, case, ng_live)
        lx = np.log(np.maximum(1 + WF_SIZE * o.net(WF_SIZE)[:n], 1e-12))
        dg = (lx[idx].mean(1) - l0[idx].mean(1)) * case.grad * 1e4
        dm = (ex.m[idx].mean(1) - p0.m[idx].mean(1)) * 100
        print(f"     {ex.name:<26} growth {np.mean(lx - l0) * case.grad * 1e4:+5.1f} [{np.percentile(dg, 5):+5.1f}, "
              f"{np.percentile(dg, 95):+5.1f}]   mean {np.mean(ex.m - p0.m) * 100:+5.1f} [{np.percentile(dm, 5):+5.1f}, "
              f"{np.percentile(dm, 95):+5.1f}]")
    # the steady filter's own uncertainty: steady minus choppy coins at P0, gross mean (coins resampled)
    b = p0.m
    diffs = []
    for row in idx:
        s = st_[row]
        if s.any() and (~s).any():
            diffs.append((b[row][s].mean() - b[row][~s].mean()) * 100)
    print(f"     steady minus choppy coins, P0, gross mean: {(b[st_].mean() - b[~st_].mean()) * 100:+5.1f} points "
          f"[{np.percentile(diffs, 5):+5.1f}, {np.percentile(diffs, 95):+5.1f}]; median "
          f"{(np.median(b[st_]) - np.median(b[~st_])) * 100:+5.1f}; per set "
          + ", ".join(f"{(b[st_ & (sets == s)].mean() - b[~st_ & (sets == s)].mean()) * 100:+.1f}" for s in "1234"))


def kelly_uncertainty(c: dict, exits: list[Exit], ng_live: np.ndarray, picks: list[str], rng, reps: int) -> None:
    """How well the data pins down the Kelly bet: coins resampled, the never-graduate and jackpot model fixed."""
    n = len(c["set"])
    print(f"\n   How well {n} coins pin down the Kelly bet (coins resampled {reps} times; 5th / 50th / 95th percentile "
          "of the growth-optimal bet; the never-graduate share, loss and jackpot rate held fixed):")
    for case in (Case(0.88, "live", "book", 0.1), Case(0.88, "live", "book", 0.36), Case(0.85, "live", "book", 0.36)):
        cells = []
        for ex in [e for e in exits if e.name in picks]:
            ks = []
            for _ in range(reps):
                ks.append(Odds(ex, rng.integers(0, n, n), c, case, ng_live).kelly()[0])
            cells.append(f"{ex.name} {np.percentile(ks, 5):.1%} / {np.median(ks):.1%} / {np.percentile(ks, 95):.1%}")
        print(f"     {case.grad:.0%}, jackpots {case.jp:g}/100: " + "; ".join(cells))


def jackpot_section(c: dict, exits: list[Exit], ng_live: np.ndarray, picks: list[str]) -> None:
    st_ = c["steady"]
    base = c["R"][:, SALE]
    big = base >= 3
    print("\n== 3. JACKPOTS: 10x+ coins (11 / 14 / 17x at 300 s, equally likely) injected at 0 / 0.1 / 0.36 / 0.7 per "
          "100 trades, in place of ordinary graduates")
    print("   ASSUMPTION: a 10x+ coin looks like one of our 3x+ coins (drawn at random) until the policy's decision: it "
          "is kept only if that 3x+ coin would have been held, else sold at that coin's early price. 10x+ coins are "
          "assumed visible at least as early as 3x+ coins (so this is a floor on what a hybrid keeps); with 10 3x+ "
          "coins the shares are coarse (+-25-30 points).")
    print(f"   the steady filter: {np.mean(st_[big]):.0%} of the 3x+ coins and {np.mean(st_[base >= 2]):.0%} of the "
          f"2x+ are steady vs {np.mean(st_):.0%} of all, so the filter is assumed to keep the jackpot rate per trade")
    print("   share of a 14x jackpot's value kept: " + "; ".join(
        f"{e.name.split(' ', 1)[1].replace(' unless >= ', ' ')} "
        f"{np.mean(e.jackpot(np.full(len(e.hold_a), 14.0), np.arange(len(e.hold_a))) / 14):.0%}" for e in exits))
    for case0 in (Case(), Case(0.88, "live", "book"), Case(0.88, "live", "realistic")):
        print(f"\n   {case0.grad:.0%} graduate, never-graduates {case0.loss} (-71%), {case0.cost} costs. Per policy and "
              "jackpot rate: net a trade at 5% | expected log-growth, bp a trade, at 2% / 5% | Kelly bet")
        print(f"   {'policy':<26} {'entry':<6} | " + " | ".join(f"{f'{j:g} per 100':^26}" for j in JP_RATES))
        best: dict = {}
        for name, mask in (("all", np.ones(len(st_), bool)), ("steady", st_)):
            for ex in exits:
                cells = []
                for j in JP_RATES:
                    o = Odds(ex, mask, c, replace(case0, jp=j), ng_live)
                    g2, g5 = o.growth([0.02, 0.05]) * 1e4
                    k, gk = o.kelly()
                    best.setdefault((name, j), []).append((gk, k, ex.name, o.growth(SIZES)))
                    cells.append(f"{o.mean():+5.1%} |{g2:+5.1f} {g5:+6.1f} |{k:5.1%}")
                if name == "all" or ex.name in picks or ex.name in KEY_P3:
                    print(f"   {ex.name:<26} {name:<6} | " + " | ".join(f"{x:^26}" for x in cells))
        for name in ("all", "steady"):
            print(f"   best, entry {name}:")
            for j in JP_RATES:
                gk, k, nm, _ = max(best[(name, j)], key=lambda b: b[0])
                by_size = []
                for i, f in enumerate(SIZES):
                    b = max(best[(name, j)], key=lambda r: r[3][i])
                    by_size.append(f"{f:.0%} {b[2][:2]}{b[2][2:].replace(' unless >= ', ' ')}" if b[3][i] > 0
                                   else f"{f:.0%} none")
                head = (f"Kelly: {nm} at {k:.1%} ({gk * 1e4:+.1f} bp a trade)" if k else "Kelly: no policy grows")
                print(f"     jackpots {j:<4g}/100  {head:<52} | best by bet: " + "; ".join(by_size))
        print("   (in-sample picks among 15 exits: the walk-forward above found none that holds out of sample; the steady "
              "cut was found on these same sets)")
    print("\n   How often: at ~80-90 trades a day (2,400-2,700 a month), jackpots a month and the chance of none: "
          + "; ".join(f"{j:g}/100 -> {j * 25:.0f} ({math.exp(-j * 25):.0%} none)" for j in JP_RATES[1:]))
    n_oct = len(base) / GRAD_MAIN
    print(f"   October: 0 jackpots in {len(base)} graduates (~{n_oct:.0f} trades with never-graduates): at 0.36/100 that "
          f"happens {math.exp(-0.0036 * n_oct):.0%} of the time, at 0.7 {math.exp(-0.007 * n_oct):.0%}; pooled with "
          f"the earlier 3 in ~820 the rate is ~{3 / (820 + n_oct) * 100:.2f} per 100")


# ---------------------------------------------------------------------------------------------- Monte Carlo

@dataclass
class World:
    """Paths of trades for one entry filter (hour-block bootstrap, 2 slots), with each trade's coin index, a
    never-graduate's loss and a jackpot draw (shared by every policy: paired comparisons)."""
    P: bs.Paths
    idx: np.ndarray
    ngm: np.ndarray
    u: np.ndarray       # jackpot draw: a graduate is a jackpot when u < rate / graduation share
    jm: np.ndarray
    ja: np.ndarray


def make_world(rng, c: dict, mask: np.ndarray, grad: float, loss: str, ng_live: np.ndarray, runs: int) -> World:
    rows = [r for r, k in zip(c["rows"], mask) if k]
    ids = np.where(mask)[0]
    pool = bs.make_pool("coins", ids.astype(float), c["level"][mask], np.zeros(len(ids), bool),
                        [r["g"] + SALE - r["te"] for r in rows], [r["te"] for r in rows])
    P = bs.make_paths(rng, pool, runs, 30, bs.SKIP_Q, 1 - grad, cap=2)
    idx = np.where(P.ng | ~P.valid, 0, P.m).astype(int)
    if loss == "live":
        ngm = ng_live[rng.integers(0, len(ng_live), P.m.shape)]
    else:
        ngm = rng.uniform(*NG_HIST, P.m.shape)
    nbig = int((c["R"][:, SALE] >= 3).sum())
    return World(P, idx, ngm, rng.random(P.m.shape), np.array(JP_MULTS)[rng.integers(0, 3, P.m.shape)],
                 rng.integers(0, nbig, P.m.shape))


def run_mc(w: World, ex: Exit, c: dict, cost: str, jp: float, grad: float, frac: float, kill: float | None = 0.30,
           daily: float = 0.10, obey: bool = True) -> bs.Result:
    """One month per path under one policy and bet. obey: the kill switch (None: off, the 30% level still tracked)
    and the daily limit obeyed, else traded straight through with no floor."""
    P = w.P
    jack = P.valid & ~P.ng & (w.u < (jp / 100) / grad)
    m = np.where(P.ng, w.ngm, np.where(jack, ex.jackpot(w.jm, w.ja), ex.m[w.idx])).astype(np.float32)
    cc = bs.costs("book" if cost == "book" else "realistic")
    cc = replace(cc, fixed_sol=cc.fixed_sol + ex.extra)       # (a partial's 2nd fee; never-graduates pay it too)
    R = bs.Rules(bankroll=BANKROLL, frac=frac, min_sol=0.005, daily=daily, kill=kill or 0.30)
    paths = bs.Paths(m, P.level, P.ng, P.day, P.valid)
    if obey:
        return bs.simulate(paths, cc, R, 30, kill=kill is not None)
    return bs.simulate(paths, cc, R, 30, kill=False, daily=False, floor="none")


MC_HEAD = (f"   {'policy':<26} {'bet':>4} | {'median':>6} {'10th':>5} {'90th':>5} | {'<0.8':>5} {'kill':>5} {'day':>4} "
           f"| {'DL/mo':>5} {'DL 1+':>5} | {'thru':>5}")


def mc_row(label: str, frac: float, r: bs.Result, thru: bs.Result) -> str:
    w = r.wealth
    tr = r.trip_k >= 0
    day = f"{np.median(r.trip_day[tr]) + 1:4.0f}" if tr.any() else f"{'-':>4}"
    return (f"   {label:<26} {frac:4.0%} | {np.median(w):6.2f} {np.percentile(w, 10):5.2f} {np.percentile(w, 90):5.2f} | "
            f"{np.mean(w < BANKROLL):5.0%} {tr.mean():5.0%} {day} | {r.dl_days.mean():5.1f} {np.mean(r.dl_days > 0):5.0%} | "
            f"{np.median(thru.wealth):5.2f}")


def mc_section(rng, c: dict, exits: list[Exit], ng_live: np.ndarray, picks: list[str], runs: int) -> None:
    sel = [e for e in exits if e.name in picks]
    st_ = c["steady"]
    print(f"\n== 4. 30 DAYS FROM {BANKROLL} SOL, MONTE CARLO ({runs} runs; hour-blocks of the four sets as "
          f"bankroll_sim_study: the small-buy skip at random, 2 slots, a never-graduate holds its slot 2 h; every "
          f"policy trades the same paths)")
    print("   bet = share of the trading account a trade (floor 0.005 SOL, cap 15% and 0.12 SOL, 0.032 reserve), profit "
          "vault on; kill switch 30% from the peak, daily loss limit 10%, both obeyed")
    print("   median / 10th / 90th: ending SOL (account + vault); <0.8: losing months; kill: months the kill switch trips "
          "(day: median day it does); DL/mo: days a month the daily limit fires, DL 1+: months with one or more; "
          "thru: median month traded straight through (no kill switch, no daily limit)")
    summary = []
    for grad, cost in ((GRAD_MAIN, "book"), (0.88, "book"), (0.88, "realistic")):
        for ename, emask in (("all", np.ones(len(st_), bool)), ("steady", st_)):
            if ename == "steady" and grad == 0.88 and cost == "realistic":
                continue
            w = make_world(rng, c, emask, grad, "live", ng_live, runs)
            rate = w.P.per_day(30)
            print(f"\n   -- {grad:.0%} graduate, never-graduates -71% (live), {cost} costs; entry {ename} "
                  f"({rate:.0f} trades a day) --")
            for jp in JP_RATES:
                print(f"   jackpots {jp:g} per 100 trades")
                print(MC_HEAD)
                cells = []
                for ex in sel:
                    for f in MC_SIZES:
                        r = run_mc(w, ex, c, cost, jp, grad, f)
                        thru = run_mc(w, ex, c, cost, jp, grad, f, obey=False)
                        print(mc_row(ex.name, f, r, thru))
                        cells.append((float(np.median(r.wealth)), ex.name, f, r))
                safe = [x for x in cells if np.mean(x[3].trip_k >= 0) <= 0.10]
                summary.append((f"{grad:.0%} {cost[:4]} {ename:<6} jp {jp:<4g}",
                                max(cells, key=lambda x: x[0]),
                                max(cells, key=lambda x: np.percentile(x[3].wealth, 10)),
                                max(safe, key=lambda x: x[0]) if safe else None))

    def cell(x) -> str:
        if x is None:
            return f"{'none':<44}"
        r = x[3]
        nm = x[1].replace(" unless >= ", " <").replace("P3 ", "")
        return (f"{nm:<14}{x[2]:3.0%} {x[0]:4.2f} [{np.percentile(r.wealth, 10):4.2f}] "
                f"lose {np.mean(r.wealth < BANKROLL):3.0%} kill {np.mean(r.trip_k >= 0):4.0%}")
    print("\n   FRONTIER per case (cells of the four policies x 1-5%): the highest median month; the highest 10th "
          "percentile month (the best bad month); the highest median among cells whose kill switch trips in at most 1 "
          "month in 10. Each: policy, bet, median [10th pct], losing months, kill-switch trips")
    print(f"   {'case':<27} | {'best median':<44} | {'best 10th percentile':<44} | {'kill <= 10%':<44}")
    for label, best, safe10, top in summary:
        print(f"   {label:<27} | {cell(best)} | {cell(safe10)} | {cell(top)}")
    # kill switch and daily limit around the first real-money candidates
    limits = ((0.30, 0.10), (0.40, 0.10), (0.50, 0.15), (None, 0.15))
    print("\n   Kill switch and daily limit (88% graduate, -71%, book costs): median [10th pct] / losing months / kill "
          "trips (or months that fell that far, when off) / daily-limit days a month")
    for ename, emask in (("all", np.ones(len(st_), bool)), ("steady", st_)):
        w = make_world(rng, c, emask, 0.88, "live", ng_live, runs)
        for jp in (0.1, 0.36):
            for ex in [e for e in sel if e.family != "P1"][:2] if ename == "all" else sel[:1]:
                for f in (0.01, 0.02):
                    cells = []
                    for kill, daily in limits:
                        r = run_mc(w, ex, c, "book", jp, 0.88, f, kill=kill, daily=daily)
                        cells.append(f"{np.median(r.wealth):4.2f} [{np.percentile(r.wealth, 10):4.2f}] "
                                     f"{np.mean(r.wealth < BANKROLL):3.0%} {np.mean(r.mdd >= (kill or 0.30)):4.0%} "
                                     f"{r.dl_days.mean():3.1f}")
                    print(f"   {ename:<6} jp {jp:<4g} {ex.name:<24} {f:3.0%} | " + " | ".join(
                        f"k{f'{k:.0%}' if k else ' off'}/d{d:.0%}: {x}" for (k, d), x in zip(limits, cells)))


# ---------------------------------------------------------------------------------------------- main

# Monte Carlo: P0 (today), P1 (the low-risk anchor), exit_edge_study's one walk-forward pass (g+15 under 1.1x, chosen
# before this study) and the hybrid that keeps the most of a jackpot among the 1.1x ones (g+30). P2 is dominated in
# section 3 (below P0 or the hybrids at every jackpot rate) and the in-sample best hybrid (g+15 under 1.0x) fails
# the walk-forward, so neither goes in.
MC_PICKS = ["P0 300 s", "P1 30 s", "P3 g+15 unless >= 1.1x", "P3 g+30 unless >= 1.1x"]
MC_SIZES = (0.01, 0.02, 0.03, 0.05)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", type=int, default=1000, help="Monte Carlo months per cell")
    ap.add_argument("--reps", type=int, default=2000, help="bootstrap resamples")
    ap.add_argument("--no-mc", action="store_true", help="skip the Monte Carlo (sections 1-3 only)")
    args = ap.parse_args()
    rng = np.random.default_rng(SEED)
    c = load()
    ng_live, n_live, k_live = live_never_graduates()
    base = c["R"][:, SALE]
    print(f"== DATA: {len(base)} graduates of the corrected rule (holdout_check.rule_coins) on the four sets, 300 s sale "
          f"mean {(base.mean() - 1) * 100:+.1f}%, median {(np.median(base) - 1) * 100:+.1f}%; prices x our fill, "
          f"before costs. Early sales fill at the close {LAG} s after the decision, x {EARLY_PEN} (the measured "
          f"fill gap, worst case)")
    lo, hi = wilson(k_live, n_live)
    print(f"   live watches (data/nongrad + watch2): {n_live} buys, {k_live} graduated ({k_live / n_live:.0%}, Wilson 95% "
          f"{lo:.0%}-{hi:.0%}); never-graduates at the time stop: "
          + ", ".join(f"{x - 1:+.0%}" for x in ng_live) + f" (mean {ng_live.mean() - 1:+.0%}): the 'live' loss model "
          f"draws from these 3; 'hist' is Jul-Sep's uniform 0.04-0.22x (~-88%)")
    pop_visibility(c)
    exits = build_exits(c)
    stats_section(c, exits, ng_live)
    walk_forward(c, exits, ng_live, args.reps, rng)
    jackpot_section(c, exits, ng_live, MC_PICKS)
    kelly_uncertainty(c, exits, ng_live, MC_PICKS, rng, 300)
    if not args.no_mc:
        mc_section(rng, c, exits, ng_live, MC_PICKS, args.runs)


if __name__ == "__main__":
    main()
