"""`memebot share` (Ideas #225), the per-day table (#242) and code versions on trades (#226)."""

import argparse

from memebot.config import Config
from memebot.portfolio.store import Store
from memebot.strategy.boost import ShadowBook
from memebot.utils.scrub import scrub

from .test_boost import NOW, trig


def test_scrub_takes_out_personal_details_and_keeps_the_numbers():
    text = ("mail me@example.com, wallet 7fQwpP4KdxBJbLrGSspZTdunGAdZkiXRoTTd5m7jhJBM, "
            "https://mainnet.helius-rpc.com/?api-key=abc123def, token 123456789:AAHabcdefghijklmnopqrstuvwxyz0123456 "
            "BOOST trade +35.6% (CHICHI) 0.054 SOL\nHELIUS_API_KEY=supersecret\n")
    out = scrub(text)
    for secret in ("me@example.com", "7fQwpP4K", "abc123def", "AAHabcdefgh", "supersecret"):
        assert secret not in out
    assert "+35.6% (CHICHI) 0.054 SOL" in out and "HELIUS_API_KEY=<hidden>" in out


def test_daily_and_version_lines():
    book = ShadowBook(Config().strategies.boost, Store(":memory:"))
    for i, (day, ret, grad, ver) in enumerate([(0, 10.0, True, "aaa1111"), (0, -90.0, False, "aaa1111"),
                                               (1, 250.0, True, "bbb2222")]):
        st = book.record(trig(f"D{i}", ts=NOW - 2 * 86400 + day * 86400), traded=True)
        st.exit_ts, st.ret_pct, st.reason = st.ts + 600, ret, "test"
        st.graduated_at = st.ts + 300 if grad else None
        st.features["code_version"] = ver
    days = book.daily_lines(NOW)
    assert len(days) == 3 and "2 trades,  50% graduated" in days[1] and "jackpots 1" in days[2]
    vers = book.version_lines(NOW)
    assert any("aaa1111" in x and "2 shadow trades" in x for x in vers)
    assert any("bbb2222" in x and "100% graduated" in x for x in vers)


def test_share_writes_report_and_doctor_into_one_scrubbed_file(tmp_path, capsys):
    from memebot.cli import cmd_share

    db = tmp_path / "j.db"
    Store(str(db)).close()
    out = tmp_path / "share.txt"
    assert cmd_share(argparse.Namespace(config="does-not-exist.yaml", db=str(db), since=None, net=False,
                                        out=str(out))) == 0
    text = out.read_text(encoding="utf-8")
    assert "memebot report" in text and "memebot doctor" in text and "code " in text.splitlines()[0]
    assert "memebot feature-report" in text and "memebot live-check" in text
    assert "Wrote" in capsys.readouterr().out


def test_boost_health_line_reads_the_pop_from_stored_price_paths():
    from memebot.strategy.boost import GRAD_PRICE_SOL

    store = Store(":memory:")
    book = ShadowBook(Config().strategies.boost, store)
    for i in range(12):
        st = book.record(trig(f"H{i}", ts=NOW - 3600 + i * 60), traded=True)
        st.exit_ts, st.ret_pct, st.reason = st.ts + 700, 10.0, "test"
        st.graduated_at = None if i == 11 else st.ts + 100
        mult = 2.5 if i < 3 else 0.8                       # 3 of the 11 graduates at 2x+ 300 s after graduating
        store.path_put(st.mint, st.ts, {"t0": st.ts, "path": [[s, (mult if s >= 400 else 1.0) * GRAD_PRICE_SOL]
                                                               for s in range(0, 600, 10)]})
        if i < 11:
            st.features["boost_mode_seen"] = {"NONE": 1.0} if i == 0 else {"IN_PROGRESS": 2.0}
    line = book.boost_health_line(NOW)
    assert "11 of 12 bought coins graduated (92%)" in line
    assert "0.80x the graduation price (median), 27% at 2x+ (11 with a price path)" in line
    assert "no buyback (boost_mode NONE) on 1 of 11 held coins" in line


def test_breakdown_shows_entry_level_by_the_buys_price_with_graduation_share():
    from memebot.strategy.boost import GRAD_PRICE_SOL

    book = ShadowBook(Config().strategies.boost, Store(":memory:"))
    for i, (level, ret, grad) in enumerate([(0.86, 40.0, True), (0.87, -88.0, False), (0.95, 5.0, True)]):
        st = book.record(trig(f"E{i}", ts=NOW - 3600), traded=True)
        st.exit_ts, st.ret_pct, st.reason = NOW - 60, ret, "test"
        st.entry_price = level * GRAD_PRICE_SOL
        st.graduated_at = NOW - 600 if grad else None
    line = next(x for x in book.breakdown(NOW) if "entry level" in x)
    assert "under 88%: -24% (2, 50% graduated)" in line and "94%+: +5% (1, 100% graduated)" in line


def test_jackpot_lines_count_the_big_winners_without_trimming_them():
    book = ShadowBook(Config().strategies.boost, Store(":memory:"))
    from dataclasses import asdict

    for i, ret in enumerate([1593.0, 711.0, 211.0, 120.0, -5.0, -88.0, 3.0]):
        st = book.record(trig(f"J{i}", ts=NOW - 86400 * (40 if i == 1 else 1)), traded=True)
        st.exit_ts, st.ret_pct, st.reason = st.ts + 600, ret, "test"
        book.store.shadow_upsert([asdict(st)])
    book.trades = [t for t in book.trades if t.symbol != "J1"]     # older than 30 days: in the journal only
    month, ever = book.jackpot_lines(NOW)[:2]
    assert "last 30 days: 6 trades: 2x+ 3, 3x+ 2, 5x+ 1, 10x+ 1" in month and "biggest +1593% (J0" in month
    assert "all time: 7 trades" in ever and "5x+ 2" in ever and "the 3x+ trades made" in ever


def test_capture_line_counts_graduations_the_scanner_saw_coming():
    store = Store(":memory:")
    book = ShadowBook(Config().strategies.boost, store)
    for i in range(30):
        store.event("graduation", mint=f"G{i}", ts=NOW - 3600 + i)
    for i in range(9):                                    # 9 triggered before graduating, 1 only after
        book.record(trig(f"G{i}", ts=NOW - 7200), traded=True)
    book.record(trig("G20", ts=NOW), traded=True)
    line = book.capture_line(NOW)
    assert "9 of 30 graduations were BOOST triggers before they graduated (30%)" in line and "~91% of the catchable" in line


def test_runner_exit_holds_winners_with_a_trailing_stop_and_reports_it():
    from memebot.strategy.boost import runner_exit

    g, e = 1000.0, 1.0
    fade = [[g + 300, 2.5], [g + 330, 4.0], [g + 360, 3.0], [g + 400, 2.9], [g + 900, 1.0]]
    assert runner_exit(fade, g, e) == (2.5, 3.0)    # 25% off the 4.0 peak at 360 s, filled 3 s later at 3.0
    cliff = [[g + 300, 2.5], [g + 330, 4.0], [g + 360, 3.0], [g + 361, 0.1], [g + 900, 0.1]]
    assert runner_exit(cliff, g, e) == (2.5, 0.1)   # the 3 s delay lands after the farmers' dump
    assert runner_exit([[g + 300, 1.5]], g, e) == (1.5, None)       # not a winner at the sale: sold at 300 s as today
    assert runner_exit([[g + 400, 3.0]], g, e) is None              # no price at the sale

    book = ShadowBook(Config().strategies.boost, Store(":memory:"))
    for i in range(20):
        st = book.record(trig(f"R{i}", ts=NOW - 3600), traded=True)
        st.exit_ts, st.ret_pct, st.reason = NOW - 600, 5.0, "test"
        if i < 3:
            st.features["runner"] = {"sale": 2.0, "run": 3.0}
    assert "3 of 20 trades were 2x+ at the sale" in book.runner_line(NOW) and "+15.0 points a trade" in book.runner_line(NOW)
