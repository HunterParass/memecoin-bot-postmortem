"""Oct 15 (Ideas #140, #155-#157, #168, #169, the outside review's concentration check): what each BOOST trigger now
records (the name, the picture and its host, pump.fun's verdict, the market's pace over the last hour) and the report's
line on how much of the result rests on the biggest launch operators."""

import csv

import pytest

from memebot.analysis.regime import RegimeDetector
from memebot.config import Config, RegimeConfig
from memebot.portfolio.store import Store
from memebot.strategy.boost import BoostScanner, ShadowBook, url_host, verdict_label
from memebot.strategy.certify import operator_lines

from .test_boost import NOW, boost_engine, coin, old_levels
from .test_report_audit_oct11 import shadow


def test_a_trigger_keeps_the_name_the_picture_and_pumpfuns_verdict(tmp_path):
    c = coin("M1", frac=0.62)
    c.update(name="Dr. Elephant", image_uri="https://metadata.j7tracker.io/images/rkQIwk3843",
             metadata_uri="https://ipfs.io/ipfs/bafkreidm24", is_cashback_enabled=True,
             security_verdict={"verdict": "allow", "reasons": ["benign"], "version": 1})
    [t] = BoostScanner(old_levels(Config()).strategies.boost).scan([c], NOW)
    f = t.features
    assert f["name"] == "Dr. Elephant" and f["image"].endswith("rkQIwk3843")
    assert f["image_host"] == "metadata.j7tracker.io" and f["meta_host"] == "ipfs.io"
    assert f["pf_verdict"] == "allow: benign" and f["cashback"] and not f["tokenized_agent"]
    # a list entry without them: empty, not an error
    [bare] = BoostScanner(old_levels(Config()).strategies.boost).scan([coin("M2", frac=0.62)], NOW)
    assert bare.features["image_host"] is None and bare.features["pf_verdict"] is None and bare.features["name"] is None
    assert url_host("not a url") is None and url_host(None) is None and verdict_label({"verdict": ""}) is None
    assert verdict_label({"verdict": "deny", "reasons": []}) == "deny"
    # and the export carries them, with the result under the bot's exits
    book = ShadowBook(old_levels(Config()).strategies.boost, Store(":memory:"))
    st = book.record(t, traded=False)
    st.exit_ts, st.ret_pct, st.reason, st.graduated_at = NOW + 300, 55.0, "sold into BOOST", NOW + 120
    st.policy_ret_pct, st.policy_key = 61.5, "hybrid 30s 1.1x, sale 300s"
    out = tmp_path / "s.csv"
    book.export_csv(str(out))
    [row] = list(csv.DictReader(out.open(encoding="utf-8")))
    assert row["image_host"] == "metadata.j7tracker.io" and row["name"] == "Dr. Elephant"
    assert row["policy_ret_pct"] == "61.5" and row["policy_key"] == "hybrid 30s 1.1x, sale 300s"


def test_the_markets_pace_counts_the_last_hour_and_shows_a_stream_gap():
    r = RegimeDetector(RegimeConfig())
    for s in range(0, 3600, 10):                  # a launch every 10 s for the hour
        r.record_launch(NOW - 3600 + s + 5)
    for s in (100, 2000, 3500):
        r.record_migration(NOW - s)
    r.record_migration(NOW - 4000)                # over an hour ago: not counted
    p = r.pace(NOW)
    assert p["launches_1h"] == 360 and p["grads_1h"] == 3 and p["launch_gap_1h_s"] == pytest.approx(10.0)
    r = RegimeDetector(RegimeConfig())
    for s in range(0, 1800, 10):                  # the stream came back 30 minutes ago
        r.record_launch(NOW - 1800 + s)
    assert r.pace(NOW)["launch_gap_1h_s"] == pytest.approx(1800.0)
    assert RegimeDetector(RegimeConfig()).pace(NOW) == {"launches_1h": 0, "grads_1h": 0, "launch_gap_1h_s": 3600.0}


async def test_every_trigger_records_the_pace_when_the_launch_stream_runs():
    eng = boost_engine([10.0] * 20)
    await eng.boost_once()
    assert "grads_1h" not in eng.shadow.trades[-1].features          # no stream: nothing to count from
    eng = boost_engine([10.0] * 20)
    eng.stream = object()
    for s in range(60):
        eng.regime.record_launch(NOW - s * 60)
    eng.regime.record_migration(NOW - 600)
    await eng.boost_once()
    f = eng.shadow.trades[-1].features
    assert f["launches_1h"] == 60 and f["grads_1h"] == 1 and f["launch_gap_1h_s"] == pytest.approx(60.0)


def operator_book(store, creators, rets):
    cfg = Config()
    cfg.strategies.boost.skip_hours_utc = []
    book = ShadowBook(cfg.strategies.boost, store)
    for i, (cr, r) in enumerate(zip(creators, rets)):
        t = shadow(i, NOW - 86400 + i * 60, r, grad=r > 0)
        t.features["creator"] = cr
        book.trades.append(t)
    return book


def test_the_report_shows_the_result_without_each_of_the_biggest_launch_operators():
    store = Store(":memory:")
    # one farm (FARM) made 10 of 30 buys and all the profit; 20 one-off creators lost a little each
    creators = ["FARM"] * 10 + [f"C{i}" for i in range(20)]
    rets = [+50.0] * 10 + [-5.0] * 20
    book = operator_book(store, creators, rets)
    [line] = operator_lines(book, store, NOW)
    assert "30 buys from 21 operators" in line and "the 5 biggest made 14" in line
    assert "Mean a trade +13.3%" in line and "without each of them -5.0" in line
    assert line.endswith("it rests on a few coin farms")
    # creators funded by one wallet are one operator
    store.conn.execute("INSERT INTO creators(creator, funder) VALUES ('C0', 'F'), ('C1', 'F')")
    [line] = operator_lines(book, store, NOW)
    assert "from 20 operators" in line
    # an even spread: no warning; too few buys: no line
    book = operator_book(store, [f"D{i}" for i in range(30)], [10.0, -5.0] * 15)
    [line] = operator_lines(book, store, NOW)
    assert "rests on" not in line
    assert operator_lines(operator_book(store, ["A"] * 5, [1.0] * 5), store, NOW) == []


def test_the_report_splits_the_buys_by_launch_tool_once_pictures_are_recorded():
    store = Store(":memory:")
    book = operator_book(store, [f"C{i}" for i in range(30)], [20.0] * 20 + [-80.0] * 10)
    for t in book.trades[:20]:
        t.features["image_host"] = "pump.mypinata.cloud"
    for t in book.trades[20:]:
        t.features["image_host"] = "metadata.j7tracker.io"
    lines = operator_lines(book, store, NOW)
    assert lines[1].startswith("  by launch tool") and "pump.mypinata.cloud 20 (+20%, graduated 100%)" in lines[1]
    assert "metadata.j7tracker.io 10 (-80%, graduated 0%)" in lines[1]
