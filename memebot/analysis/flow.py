"""Trade-flow analytics from a live trade tape.

Feature families follow "Catching the Rug" (arXiv 2608.20271): trade counts,
unique buyers and sellers, SOL volumes, buy/sell ratios, price change,
volatility and timing. On top of those it adds manipulation detectors for
bundles, wash trading, bump bots, creator selling and sniper rings.
"""

from __future__ import annotations

import math
import time
from collections import defaultdict, deque
from dataclasses import dataclass

from ..data.pumpportal import PumpTrade


@dataclass
class FlowFeatures:
    n_trades: int = 0
    n_buys: int = 0
    n_sells: int = 0
    unique_buyers: int = 0
    unique_sellers: int = 0
    buy_sol: float = 0.0
    sell_sol: float = 0.0
    net_sol: float = 0.0
    buy_sell_count_ratio: float = 0.0
    buy_sell_volume_ratio: float = 0.0
    top_buyer_share: float = 0.0          # largest single buyer's share of buy SOL
    top5_buyer_share: float = 0.0
    early_burst_buyers: int = 0           # distinct buyers within burst window of creation
    creator_sold: bool = False
    creator_sell_sol: float = 0.0
    wash_wallet_share: float = 0.0        # wallets that round-trip repeatedly
    tiny_trade_share: float = 0.0         # bump-bot style dust trades
    trades_per_min: float = 0.0
    trade_accel: float = 1.0              # recent trade rate vs earlier trade rate
    price_change_pct: float = 0.0         # first -> last in window
    drawdown_from_peak_pct: float = 0.0
    volatility: float = 0.0               # stdev of log returns between trades
    progress: float | None = None
    last_price_sol: float | None = None
    sniper_ring_share: float = 0.0        # share of early buyers that are known serial snipers
    holders_estimate: int = 0
    age_s: float = 0.0
    # --- crowd footprints (see CROWD_RESEARCH.md) ---
    early_exited_share: float | None = None  # of the first 20 buyers, share that already sold most of it
    follow_wave: int = 0                  # biggest burst of other wallets buying right after one large buy
    follow_wave_age_s: float | None = None  # how long ago that burst was
    fast_flip_share: float = 0.0          # wallets that bought and sold within 10 s (bots / copy-trade bait)
    repeat_size_share: float = 0.0        # buys with a size repeated 5+ times (bump bots)
    buy_vwap_sol: float | None = None     # the crowd's average buy price in the window (its cost basis)


class TradeTape:
    """Bounded trade history for one token."""

    def __init__(self, mint: str, created_at: float | None = None, creator: str | None = None, maxlen: int = 5000):
        self.mint = mint
        self.created_at = created_at
        self.creator = creator
        self.trades: deque[PumpTrade] = deque(maxlen=maxlen)
        self._seen: set[str] = set()  # signatures merged by add_many (polled feeds overlap)

    def add(self, t: PumpTrade) -> None:
        self.trades.append(t)
        if self.created_at is None:
            self.created_at = t.ts

    def add_many(self, trades: list[PumpTrade]) -> int:
        """Merge a polled batch (overlapping earlier polls) in time order. Returns trades added."""
        if not self._seen and self.trades:
            self._seen = {t.signature for t in self.trades}
        new = [t for t in trades if t.signature not in self._seen]
        if not new:
            return 0
        for t in new:
            self._seen.add(t.signature)
        merged = sorted([*self.trades, *new], key=lambda t: t.ts)
        self.trades = deque(merged, maxlen=self.trades.maxlen)
        if len(self._seen) > 4 * (self.trades.maxlen or 5000):
            self._seen = {t.signature for t in self.trades}
        if self.created_at is None and self.trades:
            self.created_at = self.trades[0].ts
        return len(new)

    def __len__(self) -> int:
        return len(self.trades)


class EarlyBuyerRegistry:
    """Tracks wallets that keep showing up in the first seconds of launches (sniper rings)."""

    def __init__(self, early_window_s: float = 10.0, min_launches: int = 5, horizon_s: float = 86_400.0):
        self.early_window_s = early_window_s
        self.min_launches = min_launches
        self.horizon_s = horizon_s
        self._hits: dict[str, deque[tuple[float, str]]] = defaultdict(deque)

    def observe(self, trade: PumpTrade, created_at: float | None) -> None:
        if not trade.is_buy or created_at is None:
            return
        if trade.ts - created_at > self.early_window_s:
            return
        q = self._hits[trade.trader]
        if q and q[-1][1] == trade.mint:
            return
        q.append((trade.ts, trade.mint))
        cutoff = trade.ts - self.horizon_s
        while q and q[0][0] < cutoff:
            q.popleft()

    def prune(self, now: float) -> None:
        cutoff = now - self.horizon_s
        for w in [w for w, q in self._hits.items() if not q or q[-1][0] < cutoff]:
            self._hits.pop(w, None)

    def is_sniper(self, wallet: str) -> bool:
        return len({m for _, m in self._hits.get(wallet, ())}) >= self.min_launches

    def __len__(self) -> int:
        return sum(1 for w in self._hits if self.is_sniper(w))


class CreatorRegistry:
    """Launch history per creator wallet (serial launcher / known dumper detection)."""

    def __init__(self, horizon_s: float = 86_400.0):
        self.horizon_s = horizon_s
        self._launches: dict[str, deque[float]] = defaultdict(deque)
        self.dumpers: set[str] = set()

    def record_launch(self, creator: str, ts: float | None = None) -> None:
        if not creator:
            return
        ts = ts or time.time()
        q = self._launches[creator]
        q.append(ts)
        cutoff = ts - self.horizon_s
        while q and q[0] < cutoff:
            q.popleft()

    def launches_24h(self, creator: str | None, now: float | None = None) -> int:
        if not creator:
            return 0
        now = now or time.time()
        return sum(1 for t in self._launches.get(creator, ()) if t >= now - self.horizon_s)

    def prune(self, now: float) -> None:
        cutoff = now - self.horizon_s
        for c in [c for c, q in self._launches.items() if not q or q[-1] < cutoff]:
            self._launches.pop(c, None)

    def mark_dumper(self, creator: str | None) -> None:
        if creator:
            self.dumpers.add(creator)


def compute_flow(
    tape: TradeTape,
    now: float | None = None,
    window_s: float | None = None,
    burst_window_s: float = 2.0,
    tiny_trade_sol: float = 0.01,
    snipers: EarlyBuyerRegistry | None = None,
) -> FlowFeatures:
    now = now or time.time()
    trades = [t for t in tape.trades if window_s is None or t.ts >= now - window_s]
    f = FlowFeatures()
    if tape.created_at is not None:
        f.age_s = max(0.0, now - tape.created_at)
    if not trades:
        return f

    buys = [t for t in trades if t.is_buy]
    sells = [t for t in trades if not t.is_buy]
    f.n_trades, f.n_buys, f.n_sells = len(trades), len(buys), len(sells)
    buyer_sol: dict[str, float] = defaultdict(float)
    for t in buys:
        buyer_sol[t.trader] += t.sol_amount
    f.unique_buyers = len(buyer_sol)
    f.unique_sellers = len({t.trader for t in sells})
    f.buy_sol = sum(t.sol_amount for t in buys)
    f.sell_sol = sum(t.sol_amount for t in sells)
    f.net_sol = f.buy_sol - f.sell_sol
    f.buy_sell_count_ratio = f.n_buys / max(1, f.n_sells)
    f.buy_sell_volume_ratio = f.buy_sol / max(1e-9, f.sell_sol) if f.sell_sol else (10.0 if f.buy_sol else 0.0)

    if f.buy_sol > 0:
        ranked = sorted(buyer_sol.values(), reverse=True)
        f.top_buyer_share = ranked[0] / f.buy_sol
        f.top5_buyer_share = sum(ranked[:5]) / f.buy_sol

    created = tape.created_at
    if created is not None:
        early = {t.trader for t in buys if t.ts - created <= burst_window_s}
        f.early_burst_buyers = len(early)
        if snipers is not None:
            early_10 = {t.trader for t in buys if t.ts - created <= snipers.early_window_s}
            if early_10:
                f.sniper_ring_share = sum(1 for w in early_10 if snipers.is_sniper(w)) / len(early_10)

    if tape.creator:
        cs = [t for t in sells if t.trader == tape.creator]
        f.creator_sold = bool(cs)
        f.creator_sell_sol = sum(t.sol_amount for t in cs)

    per_wallet: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    for t in trades:
        per_wallet[t.trader][0 if t.is_buy else 1] += 1
    wash = [w for w, (b, s) in per_wallet.items() if b >= 2 and s >= 2]
    f.wash_wallet_share = len(wash) / max(1, len(per_wallet))
    f.tiny_trade_share = sum(1 for t in trades if t.sol_amount < tiny_trade_sol) / len(trades)

    span = max(1.0, trades[-1].ts - trades[0].ts)
    f.trades_per_min = len(trades) / (span / 60.0)
    mid = trades[0].ts + span / 2
    first_half = sum(1 for t in trades if t.ts < mid)
    second_half = len(trades) - first_half
    f.trade_accel = (second_half + 1) / (first_half + 1)

    prices = [p for p in (t.price_sol for t in trades) if p]
    if prices:
        f.last_price_sol = prices[-1]
        peak = max(prices)
        f.price_change_pct = (prices[-1] / prices[0] - 1.0) * 100.0
        f.drawdown_from_peak_pct = (1.0 - prices[-1] / peak) * 100.0 if peak > 0 else 0.0
        rets = [math.log(b / a) for a, b in zip(prices, prices[1:]) if a > 0 and b > 0]
        if len(rets) >= 2:
            mean = sum(rets) / len(rets)
            f.volatility = math.sqrt(sum((r - mean) ** 2 for r in rets) / (len(rets) - 1))

    f.buy_vwap_sol = (f.buy_sol / sum(t.token_amount for t in buys)) if buys and any(t.token_amount for t in buys) else None
    _crowd_footprints(f, list(tape.trades), trades, created, now)

    f.progress = trades[-1].progress
    balances: dict[str, float] = {}
    for t in trades:
        if t.new_token_balance is not None:
            balances[t.trader] = t.new_token_balance
    f.holders_estimate = sum(1 for b in balances.values() if b > 0) or f.unique_buyers
    return f


EARLY_BUYERS = 20
EARLY_WINDOW_S = 300.0


def _crowd_footprints(f: FlowFeatures, all_trades: list[PumpTrade], window: list[PumpTrade],
                      created: float | None, now: float) -> None:
    """Footprints of predictable players: early buyers still holding, copy-trade waves,
    fast flippers and bump bots."""
    # Early buyers: only meaningful when the tape reaches back to the launch / pool opening.
    if created is not None and all_trades and all_trades[0].ts <= created + 60:
        early: list[str] = []
        for t in all_trades:
            if t.ts > created + EARLY_WINDOW_S or len(early) >= EARLY_BUYERS:
                break
            if t.is_buy and t.trader not in early:
                early.append(t.trader)
        if len(early) >= 5:
            bought: dict[str, float] = defaultdict(float)
            sold: dict[str, float] = defaultdict(float)
            es = set(early)
            for t in all_trades:
                if t.trader in es:
                    (bought if t.is_buy else sold)[t.trader] += t.token_amount
            exited = sum(1 for w in early if bought[w] > 0 and sold[w] >= 0.5 * bought[w])
            f.early_exited_share = exited / len(early)

    buys = [t for t in window if t.is_buy]
    if len(buys) >= 10:
        sizes = sorted(t.sol_amount for t in buys)
        median = sizes[len(sizes) // 2]
        best, best_ts = 0, None
        for i, lead in enumerate(buys):
            if lead.sol_amount < max(3 * median, 0.3):
                continue
            followers: set[str] = set()
            for t in buys[i + 1:]:
                if t.ts - lead.ts > 15:
                    break
                if t.trader != lead.trader:
                    followers.add(t.trader)
            if len(followers) > best:
                best, best_ts = len(followers), lead.ts
        f.follow_wave = best
        f.follow_wave_age_s = (now - best_ts) if best_ts is not None else None
        counts: dict[float, int] = defaultdict(int)
        for t in buys:
            counts[round(t.sol_amount, 4)] += 1
        f.repeat_size_share = sum(1 for t in buys if counts[round(t.sol_amount, 4)] >= 5) / len(buys)

    last_buy: dict[str, float] = {}
    flippers: set[str] = set()
    wallets: set[str] = set()
    for t in window:
        wallets.add(t.trader)
        if t.is_buy:
            last_buy[t.trader] = t.ts
        elif t.trader in last_buy and t.ts - last_buy[t.trader] <= 10:
            flippers.add(t.trader)
    f.fast_flip_share = len(flippers) / max(1, len(wallets))
