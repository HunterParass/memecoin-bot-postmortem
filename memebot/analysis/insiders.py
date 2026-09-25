"""Who buys first, and who pays for it? Scoring wallets from coins' opening trades.

For each coin, the trades of its first minutes (pump.fun's trade history). For each wallet across coins:

  early coins       coins it bought within `early_s` of launch
  graduated         share of those coins that went on to graduate (when known)
  median hold       first buy to first sell
  followers' result the average return, `horizon_s` later, of other wallets' buys in the 1-10 s after
                    its buys. Negative means the people who bought right behind it lost: it sells into
                    its followers, and copying it makes us one of them.
  launched          coins it opened itself (first trade on the coin: the creator's own buy)

Labels: "dumps on followers", "fast flipper", "creator", "copy candidate" (early on coins that
graduate clearly more often than the coins scanned, holds a while, followers did fine). Graduation
rates only count coins whose outcome is known both ways: early buyers of graduated-only lists all
look perfect. A wallet that hadn't sold by the end of the window counts as holding at least that long. A copy candidate is only a candidate; copy trading still
runs through the guards in strategy/copyguard.py and should be paper-tested.
"""

from __future__ import annotations

import statistics
from collections import defaultdict
from dataclasses import dataclass, field

TS, WALLET, BUY, SOL, TOK, PX = range(6)


@dataclass
class CoinTrades:
    mint: str
    created: float
    graduated: bool | None
    trades: list[list]  # [ts, wallet, is_buy, sol, tokens, price_sol], oldest first


@dataclass
class WalletScore:
    wallet: str
    coins: int = 0
    early_coins: int = 0
    early_graduated: int = 0
    early_known: int = 0
    holds: list[float] = field(default_factory=list)
    follower_rets: list[float] = field(default_factory=list)
    launched: int = 0
    sol_in: float = 0.0

    @property
    def graduated_share(self) -> float | None:
        return self.early_graduated / self.early_known if self.early_known else None

    @property
    def median_hold(self) -> float | None:
        return statistics.median(self.holds) if self.holds else None

    @property
    def followers_avg(self) -> float | None:
        return statistics.mean(self.follower_rets) if len(self.follower_rets) >= 3 else None

    def label(self, min_coins: int = 3, base_rate: float | None = None) -> str:
        fa, hold, gs = self.followers_avg, self.median_hold, self.graduated_share
        if self.early_coins >= min_coins and fa is not None and fa < -10:
            return "dumps on followers"
        if self.launched >= 2:
            return "creator"
        if self.early_coins >= min_coins and hold is not None and hold < 60:
            return "fast flipper"
        bar = min(0.95, (base_rate if base_rate is not None else 0.5) + 0.2)
        if (self.early_known >= min_coins and gs is not None and gs >= bar and (fa is None or fa >= 0)
                and (hold is None or hold >= 60)):
            return "copy candidate"
        return ""


def _price_at(trades: list[list], t: float) -> float | None:
    px = None
    for x in trades:
        if x[TS] > t:
            break
        if x[PX]:
            px = x[PX]
    return px


def score_wallets(coins: list[CoinTrades], early_s: float = 20.0, horizon_s: float = 60.0) -> dict[str, WalletScore]:
    scores: dict[str, WalletScore] = {}
    for coin in coins:
        tr = coin.trades
        if not tr:
            continue
        first_buy: dict[str, list] = {}
        first_sell: dict[str, float] = {}
        for x in tr:
            if x[BUY]:
                first_buy.setdefault(x[WALLET], x)
            elif x[WALLET] in first_buy:
                first_sell.setdefault(x[WALLET], x[TS])
        opener = tr[0][WALLET] if tr[0][BUY] else None
        window_end = tr[-1][TS]
        for w, b in first_buy.items():
            s = scores.setdefault(w, WalletScore(w))
            s.coins += 1
            s.sol_in += b[SOL]
            if w == opener:
                s.launched += 1
            # no sell in the window: it held at least until the window's end
            s.holds.append(first_sell.get(w, window_end) - b[TS])
            if b[TS] - coin.created > early_s:
                continue
            s.early_coins += 1
            if coin.graduated is not None:
                s.early_known += 1
                s.early_graduated += bool(coin.graduated)
            # the wallets that bought 1-10 s behind it: how did they do by horizon_s?
            rets = []
            for f in tr:
                if f[BUY] and f[WALLET] != w and b[TS] + 1 <= f[TS] <= b[TS] + 10 and f[PX]:
                    later = _price_at(tr, f[TS] + horizon_s)
                    if later:
                        rets.append((later / f[PX] - 1) * 100)
            if rets:
                s.follower_rets.append(statistics.mean(rets))
    return scores


def base_rate(coins: list[CoinTrades]) -> float | None:
    """Share of the scanned coins with a known outcome that graduated."""
    known = [c.graduated for c in coins if c.graduated is not None]
    return sum(known) / len(known) if known else None


def ranked(scores: dict[str, WalletScore], min_coins: int = 3,
           base: float | None = None) -> dict[str, list[WalletScore]]:
    """Wallets with a label, grouped by it, most active first."""
    out: dict[str, list[WalletScore]] = defaultdict(list)
    for s in scores.values():
        lab = s.label(min_coins, base)
        if lab:
            out[lab].append(s)
    for lab in out:
        out[lab].sort(key=lambda s: (-s.early_coins, -(s.followers_avg or 0)))
    return out
