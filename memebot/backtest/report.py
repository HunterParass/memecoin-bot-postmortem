"""Performance statistics from closed positions and the equity curve."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from typing import Iterable


@dataclass
class TradeRecord:
    strategy: str
    pnl_sol: float
    entry_sol: float
    exit_reason: str
    hold_minutes: float

    @property
    def ret_pct(self) -> float:
        return self.pnl_sol / self.entry_sol * 100 if self.entry_sol else 0.0


@dataclass
class PerfReport:
    trades: int = 0
    wins: int = 0
    total_pnl_sol: float = 0.0
    gross_win: float = 0.0
    gross_loss: float = 0.0
    avg_win_pct: float = 0.0
    avg_loss_pct: float = 0.0
    best_pct: float = 0.0
    worst_pct: float = 0.0
    max_drawdown_pct: float = 0.0
    avg_hold_min: float = 0.0
    by_strategy: dict[str, dict] = field(default_factory=dict)
    by_exit: dict[str, int] = field(default_factory=dict)

    @property
    def win_rate(self) -> float:
        return self.wins / self.trades * 100 if self.trades else 0.0

    @property
    def profit_factor(self) -> float:
        return self.gross_win / self.gross_loss if self.gross_loss else float("inf") if self.gross_win else 0.0

    def lines(self) -> list[str]:
        out = [
            f"Trades: {self.trades}   Win rate: {self.win_rate:.1f}%   Profit factor: {self.profit_factor:.2f}",
            f"Total PnL: {self.total_pnl_sol:+.4f} SOL   Max drawdown: {self.max_drawdown_pct:.1f}%",
            f"Avg win: {self.avg_win_pct:+.1f}%   Avg loss: {self.avg_loss_pct:+.1f}%   "
            f"Best: {self.best_pct:+.1f}%   Worst: {self.worst_pct:+.1f}%   Avg hold: {self.avg_hold_min:.0f} min",
        ]
        if self.by_strategy:
            out.append("By strategy:")
            for name, d in sorted(self.by_strategy.items()):
                out.append(f"  {name:10s} trades {d['trades']:4d}  win {d['win_rate']:5.1f}%  pnl {d['pnl']:+.4f} SOL")
        if self.by_exit:
            out.append("Exit reasons:")
            for reason, n in sorted(self.by_exit.items(), key=lambda kv: -kv[1]):
                out.append(f"  {n:4d}  {reason}")
        return out


def exit_bucket(reason: str) -> str:
    r = (reason or "").lower()
    for key in ("emergency", "break-even", "stop loss", "take profit", "trailing", "time stop", "max hold"):
        if key in r:
            return key
    return r[:30] or "unknown"


def max_drawdown(equity: Iterable[float]) -> float:
    peak, mdd = 0.0, 0.0
    for e in equity:
        peak = max(peak, e)
        if peak > 0:
            mdd = max(mdd, (1 - e / peak) * 100)
    return mdd


def build_report(trades: list[TradeRecord], equity: Iterable[float] = ()) -> PerfReport:
    r = PerfReport()
    r.trades = len(trades)
    r.max_drawdown_pct = max_drawdown(equity)
    if not trades:
        return r
    wins = [t for t in trades if t.pnl_sol > 0]
    losses = [t for t in trades if t.pnl_sol <= 0]
    r.wins = len(wins)
    r.total_pnl_sol = sum(t.pnl_sol for t in trades)
    r.gross_win = sum(t.pnl_sol for t in wins)
    r.gross_loss = -sum(t.pnl_sol for t in losses)
    r.avg_win_pct = sum(t.ret_pct for t in wins) / len(wins) if wins else 0.0
    r.avg_loss_pct = sum(t.ret_pct for t in losses) / len(losses) if losses else 0.0
    r.best_pct = max(t.ret_pct for t in trades)
    r.worst_pct = min(t.ret_pct for t in trades)
    r.avg_hold_min = sum(t.hold_minutes for t in trades) / len(trades)
    groups: dict[str, list[TradeRecord]] = defaultdict(list)
    for t in trades:
        groups[t.strategy].append(t)
        b = exit_bucket(t.exit_reason)
        r.by_exit[b] = r.by_exit.get(b, 0) + 1
    for name, ts in groups.items():
        w = sum(1 for t in ts if t.pnl_sol > 0)
        r.by_strategy[name] = {"trades": len(ts), "win_rate": w / len(ts) * 100, "pnl": sum(t.pnl_sol for t in ts)}
    return r


def trades_from_positions(positions) -> list[TradeRecord]:
    out = []
    for p in positions:
        closed_at = p.closed_at or p.opened_at
        out.append(TradeRecord(p.strategy, p.realized_sol - p.entry_sol, p.entry_sol, p.exit_reason or "",
                               (closed_at - p.opened_at) / 60))
    return out


def trades_from_rows(rows) -> list[TradeRecord]:
    return [
        TradeRecord(r["strategy"], r["pnl_sol"] or 0.0, r["entry_sol"] or 0.0, r["exit_reason"] or "",
                    ((r["closed_at"] or r["opened_at"]) - r["opened_at"]) / 60)
        for r in rows
    ]
