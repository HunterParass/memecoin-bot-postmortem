"""The outside review's go/no-go for real money (Oct 15, research/REVIEW_OCT15.md): a betting score on whole days.

The real-money gate asks "is the average above zero by one standard error?" and asks it on every scan, so luck gets
many tries. This scores the shadow book day by day instead (each UTC entry day's buys are one cohort; S_d is the day's
net result in stakes), as a mixture of bets M = mean over k of prod(1 + 2^-k S_d) over EVERY settled day since the
test began (not a rolling window: dropping old days could raise the score without new evidence; outside review of the
pre-registrations, Oct 16, finding 1).

THE NULL, precisely (the same review, finding 10): for every day d, E[S_d | S_1, ..., S_{d-1}] <= 0, i.e. given all
the earlier days, the day's capped net result has a mean at or below zero. Under it each factor's mean is at most 1, so
M is a nonnegative supermartingale and P(M ever reaches 1/alpha) <= alpha however often it's read (Ville's inequality):
a GO is never a lucky look. It is a test against "no edge on any stretch"; an edge that came and went can pass it,
which is why GO also needs the last 28 days' mean a buy at least half the test's (RECENT_SHARE; Oct 26, the tail
study, replacing "the last 14 days positive"). alpha_j = 0.05 / (j (j + 1)) spends the 5% across every test the bot
ever runs, counted in a file next to the journal that a fresh journal doesn't reset (finding 6).

THE BOUND it needs: every factor must stay above 0, so a day may lose at most STAKE_CAP stakes. Each buy is admitted
only while the day's settled result, less the worst case of every open buy and the new one, stays above -STAKE_CAP.
The worst case of one buy (`reserve`) comes from the book's own costs: all of the stake plus the fixed fees of a buy
and two sales (the result formula can't go below that). A settled result below it would break the bound: it's counted
and blocks a GO. With the largest bet 2^-4 a day's factor stays at or above 1 - 8/16 = 1/2.

WHICH BUYS (finding 3): every trigger today's rule buys (not a small-buy climb or skipped hour, not one the entry
replay found it never bought), whatever the paper bot decided. A buy whose result isn't known SETTLE_S after its day
ends, or that closed later than that, counts as a total loss (-reserve). Unknown outcomes can't make the edge.
Oct 21 (Ideas #336; the fifth outside review's Part B): only the coins today's rule buys with a free account
(boost.bot_would_buy: the decision's class is "bought" or "account"). The replay also "buys" coins no bot can: fast
graduates inside the 15 s look and brief spikes the bot never sees at 85% (B.1, research/entry_bias_study.py); on the
Oct 2-14 data those averaged -6.2% a buy against +8.1% for the others. Paper's own state (slots, size, the switch,
pauses, halts, a simulated order failure) still doesn't matter. The fifth review's Part A: the classes come from
explicit lists (boost.decision_class), so a coin the rule refuses after the look (creator fee, an unsafe mint...), one
without a decision or with a watch a restart cut short, and any decision nobody listed, don't count. Left out until a
scorer anchored at the bot's own decision exists (research/EDGE_TEST.md): the paper bot's buys the replay never made,
which have no replay result. The results are still the replay's (its entry, not paper's fills).

THE LEDGER: the bot writes each day into the journal LEDGER_AT_S after it ends (the 6 h settle plus an hour for the
replays), once; a written day never changes, even if a replay later rescores its trades. The report reads the ledger
and computes the days the bot hasn't written yet the same way (marked so). A test is tied to the settings that change
what a trade makes (policy_fingerprint): a change, or TEST_DAYS, starts the next test at the next UTC midnight; the
report checks today's settings against the test's and stops scoring a test whose settings changed.

Shown in `memebot report` next to the current gate, which still decides; the day-resampled lines are diagnostics, and
so is the review's concentration check (operator_lines: the result without each of the five biggest launch operators).
"""

from __future__ import annotations

import hashlib
import json
import random
import statistics
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path

STAKE_CAP = 8.0             # the most a day's buys may lose, in stakes (each open trade counted at its worst case)
DEFAULT_RESERVE = 1.05      # one buy's worst case when the book has no cost model (a reader without one)
BET_KS = tuple(range(4, 11))   # bets 1/16 .. 1/1024 of the score per stake of a day's result
ALPHA = 0.05
MIN_DAYS, MIN_FILLS = 14, 1000
SETTLE_S = 6 * 3600.0       # a day's buys are all settled 6 h after it ends (the longest hold)
LEDGER_AT_S = SETTLE_S + 3600.0   # ...and written into the ledger an hour after that (the replays catch up)
START_GRACE_S = 3600.0      # after a start the bot waits this long before writing (the replays of the gap catch up)
# a day waits for its trades' final scores (third review, Oct 20: a day was written while some trades were still to be
# scored again) for at most this long after it ends; a trade whose hybrid is still scored on 1-minute candles then
# counts its fixed sale (final_result)
SCORING_WAIT_S = 48 * 3600.0
SETTLE_LOOKBACK_S = 2 * 86400.0   # settle reads the triggers from this long before its first day due (_trades_from)
# what a trade counts, in the fingerprint (2: final_result; 3-4, Oct 21: bot_would_buy; 5, the sixth review: the lower
# of a candle-scored hybrid and its fixed sale, the calendar's last 14 days; 6, the seventh review: only a recorded
# "pass" of the rule's checks, and the last 14 days all settled; 7, Oct 26, the tail study: the last 28 days, 20 with
# buys, their mean a buy at least half the test's; 8, the thirteenth review: and the last 14 days' mean a buy above 0)
CERT_RESULT_VERSION = 8
TEST_DAYS = 90              # a test retires after this many days; a new one spends the next share of alpha
RESAMPLES = 10_000
KV_KEY = "certify_test"
LEDGER_KEY = "certify_ledger"
LIFETIME_FILE = "certify_tests.json"   # every test ever started, next to the journal: a fresh journal keeps counting
# GO needs the last 28 calendar days settled, 20 of them with buys, and their mean a buy at least RECENT_SHARE of the
# test's own (Oct 26, research/TAILS_OCT26.md: with jackpot-driven results "the last 14 days positive" passed a
# zero-edge fortnight ~56% of the time, so an edge that vanished kept its GO on ~40% of reads weeks later, and failed
# a real +3-4% fortnight 15-20% of the time; this keeps a real edge's GO about as often and catches a vanished one
# ~4x better). And the last LATEST_DAYS' mean a buy above 0 (the thirteenth review, Oct 26: while a test is 28 days old
# or younger the window is the whole test, so the share rule says nothing, and for two weeks after an edge vanishes
# the 28 days are mostly the strong stretch: a strong month then a fortnight of losses read GO; both together cost a
# real +3% edge nothing at day 90 on the tail study's generator)
RECENT_DAYS, RECENT_MIN_ACTIVE, RECENT_SHARE = 28, 20, 0.5
LATEST_DAYS = 14
# Nov 26, the owner's yes (research/NOV30_READINESS.md; research/EXPOSURE_LOG.md, Amendments): the days test 3 wrote
# while the shadow book scored nothing (Nov 21-26: swap-api gone, GeckoTerminal refusing, the chain rescue not firing)
# are read as void: no buys, no result (a factor of 1 in the score; settled days without buys in the windows). The
# stored ledger stays as written; a void day keeps its broken-bound count (a bug signal, not a result). Chosen from
# mechanism counts only, before any of these days was read. Then the extension, if the outage runs on: from
# `extend_from`, each written day in a row whose buys went out still unscored (its row's unresolved count above 0) is
# void too; the first day written with none ends it for good, and in any case no day after `extend_until` is voided
# (a straggler or two is ordinary, and must not keep the test from accruing days: past it, the owner decides again).
# Matched on the test's number, start and settings, so no other test or journal is touched. Not in the fingerprint,
# on purpose: a new CERT_RESULT_VERSION would start test 4.
# Nov 30: test 3 started Oct 31, not Nov 2 (the bot found coins on-chain from Oct 30; the home PC's doctor counts,
# 20 days written on Nov 21 to 30 on Nov 30, fit only an Oct 31 start), so the Nov 2 key never matched and nothing
# was voided. The start is corrected; the days, the extension and the settings are the owner's yes as given.
VOIDS: tuple[dict, ...] = (
    {"j": 3, "start": "2026-10-31", "policy": "5875f66c", "why": "scoring outage",
     "days": tuple(f"2026-11-{d}" for d in range(21, 27)), "extend_from": "2026-11-27", "extend_until": "2026-12-03"},
)


@dataclass
class Cohort:
    day: str
    n: int          # buys admitted
    s: float        # their net result, in stakes
    capped: int     # buys the day's loss budget turned away
    unresolved: int
    violations: int = 0   # settled results below the reserve: the bound broke (blocks a GO)


def alpha(j: int) -> float:
    return ALPHA / (j * (j + 1))


def policy_fingerprint(cfg, fill_model: int) -> str:
    """The settings that change what a trade makes (which triggers, entries, exits, sizes, costs). A change starts a
    new test. Oct 16 (finding 6): the execution settings the cost model reads, and the trigger and wait settings.
    A short check that the settings are the test's, not a freeze of the whole contract: a scorer's freeze needs the
    code and every value (research/EDGE_TEST.md, the freeze list)."""
    b, ex, r, e = cfg.strategies.boost, cfg.exits_for("boost"), cfg.risk, cfg.execution
    keys = {
        "boost": {k: getattr(b, k) for k in ("entry_frac", "max_frac", "buy_frac", "max_buy_frac", "buy_wait_minutes",
                                             "buy_confirm_s", "buy_check_s", "max_below_peak_pct", "max_age_hours",
                                             "min_climb_avg_buy_sol", "skip_mayhem", "skip_hours_utc",
                                             "max_creator_fee_bps", "buy_slippage_bps", "sell_slippage_bps",
                                             "priority_fee_sol", "shadow_size_sol")},
        # every exit setting BOOST's trades run under (eighth review: sell_when_boost_done, exit_after_graduation_s
        # and max_hold_hours change what a trade makes, and weren't in it)
        "exits": {k: v for k, v in ex.model_dump().items()   # the vault-keyed sale only when on (Nov 9, #393)
                  if ex.boost_vault_sale_sol > 0 or k not in ("boost_vault_sale_sol", "boost_vault_from_s")},
        "risk": {k: getattr(r, k) for k in ("risk_per_trade_pct", "min_position_sol", "max_position_sol")},
        "costs": {k: getattr(e, k) for k in ("priority_fee_sol", "jito_tip_sol", "jupiter_tx_cost_sol",
                                             "close_empty_accounts", "aggregator_fee_bps")},
        "router": e.router, "fill_model": fill_model,
    }
    if b.slow_market_max_grads:   # Oct 19 (#157): only when on, so the fingerprint of a bot that never uses it stays put
        keys["boost"]["slow_market_max_grads"] = b.slow_market_max_grads
    if b.scan_source != "board":   # Oct 26: finding coins on-chain (data/curve_feed.py), likewise only when on
        keys["boost"]["scan_source"] = b.scan_source
    # how results are scored (third review, Oct 20): a scoring change starts a new test, as a settings change does
    from .boost import DECISION_CLASSES_VERSION, HYBRID_1S_VERSION, POLICY_SCORING_VERSION
    keys["scoring"] = {"policy": POLICY_SCORING_VERSION, "seconds": HYBRID_1S_VERSION, "cert": CERT_RESULT_VERSION,
                       "decisions": DECISION_CLASSES_VERSION}
    return hashlib.sha256(json.dumps(keys, sort_keys=True, default=str).encode()).hexdigest()[:8]


def next_midnight(ts: float) -> float:
    return ts - ts % 86400 + 86400


def day_name(ts: float) -> str:
    return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%d")


def day_start(name: str) -> float:
    return datetime.strptime(name, "%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp()


def end_of(test: dict) -> float:
    return test["start"] + TEST_DAYS * 86400


def _lifetime_path(store) -> Path | None:
    p = getattr(store, "path", None)
    if not p or p == ":memory:":
        return None
    return Path(p).resolve().parent / LIFETIME_FILE


class HistoryError(Exception):
    """The lifetime record of tests can't be trusted: no test starts or renews until it is repaired (sixth outside
    review, finding 4: a damaged or lost record let the test number, and with it alpha's share, start over)."""


def _parse_lifetime(text: str) -> list[dict]:
    data = json.loads(text)
    tests = data.get("tests") if isinstance(data, dict) else None
    if not isinstance(tests, list):
        raise ValueError("no list of tests")
    for x in tests:
        if not (isinstance(x, dict) and isinstance(x.get("j"), int) and x["j"] >= 1
                and isinstance(x.get("start"), (int, float)) and isinstance(x.get("policy"), str)):
            raise ValueError(f"a test entry isn't one: {str(x)[:80]}")
    return tests


def _old_journal_tests(store) -> list[int]:
    """The test numbers the journals beside this one held (`memebot new-journal` keeps the old journal next to the
    new one): what a lost lifetime record is rebuilt from. Raises HistoryError for one it can't read."""
    import sqlite3

    me = Path(store.path).resolve()
    out = []
    for f in sorted(me.parent.glob(f"{me.stem}*{me.suffix}")):
        if f == me:
            continue
        try:
            con = sqlite3.connect(f"file:{f}?mode=ro", uri=True)
            try:
                row = con.execute("SELECT value FROM kv WHERE key = ?", (KV_KEY,)).fetchone()
            finally:
                con.close()
        except sqlite3.Error as exc:
            raise HistoryError(f"the lifetime record {LIFETIME_FILE} is missing and the old journal {f.name} can't be "
                               f"read ({exc}): restore {LIFETIME_FILE} (or its .bak) before a test can start") from exc
        if row:
            try:
                j = json.loads(row[0]).get("j")
                if not isinstance(j, int) or j < 1:
                    raise ValueError(f"test number {j!r}")
            except (ValueError, TypeError, AttributeError) as exc:   # seventh review: not an ordinary exception
                raise HistoryError(f"the old journal {f.name} holds a test record it can't read ({exc}): repair it "
                                   f"or restore {LIFETIME_FILE} before a test can start") from exc
            out.append(j)
    return out


def lifetime(store, strict: bool = False) -> list[dict]:
    """Every test this bot started, from the file next to the journal (or its .bak). `strict` (the bot, before it
    starts or renews a test): a damaged record raises HistoryError, and so does a missing one beside a fresh journal
    when old journals sit next to it that can't be read; a missing one is otherwise rebuilt from those journals' own
    test numbers. Not strict (the report): [] for anything it can't read."""
    p = _lifetime_path(store)
    if p is None:
        return []
    bak = p.with_suffix(".bak")
    for f in (p, bak):
        if not f.exists():
            continue
        try:
            return _parse_lifetime(f.read_text())
        except (OSError, ValueError, AttributeError) as exc:
            if not strict:
                return []
            if f == p and bak.exists():
                continue                      # the backup may still be good
            raise HistoryError(f"the lifetime record {f.name} is damaged ({exc}): no test starts until it is repaired "
                               f"(its .bak, or a backup)") from exc
    if not strict:
        return []
    return [{"j": j, "start": 0.0, "policy": "?", "rebuilt": True} for j in _old_journal_tests(store) if j >= 1]


def _record(store, past: list[dict], t: dict) -> None:
    p = _lifetime_path(store)
    if p is None or any(x.get("j") == t["j"] and x.get("start") == t["start"] for x in past):
        return
    _write_lifetime(p, past + [dict(t, journal=Path(store.path).name)])


def _write_lifetime(p: Path, tests: list[dict]) -> None:
    text = json.dumps({"tests": tests}, indent=1)
    for f in (p, p.with_suffix(".bak")):     # the backup is written the same way: a damaged file leaves the other
        tmp = f.with_suffix(f.suffix + ".tmp")
        tmp.write_text(text)
        tmp.replace(f)


def first_go_day(days: list[Cohort], test: dict) -> str | None:
    """The first day of the written ledger at which the test said GO (each prefix as of its own last day), or None.
    From the ledger itself, so a crash between writes can't lose or move it (ninth review)."""
    for i in range(len(days)):
        if go_check(days[:i + 1], test, day_start(days[i].day) + 86400 + SETTLE_S)[0]:
            return days[i].day
    return None


def recent_window(days: list[Cohort], test: dict, at: float, n: int = RECENT_DAYS) -> tuple[list[Cohort], bool]:
    """The last `n` calendar days before `at` that are due (ended SETTLE_S ago) and in the test, and whether
    every one of them is settled (seventh review, finding 4: days still waiting for their scores, maybe the losses,
    mustn't drop out of the window). Never past the test's last day (the Oct 26 audit: from 30 h after it, the window
    wanted days no test computes, and an ended test's GO read as withdrawn)."""
    last = min(day_start(day_name(at - SETTLE_S)) - 86400, end_of(test) - 86400)
    want = [day_name(last - i * 86400) for i in range(n) if last - i * 86400 >= test["start"]]
    have = {c.day: c for c in days}
    return [have[d] for d in want if d in have], all(d in have for d in want)


def go_check(days: list[Cohort], test: dict, at: float) -> tuple[bool, dict]:
    """GO by this test's own conditions at `at`, with what each was: the score past 1/alpha_j, MIN_DAYS active days,
    MIN_FILLS buys, the last RECENT_DAYS calendar days settled with RECENT_MIN_ACTIVE of them active and their mean a
    buy positive and at least RECENT_SHARE of the test's, the last LATEST_DAYS' mean a buy positive too, no broken
    bound. One function for the report and the archive."""
    m, need = score(days), 1 / alpha(test["j"])
    recent, complete = recent_window(days, test, at)
    latest, _ = recent_window(days, test, at, LATEST_DAYS)   # inside the 28: settled when they are
    d = {"score": round(m, 4), "needed": round(need, 1), "active": sum(1 for c in days if c.n),
         "buys": sum(c.n for c in days), "recent": round(sum(c.s for c in recent), 3),
         "recent_active": sum(1 for c in recent if c.n), "recent_complete": complete,
         # means a buy, in stakes: the window's against the whole test's (RECENT_SHARE)
         "recent_mean": sum(c.s for c in recent) / max(1, sum(c.n for c in recent)),
         "test_mean": sum(c.s for c in days) / max(1, sum(c.n for c in days)),
         "latest_mean": sum(c.s for c in latest) / max(1, sum(c.n for c in latest)),
         # a buy past its reserve, or a day past the budget however it got there (eighth review: the score's floor
         # stays out of reach only while every day keeps its STAKE_CAP)
         "violations": sum(c.violations for c in days) + sum(1 for c in days if c.s < -STAKE_CAP - 1e-9)}
    go = (m >= need and d["active"] >= MIN_DAYS and d["buys"] >= MIN_FILLS and complete and d["recent_mean"] > 0
          and d["recent_mean"] >= RECENT_SHARE * d["test_mean"] and d["recent_active"] >= RECENT_MIN_ACTIVE
          and d["latest_mean"] > 0 and not d["violations"])
    return go, d


def _finished(store, t: dict, now: float) -> bool:
    """A test past its TEST_DAYS whose days are all in its ledger, or that has waited as long as a day can be held."""
    return (_next_day(t, ledger(store, t)) >= end_of(t)
            or now >= end_of(t) + LEDGER_AT_S + SCORING_WAIT_S + 3600)


def _archive(store, t: dict, past: list[dict]) -> None:
    """A test being replaced: its ledger kept under its own key, its final verdict added to its lifetime entry (seventh
    review: the whole GO check at its end, the first day it said GO, and whether its ledger is complete: an
    incomplete one is marked invalid, never read as a full test)."""
    days = ledger(store, t)
    if days:
        store.kv_set(f"{LEDGER_KEY}_{t['j']}", store.kv_get(LEDGER_KEY))
    p = _lifetime_path(store)
    if p is None:
        return
    go, d = go_check(days, t, end_of(t) + SETTLE_S)   # as of its last day
    broken = ledger_problem(store, t)
    # every day of the test that isn't in its ledger, wherever it falls (eighth review: named, not dropped silently;
    # ninth: a gap inside the ledger was missed when only the last day was read). A test stopped by a settings change
    # keeps only the days written under its own settings; the rest are its unresolved obligations, disclosed here
    have = {c.day for c in days}
    missing = [day_name(t["start"] + i * 86400) for i in range(TEST_DAYS)
               if day_name(t["start"] + i * 86400) not in have]
    complete = not missing and broken is None
    final = {"days": len(days), **d, "go_at_end": go and complete,
             # derived from the ledger as written (ninth review: a crash between the day's write and this one lost it)
             "first_go": None if broken else first_go_day(days, t),
             "complete": complete, "invalid": not complete, "ledger_problem": broken,
             "unsettled_from": missing[0] if missing else None, "unsettled_days": len(missing)}
    tests = [dict(x, final=final) if x.get("j") == t["j"] and x.get("start") == t["start"] else x for x in past]
    _write_lifetime(p, tests)


def identity_problem(t: dict, past: list[dict], renewing: bool = False) -> str | None:
    """Whether the journal's running test is the lifetime record's own (ninth review: a journal restored from
    elsewhere could carry on a test the record had already closed, or one older than its latest). A test the record
    closed is fine only while it is being renewed (a renewal a crash cut short)."""
    if not t or not past:
        return None
    same = [x for x in past if x.get("j") == t.get("j")]
    if any((x.get("start"), x.get("policy")) != (t.get("start"), t.get("policy")) for x in same):
        return (f"the journal's test {t.get('j')} isn't the lifetime record's test {t.get('j')} (another start or "
                f"settings): repair the record or the journal before a test can continue")
    top = max(int(x.get("j", 0)) for x in past)
    if top > int(t.get("j", 0)) and not renewing:   # renewed, it gets a number past every one spent: no reuse
        return (f"the journal is running test {t.get('j')} but the lifetime record has reached test {top}: a stale "
                f"journal mustn't carry on a spent test")
    if any(x.get("final") for x in same) and not renewing:
        return f"test {t.get('j')} was closed in the lifetime record, but the journal is still running it"
    return None


def ensure_test(store, fingerprint: str, now: float) -> dict:
    """The running test, started or renewed by the bot: a new one (the next share of alpha) when the settings change
    or the old one has run TEST_DAYS. A settings change starts the next one at the next UTC midnight, so its first day
    is whole. The test number counts on from the highest in the journal or in the lifetime file (HistoryError when that
    record is damaged, or lost and can't be rebuilt: sixth outside review, finding 4).
    Sixth review, finding 7: a test that has run its TEST_DAYS stays until its last days are in its ledger (they settle
    LEDGER_AT_S after they end, up to SCORING_WAIT_S more), so renewing never drops them; then its ledger is kept under
    its own key, its final state goes into the lifetime record, and the next test starts at its end (a date fixed when
    it started, so the tests run back to back and nothing about the start is chosen later)."""
    t = store.kv_get(KV_KEY) or {}
    past = lifetime(store, strict=True)
    ended = bool(t) and now >= end_of(t)
    problem = identity_problem(t, past, renewing=ended or t.get("policy") != fingerprint)
    if problem:
        raise HistoryError(problem)
    if (t and t.get("policy") != fingerprint and now < t["start"] and not ledger(store, t)
            and all(int(x.get("j", 0)) <= int(t["j"]) for x in past)):   # and no later number was handed out
        # a test whose first day hasn't begun observed nothing, so its share of alpha isn't spent: the new settings
        # take its number (Oct 22 smoke run: a setting changed on update day burned test 1 and tripled the bar)
        new = {"j": t["j"], "start": next_midnight(now), "policy": fingerprint,
               "replaced_before_start": list(t.get("replaced_before_start") or []) + [t["policy"]]}
        store.kv_set(KV_KEY, new)
        p = _lifetime_path(store)
        if p is not None:
            entry = dict(new, journal=Path(store.path).name)
            _write_lifetime(p, [entry if x.get("j") == t["j"] and x.get("start") == t["start"] else x for x in past]
                            + ([] if any(x.get("j") == t["j"] for x in past) else [entry]))
        return new
    if ended and t.get("policy") == fingerprint and not _finished(store, t, now):
        _record(store, past, t)
        return t
    if not t or t.get("policy") != fingerprint or ended:
        # the old journals beside this one count too, every time (seventh review: a stale but readable backup beside
        # a fresh journal could hand out a number already spent)
        olds = _old_journal_tests(store) if _lifetime_path(store) is not None else []
        j = max([int(t.get("j", 0))] + [int(x.get("j", 0)) for x in past] + olds) + 1
        start = end_of(t) if ended and t.get("policy") == fingerprint else next_midnight(now)
        if t:
            _record(store, past, t)
            past = lifetime(store, strict=True)
            if not any(x.get("j") == t["j"] and x.get("final") for x in past):   # a renewal a crash cut short
                _archive(store, t, past)                                       # isn't archived twice
                past = lifetime(store, strict=True)
        t = {"j": j, "start": start, "policy": fingerprint}
        store.kv_set(KV_KEY, t)
    _record(store, past, t)
    return t


def scoring_pending(book, t) -> bool:
    """A closed trade whose result can still change: not yet scored under the bot's current exits and scoring version,
    or a 1-minute candle score the 1-second rescoring hasn't settled (ShadowBook.hybrid_seconds_once)."""
    if not t.closed or t.exit_ts is None:
        return False
    key = getattr(book, "policy_key", "")
    if not key:
        return False
    if t.policy_key != key:
        return True
    from .boost import HYBRID_1S_VERSION
    return (t.policy_src == "candles" and t.graduated_at is not None and t.tick_ret_pct is None and bool(t.entry_price)
            and getattr(book, "record_api", None) is not None
            and t.features.get(f"hybrid_1s_tries_v{HYBRID_1S_VERSION}", 0) < 3)


def final_result(book, t) -> float:
    """What a closed trade counts in the certification (fourth review, Oct 20): the book's result under the bot's
    exits, except a hybrid scored on 1-minute candles, whose g+30 call read the minute's close (~30 s ahead). That one
    counted its fixed sale until the sixth review (finding 2, Oct 21) showed the fixed sale can flatter too (a coin
    under 1.1x at g+30, which the hybrid sells at a loss, can recover by g+300): it now counts the lower of the two.
    The ledger and the report's score both use this. Still not the bot's own sale: the 300 s sale is scored at g+300,
    not on the buyback agent's next buy in 294-306 s (measured +1.06 points a graduate for the agent's timing, L3, so
    it should understate on average; that is a measurement, not a bound). The lower of the two isn't a bound on the
    real hybrid's execution either (seventh review): both estimates can be optimistic about the same trade."""
    if t.policy_src == "candles":
        fixed = t.tick_ret_pct if t.tick_ret_pct is not None else t.ret_pct
        return min(fixed, book.result(t))
    return book.result(t)


def _until_scored(book, trades, new: list, now: float) -> list:
    """`new` days up to the first one still waiting for a trade's final score (at most SCORING_WAIT_S after it ends)."""
    waiting = {day_name(t.entry_ts or t.ts) for t in trades if scoring_pending(book, t)}
    for i, c in enumerate(new):
        if c.day in waiting and now < day_start(c.day) + 86400 + SCORING_WAIT_S:
            return new[:i]
    return new


def reserve(book) -> float:
    """One buy's worst case in stakes: the whole stake plus the book's fixed fees (a buy, a sale, the account's close)
    and one more sale's (split exits). From the book's own cost model, so a costlier setting reserves more."""
    c = getattr(book, "costs", None)
    if c is None:
        return DEFAULT_RESERVE
    return 1 + (c.fixed_pct + c.extra_sell_pct) / 100


def eligible(book, trades) -> list:
    """The rule's buys the bot would make with a free account (Oct 21), whatever paper's own state then decided and
    whether or not the outcome is known (finding 3)."""
    from .boost import bot_would_buy

    return [t for t in trades if not book.rule_skips(t) and not t.no_entry and bot_would_buy(t, strict=True)]


def cohorts(trades, result, now: float, since: float, until: float | None = None, cap: float = STAKE_CAP,
            res: float = DEFAULT_RESERVE, due_s: float = SETTLE_S) -> list[Cohort]:
    """Each UTC day from `since` to `until` (exclusive) that ended at least `due_s` ago, days without buys included:
    its buys in entry order, each admitted only while the day's settled result so far, less every open buy and the
    new one at `res` each, stays above -cap. A buy without a result SETTLE_S after its day ends counts as -res."""
    by_day: dict[str, list] = {}
    for t in trades:
        start = t.entry_ts or t.ts
        if start >= since and (until is None or start < until):
            by_day.setdefault(day_name(start), []).append(t)
    out = []
    d0 = since - since % 86400
    while (until is None or d0 < until) and now >= d0 + 86400 + due_s:
        day, end = day_name(d0), d0 + 86400
        d0 += 86400
        admitted: list[tuple[float, float]] = []   # (exit time, result in stakes)
        capped = unresolved = bad = 0
        for t in sorted(by_day.get(day, []), key=lambda t: t.entry_ts or t.ts):
            at = t.entry_ts or t.ts
            settled = sum(r for x, r in admitted if x <= at)
            still_open = sum(1 for x, _ in admitted if x > at)
            if settled - (still_open + 1) * res < -cap:
                capped += 1
                continue
            if t.closed and t.exit_ts is not None and t.exit_ts <= end + SETTLE_S:
                r = result(t) / 100
                bad += r < -res - 1e-9
                admitted.append((t.exit_ts, r))
            else:
                unresolved += 1
                admitted.append((end + SETTLE_S, -res))
        out.append(Cohort(day, len(admitted), sum(r for _, r in admitted), capped, unresolved, bad))
    return out


def ledger_problem(store, test: dict) -> str | None:
    """What's wrong with this test's ledger, or None (eighth review: completeness was inferred from the last day
    written): the days must be unique, in order and back to back from the test's start, with nothing past its
    end."""
    led = store.kv_get(LEDGER_KEY) or {}
    if led and (led.get("j"), led.get("start")) == (test["j"], test["start"]) and led.get("policy") != test["policy"]:
        return (f"the ledger of test {test['j']} was written under other settings ({led.get('policy')}, the test's "
                f"are {test['policy']})")
    if led and led.get("j") is not None and (led["j"] > test["j"] or (led["j"] == test["j"]
                                                                       and led.get("start") != test["start"])):
        # ninth review: a ledger for another test read as an empty one, and the report recomputed the days instead
        return f"the journal's ledger is test {led['j']}'s, not test {test['j']}'s (a journal restored from elsewhere?)"
    days = ledger(store, test)
    want = test["start"]
    for c in days:
        if day_start(c.day) != want:
            return (f"the ledger of test {test['j']} has {c.day} where {day_name(want)} was due (a gap, a repeat or "
                    f"days out of order)")
        want += 86400
    if days and day_start(days[-1].day) >= end_of(test):
        return f"the ledger of test {test['j']} runs past the test's end"
    return None


def void_days(led: dict | None) -> list[str]:
    """The days of this written ledger (the running one or an archived copy) read as void (VOIDS), in order: the
    amendment's own days that are written, then the extension's run from its `extend_from`."""
    if not isinstance(led, dict) or not isinstance(led.get("start"), (int, float)):
        return []
    rows = [d for d in led.get("days") or [] if isinstance(d, dict)]
    out: list[str] = []
    for v in VOIDS:
        if (led.get("j"), led.get("policy"), day_name(led["start"])) != (v["j"], v["policy"], v["start"]):
            continue
        out += [d["day"] for d in rows if d.get("day") in v["days"]]
        for d in rows:
            if str(d.get("day", "")) < v["extend_from"]:
                continue
            if str(d.get("day", "")) > v["extend_until"] or not d.get("unresolved"):
                break        # the first day written with every buy scored (the outage is over), or the hard end
            out.append(d["day"])
    return out


def read_ledger(led: dict) -> list[Cohort]:
    """A written ledger's days as the certification reads them: as written, a void day (VOIDS) as one without buys."""
    void = set(void_days(led))
    return [Cohort(d["day"], 0, 0.0, 0, 0, int(d.get("violations", 0))) if d.get("day") in void else Cohort(**d)
            for d in led.get("days", [])]


def _written(store, test: dict) -> dict | None:
    led = store.kv_get(LEDGER_KEY) or {}
    return led if led.get("j") == test["j"] and led.get("start") == test["start"] else None


def ledger(store, test: dict) -> list[Cohort]:
    """The days the bot has written for this test (never rewritten), void days read as days without buys."""
    led = _written(store, test)
    return read_ledger(led) if led else []


def voided(store, test: dict) -> list[str]:
    """The test's written days read as void (VOIDS): names only, for doctor and the report."""
    return void_days(_written(store, test))


def void_note(store, test: dict) -> str | None:
    """'6 days voided (scoring outage: 2026-11-21 to 2026-11-26)', or None: counts and dates only (doctor, /today)."""
    days = voided(store, test)
    if not days:
        return None
    why = next((v["why"] for v in VOIDS if v["j"] == test.get("j") and v["policy"] == test.get("policy")), "amendment")
    return (f"{len(days)} day{'s' if len(days) != 1 else ''} voided ({why}: "
            + (days[0] if len(days) == 1 else f"{min(days)} to {max(days)}") + ")")


def void_problem(store, test: dict) -> str | None:
    """Nov 29 (the owner's doctor printed no void note for test 3, which a synthetic ledger of it does): why the VOIDS
    entry for this test's number doesn't apply to the written ledger, in ids only: dates, settings hashes, test numbers
    and field names, never a score, a result, a buy count or a day's value. None when it applies or no void names this
    test's number. Doctor only: nothing here changes what is voided."""
    v = next((x for x in VOIDS if x["j"] == test.get("j")), None)
    if v is None or voided(store, test):
        return None
    theirs = f"the void's {v['start']} / {v['policy']}"
    led = store.kv_get(LEDGER_KEY)
    if not isinstance(led, dict) or not led:
        return f"void not applied: no ledger written yet ({theirs})"
    missing = [k for k in ("j", "start", "policy", "days") if k not in led]
    if missing:
        return f"void not applied: the ledger lacks its {', '.join(missing)} field{'s' if len(missing) > 1 else ''} " \
               f"({theirs})"
    start = led["start"]
    if not isinstance(start, (int, float)):
        return f"void not applied: the ledger's start is a {type(start).__name__}, not a time ({theirs})"
    when = day_name(start)
    if led["j"] != test.get("j") or start != test.get("start"):
        ts = test.get("start")   # !r: a number kept as text shows its quotes
        return (f"void not applied: the ledger is test {led['j']!r} from {when}, the running test {test.get('j')!r} "
                f"from {day_name(ts) if isinstance(ts, (int, float)) else type(ts).__name__}")
    if (when, led["policy"]) != (v["start"], v["policy"]):
        return f"void not applied: ledger start {when} / settings {led['policy']} vs {theirs}"
    days = {d.get("day") for d in led["days"] if isinstance(d, dict)} if isinstance(led["days"], list) else set()
    if not days & set(v["days"]):
        return f"void not applied yet: none of its days ({v['days'][0]} to {v['days'][-1]}) is written"
    return f"void not applied: its days are written but none reads as void ({theirs})"


def _next_day(test: dict, days: list[Cohort]) -> float:
    return day_start(days[-1].day) + 86400 if days else test["start"]


def _trades_from(book, start: float) -> list:
    """The book's trades that can count on `start`'s day or later. A trade counts on the day of its replay's buy
    (entry_ts), which comes at most HOLD_S (6 h) after its trigger: the triggers from SETTLE_LOOKBACK_S before on
    are all of them (Oct 26, round 4: the whole book was parsed on the bot's event loop at each day's settling, 1.5 s
    at 180 days)."""
    try:
        return book.all_trades(since=start - SETTLE_LOOKBACK_S)
    except TypeError:   # a book without the filter (a stand-in): all of it, as before
        return book.all_trades()


def settle(store, book, now: float, test: dict) -> int:
    """Write every day of the running test that ended LEDGER_AT_S ago and isn't in the ledger yet. Returns how many.
    Cheap when nothing is due (one journal read); reads the shadow book from the first day due only when one is."""
    days = ledger(store, test)
    nxt = _next_day(test, days)
    if nxt >= end_of(test) or now < nxt + 86400 + LEDGER_AT_S:
        return 0
    trades = eligible(book, _trades_from(book, nxt))
    new = cohorts(trades, lambda t: final_result(book, t), now, nxt, until=end_of(test), res=reserve(book),
                  due_s=LEDGER_AT_S)
    # a day is written only once its trades have their final scores (or SCORING_WAIT_S after it ended)
    new = _until_scored(book, trades, new, now)
    if new:
        # the rows as written, never the void reading of them (VOIDS: the stored ledger stays as it was written)
        rows = list((_written(store, test) or {}).get("days") or [])
        store.kv_set(LEDGER_KEY, {"j": test["j"], "start": test["start"], "policy": test["policy"],
                                  "days": rows + [asdict(c) for c in new]})
        # the first day the written ledger said GO, kept with the test (its archive reports it; seventh review).
        # Each day of a catch-up is checked in turn (eighth review: a GO that came and went inside one batch was
        # missed, and a later one was dated to the batch's last day)
        if not test.get("first_go"):   # a copy for the report; the archive derives it from the ledger itself
            first = first_go_day(ledger(store, test), test)
            if first:
                test["first_go"] = first
                if (store.kv_get(KV_KEY) or {}).get("j") == test["j"]:
                    store.kv_set(KV_KEY, test)
    return len(new)


def scored_days(book, store, test: dict, now: float, current: bool = True) -> tuple[list[Cohort], int]:
    """(every settled day of the test, how many of them came from the ledger). The days the bot hasn't written yet are
    computed here the same way, only while today's settings are still the test's (`current`), and only up to the
    first one the ledger would still wait for (fourth review, Oct 20: the report's GO counted days the ledger was
    holding back for their final scores)."""
    days, _, written = settled_days(book, store, test, now, current)
    return days, written


def settled_days(book, store, test: dict, now: float, current: bool = True) -> tuple[list[Cohort], list[Cohort], int]:
    """(scored_days' days; every settled day with each trade still waiting for its final score counted at its worst
    case, -reserve; how many came from the ledger). The second is what GO is checked on now (the Oct 26 audit: leaving
    a waiting day out kept the window incomplete for up to SCORING_WAIT_S, and with one trade a day that never gets
    its score, a GO the ledger wrote never showed). At its worst a waiting trade can't hide a loss (the eleventh
    review's point), so a GO that holds then holds whatever its score turns out to be."""
    days = ledger(store, test)
    written = len(days)
    worst = list(days)
    nxt = _next_day(test, days)
    if current and nxt < end_of(test):
        trades = eligible(book, book.all_trades())
        res = reserve(book)
        new = cohorts(trades, lambda t: final_result(book, t), now, nxt, until=end_of(test), res=res)
        days = days + _until_scored(book, trades, new, now)
        worst += cohorts(trades, lambda t: -res * 100 if scoring_pending(book, t) else final_result(book, t), now,
                         nxt, until=end_of(test), res=res)
    return days, worst, written


def score(days: list[Cohort]) -> float:
    """The mixture of bets: mean over k of prod(1 + 2^-k S_d)."""
    comps = []
    for k in BET_KS:
        m = 1.0
        for c in days:
            m *= max(0.0, 1 + 2.0 ** -k * c.s)
        comps.append(m)
    return statistics.mean(comps)


def day_bootstrap(groups: list[list[tuple[bool, float]]], n: int = RESAMPLES, seed: int = 7) -> dict | None:
    """Whole days resampled together: the graduation share p, the graduates' and the others' mean net a, b (fractions
    of the stake), the mean a trade mu and the break-even share p* = -b / (a - b), each with its 95% interval."""
    days = [g for g in groups if g]
    if len(days) < 3:
        return None
    sums = [(sum(1 for gr, _ in d if gr), sum(r for gr, r in d if gr), sum(1 for gr, _ in d if not gr),
             sum(r for gr, r in d if not gr)) for d in days]
    rng = random.Random(seed)
    draws = {"p": [], "a": [], "b": [], "mu": [], "p_star": []}
    for _ in range(n):
        ng = sa = nn = sb = 0.0
        for _ in days:
            x = sums[rng.randrange(len(sums))]
            ng, sa, nn, sb = ng + x[0], sa + x[1], nn + x[2], sb + x[3]
        if ng == 0 or nn == 0:
            continue
        a, b = sa / ng, sb / nn
        draws["p"].append(ng / (ng + nn))
        draws["a"].append(a)
        draws["b"].append(b)
        draws["mu"].append((sa + sb) / (ng + nn))
        if a > b and b < 0 < a:
            draws["p_star"].append(-b / (a - b))
    out = {}
    for k, v in draws.items():
        if len(v) >= n // 2:
            v.sort()
            out[k] = (v[int(0.025 * len(v))], v[int(0.975 * len(v)) - 1])
    return out


def lines(book, store, now: float, fingerprint: str | None = None) -> list[str]:
    """The report's lines: the running test's score and its conditions, then the day-resampled diagnostics.
    `fingerprint`: today's settings; a test registered under others is shown from its ledger only, never as a GO."""
    test = store.kv_get(KV_KEY) if store is not None else None
    out = []
    if not test:
        out.append("  real-money certification (outside review, Oct 15): starts at the bot's next restart with this "
                   "version, from the next UTC midnight")
    else:
        changed = fingerprint is not None and fingerprint != test["policy"]
        try:                       # a history it can't trust blocks GO, before anything is said (seventh review)
            lifetime(store, strict=True)
            if _lifetime_path(store) is not None:
                _old_journal_tests(store)
            history = (identity_problem(test, lifetime(store, strict=True), renewing=changed or now >= end_of(test))
                       or ledger_problem(store, test))   # and a ledger with a gap, a repeat or days out of order
        except HistoryError as exc:
            history = str(exc)
        days, worst, written = settled_days(book, store, test, now, current=not changed)
        m, need = score(days), 1 / alpha(test["j"])
        active = [c for c in days if c.n]
        fills = sum(c.n for c in days)
        # the last RECENT_DAYS calendar days, not the last active ones (sixth review, finding 7), all of them settled
        # (seventh review), and most of them with buys
        _, d = go_check(days, test, now)   # the figures shown: the written days and the ones computed here
        ok = go_check(worst, test, now)[0]   # GO: those and the waiting days, each waiting trade at its worst
        recent, recent_active = d["recent"], d["recent_active"]
        bad = d["violations"]
        since = datetime.fromtimestamp(test["start"], tz=timezone.utc).strftime("%b %d")
        ended = now >= end_of(test)
        # a GO needs the ledger as written, as of its last day (tenth review: a day only this report computed could
        # tip it before the bot wrote it), and everything settled since, the computed days included, can withdraw it
        # (eleventh review: a newer loss, a day still waiting for its scores or a broken bound left a written GO
        # standing); a day past its last write time that isn't written holds it back (ninth review)
        led = days[:written]
        go_led = bool(led) and go_check(led, test, day_start(led[-1].day) + 86400 + SETTLE_S)[0]
        overdue = sum(1 for c in days[written:] if now >= day_start(c.day) + 86400 + LEDGER_AT_S + SCORING_WAIT_S)
        go = ok and go_led and not changed and history is None and not overdue
        out.append(f"  real-money certification (outside review, Oct 15): score {m:.2f}, GO needs {need:.0f}; "
                   f"{len(active)} of {MIN_DAYS} days, {fills} of {MIN_FILLS} buys (coins the bot would buy); "
                   f"the last {RECENT_DAYS} calendar days {recent:+.1f} stakes on {recent_active} days with buys "
                   f"({RECENT_MIN_ACTIVE} needed), {d['recent_mean'] * 100:+.1f}% a buy against the test's "
                   f"{d['test_mean'] * 100:+.1f}% (half needed), the last {LATEST_DAYS} days "
                   f"{d['latest_mean'] * 100:+.1f}% a buy (above 0 needed"
                   + ("" if d["recent_complete"] else "; some not settled yet")
                   + f") [test {test['j']} since {since}, settings {test['policy']}; "
                   f"{written} of {len(days)} days written by the bot] -> "
                   + ("GO by this test (the current gate still decides)" if go
                      else "STOPPED: the test's history can't be trusted" if history else "not yet"))
        if note := void_note(store, test):
            out.append(f"    {note}: read as days without buys (the owner's amendment of Nov 26; the written ledger "
                       f"is unchanged)")
        if changed:
            out.append(f"    today's settings ({fingerprint}) aren't the test's: it stops at its written days, and "
                       f"the bot starts test {test['j'] + 1} at its next start")
        elif ended:
            out.append(f"    test {test['j']} ran its {TEST_DAYS} days (to "
                       f"{datetime.fromtimestamp(end_of(test), tz=timezone.utc):%b %d}): its last days settle, then "
                       f"the bot keeps its ledger and starts test {test['j'] + 1} from that date")
        if history:
            out.append(f"    STOPPED: {history}")
        elif overdue:
            out.append(f"    {overdue} day(s) past their write time aren't in the ledger yet: no GO until the bot "
                       f"has written them (it does at its next settling pass, once it runs)")
        elif ok and not go_led and not changed:
            out.append(f"    with the {len(days) - written} day(s) computed here it would be GO, but they're not in the "
                       f"ledger yet: GO counts written days only, so it waits for the bot to write them")
        elif go_led and not ok and not changed:
            out.append("    the ledger as written says GO, but what has settled since (its trades still waiting for "
                       "their final scores counted as total losses) withdraws it for now")
        elif go and not d["recent_complete"]:
            out.append("    GO holds with the trades still waiting for their final scores counted as total losses")
        capped = sum(c.capped for c in days)
        if capped or any(c.unresolved for c in days):
            out.append(f"    the day's {STAKE_CAP:g}-stake loss budget turned away {capped} buys; "
                       f"{sum(c.unresolved for c in days)} unresolved counted as total losses")
        if bad:
            out.append(f"    {bad} results below one buy's worst case ({reserve(book):.3f} stakes): the loss bound "
                       f"broke, no GO from this test")
    kept = [t for t in eligible(book, book.trades) if t.closed]
    groups: dict[str, list[tuple[bool, float]]] = {}
    for t in kept:
        if now - (t.exit_ts or now) <= 14 * 86400:
            groups.setdefault(day_name(t.entry_ts or t.ts), []).append((t.graduated_at is not None,
                                                                       book.result(t) / 100))
    bs = day_bootstrap(list(groups.values()))
    if bs and "mu" in bs:
        pct = lambda k, f=100: f"[{bs[k][0] * f:+.1f}, {bs[k][1] * f:+.1f}]" if k in bs else "[n/a]"  # noqa: E731
        p = [r for g in groups.values() for r in g]
        grad = sum(gr for gr, _ in p) / len(p)
        mu = statistics.mean(r for _, r in p)
        star = (f", break-even {bs['p_star'][0]:.0%}-{bs['p_star'][1]:.0%}" if "p_star" in bs
                else ", break-even undefined in too many resamples")
        out.append(f"  day-resampled (whole days, 95%), last 14 days: graduated {grad:.0%} "
                   f"[{bs['p'][0]:.0%}, {bs['p'][1]:.0%}], net {mu * 100:+.1f}% a trade {pct('mu')}" + star
                   + f"; graduates {pct('a')}, the rest {pct('b')}")
    return out


TOP_OPERATORS = 5
MIN_OPERATOR_ROWS = 20


def _operators(store, creators: set[str]) -> dict[str, str]:
    """creator -> operator: the creator's funding wallet where the journal traced one, else the creator itself."""
    out = {c: c for c in creators}
    conn = getattr(store, "conn", None)
    if conn is None or not creators:
        return out
    try:
        for r in conn.execute(f"SELECT creator, funder FROM creators WHERE funder IS NOT NULL AND funder != '' AND "
                              f"creator IN ({','.join('?' * len(creators))})", sorted(creators)):
            out[r["creator"]] = r["funder"]
    except Exception:   # an older journal: creators only
        pass
    return out


def _without(rows: list[tuple[str | None, float]], drop: set) -> float | None:
    xs = [r for k, r in rows if k not in drop]
    return statistics.mean(xs) if xs else None


def operator_lines(book, store, now: float) -> list[str]:
    """The outside review's concentration check (Oct 15): the trades the real-money gate judges, the mean a trade with
    all of them and without each of the five launch operators that made the most of them, then without all five. An
    operator is the creator's funding wallet where the journal traced it, else the creator. An edge that rests on one
    coin farm ends when the farm stops. Then the same trades by launch tool (the coin picture's host, recorded from
    Oct 15), measured only."""
    trades = book.gate_trades(now)
    if len(trades) < MIN_OPERATOR_ROWS:
        return []
    out = []
    ops = _operators(store, {t.features.get("creator") for t in trades if t.features.get("creator")})
    rows = [(ops.get(t.features.get("creator")), book.result(t)) for t in trades]
    counts = _counts(k for k, _ in rows)
    if counts:
        top = sorted(counts, key=lambda k: (-counts[k], k))[:TOP_OPERATORS]
        whole = statistics.mean(r for _, r in rows)
        each = [_without(rows, {k}) for k in top]
        rest = _without(rows, set(top))
        line = (f"  launch operators (outside review, Oct 15): {len(rows)} buys from {len(counts)} operators; the "
                f"{len(top)} biggest made {sum(counts[k] for k in top)}. Mean a trade {whole:+.1f}%; without each of "
                f"them " + ", ".join("n/a" if x is None else f"{x:+.1f}" for x in each)
                + ("" if rest is None else f"; without all {len(top)} {rest:+.1f}%"))
        if any(x is not None and (x > 0) != (whole > 0) for x in each):
            line += " -> leaving out one operator turns the result's sign: it rests on a few coin farms"
        out.append(line)
    by_tool: dict[str, list] = {}
    for t in trades:
        if t.features.get("image_host"):
            by_tool.setdefault(t.features["image_host"], []).append(t)
    if sum(len(v) for v in by_tool.values()) >= MIN_OPERATOR_ROWS:
        top = sorted(by_tool, key=lambda k: (-len(by_tool[k]), k))[:TOP_OPERATORS]
        out.append("  by launch tool (the coin picture's host, recorded from Oct 15; measured only): " + ", ".join(
            f"{k} {len(by_tool[k])} ({statistics.mean(book.result(t) for t in by_tool[k]):+.0f}%, graduated "
            f"{sum(t.graduated_at is not None for t in by_tool[k]) / len(by_tool[k]):.0%})" for k in top))
    return out


def _counts(keys) -> dict[str, int]:
    out: dict[str, int] = {}
    for k in keys:
        if k:
            out[k] = out.get(k, 0) + 1
    return out
