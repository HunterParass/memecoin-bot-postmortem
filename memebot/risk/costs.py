"""Round-trip cost model. Most new traders miss this.

Fixed per-transaction costs (priority fee plus Jito tip) are large for small
positions: a 0.005 SOL tip on a 0.1 SOL buy is 5% before the price moves at
all. So is the ~0.002 SOL token-account deposit if it is never reclaimed. A trade is only taken when its expected move clears the full round-trip
cost by a safety multiple.
"""

from __future__ import annotations

from dataclasses import dataclass

from ..config import ExecutionConfig
from ..constants import JUPITER_FEE_DEFAULT_BPS, JUPITER_FEE_NEW_TOKEN_BPS, TOKEN_ACCOUNT_RENT_SOL
from ..models import Stage


# PumpSwap canonical pools, SOL pairs: (market cap in SOL up to, total fee % per side: creator + protocol
# + LP). From pump.fun/docs/fees (Sept 2026). The bonding curve is 1.25% (0.30 creator + 0.95 protocol).
PUMPSWAP_FEE_TIERS_SOL = (
    (420, 1.25), (1470, 1.20), (2460, 1.15), (3440, 1.10), (4420, 1.05), (9820, 1.00), (14740, 0.95),
    (19650, 0.90), (24560, 0.85), (29470, 0.80), (34380, 0.75), (39300, 0.70), (44210, 0.65), (49120, 0.60),
    (54030, 0.55), (58940, 0.525), (63860, 0.50), (68770, 0.475), (73681, 0.45), (78590, 0.425),
    (83500, 0.40), (88400, 0.375), (93330, 0.35), (98240, 0.325),
)


def venue_fee_pct(stage: Stage, market_cap_usd: float | None, dex_id: str | None = None,
                  sol_price_usd: float | None = None) -> float:
    """Per-side venue fee in percent (pump.fun's market-cap tiers)."""
    if stage == Stage.CURVE:
        return 1.25
    dex = (dex_id or "").lower()
    if dex in ("pumpswap", "pumpfun", "pump-amm", "pumpamm"):
        mc_sol = (market_cap_usd or 0) / (sol_price_usd or 150.0)
        for up_to, fee in PUMPSWAP_FEE_TIERS_SOL:
            if mc_sol < up_to:
                return fee
        return 0.30
    return 0.25  # Raydium / Meteora / Orca typical


def price_impact_pct(size_sol: float, liquidity_usd: float | None, sol_price_usd: float | None) -> float:
    """Constant-product impact for a trade of `size_sol` against the SOL side of the pool."""
    if not liquidity_usd or not sol_price_usd or liquidity_usd <= 0:
        return 5.0  # unknown liquidity: assume it's bad
    sol_side = (liquidity_usd / 2.0) / sol_price_usd
    return 100.0 * size_sol / (sol_side + size_sol)


@dataclass
class CostBreakdown:
    venue_pct: float
    aggregator_pct: float
    fixed_pct: float
    impact_pct: float
    slippage_pct: float

    @property
    def total_pct(self) -> float:
        return self.venue_pct + self.aggregator_pct + self.fixed_pct + self.impact_pct + self.slippage_pct


class CostModel:
    def __init__(self, exe: ExecutionConfig) -> None:
        self.exe = exe

    def uses_pumpportal(self, stage: Stage | None) -> bool:
        return stage == Stage.CURVE and self.exe.router == "auto"

    def fixed_cost_sol(self, stage: Stage | None = None, priority_fee_sol: float | None = None) -> float:
        """Per-transaction SOL cost (base fee + priority fee + tip) on the route this trade takes."""
        if self.uses_pumpportal(stage) or self.exe.router == "build":
            fee = self.exe.priority_fee_sol if priority_fee_sol is None else priority_fee_sol
            return 0.000005 + fee + (self.exe.jito_tip_sol if self.uses_pumpportal(stage) else 0.0)
        return 0.000005 + self.exe.jupiter_tx_cost_sol

    def account_cost_sol(self) -> float:
        """Per round trip: the token-account deposit is lost unless we close the account after
        exiting, in which case only the small close transaction is paid."""
        return 0.00001 if self.exe.close_empty_accounts else TOKEN_ACCOUNT_RENT_SOL

    def aggregator_fee_pct(self, stage: Stage, token_age_hours: float | None) -> float:
        if self.exe.router == "build":
            return 0.0   # Jupiter's /build charges no swap fee
        if self.uses_pumpportal(stage):
            return self.exe.aggregator_fee_bps / 100.0
        new = token_age_hours is None or token_age_hours < 24
        return (JUPITER_FEE_NEW_TOKEN_BPS if new else JUPITER_FEE_DEFAULT_BPS) / 100.0

    def round_trip(
        self,
        size_sol: float,
        stage: Stage,
        liquidity_usd: float | None,
        sol_price_usd: float | None,
        market_cap_usd: float | None = None,
        dex_id: str | None = None,
        token_age_hours: float | None = None,
        buy_priority_fee_sol: float | None = None,
    ) -> CostBreakdown:
        size_sol = max(size_sol, 1e-6)
        venue = 2 * venue_fee_pct(stage, market_cap_usd, dex_id, sol_price_usd)
        agg = 2 * self.aggregator_fee_pct(stage, token_age_hours)
        fixed = (self.fixed_cost_sol(stage, buy_priority_fee_sol) + self.fixed_cost_sol(stage)
                 + self.account_cost_sol()) / size_sol * 100.0
        if stage == Stage.CURVE:
            impact = 2 * min(10.0, 100.0 * size_sol / 60.0)  # curve depth is ~30-115 virtual SOL
        else:
            impact = 2 * price_impact_pct(size_sol, liquidity_usd, sol_price_usd)
        slip = 1.0 if stage != Stage.CURVE else 2.0  # typical adverse slippage beyond impact
        return CostBreakdown(venue, agg, fixed, impact, slip)

    def edge_ok(self, expected_move_pct: float, cost: CostBreakdown, min_multiple: float) -> bool:
        return expected_move_pct >= cost.total_pct * min_multiple
