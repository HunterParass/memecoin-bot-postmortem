import httpx
import pytest
import respx
from solders.keypair import Keypair

from memebot.constants import PUMP_GRADUATION_REAL_SOL, TOKEN_2022_PROGRAM
from memebot.data.dexscreener import DexScreener, best_pair, pair_to_snapshot
from memebot.data.jupiter import Jupiter, parse_order, parse_token, token_to_snapshot
from memebot.data.pumpportal import PumpCreate, PumpMigration, PumpTrade, curve_progress, parse_message
from memebot.data.rugcheck import parse_report
from memebot.data.solana_rpc import is_program_owned, parse_mint_account, pump_bonding_curve
from memebot.utils.http import HttpApi

from .conftest import load_fixture


def test_dexscreener_pair_to_snapshot():
    pairs = load_fixture("dexscreener_tokens.json")
    bp = best_pair(pairs, "TokenMint111")
    assert bp["pairAddress"] == "pairAAA"  # most liquid pair wins
    s = pair_to_snapshot(bp, "TokenMint111", now=1.0)
    assert s.price_usd == pytest.approx(0.00009945)
    assert s.liquidity_usd == pytest.approx(41000.12)
    assert s.buys_5m == 42 and s.sells_5m == 17
    assert s.price_change_1h == pytest.approx(25.5)
    assert s.dex_id == "pumpswap"
    assert s.pair_created_at == pytest.approx(1789990000.0)
    assert s.sol_price_usd == pytest.approx(0.00009945 / 0.00000085)
    assert s.socials["twitter"].endswith("testcoin")
    assert s.socials["telegram"].startswith("https://t.me")
    assert s.socials["website"] == "https://testcoin.fun"


@respx.mock
async def test_dexscreener_snapshots_batches():
    route = respx.get(url__regex=r"https://api\.dexscreener\.com/tokens/v1/solana/.*").mock(
        return_value=httpx.Response(200, json=load_fixture("dexscreener_tokens.json"))
    )
    dex = DexScreener("https://api.dexscreener.com", rate_per_s=1000)
    mints = ["TokenMint111"] + [f"M{i}" for i in range(40)]
    snaps = await dex.snapshots(mints)
    assert route.call_count == 2  # 41 mints -> 2 batches of <= 30
    assert "TokenMint111" in snaps
    await dex.close()


def test_jupiter_token_parsing():
    d = load_fixture("jupiter_token.json")[0]
    info = parse_token(d)
    assert info.mint_authority_disabled and info.freeze_authority_disabled
    assert info.top_holders_pct == pytest.approx(18.4)
    assert info.organic_score == pytest.approx(57.3)
    assert info.dev_balance_pct == pytest.approx(1.5)
    assert info.is_sus is False
    assert info.graduated_at is not None and info.created_at is not None
    assert info.socials == {"twitter": "https://x.com/testcoin", "telegram": "https://t.me/testcoin"}
    s = token_to_snapshot(d, now=5.0)
    assert s.volume_1h == pytest.approx(45000)
    assert s.buys_1h == 400 and s.organic_buyers_1h == 88 and s.net_buyers_1h == 51
    assert s.pair_address == "pairAAA"


def test_jupiter_sus_flag_presence():
    d = load_fixture("jupiter_token.json")[0]
    d["audit"]["isSus"] = True
    assert parse_token(d).is_sus is True


def test_jupiter_order_parsing_price_impact():
    o = parse_order(load_fixture("jupiter_order.json"))
    assert o.request_id == "req-123"
    assert o.out_amount == 1234567890
    assert o.price_impact_pct == pytest.approx(1.25)  # priceImpact is in percent, normalised positive
    o2 = parse_order({"priceImpactPct": "0.02", "requestId": "x"})
    assert o2.price_impact_pct == pytest.approx(2.0)  # deprecated decimal ratio -> percent


@respx.mock
async def test_jupiter_sends_api_key_and_keyless_rate():
    route = respx.get("https://api.jup.ag/price/v3").mock(
        return_value=httpx.Response(200, json={"So11111111111111111111111111111111111111112": {"usdPrice": 117.2}})
    )
    jup = Jupiter("https://api.jup.ag", rate_per_s=5, api_key="k123")
    assert await jup.sol_price() == pytest.approx(117.2)
    assert route.calls[0].request.headers["x-api-key"] == "k123"
    keyless = Jupiter("https://api.jup.ag", rate_per_s=5)
    assert keyless.limiter.rate == 0.5
    await jup.close()
    await keyless.close()



@respx.mock
async def test_jupiter_drops_a_rejected_key_and_carries_on_keyless(caplog):
    def reply(request):
        if "x-api-key" in request.headers:
            return httpx.Response(401, json={"code": 401, "message": "Unauthorized"})
        return httpx.Response(200, json={"So11111111111111111111111111111111111111112": {"usdPrice": 117.2}})

    route = respx.get("https://api.jup.ag/price/v3").mock(side_effect=reply)
    jup = Jupiter("https://api.jup.ag", rate_per_s=5, api_key="typo")
    assert await jup.sol_price() == pytest.approx(117.2)
    assert "x-api-key" not in jup.headers and jup.limiter.rate == 0.5
    assert "JUPITER_API_KEY" in caplog.text
    n = len(route.calls)
    assert await jup.sol_price() == pytest.approx(117.2) and len(route.calls) == n + 1   # no more 401s
    await jup.close()

def test_rugcheck_parse():
    r = parse_report("M", load_fixture("rugcheck_summary.json"))
    assert r.score == 4401 and r.score_normalised == 44
    assert r.lp_locked_pct == 100
    assert [x.name for x in r.danger_risks] == ["Low Liquidity", "Top 10 holders high ownership"]


def test_parse_token2022_mint():
    mi = parse_mint_account("M", load_fixture("mint_token2022.json"))
    assert mi.program == TOKEN_2022_PROGRAM and mi.is_token2022
    assert set(mi.extensions) == {"permanentDelegate", "transferFeeConfig", "transferHook"}
    assert mi.mint_authority is None and mi.freeze_authority is None
    clean = parse_mint_account("M", load_fixture("mint_clean.json"))
    assert clean.extensions == {} and clean.ui_supply == pytest.approx(999_999_000)
    assert parse_mint_account("M", None) is None


def test_bonding_curve_pda_is_off_curve():
    mint = "Coyj3LtKn1BNSgWc9HsGK5SKoGfEoDaymig4wrN6pump"
    curve = pump_bonding_curve(mint)
    assert curve == pump_bonding_curve(mint)
    assert is_program_owned(curve)  # PDAs are off-curve
    assert not is_program_owned(str(Keypair().pubkey()))  # real wallets are on-curve


def test_pumpportal_parsing():
    msgs = load_fixture("pumpportal_messages.json")
    c = parse_message(msgs["create"], now=100.0)
    assert isinstance(c, PumpCreate)
    assert c.creator == "Creator111" and c.symbol == "NEW"
    assert c.dev_buy_pct == pytest.approx(3.50000005)
    b = parse_message(msgs["buy"], now=101.0)
    assert isinstance(b, PumpTrade) and b.is_buy
    assert b.price_sol == pytest.approx(47.59 / 676450000.0)
    assert 0.45 < b.progress < 0.55
    s = parse_message(msgs["sell"])
    assert isinstance(s, PumpTrade) and not s.is_buy
    m = parse_message(msgs["migrate"])
    assert isinstance(m, PumpMigration) and m.mint == "OldMint1pump"
    assert parse_message(msgs["ack"]) is None


def test_curve_math():
    assert curve_progress(1_073_000_000) == 0.0
    assert curve_progress(1_073_000_000 - 793_100_000) == pytest.approx(1.0)
    assert curve_progress(500_000_000, pool="bonk") is None
    assert PUMP_GRADUATION_REAL_SOL == pytest.approx(85.0, abs=0.1)


@respx.mock
async def test_http_retries_on_429():
    route = respx.get("https://x.test/a").mock(
        side_effect=[httpx.Response(429, headers={"retry-after": "0"}), httpx.Response(200, json={"ok": 1})]
    )
    api = HttpApi("https://x.test", rate_per_s=1000)
    assert await api.get("/a") == {"ok": 1}
    assert route.call_count == 2
    await api.close()


@respx.mock
async def test_pumpfun_creator_history_counts_other_coins_and_caches():
    from memebot.data.pumpfun import PumpFunApi

    rows = [{"mint": "THIS", "complete": True}, {"mint": "A", "complete": True}, {"mint": "B", "complete": False}]
    # Oct 16: a creator's coins come from /coins-v2/user-created-coins (the old list sits behind a browser check)
    route = respx.get("https://frontend-api-v3.pump.fun/coins-v2/user-created-coins/CREATOR").mock(
        return_value=httpx.Response(200, json={"limit": 50, "offset": 0, "count": 3, "coins": rows}))
    api = PumpFunApi(rate_per_s=100)
    h = await api.creator_history("CREATOR", exclude_mint="THIS")
    assert (h.launches, h.graduated) == (2, 1)
    await api.creator_history("CREATOR", exclude_mint="THIS")
    assert len(route.calls) == 1                     # cached
    # the new address refused: the old list still answers where it can
    respx.get("https://frontend-api-v3.pump.fun/coins-v2/user-created-coins/OTHER").mock(
        return_value=httpx.Response(404, json={}))
    old = respx.get("https://frontend-api-v3.pump.fun/coins").mock(return_value=httpx.Response(200, json=rows))
    h = await api.creator_history("OTHER", exclude_mint="THIS")
    assert (h.launches, h.graduated) == (2, 1) and old.calls[0].request.url.params["creator"] == "OTHER"
    await api.close()


@respx.mock
async def test_the_scanner_reads_the_graduating_board_and_falls_back_to_the_old_list():
    from memebot.data.pumpfun import BOARD_ROWS, SOLANA_CHAIN, PumpFunApi

    board = respx.get("https://frontend-api-v3.pump.fun/coins/boards/graduating").mock(
        return_value=httpx.Response(200, json={"board": "graduating", "version": "1", "as_of_ms": 1,
                                               "coins": [{"mint": "B1", "market_cap": 300.0}]}))
    old = respx.get("https://frontend-api-v3.pump.fun/coins").mock(
        return_value=httpx.Response(200, json=[{"mint": "L1", "market_cap": 300.0}]))
    api = PumpFunApi(rate_per_s=100)
    coins, source = await api.scan_coins()
    assert source == "board" and [c["mint"] for c in coins] == ["B1"] and not old.calls
    q = board.calls[0].request.url.params
    assert q["limit"] == str(BOARD_ROWS) and q["chains"] == SOLANA_CHAIN
    # the board down (pump.fun answers 503 while its list service is off): the old list
    board.mock(return_value=httpx.Response(503, json={"degraded_lanes": ["trade_api.list_coins"]}))
    api.max_retries = 0
    coins, source = await api.scan_coins()
    assert source == "list" and [c["mint"] for c in coins] == ["L1"]
    # both refused (the old list's browser check): the scan fails, the engine backs off and says so
    old.mock(return_value=httpx.Response(403, text="<html><title>Just a moment...</title></html>"))
    with pytest.raises(Exception):
        await api.scan_coins()
    await api.close()


async def test_pumpportal_stream_verifies_certificates_with_certifi(monkeypatch):
    # a home PC's Windows certificate store made the stream fail with "certificate has expired" while every
    # HTTPS service worked: the stream now uses the same certificate list as the HTTP clients
    import ssl

    import certifi

    import memebot.data.pumpportal as pp

    seen, made = [], []
    real = ssl.create_default_context

    def ctx(*a, **kw):
        made.append(kw.get("cafile"))
        return real(*a, **kw)

    monkeypatch.setattr(pp.ssl, "create_default_context", ctx)
    stream = pp.PumpPortalStream("wss://example.invalid/api/data", api_key="SECRET")

    def connect(url, **kw):
        seen.append(kw)
        stream.stop()
        raise OSError("no network in tests")

    async def no_sleep(s):
        return None

    monkeypatch.setattr(pp.websockets, "connect", connect)
    monkeypatch.setattr(pp.asyncio, "sleep", no_sleep)
    await stream.run(lambda e: None)
    assert isinstance(seen[0]["ssl"], ssl.SSLContext) and made == [certifi.where()]
