"""Shared paths and fixed choices of the token-unlock study (see PLAN.md; nothing here is tuned on returns)."""
import os
from datetime import date

HERE = os.path.dirname(os.path.abspath(__file__))
SCRATCH = os.environ.get(
    "R7U_SCRATCH",
    "/tmp/claude-0/-home-user-ClaudeBot/f62d2d9a-0cec-5214-adbc-86d9abf319f5/scratchpad/r7unlocks",
)

# Recipient groups (DefiLlama's section categories)
TEAM_INV = {"insiders", "privateSale"}  # team, advisors, core contributors; seed/private/strategic investors
ECO = {"noncirculating", "ecosystem", "community"}  # foundation, treasury, ecosystem fund, community reserve
# everything else (publicSale, airdrop, farming, staking, liquidity, ...) is supply but never an event by itself
EXCLUDED_FROM_SUPPLY = {"burned"}

# Time split and data end (PLAN.md section 4)
FIT_END = date(2024, 11, 30)  # events whose day 0 is on or before this date are the fitting set
TEST_START = date(2024, 12, 1)
DATA_END = date(2026, 11, 29)  # last complete UTC day in the downloads
BLIND_FIRST_TRADE = date(2026, 10, 17)  # tokens first traded on or after this day are excluded

# Costs (PLAN.md section 5)
SPOT_FEE = 0.001  # 0.1% a side
PERP_FEE = 0.0005  # 0.05% a side


def perp_slippage(median_quote_vol_usd: float) -> float:
    """Slippage a side by the perp's 30-day median daily quote volume before entry (PLAN.md section 5)."""
    v = median_quote_vol_usd
    if v >= 100e6:
        return 0.0002
    if v >= 20e6:
        return 0.0005
    if v >= 5e6:
        return 0.0010
    return 0.0025
