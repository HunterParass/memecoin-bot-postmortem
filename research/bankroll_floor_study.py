"""How much SOL to start real money with, and at what trade size? Fixed fees vs the 0.05 SOL minimum (Oct 10)

QUESTION
Ideas #294 / research/pause_rule_study.py: at ~+0.8% a trade after costs, 5% of the bankroll a trade shrinks the
bankroll in most two-month runs while 1-2% grows it; a guess said trades under ~0.05 SOL lose too much to fixed fees.
Today: a 0.8 SOL bankroll, BOOST sized at risk_per_trade_pct 1.5 / sizing_stop_pct 30 = 5% of equity, and a 0.05 SOL
minimum (risk.min_position_sol). What does a live round trip cost in fixed SOL, and what is the smallest bankroll that
trades at a sensible size?

DESIGN
1. Fixed SOL per live round trip, read from the code's own defaults (router "build", every swap one transaction):
   buy = 5,000-lamport base fee + strategies.boost.priority_fee_sol (spread over build_compute_units: the price is per
   CU of the limit, so the whole amount is paid); sale = base fee + execution.priority_fee_sol (x3 only for urgent
   emergency sales); close = the separate CloseAccount transaction 3 s after the sale (accounts.py: 10k + 12k CU at
   20,000 micro-lamports = 440 lamports + base). The token account's rent (constants.TOKEN_ACCOUNT_RENT_SOL) is paid in
   the buy and refunded by that close; Jupiter's wSOL account opens and closes inside each swap; simulateTransaction is
   an RPC call (no fee). Proportional: curve fee 1.25% + PumpSwap 1.23-1.25% + drift/impact, ~3% on the replays' prices
   (Ideas #268), plus the trade's own impact growing ~2% of the trade per SOL (portfolio/capacity.py).
2. research/pause_rule_study.py's simulation, extended: its pools (270 October graduates under the hybrid exit, 9 live-
   watch never-graduates), 70 trades a day one at a time, 56 days, 2,000 runs, independent days; a trade of x SOL makes
   x * (r - 3% - 2%/SOL * (x - 0.053)) - fixed SOL. Bankrolls 0.8 / 1.5 / 3 / 5 / 10 SOL, 1 / 2 / 3 / 5% of equity a
   trade; a size under 0.05 SOL is RAISED to 0.05 (paper: risk.size_position floor_to_min, only while 8% of equity
   covers it) or SKIPPED (real money). Max 2 SOL a trade, 0.05 SOL reserve. The 8% daily loss limit and the weekly rule
   (3 limit days within 7 -> 3 more days paused) apply to both. Graduation share 82 / 85 / 88%. Common random numbers:
   every cell sees the same coins. Not modelled: the 25% kill switch (reported as the share of runs that reach it),
   more than one position at a time, bad stretches.

  python research/bankroll_floor_study.py

RESULTS (Oct 10)
1. Fixed per round trip: 0.000105 (buy) + 0.000105 (sale) + 0.0000054 (close) = 0.000215 SOL; the 0.00151 SOL rent comes
   back 5-8 s after the sale. % of the trade: 0.005 SOL 4.3%, 0.01 2.2%, 0.02 1.1%, 0.05 0.43%, 0.1 0.22%. At 70 trades
   a day that is 0.015 SOL a day, 0.84 SOL in 8 weeks whatever the size: on 0.8 SOL, 1.9% of the bankroll a day.
   (Buy fee at 0.00002 SOL, Ideas #272: 0.000136 SOL a round trip.) A trade's mean after all costs, by size:
   85% graduating: +0.34% at 0.05 SOL (break-even 0.028 SOL); 88%: +2.85% (break-even 0.0066); 82%: -1.7% at any size.
   Growth-best share of the bankroll (E log, fees aside): 85%: 1.6%; 88%: 6.8%; 82%: 0 (don't trade).
2. Median ending bankroll x start / worst 10% / share ending below start / share ever 30% under peak, 8 weeks:
   85% graduating, real money (skip under 0.05 SOL):
     0.8 SOL  every size: never trades (5% = 0.04 SOL < 0.05)  1.00
     1.5 SOL  5%: 0.84 / 0.38 / 62% / 71%    (1-3% never trade)
     3   SOL  2%: 0.98 / 0.83 / 55% / 24% (stops itself below 2.5 SOL)  3%: 1.01 / 0.62 / 49% / 49%  5%: 0.84 / 0.39
     5   SOL  1%: 0.98 / 0.98 / 52% / 0% (stops below 5 SOL)  2%: 1.05 / 0.79 / 43% / 21%  3%: 1.05 / 0.57 / 46% / 44%
     10  SOL  1%: 1.04 / 0.86 / 34% / 3%   2%: 1.07 / 0.66 / 39% / 21%   3%: 1.06 / 0.56 / 45% / 45%   5%: 0.92 / 0.38
   paper's raise-to-0.05 at 0.8 SOL (every trade 6.25%): 0.69 / 0.33 / 69% / 77%; 1.5 SOL at 1-2% (0.05 SOL = 3.3%):
   0.97 / 0.63 / 53% / 41%.
   88% graduating, real money: 1.5 SOL 5%: 2.69 / 0.92; 3 SOL 2%: 1.91 / 1.17, 3%: 2.45 / 1.07; 5 SOL 2%: 2.14 / 1.42,
     3%: 2.50 / 1.18; 10 SOL 1%: 1.63 / 1.27, 2%: 2.16 / 1.43, 3%: 2.62 / 1.27, 5%: 2.79 / 0.93. Paper at 0.8 SOL
     (6.25%): 2.04 / 0.53.
   82% graduating: every cell that trades loses: 10 SOL at 1% 0.57 / 0.45 (98% below start), 2% 0.43 / 0.33, 5% 0.33 /
     0.24; 0.8 SOL raised to 0.05: 0.25 / 0.18 (the 8% cap stops it under 0.625 SOL).
   The weekly rule, the 8% limit and the 0.05 SOL floor do most of the damage control at 82%; at 85% the median gains
   are a few percent in 8 weeks (+0.3 to +0.7 SOL on 5-10 SOL), within the noise of 270 October coins.
3. The answer, per graduation share (the floor is min_position_sol / share of the bankroll):
   88%: trading pays at any size from ~0.02 SOL up; 2-3% a trade. Smallest sensible: 1.7-2.5 SOL at 2-3% (0.05 SOL
        trades); 0.8 SOL at the forced 6.25% still grows in the median but ends below 0.8 in ~20% of runs.
   85%: the edge is ~0.3 points a trade at 0.05 SOL, so size must be ~1-2% AND trades >= 0.05 SOL: 5 SOL at 1-2%
        (0.05-0.1 SOL trades) is the floor; 10 SOL at 1% is the first cell where the worst 10% keep 86%. On 0.8-1.5
        SOL the only possible trades are 3-6% of the bankroll, which shrink it in the median.
   82%: no bankroll or size makes money; real money should wait (the live gate's graduation numbers decide).
"""

from __future__ import annotations

import math
import statistics as st
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import pause_rule_study  # noqa: E402
from memebot.config import BoostStrategyConfig, ExecutionConfig, RiskConfig  # noqa: E402
from memebot.constants import LAMPORTS_PER_SOL, TOKEN_ACCOUNT_RENT_SOL  # noqa: E402
from memebot.execution import accounts  # noqa: E402
from memebot.execution.live import CLOSE_ACCOUNT_FEE_SOL  # noqa: E402
from memebot.portfolio.capacity import impact_per_sol  # noqa: E402

TRADES, DAYS, RUNS, SEED = pause_rule_study.TRADES, pause_rule_study.DAYS, pause_rule_study.RUNS, 7
PROP, REF_SIZE = pause_rule_study.COST, 0.053   # the audited ~3% round trip was measured at 0.053 SOL (Ideas #268)
IMPACT = impact_per_sol()                         # ~2% of the trade per SOL of size, both sides (capacity.py)
BASE_FEE_SOL = 5_000 / LAMPORTS_PER_SOL           # Solana's fee per signature: every transaction here has one
SHARES = (0.82, 0.85, 0.88)
BANKS = (0.8, 1.5, 3.0, 5.0, 10.0)
FRACS = (0.01, 0.02, 0.03, 0.05)

EXE, RISK, BOOST = ExecutionConfig(), RiskConfig(), BoostStrategyConfig()


def fixed_costs(buy_fee: float | None = None) -> dict[str, float]:
    """SOL per live round trip at the code's defaults (router build: one transaction per swap)."""
    buy_prio = BOOST.priority_fee_sol if buy_fee is None else buy_fee
    sale_prio = EXE.priority_fee_sol
    close_cu = 10_000 + accounts.CU_PER_ACCOUNT          # one account per close transaction
    close = BASE_FEE_SOL + close_cu * accounts.CU_PRICE_MICRO_LAMPORTS / 1e6 / LAMPORTS_PER_SOL
    return {"buy": BASE_FEE_SOL + buy_prio, "sale": BASE_FEE_SOL + sale_prio, "close": close}


def prop_cost(x):
    """Proportional round-trip cost of a trade of x SOL: ~3% at 0.053 SOL, plus its own impact as it grows."""
    return PROP + IMPACT * (x - REF_SIZE)


def mean_trade(grads, nongrads, s, x, fixed) -> float:
    """A trade's average return on its stake after every cost."""
    return s * st.mean(grads) + (1 - s) * st.mean(nongrads) - prop_cost(x) - fixed / x


def growth_best_frac(grads, nongrads, s, x=0.05) -> float:
    """Share of the bankroll that maximises E log(bankroll) a trade, proportional costs at x SOL. Fixed fees cost
    ~fixed/bankroll of log growth a trade whatever the share (as long as the trade clears the minimum), so they lower
    the growth, not the best share; the trade's own impact lowers the best share as trades grow."""
    g, n = np.array(grads) - prop_cost(x), np.array(nongrads) - prop_cost(x)
    best, best_f = 0.0, 0.0
    for f in np.arange(0.001, 0.30, 0.001):
        v = s * np.log1p(f * g).mean() + (1 - s) * np.log1p(f * n).mean()
        if v > best:
            best, best_f = v, f
    return best_f


def draws(n_grads: int, n_nongrads: int):
    rng = np.random.default_rng(SEED)
    u = rng.random((RUNS, DAYS, TRADES), dtype=np.float32)
    ig = rng.integers(0, n_grads, (RUNS, DAYS, TRADES), dtype=np.int16)
    ing = rng.integers(0, n_nongrads, (RUNS, DAYS, TRADES), dtype=np.int16)
    return u, ig, ing


def simulate(dr, grads, nongrads, s, bank, frac, policy, fixed, minimum, impact=True, limit=0.08,
             prop=PROP) -> dict:
    """One cell: RUNS runs of DAYS days. policy "raise" (paper) or "skip" (real money) for sizes under `minimum`."""
    u, ig, ing = dr
    g, n = np.asarray(grads), np.asarray(nongrads)
    eq = np.full(RUNS, bank)
    peak, maxdd = eq.copy(), np.zeros(RUNS)
    paused_until = np.full(RUNS, -1)
    hits = np.zeros((RUNS, DAYS), dtype=bool)
    trades = np.zeros(RUNS)
    cap_pct, reserve, max_sol = RISK.max_position_pct / 100, RISK.reserve_sol, RISK.max_position_sol
    weekly, window, pause = RISK.weekly_limit_hits, RISK.weekly_window_days, RISK.weekly_pause_days
    for d in range(DAYS):
        r = np.where(u[:, d] < s, g[ig[:, d]], n[ing[:, d]])
        open_ = d > paused_until
        start = eq.copy()
        for t in range(TRADES):
            x = np.minimum(np.minimum(frac * eq, max_sol), eq - reserve)
            small = x < minimum
            if policy == "raise":   # risk.size_position(floor_to_min=True): only while every cap still allows it
                ok = (eq * cap_pct >= minimum) & (eq - reserve >= minimum)
                x = np.where(small, np.where(ok, minimum, 0.0), x)
            else:
                x = np.where(small, 0.0, x)
            go = open_ & (x > 0)
            cost = prop_cost(x) - PROP + prop if impact else prop
            eq = np.where(go, eq + x * (r[:, t] - cost) - fixed, eq)
            trades += go
            peak = np.maximum(peak, eq)
            maxdd = np.maximum(maxdd, 1 - eq / peak)
            if limit:
                hit = go & (eq <= start * (1 - limit))
                if hit.any():
                    open_ = open_ & ~hit
                    hits[hit, d] = True
                    if weekly:
                        fire = hit & (hits[:, max(0, d - window + 1): d + 1].sum(1) >= weekly)
                        paused_until = np.where(fire, d + pause, paused_until)
                        hits[fire] = False
    end = eq / bank
    return {"median": float(np.median(end)), "p10": float(np.sort(end)[RUNS // 10]),
            "below": float((end < 1 - 1e-9).mean()), "dd30": float((maxdd >= 0.30).mean()),
            "dd25": float((maxdd >= RISK.max_drawdown_pct / 100).mean()), "tpd": float(trades.mean() / DAYS),
            "sol": float(np.median(eq - bank))}


def main() -> None:
    grads, nongrads = pause_rule_study.outcome_pools()
    fc = fixed_costs()
    fixed = sum(fc.values())
    minimum = RISK.min_position_sol
    print(f"outcome pools: {len(grads)} October graduates (mean {st.mean(grads):+.1%} before costs), "
          f"{len(nongrads)} never-graduates (mean {st.mean(nongrads):+.1%})")

    print("\n== 1. fixed SOL per live round trip (router build, code defaults)")
    print(f"   buy   {fc['buy']:.7f}  = base 0.000005 + strategies.boost.priority_fee_sol {BOOST.priority_fee_sol} "
          f"(over a {EXE.build_compute_units:,}-CU limit)")
    print(f"   sale  {fc['sale']:.7f}  = base 0.000005 + execution.priority_fee_sol {EXE.priority_fee_sol} "
          f"(x3 = {BASE_FEE_SOL + 3 * EXE.priority_fee_sol:.6f} if urgent)")
    print(f"   close {fc['close']:.7f}  = base + {10_000 + accounts.CU_PER_ACCOUNT:,} CU x "
          f"{accounts.CU_PRICE_MICRO_LAMPORTS:,} micro-lamports (live books {CLOSE_ACCOUNT_FEE_SOL})")
    print(f"   total {fixed:.7f} SOL; the token account's rent {TOKEN_ACCOUNT_RENT_SOL} SOL is paid in the buy and "
          f"refunded by the close")
    print(f"   at 70 trades a day: {fixed * TRADES:.4f} SOL a day, {fixed * TRADES * DAYS:.3f} SOL in {DAYS} days")
    alt = sum(fixed_costs(0.00002).values())
    print(f"   with a 0.00002 SOL buy fee (Ideas #272): {alt:.7f}")
    print(f"\n   {'trade SOL':>9} {'fixed %':>8} {'prop %':>7} {'total %':>8}   mean trade after all costs at "
          + " / ".join(f"{s:.0%}" for s in SHARES))
    for x in (0.005, 0.01, 0.02, 0.03, 0.05, 0.1, 0.2, 0.5):
        print(f"   {x:>9} {fixed / x:>8.2%} {prop_cost(x):>7.2%} {fixed / x + prop_cost(x):>8.2%}   "
              + " / ".join(f"{mean_trade(grads, nongrads, s, x, fixed):+.2%}" for s in SHARES))
    for s in SHARES:
        e = mean_trade(grads, nongrads, s, REF_SIZE, 0.0)
        be = fixed / e if e > 0 else math.inf
        print(f"   {s:.0%} graduating: {e:+.2%} a trade before fixed fees; break-even size {be:.4f} SOL; growth-best "
              f"share of the bankroll {growth_best_frac(grads, nongrads, s):.1%}")

    dr = draws(len(grads), len(nongrads))
    print(f"\n== check: no fixed fee, no minimum, flat 3% (pause_rule_study's 8% + weekly rule at 85%: "
          f"1% 1.21 / 0.72, 2% 1.11 / 0.51, 5% 0.76 / 0.24)")
    for f in (0.01, 0.02, 0.05):
        r = simulate(dr, grads, nongrads, 0.85, 1.0, f, "skip", 0.0, 0.0, impact=False)
        print(f"   {f:.0%}: {r['median']:.2f} / {r['p10']:.2f}, below start {r['below']:.0%}, 30% under peak "
              f"{r['dd30']:.0%}")

    print(f"\n== 2. {RUNS} runs of {DAYS} days, {TRADES} trades a day, fixed {fixed:.6f} SOL a trade, minimum "
          f"{minimum} SOL. Ending bankroll x the start: median / worst 10%, share below start, share ever 30% (25%: "
          f"the kill switch) under peak, trades a day, median gain SOL")
    for s in SHARES:
        print(f"\n   -- {s:.0%} graduating")
        print(f"   {'bank':>4} {'size':>4} | {'paper: raised to the minimum (none under 0.625 SOL)':<50} | {'real money: skip under the minimum'}")
        for bank in BANKS:
            for f in FRACS:
                cells = []
                for policy in ("raise", "skip"):
                    r = simulate(dr, grads, nongrads, s, bank, f, policy, fixed, minimum)
                    cells.append(f"{r['median']:>4.2f} / {r['p10']:>4.2f} {r['below']:>4.0%} {r['dd30']:>4.0%} "
                                 f"({r['dd25']:>4.0%}) {r['tpd']:>4.1f}/d {r['sol']:>+6.2f}")
                print(f"   {bank:>4} {f:>4.0%} | {cells[0]:<50} | {cells[1]}", flush=True)

    def row(r: dict) -> str:
        return (f"{r['median']:>4.2f} / {r['p10']:>4.2f} {r['below']:>4.0%} {r['dd30']:>4.0%} ({r['dd25']:>4.0%}) "
                f"{r['tpd']:>4.1f}/d {r['sol']:>+6.2f}")

    low = 0.02
    print(f"\n== 3. real money with risk.min_position_sol lowered to {low} SOL (skip under it), small bankrolls")
    for s in SHARES:
        for bank in (0.8, 1.5, 3.0):
            for f in FRACS:
                r = simulate(dr, grads, nongrads, s, bank, f, "skip", fixed, low)
                print(f"   {s:.0%} {bank:>4} {f:>4.0%}  {row(r)}", flush=True)

    prop = PROP - fixed / REF_SIZE
    print(f"\n== 4. sensitivity, 85% graduating, real money: proportional {prop:.2%} (the audited 3% held the network "
          f"fees of a {REF_SIZE} SOL trade, {fixed / REF_SIZE:.2%}) instead of 3%")
    for bank in (3.0, 5.0, 10.0):
        for f in (0.01, 0.02, 0.03):
            r = simulate(dr, grads, nongrads, 0.85, bank, f, "skip", fixed, minimum, prop=prop)
            print(f"   {bank:>4} {f:>4.0%}  {row(r)}", flush=True)


if __name__ == "__main__":
    main()
