"""The twelfth outside review (Oct 26, read-only, at 82f8545): one failing test per Part A finding that a test can
reproduce. All three failed at 82f8545; each passes with its fix (the follow-up test was rewritten for the fix's
back-off: a failed request waits 1, 2, 4, then 6 h, given up a week after the graduation).

1. The registered 2-vs-3 slot replay (research/slot_test.py, Ideas #344) and the report's slot line hold each buy's
   slot to the shadow book's `exit_ts`. For a never-graduate whose coin stopped trading before the 2 h time stop
   (144 of F's 208 never-graduates, 11% of its rule buys: reason "6 h", not "time stop"), `simulate` falls back to
   the LAST CANDLE, so the replay frees the slot minutes after the buy, while the bot holds the dead coin to its
   120-minute time stop (exits.time_stop_minutes). Ideas #344 registered "a never-graduate to the 2 h time stop".
2. A graduate's 24 h follow-up (memebot/strategy/followup.py) gives up for good after TRIES reads an hour apart
   (6 h). pump.fun's Cloudflare block of Oct 16 lasted 16 h, so every graduate that came due inside such a block
   loses its follow-up permanently, although the API answers again afterwards.
3. `memebot export-graduates` writes every graduate's price at 5 min (x5m: the ~300 s sale's level) in the clear,
   the rule's own coins inside the registered windows (from Oct 17) included, while the report hides those coins'
   results until each test has read them (ShadowBook.verdict_kept). The export is meant to be read by whoever runs
   the studies, so the windows' outcomes reach them through it.
"""

from memebot.portfolio.store import Store
from memebot.strategy.boost import (
    GRAD_PRICE_SOL,
    TICK_DELAY_S,
    ShadowTrade,
    SideCosts,
    simulate,
    slot_end,
    slot_replay,
)
from memebot.strategy.followup import RETRY_S, TRIES, followups_once

from .test_followup_oct22 import Api, G

TIME_STOP_S = 120 * 60.0       # exits.time_stop_minutes for BOOST: the bot sells a never-graduate then, not before
COSTS = SideCosts(buy_pct=3.3, sell_amm_pct=2.3, sell_curve_pct=3.3, fixed_pct=0.4)


def candle(t, x):
    p = x * GRAD_PRICE_SOL
    return (t, p, p, p, p)


def test_the_slot_replay_holds_a_dead_never_graduates_slot_to_the_time_stop_as_the_bot_does():
    entry = G
    # the coin's last trade came 10 minutes after the buy (its curve was drained); no candle after that
    candles = [candle(entry - 60, 0.86)] + [candle(entry + 60 * k, 0.86 - 0.08 * k) for k in range(1, 11)]
    now = entry + TIME_STOP_S + 1000
    exit_t, ret, reason = simulate(entry, 0.86 * GRAD_PRICE_SOL, candles, None, now, COSTS, stop_pct=100.0,
                                   exit_after_s=300.0, curve_time_stop_s=TIME_STOP_S)
    assert reason == "6 h" and exit_t == entry + 600 and ret < -50          # the premise: the last candle, not 2 h
    dead = ShadowTrade("A", "a", entry - 15, 0.86 * GRAD_PRICE_SOL, 0.86, entry - 1200, traded=True, entry_ts=entry,
                       exit_ts=exit_t, ret_pct=ret, reason=reason)
    later = ShadowTrade("B", "b", entry + 1800 - 15, 0.86 * GRAD_PRICE_SOL, 0.86, entry, traded=True,
                        entry_ts=entry + 1800, exit_ts=entry + 2100, ret_pct=10.0, reason="sold into BOOST",
                        graduated_at=entry + 1800 + 60)
    # with one slot the bot still holds A (sold at the 120-minute time stop) when B comes 30 minutes later: it
    # can't buy B. The replay frees A's slot at its last candle and buys B
    assert [t.mint for t in slot_replay([dead, later], 1, now, TIME_STOP_S)] == ["A"]


def test_a_graduate_the_hybrid_sold_frees_its_slot_at_its_g30_sale():
    g = G + 600
    t = ShadowTrade("H", "h", G - 15, 0.86 * GRAD_PRICE_SOL, 0.86, G - 1200, traded=True, entry_ts=G, exit_ts=g + 300,
                    ret_pct=-20.0, reason="sold into BOOST", graduated_at=g)
    t.policy_key, t.policy_reason = "k", "hybrid exit: 0.95x at 30s, under 1.1x"
    assert slot_end(t, TIME_STOP_S, 30.0, "k") == g + 30 + TICK_DELAY_S
    assert slot_end(t, TIME_STOP_S, 30.0, "older exits") == g + 300           # scored under other exits: its sale
    t.policy_reason = "sold into BOOST"
    assert slot_end(t, TIME_STOP_S, 30.0, "k") == g + 300                     # held through the call: the 300 s sale


async def test_a_follow_up_is_read_once_an_api_block_longer_than_its_tries_has_passed():
    store = Store(":memory:")
    store.graduate_put("C", G, {"pool": "P"})
    block_h = TRIES + 2                       # an 8 h block, half the Oct 16 one
    api = Api(fail=10**6)
    due = G + 24 * 3600 + 600 + 1
    for h in range(block_h):
        assert await followups_once(store, api, due + h * RETRY_S) == 0
    # the block is over: the graduate is still in the journal, and a read within its back-off gets its 24 h. On the
    # reviewed code the row was marked done after TRIES failures and never asked again
    api.fail = 0
    got = 0
    for h in range(block_h, block_h + 7):
        got += await followups_once(store, api, due + h * RETRY_S)
    assert got == 1 and store.graduates_count() == (1, 1, 0)


async def test_the_graduates_export_masks_the_rules_coins_inside_a_pending_registered_window(tmp_path):
    import csv
    from datetime import datetime, timezone

    from memebot.cli import main

    db = tmp_path / "memebot.db"
    store = Store(str(db))
    oct20 = datetime(2026, 10, 20, 12, tzinfo=timezone.utc).timestamp()     # inside the night test's and P's windows
    # a coin the rule watched (it is in the shadow book) that graduated on Oct 20, with its follow-up read
    store.conn.execute("INSERT INTO shadow_trades(mint, ts, data) VALUES (?,?,?)", ("RULE", oct20 - 600, "{}"))
    store.conn.commit()
    store.graduate_put("RULE", oct20, {"pool": "P"})
    store.graduate_put("OTHER", oct20 + 60, {"pool": "Q"})
    await followups_once(store, Api(), oct20 + 24 * 3600 + 700, max_n=2)       # both due: both followed up
    assert store.graduates_count() == (2, 2, 0)
    store.conn.close()
    assert not (tmp_path / "night_test_verdict.json").exists()              # no registered test has read its window
    out = tmp_path / "g.csv"
    assert main(["export-graduates", str(out), "--db", str(db)]) == 0
    rows = {r["mint"]: r for r in csv.DictReader(open(out))}
    assert rows["OTHER"]["x5m"] != ""                                        # every other graduate: in full
    assert rows["RULE"]["rule_watched"] == "True" and rows["RULE"]["x5m"] == ""   # the rule's coin: masked
