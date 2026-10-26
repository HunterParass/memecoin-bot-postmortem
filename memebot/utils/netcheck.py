"""`memebot net-check`: can this computer reach every service the bot uses?

School and work networks (and school-managed laptops, on any network) often filter crypto sites.
The filter usually cuts the connection during the TLS handshake, which Python reports as
"SSLV3_ALERT_HANDSHAKE_FAILURE". The bot then looks offline and never trades. This checks each
service once and says in plain words what is wrong.
"""

from __future__ import annotations

import asyncio
import ssl
from dataclasses import dataclass
from urllib.parse import urlsplit

import httpx

from ..config import Config

SOL = "So11111111111111111111111111111111111111112"


@dataclass
class Service:
    name: str
    used_for: str
    method: str
    url: str
    json: dict | None = None
    needed_by_boost: bool = False


@dataclass
class Result:
    service: Service
    ok: bool
    verdict: str


def services(cfg: Config) -> list[Service]:
    a = cfg.api
    return [
        Service("pump.fun coin board", "BOOST scanner (coins near graduation)", "GET",
                "https://frontend-api-v3.pump.fun/coins/boards/graduating?limit=1", needed_by_boost=True),
        Service("pump.fun swap API", "BOOST shadow trades (candles), new pool after graduation", "GET",
                f"https://swap-api.pump.fun/v1/pools/pump-pool?base={SOL}", needed_by_boost=True),
        Service("Solana RPC", "on-chain prices, balances, sending trades", "POST", a.rpc_url,
                json={"jsonrpc": "2.0", "id": 1, "method": "getHealth"}, needed_by_boost=True),
        Service("PumpPortal", "graduation events, bonding-curve trades", "GET", "https://pumpportal.fun/",
                needed_by_boost=True),
        Service("Jupiter", "SOL price, token data, swaps after graduation", "GET",
                f"{a.jupiter_base_url.rstrip('/')}/price/v3?ids={SOL}", needed_by_boost=True),
        Service("DexScreener", "prices and pools (fallback for BOOST)", "GET",
                f"{a.dexscreener_base_url.rstrip('/')}/tokens/v1/solana/{SOL}"),
        Service("RugCheck", "safety reports (watchlist strategies)", "GET", f"{a.rugcheck_base_url.rstrip('/')}/"),
        Service("GeckoTerminal", "BOOST shadow trades' candles when the swap API fails (Oct 26), trade tapes of "
                "graduated coins", "GET", f"{a.geckoterminal_base_url.rstrip('/')}/networks/solana/tokens/{SOL}"),
    ]


CLOUDFLARE = "BLOCKED by Cloudflare's browser check"


def cloudflare_challenge(status: int | None, body: str = "", headers=None) -> bool:
    """Cloudflare's "Just a moment..." page: pump.fun's web APIs answer scripts with it from cloud servers (Oct 16)."""
    return status == 403 and ("Just a moment" in body or (headers or {}).get("cf-mitigated") == "challenge")


def classify(exc: BaseException | None, status: int | None, body: str = "", headers=None) -> tuple[bool, str]:
    """(reachable?, plain-language verdict)."""
    if exc is None:
        if cloudflare_challenge(status, body, headers):
            return False, f"{CLOUDFLARE} (HTTP 403 \"Just a moment...\"): scripts are refused from this connection"
        if status == 429:
            return True, "reachable, but rate-limited (HTTP 429): shared IP (VPN?) or too many requests"
        if status in (401, 403):
            return True, f"reachable (HTTP {status}: refused this request, often a missing or wrong API key)"
        return True, f"OK (HTTP {status})"
    text = f"{type(exc).__name__}: {exc}"
    low = text.lower()
    if isinstance(exc, ssl.SSLError) or "handshake" in low or "ssl" in low or "certificate" in low:
        return False, ("BLOCKED during the secure handshake: a web filter on this network or this computer "
                       "(school Wi-Fi or a school-managed laptop)")
    if "getaddrinfo" in low or "name or service" in low or "nodename" in low or "name resolution" in low:
        return False, "can't look up the address (DNS blocked, or no internet)"
    if isinstance(exc, httpx.TimeoutException) or "timed out" in low:
        return False, "timed out (blocked or very slow connection)"
    if "reset" in low or "refused" in low or "closed" in low:
        return False, "connection cut off (often a firewall or web filter)"
    return False, f"failed: {text[:120]}"


async def check_one(client: httpx.AsyncClient, svc: Service) -> Result:
    try:
        resp = await client.request(svc.method, svc.url, json=svc.json)
        ok, verdict = classify(None, resp.status_code, resp.text[:2000], resp.headers)
    except Exception as exc:  # noqa: BLE001 - every failure is reported, none raised
        cause = exc.__cause__ or exc.__context__ or exc
        ok, verdict = classify(cause if isinstance(cause, ssl.SSLError) else exc, None)
    return Result(svc, ok, verdict)


async def run_checks(cfg: Config, timeout_s: float = 10.0) -> list[Result]:
    async with httpx.AsyncClient(timeout=timeout_s, headers={"User-Agent": "Mozilla/5.0"},
                                 follow_redirects=True) as client:
        return list(await asyncio.gather(*(check_one(client, s) for s in services(cfg))))


def host(url: str) -> str:
    """Host only: an RPC URL can carry an API key."""
    return urlsplit(url).netloc or url


def advice(results: list[Result]) -> list[str]:
    blocked = [r for r in results if not r.ok]
    boost_blocked = [r for r in blocked if r.service.needed_by_boost]
    handshake = [r for r in blocked if "handshake" in r.verdict]
    limited = [r for r in results if "429" in r.verdict]
    out = []
    if not blocked and not limited:
        out.append("Everything the bot uses is reachable.")
    if handshake:
        out.append(f"{len(handshake)} service(s) are blocked by a web filter. If it happens on every network, "
                   "the filter is on this computer (school-managed laptops usually have one): run the bot on a "
                   "personal computer, or use a VPN.")
    elif blocked:
        out.append("Some services can't be reached: check the internet connection, or try another network.")
    if boost_blocked:
        out.append("The BOOST strategy can't work until these are reachable: "
                   + ", ".join(r.service.name for r in boost_blocked) + ".")
    if any(r.service.name == "pump.fun coin board" and CLOUDFLARE in r.verdict for r in results):
        out.append("pump.fun's board refuses this connection: BOOST can find its coins on-chain instead. Test it with "
                   "`memebot chain-scan`, then `memebot set strategies.boost.scan_source=fallback`.")
    if limited:
        out.append("Rate-limited: " + ", ".join(r.service.name for r in limited)
                   + ". On a VPN, switch servers; the bot backs off on its own.")
    return out
