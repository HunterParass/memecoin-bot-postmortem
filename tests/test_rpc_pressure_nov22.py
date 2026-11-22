"""Nov 22: background readers yield to trading on the shared RPC key (utils/pressure.py), every answer is counted by
client and status (utils/usage.py), and the doctor's new lines (answers by status, the event loop, the scanner's curve
reads split, the full errors line). Fakes only: every request goes to an httpx.MockTransport."""

import asyncio
import json
import re
import time

import httpx
import pytest

from memebot.data.solana_rpc import SolanaRpc
from memebot.portfolio.store import Store
from memebot.utils import http as http_mod
from memebot.utils import pressure, usage
from memebot.utils.http import ApiError
from memebot.utils.usage import UsageMeter, answer_lines

NODE = "https://node.test/?api-key=TESTKEY123456"


@pytest.fixture
def fresh(monkeypatch):
    """A pressure and a meter of the test's own (the process's are shared)."""
    pr = pressure.RpcPressure(bg_rps=1000.0)
    meter = UsageMeter()
    monkeypatch.setattr(http_mod, "PRESSURE", pr)
    monkeypatch.setattr(http_mod, "METER", meter)
    monkeypatch.setattr(usage, "METER", meter)
    monkeypatch.setattr("memebot.data.solana_rpc.METER", meter)
    return pr, meter


def node(handler, background=False, tag="rpc"):
    rpc = SolanaRpc(NODE, 1000.0, max_retries=0)
    rpc.client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    rpc.background, rpc.meter_tag = background, tag
    return rpc


def recorder(first_429: str | None = None):
    seen: list[tuple[str, float]] = []
    state = {"429": first_429}

    def handler(request):
        body = json.loads(request.content)
        seen.append((body["method"], time.monotonic()))
        if body["method"] == state["429"]:
            state["429"] = None
            return httpx.Response(429)
        if body["method"] == "bad":
            return httpx.Response(200, json={"jsonrpc": "2.0", "id": body["id"], "error": {"message": "nope"}})
        return httpx.Response(200, json={"jsonrpc": "2.0", "id": body["id"], "result": 1})
    return seen, handler


async def test_background_readers_wait_out_a_429_while_the_scanner_goes_first(fresh, monkeypatch):
    pr, meter = fresh
    monkeypatch.setattr(pressure, "BACKOFF_S", 0.4)
    seen, handler = recorder(first_429="getMultipleAccounts")
    scanner, reader = node(handler), node(handler, background=True, tag="rpc:dpath")
    with pytest.raises(ApiError):
        await scanner.call("getMultipleAccounts")          # the scanner's read meets the node's limit
    assert pr.hits == 1 and pr.paused_s("node.test") > 0.3
    t0 = time.monotonic()
    await asyncio.gather(reader.call("getTransactionsForAddress"), scanner.call("getMultipleAccounts"))
    order = [m for m, _ in seen[1:]]
    assert order == ["getMultipleAccounts", "getTransactionsForAddress"]   # the scanner went first...
    bg_at = next(at for m, at in seen if m == "getTransactionsForAddress")
    assert bg_at - t0 >= 0.3 and pr.waits == 1                           # ...the background reader waited it out
    assert meter.statuses[("rpc", "429")] == 1 and meter.statuses[("rpc", "200")] == 1
    assert meter.statuses[("rpc:dpath", "200")] == 1


async def test_more_429s_pause_the_background_longer():
    pr = pressure.RpcPressure(clock=lambda: 100.0)
    pr.hit("h")
    first = pr.paused_s("h")
    pr.hit("h")
    pr.hit("h")
    assert first == pressure.BACKOFF_S and pr.paused_s("h") == pressure.BACKOFF_S * 4
    for _ in range(10):
        pr.hit("h")
    assert pr.paused_s("h") == pressure.MAX_BACKOFF_S and pr.paused_s("other") == 0


async def test_background_readers_share_one_bucket_on_the_billed_node_and_the_foreground_doesnt(fresh):
    pr, meter = fresh
    pr.bg_rps, pr.billed_host = 2.0, "node.test"           # two a second for all the background readers together
    seen, handler = recorder()
    a, b = node(handler, background=True, tag="rpc:dpath"), node(handler, background=True, tag="rpc:tape")
    scanner = node(handler)
    t0 = time.monotonic()
    await asyncio.gather(a.call("bg1"), b.call("bg2"), a.call("bg3"), scanner.call("fg1"), scanner.call("fg2"),
                         scanner.call("fg3"))
    at = {m: t - t0 for m, t in seen}
    assert max(at["fg1"], at["fg2"], at["fg3"]) < 0.2         # the scanner's reads never wait
    assert max(at["bg1"], at["bg2"], at["bg3"]) >= 0.4        # the third background read waits for the bucket


async def test_a_busy_second_is_left_to_the_foreground(fresh):
    pr, meter = fresh
    pr.billed_host = "node.test"
    calls = {"n": 0}

    def busy():
        calls["n"] += 1
        return pressure.YIELD_AT if calls["n"] == 1 else 0
    pr.second_count = busy
    seen, handler = recorder()
    await node(handler, background=True).call("bg")
    assert pr.waits == 1 and calls["n"] == 2


async def test_every_answer_is_counted_by_status_and_a_jsonrpc_error_too(fresh):
    pr, meter = fresh
    seen, handler = recorder()
    rpc = node(handler, tag="rpc:candles")
    with pytest.raises(ApiError):
        await rpc.call("bad")

    def down(request):
        raise httpx.ConnectTimeout("slow")
    slow = node(down, tag="rpc:candles")
    with pytest.raises(ApiError):
        await slow.call("getSlot")
    assert meter.statuses[("rpc:candles", "200")] == 1 and meter.statuses[("rpc:candles", "rpc_error")] == 1
    assert meter.statuses[("rpc:candles", "timeout")] == 1


async def test_the_meter_writes_statuses_and_the_loops_stalls_and_the_doctor_reads_24_h_of_them():
    store = Store(":memory:")
    now = time.time()
    m = UsageMeter(clock=lambda: now)
    m.configure(NODE, 1_000_000)
    for _ in range(3):
        m.request("rpc", "POST", "", {"jsonrpc": "2.0", "method": "getMultipleAccounts"}, NODE)
    for client, kind, n in (("rpc", "200", 900), ("rpc", "429", 12), ("rpc", "timeout", 3), ("rpc:candles", "429", 40),
                            ("rpc:candles", "503", 2), ("rpc:tape", "200", 50), ("geckoterminal:shadow", "200", 300),
                            ("geckoterminal:shadow", "429", 7), ("pumpfun:scan", "403", 1000),
                            ("pumpswap-api", "200", 20)):
        for _ in range(n):
            m.status(client, kind)
    m.note_lag(0.2)
    m.note_lag(6.5)
    row = m.flush(store, now)
    assert row["status"]["rpc"] == {"200": 900, "429": 12, "timeout": 3} and row["loop"]["over_5s"] == 1
    lines = dict((text.split(":")[0], (ok, text)) for ok, text in answer_lines(store, now + 60))
    ok, rpc = lines["RPC answers in the last 24 h"]
    assert ok is None and rpc.startswith("RPC answers in the last 24 h: 1,007, failed 57: rpc:candles 429 40, "
                                         "timeout 0, other 2 (503 2); rpc 429 12, timeout 3, other 0")
    _, web = lines["web answers in the last 24 h by status"]
    assert "pump.fun's board (pumpfun:scan) 403 1,000" in web and "GeckoTerminal (geckoterminal:shadow) 200 300, " \
                                                                  "429 7" in web
    ok, lp = lines["event loop in the last 24 h"]
    assert ok is None and "longest stall 6.5 s, 1 over 1 s, 1 over 5 s" in lp
    assert answer_lines(Store(":memory:"), now)[0][1].startswith("answers by status: none recorded")


async def test_the_loop_watch_measures_a_stall():
    m = UsageMeter()
    task = asyncio.create_task(m.watch_loop(every_s=0.05))
    await asyncio.sleep(0.06)
    time.sleep(1.1)   # something holds the event loop
    await asyncio.sleep(0.1)
    task.cancel()
    assert m.lag_over1 == 1 and m.lag_max >= 1.0


def test_the_errors_line_shows_whole_messages_grouped_and_today_still_reads_it():
    from memebot.cli import error_summary

    alarm = ("{} BOOST shadow trades are over an hour old and unresolved: no candle lookup (pump.fun, GeckoTerminal "
             "or the chain's answers) has worked for {} min, so the switch is working from stale results.")
    rows = [{"message": alarm.format(n, m), "ts": i} for i, (n, m) in enumerate(((140, 61), (192, 75), (255, 64)))]
    rows.append({"message": "buy exception: GET https://x.test/?api-key=SECRETSECRET timed out", "ts": 9})
    text = error_summary(rows)
    assert text.startswith(alarm.format(255, 64) + " (3); buy exception:")   # the latest whole text, 3 times
    assert "SECRETSECRET" not in text and "(1)" in text
    assert error_summary([]) == "none"
    m = re.search(r"24 h: (none|.*?\(\d+\))", "errors in the last 24 h: " + text)   # today.py's reading
    assert m and m.group(1).endswith("stale results. (3)")


def test_the_scanner_line_splits_the_curve_reads_and_counts_the_scans_by_source():
    from memebot.strategy.ledger_check import uptime_records

    store = Store(":memory:")
    now = time.time()
    store.event("opp", "up", data={"stage": "up", "from": now - 7200, "to": now - 6000, "curve_missing": 199},
                ts=now - 6000)
    store.event("opp", "up", data={"stage": "up", "from": now - 600, "to": now - 10, "curve_missing": 130,
                                   "curve_missing_failed": 100, "curve_missing_answered": 30, "scans_board": 40,
                                   "scans_chain": 70}, ts=now - 10)
    ok, line = uptime_records(store, now)
    assert ok and "329 on-chain curve reads didn't answer; last 24 h: 329 (100 in batches the RPC refused or timed " \
                  "out, 30 answered without pump.fun's standard SOL curve" in line
    assert "scans by source board 40, chain 70" in line
    assert uptime_records(store)[1].endswith("329 on-chain curve reads didn't answer")   # as before without `now`


def test_the_recording_line_counts_pump_funs_own_candles_and_the_open_ones():
    from .test_boost import closed_book, trig

    book = closed_book([5.0, 6.0])
    for t in book.trades:
        t.features["candle_src"] = "pumpfun"
    book.record(trig("OPEN", ts=book.trades[0].ts), traded=False)
    line = book.recording_line(book.trades[0].ts + 3600)
    assert "from pump.fun's own candles: 2" in line and "not scored yet: 1" in line


def test_doctor_shows_the_new_lines_and_the_whole_errors_line(tmp_path, monkeypatch):
    import argparse

    from memebot.cli import doctor_checks
    from memebot.config import Config
    from memebot.data import shadow_rescue as sr
    from memebot.strategy.boost import ShadowBook

    from .test_boost import old_levels, trig

    db = tmp_path / "j.db"
    cfgf = tmp_path / "config.yaml"
    cfgf.write_text(f"storage:\n  db_path: {db}\n")
    store = Store(str(db))
    now = time.time()
    ShadowBook(old_levels(Config()).strategies.boost, store).record(trig("D1", ts=now - 9 * 3600), traded=True)
    long = ("192 BOOST shadow trades are over an hour old and unresolved: pump.fun's candle lookups keep failing, so "
            "the switch is working from stale results.")
    store.event("error", long, ts=now - 600)
    m = UsageMeter(clock=lambda: now)
    m.configure(NODE, 1_000_000)
    m.request("rpc", "POST", "", {"jsonrpc": "2.0", "method": "getSlot"}, NODE)
    m.status("rpc", "200")
    m.status("rpc:candles", "429")
    m.flush(store, now - 60)
    store.kv_set(sr.KV_KEY, {"at": now, "day": "2026-11-22", "credits": 0.0, "hours": {}, "waiting": 1,
                             "waiting_looks": 0, "coins": {}})
    store.conn.close()
    monkeypatch.setattr("memebot.utils.version.commits_behind", lambda timeout_s=15.0: 0)
    texts = [x for _, _, x in doctor_checks(argparse.Namespace(config=str(cfgf), db=None, net=False))]
    [errors] = [x for x in texts if x.startswith("errors in the last 24 h")]
    assert errors == f"errors in the last 24 h: {long} (1)"
    assert any(x.startswith("shadow rescue from the chain, last 24 h: 0 coins read") for x in texts)
    assert any(x.startswith("RPC answers in the last 24 h: 2, failed 1: rpc:candles 429 1") for x in texts)
