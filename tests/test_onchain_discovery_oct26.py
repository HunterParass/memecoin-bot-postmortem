"""Oct 26: BOOST's coins found on-chain (data/curve_feed.py), for when pump.fun's board refuses the bot. The RPC node
pushes every write to a bonding curve near graduation; the feed turns them into board-shaped rows the scanner already
reads, and each trigger says which source found it. Off by default (strategies.boost.scan_source=board)."""

import asyncio
import base64
import json
import struct

import base58
import pytest
from solders.keypair import Keypair

from memebot.config import Config
from memebot.constants import PUMP_CURVE_K, PUMP_GRADUATION_MCAP_SOL, PUMP_PROGRAM
from memebot.data import curve_feed as cf
from memebot.data.curve_feed import CurveFeed, ScanSources, subscribe_request, ws_url
from memebot.data.pool_price import bonding_curve_address
from memebot.data.pumpportal import PumpCreate, PumpPortalStream, parse_message
from memebot.strategy.boost import BoostScanner
from memebot.strategy.certify import policy_fingerprint

from .test_boost import NOW, boost_engine, coin, old_levels

GRAD = PUMP_GRADUATION_MCAP_SOL
CREATOR = bytes(range(1, 33))


def curve_raw(frac, complete=False, mayhem=False, quote=bytes(32), k=PUMP_CURVE_K) -> bytes:
    """A bonding-curve account (166 bytes, the Oct 2026 layout) at `frac` of the graduation market cap."""
    price = frac * GRAD / 1e9
    v_sol = (k * price) ** 0.5
    v_tok = v_sol / price
    b = bytearray(166)
    b[:8] = cf.CURVE_DISCRIMINATOR
    if not complete or frac < 1.0:
        struct.pack_into("<5Q", b, 8, int(v_tok * 1e6), int(v_sol * 1e9), 0, 0, 10**15)
    b[48] = int(complete)
    b[49:81] = CREATOR
    b[81] = int(mayhem)
    b[83:115] = quote
    return bytes(b)


def b64(raw: bytes) -> str:
    return base64.b64encode(raw).decode()


def new_mint() -> tuple[str, str]:
    mint = str(Keypair().pubkey())
    return mint, bonding_curve_address(mint)


def launch(mint, ts=NOW - 600, symbol="CHN"):
    return PumpCreate(mint, "Creator1111", "Chain coin", symbol, "https://ipfs.io/ipfs/x", 0.0, 0.0, None, None,
                      None, "pump", "sig", ts=ts)


def test_the_filters_byte_brackets_the_trigger_window():
    # byte 6 of the virtual token reserves: 1 from ~25% to ~99% of the graduation market cap, 0 above, 2 below
    def zone(f):
        return curve_raw(f)[cf.ZONE_BYTE_OFFSET]
    assert zone(0.26) == zone(0.60) == zone(0.85) == zone(0.97) == zone(0.985) == 1
    assert zone(0.995) == 0 and zone(0.24) == 2
    req = subscribe_request(1, 1)
    assert req["method"] == "programSubscribe" and req["params"][0] == PUMP_PROGRAM
    f0, f1 = req["params"][1]["filters"]
    assert base58.b58decode(f0["memcmp"]["bytes"]) == cf.CURVE_DISCRIMINATOR and f0["memcmp"]["offset"] == 0
    assert f1["memcmp"] == {"offset": 14, "bytes": "2"}            # base58 of the byte 1
    assert subscribe_request(2, 0)["params"][1]["filters"][1]["memcmp"]["bytes"] == "1"   # the byte 0
    # the websocket next to the RPC's HTTP address, query (an API key) kept, unless one is set
    assert ws_url("https://mainnet.helius-rpc.com/?api-key=K") == "wss://mainnet.helius-rpc.com/?api-key=K"
    assert ws_url("https://api.mainnet-beta.solana.com") == "wss://api.mainnet-beta.solana.com"
    assert ws_url("https://x", "wss://y") == "wss://y"


def test_writes_become_board_shaped_rows_once_the_launch_names_the_mint():
    feed = CurveFeed("wss://x", entry_frac=0.60, clock=lambda: NOW)
    mint, curve = new_mint()
    feed.on_write(curve, b64(curve_raw(0.40)), slot=10)
    feed.on_write(curve, b64(curve_raw(0.62, mayhem=True)), slot=11)
    assert feed.coins() == []                                     # the curve doesn't hold its mint
    feed.note_event(launch(mint))
    [row] = feed.coins()
    assert row["mint"] == mint and row["scan_source"] == "chain" and row["symbol"] == "CHN"
    assert row["market_cap"] == pytest.approx(0.62 * GRAD, rel=1e-4) and row["mayhem"]
    assert row["virtual_sol_reserves"] * row["virtual_token_reserves"] / 1e15 == pytest.approx(PUMP_CURVE_K)
    assert row["created_timestamp"] == (NOW - 600) * 1000 and row["metadata_uri"].startswith("https://ipfs")
    assert row["creator"] == base58.b58encode(CREATOR).decode()
    info = row["chain"]
    assert info["first_frac"] == pytest.approx(0.40, abs=1e-3) and info["entry_frac"] == pytest.approx(0.62, abs=1e-3)
    assert info["mint_src"] == "launch" and info["writes"] == 2
    # an older write arriving late changes nothing; a non-SOL or non-standard curve is dropped
    feed.on_write(curve, b64(curve_raw(0.50)), slot=9)
    assert feed.curves[curve].frac == pytest.approx(0.62, abs=1e-3)
    other, other_curve = new_mint()
    feed.note_event(launch(other))
    feed.on_write(other_curve, b64(curve_raw(0.7, quote=bytes([7]) * 32)), slot=12)
    feed.on_write(other_curve, b64(curve_raw(0.7, k=PUMP_CURVE_K * 2)), slot=13)
    assert [r["mint"] for r in feed.coins()] == [mint]


def test_rows_go_stale_and_a_completion_ends_the_watch():
    t = [NOW]
    feed = CurveFeed("wss://x", clock=lambda: t[0])
    mint, curve = new_mint()
    feed.note_event(launch(mint))
    feed.on_write(curve, b64(curve_raw(0.9)), slot=1)
    t[0] += cf.FRESH_S + 1
    assert feed.coins() == []        # no write for a minute: the engine reads it on-chain instead
    feed.on_write(curve, b64(curve_raw(1.0, complete=True)), slot=2)
    [row] = feed.coins()
    assert row["complete"] and row["mint"] == mint
    t[0] += cf.DONE_KEEP_S + 1
    assert feed.coins() == []
    # a curve with no write for hours is forgotten, and its launch once a day has passed
    t[0] += cf.CURVE_KEEP_S
    feed.prune()
    assert curve not in feed.curves and curve in feed.launches
    t[0] += cf.LAUNCH_KEEP_S
    feed.prune()
    assert curve not in feed.launches and mint not in feed.by_mint


def test_chain_rows_trigger_through_the_scanner_with_their_peak_and_age():
    cfg = old_levels(Config())
    feed = CurveFeed("wss://x", clock=lambda: NOW)
    ok, ok_curve = new_mint()
    fell, fell_curve = new_mint()
    old, old_curve = new_mint()
    feed.note_event(launch(ok))
    feed.note_event(launch(fell))
    feed.note_event(launch(old, ts=NOW - 13 * 3600))
    feed.on_write(ok_curve, b64(curve_raw(0.63)), 1)
    feed.on_write(fell_curve, b64(curve_raw(0.79)), 1)
    feed.on_write(fell_curve, b64(curve_raw(0.63)), 2)          # 20% under the high the feed saw
    feed.on_write(old_curve, b64(curve_raw(0.63)), 1)
    [t] = BoostScanner(cfg.strategies.boost).scan(feed.coins(), NOW)
    assert t.mint == ok and t.frac == pytest.approx(0.63, abs=1e-3) and t.created_at == NOW - 600
    assert t.features["chain"]["mint_src"] == "launch" and t.features["meta_host"] == "ipfs.io"
    assert t.features["twitter"] is None and t.features["replies"] is None    # pump.fun's fields: unknown, not "no"
    # the board's own high still decides for a board row
    assert BoostScanner(cfg.strategies.boost).scan([coin("B", frac=0.63) | {"chain_peak_mcap_sol": GRAD}], NOW)


def test_messages_acks_and_refusals():
    feed = CurveFeed("wss://x", clock=lambda: NOW)
    mint, curve = new_mint()
    feed.note_event(launch(mint))
    feed.on_message(json.dumps({"jsonrpc": "2.0", "result": 77, "id": 1}))
    note = {"jsonrpc": "2.0", "method": "programNotification", "params": {"subscription": 77, "result": {
        "context": {"slot": 5}, "value": {"pubkey": curve, "account": {
            "data": [b64(curve_raw(0.7)), "base64"], "owner": PUMP_PROGRAM, "lamports": 1, "space": 166}}}}}
    feed.on_message(json.dumps(note))
    assert feed.curves[curve].slot == 5 and feed.stats.writes == 1 and feed.stats.bytes > 0
    note["params"]["result"]["value"]["account"]["owner"] = "Other111"
    feed.on_message(json.dumps(note))
    assert feed.stats.writes == 1                                 # another program's account: ignored
    with pytest.raises(RuntimeError, match="refused"):
        feed.on_message(json.dumps({"jsonrpc": "2.0", "error": {"code": -32601, "message": "no"}, "id": 2}))


class FakeRpc:
    def __init__(self, answers):
        self.answers, self.calls = answers, []

    async def call(self, method, params):
        self.calls.append((method, params))
        a = self.answers[method]
        return a(params) if callable(a) else a

    async def close(self):
        pass


def token_accounts(*mints):
    return {"value": [{"account": {"data": {"parsed": {"info": {"mint": m}}}}} for m in mints]}


async def test_a_curve_launched_before_the_bot_is_looked_up_and_checked():
    mint, curve = new_mint()
    spoof = str(Keypair().pubkey())          # anyone can open a token account owned by the curve
    rpc = FakeRpc({
        "getTokenAccountsByOwner": lambda p: token_accounts(spoof, mint) if p[1]["programId"].startswith("Tokenz")
        else {"value": []},
        "getSignaturesForAddress": [{"signature": "s1", "blockTime": NOW - 100}, {"signature": "s0",
                                                                                  "blockTime": NOW - 1800}],
        "getMultipleAccounts": {"value": [{"data": {"parsed": {"info": {"extensions": [
            {"extension": "tokenMetadata", "state": {"name": "Looked Up", "symbol": "LUP", "uri": "https://m.io/1"}}]}}}}]},
    })
    feed = CurveFeed("wss://x", rpc=rpc, lookup_frac=0.45, clock=lambda: NOW)
    feed.on_write(curve, b64(curve_raw(0.30)), 1)
    assert await feed.resolve_once() == 0 and not rpc.calls        # far from the entry level: no lookup
    feed.on_write(curve, b64(curve_raw(0.50)), 2)
    assert await feed.resolve_once() == 1
    [row] = feed.coins()
    assert row["mint"] == mint and row["symbol"] == "LUP" and row["created_timestamp"] == (NOW - 1800) * 1000
    assert row["chain"]["mint_src"] == "rpc" and row["chain"]["created_src"] == "rpc"
    assert [c[0] for c in rpc.calls] == ["getTokenAccountsByOwner", "getSignaturesForAddress", "getMultipleAccounts"]


async def test_lookups_that_fail_are_retried_then_given_up_and_old_coins_are_known_old():
    mint, curve = new_mint()
    t = [NOW]
    rpc = FakeRpc({"getTokenAccountsByOwner": {"value": []}})
    feed = CurveFeed("wss://x", rpc=rpc, clock=lambda: t[0])
    feed.on_write(curve, b64(curve_raw(0.6)), 1)
    assert await feed.resolve_once() == 0 and feed.stats.unresolved == 1    # no matching mint: given up, no row
    feed.on_write(curve, b64(curve_raw(0.61)), 2)
    assert curve not in feed._todo and feed.coins() == []
    # an old coin: a full page of signatures already past max_age_s marks it old enough to skip
    mint2, curve2 = new_mint()
    pages = [[{"signature": f"s{i}", "blockTime": NOW - 13 * 3600} for i in range(1000)]]
    rpc2 = FakeRpc({"getTokenAccountsByOwner": token_accounts(mint2), "getSignaturesForAddress": lambda p: pages[0],
                    "getMultipleAccounts": {"value": [None]}})
    feed2 = CurveFeed("wss://x", rpc=rpc2, clock=lambda: t[0], max_age_s=12 * 3600)
    feed2.on_write(curve2, b64(curve_raw(0.62)), 1)
    assert await feed2.resolve_once() == 1
    assert feed2.launches[curve2].created_src == "rpc-bound"
    assert BoostScanner(old_levels(Config()).strategies.boost).scan(feed2.coins(), t[0]) == []   # too old
    # a call that raises is tried again later, then given up
    mint3, curve3 = new_mint()

    async def boom(method, params):
        raise RuntimeError("429 https://rpc/?api-key=SECRET")
    rpc3 = FakeRpc({})
    rpc3.call = boom
    feed3 = CurveFeed("wss://x", rpc=rpc3, clock=lambda: t[0])
    feed3.on_write(curve3, b64(curve_raw(0.62)), 1)
    for _ in range(cf.MAX_TRIES):
        await feed3.resolve_once(now=t[0])
        t[0] += 10 * cf.RETRY_S
    assert curve3 in feed3._failed and "SECRET" not in feed3.stats.last_error


class FakeBoard:
    def __init__(self, rows=None, fail=None):
        self.rows, self.fail, self.calls = rows or [], fail, 0

    async def scan_coins(self):
        self.calls += 1
        if self.fail:
            raise RuntimeError(self.fail)
        return [dict(r) for r in self.rows], "board"

    async def coin(self, mint):
        return {"mint": mint, "boost_mode": "ACTIVE"}


def live_feed(t, mint, frac=0.62):
    feed = CurveFeed("wss://x", clock=lambda: t[0])
    feed.connected_at = t[0]
    _, curve = mint, bonding_curve_address(mint)
    feed.note_event(launch(mint))
    feed.on_write(curve, b64(curve_raw(frac)), 1)
    return feed


async def test_fallback_switches_to_the_chain_only_after_the_board_failed_for_a_while():
    t = [NOW]
    mint, _ = new_mint()
    feed = live_feed(t, mint)
    board = FakeBoard(fail="HTTP 403 Just a moment")
    src = ScanSources(board, feed, "fallback", fallback_after_s=300, clock=lambda: t[0])
    with pytest.raises(RuntimeError):
        await src.scan_coins()                                   # failing, but not for long: the engine backs off
    t[0] += 301
    feed.on_write(bonding_curve_address(mint), b64(curve_raw(0.63)), 2)
    rows, source = await src.scan_coins()
    assert source == "chain" and [r["mint"] for r in rows] == [mint]
    calls = board.calls
    t[0] += 5
    feed.on_write(bonding_curve_address(mint), b64(curve_raw(0.64)), 3)
    assert (await src.scan_coins())[1] == "chain" and board.calls == calls     # the board isn't asked every scan
    # the board answers again: back to it, its rows carrying the feed's view of the coins it also saw
    board.fail, board.rows = None, [coin(mint, frac=0.64, now=t[0])]
    t[0] += cf.BOARD_RETRY_S
    feed.on_write(bonding_curve_address(mint), b64(curve_raw(0.65)), 4)
    rows, source = await src.scan_coins()
    assert source == "board" and rows[0]["chain"]["entry_frac"] == pytest.approx(0.62, abs=1e-3)
    assert (await src.coin(mint))["boost_mode"] == "ACTIVE"
    # a feed that went silent is no fallback: the board's failure stands
    board.fail = "HTTP 403"
    with pytest.raises(RuntimeError, match="403"):
        await src.scan_coins()
    t[0] += 1000
    with pytest.raises(RuntimeError, match="403"):
        await src.scan_coins()
    assert not feed.live(t[0])


async def test_chain_mode_never_asks_the_board_and_says_when_the_feed_is_down():
    t = [NOW]
    mint, _ = new_mint()
    feed = live_feed(t, mint)
    board = FakeBoard(fail="never called")
    src = ScanSources(board, feed, "chain", clock=lambda: t[0])
    rows, source = await src.scan_coins()
    assert source == "chain" and rows and board.calls == 0
    # a connection that dropped a moment ago still counts (it reconnects in about a second), then it doesn't
    feed.connected_at, feed.dropped_at = None, t[0]
    t[0] += cf.GRACE_S - 1
    assert (await src.scan_coins())[1] == "chain"
    t[0] += 2
    with pytest.raises(RuntimeError, match="feed is down"):
        await src.scan_coins()


async def test_the_engine_records_chain_triggers_with_their_source():
    eng = boost_engine([10.0] * 20)
    mint, _ = new_mint()
    t = [NOW]
    feed = live_feed(t, mint, 0.62)
    eng.boost_api = ScanSources(FakeBoard(fail="HTTP 403"), feed, "fallback", fallback_after_s=0,
                                clock=eng.clock.now)
    feed.clock = eng.clock.now
    assert await eng.boost_once() == 1
    st = next(s for s in eng.shadow.trades if s.mint == mint)
    assert st.features["scan_source"] == "chain" and st.features["chain"]["mint_src"] == "launch"
    assert st.symbol == "CHN"


def test_the_switch_is_off_by_default_and_in_the_fingerprint_only_when_on():
    cfg = Config()
    assert cfg.strategies.boost.scan_source == "board"
    fp = policy_fingerprint(cfg, 5)
    cfg.strategies.boost.chain_fallback_after_s = 60.0
    assert policy_fingerprint(cfg, 5) == fp
    for mode in ("fallback", "chain"):
        cfg.strategies.boost.scan_source = mode
        assert policy_fingerprint(cfg, 5) != fp
    with pytest.raises(ValueError):
        Config.model_validate({"strategies": {"boost": {"scan_source": "web"}}})


async def test_pumpportal_launches_name_their_curve_and_taps_see_every_event(monkeypatch):
    ev = parse_message({"txType": "create", "mint": "M", "bondingCurveKey": "C", "traderPublicKey": "T"})
    assert ev.curve == "C"
    seen, handled = [], []

    class WS:
        def __init__(self):
            self.msgs = [json.dumps({"txType": "create", "mint": "M2", "traderPublicKey": "T"})]

        async def send(self, payload):
            pass

        def __aiter__(self):
            return self

        async def __anext__(self):
            if not self.msgs:
                stream.stop()
                raise StopAsyncIteration
            return self.msgs.pop()

    class Conn:
        async def __aenter__(self):
            return WS()

        async def __aexit__(self, *a):
            return False

    import memebot.data.pumpportal as pp

    monkeypatch.setattr(pp.websockets, "connect", lambda *a, **k: Conn())
    stream = PumpPortalStream("ws://x")
    stream.taps.append(lambda e: seen.append(e.mint))
    stream.taps.append(lambda e: 1 / 0)                  # a tap that fails doesn't stop the handler

    async def handler(e):
        handled.append(e.mint)
    await asyncio.wait_for(stream.run(handler), 5)
    assert seen == ["M2"] and handled == ["M2"]


class FakeWs:
    def __init__(self, msgs):
        self.msgs, self.sent = list(msgs), []

    async def send(self, payload):
        self.sent.append(json.loads(payload))

    async def recv(self):
        if self.msgs:
            return self.msgs.pop(0)
        await asyncio.sleep(3600)


class FakeConnect:
    def __init__(self, sessions):
        self.sessions, self.made = list(sessions), []

    def __call__(self, url, **kw):
        ws = FakeWs(self.sessions.pop(0) if self.sessions else [])
        self.made.append(ws)
        conn = self

        class Ctx:
            async def __aenter__(self):
                return ws

            async def __aexit__(self, *a):
                return False
        conn.last = ws
        return Ctx()


async def test_run_subscribes_reconnects_when_silent_and_marks_states_stale(monkeypatch):
    monkeypatch.setattr(cf, "SILENT_S", 0.05)
    mint, curve = new_mint()
    note = json.dumps({"method": "programNotification", "params": {"result": {"context": {"slot": 3}, "value": {
        "pubkey": curve, "account": {"data": [b64(curve_raw(0.7)), "base64"], "owner": PUMP_PROGRAM}}}}})
    conn = FakeConnect([[json.dumps({"result": 1, "id": 1}), json.dumps({"result": 2, "id": 2}), note]])
    feed = CurveFeed("wss://node/?api-key=SECRET", connect=conn)
    feed.note_event(launch(mint))
    task = asyncio.create_task(feed.run())
    for _ in range(200):
        await asyncio.sleep(0.01)
        if feed.stats.drops:
            break
    feed.stop()
    task.cancel()
    await asyncio.gather(task, return_exceptions=True)
    first = conn.made[0].sent
    assert [m["params"][1]["filters"][1]["memcmp"]["bytes"] for m in first] == ["2", "1"]
    assert feed.stats.writes == 1 and feed.stats.drops >= 1            # silent: dropped and reconnected
    assert feed.coins() == []                                            # writes may have been missed meanwhile
    assert "SECRET" not in feed.stats.last_error


async def test_curves_a_dropped_connection_may_have_missed_are_read_again():
    mint, curve = new_mint()
    gone, gone_curve = new_mint()
    rpc = FakeRpc({"getMultipleAccounts": lambda p: {"context": {"slot": 50}, "value": [
        {"owner": PUMP_PROGRAM, "data": [b64(curve_raw(0.86)), "base64"]} if c == curve else None for c in p[0]]}})
    feed = CurveFeed("wss://x", rpc=rpc, clock=lambda: NOW)
    for m, c in ((mint, curve), (gone, gone_curve)):
        feed.note_event(launch(m))
        feed.on_write(c, b64(curve_raw(0.70)), 10)
    feed._stale.update([curve, gone_curve])                         # what run() does when a connection drops
    assert feed.coins() == []
    assert await feed.refresh_once() == 0                            # not reconnected yet
    feed.connected_at = NOW
    assert await feed.refresh_once() == 2
    [row] = feed.coins()
    assert row["mint"] == mint and row["market_cap"] == pytest.approx(0.86 * GRAD, rel=1e-3)
    assert feed.curves[curve].slot == 50 and gone_curve not in feed.curves


async def test_an_age_lookup_that_fails_still_names_the_mint():
    mint, curve = new_mint()

    async def sigs(params):
        raise RuntimeError("rate limited")
    rpc = FakeRpc({"getTokenAccountsByOwner": token_accounts(mint), "getMultipleAccounts": {"value": [None]}})
    real = rpc.call

    async def call(method, params):
        if method == "getSignaturesForAddress":
            return await sigs(params)
        return await real(method, params)
    rpc.call = call
    feed = CurveFeed("wss://x", rpc=rpc, clock=lambda: NOW)
    feed.on_write(curve, b64(curve_raw(0.62)), 1)
    assert await feed.resolve_once() == 1
    [row] = feed.coins()
    assert row["mint"] == mint and "created_timestamp" not in row and row["chain"]["created_src"] is None


async def test_chain_scan_compares_the_sources(monkeypatch):
    from memebot.utils import chainscan

    monkeypatch.setattr(chainscan, "SCAN_S", 0.01)
    cfg = old_levels(Config())
    early, early_curve = new_mint()

    class Stream:
        def __init__(self):
            self.taps = []

        async def run(self, handler):
            for tap in self.taps:
                tap(launch(early))
            await asyncio.sleep(3600)

        def stop(self):
            pass

    t = [NOW]
    feed = CurveFeed("wss://x", clock=lambda: t[0])

    async def run_feed():
        feed.connected_at = t[0]
        await asyncio.sleep(0)
        feed.on_write(early_curve, b64(curve_raw(0.5)), 1)
        feed.on_write(early_curve, b64(curve_raw(0.62)), 2)
        await asyncio.sleep(3600)
    feed.run = run_feed
    board = FakeBoard(rows=[])
    lines = []

    def clock():
        t[0] += 0.5
        return t[0]
    res = await chainscan.chain_scan(cfg, 0.2, say=lines.append, feed=feed, board=board, stream=Stream(), clock=clock)
    assert early in res.triggers and early in res.chain_first and res.board_ok > 0
    assert any("chain trigger" in x for x in lines)
    assert any("coins at the entry level: chain 1, board 0" in x for x in res.summary())
    # the board refusing: the chain is the only source
    res.board_ok, res.board_failed, res.board_error = 0, 3, "HTTP 403"
    assert any("only source" in x for x in res.summary())


def test_net_check_names_cloudflares_browser_check():
    from memebot.utils.netcheck import Result, Service, advice, classify

    ok, why = classify(None, 403, "<title>Just a moment...</title>")
    assert not ok and "Cloudflare" in why
    assert classify(None, 403)[0]                                   # a plain 403 (an API key) is still reachable
    board = Service("pump.fun coin board", "BOOST scanner", "GET", "https://frontend-api-v3.pump.fun/", None, True)
    tips = " ".join(advice([Result(board, ok, why)]))
    assert "memebot chain-scan" in tips and "scan_source=fallback" in tips
