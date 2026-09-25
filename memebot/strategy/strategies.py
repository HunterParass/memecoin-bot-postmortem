"""The four entry strategies.

migration  - buy graduated pump.fun tokens after the post-graduation dump
             settles, when buyers step back in (default ON)
momentum   - trend-following on established, liquid tokens with accelerating
             volume (default ON, lowest rug risk)
curve      - enter bonding-curve tokens mid-curve with strong organic flow,
             aiming for the graduation pump (default OFF, highest risk)
copytrade  - act when several tracked wallets buy the same token within a
             short window (default OFF, needs a wallet list). mode: fade flips it:
             a tracked wallet buying is a reason NOT to enter for a while

Every strategy runs only after the hard safety filters have passed.
"""

from __future__ import annotations

from ..constants import PUMP_GRADUATION_MCAP_SOL, PUMP_TOTAL_SUPPLY_TOKENS
from ..models import MarketSnapshot, Signal, Stage
from .base import EvalContext, Strategy


def mcap_vs_graduation(s: MarketSnapshot) -> float | None:
    """Market cap as a multiple of pump.fun's graduation market cap (1.0 = where the pool opened)."""
    if not s.sol_price_usd:
        return None
    mcap = s.market_cap_usd or (s.price_usd * PUMP_TOTAL_SUPPLY_TOKENS if s.price_usd else None)
    return mcap / (PUMP_GRADUATION_MCAP_SOL * s.sol_price_usd) if mcap else None


class MigrationStrategy(Strategy):
    name = "migration"

    def evaluate(self, ctx: EvalContext) -> Signal | None:
        c, s, cfg = ctx.cand, ctx.snap, self.cfg
        if c.stage != Stage.MIGRATED:
            return None
        migrated_at = c.migrated_at or s.pair_created_at
        if migrated_at is None:
            return None
        mins = (ctx.now - migrated_at) / 60.0
        if not (cfg.min_minutes_after_migration <= mins <= cfg.max_minutes_after_migration):
            return None
        if (s.liquidity_usd or 0) < cfg.min_liquidity_usd:
            return None
        if s.price_usd is None:
            return None
        if ctx.peak_price_usd:
            dd = (1 - s.price_usd / ctx.peak_price_usd) * 100
            if dd > cfg.max_drawdown_from_peak_pct:
                return None  # still collapsing
        if cfg.max_drop_from_first_pct and ctx.first_price_usd and ctx.min_price_usd:
            if (1 - ctx.min_price_usd / ctx.first_price_usd) * 100 > cfg.max_drop_from_first_pct:
                return None  # collapsed early after graduation: almost never recovers
        vs_grad = mcap_vs_graduation(s)
        if cfg.max_mcap_vs_graduation and (vs_grad is None or vs_grad > cfg.max_mcap_vs_graduation):
            return None  # already ran well above where the pool opened
        # Buyers must be stepping back in: short-term price turning up with more buys than sells.
        if (s.price_change_5m or 0) <= 0:
            return None
        if s.buys_5m is not None and s.sells_5m is not None and s.buys_5m < s.sells_5m:
            return None
        if ctx.score.total < cfg.min_score:
            return None
        where = f", {vs_grad:.1f}x graduation market cap" if vs_grad else ""
        return self.make_signal(ctx, f"post-migration recovery {mins:.0f}m after graduation{where}")


class MomentumStrategy(Strategy):
    name = "momentum"

    def evaluate(self, ctx: EvalContext) -> Signal | None:
        c, s, cfg = ctx.cand, ctx.snap, self.cfg
        if c.stage not in (Stage.ESTABLISHED, Stage.MIGRATED):
            return None
        age = s.age_hours(ctx.now)
        if age is None or age < cfg.min_age_hours:
            return None
        if (s.liquidity_usd or 0) < cfg.min_liquidity_usd:
            return None
        mc = s.market_cap_usd or 0
        if not (cfg.min_market_cap_usd <= mc <= cfg.max_market_cap_usd):
            return None
        if (s.volume_1h or 0) < cfg.min_volume_1h_usd:
            return None
        pc1h, pc5m = s.price_change_1h, s.price_change_5m
        if pc1h is None or pc5m is None:
            return None
        if pc1h <= 0 or pc1h > cfg.max_price_change_1h_pct:
            return None  # no trend, or already overextended
        if pc5m <= 0:
            return None
        if ctx.score.components.get("volume_accel", 0) < 0.45:
            return None
        if ctx.score.total < cfg.min_score:
            return None
        return self.make_signal(ctx, f"momentum: 1h {pc1h:+.0f}%, 5m {pc5m:+.1f}%, volume accelerating")


class CurveStrategy(Strategy):
    name = "curve"

    def evaluate(self, ctx: EvalContext) -> Signal | None:
        c, f, cfg = ctx.cand, ctx.flow, self.cfg
        if c.stage != Stage.CURVE or f is None:
            return None
        progress = f.progress if f.progress is not None else ctx.snap.curve_progress
        if progress is None or not (cfg.min_progress <= progress <= cfg.max_progress):
            return None
        if f.age_s < cfg.min_age_s or f.age_s > cfg.max_age_minutes * 60:
            return None
        if f.unique_buyers < cfg.min_unique_buyers:
            return None
        if f.creator_sold or f.net_sol <= 0:
            return None
        if f.drawdown_from_peak_pct > 30:
            return None
        if ctx.score.total < cfg.min_score:
            return None
        return self.make_signal(
            ctx,
            f"curve {progress:.0%} filled, {f.unique_buyers} buyers, net +{f.net_sol:.1f} SOL",
        )


class CopyTradeStrategy(Strategy):
    name = "copytrade"

    def evaluate(self, ctx: EvalContext) -> Signal | None:
        cfg = self.cfg
        if getattr(cfg, "mode", "follow") == "fade":
            return None  # fade mode never buys; the engine blocks entries after tracked buys instead
        window = cfg.window_minutes * 60
        recent = [w for w, ts in ctx.copy_buyers.items() if ctx.now - ts <= window]
        if len(recent) < cfg.min_distinct_wallets:
            return None
        if ctx.score.total < cfg.min_score:
            return None
        return self.make_signal(ctx, f"{len(recent)} tracked wallets bought within {cfg.window_minutes:.0f}m")


def build_strategies(strategies_cfg) -> list[Strategy]:
    return [
        MigrationStrategy(strategies_cfg.migration),
        MomentumStrategy(strategies_cfg.momentum),
        CurveStrategy(strategies_cfg.curve),
        CopyTradeStrategy(strategies_cfg.copytrade),
    ]
