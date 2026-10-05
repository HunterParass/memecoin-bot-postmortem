"""Sandwich bots, read from a coin's trades (Ideas #235).

A sandwich: in one Solana slot a bot buys just before someone's buy and sells the same tokens just after it,
so the victim fills at the price the bot pushed up and the bot pockets the difference. pump.fun's trade history
gives every trade's slot and its place inside the slot (`slotIndexId`), which is enough to see them. For a sale
it runs the other way (the bot sells first and buys back after).

Paper can't be sandwiched; this measures how often buys and sales of our size are, and, with real money, whether
our own fill was (by its transaction signature).
"""

from __future__ import annotations

from dataclasses import dataclass, field

# The bot's two legs must move about the same tokens (a round trip, not two unrelated trades)
MATCH_TOL = 0.2


@dataclass
class Trade:
    slot: int
    idx: int            # place inside the slot
    wallet: str
    is_buy: bool
    sol: float
    tokens: float
    tx: str = ""
    ts: float = 0.0


@dataclass
class Sandwich:
    slot: int
    bot: str
    side_buy: bool                  # True: the victims bought (the bot bought first); False: they sold
    bot_in_sol: float               # the bot's first leg
    bot_out_sol: float              # its second leg
    victims: list[Trade] = field(default_factory=list)
    span: int = 0                   # transactions between the bot's two legs in the block (an MEV bundle: a few)

    @property
    def profit_sol(self) -> float:
        """What the bot made: about what the victims lost (less the fees the bot paid)."""
        return self.bot_out_sol - self.bot_in_sol if self.side_buy else self.bot_in_sol - self.bot_out_sol

    @property
    def victim_sol(self) -> float:
        return sum(v.sol for v in self.victims)

    def loss_pct(self, victim: Trade) -> float:
        """The victim's share of the bot's profit, as % of the victim's trade."""
        total = self.victim_sol
        return 100.0 * self.profit_sol * (victim.sol / total) / victim.sol if total > 0 and victim.sol > 0 else 0.0


def parse_slot_index(slot_index_id: str) -> tuple[int, int]:
    """pump.fun's slotIndexId ("0004536118590007410000"): 12 digits of slot, then the place inside it."""
    s = str(slot_index_id)
    return int(s[:-10] or 0), int(s[-10:])      # the place: transaction x 10,000 + instruction


def find_sandwiches(trades: list[Trade]) -> list[Sandwich]:
    """Every same-slot sandwich in `trades` (any order): a wallet's buy, other wallets' buys, then that wallet's
    sell of about the same tokens (or sell, others' sells, buy back)."""
    by_slot: dict[int, list[Trade]] = {}
    for t in trades:
        by_slot.setdefault(t.slot, []).append(t)
    out = []
    for slot, ts in by_slot.items():
        if len(ts) < 3:
            continue
        ts.sort(key=lambda t: t.idx)
        used: set[int] = set()
        for i, first in enumerate(ts):
            if i in used:
                continue
            for k in range(i + 1, len(ts)):
                last = ts[k]
                if k in used or last.wallet != first.wallet or last.is_buy == first.is_buy:
                    continue
                victims = [t for t in ts[i + 1:k] if t.wallet != first.wallet and t.is_buy == first.is_buy]
                if victims and abs(last.tokens - first.tokens) <= MATCH_TOL * max(first.tokens, last.tokens):
                    out.append(Sandwich(slot, first.wallet, first.is_buy, first.sol, last.sol, victims,
                                        last.idx // 10_000 - first.idx // 10_000))
                    used.update((i, k))
                break  # this wallet's next opposite trade decides it, sandwich or not
    return out


def sandwich_of(trades: list[Trade], tx: str) -> tuple[Sandwich, Trade] | None:
    """The sandwich our trade (by its signature) was caught in, if any."""
    for s in find_sandwiches(trades):
        for v in s.victims:
            if v.tx == tx:
                return s, v
    return None
