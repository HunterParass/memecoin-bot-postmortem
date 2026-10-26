"""Audit of a2ef806..82f8545 (Oct 26): each test reproduces one finding and FAILS on 82f8545. Synthetic data only."""

import importlib.util
from pathlib import Path
from types import SimpleNamespace

from solders.keypair import Keypair

from memebot.config import Config
from memebot.execution.paper import PaperExecutor
from memebot.models import OrderRequest, Side, Stage
from memebot.risk.costs import price_impact_pct
from memebot.strategy.boost import GRAD_PRICE_SOL
from memebot.strategy.certify import KV_KEY, day_name, ledger, lines, settle
from memebot.strategy.followup import summarize
from memebot.utils.clock import SimClock

from .test_certify_history_oct16 import DAY
from .test_report_audit_oct11 import shadow
from .test_review_oct21c import GO, go_book
from .test_route_build import MINT, BuildJupiter, BuildRpc, build_response, executor

_spec = importlib.util.spec_from_file_location("slot_test_audit",
                                               Path(__file__).resolve().parent.parent / "research" / "slot_test.py")
stest = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(stest)
stest.DRAWS = 400


def _paper(fail_rate=0.0):
    cfg = Config()
    cfg.paper.fail_rate = fail_rate
    cfg.paper.extra_slippage_bps = 0
    return PaperExecutor(cfg.paper, cfg.execution, clock=SimClock(), sleep_for_latency=False)


# ------------------------------------------------------------------------------------------------ 1. paper vs live
async def test_paper_refuses_a_non_urgent_order_whose_price_impact_live_refuses():
    """live.py:614 refuses a non-urgent /build swap unsent when the route's price impact is over the order's slippage
    ("price impact 6.0% too high"). paper.py dropped its impact check (the old `impact + slip > limit`) for
    _route_check, which only refuses once the impact pushes the quote under the 10% reference floor: a 6% impact on
    a 3% order fills in paper."""
    order = dict(mint=MINT, side=Side.BUY, stage=Stage.MIGRATED, sol_amount=0.05, slippage_bps=300,
                 sol_price_usd=150.0, reference_price_usd=7.05)   # the route's 1.0 token is our price less 6%
    kp = Keypair()
    resp = build_response(kp.pubkey(), out=1_000_000, min_out=970_000)
    resp["priceImpactPct"] = "0.06"
    live = await executor(BuildRpc(), BuildJupiter(resp), kp).buy(OrderRequest(**order))
    assert not live.success and "price impact 6.0% too high" in live.error and live.fees_sol == 0

    liq = 2 * 150.0 * 0.05 * (1 / 0.06 - 1)                    # paper's own model: the same 6% impact
    assert abs(price_impact_pct(0.05, liq, 150.0) - 6.0) < 1e-6
    f = await _paper().buy(OrderRequest(**order, liquidity_usd=liq))
    assert not f.success and f.fees_sol == 0, f"paper filled what live refuses unsent: {f}"


async def test_paper_doesnt_charge_a_failed_landing_on_an_order_live_refuses_unsent():
    """The route's quote is known at the build (paper's first read), so live's price-floor refusal comes before
    anything is sent. paper.buy/sell draw the 'tx failed to land' lottery (fees paid) BEFORE _route_check, so ~4%
    (paper.fail_rate) of the orders live refuses unsent are booked in paper as landed failures that paid fees."""
    ex = _paper(fail_rate=1.0)

    async def rose(_):
        return 1.3                                              # 30% over the decision's price at the build

    ex.requote = rose
    f = await ex.buy(OrderRequest(mint="M", side=Side.BUY, stage=Stage.MIGRATED, sol_amount=0.05, slippage_bps=800,
                                  reference_price_usd=1.0, liquidity_usd=1e9, sol_price_usd=150.0))
    assert not f.success and "price floor" in (f.error or "") and f.fees_sol == 0, f


# ------------------------------------------------------------------------------------------------ 2. certification
def test_a_written_go_can_show_when_one_trade_a_day_never_gets_its_final_score(tmp_path, monkeypatch):
    """lines() needs `ok` = go_check(written + computed days, now), whose 14-day window must be complete at `now`. A day
    with a trade still waiting for its score is held out of the computed days for up to SCORING_WAIT_S (48 h), and the
    window always reaches a day that ended under ~30 h ago. With one never-scorable trade a day (policy_once returns
    None: no candle covering g+30, no entry price), the ledger writes every day at +48 h and says GO, but the report
    never does, at any hour."""
    from memebot.strategy import certify

    store, book = go_book(tmp_path, days=33)
    store.kv_set(KV_KEY, {"j": 1, "start": DAY, "policy": "p"})
    first = {}
    for t in sorted(book.trades, key=lambda t: t.entry_ts or t.ts):
        first.setdefault(day_name(t.entry_ts or t.ts), t.mint)
    stuck = set(first.values())
    real = certify.scoring_pending
    monkeypatch.setattr(certify, "scoring_pending", lambda b, t: t.mint in stuck or real(b, t))
    shown = []
    for h in (2, 8, 14, 20):
        now = DAY + 33 * 86400 + h * 3600
        settle(store, book, now, store.kv_get(KV_KEY))
        shown.append(lines(book, store, now)[0].endswith(GO))
    assert len(ledger(store, store.kv_get(KV_KEY))) >= 30          # the written ledger alone passes GO
    assert any(shown), "GO never shows: the newest day is always still waiting for a score"


def test_an_ended_tests_go_isnt_said_to_be_withdrawn_by_days_after_its_end(tmp_path):
    """recent_window(days, test, now) wants the 14 calendar days before `now` with no upper bound at the test's end, so
    from 30 h after a test's 90th day `ok` is False (days past the end are never computed) while the bot hasn't renewed
    it yet (its last day can wait 48 h for scores; or the bot is off): the report says "not yet" and the new note
    blames "what has settled since"."""
    from memebot.strategy.certify import LEDGER_AT_S, TEST_DAYS

    store, book = go_book(tmp_path, days=TEST_DAYS)
    store.kv_set(KV_KEY, {"j": 1, "start": DAY, "policy": "p"})
    end = DAY + TEST_DAYS * 86400
    settle(store, book, end + LEDGER_AT_S + 60, store.kv_get(KV_KEY))
    assert len(ledger(store, store.kv_get(KV_KEY))) == TEST_DAYS
    assert lines(book, store, end + 12 * 3600)[0].endswith(GO)
    out = lines(book, store, end + 30 * 3600)
    assert out[0].endswith(GO) and not any("withdraws it" in x for x in out), out[:3]


# ------------------------------------------------------------------------------------------------ 3. slot test
def test_the_slot_test_counts_its_unresolved_buys():
    """Docstring: "a buy in the window without a result is left out and counted; over 5%: INSUFFICIENT". An open shadow
    trade has entry_ts None (it's set when the trade resolves), so rows_from_book's `not t.entry_ts` skips it before
    the unresolved count: the count is always 0 and the 5% rule can never fire."""
    day0 = stest.START + 86400
    done = [shadow(i, day0 + i * 600, 10.0) for i in range(20)]
    for t in done:
        t.entry_ts = t.ts + 30
    open_ = [shadow(100 + i, day0 + 50_000 + i * 60, 0.0) for i in range(10)]
    for t in open_:
        t.ret_pct = t.exit_ts = t.entry_ts = None                  # not resolved yet (the candles API failed)
    book = SimpleNamespace(trades=done + open_, realistic_costs=None, costs=None, result=lambda t: t.ret_pct)
    rows, unresolved = stest.rows_from_book(book, {stest.day_of(day0)})
    assert len(rows) == 20
    assert unresolved == 10, f"{unresolved} unresolved counted: the 10 open buys were dropped silently"


def test_the_slot_test_reads_no_verdict_before_its_28_day_window_has_ended():
    """Docstring: WINDOW Oct 23 - Nov 20 (28 days); the report says the verdict comes "about Nov 20". counting_days
    stops at the newest settled day, and 20 counting days are enough, so a /research slots on Nov 13 locks a read-once
    verdict on 21 days. (Spec ambiguity: if an early read is intended, the docstring should say so.)"""
    up = {stest.day_of(stest.START + i * 86400): 86400.0 for i in range(40)}
    days, out = stest.counting_days(up, stest.START + 21 * 86400)   # run on Nov 13: the newest settled day Nov 12
    rows = []
    for i, d in enumerate(days):
        at = stest.START + i * 86400 + 3600
        for k, ret in enumerate((10.0, 10.0, 30.0)):
            t = shadow(10 * i + k, at + 10 * k, ret, exit_after=3000)
            t.entry_ts, t.real, t.ret_book = at + 10 * k, ret, ret
            rows.append(t)
    verdict, _ = stest.slot_test(rows, 0, days, out, stest.START + 22 * 86400)
    assert verdict == "INSUFFICIENT", f"a decisive verdict on {len(days)} of the window's 28 days: {verdict}"


# ------------------------------------------------------------------------------------------------ 4. follow-up
def test_the_followups_price_at_a_moment_is_a_close_from_before_it():
    """followup.summarize: "a price at a moment is the last close at or before it", but it picks candles by their
    START time, so x5m (and every checkpoint and c15 point) reads the close of the minute that STARTS at the moment,
    up to 60 s after it."""
    g = 1_792_000_000.0
    c = lambda t, x: (t, x * GRAD_PRICE_SOL, x * GRAD_PRICE_SOL, x * GRAD_PRICE_SOL, x * GRAD_PRICE_SOL)  # noqa: E731
    s = summarize([c(g, 1.0), c(g + 240, 1.0), c(g + 300, 2.0), c(g + 360, 2.0)], g)
    assert s["x5m"] == 1.0, f"x5m {s['x5m']}: the close at g+360 read as the price at g+300"
