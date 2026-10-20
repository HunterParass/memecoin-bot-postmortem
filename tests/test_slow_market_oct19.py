"""The slow-market skip (Ideas #157, Oct 19): test P's rule as a trading switch, off until its forward check holds.
With it on, no BOOST buys while `slow_market_max_grads` or fewer coins graduated in the hour before, with the feeds
up that hour; the shadow book still follows the skipped coins, and P's own study reads every buy either way."""

from datetime import datetime, timezone

import pytest
from pydantic import ValidationError

from memebot.config import BoostStrategyConfig, Config
from memebot.engine import _decision
from memebot.portfolio.store import Store
from memebot.strategy.boost import FILL_MODEL, PACE_VERSION, ShadowBook, pace_features, slow_market
from memebot.strategy.certify import policy_fingerprint
from memebot.utils.clock import SimClock

from .test_report_audit_oct11 import paper_engine, shadow

DAY = datetime(2026, 10, 20, tzinfo=timezone.utc).timestamp()
NOON = DAY + 12 * 3600


def feed(store, end, grads, launch_every=10.0, gap_at=None):
    """`grads` graduation events (distinct coins) and a launch every `launch_every` s in the hour before `end`;
    `gap_at`: no launches for 5 minutes from that time (the feed down)."""
    for k in range(grads):
        store.event("graduation", mint=f"G{k}", ts=end - 3000 + k)
    store.event("graduation", mint="G0", ts=end - 100)          # the same coin twice counts once
    store.event("graduation", mint="OLD", ts=end - 3700)        # before the hour
    ts, rows = end - 3600 + 1, []
    while ts < end:
        if gap_at is None or not gap_at <= ts < gap_at + 300:
            rows.append((f"L{ts}", "c", ts))
        ts += launch_every
    store.conn.executemany("INSERT INTO launches(mint, creator, ts) VALUES (?,?,?)", rows)
    store.conn.commit()


def test_the_journal_counts_the_hours_graduations_and_sees_the_feed_gaps():
    store = Store(":memory:")
    feed(store, NOON, 30)
    p = store.market_pace(NOON)
    assert p["g"] == 30 and p["launches"] == 360 and p["gap_s"] <= 10.0
    store2 = Store(":memory:")
    feed(store2, NOON, 30, gap_at=NOON - 1800)
    assert store2.market_pace(NOON)["gap_s"] > 300
    assert Store(":memory:").market_pace(NOON) == {"g": 0, "launches": 0, "gap_s": 3600.0}   # no feed: can't be read


def test_off_by_default_and_on_it_skips_only_a_slow_hour_with_the_feeds_up():
    assert BoostStrategyConfig().slow_market_max_grads == 0
    with pytest.raises(ValidationError):
        BoostStrategyConfig(slow_market_max_grads=-1)
    eng = paper_engine(SimClock(start=NOON))
    feed(eng.store, NOON, 30)
    assert eng._boost_can_buy(NOON)[0]                            # off: buys
    eng.cfg.strategies.boost.slow_market_max_grads = 40
    ok, why = eng._boost_can_buy(NOON)
    assert not ok and why.startswith("slow market: 30 graduations") and _decision(why) == "slow market"
    eng.cfg.strategies.boost.slow_market_max_grads = 29
    assert eng._boost_can_buy(NOON)[0]                            # 30 is more than 29: a normal hour
    eng2 = paper_engine(SimClock(start=NOON))
    feed(eng2.store, NOON, 30, gap_at=NOON - 1800)
    eng2.cfg.strategies.boost.slow_market_max_grads = 40
    assert eng2._boost_can_buy(NOON)[0]                           # the feeds were down: the count can't be read


def paced(i, ts, ret, g, gap=5.0, decision="bought"):
    t = shadow(i, ts, ret, decision=decision)
    t.entry_ts = ts + 60
    t.features.update(pace_features({"g": g, "launches": 300, "gap_s": gap}), pace_v=PACE_VERSION)   # as pace_once
    return t


def test_the_rule_as_it_trades_leaves_slow_buys_out_only_with_the_skip_on():
    now = DAY + 3 * 86400
    book = ShadowBook(Config().strategies.boost)
    book.cfg.skip_hours_utc = []
    for k in range(30):
        slow = k % 3 == 0
        book.trades.append(paced(k, now - 2 * 86400 + k * 3600, -20.0 if slow else 10.0, 35 if slow else 55))
    book.trades.append(paced(99, now - 86400, 10.0, 20, gap=900.0))   # slow-looking, but the feeds were down
    assert not any(book.rule_skips(t) for t in book.trades)
    kept, _ = book.scorecard_sets(now)
    assert len(kept) == 31
    lines = book.scorecard(now)
    line = next(x for x in lines if x.startswith("  slow market (40 or fewer"))
    assert "the skip is off: the rule buys these): 10, graduated 100%, averaged -20.0%" in line
    assert "the rest 20, graduated 100%, averaged +10.0%" in line
    assert any("1 more buys had the feeds down" in x for x in lines)
    assert any("/research paceconfirm" in x for x in lines)
    book.cfg.slow_market_max_grads = 40
    assert sum(book.rule_skips(t) for t in book.trades) == 10
    kept, _ = book.scorecard_sets(now)
    assert len(kept) == 21 and len(book.gate_trades(now)) == 21
    assert any("skipped, not bought): 10" in x for x in book.scorecard(now))
    # fourth review, Oct 20: the replayed rule is judged on the replay's own count; the paper bot's "slow market"
    # decision, made at its own moment, doesn't make a buy slow for it. Off, nothing is skipped
    t = paced(100, now - 3600, 5.0, 80, decision="slow market")
    assert not slow_market(t, 40)
    t = paced(101, now - 3600, 5.0, 30)
    assert slow_market(t, 40) and not slow_market(t, 0)
    t.features.pop("pace_v")                                       # a count of the old method: not read
    assert not slow_market(t, 40)


def test_the_backfill_reads_the_pace_at_the_replays_buy_for_coins_the_bot_never_decided():
    store = Store(":memory:")
    feed(store, NOON, 12)
    book = ShadowBook(Config().strategies.boost, store)
    t = shadow(1, NOON - 120, 10.0)
    t.entry_ts = NOON
    decided = paced(2, NOON - 100, 10.0, 77)                      # the bot recorded its own at the buy decision
    book.trades += [t, decided]
    assert book.pace_once(NOON + 30) == 0                         # under a minute after the buy: not yet
    assert book.pace_once(NOON + 120) == 1
    assert t.features["pace_g"] == 12 and t.features["pace_gap_s"] <= 10.0 and decided.features["pace_g"] == 77
    assert book.pace_once(NOON + 240) == 0


def test_turning_it_on_starts_a_new_certification_test_and_off_leaves_the_fingerprint_alone():
    cfg = Config()
    fp = policy_fingerprint(cfg, FILL_MODEL)
    cfg.strategies.boost.slow_market_max_grads = 0
    assert policy_fingerprint(cfg, FILL_MODEL) == fp
    cfg.strategies.boost.slow_market_max_grads = 40
    assert policy_fingerprint(cfg, FILL_MODEL) != fp


def test_p_reads_every_buy_whatever_the_switch_says(tmp_path):
    """Switched on before the forward check, the skip mustn't empty P's SLOW group: the study reads the slow buys."""
    from .test_pace_week_study import SLOW_HOURS, journal, study
    db = tmp_path / "j.db"
    journal(db)
    store = Store(str(db))
    book = ShadowBook(Config().strategies.boost, store)
    book.trades = book.all_trades()
    for t in book.trades:
        if datetime.fromtimestamp(t.ts, tz=timezone.utc).hour in SLOW_HOURS:
            t.decision = "slow market"                            # as the bot records a coin it skipped
    book._persist(book.trades)
    store.conn.close()
    on = tmp_path / "config.yaml"
    on.write_text("strategies:\n  boost:\n    slow_market_max_grads: 40\n", encoding="utf-8")
    buys, grads, launches, _ = study.load(str(db), str(on))
    rows = study.add_pace(buys, grads, launches)
    assert sum(datetime.fromtimestamp(r["ts"], tz=timezone.utc).hour in SLOW_HOURS for r in rows) == 18 * 6 * 2
    assert study.pace_test(rows)[0].startswith("LEAD")


def test_counts_of_the_old_method_are_counted_again_at_the_replays_buy():
    """Fourth review, Oct 20: before the split, pace_g held the bot's own decision-time count; pace_once only filled
    missing ones, so the old values stayed under the replay's name. Now they are counted again (pace_v)."""
    store = Store(":memory:")
    feed(store, NOON, 12)
    book = ShadowBook(Config().strategies.boost, store)
    t = shadow(1, NOON - 120, 10.0)
    t.entry_ts = NOON
    t.features.update(pace_g=77, pace_launches=300, pace_gap_s=5.0)   # the old method's count, no pace_v
    book.trades.append(t)
    assert book.pace_once(NOON + 120) == 1
    assert t.features["pace_g"] == 12 and t.features["pace_v"] == PACE_VERSION
