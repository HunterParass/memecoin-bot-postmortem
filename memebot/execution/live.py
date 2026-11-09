"""Live executor: real transactions on Solana mainnet.

Routing:
  - AMM tokens (and everything when router == "jupiter"): Jupiter Swap V2
    GET /order -> sign locally -> POST /execute (Jupiter lands the tx with
    RTSE slippage and MEV protection)
  - bonding-curve tokens (router == "auto"): PumpPortal trade-local builds an
    unsigned tx -> sign locally -> send via our RPC -> poll for confirmation
  - everything when router == "build": Jupiter's fee-free /build returns the
    route's instructions -> assembled and signed locally (route_build) ->
    simulated (the tokens or SOL must arrive) -> sent via our RPC

Every trade goes through balance checks. Fills are measured from the landed
transaction's own record (getTransaction: the fee and our SOL and token
balances before and after it), not from quotes and not from the whole wallet,
which other trades change at the same time. A transaction that was sent is
never reported as failed unless the chain says so or its blockhash expired:
otherwise the outcome is "unknown" and the engine treats the coin as possibly
held (live audit, Oct 6).

Each buy and sale is recorded step by step as it goes (execution/attempts.py: the decision, the quote, the build, the
simulation, the send, the landing and the outcome, refusals included), with clock reads only; the record is written
once, after the outcome, and a record that fails never touches the trade.
"""

from __future__ import annotations

import asyncio
import base64
import logging
from typing import Iterable

from ..config import ExecutionConfig
from ..constants import LAMPORTS_PER_SOL, REF_TOLERANCE, SOL_MINT
from ..data.jupiter import Jupiter
from ..data.pumpportal import PumpPortalTrader
from ..data.solana_rpc import SolanaRpc
from ..models import Fill, OrderRequest, Side, Stage
from ..risk.stage import MAX_BUY_QUOTE_AGE_S, STALE_QUOTE
from ..utils.clock import Clock
from ..utils.http import ApiError
from .accounts import plan_reclaim, reclaim_accounts
from .attempts import Recorded, expected_out, note, scaled
from .route_build import BuildError, UnsafeRoute, assemble, token_accounts, token_amount, token_guard
from .wallet import Wallet

log = logging.getLogger(__name__)

UNKNOWN_OUTCOME = "unknown outcome"   # a sent transaction we couldn't settle: it may have landed
NOT_JOURNALED = "not sent: the buy couldn't be journaled first"   # nothing went out
# Outside review, round 5 (an attacker controlling one API or one RPC node, Oct 16): routes built whole by someone
# else (Jupiter's /order, PumpPortal) can only be simulated, and a simulation shows balances, not where each
# instruction sends what. Live trades and sweeps go through /build only, whose every instruction check_route reads.
UNCHECKED_ROUTER = ("not sent: execution.router {!r} builds whole transactions this bot can't check instruction by "
                    "instruction; real money uses router: build")
UNSAFE_ROUTE = "unsafe route"         # a /build route refused before signing (route_build.check_route)
EXPIRY_WAIT_S = 90.0                  # a blockhash is good for ~150 blocks (~30 s at 200 ms slots, 60 s at 400 ms)
CLOSE_ACCOUNT_FEE_SOL = 0.00001       # closing the emptied token account after the exit (5,000-5,440 lamports)
BASE_FEE_SOL = 0.000005               # the signature fee every landed transaction pays, even one that fails
ORDER_FEE_SOL = 0.005                 # what a Jupiter /order transaction may pay on top (its priority fee, tip)
BUILD_FRESH_S = 10.0                  # a /build route older than this when its checks finish is built again
SLOT_S = 0.2                          # Solana's slot time since Oct 9 (SIMD-0525; measured ~0.22 s)
HEIGHT_CHECK_S = 2.0                  # how often a pending transaction's blockhash is checked for expiry
COMPUTE_MARGIN = 1.3                  # compute limit = what the simulation used x this (+ COMPUTE_PAD)
COMPUTE_PAD = 10_000


def compute_limit(units_used: int | None, configured: int) -> int:
    """The compute unit limit for a swap the simulation says uses `units_used`: that plus a margin, never above the
    configured limit (and the configured limit when the simulation didn't say)."""
    if not units_used or units_used <= 0:
        return configured
    return min(configured, int(units_used * COMPUTE_MARGIN) + COMPUTE_PAD)


def fill_from_tx(tx: dict | None, owner: str, mint: str, new_accounts: Iterable[str] = ()) -> dict | None:
    """Our side of one landed transaction, from getTransaction's meta: {"err", "d_lamports" (our wallet's SOL
    change, fee included), "d_raw" (our token change in raw units), "decimals", "fee" (lamports), "rent" (lamports
    deposited into those of `new_accounts` the transaction created: our token account, whose rent comes back when
    it's closed after the exit)}, or None."""
    meta = (tx or {}).get("meta")
    if not meta:
        return None
    msg = ((tx.get("transaction") or {}).get("message") or {})
    keys = [k if isinstance(k, str) else (k or {}).get("pubkey") for k in msg.get("accountKeys") or []]
    loaded = meta.get("loadedAddresses") or {}
    keys += list(loaded.get("writable") or []) + list(loaded.get("readonly") or [])
    if owner not in keys:
        return None
    i = keys.index(owner)
    try:
        d_lamports = int(meta["postBalances"][i]) - int(meta["preBalances"][i])
    except (KeyError, IndexError, TypeError, ValueError):
        return None

    def tok(rows) -> tuple[int, int | None]:
        total, dec = 0, None
        for r in rows or []:
            if r.get("owner") == owner and r.get("mint") == mint:
                ui = r.get("uiTokenAmount") or {}
                total += int(ui.get("amount") or 0)
                dec = ui.get("decimals", dec)
        return total, dec
    pre, dec1 = tok(meta.get("preTokenBalances"))
    post, dec2 = tok(meta.get("postTokenBalances"))
    rent = 0
    for acc in set(new_accounts):
        if acc in keys:
            j = keys.index(acc)
            try:
                before, after = int(meta["preBalances"][j]), int(meta["postBalances"][j])
            except (KeyError, IndexError, TypeError, ValueError):
                continue
            if before == 0 and after > 0:
                rent += after
    return {"err": meta.get("err"), "d_lamports": d_lamports, "d_raw": post - pre,
            "decimals": dec2 if dec2 is not None else dec1, "fee": int(meta.get("fee") or 0), "rent": rent}


def _complete(tx: dict | None) -> bool:
    """A transaction record with everything a fill is read from: its meta (balances before and after, the token
    balances, a list even when empty) and its account keys. Anything less is unresolved, never "no sale"."""
    if not tx:
        return False
    meta = tx.get("meta") or {}
    keys = ((tx.get("transaction") or {}).get("message") or {}).get("accountKeys")
    return (bool(keys) and isinstance(meta.get("preBalances"), list) and isinstance(meta.get("postBalances"), list)
            and isinstance(meta.get("preTokenBalances"), list) and isinstance(meta.get("postTokenBalances"), list))


def _has_key(tx: dict, owner: str) -> bool:
    """Whether `owner` is among a transaction record's account keys (loaded ones included)."""
    msg = ((tx.get("transaction") or {}).get("message") or {})
    keys = [k if isinstance(k, str) else (k or {}).get("pubkey") for k in msg.get("accountKeys") or []]
    loaded = (tx.get("meta") or {}).get("loadedAddresses") or {}
    return owner in keys + list(loaded.get("writable") or []) + list(loaded.get("readonly") or [])


def signature_of(signed: bytes) -> str | None:
    """The transaction's signature, known before sending (so a send that errors can still be looked up)."""
    try:
        from solders.transaction import VersionedTransaction

        return str(VersionedTransaction.from_bytes(signed).signatures[0])
    except Exception:
        return None


class LiveExecutor(Recorded):
    simulated = False
    unchecked_routers = False   # tests of the /order and PumpPortal paths only; never in a real run
    poll_s = 0.8                    # signature status polls while confirming
    expiry_wait_s = EXPIRY_WAIT_S
    meta_tries, meta_wait_s = 8, 1.0   # the node may not have the landed transaction's record at once

    def __init__(
        self,
        exe: ExecutionConfig,
        wallet: Wallet,
        rpc: SolanaRpc,
        jupiter: Jupiter,
        pumpportal: PumpPortalTrader | None,
        clock: Clock | None = None,
        verify_rpc: SolanaRpc | None = None,
    ) -> None:
        self.exe = exe
        self.wallet = wallet
        self.rpc = rpc
        # a second, independent node: a transaction record (what a fill is booked from) counts only when it agrees
        # (round 5: one dishonest node could otherwise report a sale that never landed, with any proceeds)
        self.verify_rpc = verify_rpc
        self.jupiter = jupiter
        self.pumpportal = pumpportal
        self.clock = clock or Clock()
        self._fees = None  # PriorityFeeEstimator, when execution.dynamic_priority_fee is on
        # our token accounts' (delegate, close authority) as last read: the simulation's guard refuses a change to
        # them, not what a spam airdrop already carried (dry run, Nov 8)
        self._authorities: dict[str, tuple[str | None, str | None]] = {}

    async def close(self) -> None:
        return None

    async def close_token_accounts(self, mints: list[str] | None = None, protect: Iterable[str] = ()) -> int:
        """Close our empty token accounts (for `mints`, or all of them) to get the ~0.002 SOL
        deposit in each back. Accounts for mints in `protect` (open positions) are left alone."""
        await asyncio.sleep(3.0)  # let the RPC catch up with the sell that just emptied the account
        accounts = await self.rpc.get_token_accounts(self.wallet.pubkey)
        chosen, _ = plan_reclaim(accounts, protect_mints=protect, only_mints=mints)
        if not chosen:
            return 0
        res = await reclaim_accounts(self.rpc, self.wallet, chosen)
        for err in res.errors:
            log.warning("closing token accounts failed: %s", err)
        if res.closed:
            log.info("closed %d empty token account(s), reclaimed %.5f SOL", res.closed, res.sol_reclaimed)
        return res.closed

    # ---- reconciliation (engine.reconcile_once) -------------------------------------
    async def token_holdings(self) -> dict[str, tuple[int, int]]:
        """Every token in the wallet: mint -> (raw amount, decimals), summed over its token accounts."""
        out: dict[str, tuple[int, int]] = {}
        for acc in await self.rpc.get_token_accounts(self.wallet.pubkey):
            raw, _ = out.get(acc.mint, (0, acc.decimals))
            out[acc.mint] = (raw + acc.amount, acc.decimals)
        return out

    async def token_balance(self, mint: str) -> tuple[int, int]:
        return await self.rpc.get_token_balance(self.wallet.pubkey, mint)

    async def wallet_snapshot(self) -> tuple[int, list]:
        """The wallet's lamports and every token account it owns (one getTokenAccountsByOwner per token program, each
        account's lamports included): what the books check compares with the journal (Oct 26, round 4)."""
        accounts = await self.rpc.get_token_accounts(self.wallet.pubkey)
        return round(await self.rpc.get_balance_sol(self.wallet.pubkey) * LAMPORTS_PER_SOL), accounts

    async def sale_status(self, signature: str, mint: str) -> tuple[str, Fill | None]:
        """A sale whose outcome was unknown, from its transaction record: ("landed", its Fill), ("failed", None) when
        the record shows it failed or sold none of `mint`, or ("missing", None) when the node has no record (yet).
        Missing is not "no sale": the node may lag or have dropped old history (fix review, Oct 15)."""
        tx = await self.rpc.get_transaction(signature)
        meas = fill_from_tx(tx, self.wallet.pubkey, mint) if _complete(tx) else None
        if meas is None:
            # no record, or one we can't read in full (no meta, no account keys, no token balances): unresolved. Only
            # a complete record of a transaction our wallet wasn't in is a failure (fix review, rounds 3-4)
            return ("failed" if _complete(tx) and not _has_key(tx, self.wallet.pubkey) else "missing"), None
        if not await self._agrees(signature, tx, mint):
            return "missing", None
        if meas["err"] or meas["d_raw"] >= 0:
            return "failed", None
        dec = meas["decimals"] if meas["decimals"] is not None else 6
        # signed: a sale of a near-worthless coin can net less than its fees (live-path audit Oct 15, finding 8)
        return "landed", Fill(True, Side.SELL, mint, sol_amount=meas["d_lamports"] / LAMPORTS_PER_SOL,
                              token_amount=-meas["d_raw"] / 10**dec, fees_sol=meas["fee"] / LAMPORTS_PER_SOL,
                              signature=signature)

    async def landed_sale(self, signature: str, mint: str) -> Fill | None:
        """sale_status's Fill when it landed, else None."""
        return (await self.sale_status(signature, mint))[1]

    async def buy_status(self, signature: str, mint: str) -> tuple[str, Fill | None]:
        """A buy whose outcome was unknown (or that was in flight when the bot stopped), from its transaction record:
        ("landed", its Fill), ("failed", None), or ("missing", None) when the node has no record (yet)."""
        try:
            new_accounts = token_accounts(self.wallet.pubkey, mint)
        except ValueError:
            new_accounts = []
        tx = await self.rpc.get_transaction(signature)
        meas = fill_from_tx(tx, self.wallet.pubkey, mint, new_accounts) if _complete(tx) else None
        if meas is None:
            return ("failed" if _complete(tx) and not _has_key(tx, self.wallet.pubkey) else "missing"), None
        if not await self._agrees(signature, tx, mint, new_accounts):
            return "missing", None
        if meas["err"] or meas["d_raw"] <= 0:
            return "failed", None
        dec = meas["decimals"] if meas["decimals"] is not None else 6
        sol = -meas["d_lamports"] / LAMPORTS_PER_SOL
        rent = meas.get("rent", 0) / LAMPORTS_PER_SOL if self.exe.close_empty_accounts else 0.0
        if rent > 0:
            sol = max(0.0, sol - rent) + CLOSE_ACCOUNT_FEE_SOL
        return "landed", Fill(True, Side.BUY, mint, sol_amount=sol, token_amount=meas["d_raw"] / 10**dec,
                              fees_sol=meas["fee"] / LAMPORTS_PER_SOL, signature=signature)

    async def landed_buy(self, signature: str, mint: str) -> Fill | None:
        """buy_status's Fill when it landed, else None."""
        return (await self.buy_status(signature, mint))[1]

    async def _held(self) -> dict[str, int]:
        """Our token accounts that hold tokens (address -> raw amount): a transaction we sign must leave them alone,
        other than the order's own input."""
        accounts = [a for a in await self.rpc.get_token_accounts(self.wallet.pubkey) if a.amount > 0]
        self._authorities.update({a.address: (a.delegate, a.close_authority) for a in accounts})
        return {a.address: a.amount for a in accounts}

    def _spend(self, in_mint: str, amount: int) -> dict[str, int]:
        """What the order may take from our token accounts: its input mint's, up to `amount` raw."""
        return {a: amount for a in token_accounts(self.wallet.pubkey, in_mint)}

    def _use_pumpportal(self, req: OrderRequest) -> bool:
        return self.exe.router == "auto" and req.stage == Stage.CURVE and self.pumpportal is not None

    def _unchecked(self, req: OrderRequest) -> Fill | None:
        if self.exe.router != "build" and not self.unchecked_routers:
            return Fill(False, req.side, req.mint, error=UNCHECKED_ROUTER.format(self.exe.router))
        return None

    def _router_name(self) -> str | None:
        return self.exe.router

    async def buy(self, req: OrderRequest) -> Fill:
        return await self._recorded(req, self._buy)

    async def sell(self, req: OrderRequest) -> Fill:
        return await self._recorded(req, self._sell)

    async def _buy(self, req: OrderRequest) -> Fill:
        if (refused := self._unchecked(req)) is not None:
            return refused
        size = req.sol_amount or 0.0
        balance = await self.rpc.get_balance_sol(self.wallet.pubkey)
        if balance < size + 0.01:
            return Fill(False, Side.BUY, req.mint, error=f"insufficient SOL ({balance:.4f})")
        if self.exe.router == "build":
            return await self._build_trade(req, SOL_MINT, req.mint, int(size * LAMPORTS_PER_SOL))
        if self._use_pumpportal(req):
            return await self._pumpportal_trade(req, "buy", size, denominated_in_sol=True)
        # Never assume 6 decimals: a wrong value would make partial sells sell everything.
        mint_info = await self.rpc.get_mint_info(req.mint)
        decimals = mint_info.decimals if mint_info else req.decimals
        return await self._jupiter_swap(req, SOL_MINT, req.mint, int(size * LAMPORTS_PER_SOL), token_decimals=decimals)

    async def _sell(self, req: OrderRequest) -> Fill:
        if (refused := self._unchecked(req)) is not None:
            return refused
        raw, decimals = await self.rpc.get_token_balance(self.wallet.pubkey, req.mint)
        if raw <= 0:
            return Fill(False, Side.SELL, req.mint, error="no token balance")
        if decimals != req.decimals:
            # the node's decimals turn the order's amount into raw units: one that disagrees with the position's
            # would sell 10x (or a tenth) of it (round 5). pump.fun coins have 6
            return Fill(False, Side.SELL, req.mint, error=f"token decimals disagree: the node says {decimals}, the "
                                                          f"position {req.decimals}; not sent")
        want = int((req.token_amount or 0) * 10**decimals)
        amount = min(raw, want) if want > 0 else raw
        # Selling (almost) everything: sell the exact full balance so no dust is left.
        if amount >= raw * 0.995:
            amount = raw
        if self.exe.router == "build":
            return await self._build_trade(req, req.mint, SOL_MINT, amount, token_read=(raw, decimals))
        if self._use_pumpportal(req):
            pct = "100%" if amount == raw else amount / 10**decimals
            return await self._pumpportal_trade(req, "sell", pct, denominated_in_sol=False)
        return await self._jupiter_swap(req, req.mint, SOL_MINT, amount, token_decimals=decimals)

    # ---- Jupiter ----------------------------------------------------------------
    async def _jupiter_swap(
        self, req: OrderRequest, in_mint: str, out_mint: str, amount: int, token_decimals: int | None = None
    ) -> Fill:
        side, att = req.side, req.attempt
        slippage = None if (self.exe.jupiter_auto_slippage and not req.urgent) else req.slippage_bps
        note(att, "quote_asked", in_raw=amount)
        order = await self.jupiter.order(in_mint, out_mint, amount, taker=self.wallet.pubkey, slippage_bps=slippage)
        quoted_at = self.clock.now()
        # the answer is the quote and the transaction at once
        note(att, ("quoted", "built"), quoted_out=order.out_amount, request_id=getattr(order, "request_id", None))
        if not order.transaction:
            return Fill(False, side, req.mint,
                        error=f"jupiter order not executable: {order.error_code} {order.error_message}")
        if order.price_impact_pct is not None and order.price_impact_pct > req.slippage_bps / 100.0 and not req.urgent:
            return Fill(False, side, req.mint, error=f"price impact {order.price_impact_pct:.1f}% too high")
        # Jupiter lands it, so this is the last look: the same checks as a /build swap, on the unsigned transaction
        me = self.wallet.pubkey
        sol_before, held = await asyncio.gather(self.rpc.get_balance_sol(me), self._held())
        coin = out_mint if side == Side.BUY else in_mint
        tok_before = sum(held.get(a, 0) for a in token_accounts(me, coin))
        # our own slippage, never the response's (round 5: a response saying 100% made the minimum zero), and never
        # under our own price
        min_out = int(order.out_amount * (1 - req.slippage_bps / 10_000))
        ref = self._reference_floor(req, amount, token_decimals if token_decimals is not None else req.decimals)
        note(att, min_out=min_out, floor_out=ref,
             expected_out=expected_out(req, amount, token_decimals if token_decimals is not None else req.decimals))
        if ref is not None and min_out < ref:
            return Fill(False, side, req.mint,
                        error=f"the order's minimum out {min_out} is under our price floor {ref}")
        problem, _ = await self._check_built(order.transaction, req, sol_before, tok_before,
                                             amount / LAMPORTS_PER_SOL if side == Side.BUY else 0.0, min_out,
                                             ORDER_FEE_SOL, held, self._spend(in_mint, amount), out_mint,
                                             third_party=True)
        if problem:
            log.warning("refusing %s of %s: %s", side.value, req.mint, problem)
            return Fill(False, side, req.mint, error=problem)
        signed = self.wallet.sign_tx_b64(order.transaction)
        sig = signature_of(base64.b64decode(signed))
        if (stale := self._stale_quote(req, quoted_at)) is not None:
            return stale
        if not self._before_send(req, sig):
            return Fill(False, side, req.mint, error=NOT_JOURNALED)
        note(att, "sent", signature=sig)
        try:
            res = await self.jupiter.execute(signed, order.request_id)
        except Exception as exc:
            # Jupiter may have landed it before the answer was lost (a timeout): its signature is ours to look up,
            # like any send whose outcome we couldn't settle (live-path audit Oct 15, finding 6)
            log.warning("jupiter execute of %s failed (%s); its outcome is unknown", sig, exc)
            return Fill(False, side, req.mint, signature=sig, error=f"{UNKNOWN_OUTCOME}: execute failed: {exc}"[:300])
        ok = res.get("status") == "Success"
        if not ok:
            return Fill(False, side, req.mint, signature=res.get("signature") or sig,
                        error=f"execute failed: code {res.get('code')} {res.get('error', '')}")
        in_amt = int(res.get("totalInputAmount") or res.get("inputAmountResult") or 0)
        out_amt = int(res.get("totalOutputAmount") or res.get("outputAmountResult") or 0)
        # Jupiter waited for it to land: its answer is the confirmation (this path reads no transaction record)
        note(att, "confirmed", landed_slot=res.get("slot"), paid_out=out_amt)
        decimals = token_decimals if token_decimals is not None else req.decimals
        if side == Side.BUY:
            sol = in_amt / LAMPORTS_PER_SOL
            tokens = out_amt / 10**decimals
        else:
            tokens = in_amt / 10**decimals
            sol = out_amt / LAMPORTS_PER_SOL
        price = (sol * req.sol_price_usd / tokens) if (tokens and req.sol_price_usd) else None
        fee_sol = sol * order.fee_bps / 10_000
        return Fill(True, side, req.mint, sol_amount=sol, token_amount=tokens, price_usd=price,
                    fees_sol=fee_sol, signature=res.get("signature") or sig)

    # ---- PumpPortal (bonding curve) ------------------------------------------
    async def _pumpportal_trade(self, req: OrderRequest, action: str, amount: float | str,
                                denominated_in_sol: bool) -> Fill:
        assert self.pumpportal is not None
        side, att = req.side, req.attempt
        sol_before, (tok_before, decimals), held = await asyncio.gather(
            self.rpc.get_balance_sol(self.wallet.pubkey), self.rpc.get_token_balance(self.wallet.pubkey, req.mint),
            self._held())
        fee = await self._priority_fee(req)   # read before the request, as when it was an argument of it
        note(att, "quote_asked", priority_fee_sol=fee)
        raw_tx = await self.pumpportal.build_trade(
            public_key=self.wallet.pubkey,
            action=action,
            mint=req.mint,
            amount=amount,
            denominated_in_sol=denominated_in_sol,
            slippage_pct=req.slippage_bps / 100.0,
            priority_fee_sol=fee,
        )
        quoted_at = self.clock.now()
        note(att, ("quoted", "built"))   # PumpPortal returns the whole transaction: no quote or minimum apart from it
        sold = 0 if action == "buy" else (tok_before if amount == "100%" else int(float(amount) * 10**decimals))
        note(att, in_raw=scaled(float(amount), LAMPORTS_PER_SOL) if action == "buy" else sold)
        problem = await self._simulate(base64.b64encode(raw_tx).decode(), req, sol_before,
                                       float(amount) if action == "buy" else 0.0, held, tok_before,
                                       self._spend(req.mint, sold))
        note(att, "sim", sim_result=problem or "ok")
        if problem:
            log.warning("refusing %s of %s: %s", action, req.mint, problem)
            return Fill(False, side, req.mint, error=problem)
        signed = self.wallet.sign_tx_bytes(raw_tx)   # only after its checks: the simulating RPC never holds it
        return await self._send_and_measure(req, signed, sol_before, tok_before, decimals,
                                            spend_lamports=int(float(amount) * LAMPORTS_PER_SOL)
                                            if action == "buy" else None, quoted_at=quoted_at)

    async def _agrees(self, signature: str, tx: dict | None, mint: str, new_accounts: Iterable[str] = ()) -> bool:
        """With a second node configured (execution.verify_rpc_url), a transaction record counts only when that node
        returns the same one for our wallet: the same error, SOL and token changes, fee. Without one, the main node
        is trusted (a stated assumption: research/REVIEW_OCT15.md, round 5)."""
        if self.verify_rpc is None:
            return True
        try:
            other = await self.verify_rpc.get_transaction(signature)
        except Exception as exc:
            log.debug("the second node's getTransaction %s failed: %s", signature, exc)
            return False
        if not _complete(other):
            return False
        me = self.wallet.pubkey
        return fill_from_tx(other, me, mint, new_accounts) == fill_from_tx(tx, me, mint, new_accounts)

    def _reference_floor(self, req: OrderRequest, amount: int, decimals: int | None) -> int | None:
        """The least a swap may pay out, from our own price (req.reference_price_usd: the engine's on-chain or
        indexer read, never the route's): what `amount` raw in is worth there, less the order's slippage and
        REF_TOLERANCE. None without a price. Round 5: a route's own quote set its own floor, so a tampered one could
        sell the coin into a pool of the attacker's at almost nothing."""
        price, sol_usd = req.reference_price_usd, req.sol_price_usd
        if not price or not sol_usd or price <= 0 or amount <= 0:
            return None
        dec = decimals if decimals else req.decimals
        keep = max(0.0, 1 - req.slippage_bps / 10_000 - REF_TOLERANCE)
        if req.side == Side.BUY:   # lamports in -> raw tokens out
            expected = amount / LAMPORTS_PER_SOL * sol_usd / price * 10**dec
        else:                      # raw tokens in -> lamports out
            expected = amount / 10**dec * price / sol_usd * LAMPORTS_PER_SOL
        return int(expected * keep)

    def _before_send(self, req: OrderRequest, sig: str | None) -> bool:
        """Hand the signature to the order's journal hook before the transaction first goes out: a bot that dies
        while it settles still knows what it sent (live-path audit Oct 15, finding 2). False when a BUY couldn't be
        journaled: it isn't sent (a missed buy costs nothing; an untracked one can cost the stake). A sale goes out
        anyway, logged: a late exit can cost real money, a sale missing from the journal only a booking that the
        wallet's balance still holds (fix review, Oct 15)."""
        if req.on_send is None or not sig:
            return True
        try:
            req.on_send(sig)
        except Exception as exc:
            log.error("couldn't journal %s before sending it: %s", sig, exc)
            return req.side != Side.BUY
        return True

    def _stale_quote(self, req: OrderRequest, quoted_at: float | None) -> Fill | None:
        """The first live stage: no entry on a quote over 2 s old at the send (research/STATUS.md section 3; Oct 26,
        round 4). The buy is refused unsent: the price it was quoted has moved on, and a missed buy costs nothing.
        Sales are exempt, urgent or not: refusing one leaves the stake in a coin being sold for a reason (each second
        a BOOST sale lands later costs ~1.2 points, Ideas #268), its minimum out is held to our own price floor
        whatever the quote's age, and the 10 s rebuild (BUILD_FRESH_S) still guards its blockhash. So is a profit
        sweep: not an entry, and its floor is $1 a stablecoin."""
        if req.side != Side.BUY or req.strategy == "sweep" or quoted_at is None:
            return None
        age = self.clock.now() - quoted_at
        if age <= MAX_BUY_QUOTE_AGE_S:
            return None
        note(req.attempt, quote_age_s=round(age, 2))
        log.warning("not sending the buy of %s: its quote is %.1f s old", req.mint, age)
        return Fill(False, Side.BUY, req.mint, error=f"{STALE_QUOTE}, {age:.1f} s old at the send (the first live "
                                                     f"stage's limit is {MAX_BUY_QUOTE_AGE_S:g} s)")

    async def _send_and_measure(self, req: OrderRequest, signed: bytes, sol_before: float, tok_before: int,
                                decimals: int | None, last_valid_block_height: int | None = None,
                                spend_lamports: int | None = None, fee_sol: float | None = None,
                                quoted_at: float | None = None) -> Fill:
        """Send a signed transaction through our RPC, settle it, and measure the fill from the transaction's own
        record. Never raises after the send: an outcome we can't settle comes back as UNKNOWN_OUTCOME. A transaction
        that landed and failed still paid its fees: the failed Fill carries them (from its record, else `fee_sol`,
        what it was built to pay). A buy whose quote (`quoted_at`) is too old by now isn't sent (_stale_quote)."""
        side, me, att = req.side, self.wallet.pubkey, req.attempt
        b64 = base64.b64encode(signed).decode()
        sig = signature_of(signed)
        if (stale := self._stale_quote(req, quoted_at)) is not None:
            return stale
        if not self._before_send(req, sig):
            return Fill(False, side, req.mint, error=NOT_JOURNALED)
        note(att, "sent", signature=sig)
        try:
            sent = await self.rpc.send_transaction(b64)
            if sig is None:
                sig = sent
                note(att, signature=sig)
            elif sent and sent != sig:
                # the signature is the transaction's own: a node answering another one is wrong or lying (round 5)
                log.warning("the node answered %s for our transaction %s; following ours", sent, sig)
        except Exception as exc:
            note(att, send_error=str(exc)[:200])
            if sig is None:
                return Fill(False, side, req.mint, error=f"send failed: {exc}")
            log.warning("sending %s failed (%s); checking whether it landed anyway", sig, exc)
        try:
            state, err = await self._confirm(sig, signed, last_valid_block_height, att=att)
        except Exception as exc:   # belt and braces: _confirm guards its own calls
            state, err = "unknown", f"confirmation check failed: {exc}"
        note(att, chain=state)
        if state == "failed":
            return Fill(False, side, req.mint, signature=sig, error=err,
                        fees_sol=await self._fee_paid(sig, fee_sol, att=att))
        if state == "expired":
            return Fill(False, side, req.mint, signature=sig, error=err)
        if state != "confirmed":
            return Fill(False, side, req.mint, signature=sig, error=f"{UNKNOWN_OUTCOME}: {err}")
        meas = None
        estimated = False
        try:
            new_accounts = token_accounts(me, req.mint) if side == Side.BUY else []
        except ValueError:   # not a real address (tests): no rent to find
            new_accounts = []
        for k in range(self.meta_tries):
            try:
                tx = await self.rpc.get_transaction(sig)
                meas = fill_from_tx(tx, me, req.mint, new_accounts)
                if meas is not None and not await self._agrees(sig, tx, req.mint, new_accounts):
                    meas = None   # the second node doesn't have it, or not the same: no record yet
            except Exception as exc:
                log.debug("getTransaction %s failed: %s", sig, exc)
            if meas is not None:
                note(att, record=tx, measured=meas)   # its slot, block time, fees and what it paid
                break
            await asyncio.sleep(self.meta_wait_s)
        if meas is not None:
            if meas["err"]:
                return Fill(False, side, req.mint, signature=sig, error=f"tx error: {meas['err']}",
                            fees_sol=meas["fee"] / LAMPORTS_PER_SOL)
            dec = meas["decimals"] if meas["decimals"] is not None else (decimals or req.decimals)
            # a buy's SOL out, a sale's SOL in: signed, so a sale that nets less than its fees books a loss, not the
            # same amount as a gain (live-path audit Oct 15, finding 8)
            sol = (-meas["d_lamports"] if side == Side.BUY else meas["d_lamports"]) / LAMPORTS_PER_SOL
            tokens = abs(meas["d_raw"]) / 10**dec
            fees = meas["fee"] / LAMPORTS_PER_SOL
            rent = meas.get("rent", 0) / LAMPORTS_PER_SOL if self.exe.close_empty_accounts else 0.0
            if side == Side.BUY and rent > 0:
                # our new token account's rent comes back when it's closed after the exit (engine.reclaim_accounts),
                # so it isn't a cost of this trade: booking it made every live trade read ~3% worse than it was
                # (research/cost_audit_study.py, Ideas #268). The close transaction's fee is booked instead, as in
                # paper.
                sol = max(0.0, sol - rent) + CLOSE_ACCOUNT_FEE_SOL
            if side == Side.BUY and spend_lamports:
                # the fee (plus any other new account's rent)
                fees = max(fees, sol - spend_lamports / LAMPORTS_PER_SOL)
        elif side == Side.SELL or not spend_lamports or self.verify_rpc is not None:
            # The node never returned the record. The wallet's SOL can't stand in for it: another trade settling at
            # the same moment moves it too, and two sales measured that way each booked both (live-path audit Oct
            # 15, finding 5). The sale stays unresolved; its record prices it later (engine._close_missing).
            log.warning("no transaction record for %s yet: its fill stays unknown until the record is found", sig)
            return Fill(False, side, req.mint, signature=sig,
                        error=f"{UNKNOWN_OUTCOME}: confirmed, but the node has no record of it yet")
        else:
            # A buy: the SOL it spent is the order's own (slippage is on the tokens), and the tokens are this coin's,
            # which no other trade moves (one position per coin): neither needs the wallet-wide balance
            log.warning("no transaction record for %s: the buy's tokens read from the wallet, its SOL from the order "
                        "(an estimate the reconciliation corrects from the record later)", sig)
            estimated = True
            tokens = 0.0
            sol = spend_lamports / LAMPORTS_PER_SOL + (fee_sol or 0.0)
            fees = fee_sol or 0.0
            for k in range(self.meta_tries):
                try:
                    tok_after, dec2 = await self.rpc.get_token_balance(me, req.mint)
                except Exception as exc:
                    log.debug("balance read failed: %s", exc)
                    await asyncio.sleep(self.meta_wait_s)
                    continue
                tokens = max(0, tok_after - tok_before) / 10**(dec2 or decimals or req.decimals)
                if tokens > 0:
                    break
                await asyncio.sleep(self.meta_wait_s)
        if tokens <= 0:
            return Fill(False, side, req.mint, signature=sig,
                        error=f"{UNKNOWN_OUTCOME}: confirmed, but no {req.mint[:6]} tokens moved in our record of it")
        price = (sol * req.sol_price_usd / tokens) if (tokens and req.sol_price_usd and sol > 0) else None
        return Fill(True, side, req.mint, sol_amount=sol, token_amount=tokens, price_usd=price, fees_sol=fees,
                    signature=sig, estimated=estimated)

    async def _fee_paid(self, sig: str, fee_sol: float | None, att=None) -> float:
        """What a landed, failed transaction paid (the base fee and its whole priority fee: price x requested units),
        from its record; `fee_sol` (what it was built to pay) when the node doesn't return it. A slippage failure
        on a BOOST sale is retried every 10 s, so leaving this out let the book drift above the wallet (audit Oct 10).
        One look when `fee_sol` is known (it is the fee to within rounding), so the retry isn't held up. The record
        it reads goes to `att` (the order's attempt record) too."""
        tries = 1 if fee_sol else 3
        for k in range(tries):
            try:
                tx = await self.rpc.get_transaction(sig)
                note(att, record=tx)
                meta = (tx or {}).get("meta") or {}
                if meta.get("fee") is not None:
                    return int(meta["fee"]) / LAMPORTS_PER_SOL
            except Exception as exc:
                log.debug("getTransaction %s failed: %s", sig, exc)
            if k < tries - 1:
                await asyncio.sleep(self.meta_wait_s)
        return fee_sol or 0.0

    # ---- Jupiter /build (fee-free, assembled here) -------------------------------
    async def _build_trade(self, req: OrderRequest, in_mint: str, out_mint: str, amount: int,
                           token_read: tuple[int, int] | None = None) -> Fill:
        side, att = req.side, req.attempt
        me = self.wallet.pubkey
        note(att, in_raw=amount)

        async def wallet() -> tuple[float, tuple[int, int], dict[str, int]]:
            # three independent reads at once, not one after another (eleventh outside review: the branch is on the
            # sale's path whenever it takes longer than the route request)
            tok = (asyncio.sleep(0, token_read) if token_read is not None
                   else self.rpc.get_token_balance(me, req.mint))
            sol, tok_read, held = await asyncio.gather(self.rpc.get_balance_sol(me), tok, self._held())
            return sol, tok_read, held

        slots = self.exe.build_blockhash_slots
        extra = {"blockhash_slots": slots} if slots else {}
        # a short-lived blockhash leaves less time between the build and the send: half its life at most
        fresh_s = min(BUILD_FRESH_S, slots * SLOT_S / 2) if slots else BUILD_FRESH_S

        quoted_at = 0.0

        async def route() -> dict:
            nonlocal quoted_at
            note(att, "quote_asked")
            built = await self.jupiter.build(in_mint, out_mint, amount, taker=me, slippage_bps=req.slippage_bps,
                                             **extra)
            # its age runs from here, not from when the wallet reads beside it also came back (Oct 26: a slow read
            # made a stale route look fresh)
            quoted_at = self.clock.now()
            note(att, "quoted")
            return built

        # the wallet reads (the simulation's baseline) run alongside the route request instead of before it: each
        # second a BOOST sale lands later costs ~1.2 points of the stake (research/cost_audit_study.py, Ideas #268)
        read, routed = await asyncio.gather(wallet(), route(), return_exceptions=True)
        if isinstance(read, BaseException):
            raise read
        sol_before, (tok_before, decimals), held = read
        for attempt in range(2):
            if attempt:
                # the first build went stale while it was simulated (a slow RPC: 10 s timeout x 3 tries): at 200 ms
                # slots its blockhash lives ~30 s from the moment Jupiter read it, so it may be dead or nearly so
                # when sent. Build again rather than broadcast what can't land (live audit, Oct 10)
                try:
                    routed = await route()
                except Exception as exc:   # handled below, as for the first build
                    routed = exc
            built_at = quoted_at or self.clock.now()
            try:
                if isinstance(routed, BaseException):
                    raise routed
                build = routed
                # the fee is priced on the accounts this swap write-locks (its pool), not a program id (audit Oct 10)
                fee = await self._priority_fee(req, self._pool_accounts(build, in_mint, out_mint))
                swap = assemble(build, me, self.exe.build_compute_units, fee, mints=(in_mint, out_mint), max_in=amount)
            except UnsafeRoute as exc:
                # a broken or tampered response, not a market problem: nothing is signed or sent
                log.error("refusing %s of %s: %s", side.value, req.mint, exc)
                return Fill(False, side, req.mint, error=f"{UNSAFE_ROUTE}: {exc}"[:300])
            except BuildError as exc:
                return Fill(False, side, req.mint, error=f"jupiter build: {exc}")
            except ApiError as exc:   # no route, a bad amount, Jupiter down: a failed order, not a crash
                return Fill(False, side, req.mint, error=f"jupiter build: {exc} {exc.body or ''}"[:300])
            note(att, "built", priority_fee_sol=fee, compute_units=self.exe.build_compute_units,
                 quoted_out=swap.out_amount, min_out=swap.min_out, price_impact_pct=swap.price_impact_pct)
            impact = swap.price_impact_pct
            if impact is not None and impact > req.slippage_bps / 100.0 and not req.urgent:
                return Fill(False, side, req.mint, error=f"price impact {impact:.1f}% too high")
            # the floor the simulation checks against comes from the same response: hold it to our own slippage, so a
            # broken or tampered route can't pass with a near-zero floor (live audit, Oct 6)
            floor = int(swap.out_amount * (1 - req.slippage_bps / 10_000) * 0.995)
            if swap.out_amount <= 0 or swap.min_out < floor:
                return Fill(False, side, req.mint, error=f"jupiter build: minimum out {swap.min_out} under our "
                                                         f"slippage floor {floor} (quote {swap.out_amount})")
            ref = self._reference_floor(req, amount, decimals)
            note(att, floor_out=ref, expected_out=expected_out(req, amount, decimals))
            if ref is not None and swap.min_out < ref:
                return Fill(False, side, req.mint, error=f"jupiter build: minimum out {swap.min_out} under our own "
                                                         f"price floor {ref} (the route's quote: {swap.out_amount})")
            problem, units = await self._check_built(swap.unsigned_b64(), req, sol_before, tok_before,
                                                     amount / LAMPORTS_PER_SOL if side == Side.BUY else 0.0,
                                                     swap.min_out, fee, held, self._spend(in_mint, amount),
                                                     out_mint)
            if problem:
                log.warning("refusing %s of %s: %s", side, req.mint, problem)
                return Fill(False, side, req.mint, error=problem)
            if self.clock.now() - built_at <= fresh_s:
                break
            note(att, **{f"stale_route_{attempt + 1}_s": round(self.clock.now() - built_at, 2)})
            log.warning("%s of %s: the route is %.0f s old after its checks; %s", side.value, req.mint,
                        self.clock.now() - built_at, "building it again" if not attempt else "not sending it")
        else:
            return Fill(False, side, req.mint, error="route went stale before it could be sent (slow RPC)")
        signed = self.wallet.sign_message(swap.message)   # only after its checks: the simulating RPC never holds it
        limit = compute_limit(units, self.exe.build_compute_units)
        used = self.exe.build_compute_units
        if limit < self.exe.build_compute_units:
            # ask for what the swap uses plus a margin, not a flat 300k: the scheduler ranks by fee per requested
            # unit and reserves the requested units, so the same fee buys ~2x the priority. Assembling is local and
            # the fee in SOL stays the same; only the limit and the price per unit change (live audit, Oct 10)
            try:
                swap = assemble(build, me, limit, fee, mints=(in_mint, out_mint), max_in=amount)
                signed = self.wallet.sign_message(swap.message)
                used = limit
            except (BuildError, UnsafeRoute) as exc:   # can't happen for a route that just assembled; keep the first
                log.warning("re-assembling %s with %d units failed: %s", req.mint, limit, exc)
        note(att, compute_units=used)
        return await self._send_and_measure(req, signed, sol_before, tok_before, decimals,
                                            last_valid_block_height=getattr(swap, "last_valid_block_height", None),
                                            spend_lamports=amount if side == Side.BUY else None,
                                            fee_sol=fee + BASE_FEE_SOL, quoted_at=built_at)

    def _pool_accounts(self, build: dict, in_mint: str, out_mint: str) -> list[str]:
        """The accounts a /build swap write-locks other than ours (the pool, its vaults, fee accounts): where the
        priority fee competes. Empty when the response doesn't list them."""
        me = self.wallet.pubkey
        try:
            ours = {me, *token_accounts(me, in_mint), *token_accounts(me, out_mint)}
        except ValueError:   # not a real address (tests)
            ours = {me}
        swap_ix = build.get("swapInstruction") if isinstance(build, dict) else None
        accounts = (swap_ix or {}).get("accounts") or []
        return [a["pubkey"] for a in accounts if isinstance(a, dict) and a.get("isWritable") and not a.get("isSigner")
                and a.get("pubkey") and a["pubkey"] not in ours][:128]

    async def _check_built(self, b64: str, req: OrderRequest, sol_before: float, tok_before: int,
                           spend_sol: float, min_out: int, fee_sol: float, held: dict[str, int] | None = None,
                           spend: dict[str, int] | None = None, out_mint: str | None = None,
                           third_party: bool = False) -> tuple[str | None, int | None]:
        """Simulate a /build swap: it must succeed, take no more SOL than the order allows, and deliver what
        the route promised (the tokens of a buy, the SOL of a sell), and leave every other token account of ours
        as it was (`held`, token_guard). Always on for this route: the bot assembled the transaction from
        instructions it didn't write. `b64` is unsigned. Returns (why not to send it, or None; the compute units the
        simulation used, when it said).

        An urgent sale may go out without a complete simulation only on the /build route, whose every instruction
        check_route has already read (only swap programs, nothing of ours sent elsewhere, the minimum out enforced
        on-chain). A `third_party` transaction (Jupiter's /order, built whole by someone else) is never signed
        unsimulated, urgent or not: nothing else stands between it and the wallet (live-path audit Oct 15,
        finding 1)."""
        me = self.wallet.pubkey
        relax = req.urgent and not third_party
        atas = token_accounts(me, out_mint or req.mint) if req.side == Side.BUY else []
        others = [a for a in held or {} if a not in atas]
        try:
            res = await self.rpc.simulate_transaction(b64, watch=[me, *atas, *others])
        except Exception as exc:
            if relax:
                log.error("URGENT SALE of %s signed WITHOUT a simulation (%s): the route's structure was checked, "
                          "its outcome was not", req.mint, exc)
                note(req.attempt, "sim", sim_result=f"unavailable, sent unsimulated (urgent sale): {exc}"[:200])
                return None, None
            note(req.attempt, "sim", sim_result=f"simulation unavailable: {exc}"[:200])
            return f"simulation unavailable: {exc}", None
        value = (res or {}).get("value") or {}
        try:
            units = int(value.get("unitsConsumed") or 0) or None
        except (TypeError, ValueError):
            units = None
        accounts = value.get("accounts") or []
        problem = self._judge_built(value, req, sol_before, tok_before, spend_sol, min_out, fee_sol, len(atas),
                                    relax=relax)
        if problem is None and others and not value.get("err") and len(accounts) == 1 + len(atas) + len(others):
            problem = token_guard(others, accounts[1 + len(atas):], held or {}, me, spend or {}, self._authorities)
        elif problem is None and others and not relax:
            problem = "simulation didn't return our token accounts"
        note(req.attempt, "sim", sim_result=problem or "ok", sim_units=units)
        return problem, units

    def _judge_built(self, value: dict, req: OrderRequest, sol_before: float, tok_before: int,
                     spend_sol: float, min_out: int, fee_sol: float, n_atas: int = 2,
                     relax: bool | None = None) -> str | None:
        relax = req.urgent if relax is None else relax
        if value.get("err"):
            return f"simulated transaction fails: {value['err']}"
        accounts = value.get("accounts") or []
        after = accounts[0] if accounts else None
        if not after or after.get("lamports") is None:
            return None if relax else "simulation didn't return the wallet"
        change = after["lamports"] / LAMPORTS_PER_SOL - sol_before
        if req.side == Side.BUY:
            # exactly `spend_sol` goes in (slippage is on the tokens out), plus the fee and new accounts' rent:
            # our token account (~0.0021) and, on a first pump.fun buy, its volume account (~0.0019)
            allowed = spend_sol + fee_sol + 0.006
            if -change > allowed:
                return f"simulated buy would take {-change:.4f} SOL from the wallet (order allows {allowed:.4f})"
            got = max((token_amount(a) or 0) for a in accounts[1:1 + n_atas]) if len(accounts) > 1 else 0
            if got - tok_before < min_out:
                return f"simulated buy delivers {got - tok_before} tokens, the route promised at least {min_out}"
        else:
            # the SOL out, less our priority fee and the base fee; a token account closed on the way adds rent
            floor = min_out / LAMPORTS_PER_SOL - fee_sol - 0.0001
            if change < floor:
                return (f"simulated sell pays {change:+.5f} SOL, the route promised at least "
                        f"{min_out / LAMPORTS_PER_SOL:.5f}")
        return None

    async def _priority_fee(self, req: OrderRequest, accounts: list[str] | None = None) -> float:
        """The configured fee (or the order's own, lower one), or what the network is paying now for a
        transaction that write-locks `accounts` (the trade's pool; pump.fun's program when not known)."""
        fee = self.exe.priority_fee_sol if req.priority_fee_sol is None else req.priority_fee_sol
        if self.exe.dynamic_priority_fee:
            if self._fees is None:
                from .fees import PriorityFeeEstimator

                # sized for the compute units the transaction will carry (build swaps set their own limit)
                units = self.exe.build_compute_units if self.exe.router == "build" else \
                    self.exe.priority_fee_compute_units
                self._fees = PriorityFeeEstimator(self.rpc, self.exe.priority_fee_percentile, units,
                                                  self.exe.priority_fee_min_sol, self.exe.priority_fee_max_sol)
            live = await self._fees.estimate(accounts or None)
            if live is not None:
                # a buy that asked for a lower fee (not a race) keeps it; everything else pays the going rate
                fee = min(fee, live) if req.priority_fee_sol is not None and req.side == Side.BUY else live
        return fee * (3 if req.urgent else 1)

    async def _simulate(self, b64: str, req: OrderRequest, sol_before: float, spend_sol: float,
                        held: dict[str, int] | None = None, tok_before: int = 0,
                        spend: dict[str, int] | None = None) -> str | None:
        """Dry-run a transaction built by a third party (Ideas #133). Returns why not to send it, or None.
        A program error always refuses. So does a wallet that would lose more SOL than the order allows
        (the buy amount with its slippage, plus fees and a token account's rent; a sell must not cost more
        than fees), which is what a malicious or broken transaction builder would do."""
        # Always, whatever simulate_before_send says and however urgent the sale: PumpPortal builds the whole
        # transaction, and the signer checks only who signs, not where the SOL goes. An urgent sale whose simulation
        # is unavailable fails and is retried (BOOST: every 10 s) rather than signed blind (live-path audit Oct 15,
        # finding 1: a tampered builder could otherwise send the whole wallet away during a crash).
        me = self.wallet.pubkey
        atas = token_accounts(me, req.mint) if req.side == Side.BUY else []
        others = [a for a in held or {} if a not in atas]
        try:
            res = await self.rpc.simulate_transaction(b64, watch=[me, *atas, *others])
        except Exception as exc:
            return f"simulation unavailable: {exc}"
        value = (res or {}).get("value") or {}
        if value.get("err"):
            return f"simulated transaction fails: {value['err']}"
        accounts = value.get("accounts") or []
        after = accounts[0] if accounts else None
        if not after or after.get("lamports") is None:
            return "simulation didn't return the wallet"   # never sign a third party's transaction unchecked
        lost = sol_before - after["lamports"] / LAMPORTS_PER_SOL
        allowed = spend_sol * (1 + req.slippage_bps / 10_000) + 0.01
        if lost > allowed:
            return f"simulated transaction would take {lost:.4f} SOL from the wallet (order allows {allowed:.4f})"
        if len(accounts) != 1 + len(atas) + len(others):
            return "simulation didn't return our token accounts"
        if req.side == Side.SELL and lost >= 0:
            return "simulated sale pays us nothing"
        if req.side == Side.BUY and max((token_amount(a) or 0) for a in accounts[1:1 + len(atas)]) <= tok_before:
            return "simulated buy delivers no tokens to our account"
        return token_guard(others, accounts[1 + len(atas):], held or {}, me, spend or {}, self._authorities)

    async def _confirm(self, sig: str, signed: bytes, last_valid_block_height: int | None = None, att=None
                       ) -> tuple[str, str | None]:
        """("confirmed" | "failed" | "expired" | "unknown", why). Polls and re-broadcasts until the transaction lands,
        fails, or can no longer land (its blockhash expired: past `last_valid_block_height`, or EXPIRY_WAIT_S after
        sending when that isn't known). RPC errors don't end it early: they leave the outcome unknown. The moment it
        was seen landed (confirmed, with or without an error) and its slot go to `att`, the order's attempt record."""
        start = self.clock.now()
        give_up = start + max(self.exe.confirm_timeout_s, self.expiry_wait_s)
        resend_at = start + 2.0
        height_at = start + HEIGHT_CHECK_S
        b64 = base64.b64encode(signed).decode()
        expired = False
        resends = 0

        def verdict(st: dict) -> tuple[str, str | None] | None:
            if st.get("err"):
                v = "failed", f"tx error: {st['err']}"
            elif st.get("confirmationStatus") in ("confirmed", "finalized"):
                v = "confirmed", None
            else:
                return None
            note(att, "confirmed", landed_slot=st.get("slot"))
            return v
        while self.clock.now() < give_up:
            try:
                st = await self.rpc.signature_status(sig)
            except Exception as exc:
                st = None
                log.debug("signature status %s failed: %s", sig, exc)
            if st and (v := verdict(st)):
                return v
            if last_valid_block_height is not None and self.clock.now() >= height_at:
                # checked all along, not only after confirm_timeout_s: at 200 ms slots a blockhash lives ~30 s, so a
                # dropped sale is known dead (and retried) ~15 s sooner (live audit, Oct 10)
                height_at = self.clock.now() + HEIGHT_CHECK_S
                try:
                    expired = await self.rpc.get_block_height() > last_valid_block_height
                except Exception as exc:
                    log.debug("block height failed: %s", exc)
                if expired:
                    break
            if self.clock.now() >= resend_at:
                try:
                    await self.rpc.send_transaction(b64)  # re-broadcast; same signature, idempotent
                except Exception as exc:
                    log.debug("rebroadcast failed: %s", exc)
                resends += 1
                note(att, rebroadcasts=resends)
                resend_at = self.clock.now() + 2.0
            await asyncio.sleep(self.poll_s)
        else:
            expired = last_valid_block_height is None   # waited out a blockhash's whole life
        try:   # one last look, in the node's history too
            st = await self.rpc.signature_status(sig, search_history=True)
        except Exception as exc:
            return "unknown", f"couldn't check {sig} after {self.clock.now() - start:.0f} s ({exc})"
        if st and (v := verdict(st)):
            return v
        if expired:
            return "expired", "not confirmed before its blockhash expired (it can't land now)"
        return "unknown", f"{sig} not seen confirmed after {self.clock.now() - start:.0f} s"

    async def swap_to_stable(self, sol_amount: float, sol_price_usd: float | None, stable_mint: str) -> Fill:
        """Real SOL -> USDC swap via Jupiter (used by the profit vault)."""
        balance = await self.rpc.get_balance_sol(self.wallet.pubkey)
        if balance < sol_amount + 0.02:
            return Fill(False, Side.SELL, stable_mint, error=f"insufficient SOL for sweep ({balance:.4f})")
        # through /build like every trade (round 5: the sweep signed Jupiter's /order transaction, checked only by
        # simulation); its price floor is $1 a stablecoin
        req = OrderRequest(mint=stable_mint, side=Side.BUY, stage=Stage.ESTABLISHED, sol_amount=sol_amount,
                           slippage_bps=50, sol_price_usd=sol_price_usd, decimals=6, reference_price_usd=1.0,
                           reason="profit sweep", strategy="sweep")
        fill = await self._recorded(req, lambda r: self._build_trade(r, SOL_MINT, stable_mint,
                                                                     int(sol_amount * LAMPORTS_PER_SOL)))
        fill.side = Side.SELL
        return fill
