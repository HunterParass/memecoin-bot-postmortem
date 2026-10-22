"""Paper trading executor: realistic fills without real money.

Every cost the live bot would pay is modelled: venue fees, aggregator
fees, priority fees and tips, price impact from pool depth, random
adverse slippage, latency, and failed transactions. Paper results should
come out a little worse than a naive backtest, which is intended.
"""

from __future__ import annotations

import logging
import random
from typing import Awaitable, Callable

from ..config import ExecutionConfig, PaperConfig
from ..constants import REF_TOLERANCE
from ..models import Fill, OrderRequest, Side, Stage
from ..risk.costs import CostModel, price_impact_pct, venue_fee_pct
from ..utils.clock import Clock

log = logging.getLogger(__name__)


class PriceUnavailable(Exception):
    """The coin's price couldn't be read again after the latency."""


class PaperExecutor:
    simulated = True

    def __init__(
        self,
        paper: PaperConfig,
        exe: ExecutionConfig,
        clock: Clock | None = None,
        sleep_for_latency: bool = True,
    ) -> None:
        self.paper = paper
        self.costs = CostModel(exe)
        self.rng = random.Random(paper.seed)
        self.clock = clock or Clock()
        self.sleep_for_latency = sleep_for_latency
        # the coin's price read again after the latency (the engine sets it: the curve or the pool on-chain)
        self.requote: Callable[[OrderRequest], Awaitable[float | None]] | None = None

    async def close(self) -> None:
        return None

    async def close_token_accounts(self, mints: list[str] | None = None, protect=()) -> int:
        """Paper mode: the deposit refund is already modelled in the cost model."""
        return 0

    def _impact_pct(self, req: OrderRequest, size_sol: float, sol_price: float) -> float:
        if req.stage == Stage.CURVE:
            return min(10.0, 100.0 * size_sol / 60.0)
        return price_impact_pct(size_sol, req.liquidity_usd, sol_price)

    async def _latency(self) -> None:
        if self.sleep_for_latency and self.paper.latency_ms > 0:
            await self.clock.sleep(self.paper.latency_ms / 1000.0)

    async def _read_price(self, req: OrderRequest) -> float | None:
        """The coin's price read again when the engine can, else the one the decision saw: once as the order is built
        (live builds its swap at once: the quote its minimum out comes from) and once after the latency (the price it
        fills against). Outside review, finding 4 (Oct 15): the latency was a sleep that didn't move the
        price, so a coin falling while the order was on its way cost paper nothing. A read that fails raises
        PriceUnavailable: live can't trade then either (no route, no simulation), so paper doesn't fill at the
        decision's old price (live-path audit Oct 15, finding 10). No reader, or nothing to read (a curve that just
        completed), keeps the decision's price."""
        if self.requote is not None:
            try:
                p = await self.requote(req)
            except Exception as exc:
                raise PriceUnavailable(str(exc)) from exc
            if p and p > 0:
                return p
        return req.reference_price_usd

    def _fee_pct(self, req: OrderRequest, market_cap: float | None) -> float:
        return (venue_fee_pct(req.stage, market_cap, req.dex_id, req.sol_price_usd)
                + self.costs.aggregator_fee_pct(req.stage, req.token_age_hours))

    @staticmethod
    def _against_pct(side: Side, frm: float | None, to: float | None) -> float:
        """How far a move from `frm` to `to` went against an order, in % of what it pays out (0 for a move its way)."""
        if not frm or not to or frm <= 0 or to <= 0:
            return 0.0
        out = frm / to if side == Side.BUY else to / frm
        return max(0.0, (1 - out) * 100)

    def _route_check(self, req: OrderRequest, build: float | None, landed: float, impact: float, slip: float,
                     fee_pct: float) -> Fill | None:
        """Live's two checks on a swap (tenth outside review, Oct 22: paper filled whatever the price did). Before
        sending: the route's quote at the build, less the slippage, under the floor from the decision's price (less
        the slippage and REF_TOLERANCE) is refused unsent. On-chain: a price that moved past the slippage between the
        build and the landing fails the swap, its fees paid. None when it goes through."""
        s = req.slippage_bps / 10_000
        drift = self._against_pct(req.side, req.reference_price_usd, build)
        quoted = (1 - drift / 100) * (1 - (fee_pct + impact) / 100)
        if req.reference_price_usd and build and quoted * (1 - s) < 1 - s - REF_TOLERANCE:
            return Fill(False, req.side, req.mint, error=f"simulated: the route pays under our price floor (the price "
                                                         f"moved {drift:.1f}% against the order since the decision)",
                        simulated=True)
        moved = self._against_pct(req.side, build, landed)
        if moved + impact + slip > req.slippage_bps / 100.0:
            fees = self.costs.fixed_cost_sol(req.stage, req.priority_fee_sol if req.side == Side.BUY else None)
            return Fill(False, req.side, req.mint, fees_sol=fees, simulated=True,
                        error=f"simulated: slippage {moved + impact + slip:.1f}% > limit (the price moved {moved:.1f}% "
                              f"while it was on its way)")
        return None

    def _slip_pct(self, urgent: bool) -> float:
        base = self.paper.extra_slippage_bps / 100.0
        return self.rng.uniform(0.2, 1.0) * base * (2.0 if urgent else 1.0)

    async def buy(self, req: OrderRequest) -> Fill:
        try:
            build = await self._read_price(req)
        except PriceUnavailable as exc:
            return Fill(False, Side.BUY, req.mint, error=f"simulated: price unavailable ({exc})"[:200], simulated=True)
        await self._latency()
        tx_fee = self.costs.fixed_cost_sol(req.stage, req.priority_fee_sol)
        if self.rng.random() < self.paper.fail_rate:
            return Fill(False, Side.BUY, req.mint, fees_sol=tx_fee, error="simulated: tx failed to land", simulated=True)
        # plus the token-account deposit (lost unless reclaimed after the exit, see close_empty_accounts)
        fixed = tx_fee + self.costs.account_cost_sol()
        try:
            price = await self._read_price(req)
        except PriceUnavailable as exc:
            return Fill(False, Side.BUY, req.mint, error=f"simulated: price unavailable ({exc})"[:200], simulated=True)
        sol_price = req.sol_price_usd
        size = req.sol_amount or 0.0
        if not price or not sol_price or size <= 0:
            return Fill(False, Side.BUY, req.mint, error="simulated: missing price", simulated=True)
        impact = self._impact_pct(req, size, sol_price)
        slip = self._slip_pct(req.urgent)
        fee_pct = self._fee_pct(req, req.market_cap_usd)
        refused = self._route_check(req, build, price, impact, slip, fee_pct)
        if refused is not None:
            return refused
        swap_sol = size * (1 - fee_pct / 100.0)
        fill_price = price * (1 + (impact + slip) / 100.0)
        tokens = swap_sol * sol_price / fill_price
        fees = size * fee_pct / 100.0 + fixed
        return Fill(
            True, Side.BUY, req.mint, sol_amount=size + fixed, token_amount=tokens, price_usd=fill_price,
            fees_sol=fees, signature=f"paper-{self.rng.getrandbits(48):x}", simulated=True,
        )

    async def sell(self, req: OrderRequest) -> Fill:
        try:
            build = await self._read_price(req)
        except PriceUnavailable as exc:
            return Fill(False, Side.SELL, req.mint, error=f"simulated: price unavailable ({exc})"[:200], simulated=True)
        await self._latency()
        fixed = self.costs.fixed_cost_sol(req.stage)
        # Urgent sells use more aggressive fees/slippage, so they land more reliably.
        fail_rate = self.paper.fail_rate * (0.5 if req.urgent else 1.0)
        if self.rng.random() < fail_rate:
            return Fill(False, Side.SELL, req.mint, fees_sol=fixed, error="simulated: tx failed to land", simulated=True)
        try:
            price = await self._read_price(req)
        except PriceUnavailable as exc:
            return Fill(False, Side.SELL, req.mint, error=f"simulated: price unavailable ({exc})"[:200], simulated=True)
        sol_price = req.sol_price_usd
        tokens = req.token_amount or 0.0
        if not price or not sol_price or tokens <= 0:
            return Fill(False, Side.SELL, req.mint, error="simulated: missing price", simulated=True)
        gross_sol = tokens * price / sol_price
        impact = self._impact_pct(req, gross_sol, sol_price)
        slip = self._slip_pct(req.urgent)
        fee_pct = self._fee_pct(req, req.market_cap_usd)
        refused = self._route_check(req, build, price, impact, slip, fee_pct)
        if refused is not None:
            return refused
        fill_price = price * (1 - (impact + slip) / 100.0)
        out_sol = tokens * fill_price / sol_price
        net = out_sol * (1 - fee_pct / 100.0) - fixed
        # signed, as live books it: a near-worthless coin's sale can cost more in fees than it brings (finding 8)
        return Fill(
            True, Side.SELL, req.mint, sol_amount=net, token_amount=tokens, price_usd=fill_price,
            fees_sol=out_sol * fee_pct / 100.0 + fixed, signature=f"paper-{self.rng.getrandbits(48):x}", simulated=True,
        )

    async def swap_to_stable(self, sol_amount: float, sol_price_usd: float | None, stable_mint: str) -> Fill:
        """Simulated SOL -> USDC swap (0.02% fee: SOL-stable is Jupiter's cheapest pair)."""
        await self._latency()
        if not sol_price_usd or sol_amount <= 0:
            return Fill(False, Side.SELL, stable_mint, error="simulated: missing SOL price", simulated=True)
        fixed = self.costs.fixed_cost_sol()
        usd = sol_amount * sol_price_usd * (1 - 0.0002)
        return Fill(True, Side.SELL, stable_mint, sol_amount=sol_amount + fixed, token_amount=usd, price_usd=1.0,
                    fees_sol=fixed + sol_amount * 0.0002, signature=f"paper-{self.rng.getrandbits(48):x}",
                    simulated=True)
