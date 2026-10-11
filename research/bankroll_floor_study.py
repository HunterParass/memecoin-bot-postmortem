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
   every cell sees the same coins. Not modelled: the 25% kill switch (risk.max_drawdown_pct; reported as the share of
   runs that reach it), more than one position at a time, bad stretches. Then: real money with min_position_sol 0.02
   on the small bankrolls; and 2.59% proportional (the audited 3% already held 0.41 points of network fees at 0.053 SOL).

  python research/bankroll_floor_study.py      (~2.5 min)

RESULTS (Oct 11; ending bankroll x start after 8 weeks: median / worst 10%, share ending below start, share ever 30%
under its peak, [share reaching the 25% kill switch])
1. Fixed per live round trip: buy 0.000105 + sale 0.000105 + close 0.0000054 = 0.000215 SOL (0.000135 with Ideas #272's
   0.00002 buy fee). The 0.00151384 SOL token-account rent is paid inside the buy and comes back in full ~5-8 s after
   the sale (the close transaction; the daily catch-all closes any it missed). Fixed as % of the trade: 0.005 SOL 4.31%,
   0.01 2.15%, 0.02 1.08%, 0.05 0.43%, 0.1 0.22%. At 70 trades a day that is 0.015 SOL a day, 0.85 SOL in 8 weeks,
   whatever the size. A trade's mean after all costs (82% / 85% / 88% graduating): 0.01 SOL -3.8 / -1.3 / +1.2%;
   0.02 -2.8 / -0.2 / +2.3; 0.05 -2.2 / +0.34 / +2.85; 0.1 -2.1 / +0.46 / +2.97; 0.5 -2.7 / -0.19 / +2.3 (own impact).
   Break-even trade: 0.028 SOL at 85%, 0.0066 at 88%, none at 82%. Growth-best share (E log, 0.05 SOL costs): 1.7% at
   85%, 8% at 88% (the simulation, with the limits and impact, prefers 1-3%), 0 at 82%.
2. Today's settings on 0.8 SOL: real money never trades (5% of 0.8 = 0.04 SOL < 0.05; risk.size_position skips it).
   Paper raises it to 0.05 (6.25%) until equity is under 0.625 SOL (the 8% position cap), then stops for good: 0.77 /
   0.74 at 85% (86% of runs end stopped, below start), 0.78 / 0.75 at 88% (59%), 0.76 at 82%.
   Real money (skip under 0.05 SOL); cells that never trade are left out:
     85%:  1.5 SOL 5%  0.66 / 0.65 83% (stops under 1.0)   3 SOL 2%  0.83 / 0.82 78% (stops under 2.5)
           3 SOL 3%  0.64 / 0.55 64%   5 SOL 1%  stops after its first loss   5 SOL 2%  0.97 / 0.50 52%
           5 SOL 3%  0.86 / 0.33 58%   10 SOL 1%  1.10 / 0.63 41% 69% [85%]   10 SOL 2%  0.95 / 0.45 53% 99%
           10 SOL 3%  0.78 / 0.32   any 5%: 0.53-0.66
     88%:  1.5 SOL 5%  1.92 / 0.65 42%   3 SOL 2%  3.36 / 0.83 31%   3 SOL 3%  3.73 / 0.84 12% 98%
           5 SOL 2%  3.93 / 1.57 3% 78% [95%]   5 SOL 3%  3.33 / 1.12 8%   10 SOL 1%  2.79 / 1.67 0% 9% [23%]
           10 SOL 2%  3.18 / 1.44 3% 85%   10 SOL 5%  1.50 / 0.53 30%
     82%:  every cell that trades loses: 10 SOL 1% 0.50 / 0.50 98%, 2% 0.37, 5% 0.22; 3 SOL 2% 0.83 (stops)
   Paper-style raise (when it differs): 85% 3 SOL 1% (0.05 SOL = 1.7%) 1.09 / 0.42 45%; 5 SOL 1% 1.08 / 0.58 43%;
   1.5 SOL 1-2% 0.81 / 0.40; 88% 1.5 SOL 1% 3.90 / 1.01 10%; 3 SOL 1% 3.12 / 1.74 2% 24%; 5 SOL 1% 2.86 / 1.68.
   With a 0.05 SOL minimum, real money stops trading as soon as equity x size falls under it: a bankroll started at
   exactly min / size (5 SOL at 1%, 2.5 at 2%) freezes after its first losses. It needs ~2x that to trade through the
   30-50% drawdowns these pools produce (at 1% a trade 59-69% of runs see one at 85%).
3. min_position_sol 0.02 (real money): 85% loses everywhere under 3 SOL (3 SOL 1% 0.91 / 0.66, 2% 0.96 / 0.39): trades of
   0.02-0.04 SOL sit at the break-even. 88%: 1.5 SOL 2% 3.89 / 0.67 13%, 3% 4.00 / 1.00 10%; 3 SOL 1% 2.74 / 1.51 2%
   12% [26%]; 0.8 SOL 5% 2.63 / 0.49 30% (1-2% never trade, 3% stops under 0.67).
4. 2.59% proportional at 85% (real money): 10 SOL 1% 1.28 / 0.74 28%; 5 SOL 2% 1.19 / 0.50 40%; 3 SOL 3% 0.91 / 0.55.
ANSWER: 88%: 3 SOL at 1% with min_position_sol 0.02-0.03 (0.03 SOL trades), or 5 SOL at 2% with the 0.05 minimum
  (0.1 SOL trades). 85%: nothing under ~10 SOL; 10 SOL at 1% (0.1 SOL trades) is the only real-money cell that grows in
  the median, +10% in 8 weeks with 41% of runs below start and the 25% kill switch reached in 85%. 82%: no bankroll or
  size makes money; wait. On 0.8 SOL only 5% a trade with the minimum lowered to 0.02 grows, and only at 88% (2.63 /
  0.49, every run 30% under its peak at some point); paper's forced 6.25% ends stopped under 0.625 SOL in 59-86% of runs.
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
    print("\n== check: no fixed fee, no minimum, flat 3% (pause_rule_study's 8% + weekly rule at 85%: "
          "1% 1.21 / 0.72, 2% 1.11 / 0.51, 5% 0.76 / 0.24)")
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
