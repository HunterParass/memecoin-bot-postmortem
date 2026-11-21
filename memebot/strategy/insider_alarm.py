"""Sell a BOOST coin when its biggest holders start selling (Ideas #179).

Coins bought at 85% that never graduate lose ~88% with no stop, and price stops don't help: coins crash
through them, and winners dip too. Their insiders give them away first. On full trade histories
(research/insider_exit_study.py), the largest holders at the buy selling a tenth of their bag before
graduation marked most of the losers, often minutes before the price broke, and hardly any winners
(which graduate within a minute or two of the buy).

It can run in watch mode only (`insider_alarm_watch`): it is armed at every trigger that reaches the buy
point, bought or not, and records when it would have fired and at what price, so the report can say what
selling then would have made next to what holding made, on the bot's own coins, before it ever sells.

Live, the holders come from the RPC: at the buy, the largest token accounts (programs such as the bonding
curve left out) and their balances. While the coin is still on the curve, one `getMultipleAccounts` call
reads those same accounts again; once their combined balance has fallen by `share` of what it was, the
alarm fires. A holder that moved tokens to another wallet counts as selling (that usually comes first).
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field

from ..data.solana_rpc import is_program_owned

log = logging.getLogger(__name__)

BURN = {"1nc1nerator11111111111111111111111111111111"}


def _amount(parsed: dict | None) -> float | None:
    """Raw token amount of a parsed token account (0 once it is closed), or None if unreadable."""
    if parsed is None:
        return 0.0   # closed: everything left it
    try:
        info = parsed["data"]["parsed"]["info"]
        return float(info["tokenAmount"]["amount"])
    except (KeyError, TypeError, ValueError):
        return None


@dataclass
class InsiderWatch:
    mint: str
    accounts: dict[str, float]      # token account -> raw balance at the buy
    total: float
    armed_at: float
    sold_share: float = 0.0
    checks: int = 0
    fired: bool = False
    first_at: float | None = None    # watch mode: when it first reached `share` (s after the buy)
    late_at: float | None = None     # ...and when it did so 120 s or more after the buy
    owners: dict[str, str] = field(default_factory=dict)   # token account -> wallet (for the log)
    # the readable accounts' combined balance at the last check (Nov 21: the report-only recorders keep it at every
    # poll, strategy/recorders.py; nothing here reads it)
    balance: float | None = None


class InsiderAlarm:
    def __init__(self, rpc, share: float = 0.10, top_k: int = 19, min_supply_pct: float = 5.0,
                 supply_raw: float = 1e15) -> None:
        self.rpc = rpc
        self.share = share
        self.top_k = top_k
        self.min_supply_pct = min_supply_pct
        self.supply_raw = supply_raw   # pump.fun: 1 billion tokens, 6 decimals
        self.watches: dict[str, InsiderWatch] = {}

    async def arm(self, mint: str, now: float) -> InsiderWatch | None:
        """Snapshot the largest holders of `mint`. None (not watched) if the RPC can't tell, or if they hold
        too little for their selling to mean anything."""
        try:
            largest = await self.rpc.get_largest_accounts(mint)
            addrs = [a["address"] for a in largest if a.get("address")]
            parsed = await self.rpc.get_multiple_accounts_parsed(addrs) if addrs else []
        except Exception as exc:
            log.debug("insider alarm for %s: %s", mint, exc)
            return None
        accounts, owners = {}, {}
        for addr, acc in zip(addrs, parsed):
            try:
                owner = acc["data"]["parsed"]["info"]["owner"]
            except (KeyError, TypeError):
                continue
            amount = _amount(acc)
            if not amount or owner in BURN or is_program_owned(owner):
                continue   # the bonding curve and other program vaults aren't insiders
            accounts[addr], owners[addr] = amount, owner
            if len(accounts) >= self.top_k:
                break
        total = sum(accounts.values())
        if total < self.supply_raw * self.min_supply_pct / 100:
            return None
        w = InsiderWatch(mint, accounts, total, now, owners=owners)
        self.watches[mint] = w
        return w

    async def check(self, mint: str) -> InsiderWatch | None:
        """Re-read the watched accounts. Returns the watch with `fired` set once they have sold `share`."""
        w = self.watches.get(mint)
        if w is None:
            return w
        addrs = list(w.accounts)
        try:
            parsed = await self.rpc.get_multiple_accounts_parsed(addrs)
        except Exception as exc:
            log.debug("insider check for %s: %s", mint, exc)
            return w
        dropped, held = 0.0, 0.0
        for addr, acc in zip(addrs, parsed):
            now_amt = _amount(acc)
            if now_amt is not None:
                dropped += max(0.0, w.accounts[addr] - now_amt)
                held += now_amt
        w.balance = held
        w.checks += 1
        w.sold_share = dropped / w.total
        w.fired = w.sold_share >= self.share
        return w

    def drop(self, mint: str) -> None:
        self.watches.pop(mint, None)
