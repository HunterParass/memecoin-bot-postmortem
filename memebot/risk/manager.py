"""Risk manager: position sizing, exposure limits and circuit breakers.

Rules, in order:
  - kill switch: equity down `max_drawdown_pct` from its peak stops all new
    trades until a human resets it (`memebot reset-kill-switch`)
  - daily loss limit: halts new entries until the next UTC day
  - losing streak: a cooldown after N consecutive losses
  - limits on concurrent positions (total and per strategy) and on exposure
  - no re-entry into a token for a while after exiting it; never re-enter
    after an emergency exit
  - size = risk budget / stop distance, then scaled by confidence and
    regime and capped by position %, max SOL, pool share and free cash
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import datetime, timezone

from ..config import RiskConfig
from ..models import Signal
from ..portfolio.portfolio import Portfolio

log = logging.getLogger(__name__)


MANUAL_KILL_PREFIX = "engaged manually"


def utc_day(ts: float) -> str:
    return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%d")


@dataclass
class RiskState:
    peak_equity: float = 0.0
    day: str = ""
    day_start_equity: float = 0.0
    halted_until_day: str | None = None
    halt_reason: str | None = None          # why new entries are paused until halted_until_day
    limit_days: list[str] = field(default_factory=list)   # UTC days the daily loss limit was hit (the weekly rule)
    kill_switch: bool = False
    kill_reason: str | None = None
    consecutive_losses: int = 0
    cooldown_until: float = 0.0
    token_cooldowns: dict[str, float] = field(default_factory=dict)
    blacklist: set[str] = field(default_factory=set)
    # the first live stage's rules on the order record (risk/stage.py): the one that paused new buys ({rule, why,
    # at}) until the owner's reset, and that reset's time (the rules read only the attempts after it)
    stage_pause: dict | None = None
    stage_since: float = 0.0


class RiskManager:
    def __init__(self, cfg: RiskConfig) -> None:
        self.cfg = cfg
        self.state = RiskState()
        # paper mode with risk.paper_ignores_pauses: the pauses are tracked and reported, never enforced
        self.ignore_pauses = False
        # the live stage's rules stop real money only: paper reports them whatever paper_ignores_pauses says
        self.stage_enforced = True
        self.stage_seen: tuple | None = None   # the record those rules last read (risk/stage.fire)

    # ---- equity tracking --------------------------------------------------
    def update_equity(self, equity: float, now: float) -> list[str]:
        """Returns a list of newly-triggered halt messages."""
        msgs: list[str] = []
        s = self.state
        day = utc_day(now)
        if s.day != day:
            s.day = day
            s.day_start_equity = equity
            if s.halted_until_day and s.halted_until_day <= day:
                s.halted_until_day = s.halt_reason = None
        s.peak_equity = max(s.peak_equity, equity)
        if s.peak_equity > 0 and not s.kill_switch:
            dd = (1 - equity / s.peak_equity) * 100
            if dd >= self.cfg.max_drawdown_pct:
                s.kill_switch = True
                s.kill_reason = f"drawdown {dd:.1f}% from peak {s.peak_equity:.3f} SOL"
                msgs.append(f"KILL SWITCH: {s.kill_reason}. " + (
                    "Real money would stop here until reset; paper keeps trading (risk.paper_ignores_pauses)."
                    if self.ignore_pauses else "Trading stopped until manually reset."))
        if s.day_start_equity > 0 and s.halted_until_day is None:
            day_loss = (1 - equity / s.day_start_equity) * 100
            if day_loss >= self.cfg.daily_loss_limit_pct:
                s.halted_until_day, s.halt_reason = self._next_day(day), "daily loss limit"
                msgs.append(f"Daily loss limit hit ({day_loss:.1f}%). " + (
                    f"Real money would pause new entries until {s.halted_until_day} UTC; paper keeps trading."
                    if self.ignore_pauses else f"New entries paused until {s.halted_until_day} UTC."))
                msgs += self._weekly_rule(day)
        return msgs

    def _weekly_rule(self, day: str) -> list[str]:
        """Ideas #293 (your idea): the daily loss limit hit `weekly_limit_hits` times within `weekly_window_days`
        pauses new entries for `weekly_pause_days` more days (research/pause_rule_study.py)."""
        s, c = self.state, self.cfg
        if c.weekly_limit_hits <= 0:
            return []
        today = datetime.strptime(day, "%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp()
        s.limit_days = [d for d in s.limit_days if d != day and today - datetime.strptime(d, "%Y-%m-%d").replace(
            tzinfo=timezone.utc).timestamp() < c.weekly_window_days * 86_400] + [day]
        if len(s.limit_days) < c.weekly_limit_hits:
            return []
        s.halted_until_day = utc_day(today + (c.weekly_pause_days + 1) * 86_400)
        s.halt_reason = f"daily loss limit hit {len(s.limit_days)} times in {c.weekly_window_days} days"
        s.limit_days = []
        return [f"The {s.halt_reason}. " + (
            f"Real money would pause new entries until {s.halted_until_day} UTC; paper keeps trading."
            if self.ignore_pauses else f"New entries paused until {s.halted_until_day} UTC.")]

    @staticmethod
    def _next_day(day: str) -> str:
        d = datetime.strptime(day, "%Y-%m-%d").replace(tzinfo=timezone.utc)
        return utc_day(d.timestamp() + 86_400)

    def on_withdrawal(self, amount_sol: float) -> None:
        """Money moved out of the trading account on purpose (profit sweep): not a loss."""
        s = self.state
        s.peak_equity = max(0.0, s.peak_equity - amount_sol)
        s.day_start_equity = max(0.0, s.day_start_equity - amount_sol)

    def reset_kill_switch(self) -> None:
        self.state.kill_switch = False
        self.state.kill_reason = None
        self.state.peak_equity = 0.0

    def resume(self, equity: float, now: float | None = None) -> None:
        """A human cleared every automatic pause: kill switch, daily loss limit, loss-streak cooldown, a live stage
        rule. Drawdown and today's loss count from the current equity; a cleared stage rule's evidence from `now`."""
        s = self.state
        if s.stage_pause and now is not None:
            s.stage_since = max(s.stage_since, now)
        s.stage_pause = None
        self.reset_kill_switch()
        s.halted_until_day = s.halt_reason = None
        s.limit_days = []
        s.cooldown_until = 0.0
        s.consecutive_losses = 0
        s.day_start_equity = equity

    # ---- trade outcomes -----------------------------------------------------
    def on_position_closed(self, mint: str, pnl_sol: float, now: float, emergency: bool = False,
                           count_streak: bool = True) -> list[str]:
        msgs: list[str] = []
        s = self.state
        s.token_cooldowns[mint] = now + self.cfg.token_reentry_cooldown_minutes * 60
        if emergency:
            s.blacklist.add(mint)
        if not count_streak:
            return msgs
        if pnl_sol < 0:
            s.consecutive_losses += 1
            if s.consecutive_losses >= self.cfg.consecutive_loss_cooldown:
                s.cooldown_until = now + self.cfg.cooldown_minutes * 60
                msgs.append(
                    f"{s.consecutive_losses} losses in a row: cooling down for {self.cfg.cooldown_minutes:.0f} min."
                )
                s.consecutive_losses = 0
        else:
            s.consecutive_losses = 0
        return msgs

    # ---- gates ----------------------------------------------------------------
    def pause(self, now: float) -> str:
        """The automatic pause in force (kill switch, a live stage rule, daily loss limit, loss-streak cooldown),
        or ""."""
        s = self.state
        if s.kill_switch:
            return f"kill switch ({s.kill_reason})"
        if s.stage_pause and self.stage_enforced:   # "paused" first: a BOOST refusal's account class (engine._decision)
            return f"paused by a live stage rule: {s.stage_pause.get('rule')} (until `memebot reset-kill-switch`)"
        if s.halted_until_day and utc_day(now) < s.halted_until_day:
            return f"daily loss limit (paused until {s.halted_until_day})"
        if now < s.cooldown_until:
            return f"loss-streak cooldown ({(s.cooldown_until - now) / 60:.0f} min left)"
        return ""

    def manual_kill(self) -> bool:
        """The kill switch was pulled by a person (Telegram /killswitch), not by the drawdown check."""
        return self.state.kill_switch and (self.state.kill_reason or "").startswith(MANUAL_KILL_PREFIX)

    def can_trade(self, now: float) -> tuple[bool, str]:
        why = self.pause(now)
        # paper ignores the automatic pauses (risk.paper_ignores_pauses); a kill switch a person pulled always holds
        if not why or (self.ignore_pauses and not self.manual_kill()):
            return True, ""
        return False, why

    def can_open(self, sig: Signal, pf: Portfolio, equity: float, now: float,
                 max_per_strategy: int | None = None) -> tuple[bool, str]:
        ok, why = self.can_trade(now)
        if not ok:
            return ok, why
        s = self.state
        if sig.mint in s.blacklist:
            return False, "token blacklisted after emergency exit"
        if s.token_cooldowns.get(sig.mint, 0) > now:
            return False, "token re-entry cooldown"
        if pf.has_position(sig.mint):
            return False, "already holding"
        full = self.slots_full(sig.strategy, pf, max_per_strategy)
        if full:
            return False, full
        if equity > 0 and pf.exposure_sol() / equity * 100 >= self.cfg.max_total_exposure_pct:
            return False, "max total exposure"
        return True, ""

    def slots_full(self, strategy: str, pf: Portfolio, max_per_strategy: int | None = None) -> str:
        """Why a new position of `strategy` has no slot (the position caps), or ""."""
        if len(pf.open_positions()) >= self.cfg.max_open_positions:
            return "max open positions"
        if pf.count_by_strategy(strategy) >= (max_per_strategy or self.cfg.max_positions_per_strategy):
            return f"max positions for {strategy}"
        return ""

    def size_position(
        self,
        sig: Signal,
        equity: float,
        cash: float,
        stop_loss_pct: float,
        regime_multiplier: float,
        sol_price_usd: float | None,
        exposure_sol: float = 0.0,
        floor_to_min: bool = False,
        cap_sol: float | None = None,
    ) -> tuple[float, str]:
        """(size in SOL, the cap that bound it). Below `min_position_sol` the trade is skipped (0.0), unless
        `floor_to_min` (paper keeps measuring after a drawdown): then it trades the minimum if the caps allow."""
        c = self.cfg
        risk_budget = equity * c.risk_per_trade_pct / 100.0
        size = risk_budget / max(0.05, stop_loss_pct / 100.0)
        conf_mult = max(0.5, min(1.25, 1.0 + 0.8 * (sig.confidence - 0.5)))
        size *= conf_mult * regime_multiplier
        caps = {
            "position %": equity * c.max_position_pct / 100.0,
            "max SOL": c.max_position_sol,
            "free cash": cash - c.reserve_sol,
            "exposure": equity * c.max_total_exposure_pct / 100.0 - exposure_sol,
        }
        if cap_sol is not None:
            caps["best size"] = cap_sol   # the money manager (#292): past it, price impact eats the edge
        liq = sig.snapshot.liquidity_usd
        if liq and sol_price_usd:
            caps["pool share"] = liq * c.max_pool_share_pct / 100.0 / sol_price_usd
        binding = ""
        for name, cap in caps.items():
            if cap < size:
                size, binding = cap, name
        if size < c.min_position_sol:
            if floor_to_min and binding in ("", "position %") and min(caps.values()) >= c.min_position_sol:
                return round(c.min_position_sol, 4), "raised to the minimum size (paper keeps measuring)"
            return 0.0, f"size {size:.4f} SOL below minimum (capped by {binding or 'risk budget'})"
        return round(size, 4), binding
