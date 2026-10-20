"""The second outside review of Oct 19 (research/REVIEW_OCT15.md): a failed funder lookup is tried again, not kept as
"no funder"; the forward checks keep their written guards; /research saves its whole output, masks secrets and sends
the verdict lines of a long one first; each scoring method is counted apart."""

import asyncio
from datetime import datetime, timezone

from memebot.analysis.entities import UNKNOWN, FunderTracer
from memebot.config import Config
from memebot.portfolio.store import Store
from memebot.strategy.boost import ShadowBook, result_source

from .test_prereg_review_oct16 import pw
from .test_report_audit_oct11 import shadow
from .test_telegram_security import FakeTelegram, make_engine


class FlakyRpc:
    def __init__(self):
        self.calls = 0

    async def get_signatures(self, wallet, limit=1000):
        self.calls += 1
        if self.calls == 1:
            raise RuntimeError("429 Too Many Requests")
        return []                                     # no history: genuinely no funder to find


async def test_a_failed_funder_lookup_is_tried_again_and_only_a_real_answer_is_kept():
    store = Store(":memory:")
    rpc = FlakyRpc()
    tr = FunderTracer(store, rpc)
    assert await tr.funders(["W1"]) == {}             # a rate limit: no answer, nothing kept
    assert store.query("SELECT COUNT(*) n FROM wallet_funders")[0]["n"] == 0
    assert await tr.funders(["W1"]) == {} and rpc.calls == 1   # third review: not asked again within the cooldown
    tr._retry_at.clear()                              # ...ten minutes later
    assert await tr.funders(["W1"]) == {"W1": UNKNOWN}   # asked again: this time an answer, kept
    assert tr.cached(["W1"]) == {"W1": UNKNOWN}


class SlowRpc:
    def __init__(self):
        self.calls = 0

    async def get_signatures(self, wallet, limit=1000):
        self.calls += 1
        await asyncio.sleep(0.01)
        return []


async def test_one_lookup_per_wallet_at_a_time_and_old_unknowns_are_traced_once_more():
    store = Store(":memory:")
    rpc = SlowRpc()
    tr = FunderTracer(store, rpc)
    a, b = await asyncio.gather(tr.funders(["W2"]), tr.funders(["W2"]))   # two buys asking at once
    assert a == b == {"W2": UNKNOWN} and rpc.calls == 1
    # an "unknown" kept before Oct 20 may have been a failed lookup: traced again; a later one is trusted
    store.conn.execute("INSERT INTO wallet_funders(wallet, funder, checked) VALUES ('OLD', '', 1000)")
    assert tr.cached(["OLD", "W2"]) == {"W2": UNKNOWN}
    await tr.funders(["OLD"])
    assert rpc.calls == 2 and tr.cached(["OLD"]) == {"OLD": UNKNOWN}


def day(d):
    return datetime(2026, 11, d, tzinfo=timezone.utc).timestamp()


def week_rows(mondays, ret_we=-30.0):
    rows = []
    for m in mondays:
        for k in range(7):
            ts = m + k * 86400 + 12 * 3600
            d = datetime.fromtimestamp(ts, tz=timezone.utc)
            rows += [{"ts": ts, "day": d.strftime("%Y-%m-%d"), "ret": ret_we if d.weekday() >= 5 else 10.0,
                      "grad": True}] * 3
    return rows


def test_w_reads_only_the_four_weeks_from_its_date_however_late_it_runs():
    start = day(2)                                    # a Monday
    rows = week_rows([day(30), day(30) + 7 * 86400])  # whole weeks only from the 5th week on
    late = day(30) + 30 * 86400
    v, lines = pw.confirm_week(rows, start, late)
    assert v == "NO" and "0 qualifying weeks in the 4 weeks" in lines[-1]   # it used to accept weeks 5 and 6
    v, _ = pw.confirm_week(week_rows([day(2), day(9)]), start, late)
    assert v.startswith("HOLDS")
    # a date in mid-week: the weeks start on the next Monday
    assert pw.confirm_week(week_rows([day(9), day(16)]), day(4), late)[0].startswith("HOLDS")


def test_forward_checks_keep_the_unresolved_gate():
    start = day(2)
    rows = week_rows([day(2), day(9)])
    stuck = [start + 3600 * k for k in range(10)]     # 10 buys without a result among ~42+10
    v, lines = pw.confirm_week(rows, start, day(30), stuck)
    assert v == "NOT ENOUGH DATA" and "have no result yet" in lines[-1]
    prow = [{"ts": start + d * 86400 + 3600 * h, "day": f"d{d}", "covered": True, "G": 2 if h == 1 else 12,
             "ret": 5.0, "grad": True} for d in range(14) for h in range(1, 5)]
    assert pw.confirm_pace(prow, 3, start, day(30), stuck)[0] == "NOT ENOUGH DATA"
    assert pw.confirm_pace(prow, 3, start, day(30), [])[0] != "NOT ENOUGH DATA"


def test_each_forward_check_needs_its_own_discovery_lead():
    """Third review (Oct 20): the record, not the command, dates each check and gives P's cut."""
    checks = pw.forward_checks("unused.db", None, {"P": {"verdict": "NO", "end": "2026-10-16"}}, "2026-10-17", 40.0)
    assert checks[0][0] == "NO FORWARD CHECK" and "P: its discovery verdict was NO" in checks[0][1][0]
    assert checks[1][0] == "NO FORWARD CHECK" and "W: no discovery verdict" in checks[1][1][0]
    assert pw.forward_checks("unused.db", None, {})[0][0] == "NO FORWARD CHECK"   # no record: nothing runs
    lead = {"verdict": "LEAD: freeze G <= 40 and measure it for two weeks", "end": "2026-10-16"}
    assert pw.record_cut(lead) == 40.0 and pw.record_cut({"verdict": "NO"}) is None
    v, lines = pw.forward_checks("unused.db", None, {"P": lead}, "2026-10-18", None)[0]
    assert v == "REFUSED" and "fixes 2026-10-17 and G <= 40.0" in lines[0]
    assert pw.forward_checks("unused.db", None, {"P": lead}, None, 35.0)[0][0] == "REFUSED"
    assert pw.next_day("2026-10-16") == "2026-10-17" and pw.next_day("2026-10-31") == "2026-11-01"


def test_the_registry_keeps_a_first_verdict_when_its_json_is_lost(tmp_path):
    import registry
    rec = tmp_path / "v.json"
    registry.save(rec, "P", {"verdict": "LEAD"})
    registry.save(rec, "P", {"verdict": "NO"})                         # a later one never replaces the first
    assert registry.first(rec, "P") == {"verdict": "LEAD"}
    rec.unlink()                                                      # the JSON gone: the log still holds it
    assert registry.first(rec, "P") == {"verdict": "LEAD"} and registry.first(rec, "W") is None


def test_w_gates_every_ended_candidate_week_before_choosing():
    start = day(2)
    rows = week_rows([day(9), day(16)])                               # week 1 has no resolved buys at all
    stuck = [start + 3600 * k for k in range(20)]                     # ...because its 20 buys are unresolved
    v, lines = pw.confirm_week(rows, start, day(30), stuck)
    assert v == "NOT ENOUGH DATA"                                     # it used to choose weeks 2-3 and pass


async def test_research_saves_the_whole_output_masks_secrets_and_leads_with_the_verdicts(monkeypatch, tmp_path):
    import memebot.notify.telegram_bot as tb

    monkeypatch.setenv("HELIUS_API_KEY", "abcd1234-secret-value-xyz")
    body = "\n".join(f"line {i} " + "x" * 300 for i in range(120))
    out = ("start\n" + body + "\n  E1 E  flagged ...\n     -> ADOPT AS A SHADOW SKIP\n"
           "rpc https://mainnet.helius-rpc.com/?api-key=abcd1234-secret-value-xyz failed\n  VERDICT: NO")
    monkeypatch.setattr(tb, "run_research", lambda argv, timeout_s=0: (0, out))
    eng, _, _ = make_engine()
    eng.cfg.storage.log_dir = str(tmp_path)
    fake = FakeTelegram([])
    tg = fake.commander(eng)
    await tg.handle("/research night")
    await asyncio.gather(*list(eng._bg_tasks))
    saved = list((tmp_path / "research").glob("night_*.txt"))
    assert len(saved) == 1 and "abcd1234-secret-value-xyz" not in saved[0].read_text(encoding="utf-8")
    assert "line 119" in saved[0].read_text(encoding="utf-8")            # the whole output, not the messages sent
    assert len(fake.sent) == tb.MAX_MESSAGES and all("abcd1234-secret-value-xyz" not in m for m in fake.sent)
    assert fake.sent[0].startswith("Long output") and "-> ADOPT AS A SHADOW SKIP" in fake.sent[0]
    assert "VERDICT: NO" in fake.sent[0] and str(saved[0]) in fake.sent[-1]


def test_each_scoring_method_is_counted_apart_and_exported(tmp_path):
    import csv

    book = ShadowBook(Config().strategies.boost, Store(":memory:"))
    t = shadow(1, 1.79e9, 10.0)
    t.policy_key, t.policy_ret_pct = "K", 12.0
    labels = []
    for src in ("ticks", "seconds", "candles"):
        t.policy_src = src
        labels.append(result_source(t, "K"))
    assert labels == ["hybrid, 1-second path", "hybrid, 1-second candles", "hybrid, 1-minute candles"]
    assert result_source(t, "other") == "fixed sale, 1-minute candles"   # scored under other exits: not counted so
    t.policy_src = "seconds"
    book.all_trades = lambda: [t]
    book.export_csv(str(tmp_path / "x.csv"))
    row = next(csv.DictReader(open(tmp_path / "x.csv", encoding="utf-8")))
    assert row["policy_src"] == "seconds"
