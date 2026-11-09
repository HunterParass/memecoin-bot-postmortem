"""memebot/data/agent_watch.py (research/SALE_LANDING_NOV08.md): the mint-account websocket that sees the buyback
agent's buys as supply falls, on a fake websocket."""

import asyncio
import base64
import json
import struct

import pytest

from memebot.data import agent_watch as aw

MINT = "4ZcKn4nzqu2LP6UYQmNwQhkLYpWxbdiZaKfrWQDGBQaE"
MINT2 = "BVmAcg2oVb2WqNibyHUMizFd6FG8n2Y8WoBgEqUmT9uz"


def mint_data(supply: int) -> str:
    raw = bytearray(aw.MINT_LEN)
    struct.pack_into("<Q", raw, aw.SUPPLY_AT, supply)
    raw[44] = 6
    return base64.b64encode(bytes(raw)).decode()


def notification(sub_id: int, supply: int, slot: int = 100) -> str:
    return json.dumps({"jsonrpc": "2.0", "method": "accountNotification",
                       "params": {"subscription": sub_id,
                                  "result": {"context": {"slot": slot},
                                             "value": {"data": [mint_data(supply), "base64"], "owner": "Token"}}}})


def test_mint_supply_reads_the_u64_at_offset_36_and_rejects_junk():
    assert aw.mint_supply(mint_data(999_999_000_000_000)) == 999_999_000_000_000
    assert aw.mint_supply("not base64!!") is None
    assert aw.mint_supply(base64.b64encode(b"short").decode()) is None


def test_a_supply_fall_fires_once_with_the_burn_and_the_slot():
    seen = []
    w = aw.AgentBuyWatch("wss://x", lambda *a: seen.append(a), clock=lambda: 5.0)
    w.watch(MINT)
    req = w._pending[0]
    assert req["method"] == "accountSubscribe" and req["params"][0] == MINT
    assert req["params"][1]["commitment"] == "processed"
    assert w.on_message(json.dumps({"jsonrpc": "2.0", "id": req["id"], "result": 77})) is None
    assert MINT in w.stats.subscribed
    s0 = 10**15
    assert w.on_message(notification(77, s0)) is None                  # the first read only sets the baseline
    assert w.on_message(notification(77, s0)) is None                  # unchanged: nothing
    got = w.on_message(notification(77, s0 - 2_000_000 * 10**6, slot=4242))
    assert got is not None and got.burned_raw == 2_000_000 * 10**6 and got.slot == 4242 and got.at == 5.0
    assert seen == [(MINT, 4242, s0 - 2_000_000 * 10**6, 2_000_000 * 10**6)]
    assert w.on_message(notification(77, s0 - 2_000_000 * 10**6)) is None   # the same supply again: no second buy
    assert w.stats.buys == 1 and w.stats.notifications == 4


def test_a_dust_burn_and_a_rise_are_not_buys():
    seen = []
    w = aw.AgentBuyWatch("wss://x", lambda *a: seen.append(a))
    w.watch(MINT)
    w.on_message(json.dumps({"id": w._pending[0]["id"], "result": 1}))
    w.on_message(notification(1, 10**15))
    assert w.on_message(notification(1, 10**15 - 10**6)) is None       # 1 token burned: under min_burn_raw
    assert w.on_message(notification(1, 10**15 + 5 * 10**12)) is None  # a rise is never a buy
    assert seen == []


def test_unknown_subscriptions_and_junk_messages_are_ignored():
    w = aw.AgentBuyWatch("wss://x", lambda *a: None)
    assert w.on_message("garbage") is None
    assert w.on_message(json.dumps([1, 2])) is None
    assert w.on_message(notification(99, 10**15)) is None
    assert w.on_message(json.dumps({"method": "slotNotification", "params": {"result": {"slot": 1}}})) is None
    assert w.stats.notifications == 0


def test_unwatch_queues_an_unsubscribe_and_a_reconnect_asks_again_for_what_is_still_wanted():
    w = aw.AgentBuyWatch("wss://x", lambda *a: None)
    w.watch(MINT)
    w.watch(MINT2)
    ids = [r["id"] for r in w._pending]
    w._pending.clear()
    w.on_message(json.dumps({"id": ids[0], "result": 11}))
    w.on_message(json.dumps({"id": ids[1], "result": 12}))
    w.unwatch(MINT)
    assert w._pending[-1]["method"] == "accountUnsubscribe" and w._pending[-1]["params"] == [11]
    assert w.on_message(notification(11, 10**15)) is None    # unsubscribed: dropped even if the node still sends
    w._resubscribe_all()
    assert [r["params"][0] for r in w._pending] == [MINT2] and w.stats.subscribed == set()


def test_a_callback_that_raises_does_not_break_the_feed():
    def boom(*a):
        raise ValueError("x")
    w = aw.AgentBuyWatch("wss://x", boom)
    w.watch(MINT)
    w.on_message(json.dumps({"id": w._pending[0]["id"], "result": 3}))
    w.on_message(notification(3, 10**15))
    assert w.on_message(notification(3, 10**15 - 10**13)) is not None


class FakeWs:
    """A websocket that answers subscriptions, then plays a script of messages, then drops."""

    def __init__(self, script: list, log: list) -> None:
        self.script, self.log = list(script), log
        self.subs: dict[int, int] = {}
        self.inbox: list[str] = []
        self.next_sub = 50

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False

    async def send(self, raw: str) -> None:
        m = json.loads(raw)
        self.log.append(m["method"])
        if m["method"] == "accountSubscribe":
            self.inbox.append(json.dumps({"jsonrpc": "2.0", "id": m["id"], "result": self.next_sub}))
            self.next_sub += 1

    async def recv(self) -> str:
        if self.inbox:
            return self.inbox.pop(0)
        if self.script:
            item = self.script.pop(0)
            if isinstance(item, Exception):
                raise item
            await asyncio.sleep(0)
            return item
        raise ConnectionError("closed")


@pytest.mark.asyncio
async def test_run_subscribes_sees_a_buy_and_reconnects_after_a_drop():
    seen, sent = [], []
    s0 = 10**15
    scripts = [[notification(50, s0), notification(50, s0 - 10**13, slot=9)], [notification(50, s0 - 10**13)]]
    connects = []

    def connect(url, **kw):
        connects.append(url)
        ws = FakeWs(scripts.pop(0) if scripts else [], sent)
        return ws

    async def on_buy(mint, slot, supply, burned):
        seen.append((mint, slot, burned))

    w = aw.AgentBuyWatch("wss://node", on_buy, connect=connect)
    w.watch(MINT)
    task = asyncio.create_task(w.run())
    for _ in range(200):
        await asyncio.sleep(0.01)
        if w.stats.connects >= 2 and w.stats.drops >= 1:
            break
    w.stop()
    task.cancel()
    try:
        await task
    except (asyncio.CancelledError, Exception):
        pass
    assert seen == [(MINT, 9, 10**13)]
    assert w.stats.connects >= 2 and sent.count("accountSubscribe") >= 2    # asked again on the new connection
