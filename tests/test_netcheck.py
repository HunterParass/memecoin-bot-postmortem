"""memebot net-check: plain-language diagnosis of blocked services."""

import ssl

import httpx
import respx

from memebot.config import Config
from memebot.utils.netcheck import advice, classify, host, run_checks

HANDSHAKE = "[SSL: SSLV3_ALERT_HANDSHAKE_FAILURE] sslv3 alert handshake failure (_ssl.c:1006)"


def test_classify_explains_each_failure():
    assert "web filter" in classify(ssl.SSLError(1, HANDSHAKE), None)[1]
    assert "web filter" in classify(httpx.ConnectError(HANDSHAKE), None)[1]
    assert "DNS" in classify(httpx.ConnectError("[Errno 11001] getaddrinfo failed"), None)[1]
    assert "timed out" in classify(httpx.ReadTimeout("timed out"), None)[1]
    ok, why = classify(None, 429)
    assert ok and "rate-limited" in why
    assert classify(None, 200) == (True, "OK (HTTP 200)")


@respx.mock
async def test_a_filtered_network_is_reported_as_blocked_with_advice():
    respx.route(host="api.dexscreener.com").mock(side_effect=httpx.ConnectError(HANDSHAKE))
    respx.route(host="api.jup.ag").mock(side_effect=httpx.ConnectError(HANDSHAKE))
    respx.route(host="frontend-api-v3.pump.fun").mock(return_value=httpx.Response(429))
    respx.route().mock(return_value=httpx.Response(200))
    results = {r.service.name: r for r in await run_checks(Config())}
    assert not results["DexScreener"].ok and "web filter" in results["DexScreener"].verdict
    assert not results["Jupiter"].ok and results["Solana RPC"].ok
    tips = " ".join(advice(list(results.values())))
    assert "school-managed" in tips and "Jupiter" in tips and "Rate-limited: pump.fun coin board" in tips


def test_rpc_host_is_shown_without_the_api_key():
    assert host("https://mainnet.helius-rpc.com/?api-key=SECRET") == "mainnet.helius-rpc.com"


def test_net_health_tells_a_web_filter_from_a_dead_connection():
    from memebot.utils.net import NetHealth

    net = NetHealth(clock=lambda: 0.0)
    net.fail("ConnectError('" + HANDSHAKE + "')")
    assert net.filtered
    net.ok()
    net.fail("ConnectError('[Errno 101] Network is unreachable')")
    assert not net.filtered
