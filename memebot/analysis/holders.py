"""Holder concentration, counting real wallets only.

`getTokenLargestAccounts` returns token accounts, and some of them belong to
programs: the bonding curve, AMM pool vaults, lockers. Counting those as
"holders" makes every new token look concentrated. Program-derived
addresses are off the ed25519 curve, so any token account whose owner is
off-curve is treated as a program vault and left out.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from ..data.solana_rpc import is_program_owned

BURN_ADDRESSES = {"1nc1nerator11111111111111111111111111111111"}


@dataclass
class HolderStats:
    top1_pct: float = 0.0
    top10_pct: float = 0.0
    creator_pct: float = 0.0
    program_held_pct: float = 0.0
    accounts_checked: int = 0
    top_wallets: list[tuple[str, float]] = field(default_factory=list)


def owner_from_parsed_account(acc: dict | None) -> str | None:
    if not acc:
        return None
    data = acc.get("data")
    if not isinstance(data, dict):
        return None
    return ((data.get("parsed") or {}).get("info") or {}).get("owner")


def compute_holder_stats(
    largest: list[dict],
    owners: dict[str, str | None],
    supply_ui: float,
    creator: str | None = None,
) -> HolderStats:
    stats = HolderStats(accounts_checked=len(largest))
    if supply_ui <= 0:
        return stats
    by_owner: dict[str, float] = {}
    for acc in largest:
        addr = acc.get("address")
        # the raw amount first: Token-2022 coins can scale the "ui" amount (so shares add up to over 100%)
        amount = None
        if acc.get("amount") is not None and acc.get("decimals") is not None:
            try:
                amount = int(acc["amount"]) / 10 ** int(acc["decimals"])
            except (TypeError, ValueError):
                amount = None
        if amount is None:
            amount = acc.get("uiAmount")
        if amount is None:
            try:
                amount = float(acc.get("uiAmountString") or 0)
            except ValueError:
                amount = 0.0
        pct = 100.0 * float(amount) / supply_ui
        owner = owners.get(addr) if addr else None
        if owner is None:
            owner = f"unknown:{addr}"
        elif owner in BURN_ADDRESSES or is_program_owned(owner):
            stats.program_held_pct += pct
            continue
        by_owner[owner] = by_owner.get(owner, 0.0) + pct
    ranked = sorted(by_owner.items(), key=lambda kv: kv[1], reverse=True)
    stats.top_wallets = ranked[:10]
    stats.top1_pct = ranked[0][1] if ranked else 0.0
    stats.top10_pct = sum(p for _, p in ranked[:10])
    if creator:
        stats.creator_pct = by_owner.get(creator, 0.0)
    return stats
