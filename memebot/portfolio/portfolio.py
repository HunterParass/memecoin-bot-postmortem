"""Cash and position accounting (in SOL)."""

from __future__ import annotations

from ..models import Fill, Position, PositionStatus, Signal, Stage
from ..utils.version import code_version


class Portfolio:
    def __init__(self, cash_sol: float) -> None:
        self.cash_sol = cash_sol
        self.positions: dict[str, Position] = {}   # open, keyed by mint
        self.closed: list[Position] = []

    def open_positions(self) -> list[Position]:
        return [p for p in self.positions.values() if p.is_open]

    def has_position(self, mint: str) -> bool:
        return mint in self.positions

    def count_by_strategy(self, strategy: str) -> int:
        return sum(1 for p in self.open_positions() if p.strategy == strategy)

    def exposure_sol(self) -> float:
        """Open exposure at cost (conservative, no mark-to-market)."""
        return sum(p.entry_sol * (p.remaining_tokens / p.tokens if p.tokens else 0) for p in self.open_positions())

    def market_value_sol(self, sol_price_usd: float | None) -> float:
        total = 0.0
        for p in self.open_positions():
            if p.last_price_usd and sol_price_usd:
                total += p.unrealized_sol(p.last_price_usd, sol_price_usd)
            else:
                total += p.entry_sol * (p.remaining_tokens / p.tokens if p.tokens else 0)
        return total

    def equity_sol(self, sol_price_usd: float | None) -> float:
        return self.cash_sol + self.market_value_sol(sol_price_usd)

    def risk_equity_sol(self, sol_price_usd: float | None) -> float:
        """Equity for the kill switch and the daily loss limit: open positions count at what they cost when
        they're up, and at their value when they're down. Giving back a paper gain that was never sold isn't
        a loss; a position that is down is."""
        total = self.cash_sol
        for p in self.open_positions():
            cost = p.entry_sol * (p.remaining_tokens / p.tokens if p.tokens else 0)
            if p.last_price_usd and sol_price_usd:
                total += min(cost, p.unrealized_sol(p.last_price_usd, sol_price_usd))
            else:
                total += cost
        return total

    def open_from_fill(self, sig: Signal, fill: Fill, now: float, creator: str | None = None, decimals: int = 6,
                       pos_id: str | None = None) -> Position:
        """`pos_id`: the id the order carried (its attempt records link to the position by it); a new one without."""
        entry_price = fill.price_usd or sig.snapshot.price_usd or 0.0
        pos = Position(
            mint=sig.mint,
            symbol=sig.symbol,
            strategy=sig.strategy,
            stage=sig.stage,
            entry_price_usd=entry_price,
            entry_sol=fill.sol_amount,
            tokens=fill.token_amount,
            opened_at=now,
            fees_sol=fill.fees_sol,
            entry_liquidity_usd=sig.snapshot.liquidity_usd,
            last_price_usd=entry_price,
            last_update=now,
            score=sig.score,
            creator=creator,
            decimals=decimals,
            pair_address=sig.snapshot.pair_address,
            entry_mcap_usd=sig.snapshot.market_cap_usd,
            code_version=code_version(),
        )
        if pos_id:
            pos.id = pos_id
        pos.entry_sig, pos.entry_estimated = fill.signature, fill.estimated
        self.cash_sol -= fill.sol_amount
        self.positions[sig.mint] = pos
        return pos

    def adopt(self, info: dict, fill: Fill, now: float, decimals: int = 6, sol_price: float | None = None) -> Position:
        """A live buy that landed without being settled (the bot stopped while it was out, or its outcome came back
        unknown), opened as the position it would have been, from what was saved before it was sent (engine
        BUYS_IN_FLIGHT_KEY) and its measured fill (live-path audit Oct 15, finding 2)."""
        try:
            stage = Stage(info.get("stage") or Stage.CURVE.value)
        except ValueError:
            stage = Stage.CURVE
        price = fill.price_usd or ((fill.sol_amount * sol_price / fill.token_amount)
                                   if sol_price and fill.token_amount else 0.0) or float(info.get("price_usd") or 0.0)
        pos = Position(
            mint=fill.mint,
            symbol=info.get("symbol") or fill.mint[:6],
            strategy=info.get("strategy") or "boost",
            stage=stage,
            entry_price_usd=price,
            entry_sol=fill.sol_amount,
            tokens=fill.token_amount,
            opened_at=float(info.get("ts") or now),
            fees_sol=fill.fees_sol,
            entry_liquidity_usd=info.get("liquidity_usd"),
            last_price_usd=price,
            last_update=now,
            score=float(info.get("score") or 0.0),
            creator=info.get("creator"),
            decimals=decimals,
            pair_address=info.get("pair_address"),
            code_version=code_version(),
            entry_sig=fill.signature,
            entry_estimated=fill.estimated,
        )
        self.cash_sol -= fill.sol_amount
        self.positions[fill.mint] = pos
        return pos

    def apply_sell(self, pos: Position, fill: Fill, now: float, reason: str) -> bool:
        """Returns True if the position is now fully closed."""
        sold = min(fill.token_amount, pos.remaining_tokens)
        pos.remaining_tokens -= sold
        pos.realized_sol += fill.sol_amount
        if fill.signature and not fill.simulated:
            pos.booked_sigs.append(fill.signature)
        pos.fees_sol += fill.fees_sol
        self.cash_sol += fill.sol_amount
        # Treat dust (<0.5% of the original position) as fully sold.
        if pos.remaining_tokens <= pos.tokens * 0.005:
            pos.remaining_tokens = 0.0
            pos.status = PositionStatus.CLOSED
            pos.closed_at = now
            pos.exit_reason = reason
            self.positions.pop(pos.mint, None)
            self.closed.append(pos)
            return True
        return False

    def write_off(self, pos: Position, now: float, reason: str) -> None:
        """Close a position we can't sell (e.g. no route). Remaining value is written off as zero."""
        pos.remaining_tokens = 0.0
        pos.status = PositionStatus.CLOSED
        pos.closed_at = now
        pos.exit_reason = reason
        self.positions.pop(pos.mint, None)
        self.closed.append(pos)
