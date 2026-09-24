"""Strategy interface. A strategy looks at one evaluated token and may return a buy Signal."""

from __future__ import annotations

from dataclasses import dataclass, field

from ..analysis.flow import FlowFeatures
from ..models import Candidate, MarketSnapshot, SafetyReport, ScoreCard, Signal


@dataclass
class EvalContext:
    cand: Candidate
    snap: MarketSnapshot
    safety: SafetyReport
    score: ScoreCard
    now: float
    flow: FlowFeatures | None = None
    peak_price_usd: float | None = None
    first_price_usd: float | None = None
    min_price_usd: float | None = None
    copy_buyers: dict[str, float] = field(default_factory=dict)


class Strategy:
    name = "base"

    def __init__(self, cfg) -> None:
        self.cfg = cfg

    @property
    def enabled(self) -> bool:
        return bool(self.cfg.enabled)

    def evaluate(self, ctx: EvalContext) -> Signal | None:  # pragma: no cover - interface
        raise NotImplementedError

    def confidence(self, score: float) -> float:
        """Map score (min_score..100) to confidence (0.3..1.0)."""
        lo = self.cfg.min_score
        return max(0.3, min(1.0, 0.3 + 0.7 * (score - lo) / max(1.0, 100.0 - lo)))

    def make_signal(self, ctx: EvalContext, reason: str, slippage_bps: int | None = None) -> Signal:
        return Signal(
            mint=ctx.cand.mint,
            symbol=ctx.cand.symbol,
            strategy=self.name,
            score=ctx.score.total,
            expected_move_pct=self.cfg.expected_move_pct,
            reason=reason,
            stage=ctx.cand.stage,
            snapshot=ctx.snap,
            confidence=self.confidence(ctx.score.total),
            slippage_bps=slippage_bps,
            ts=ctx.now,
        )
