"""Nov 26 (research/NOV30_READINESS.md): the chain rescue reads the bot's look buys whose certification day the ledger
hasn't written yet before the look buys of days it has. A written day is never rewritten (certify.settle), so after
the Nov 21-26 outage the rescue spent its day's credits on look buys that could no longer count there, oldest first,
while the next day's look buys waited behind them and were written as total losses. Fakes only."""

from dataclasses import asdict

from memebot.config import Config
from memebot.data.shadow_rescue import ChainRescue, Want
from memebot.portfolio.store import Store
from memebot.strategy import certify
from memebot.strategy.boost import ShadowBook, bot_would_buy

from .test_boost import old_levels, trig
from .test_shadow_rescue_nov22 import FakeChain, new_mint

DAY = 86400.0
START = certify.day_start("2026-10-31")       # certification test 3's first day (Oct 31: certify.VOIDS)
NOV22, NOV25, NOV26 = (certify.day_start(f"2026-11-{d}") for d in (22, 25, 26))
NOW = NOV26 + 18 * 3600                       # the d9cc04a install's evening: Nov 25 written at 07:00, Nov 26 not yet


def look_buy(book, ts):
    st = book.record(trig(new_mint(), ts=ts), traded=True)
    st.decision, st.features["rule_check"] = "bought", "pass"
    book.set_decision(st, "bought")
    assert bot_would_buy(st, strict=True)
    return st


def written_through(store, last: float) -> None:
    """Test 3's ledger, every day from its start through `last` written (the results don't matter here)."""
    test = {"j": 3, "start": START, "policy": "5875f66c"}
    store.kv_set(certify.KV_KEY, test)
    days = [asdict(certify.Cohort(certify.day_name(d), 0, 0.0, 0, 0)) for d in range(int(START), int(last) + 1,
                                                                                         int(DAY))]
    store.kv_set(certify.LEDGER_KEY, {**test, "days": days})


def backlog(store):
    """An outage's backlog: a look buy of Nov 22 (written Nov 23), one of Nov 25 and one of Nov 26, and a trigger of
    Nov 22 the bot didn't buy, all open and queued for the chain."""
    book = ShadowBook(old_levels(Config()).strategies.boost, store)
    old = look_buy(book, NOV22 + 12 * 3600)
    mid = look_buy(book, NOV25 + 20 * 3600)
    new = look_buy(book, NOV26 + 9 * 3600)
    other = book.record(trig(new_mint(), ts=NOV22 + 11 * 3600), traded=False)
    rescue = ChainRescue(FakeChain({}), store, clock=lambda: NOW)
    rescue.book = book
    for t in (old, mid, new, other):
        rescue.wants[t.mint] = Want(t.mint, NOW - 3600)
    return rescue, old, mid, new, other


def order(rescue) -> list[str]:
    return [w.mint for w, _ in rescue.queue(NOW)]


def test_the_look_buys_of_a_day_not_yet_written_are_read_first():
    store = Store(":memory:")
    rescue, old, mid, new, other = backlog(store)
    written_through(store, NOV25)
    # before: Nov 22's look buy first (the oldest), though its day was written on Nov 23 and can't change
    assert order(rescue) == [new.mint, old.mint, mid.mint, other.mint]


def test_the_ledger_decides_not_the_clock():
    """A day the bot hasn't written yet (held for its scores, or the bot was off) still counts as open."""
    store = Store(":memory:")
    rescue, old, mid, new, other = backlog(store)
    written_through(store, NOV25 - DAY)
    assert order(rescue) == [mid.mint, new.mint, old.mint, other.mint]


def test_without_a_certification_test_the_order_is_as_before():
    store = Store(":memory:")
    rescue, old, mid, new, other = backlog(store)
    assert order(rescue) == [old.mint, mid.mint, new.mint, other.mint]   # look buys first, then the oldest
