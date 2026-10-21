"""Report audit, Oct 11: the numbers the user decides on (real money or not) in `memebot report` and the daily email.

Each CONFIRMED BUG test builds a small journal or shadow book whose right answer is worked out by hand in its
docstring, and fails on the code as audited (HEAD 036bcb4; unchanged at 6681d82). VERIFIED tests pin numbers that came out right, so a fix
elsewhere can't quietly change them. Fakes only: no network, no keys."""

import argparse
import re
import statistics
from datetime import datetime, timezone

import pytest

from memebot.config import Config, ShadowVariant
from memebot.engine import PAPER_TOPUP_KEY, Engine
from memebot.execution.paper import PaperExecutor
from memebot.models import Position, PositionStatus, Stage
from memebot.portfolio.store import Store
from memebot.risk.costs import CostModel
from memebot.strategy.boost import GRAD_PRICE_SOL, HYBRID_HOLD_X, SKIP_VERDICT_N, ShadowBook, ShadowTrade
from memebot.utils.clock import SimClock

from .test_engine import FakeMarket

NOW = datetime(2026, 10, 11, 12, tzinfo=timezone.utc).timestamp()   # a Sunday, noon UTC
DAY = "2026-10-12"
DAY0 = datetime(2026, 10, 12, tzinfo=timezone.utc).timestamp()
SOL_USD = 117.0   # FakeMarket.sol_price


# ---- helpers -------------------------------------------------------------------------------------------------------

def shadow(i, ts, ret, grad=True, small=False, exit_after=400.0, decision="bought", reason=None):
    """A closed shadow trade: triggered at `ts`, closed `exit_after` s later at `ret` % net. `small`: a climb the
    small-buy skip (min_climb_avg_buy_sol 0.3, the default) keeps the bot from buying."""
    t = ShadowTrade(f"M{i}", f"S{i}", ts, 0.86 * GRAD_PRICE_SOL, 0.86, ts - 1200, traded=not small)
    t.exit_ts, t.ret_pct = ts + exit_after, ret
    t.reason = reason or ("sold into BOOST" if grad else "time stop")
    t.graduated_at = ts + 60 if grad else None
    t.decision = "small-buy climb" if small else decision
    t.features["rule_check"] = "pass"   # the rule's checks ran on-chain (what the certification needs, 7th review)
    if small:
        t.features.update(climb_seen=True, climb_avg_buy=0.1)
    return t


def paper_engine(clock, path=":memory:", start=1.0):
    cfg = Config()
    cfg.risk.starting_balance_sol = start
    cfg.paper.fail_rate = 0.0
    cfg.paper.extra_slippage_bps = 0
    cfg.strategies.boost.enabled = False
    eng = Engine(cfg, FakeMarket(clock), PaperExecutor(cfg.paper, cfg.execution, clock=clock, sleep_for_latency=False),
                 Store(str(path)), clock=clock)
    eng.sol_price = SOL_USD
    return eng


def close_paper(eng, mint, at, pnl_sol, entry_sol=0.05):
    """A BOOST paper trade that closed at `at` with `pnl_sol`, as the engine books it (memory and journal)."""
    p = Position(mint=mint, symbol=mint, strategy="boost", stage=Stage.MIGRATED, entry_price_usd=1.0,
                 entry_sol=entry_sol, tokens=1000.0, opened_at=at - 600, remaining_tokens=0.0,
                 realized_sol=entry_sol + pnl_sol)
    p.closed_at, p.exit_reason, p.status = at, "sell into BOOST buyback (300s after graduation)", PositionStatus.CLOSED
    eng.portfolio.closed.append(p)
    eng.portfolio.cash_sol += pnl_sol
    eng.store.upsert_position(p)


def since_start_pct(report: str) -> float:
    [line] = [x for x in report.splitlines() if x.startswith("Equity:")]
    m = re.search(r"([+-]\d+(?:\.\d+)?)% since the start", line)
    assert m, line
    return float(m.group(1))


# ---- the "Ready for real money" gate -------------------------------------------------------------------------------

def test_ready_for_real_money_judges_the_rule_without_its_small_buy_skip():
    """CONFIRMED BUG (boost.py:2035, ShadowBook.readiness). The gate averages every closed shadow trade, including the
    small-buy climbs the rule skips (min_climb_avg_buy_sol 0.3, on by default; decision "small-buy climb"). Every other
    "as the rule buys them" number leaves them out (scorecard, BOOST switch, daily lines, health, size-check:
    small_climb()). Example: 240 trades over 14 days; the 200 the rule buys alternate +4% / -6% (average -1.0%), the
    40 skipped climbs made +60% each. The gate says "Ready for real money: YES (240 shadow trades ... averaged +9.2%
    (low end +7.7%))", though the trades real money would take lose 1% each. In October the skipped kind did better
    (+21% vs +6%), so this error leans toward a false YES, the one number the user goes live on. The gate also decides
    real-money buys
    (engine._boost_can_buy, live_gate). Fix: leave out small_climb(t, cfg.min_climb_avg_buy_sol) trades (and, like
    them, triggers the rule refuses for a creator fee: decision "creator fee too high"), as boost_rule_returns does;
    the new size line (portfolio/growth.py:171, gate_returns) copies this selection and needs the same fix."""
    book = ShadowBook(Config().strategies.boost)
    bought = 0
    for i in range(240):
        ts = NOW - 14.01 * 86400 + i * 5000
        small = i % 6 == 0
        ret = 60.0 if small else (4.0 if bought % 2 else -6.0)
        bought += not small
        book.trades.append(shadow(i, ts, ret, small=small, exit_after=1800))
    rule = [t.ret_pct for t in book.trades if t.decision != "small-buy climb"]
    assert len(rule) == 200 and statistics.mean(rule) == pytest.approx(-1.0)
    ready, why = book.readiness(NOW)
    assert not ready, f"the gate opens on trades the rule doesn't buy: {why}"


def test_ready_for_real_money_needs_its_trades_to_span_14_days_not_one_old_trial_trade():
    """CONFIRMED BUG (boost.py:2039, ShadowBook.readiness). The 14-day requirement measures from the oldest closed
    shadow trade in memory (30 days), not from the trades it averages (exits in the last 14 days). Example: one
    shadow trade from a trial run 20 days ago, then 215 trades over the last 9 days averaging +5%: the gate says
    "YES (215 shadow trades over the last 14 days averaged +5.0%)", but the trades span 9 days, and the trial trade
    isn't even among them. It opens ~5 days early, on half the market regimes it is meant to sit through (a bad
    stretch lasts days: research/LIVE_READINESS.md). Fix: take the span from the trades in the window (e.g. their
    first to last exit, or the UTC days with trades), not from min(t.ts) over every closed trade."""
    book = ShadowBook(Config().strategies.boost)
    book.trades.append(shadow(0, NOW - 20 * 86400, 5.0))
    for i in range(1, 216):
        book.trades.append(shadow(i, NOW - 9 * 86400 + i * 3600, 10.0 if i % 2 else 0.0))
    window = [t for t in book.trades if NOW - t.exit_ts <= 14 * 86400]
    assert len(window) == 215 and (NOW - min(t.ts for t in window)) / 86400 < 9.0
    ready, why = book.readiness(NOW)
    assert not ready, f"opened on 9 days of trades: {why}"


def test_verified_ready_for_real_money_standard_error_and_second_by_second_substitution():
    """VERIFIED (boost.py:2032-2055). 200 trades over 14 days, half +12% and half -10%: mean +1.0%, sample standard
    deviation sqrt(200 x 11^2 / 199) = 11.028, standard error 0.780, low end +0.22% > 0 -> YES. Half +11% / half -10%:
    mean +0.5%, sd 10.526, se 0.744, low end -0.24% -> NO, "could be luck". The second-by-second replay replaces the
    candle result where there is one: the 100 winners replayed at -10% make the mean -10% -> NO. Open trades and
    never-bought triggers (no_entry) don't count; never-graduates do."""
    def book_of(win):
        b = ShadowBook(Config().strategies.boost.model_copy(update={"skip_hours_utc": []}))   # trades at every hour; the night skip (#285) has its own tests
        for i in range(200):
            b.trades.append(shadow(i, NOW - 14.01 * 86400 + i * 6000, win if i % 2 else -10.0, grad=bool(i % 2),
                                   exit_after=1800))
        return b

    book = book_of(12.0)
    opened = ShadowTrade("OPEN", "OPEN", NOW - 3600, 0.86 * GRAD_PRICE_SOL, 0.86, NOW - 4000)
    never = ShadowTrade("NE", "NE", NOW - 7200, 0.86 * GRAD_PRICE_SOL, 0.86, NOW - 8000)
    never.no_entry, never.reason = True, "never reached the entry level on the curve"
    book.trades += [opened, never]
    ready, why = book.readiness(NOW)
    assert ready and "200 shadow trades" in why and "averaged +1.0% (low end +0.2%)" in why
    ready, why = book_of(11.0).readiness(NOW)
    assert not ready and "could be luck (low end -0.2%)" in why
    for t in book.trades:
        if t.ret_pct == 12.0:
            t.tick_ret_pct = -10.0
    ready, why = book.readiness(NOW)
    assert not ready and "averaged -10.0%" in why


# ---- the graduation share and the scorecard ------------------------------------------------------------------------

class LateGradApi:
    """pump.fun as the resolver sees it: a coin bought at 86% that sank to half and sat on the curve, sold by the
    2 h time stop, and graduated an hour after that (G). `now` is when the bot asks."""

    TS = NOW - 86400
    G = TS + 3 * 3600

    def __init__(self, now):
        self.now = now

    async def graduated_at(self, mint):
        return self.G if self.now >= self.G else None

    async def candles(self, mint, created_ms, before_s, currency="SOL", limit=1000):
        out = []
        for i in range(1, 5 * 60):
            t = self.TS + 60 * i
            if t >= before_s or t > self.now:
                break
            px = 0.43 * GRAD_PRICE_SOL if t < self.G else 1.05 * GRAD_PRICE_SOL
            out.append((t, px, px, px, px))
        return out

    async def trades_between(self, mint, start, until, pages):
        return [], True


def late_grad_book(api):
    cfg = Config()
    ex = cfg.exits_for("boost")
    book = ShadowBook(cfg.strategies.boost, None, api, CostModel(cfg.execution), stop_pct=ex.stop_loss_pct,
                      exit_after_s=ex.boost_sell_after_s, curve_time_stop_s=ex.time_stop_minutes * 60)
    t = ShadowTrade("LATE", "LATE", LateGradApi.TS, 0.86 * GRAD_PRICE_SOL, 0.86, LateGradApi.TS - 1800, traded=True)
    book.trades.append(t)
    return book, t


async def test_a_coin_sold_on_the_curve_does_not_become_a_graduate_because_it_graduated_after_we_sold():
    """CONFIRMED BUG (boost.py:1081 and 1318; simulate's amm flag, boost.py:318/342). The BOOST rule sells a coin still
    on the curve at the 2 h time stop. When the shadow book looks the coin up after it graduated later (an hour
    after our sale here), the trade is stamped graduated_at and costed as a PumpSwap sale. Same trade, same candles:
    resolved on time it is "time stop, -53.6%, never graduated"; resolved after a laptop sleep (resolve_once) it
    is "time stop, -53.1%, graduated" (curve sale charged the pool's fee); and the on-time one turns into a
    graduate too when the price-path recorder asks pump.fun later (paths_once fetches graduated_at for every
    closed trade without one). The scorecard then reads "graduated after the buy: 100%" for a -54% loss. The
    graduation share is the number the user is told to read first (LIVE_READINESS: "Read the graduation share
    first"), it drives the BOOST switch and the live-check's 87% bar, and here it depends on when the bot looked.
    Fix: keep g only when it came before the trade's exit (graduated while held), and charge a curve sale (time
    stop, 6 h) the curve's costs."""
    api = LateGradApi(LateGradApi.TS + 7200 + 180)          # looked up on time: 3 min after the time stop
    on_time, t1 = late_grad_book(api)
    assert await on_time.resolve_once(api.now) == 1
    assert t1.reason == "time stop" and t1.graduated_at is None
    late_api = LateGradApi(LateGradApi.TS + 4 * 3600)       # looked up after a sleep, the coin graduated meanwhile
    late, t2 = late_grad_book(late_api)
    assert await late.resolve_once(late_api.now) == 1
    assert t2.reason == "time stop" and t2.exit_ts == t1.exit_ts
    problems = []
    if t2.ret_pct != pytest.approx(t1.ret_pct):
        problems.append(f"the same curve sale nets {t2.ret_pct:+.3f}% instead of {t1.ret_pct:+.3f}%")
    if t2.graduated_at is not None:
        problems.append("resolved late, the curve sale counts as graduated")
    api.now = LateGradApi.G + 600                           # the price-path recorder's later lookup
    await on_time.paths_once(api.now)
    if t1.graduated_at is not None:
        problems.append("the price-path recorder later marked the curve sale graduated")
    share = [x for x in on_time.scorecard(t1.exit_ts + 3600) if "graduated after the buy" in x]
    assert not problems, "; ".join(problems) + f" ({share})"


def test_verified_scorecard_graduation_share_denominator_and_break_even():
    """VERIFIED (boost.py:1389-1489). Last 7 days, skip on: 8 graduates at +20%, 3 never-graduates at -80% (counted),
    2 skipped small-buy climbs (+50%, graduated: shown on their own line, not counted), 1 open trade, 1 never-bought
    trigger (Mayhem, no_entry) and 1 trade closed 8 days ago (none counted). 11 trades, average (160 - 240) / 11 =
    -7.3%, graduated 8/11 = 73% +- sqrt(.727 x .273 / 11) = 13%. Break-even from their own winners and losers:
    80 / (20 + 80) = 80%. The skip line: 2 skipped, 100% graduated, +50%, 'from 15 on'."""
    book = ShadowBook(Config().strategies.boost.model_copy(update={"min_climb_avg_buy_sol": 0.3}))   # skip on
    rows = [shadow(i, NOW - 86400, 20.0) for i in range(8)]
    rows += [shadow(10 + i, NOW - 86400, -80.0, grad=False, exit_after=7200) for i in range(3)]
    rows += [shadow(20 + i, NOW - 86400, 50.0, small=True) for i in range(2)]
    rows.append(shadow(30, NOW - 8 * 86400 - 3600, -90.0, grad=False))
    opened = ShadowTrade("OPEN", "OPEN", NOW - 3600, 0.86 * GRAD_PRICE_SOL, 0.86, NOW - 4000)
    mayhem = ShadowTrade("MAY", "MAY", NOW - 7200, 0.86 * GRAD_PRICE_SOL, 0.86, NOW - 8000)
    mayhem.no_entry, mayhem.reason, mayhem.features["mayhem"] = True, "Mayhem coin: not bought", True
    book.trades += rows + [opened, mayhem]
    text = "\n".join(book.scorecard(NOW))
    assert "  11 trades: average -7.3%" in text
    assert "graduated after the buy: 73% (+-13%)   [about 80% needed to break even on these trades' own" in text
    assert "small-buy climbs skipped: 2, graduated 100%, they averaged +50%" in text
    assert f"-> 2 so far; the line compares them with the other coins from {SKIP_VERDICT_N} on" in text


def test_verified_small_buy_skip_verdict_from_skip_verdict_n_on():
    """VERIFIED (boost.py:1446-1461). With SKIP_VERDICT_N (15) skipped climbs, 13 graduated (87%) averaging +10%, against
    the 11 bought coins at 73% and -7.3%: better on both counts -> "the skip is costing money" with the command to turn
    it off. With the skip off (min_climb_avg_buy_sol 0) the same coins are followed at SKIP_REF_CUT and bought: the
    line says leaving it off is right, and the bought trades now count them (26 trades)."""
    def book_of(cut):
        cfg = Config().strategies.boost
        cfg.min_climb_avg_buy_sol = cut
        b = ShadowBook(cfg)
        b.trades += [shadow(i, NOW - 86400, 20.0) for i in range(8)]
        b.trades += [shadow(10 + i, NOW - 86400, -80.0, grad=False, exit_after=7200) for i in range(3)]
        b.trades += [shadow(20 + i, NOW - 86400, (10.0 * 15 - 2 * (-5.0)) / 13 if i < 13 else -5.0, grad=i < 13,
                            small=True) for i in range(SKIP_VERDICT_N)]
        if cut == 0:   # bought: no "small-buy climb" decision, only the climb read
            for t in b.trades:
                if t.decision == "small-buy climb":
                    t.decision = "bought"
        return b

    text = "\n".join(book_of(0.3).scorecard(NOW))
    assert "small-buy climbs skipped: 15, graduated 87%, they averaged +10%" in text
    assert "-> they did at least as well as the other coins: the skip is costing money" in text
    text = "\n".join(book_of(0.0).scorecard(NOW))
    assert "  26 trades:" in text and "leaving the skip off is right" in text


# ---- the shadow variant table and the per-day lines ----------------------------------------------------------------

def test_rule_variant_table_compares_against_the_trades_the_current_rules_buy():
    """CONFIRMED BUG (boost.py:2168, ShadowBook.variant_lines). The table's "current rules" are every closed trigger,
    small-buy climbs included, though the current rules skip them; variants are compared on them too. Example, 10
    days: each day one coin at 03:00 UTC (-20%), four at 12:00-15:00 (+5%), and one small-buy climb at 03:30 (+60%,
    skipped). The rule buys 50 coins averaging 0.0%; "skip 00-06 UTC" would drop the ten -20% coins: +4.0 points a
    trigger (noise +-2.3), LEADS. The table says "the current rules bought 60 and averaged +10.0%", and the skip
    variant "-6.7 points a trigger ... TRAILS" (it is charged for dropping the +60% climbs the rule never buys). A
    rule change the user would adopt by hand from this table reads backwards. Fix: score the current rules and each
    variant with the small-buy skip applied (leave small_climb() triggers out of `rows`, or count them as not bought
    on both sides)."""
    cfg = Config().strategies.boost
    cfg.skip_hours_utc = []   # the rules buy at every hour here, so the variant that skips the night differs
    cfg.shadow_variants = {"skip 00-06 UTC": ShadowVariant(skip_hours_utc=[0, 1, 2, 3, 4, 5])}
    book = ShadowBook(cfg)
    i = 0
    for d in range(1, 11):
        day0 = NOW - 12 * 3600 - d * 86400
        for h, ret, small in ((3, -20.0, False), (12, 5.0, False), (13, 5.0, False), (14, 5.0, False),
                              (15, 5.0, False), (3.5, 60.0, True)):
            t = shadow(i, day0 + h * 3600, ret, small=small)
            early = datetime.fromtimestamp(t.ts, tz=timezone.utc).hour < 6
            t.variants = {"skip 00-06 UTC": {"ret": None, "reason": "filtered out"} if early
                          else {"ret": ret, "reason": "sold into BOOST"}}
            book.trades.append(t)
            i += 1
    text = "\n".join(book.variant_lines(NOW))
    assert "the current rules bought 50 and averaged +0.0% a trade" in text, text
    [line] = [x for x in text.splitlines() if "skip 00-06 UTC" in x]
    assert "LEADS" in line, line


def test_by_day_lines_do_not_show_a_half_day_as_a_full_one():
    """CONFIRMED BUG (boost.py:1719-1735, ShadowBook.daily_lines). "by day (UTC), last 7 days" takes trades from the last
    7 x 24 h, then groups them by UTC date: at noon it prints 8 days, the first holding only its last 12 hours. With
    one trade an hour, Sun Oct 04 shows 12 trades next to 24 on every other day: a quiet day that never happened, on
    the line meant to show whether a week was one lucky day. Fix: start the window at a UTC midnight (7 full days plus
    today so far), or leave the partial first day out."""
    book = ShadowBook(Config().strategies.boost.model_copy(update={"skip_hours_utc": []}))   # trades at every hour; the night skip (#285) has its own tests
    for h in range(1, 24 * 8):
        book.trades.append(shadow(h, NOW - h * 3600 - 400, 5.0))
    lines = book.daily_lines(NOW)[1:]
    today = datetime.fromtimestamp(NOW, tz=timezone.utc).strftime("%a %b %d")
    short = [x.strip() for x in lines if today not in x and " 24 trades" not in x]
    assert not short, f"partial days shown as days: {short}"


# ---- selling at other times (hybrid) -------------------------------------------------------------------------------

def test_verified_selling_at_other_times_hybrid_cells():
    """VERIFIED (boost.py:1889-1943). Six coins sold into the BOOST at 300 s with +5% (gross = 1.05 + the book's fixed
    costs). Three slid: 1.0x the graduation price to g+20, 0.9x to g+100, then 0.8x (the 300 s sale's price, at g+302).
    Three were at 1.2x until g+100. The g+30 hybrid sells the sliders at g+32 (0.9x: +12.5% x gross each) and holds the
    others (0): mean 6.25 x gross, two standard errors 2 x sqrt(1.2) x 6.25 x gross / sqrt(6). At g+15 the sliders are
    at 1.0x (under 1.1x): sold at g+17 at 1.0x, +25% x gross, mean 12.5 x gross."""
    store = Store(":memory:")
    cfg = Config()
    book = ShadowBook(cfg.strategies.boost, store, None, CostModel(cfg.execution), exit_after_s=300.0)
    for i in range(6):
        ts = NOW - 86400 + i * 3600
        t = shadow(i, ts, 5.0)
        g = t.graduated_at
        slide = i < 3
        path = []
        for s in range(-200, 500):
            x = s - (g - ts)   # seconds after graduation
            px = (1.0 if x <= 20 else 0.9) if slide and x <= 100 else 1.2 if x <= 100 else 0.8
            path.append([s, px * GRAD_PRICE_SOL])
        store.path_put(t.mint, ts, {"t0": ts, "path": path})
        book.trades.append(t)
    gross = 1.05 + book.costs.fixed_pct / 100
    line = book.exit_timing_line(NOW)
    m30, m15 = 6.25 * gross, 12.5 * gross
    se30, se15 = 2 * 6.25 * gross * 1.2 ** 0.5 / 6 ** 0.5, 2 * 12.5 * gross * 1.2 ** 0.5 / 6 ** 0.5
    assert f"30 s unless {HYBRID_HOLD_X:g}x+ {m30:+.1f} (±{se30:.1f})" in line, line
    assert f"15 s unless {HYBRID_HOLD_X:g}x+ {m15:+.1f} (±{se15:.1f})" in line, line
    assert "vs 300 s" in line


# ---- the daily email: equity, P&L, top-up, vault -------------------------------------------------------------------

async def test_daily_email_counts_the_days_trades_from_before_a_restart():
    """CONFIRMED BUG (engine.py:2643 with engine.py:280 restore_state). "Closed that day" reads the in-memory
    portfolio.closed, which a restart leaves empty (restore_state rebuilds open positions only). Example: 3 trades
    close at 02:00, 05:00, 08:00 UTC for -0.040, -0.045, -0.030 SOL; `memebot restart` at 10:00 (an update, a crash
    and the supervisor, Windows Update); one trade closes at 15:00 for +0.020. The email says "Closed that day: 1
    trade(s), 1 won, net +0.0200 SOL"; the day was 4 trades, 1 won, net -0.0950 SOL. A losing day reads as a winning
    one on the bot's most-read number. Fix: build the day from store.closed_positions() (as `memebot status` does) or
    reload portfolio.closed in restore_state."""
    import tempfile
    from pathlib import Path

    db = Path(tempfile.mkdtemp()) / "j.db"
    clock = SimClock(start=DAY0 + 3600)
    eng = paper_engine(clock, db)
    eng.restore_state()
    await eng.record_equity_once()
    for i, (h, pnl) in enumerate([(2, -0.04), (5, -0.045), (8, -0.03)]):
        close_paper(eng, f"A{i}", DAY0 + h * 3600, pnl)
    assert "Closed that day: 3 trade(s), 0 won, net -0.1150 SOL" in eng.daily_report(DAY)
    eng.persist_state()
    eng.store.close()

    eng2 = paper_engine(SimClock(start=DAY0 + 10 * 3600), db)    # restarted at 10:00
    eng2.restore_state()
    close_paper(eng2, "B", DAY0 + 15 * 3600, 0.02)
    report = eng2.daily_report(DAY)
    [line] = [x for x in report.splitlines() if x.startswith("Closed that day")]
    assert line == "Closed that day: 4 trade(s), 1 won, net -0.0950 SOL", line


async def test_daily_email_since_the_start_does_not_count_a_paper_topup_as_recovered_money():
    """CONFIRMED BUG (engine.py:2634 with engine.py:2440 / cli.py cmd_paper_topup). "Equity: X SOL, +Y% since the start"
    divides by start_equity, and a paper top-up only sets start_equity to the topped-up cash (here: the same 1.0 SOL as
    the start). Example: start 1.0 SOL, trades lose 0.6 SOL (cash 0.4), `memebot paper-topup` back to 1.0: the email
    says "Equity: 1.0000 SOL, +0.0% since the start (1.0000 SOL)". The bot lost 60% of its bankroll; the 0.6 SOL
    added by hand reads as money it made back. Every later day's "% since the start" carries the same error, on the
    line a beginner reads as the paper result. Fix: keep the total topped up (the paper_topup events, or a kv sum) and
    report (equity + banked - start - top-ups), with the top-up named on the line.
    Oct 14: the % is on the money put in (1.6 SOL: the start and the top-up), not on the first start alone: -0.6 SOL
    is -37.5%, and the line after it gives the result since the top-up (0)."""
    clock = SimClock(start=DAY0 + 3600)
    eng = paper_engine(clock)
    await eng.record_equity_once()
    assert eng.start_equity == 1.0
    eng.portfolio.cash_sol = 0.4                     # the trades lost 0.6 SOL
    eng.store.kv_set(PAPER_TOPUP_KEY, {"to": 1.0, "at": clock.now()})
    clock.advance(60)
    await eng.record_equity_once()
    assert eng.portfolio.cash_sol == 1.0
    report = eng.daily_report(DAY)
    assert since_start_pct(report) == pytest.approx(-37.5, abs=0.05)
    assert "-0.6000 SOL on the 1.6000 SOL put in: 1.0000 at the start + 0.6000 of paper top-ups" in report
    [line] = [x for x in report.splitlines() if x.startswith("Since the last paper top-up")]
    assert "to 1.0000 SOL): +0.0000 SOL (+0.0%)" in line


async def test_daily_email_since_the_start_counts_profit_banked_in_the_vault():
    """CONFIRMED BUG (engine.py:2629-2637, daily_report). "% since the start" compares the trading account with the
    start, but the profit vault (on by default, 50% of every win) moves banked SOL out of it. Example: start 1.0 SOL,
    a +1.0 SOL win, 0.5 SOL banked as USDC: the email says "Equity: 1.4999 SOL, +50.0% since the start" with the vault
    on the next line; the bot made +100%. On the home PC (Oct 9) it read -68% (0.254 SOL) while 0.55 SOL sat in the
    vault and the whole was about even. A wrong sign of the result in the daily email. Fix: add the banked SOL
    (vault.state.swept_sol) back, or print the total (trading + vault) next to the trading equity."""
    clock = SimClock(start=DAY0 + 3600)
    eng = paper_engine(clock)
    await eng.record_equity_once()
    eng.portfolio.cash_sol = 2.0                     # a +1.0 SOL win
    eng.vault.state.pending_sol = 0.5                # 50% of it queued for the vault
    await eng._maybe_sweep(clock.now())
    assert eng.vault.state.swept_sol == pytest.approx(0.5)
    assert since_start_pct(eng.daily_report(DAY)) == pytest.approx(100.0, abs=0.5)


def test_report_max_drawdown_is_not_profit_moved_to_the_vault(tmp_path, capsys):
    """CONFIRMED BUG (cli.py:1261, cmd_report -> build_report). `memebot report`'s "Max drawdown" is computed on the
    journal's equity curve, which is the trading account only: a profit sweep to the vault reads as a loss. Example:
    1.0 SOL, a +1.0 SOL win (2.0), 0.5 SOL banked (1.5): "Max drawdown: 25.0%", though not a lamport was lost (0%).
    The drawdown is the report's risk number, read against risk.max_drawdown_pct (25%: the kill switch's level, which
    itself correctly treats a sweep as a withdrawal, RiskManager.on_withdrawal). Fix: add the cumulative vault_sweeps
    back into the curve (and take paper top-ups out) before max_drawdown."""
    from memebot.cli import cmd_report

    db = tmp_path / "j.db"
    store = Store(str(db))
    t0 = NOW - 3 * 86400
    for k, eq in enumerate((1.0, 1.0, 2.0, 2.0, 1.5, 1.5)):
        store.equity(t0 + k * 60, eq, eq, 0, "normal")
    store.conn.execute("INSERT INTO vault_sweeps(ts, sol_amount, usd_amount, signature, simulated) VALUES (?,?,?,?,?)",
                       (t0 + 4 * 60 - 1, 0.5, 58.5, "paper-x", 1))
    store.conn.commit()
    store.kv_set("vault_state", {"pending_sol": 0.0, "stable_usd": 58.5, "swept_sol": 0.5, "sweeps": 1})
    p = Position(mint="W", symbol="W", strategy="boost", stage=Stage.MIGRATED, entry_price_usd=1.0, entry_sol=0.5,
                 tokens=1000.0, opened_at=t0 + 30, remaining_tokens=0.0, realized_sol=1.5)
    p.closed_at, p.exit_reason, p.status = t0 + 100, "sell into BOOST buyback (300s after graduation)", \
        PositionStatus.CLOSED
    store.upsert_position(p)
    store.close()
    cmd_report(argparse.Namespace(config="does-not-exist.yaml", db=str(db), since=None))
    out = capsys.readouterr().out
    assert "Total PnL: +1.0000 SOL" in out
    m = re.search(r"Max drawdown: (\d+\.\d)%", out)
    assert m and float(m.group(1)) == pytest.approx(0.0), m.group(0) if m else out


def test_report_equity_curve_takes_paper_topups_out(tmp_path):
    """FIXED with the vault case: a paper top-up (`memebot paper-topup`, logged as a paper_topup event) isn't a
    gain. Oct 14: the curve counts it from the start (1.0 -> 0.4, topped up by 0.6 to 1.0, then 0.9 reads 1.6, 1.0,
    1.0, 0.9: it ends at the money there now), and the report's drawdown is taken on the growth with the top-up
    taken out of its step: the 60% loss, then 10% more of what was there."""
    from memebot.backtest.report import max_drawdown
    from memebot.cli import equity_curve, growth_index

    store = Store(str(tmp_path / "j.db"))
    t0 = NOW - 86400
    for k, eq in enumerate((1.0, 0.4, 1.0, 0.9)):
        store.equity(t0 + k * 60, eq, eq, 0, "normal")
    store.event("paper_topup", "paper cash 0.4000 -> 1.0000 SOL (+0.6000); trades, the shadow book and the vault "
                               "are unchanged", ts=t0 + 2 * 60 - 1)
    rows = store.query("SELECT ts, equity_sol FROM equity ORDER BY ts")
    assert equity_curve(store, rows) == pytest.approx([1.6, 1.0, 1.0, 0.9])
    assert growth_index(store, rows) == pytest.approx([1.0, 0.4, 0.4, 0.36])
    assert max_drawdown(growth_index(store, rows)) == pytest.approx(64.0)
