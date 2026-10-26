"""PumpPortal: real-time pump.fun data over WebSocket, plus unsigned trade txs.

Data stream: wss://pumpportal.fun/api/data
  subscribeNewToken, subscribeMigration: free
  subscribeTokenTrade / subscribeAccountTrade: metered (0.01 SOL per 10k events)
Trade: POST https://pumpportal.fun/api/trade-local returns an unsigned
VersionedTransaction that we sign locally. The key never leaves this machine.
"""

from __future__ import annotations

import asyncio
import json
import logging
import ssl
import time
from dataclasses import dataclass, field
from typing import Any, Awaitable, Callable

import websockets

from ..constants import PUMP_INITIAL_REAL_TOKENS, PUMP_INITIAL_VIRTUAL_TOKENS, PUMP_TOTAL_SUPPLY_TOKENS
from ..utils.http import HttpApi

log = logging.getLogger(__name__)


def _f(x: Any) -> float | None:
    try:
        return None if x is None else float(x)
    except (TypeError, ValueError):
        return None


def curve_progress(v_tokens: float | None, pool: str | None = "pump") -> float | None:
    """Fraction of the pump.fun curve sold (0..1) from virtual token reserves."""
    if v_tokens is None or (pool or "pump") != "pump":
        return None
    sold = PUMP_INITIAL_VIRTUAL_TOKENS - v_tokens
    return max(0.0, min(1.0, sold / PUMP_INITIAL_REAL_TOKENS))


@dataclass
class PumpCreate:
    mint: str
    creator: str
    name: str
    symbol: str
    uri: str | None
    initial_buy_tokens: float
    sol_amount: float
    v_sol: float | None
    v_tokens: float | None
    market_cap_sol: float | None
    pool: str
    signature: str
    ts: float = field(default_factory=time.time)
    curve: str | None = None   # PumpPortal's bondingCurveKey (the curve feed derives its own: data/curve_feed.py)

    @property
    def dev_buy_pct(self) -> float:
        return 100.0 * self.initial_buy_tokens / PUMP_TOTAL_SUPPLY_TOKENS


@dataclass
class PumpTrade:
    mint: str
    trader: str
    is_buy: bool
    token_amount: float
    sol_amount: float
    new_token_balance: float | None
    v_sol: float | None
    v_tokens: float | None
    market_cap_sol: float | None
    pool: str
    signature: str
    ts: float = field(default_factory=time.time)

    @property
    def price_sol(self) -> float | None:
        if self.v_sol and self.v_tokens:
            return self.v_sol / self.v_tokens
        if self.token_amount:
            return self.sol_amount / self.token_amount
        return None

    @property
    def progress(self) -> float | None:
        return curve_progress(self.v_tokens, self.pool)


@dataclass
class PumpMigration:
    mint: str
    pool: str
    signature: str
    ts: float = field(default_factory=time.time)


PumpEvent = PumpCreate | PumpTrade | PumpMigration


def parse_message(d: dict, now: float | None = None) -> PumpEvent | None:
    ts = now or time.time()
    tx_type = (d.get("txType") or "").lower()
    mint = d.get("mint")
    if not mint:
        return None
    pool = d.get("pool") or "pump"
    if tx_type == "create":
        return PumpCreate(
            mint=mint,
            creator=d.get("traderPublicKey", ""),
            name=d.get("name", ""),
            symbol=d.get("symbol", ""),
            uri=d.get("uri"),
            initial_buy_tokens=_f(d.get("initialBuy")) or 0.0,
            sol_amount=_f(d.get("solAmount")) or 0.0,
            v_sol=_f(d.get("vSolInBondingCurve")),
            v_tokens=_f(d.get("vTokensInBondingCurve")),
            market_cap_sol=_f(d.get("marketCapSol")),
            pool=pool,
            signature=d.get("signature", ""),
            ts=ts,
            curve=d.get("bondingCurveKey") or None,
        )
    if tx_type in ("buy", "sell"):
        return PumpTrade(
            mint=mint,
            trader=d.get("traderPublicKey", ""),
            is_buy=tx_type == "buy",
            token_amount=_f(d.get("tokenAmount")) or 0.0,
            sol_amount=_f(d.get("solAmount")) or 0.0,
            new_token_balance=_f(d.get("newTokenBalance")),
            v_sol=_f(d.get("vSolInBondingCurve")),
            v_tokens=_f(d.get("vTokensInBondingCurve")),
            market_cap_sol=_f(d.get("marketCapSol")),
            pool=pool,
            signature=d.get("signature", ""),
            ts=ts,
        )
    if tx_type in ("migrate", "migration", "complete"):
        return PumpMigration(mint=mint, pool=pool, signature=d.get("signature", ""), ts=ts)
    return None


Handler = Callable[[PumpEvent], Awaitable[None]]


def tls_context() -> ssl.SSLContext:
    """The certificate list the HTTP clients use (certifi, via httpx). Python's default context on Windows reads the
    system store instead, where an outdated root or intermediate can make a valid certificate fail as "certificate
    has expired" (seen on a home PC: every HTTPS service fine, only this stream refused)."""
    try:
        import certifi

        return ssl.create_default_context(cafile=certifi.where())
    except Exception:   # no certifi: the system's store, as before
        return ssl.create_default_context()


class PumpPortalStream:
    """Reconnecting WebSocket client. Re-subscribes to everything after a reconnect."""

    def __init__(
        self,
        url: str,
        new_tokens: bool = True,
        migrations: bool = True,
        api_key: str | None = None,
    ) -> None:
        self.url = url + (f"?api-key={api_key}" if api_key else "")
        self.new_tokens = new_tokens
        self.migrations = migrations
        self.token_subs: set[str] = set()
        self.account_subs: set[str] = set()
        self._ws: Any = None
        self._stop = asyncio.Event()
        self.connected = asyncio.Event()
        # called with every event before the handler (the on-chain curve feed learns each launch's curve here)
        self.taps: list[Callable[[PumpEvent], None]] = []

    async def _send(self, payload: dict) -> None:
        if self._ws is not None:
            try:
                await self._ws.send(json.dumps(payload))
            except Exception as exc:  # connection dropped; resubscribe happens on reconnect
                log.debug("pumpportal send failed: %s", exc)

    async def subscribe_tokens(self, mints: list[str]) -> None:
        new = [m for m in mints if m not in self.token_subs]
        if new:
            self.token_subs.update(new)
            await self._send({"method": "subscribeTokenTrade", "keys": new})

    async def unsubscribe_tokens(self, mints: list[str]) -> None:
        old = [m for m in mints if m in self.token_subs]
        if old:
            self.token_subs.difference_update(old)
            await self._send({"method": "unsubscribeTokenTrade", "keys": old})

    async def subscribe_accounts(self, wallets: list[str]) -> None:
        new = [w for w in wallets if w not in self.account_subs]
        if new:
            self.account_subs.update(new)
            await self._send({"method": "subscribeAccountTrade", "keys": new})

    async def _subscribe_all(self) -> None:
        if self.new_tokens:
            await self._send({"method": "subscribeNewToken"})
        if self.migrations:
            await self._send({"method": "subscribeMigration"})
        if self.token_subs:
            await self._send({"method": "subscribeTokenTrade", "keys": sorted(self.token_subs)})
        if self.account_subs:
            await self._send({"method": "subscribeAccountTrade", "keys": sorted(self.account_subs)})

    def stop(self) -> None:
        self._stop.set()

    async def run(self, handler: Handler) -> None:
        backoff = 1.0
        while not self._stop.is_set():
            try:
                tls = {"ssl": tls_context()} if self.url.startswith("wss://") else {}
                async with websockets.connect(self.url, ping_interval=20, ping_timeout=20, max_size=2**22,
                                              **tls) as ws:
                    self._ws = ws
                    self.connected.set()
                    backoff = 1.0
                    await self._subscribe_all()
                    log.info("PumpPortal stream connected")
                    async for raw in ws:
                        if self._stop.is_set():
                            break
                        try:
                            msg = json.loads(raw)
                        except json.JSONDecodeError:
                            continue
                        if not isinstance(msg, dict) or "message" in msg and "mint" not in msg:
                            continue  # subscription acks
                        event = parse_message(msg)
                        if event is not None:
                            for tap in self.taps:
                                try:
                                    tap(event)
                                except Exception:
                                    log.exception("pumpportal tap error")
                            try:
                                await handler(event)
                            except Exception:
                                log.exception("pumpportal handler error")
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                log.warning("PumpPortal stream error: %s (reconnecting in %.0fs)", exc, backoff)
            finally:
                self._ws = None
                self.connected.clear()
            if not self._stop.is_set():
                await asyncio.sleep(backoff)
                backoff = min(60.0, backoff * 2)


class PumpPortalTrader(HttpApi):
    """Builds unsigned pump.fun / PumpSwap transactions (Local Transaction API)."""

    name = "pumpportal"

    async def build_trade(
        self,
        public_key: str,
        action: str,
        mint: str,
        amount: float | str,
        denominated_in_sol: bool,
        slippage_pct: float,
        priority_fee_sol: float,
        pool: str = "auto",
    ) -> bytes:
        body = {
            "publicKey": public_key,
            "action": action,
            "mint": mint,
            "amount": amount,
            "denominatedInSol": "true" if denominated_in_sol else "false",
            "slippage": slippage_pct,
            "priorityFee": priority_fee_sol,
            "pool": pool,
        }
        return await self.post("", json=body, raw=True)
