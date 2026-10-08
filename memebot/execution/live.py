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
"""

from __future__ import annotations

import asyncio
import base64
import logging
from typing import Iterable

from ..config import ExecutionConfig
from ..constants import LAMPORTS_PER_SOL, SOL_MINT
from ..data.jupiter import Jupiter
from ..data.pumpportal import PumpPortalTrader
from ..data.solana_rpc import SolanaRpc
from ..models import Fill, OrderRequest, Side, Stage
from ..utils.http import ApiError
from ..utils.clock import Clock
from .accounts import plan_reclaim, reclaim_accounts
from .route_build import BuildError, UnsafeRoute, assemble, token_accounts, token_amount
from .wallet import Wallet

log = logging.getLogger(__name__)

UNKNOWN_OUTCOME = "unknown outcome"   # a sent transaction we couldn't settle: it may have landed
UNSAFE_ROUTE = "unsafe route"         # a /build route refused before signing (route_build.check_route)
EXPIRY_WAIT_S = 90.0                  # a blockhash is good for ~150 blocks (60-90 s): past this a tx can't land
CLOSE_ACCOUNT_FEE_SOL = 0.00001       # closing the emptied token account after the exit (5,000-5,440 lamports)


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


def signature_of(signed: bytes) -> str | None:
    """The transaction's signature, known before sending (so a send that errors can still be looked up)."""
    try:
        from solders.transaction import VersionedTransaction

        return str(VersionedTransaction.from_bytes(signed).signatures[0])
    except Exception:
        return None


class LiveExecutor:
    simulated = False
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
    ) -> None:
        self.exe = exe
        self.wallet = wallet
        self.rpc = rpc
        self.jupiter = jupiter
        self.pumpportal = pumpportal
        self.clock = clock or Clock()
        self._fees = None  # PriorityFeeEstimator, when execution.dynamic_priority_fee is on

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

    async def landed_sale(self, signature: str, mint: str) -> Fill | None:
        """A sale whose outcome was unknown, measured from its transaction record: a Fill if it landed and sold
        `mint`, else None (not found, failed, or no tokens of ours moved)."""
        meas = fill_from_tx(await self.rpc.get_transaction(signature), self.wallet.pubkey, mint)
        if meas is None or meas["err"] or meas["d_raw"] >= 0:
            return None
        dec = meas["decimals"] if meas["decimals"] is not None else 6
        return Fill(True, Side.SELL, mint, sol_amount=max(0, meas["d_lamports"]) / LAMPORTS_PER_SOL,
                    token_amount=-meas["d_raw"] / 10**dec, fees_sol=meas["fee"] / LAMPORTS_PER_SOL,
                    signature=signature)

    def _use_pumpportal(self, req: OrderRequest) -> bool:
        return self.exe.router == "auto" and req.stage == Stage.CURVE and self.pumpportal is not None

    async def buy(self, req: OrderRequest) -> Fill:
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

    async def sell(self, req: OrderRequest) -> Fill:
        raw, decimals = await self.rpc.get_token_balance(self.wallet.pubkey, req.mint)
        if raw <= 0:
            return Fill(False, Side.SELL, req.mint, error="no token balance")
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
        side = req.side
        slippage = None if (self.exe.jupiter_auto_slippage and not req.urgent) else req.slippage_bps
        order = await self.jupiter.order(in_mint, out_mint, amount, taker=self.wallet.pubkey, slippage_bps=slippage)
        if not order.transaction:
            return Fill(False, side, req.mint, error=f"jupiter order not executable: {order.error_code} {order.error_message}")
        if order.price_impact_pct is not None and order.price_impact_pct > req.slippage_bps / 100.0 and not req.urgent:
            return Fill(False, side, req.mint, error=f"price impact {order.price_impact_pct:.1f}% too high")
        signed = self.wallet.sign_tx_b64(order.transaction)
        res = await self.jupiter.execute(signed, order.request_id)
        ok = res.get("status") == "Success"
        if not ok:
            return Fill(False, side, req.mint, signature=res.get("signature"), error=f"execute failed: code {res.get('code')} {res.get('error', '')}")
        in_amt = int(res.get("totalInputAmount") or res.get("inputAmountResult") or 0)
        out_amt = int(res.get("totalOutputAmount") or res.get("outputAmountResult") or 0)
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
                    fees_sol=fee_sol, signature=res.get("signature"))

    # ---- PumpPortal (bonding curve) ------------------------------------------
    async def _pumpportal_trade(self, req: OrderRequest, action: str, amount: float | str, denominated_in_sol: bool) -> Fill:
        assert self.pumpportal is not None
        side = req.side
        sol_before = await self.rpc.get_balance_sol(self.wallet.pubkey)
        tok_before, decimals = await self.rpc.get_token_balance(self.wallet.pubkey, req.mint)
        raw_tx = await self.pumpportal.build_trade(
            public_key=self.wallet.pubkey,
            action=action,
            mint=req.mint,
            amount=amount,
            denominated_in_sol=denominated_in_sol,
            slippage_pct=req.slippage_bps / 100.0,
            priority_fee_sol=await self._priority_fee(req),
        )
        signed = self.wallet.sign_tx_bytes(raw_tx)
        problem = await self._simulate(base64.b64encode(signed).decode(), req, sol_before,
                                       float(amount) if action == "buy" else 0.0)
        if problem:
            log.warning("refusing %s of %s: %s", action, req.mint, problem)
            return Fill(False, side, req.mint, error=problem)
        return await self._send_and_measure(req, signed, sol_before, tok_before, decimals,
                                            spend_lamports=int(float(amount) * LAMPORTS_PER_SOL)
                                            if action == "buy" else None)

    async def _send_and_measure(self, req: OrderRequest, signed: bytes, sol_before: float, tok_before: int,
                                decimals: int | None, last_valid_block_height: int | None = None,
                                spend_lamports: int | None = None) -> Fill:
        """Send a signed transaction through our RPC, settle it, and measure the fill from the transaction's own
        record. Never raises after the send: an outcome we can't settle comes back as UNKNOWN_OUTCOME."""
        side, me = req.side, self.wallet.pubkey
        b64 = base64.b64encode(signed).decode()
        sig = signature_of(signed)
        try:
            sig = await self.rpc.send_transaction(b64) or sig
        except Exception as exc:
            if sig is None:
                return Fill(False, side, req.mint, error=f"send failed: {exc}")
            log.warning("sending %s failed (%s); checking whether it landed anyway", sig, exc)
        try:
            state, err = await self._confirm(sig, signed, last_valid_block_height)
        except Exception as exc:   # belt and braces: _confirm guards its own calls
            state, err = "unknown", f"confirmation check failed: {exc}"
        if state in ("failed", "expired"):
            return Fill(False, side, req.mint, signature=sig, error=err)
        if state != "confirmed":
            return Fill(False, side, req.mint, signature=sig, error=f"{UNKNOWN_OUTCOME}: {err}")
        meas = None
        try:
            new_accounts = token_accounts(me, req.mint) if side == Side.BUY else []
        except ValueError:   # not a real address (tests): no rent to find
            new_accounts = []
        for k in range(self.meta_tries):
            try:
                meas = fill_from_tx(await self.rpc.get_transaction(sig), me, req.mint, new_accounts)
            except Exception as exc:
                log.debug("getTransaction %s failed: %s", sig, exc)
            if meas is not None:
                break
            await asyncio.sleep(self.meta_wait_s)
        if meas is not None:
            if meas["err"]:
                return Fill(False, side, req.mint, signature=sig, error=f"tx error: {meas['err']}")
            dec = meas["decimals"] if meas["decimals"] is not None else (decimals or req.decimals)
            sol = abs(meas["d_lamports"]) / LAMPORTS_PER_SOL
            tokens = abs(meas["d_raw"]) / 10**dec
            fees = meas["fee"] / LAMPORTS_PER_SOL
            rent = meas.get("rent", 0) / LAMPORTS_PER_SOL if self.exe.close_empty_accounts else 0.0
            if side == Side.BUY and rent > 0:
                # our new token account's rent comes back when it's closed after the exit (engine.reclaim_accounts),
                # so it isn't a cost of this trade: booking it made every live trade read ~3% worse than it was
                # (research/cost_audit_study.py, Ideas #268). The close transaction's fee is booked instead, as in paper.
                sol = max(0.0, sol - rent) + CLOSE_ACCOUNT_FEE_SOL
            if side == Side.BUY and spend_lamports:
                fees = max(fees, sol - spend_lamports / LAMPORTS_PER_SOL)   # the fee (plus any other new account's rent)
        else:
            # the node never returned the record: fall back to the wallet, re-reading while a lagging node shows
            # no change (other trades landing meanwhile can still blur this, so it's logged)
            log.warning("no transaction record for %s: measuring the fill from the wallet instead", sig)
            tokens = sol = 0.0
            fees = 0.0
            for k in range(self.meta_tries):
                try:
                    sol_after = await self.rpc.get_balance_sol(me)
                    tok_after, dec2 = await self.rpc.get_token_balance(me, req.mint)
                except Exception as exc:
                    log.debug("balance read failed: %s", exc)
                    await asyncio.sleep(self.meta_wait_s)
                    continue
                dec = dec2 or decimals or req.decimals
                tokens, sol = abs(tok_after - tok_before) / 10**dec, abs(sol_after - sol_before)
                if tokens > 0:
                    break
                await asyncio.sleep(self.meta_wait_s)
        if tokens <= 0:
            return Fill(False, side, req.mint, signature=sig,
                        error=f"{UNKNOWN_OUTCOME}: confirmed, but no {req.mint[:6]} tokens moved in our record of it")
        price = (sol * req.sol_price_usd / tokens) if (tokens and req.sol_price_usd) else None
        return Fill(True, side, req.mint, sol_amount=sol, token_amount=tokens, price_usd=price, fees_sol=fees,
                    signature=sig)

    # ---- Jupiter /build (fee-free, assembled here) -------------------------------
    async def _build_trade(self, req: OrderRequest, in_mint: str, out_mint: str, amount: int,
                           token_read: tuple[int, int] | None = None) -> Fill:
        side = req.side
        me = self.wallet.pubkey

        async def wallet() -> tuple[float, tuple[int, int]]:
            sol = await self.rpc.get_balance_sol(me)
            return sol, (token_read if token_read is not None else await self.rpc.get_token_balance(me, req.mint))

        async def route():
            fee = await self._priority_fee(req)
            return fee, await self.jupiter.build(in_mint, out_mint, amount, taker=me, slippage_bps=req.slippage_bps)

        # the wallet reads (the simulation's baseline) run alongside the route request instead of before it: each
        # second a BOOST sale lands later costs ~1.2 points of the stake (research/cost_audit_study.py, Ideas #268)
        read, routed = await asyncio.gather(wallet(), route(), return_exceptions=True)
        if isinstance(read, BaseException):
            raise read
        sol_before, (tok_before, decimals) = read
        try:
            if isinstance(routed, BaseException):
                raise routed
            fee, build = routed
            swap = assemble(build, me, self.exe.build_compute_units, fee, mints=(in_mint, out_mint))
        except UnsafeRoute as exc:
            # a broken or tampered response, not a market problem: nothing is signed or sent
            log.error("refusing %s of %s: %s", side.value, req.mint, exc)
            return Fill(False, side, req.mint, error=f"{UNSAFE_ROUTE}: {exc}"[:300])
        except BuildError as exc:
            return Fill(False, side, req.mint, error=f"jupiter build: {exc}")
        except ApiError as exc:   # no route, a bad amount, Jupiter down: a failed order, not a crash
            return Fill(False, side, req.mint, error=f"jupiter build: {exc} {exc.body or ''}"[:300])
        if swap.price_impact_pct is not None and swap.price_impact_pct > req.slippage_bps / 100.0 and not req.urgent:
            return Fill(False, side, req.mint, error=f"price impact {swap.price_impact_pct:.1f}% too high")
        # the floor the simulation checks against comes from the same response: hold it to our own slippage, so a
        # broken or tampered route can't pass with a near-zero floor (live audit, Oct 6)
        floor = int(swap.out_amount * (1 - req.slippage_bps / 10_000) * 0.995)
        if swap.out_amount <= 0 or swap.min_out < floor:
            return Fill(False, side, req.mint, error=f"jupiter build: minimum out {swap.min_out} under our slippage "
                                                     f"floor {floor} (quote {swap.out_amount})")
        signed = self.wallet.sign_message(swap.message)
        problem = await self._check_built(base64.b64encode(signed).decode(), req, sol_before, tok_before,
                                          amount / LAMPORTS_PER_SOL if side == Side.BUY else 0.0, swap.min_out, fee)
        if problem:
            log.warning("refusing %s of %s: %s", side, req.mint, problem)
            return Fill(False, side, req.mint, error=problem)
        return await self._send_and_measure(req, signed, sol_before, tok_before, decimals,
                                            last_valid_block_height=getattr(swap, "last_valid_block_height", None),
                                            spend_lamports=amount if side == Side.BUY else None)

    async def _check_built(self, b64: str, req: OrderRequest, sol_before: float, tok_before: int,
                           spend_sol: float, min_out: int, fee_sol: float) -> str | None:
        """Simulate a /build swap: it must succeed, take no more SOL than the order allows, and deliver what
        the route promised (the tokens of a buy, the SOL of a sell). Always on for this route: the bot
        assembled the transaction from instructions it didn't write."""
        me = self.wallet.pubkey
        atas = token_accounts(me, req.mint) if req.side == Side.BUY else []
        try:
            res = await self.rpc.simulate_transaction(b64, watch=[me, *atas])
        except Exception as exc:
            return None if req.urgent else f"simulation unavailable: {exc}"
        value = (res or {}).get("value") or {}
        if value.get("err"):
            return f"simulated transaction fails: {value['err']}"
        accounts = value.get("accounts") or []
        after = accounts[0] if accounts else None
        if not after or after.get("lamports") is None:
            return None if req.urgent else "simulation didn't return the wallet"
        change = after["lamports"] / LAMPORTS_PER_SOL - sol_before
        if req.side == Side.BUY:
            # exactly `spend_sol` goes in (slippage is on the tokens out), plus the fee and new accounts' rent:
            # our token account (~0.0021) and, on a first pump.fun buy, its volume account (~0.0019)
            allowed = spend_sol + fee_sol + 0.006
            if -change > allowed:
                return f"simulated buy would take {-change:.4f} SOL from the wallet (order allows {allowed:.4f})"
            got = max((token_amount(a) or 0) for a in accounts[1:]) if len(accounts) > 1 else 0
            if got - tok_before < min_out:
                return f"simulated buy delivers {got - tok_before} tokens, the route promised at least {min_out}"
        else:
            # the SOL out, less our priority fee and the base fee; a token account closed on the way adds rent
            floor = min_out / LAMPORTS_PER_SOL - fee_sol - 0.0001
            if change < floor:
                return f"simulated sell pays {change:+.5f} SOL, the route promised at least {min_out / LAMPORTS_PER_SOL:.5f}"
        return None

    async def _priority_fee(self, req: OrderRequest) -> float:
        """The configured fee (or the order's own, lower one), or what the network is paying now."""
        fee = self.exe.priority_fee_sol if req.priority_fee_sol is None else req.priority_fee_sol
        if self.exe.dynamic_priority_fee:
            if self._fees is None:
                from .fees import PriorityFeeEstimator

                # sized for the compute units the transaction will carry (build swaps set their own limit)
                units = self.exe.build_compute_units if self.exe.router == "build" else \
                    self.exe.priority_fee_compute_units
                self._fees = PriorityFeeEstimator(self.rpc, self.exe.priority_fee_percentile, units,
                                                  self.exe.priority_fee_min_sol, self.exe.priority_fee_max_sol)
            live = await self._fees.estimate()
            if live is not None:
                # a buy that asked for a lower fee (not a race) keeps it; everything else pays the going rate
                fee = min(fee, live) if req.priority_fee_sol is not None and req.side == Side.BUY else live
        return fee * (3 if req.urgent else 1)

    async def _simulate(self, b64: str, req: OrderRequest, sol_before: float, spend_sol: float) -> str | None:
        """Dry-run a transaction built by a third party (Ideas #133). Returns why not to send it, or None.
        A program error always refuses. So does a wallet that would lose more SOL than the order allows
        (the buy amount with its slippage, plus fees and a token account's rent; a sell must not cost more
        than fees), which is what a malicious or broken transaction builder would do."""
        if not self.exe.simulate_before_send:
            return None
        try:
            res = await self.rpc.simulate_transaction(b64, watch=[self.wallet.pubkey])
        except Exception as exc:
            # the RPC itself failed: don't block an urgent sell on that, but don't buy blind either
            return None if req.urgent else f"simulation unavailable: {exc}"
        value = (res or {}).get("value") or {}
        if value.get("err"):
            return f"simulated transaction fails: {value['err']}"
        after = (value.get("accounts") or [None])[0]
        if after and after.get("lamports") is not None:
            lost = sol_before - after["lamports"] / LAMPORTS_PER_SOL
            allowed = spend_sol * (1 + req.slippage_bps / 10_000) + 0.01
            if lost > allowed:
                return f"simulated transaction would take {lost:.4f} SOL from the wallet (order allows {allowed:.4f})"
        return None

    async def _confirm(self, sig: str, signed: bytes, last_valid_block_height: int | None = None
                       ) -> tuple[str, str | None]:
        """("confirmed" | "failed" | "expired" | "unknown", why). Polls and re-broadcasts until the transaction lands,
        fails, or can no longer land (its blockhash expired: past `last_valid_block_height`, or EXPIRY_WAIT_S after
        sending when that isn't known). RPC errors don't end it early: they leave the outcome unknown."""
        start = self.clock.now()
        give_up = start + max(self.exe.confirm_timeout_s, self.expiry_wait_s)
        resend_at = start + 2.0
        b64 = base64.b64encode(signed).decode()
        expired = False

        def verdict(st: dict) -> tuple[str, str | None] | None:
            if st.get("err"):
                return "failed", f"tx error: {st['err']}"
            if st.get("confirmationStatus") in ("confirmed", "finalized"):
                return "confirmed", None
            return None
        while self.clock.now() < give_up:
            try:
                st = await self.rpc.signature_status(sig)
            except Exception as exc:
                st = None
                log.debug("signature status %s failed: %s", sig, exc)
            if st and (v := verdict(st)):
                return v
            if last_valid_block_height is not None and self.clock.now() - start >= self.exe.confirm_timeout_s:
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
        req = OrderRequest(mint=stable_mint, side=Side.BUY, stage=Stage.ESTABLISHED, sol_amount=sol_amount,
                           slippage_bps=50, sol_price_usd=sol_price_usd, decimals=6)
        fill = await self._jupiter_swap(req, SOL_MINT, stable_mint, int(sol_amount * LAMPORTS_PER_SOL), token_decimals=6)
        fill.side = Side.SELL
        return fill
