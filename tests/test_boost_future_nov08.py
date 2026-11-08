"""BOOST's future (Nov 8, research/BOOST_FUTURE_NOV08.md): the buyback monitor's new lines (randomized timing, the
bid left for the sale, farmed vs organic unboosted coins) and pump.fun's developer-channel watcher. No network."""

import random

from memebot.portfolio.store import Store
from memebot.strategy import buyback_watch as bw
from memebot.strategy import pump_channel_watch as pc
from tests.test_buyback_watch import FUND, NOW, Chain, Notifier, _feed

SOL = 1_000_000_000


async def test_a_normal_coin_now_carries_the_gap_spread_and_the_bid_left_at_294_s():
    store, chain, note = Store(":memory:"), Chain(), Notifier()
    w = bw.BuybackWatch(store, chain, per_hour=3600)
    m = chain.coin(NOW - 1000, buys=30, first_s=1, gap_s=11)   # Nov 5-8's shape: 30 buys 11 s apart, last at 320 s
    store.graduate_put(m, NOW - 1000, {"pool": "pump-amm"})
    await w.once(NOW, set(), note)
    row = store.buyback_rows(0)[0]
    assert row["v"] == 2 and row["gap_spread_s"] == 0 and row["last_s"] == 320
    # buys at 1 + 11 i: the first at or after 294 s is i = 27 (298 s), with 3 buys' SOL still in the vault
    assert abs(row["left_at_sale_sol"] - 3 * (FUND // 30) / SOL) < 1e-3   # kept to 4 decimals
    assert chain.calls.count("getTransaction") == 3          # the migration, the last buy, and the buy at 294 s
    assert "farmed" not in row                               # read only for unboosted coins


async def test_randomized_timing_alerts_even_when_the_median_gap_holds():
    rnd = random.Random(8)
    store, chain, note = Store(":memory:"), Chain(), Notifier()
    w = bw.BuybackWatch(store, chain, per_hour=3600)
    t = await _feed(store, w, chain, note, NOW - 86400, 40)
    assert not note.sent
    for _ in range(12):   # gaps drawn from 5-19 s: the median stays ~12 s, the spread jumps to ~12 s
        gaps = [rnd.choice([5, 7, 9, 12, 12, 15, 17, 19]) for _ in range(28)]
        t = await _feed(store, w, chain, note, t, 1, gaps=gaps)
    assert len(note.sent) == 1 and note.sent[0][0] == "error"
    msg = note.sent[0][1]
    assert "spread of the gaps between buys (p90 - p10) rose from 0 s to" in msg
    assert "seconds between buys" not in msg                 # the median gap didn't move


async def test_a_front_loaded_buyback_alerts_on_the_bid_left_for_the_sale_not_on_its_total():
    store, chain, note = Store(":memory:"), Chain(), Notifier()
    w = bw.BuybackWatch(store, chain, per_hour=3600)
    t = await _feed(store, w, chain, note, NOW - 86400, 40)
    # the same 17.58 SOL in the same 29 buys at the same rhythm, but 90% of it in the first 10 buys
    big = [int(0.9 * FUND) // 10] * 10
    small = [(FUND - sum(big)) // 19] * 18
    sizes = big + small + [FUND - sum(big) - sum(small)]
    for _ in range(4):
        t = await _feed(store, w, chain, note, t, 1, sizes=sizes)
    assert not note.sent
    t = await _feed(store, w, chain, note, t, 1, sizes=sizes)   # the fixed line: 5 of 20 under 1 SOL
    assert len(note.sent) == 1
    msg = note.sent[0][1]
    assert "SOL still to be spent when the sale window opens (294 s) was under 1.00 SOL on 5 of the last 20" in msg
    assert "less than two of its buys are left" in msg and "SOL bought per coin" not in msg
    t = await _feed(store, w, chain, note, t, 7, sizes=sizes)   # 12 of 20: the band too, in the same alert key set
    assert len(note.sent) == 2 and "fell from" in note.sent[1][1]
    t = await _feed(store, w, chain, note, t, 20)
    assert note.sent[-1][0] == "status" and "back inside its usual range" in note.sent[-1][1]


async def test_more_bid_left_at_the_sale_is_not_an_alert():
    store, chain, note = Store(":memory:"), Chain(), Notifier()
    w = bw.BuybackWatch(store, chain, per_hour=3600)
    t = await _feed(store, w, chain, note, NOW - 86400, 40)
    small = [int(0.1 * FUND) // 20] * 20
    big = [(FUND - sum(small)) // 9] * 8
    sizes = small + big + [FUND - sum(small) - sum(big)]       # 90% of the SOL after 220 s
    await _feed(store, w, chain, note, t, 20, sizes=sizes)
    assert not [m for k, m in note.sent if "still to be spent" in m]


async def test_unboosted_farmed_coins_read_as_an_anti_farm_rule_and_organic_ones_as_the_end():
    store, chain, note = Store(":memory:"), Chain(), Notifier()
    w = bw.BuybackWatch(store, chain, per_hour=3600)
    t = await _feed(store, w, chain, note, NOW - 86400, 40)
    for i in range(20):   # pump.fun stops boosting coins whose curve was bought out at once
        t = await _feed(store, w, chain, note, t, 1, fund=FUND if i % 2 else 0, curve_sigs=4)
    assert len(note.sent) == 1
    msg = note.sent[0][1]
    assert "SOL graduations boosted fell from 100% to 65%" in msg
    assert "all 7 unboosted coins read were FARMED" in msg and "rule against BOOST farming" in msg
    assert [r.get("farmed") for r in store.buyback_rows(0) if r["state"] == "unboosted"] == [True] * 10
    assert all("farmed" not in r for r in store.buyback_rows(0) if r["state"] == "boosted")

    store2, chain2, note2 = Store(":memory:"), Chain(), Notifier()
    w2 = bw.BuybackWatch(store2, chain2, per_hour=3600)
    t = await _feed(store2, w2, chain2, note2, NOW - 86400, 40)
    await _feed(store2, w2, chain2, note2, t, 20, fund=0)       # nothing gets boosted any more, organic coins included
    msg = note2.sent[0][1]
    assert "unboosted coins read were ORGANIC" in msg and "BOOST ending or shrinking for everyone" in msg
    assert "the on-chain switch is still on, so the bot keeps buying" in msg


async def test_a_failed_curve_read_keeps_the_coin_as_unknown():
    store, chain, note = Store(":memory:"), Chain(), Notifier()
    w = bw.BuybackWatch(store, chain, per_hour=3600)
    t = await _feed(store, w, chain, note, NOW - 86400, 40)
    orig = chain.call

    async def flaky(method, params):
        if method == "getSignaturesForAddress":
            raise RuntimeError("timeout")
        return await orig(method, params)

    chain.call = flaky
    await _feed(store, w, chain, note, t, 20, fund=0)
    rows = [r for r in store.buyback_rows(0) if r["state"] == "unboosted"]
    assert len(rows) == 20 and all(r.get("farmed") is None for r in rows)
    assert "unboosted coins' curves couldn't be read" in note.sent[0][1]


PAGE = """
<div class="tgme_widget_message_wrap"><div class="tgme_widget_message" data-post="pump_tech_updates/46" data-view="x">
<div class="tgme_widget_message_text js-message_text" dir="auto">Tomorrow we release depth-1 pairing.<br/><br/>Plus
new v2 trade instructions &amp; multi-hop swaps.</div>
<span class="tgme_widget_message_meta"><a class="tgme_widget_message_date" href="https://t.me/pump_tech_updates/46">
<time datetime="2026-10-07T20:11:53+00:00" class="time">20:11</time></a></span></div></div>
<div class="tgme_widget_message_wrap"><div class="tgme_widget_message" data-post="pump_tech_updates/47" data-view="y">
<div class="tgme_widget_message_text js-message_text" dir="auto">Hey everyone. We&#39;re enabling depth-2 tokens in
the next few hours.</div>
<span class="tgme_widget_message_meta"><a class="tgme_widget_message_date" href="https://t.me/pump_tech_updates/47">
<time datetime="2026-10-13T15:39:15+00:00" class="time">15:39</time></a></span></div></div>
"""
POST48 = """
<div class="tgme_widget_message_wrap"><div class="tgme_widget_message" data-post="pump_tech_updates/48" data-view="z">
<div class="tgme_widget_message_text js-message_text" dir="auto">From Monday the BOOST <b>buyback</b> funds only
pools whose curve had 50+ holders. The migration gets a new account.</div>
<span class="tgme_widget_message_meta"><a class="tgme_widget_message_date" href="https://t.me/pump_tech_updates/48">
<time datetime="2026-11-20T15:00:00+00:00" class="time">15:00</time></a></span></div></div>
"""


def test_the_channel_page_parses_into_posts():
    posts = pc.parse_posts(PAGE)
    assert [p["n"] for p in posts] == [46, 47]
    assert posts[0]["date"] == "2026-10-07T20:11:53+00:00"
    assert posts[0]["text"].startswith("Tomorrow we release depth-1 pairing.") and "&amp;" not in posts[0]["text"]
    assert "multi-hop swaps." in posts[0]["text"] and "<br" not in posts[0]["text"]
    assert posts[1]["text"].startswith("Hey everyone. We're enabling depth-2")
    assert not pc.touches_boost(posts[1]["text"]) and pc.touches_boost(pc.parse_posts(POST48)[0]["text"])
    assert pc.parse_posts("<html>no posts</html>") == []


class Api:
    def __init__(self, page: str) -> None:
        self.html, self.fail = page, False

    async def page(self) -> str:
        if self.fail:
            raise RuntimeError("HTTP 503")
        return self.html


async def test_the_first_read_is_silent_and_a_new_post_about_the_buyback_is_an_error_message():
    store, note, api = Store(":memory:"), Notifier(), Api(PAGE)
    w = pc.PumpChannelWatch(store, api)
    assert await w.once(NOW, note) == 0 and not note.sent        # the first read only remembers the newest post
    assert store.kv_get(pc.KV_KEY)["last"] == 47
    assert await w.once(NOW + 3600, note) == 0 and not note.sent
    api.html = PAGE + POST48
    assert await w.once(NOW + 7200, note) == 1
    assert len(note.sent) == 1 and note.sent[0][0] == "error"
    msg = note.sent[0][1]
    assert "#48 (2026-11-20): From Monday the BOOST buyback funds only pools" in msg
    assert "mentions the buyback or migrations" in msg and "t.me/s/pump_tech_updates" in msg
    assert store.kv_get(pc.KV_KEY)["last"] == 48
    assert await w.once(NOW + 10800, note) == 0 and len(note.sent) == 1   # said once
    api.fail = True
    assert await w.once(NOW + 14400, note) == 0 and len(note.sent) == 1   # a failed fetch changes nothing
    assert store.kv_get(pc.KV_KEY)["last"] == 48
    assert any(e["kind"] == "pump_channel" for e in store.query("SELECT kind FROM events"))


async def test_a_new_post_about_something_else_is_a_status_message_and_doctor_shows_the_newest():
    store, note, api = Store(":memory:"), Notifier(), Api(PAGE)
    w = pc.PumpChannelWatch(store, api)
    assert pc.doctor_lines(store, NOW)[0][0] is None and "not read yet" in pc.doctor_lines(store, NOW)[0][1]
    await w.once(NOW, note)
    api.html = PAGE + POST48.replace("BOOST <b>buyback</b> funds only\npools whose curve had 50+ holders. The "
                                     "migration gets a new account.", "app gets a dark mode.")
    await w.once(NOW + 60, note)
    assert note.sent and note.sent[0][0] == "status" and "dark mode" in note.sent[0][1]
    ok, text = pc.doctor_lines(store, NOW + 120)[0]
    assert ok is True and "newest post #48 of 2026-11-20" in text
    ok, text = pc.doctor_lines(store, NOW + 30 * 3600)[0]
    assert ok is None and "is t.me reachable" in text


async def test_the_engine_runs_the_channel_watch_and_it_never_touches_trading():
    from tests.test_boost import NOW as BNOW
    from tests.test_boost import boost_engine

    eng = boost_engine([10.0] * 20)
    note = Notifier()
    eng.notifier = note
    assert await eng.pump_channel_once() == 0                    # not set up
    eng.pump_channel = pc.PumpChannelWatch(eng.store, Api(PAGE))
    assert await eng.pump_channel_once() == 0
    eng.pump_channel.api.html = PAGE + POST48
    assert await eng.pump_channel_once() == 1 and note.sent[0][0] == "error"
    assert eng._boost_can_buy(BNOW)[0] and not eng.boost_switched_off
    eng.offline_since = BNOW
    assert await eng.pump_channel_once() == 0
