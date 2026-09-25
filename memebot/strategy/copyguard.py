"""Copy trading without becoming the copied wallet's exit liquidity.

Wallets that know they are copied can buy, let the copiers pump it, and sell into them. Copy-trading
bots defend with rules like these, and so does ours (strategies.copytrade):

  - copy on the leader's own trade, at once (fast path), not on the next watchlist check
  - only the leader's first buy of a coin (adds are often bait)
  - skip if the price is already more than `max_price_move_pct` above the leader's buy
  - skip leaders whose recent holds are shorter than `min_leader_hold_s` (they flip into copiers)
  - when the leader sells any of it, sell all of ours at once (`mirror_sells`)
  - drop a leader whose last `drop_after_copies` copies averaged below `drop_below_avg_pct`

LeaderBook keeps what the bot has seen each leader do (from PumpPortal's account-trade stream) and
the results of our copies, and survives restarts through the store.
"""

from __future__ import annotations

import statistics
from collections import deque
from dataclasses import dataclass, field

STORE_KEY = "copy_leaders"


@dataclass
class LeaderBook:
    open_buys: dict[str, tuple[float, float]] = field(default_factory=dict)   # "wallet|mint" -> (ts, price)
    holds: dict[str, deque] = field(default_factory=dict)                       # wallet -> recent hold seconds
    copies: dict[str, list[float]] = field(default_factory=dict)                # wallet -> our copy returns (%)
    dropped: dict[str, str] = field(default_factory=dict)                       # wallet -> why
    positions: dict[str, str] = field(default_factory=dict)                     # mint we hold -> leader

    @staticmethod
    def _key(wallet: str, mint: str) -> str:
        return f"{wallet}|{mint}"

    def is_first_buy(self, wallet: str, mint: str) -> bool:
        return self._key(wallet, mint) not in self.open_buys

    def on_trade(self, wallet: str, mint: str, is_buy: bool, ts: float, price: float | None) -> None:
        k = self._key(wallet, mint)
        if is_buy:
            self.open_buys.setdefault(k, (ts, price or 0.0))
        elif k in self.open_buys:
            bought_at, _ = self.open_buys.pop(k)
            self.holds.setdefault(wallet, deque(maxlen=20)).append(ts - bought_at)

    def median_hold(self, wallet: str, sample: int) -> float | None:
        h = list(self.holds.get(wallet, ()))[-sample:]
        return statistics.median(h) if len(h) >= min(3, sample) else None

    def allows(self, wallet: str, cfg) -> tuple[bool, str]:
        if wallet in self.dropped:
            return False, f"dropped: {self.dropped[wallet]}"
        hold = self.median_hold(wallet, cfg.leader_hold_sample)
        if hold is not None and hold < cfg.min_leader_hold_s:
            return False, f"flips fast (median hold {hold:.0f}s < {cfg.min_leader_hold_s:.0f}s)"
        return True, ""

    def record_copy(self, wallet: str, ret_pct: float, cfg) -> str | None:
        """Our copy of `wallet` closed. Returns why the leader was dropped, if it was."""
        rets = self.copies.setdefault(wallet, [])
        rets.append(ret_pct)
        del rets[:-50]
        recent = rets[-cfg.drop_after_copies:]
        if len(recent) >= cfg.drop_after_copies and statistics.mean(recent) < cfg.drop_below_avg_pct:
            why = f"last {len(recent)} copies averaged {statistics.mean(recent):+.1f}%"
            self.dropped[wallet] = why
            return why
        return None

    def prune(self, now: float, max_age_s: float = 86_400.0) -> None:
        for k in [k for k, (ts, _) in self.open_buys.items() if now - ts > max_age_s]:
            del self.open_buys[k]

    def to_dict(self) -> dict:
        return {"open_buys": self.open_buys, "holds": {w: list(h) for w, h in self.holds.items()},
                "copies": self.copies, "dropped": self.dropped, "positions": self.positions}

    @classmethod
    def from_dict(cls, d: dict | None) -> "LeaderBook":
        d = d or {}
        return cls(open_buys={k: tuple(v) for k, v in (d.get("open_buys") or {}).items()},
                   holds={w: deque(h, maxlen=20) for w, h in (d.get("holds") or {}).items()},
                   copies=d.get("copies") or {}, dropped=d.get("dropped") or {},
                   positions=d.get("positions") or {})
