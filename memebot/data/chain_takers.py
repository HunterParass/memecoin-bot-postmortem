"""Coins and wallets for a swap dry run, read from the chain alone (research/LIVE_DRYRUN_NOV08.md).

`memebot swap-check` (and `live-check --swap`, a required box before real money) used pump.fun's web APIs to pick a
coin on the curve and one on PumpSwap and to find wallets to simulate as: a recent buyer with SOL for the buy, a
holder for the sale. Those APIs refuse the home PC since ~Oct 30, so the check found no coins and no wallets. The
same things are on the chain: the boost authority's latest buys name coins in their first minutes on PumpSwap, the
pump.fun program's latest trades name coins still on their curve, and a venue's latest landed transactions name
wallets that just traded it, with their SOL and the coin they hold after it.
"""

from __future__ import annotations

from ..constants import LAMPORTS_PER_SOL, PUMP_PROGRAM, SOL_MINT
from .pool_price import bonding_curve_address, canonical_pool, decode_curve
from .solana_rpc import is_program_owned

BOOST_AUTHORITY = "HTVZVEQMBsNanubDPTs3CxDAEGNFQHJY8c1441iy2S5r"   # PumpSwap's global config, Oct 26 and Nov 8


def tx_keys(tx: dict) -> list[str]:
    """Every account of a getTransaction record (its own keys, then the lookup tables')."""
    msg = ((tx.get("transaction") or {}).get("message") or {})
    keys = [k if isinstance(k, str) else (k or {}).get("pubkey") for k in msg.get("accountKeys") or []]
    loaded = (tx.get("meta") or {}).get("loadedAddresses") or {}
    return keys + list(loaded.get("writable") or []) + list(loaded.get("readonly") or [])


def _payer(tx: dict | None) -> str | None:
    """The fee payer of a landed transaction by a plain wallet (not a program's), else None."""
    meta = (tx or {}).get("meta") or {}
    if not tx or meta.get("err") or not meta.get("postBalances"):
        return None
    keys = tx_keys(tx)
    return keys[0] if keys and keys[0] and not is_program_owned(keys[0]) else None


def _held(meta: dict, owner: str, mint: str, which: str) -> int:
    return sum(int((r.get("uiTokenAmount") or {}).get("amount") or 0) for r in meta.get(which) or []
               if r.get("owner") == owner and r.get("mint") == mint)


def holder_from_tx(tx: dict | None, mint: str, min_sol: float = 0.01) -> tuple[str, int] | None:
    """(the fee payer, its raw balance of `mint` after the transaction) when it holds the coin and some SOL."""
    payer = _payer(tx)
    if payer is None:
        return None
    meta = tx["meta"]
    if int(meta["postBalances"][0]) < min_sol * LAMPORTS_PER_SOL:
        return None
    held = _held(meta, payer, mint, "postTokenBalances")
    return (payer, held) if held > 0 else None


def payer_sol(tx: dict | None) -> tuple[str, float] | None:
    """(the fee payer, its SOL after the transaction) of a landed transaction by a plain wallet."""
    payer = _payer(tx)
    return (payer, int(tx["meta"]["postBalances"][0]) / LAMPORTS_PER_SOL) if payer else None


def trade_row(tx: dict | None, mint: str) -> list | None:
    """One landed transaction as a swap-api trade row, [ts, wallet, is_buy, sol, tokens, price_sol] (the shape
    `memebot swap-check` reads): the fee payer, whether its `mint` balance rose, its SOL and token changes."""
    payer = _payer(tx)
    if payer is None:
        return None
    meta = tx["meta"]
    d_tokens = _held(meta, payer, mint, "postTokenBalances") - _held(meta, payer, mint, "preTokenBalances")
    if d_tokens == 0:
        return None
    try:
        d_sol = (int(meta["postBalances"][0]) - int(meta["preBalances"][0])) / LAMPORTS_PER_SOL
    except (KeyError, IndexError, TypeError, ValueError):
        d_sol = 0.0
    return [tx.get("blockTime"), payer, d_tokens > 0, abs(d_sol), abs(d_tokens) / 1e6, None]


def mint_of_boost_buy(tx: dict | None) -> str | None:
    """The coin the boost authority bought in one of its transactions: the one non-SOL mint in its token balances."""
    meta = (tx or {}).get("meta") or {}
    if not tx or meta.get("err"):
        return None
    mints = {r.get("mint") for r in (meta.get("preTokenBalances") or []) + (meta.get("postTokenBalances") or [])}
    mints -= {SOL_MINT, None}
    return next(iter(mints)) if len(mints) == 1 else None


async def recent_trades(rpc, address: str, mint: str, limit: int = 12, looks: int = 6) -> list[list]:
    """The latest landed trades of `mint` at `address` (its curve or pool) as swap-api-shaped rows, oldest first:
    one getSignaturesForAddress and up to `looks` getTransaction."""
    rows: list[list] = []
    for s in await rpc.get_signatures(address, limit=limit):
        if s.get("err") or looks <= 0:
            continue
        looks -= 1
        row = trade_row(await rpc.get_transaction(s["signature"]), mint)
        if row:
            rows.append(row)
    rows.reverse()
    return rows


async def boost_coins(rpc, n: int = 1, limit: int = 25) -> list[dict]:
    """Up to n coins the boost authority bought in its latest transactions (PumpSwap pools in their first minutes):
    {"mint", "pool", "agent_buy_at"}."""
    out: list[dict] = []
    seen: set[str] = set()
    for s in await rpc.get_signatures(BOOST_AUTHORITY, limit=limit):
        if len(out) >= n:
            break
        if s.get("err"):
            continue
        mint = mint_of_boost_buy(await rpc.get_transaction(s["signature"]))
        if mint and mint not in seen:
            seen.add(mint)
            out.append({"mint": mint, "pool": canonical_pool(mint), "agent_buy_at": s.get("blockTime")})
    return out


async def curve_coins(rpc, n: int = 1, limit: int = 15, looks: int = 6) -> list[dict]:
    """Up to n coins traded on their pump.fun curve in the program's latest transactions and not graduated (the
    curve read on-chain): {"mint", "curve", "frac"}. A trade's token balances name the curve's own token account,
    whose owner is the curve PDA derived from the mint, so nothing is taken on trust."""
    out: list[dict] = []
    seen: set[str] = set()
    for s in await rpc.get_signatures(PUMP_PROGRAM, limit=limit):
        if len(out) >= n or looks <= 0:
            break
        if s.get("err"):
            continue
        looks -= 1
        tx = await rpc.get_transaction(s["signature"])
        meta = (tx or {}).get("meta") or {}
        for r in meta.get("postTokenBalances") or []:
            mint, owner = r.get("mint"), r.get("owner")
            if not mint or mint in seen or mint == SOL_MINT or not owner:
                continue
            try:
                curve = bonding_curve_address(mint)
            except ValueError:
                continue
            if curve != owner:
                continue
            seen.add(mint)
            res = await rpc.call("getAccountInfo", [curve, {"encoding": "base64", "commitment": "confirmed"}])
            data = ((res or {}).get("value") or {}).get("data")
            cp = decode_curve(data[0]) if isinstance(data, list) and data else None
            if cp is not None and not cp.complete and not cp.mayhem:
                out.append({"mint": mint, "curve": curve, "price_sol": cp.price_sol})
                break
    return out
