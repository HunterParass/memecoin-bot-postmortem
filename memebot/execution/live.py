"""Live executor: real transactions on Solana mainnet.

Routing:
  - AMM tokens (and everything when router == "jupiter"): Jupiter Swap V2
    GET /order -> sign locally -> POST /execute (Jupiter lands the tx with
    RTSE slippage and MEV protection)
  - bonding-curve tokens (router == "auto"): PumpPortal trade-local builds an
    unsigned tx -> sign locally -> send via our RPC -> poll for confirmation

Every trade goes through balance checks. Fills are measured from wallet
balance changes, not from quotes.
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
from ..utils.clock import Clock
from .accounts import plan_reclaim, reclaim_accounts
from .wallet import Wallet

log = logging.getLogger(__name__)


class LiveExecutor:
    simulated = False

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

    def _use_pumpportal(self, req: OrderRequest) -> bool:
        return self.exe.router == "auto" and req.stage == Stage.CURVE and self.pumpportal is not None

    async def buy(self, req: OrderRequest) -> Fill:
        size = req.sol_amount or 0.0
        balance = await self.rpc.get_balance_sol(self.wallet.pubkey)
        if balance < size + 0.01:
            return Fill(False, Side.BUY, req.mint, error=f"insufficient SOL ({balance:.4f})")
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
        sig = await self.rpc.send_transaction(base64.b64encode(signed).decode())
        confirmed, err = await self._confirm(sig, signed)
        if not confirmed:
            return Fill(False, side, req.mint, signature=sig, error=err or "not confirmed")
        sol_after = await self.rpc.get_balance_sol(self.wallet.pubkey)
        tok_after, decimals2 = await self.rpc.get_token_balance(self.wallet.pubkey, req.mint)
        decimals = decimals2 or decimals or req.decimals
        d_sol = sol_after - sol_before
        d_tok = (tok_after - tok_before) / 10**decimals
        tokens = abs(d_tok)
        sol = abs(d_sol)
        price = (sol * req.sol_price_usd / tokens) if (tokens and req.sol_price_usd) else None
        return Fill(True, side, req.mint, sol_amount=sol, token_amount=tokens, price_usd=price, signature=sig)

    async def _priority_fee(self, req: OrderRequest) -> float:
        """The configured fee (or the order's own, lower one), or what the network is paying now."""
        fee = self.exe.priority_fee_sol if req.priority_fee_sol is None else req.priority_fee_sol
        if self.exe.dynamic_priority_fee:
            if self._fees is None:
                from .fees import PriorityFeeEstimator

                self._fees = PriorityFeeEstimator(self.rpc, self.exe.priority_fee_percentile,
                                                  self.exe.priority_fee_compute_units, self.exe.priority_fee_min_sol,
                                                  self.exe.priority_fee_max_sol)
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

    async def _confirm(self, sig: str, signed: bytes) -> tuple[bool, str | None]:
        deadline = self.clock.now() + self.exe.confirm_timeout_s
        resend_at = self.clock.now() + 2.0
        b64 = base64.b64encode(signed).decode()
        while self.clock.now() < deadline:
            st = await self.rpc.signature_status(sig)
            if st:
                if st.get("err"):
                    return False, f"tx error: {st['err']}"
                if st.get("confirmationStatus") in ("confirmed", "finalized"):
                    return True, None
            if self.clock.now() >= resend_at:
                try:
                    await self.rpc.send_transaction(b64)  # re-broadcast; same signature, idempotent
                except Exception as exc:
                    log.debug("rebroadcast failed: %s", exc)
                resend_at = self.clock.now() + 2.0
            await asyncio.sleep(0.8)
        return False, "confirmation timeout"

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
