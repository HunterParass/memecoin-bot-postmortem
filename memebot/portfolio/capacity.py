"""How much money BOOST can put to work (Ideas #292, research/capacity_study.py).

A bigger trade moves the price against itself twice: the buy on the bonding curve (constant product, ~108 SOL of
virtual SOL at the 85-97% where we buy) and the sale into the new PumpSwap pool (~85 SOL of real SOL plus the BOOST's
virtual SOL, after the slide). Bought or sold in one go, a trade of X SOL loses about X / depth on each side, so the
round trip costs ~2% of the trade per SOL of size. With an edge of E a trade at small size, a trade of X SOL makes
about X * (E - k * X): most at X* = E / 2k (~1 SOL at a 4% edge), nothing at 2 X*. The bot sizes a trade as a share
of its bankroll, so past the bankroll where that share reaches X*, more money adds nothing: it is the "optimal
amount" the money manager grows the bankroll to before banking the rest.
"""

from __future__ import annotations

import math

from ..constants import PUMP_COMPLETE_VIRTUAL_SOL

BUY_FRAC = 0.89            # where the rule buys on average (the home PC's fills: 89.8% of the graduation price)
POOL_DEPTH_SOL = 90.0      # the pool's SOL depth at our sale: ~85 real + the BOOST's virtual, after the slide


def impact_per_sol(buy_frac: float = BUY_FRAC, pool_sol: float = POOL_DEPTH_SOL) -> float:
    """Round-trip price impact, as a fraction of the trade, per SOL of trade size."""
    curve_sol = math.sqrt(buy_frac) * PUMP_COMPLETE_VIRTUAL_SOL   # price ~ virtual SOL^2 on the curve
    return 1.0 / curve_sol + 1.0 / pool_sol


def optimal_size_sol(edge_pct: float) -> float:
    """The trade size that makes the most SOL per trade at a small-size edge of `edge_pct`."""
    return max(0.0, edge_pct / 100.0 / (2.0 * impact_per_sol()))


def profit_per_trade_sol(size_sol: float, edge_pct: float) -> float:
    return size_sol * (edge_pct / 100.0 - impact_per_sol() * size_sol)


def position_fraction(cfg) -> float:
    """The share of the bankroll the bot puts in one BOOST trade (risk.size_position at neutral confidence)."""
    stop = cfg.strategies.boost.sizing_stop_pct or cfg.exits_for("boost").stop_loss_pct
    frac = cfg.risk.risk_per_trade_pct / max(5.0, stop)
    return min(frac, cfg.risk.max_position_pct / 100.0)


def optimal_bankroll_sol(cfg) -> float:
    """The trading bankroll at which a trade reaches its optimum size (or risk.max_position_sol, if smaller)."""
    mm = cfg.money_manager
    size = min(optimal_size_sol(mm.assumed_edge_pct), cfg.risk.max_position_sol)
    frac = position_fraction(cfg)
    return size / frac if frac > 0 else 0.0


def compound_target_sol(cfg, start_sol: float) -> float | None:
    """The bankroll the money manager grows to before banking profits, or None when it is off."""
    mm = cfg.money_manager
    if not mm.enabled:
        return None
    target = optimal_bankroll_sol(cfg) if mm.target_sol == "auto" else float(mm.target_sol)
    return max(target, start_sol)


def size_cap_sol(cfg) -> float | None:
    """With the money manager on: never a trade bigger than the optimum size, whatever the bankroll."""
    mm = cfg.money_manager
    if not (mm.enabled and mm.cap_size_at_optimum):
        return None
    return optimal_size_sol(mm.assumed_edge_pct) or None


def summary_line(cfg, equity_sol: float, start_sol: float) -> str | None:
    target = compound_target_sol(cfg, start_sol)
    if target is None:
        return None
    mm = cfg.money_manager
    how = (f"auto: a trade's best size is ~{optimal_size_sol(mm.assumed_edge_pct):.2f} SOL at a "
           f"{mm.assumed_edge_pct:g}% edge, {position_fraction(cfg):.0%} of the bankroll a trade"
           if mm.target_sol == "auto" else "your setting")
    state = ("growing: profits stay in the bankroll" if equity_sol < target
             else "reached: profits above it go to the vault")
    return f"Money manager: trading bankroll {equity_sol:.3f} of {target:.2f} SOL ({how}); {state}"
