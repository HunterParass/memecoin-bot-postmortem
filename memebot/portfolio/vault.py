"""Profit vault: bank part of every win in USDC so gains aren't given back.

Memecoin profits left in the trading bankroll tend to get traded away. After
each profitable close, `stable_pct` of the profit is queued. Once at least
`min_sweep_sol` is queued, it's swapped SOL -> USDC and set aside. The bot
never trades the vault.

With `only_above_start`, nothing is swept while the trading account is below
its starting bankroll: rebuild first, then bank.

A sweep counts as a withdrawal for the risk manager (peak and day-start
equity are reduced by the same amount), so banking profit never trips the
drawdown kill switch.
"""

from __future__ import annotations

from dataclasses import dataclass

from ..config import ProfitSweepConfig
from .store import Store


@dataclass
class VaultState:
    pending_sol: float = 0.0
    stable_usd: float = 0.0
    swept_sol: float = 0.0
    sweeps: int = 0


class ProfitVault:
    KV_KEY = "vault_state"

    def __init__(self, cfg: ProfitSweepConfig, store: Store) -> None:
        self.cfg = cfg
        self.store = store
        self.state = VaultState(**(store.kv_get(self.KV_KEY) or {}))

    def persist(self) -> None:
        self.store.kv_set(self.KV_KEY, self.state.__dict__)

    def on_close(self, pnl_sol: float) -> None:
        if self.cfg.enabled and pnl_sol > 0:
            self.state.pending_sol += pnl_sol * self.cfg.stable_pct / 100.0
            self.persist()

    def sweep_amount(self, trading_equity_sol: float, start_equity_sol: float, cash_sol: float,
                     reserve_sol: float, compound_target_sol: float | None = None) -> float:
        if not self.cfg.enabled:
            return 0.0
        if compound_target_sol is not None:
            # the money manager (#292): nothing is banked until the bankroll reaches its target, then everything
            # above it (more money than that can't be put to work)
            amount = max(0.0, trading_equity_sol - compound_target_sol)
            amount = min(amount, max(0.0, cash_sol - reserve_sol - 0.02))
            return round(amount, 6) if amount >= self.cfg.min_sweep_sol else 0.0
        if self.state.pending_sol < self.cfg.min_sweep_sol:
            return 0.0
        amount = self.state.pending_sol
        if self.cfg.only_above_start:
            amount = min(amount, max(0.0, trading_equity_sol - start_equity_sol))
        amount = min(amount, max(0.0, cash_sol - reserve_sol - 0.02))
        return round(amount, 6) if amount >= self.cfg.min_sweep_sol else 0.0

    def record_sweep(self, sol: float, usd: float, ts: float, signature: str | None, simulated: bool) -> None:
        s = self.state
        s.pending_sol = max(0.0, s.pending_sol - sol)
        s.stable_usd += usd
        s.swept_sol += sol
        s.sweeps += 1
        self.store.conn.execute(
            "INSERT INTO vault_sweeps(ts, sol_amount, usd_amount, signature, simulated) VALUES (?,?,?,?,?)",
            (ts, sol, usd, signature, int(simulated)),
        )
        self.store.conn.commit()
        self.persist()

    def line(self) -> str:
        s = self.state
        return (f"vault ${s.stable_usd:,.2f} USDC ({s.sweeps} sweeps, {s.swept_sol:.3f} SOL banked, "
                f"{s.pending_sol:.3f} SOL pending)")
