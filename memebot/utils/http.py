"""Shared HTTP helper: rate limiting, retries with backoff, 429 handling."""

from __future__ import annotations

import asyncio
import logging
import random
import time
from typing import Any

import httpx

from .net import NET
from .pressure import PRESSURE
from .ratelimit import RateLimiter
from .usage import METER

log = logging.getLogger(__name__)

RETRY_STATUSES = {408, 425, 429, 500, 502, 503, 504}


def _host(url: str) -> str:
    try:
        return httpx.URL(url).host
    except Exception:
        return ""


def _count(client: str, kind: str) -> None:
    """One answer's status into the meter (Nov 22): a count that fails is dropped, never a request's problem."""
    try:
        METER.status(client, kind)
    except Exception as exc:
        log.debug("usage meter: %s", exc)


class ApiError(RuntimeError):
    def __init__(self, message: str, status: int | None = None, body: str | None = None) -> None:
        super().__init__(message)
        self.status = status
        self.body = body


class HttpApi:
    """Base class for REST clients."""

    name = "api"
    # Wait this long after a 429 that carries no Retry-After header (None = short backoff).
    rate_limit_wait_s: float | None = None
    # If the server asks for a longer wait than this, give up on this request right away instead
    # of stalling the caller (None = always wait). 30 s unless a client says otherwise: a Retry-After of an hour, or
    # a reset time read against a PC clock hours behind, froze the SOL price call and with it the scan and the
    # positions loops while the heartbeat stayed fresh (the Oct 26 chaos test); the caller's own retry takes over.
    max_retry_wait_s: float | None = 30.0
    # Nov 22 (utils/pressure.py): a reader nothing trades on (history by block time: the same answer whenever it lands)
    # yields to the others on a shared host. Set on the instance where the client is made (cli._run)
    background: bool = False
    # Nov 23: a client whose caller skips and comes back later (utils/gt_budget.py) gets a 429 back at once, no retry
    no_429_retry: bool = False

    def __init__(
        self,
        base_url: str,
        rate_per_s: float,
        client: httpx.AsyncClient | None = None,
        headers: dict[str, str] | None = None,
        timeout_s: float = 10.0,
        max_retries: int = 3,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.limiter = RateLimiter(rate_per_s)
        self._owns_client = client is None
        self.client = client or httpx.AsyncClient(timeout=timeout_s)
        self.headers = headers or {}
        self.max_retries = max_retries

    async def close(self) -> None:
        if self._owns_client:
            await self.client.aclose()

    async def request(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        json: Any = None,
        headers: dict[str, str] | None = None,
        raw: bool = False,
        allow_404: bool = False,
    ) -> Any:
        url = path if path.startswith("http") else f"{self.base_url}{path}"
        hdrs = {**self.headers, **(headers or {})}
        last_exc: Exception | None = None
        tag, host = getattr(self, "meter_tag", None) or self.name, _host(url)
        for attempt in range(self.max_retries + 1):
            if self.background:
                # Nov 22 (utils/pressure.py): a background reader waits out a 429 back-off and shares one bucket on
                # the RPC node, so the scanner's and the exits' requests go first. It only ever waits here
                try:
                    await PRESSURE.gate(host)
                except asyncio.CancelledError:
                    raise
                except Exception as exc:
                    log.debug("rpc pressure: %s", exc)
            await self.limiter.acquire()
            # counted per client and method, retries too: each one costs the provider's quota (Oct 26, round 4).
            # A count that fails is dropped: the meter never stands in a request's way
            try:
                METER.request(tag, method, path, json, url)
            except Exception as exc:
                log.debug("usage meter: %s", exc)
            try:
                resp = await self.client.request(method, url, params=params, json=json, headers=hdrs)
            except (httpx.TransportError, httpx.TimeoutException) as exc:
                NET.fail(str(exc), host)
                _count(tag, "timeout" if isinstance(exc, httpx.TimeoutException) else "transport")
                last_exc = exc
                await asyncio.sleep(self._backoff(attempt))
                continue
            NET.ok(host)  # any HTTP answer, even an error status, proves the connection works
            _count(tag, str(resp.status_code))   # Nov 22: every answer by status, for the doctor (counts only)
            if resp.status_code == 429:
                PRESSURE.hit(host)   # any client's 429 pauses the background readers of this host first
            try:
                self._answered(resp)   # a client's own bookkeeping of every answer (GeckoTerminal's budget, Nov 23)
            except Exception as exc:
                log.debug("%s answer hook: %s", self.name, exc)
            if resp.status_code == 404 and allow_404:
                return None
            if resp.status_code in RETRY_STATUSES and attempt < self.max_retries and not (
                    resp.status_code == 429 and self.no_429_retry):
                wait = self._retry_after(resp)
                if wait is None and resp.status_code == 429 and self.rate_limit_wait_s:
                    wait = self.rate_limit_wait_s * (1 + attempt)
                wait = wait or self._backoff(attempt)
                if self.max_retry_wait_s is not None and wait > self.max_retry_wait_s:
                    if resp.status_code == 429:
                        self.limiter.penalize(min(wait, 5.0))
                    raise ApiError(f"{self.name} {method} {path} -> HTTP {resp.status_code} "
                                   f"(server asked to wait {wait:.0f}s)", status=resp.status_code)
                if resp.status_code == 429:
                    self.limiter.penalize(wait)
                    log.debug("%s rate limited, waiting %.1fs", self.name, wait)
                await asyncio.sleep(wait)
                continue
            if resp.status_code >= 400:
                raise ApiError(
                    f"{self.name} {method} {path} -> HTTP {resp.status_code}",
                    status=resp.status_code,
                    body=resp.text[:500],
                )
            if raw:
                return resp.content
            if not resp.content:
                return None
            return resp.json()
        raise ApiError(f"{self.name} {method} {path} failed after retries: {last_exc}")

    def _answered(self, resp: httpx.Response) -> None:
        """Every HTTP answer, before it is read (a hook: nothing here)."""

    async def get(self, path: str, **kw: Any) -> Any:
        return await self.request("GET", path, **kw)

    async def post(self, path: str, **kw: Any) -> Any:
        return await self.request("POST", path, **kw)

    @staticmethod
    def _backoff(attempt: int) -> float:
        return min(20.0, 0.5 * (2**attempt)) * (0.8 + 0.4 * random.random())

    @staticmethod
    def _retry_after(resp: httpx.Response) -> float | None:
        ra = resp.headers.get("retry-after")
        if ra:
            try:
                return max(0.0, float(ra))
            except ValueError:
                return None
        reset = resp.headers.get("x-ratelimit-reset")  # Jupiter: unix seconds
        if reset:
            try:
                return max(0.0, float(reset) - time.time())
            except ValueError:
                return None
        return None
