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
    assert "Wrote" in capsys.readouterr().out
