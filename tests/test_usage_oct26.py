"""The usage meter and its throttles (Oct 26, round 4; memebot/utils/usage.py, research/RPC_BUDGET_OCT26.md). Fakes
only: every client's HTTP goes to an httpx.MockTransport, nothing leaves the machine."""

import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest

from memebot.config import Config
from memebot.data.dexscreener import DexScreener
from memebot.data.pumpfun import PumpSwapApi
from memebot.data.solana_rpc import SolanaRpc
from memebot.portfolio.store import Store
from memebot.utils import http as http_mod
from memebot.utils import usage
from memebot.utils.usage import KV_KEY, UsageMeter, cycle_bounds, doctor_lines, label

HELIUS = "https://mainnet.helius-rpc.com/?api-key=TESTKEY123456"
OCT20 = datetime(2026, 10, 20, tzinfo=timezone.utc).timestamp()


class Clock:
    def __init__(self, t: float) -> None:
        self.t = t

    def __call__(self) -> float:
        return self.t


class Notes:
    def __init__(self) -> None:
        self.sent: list[tuple[str, str]] = []

    async def send(self, kind: str, text: str) -> None:
        self.sent.append((kind, text))


@pytest.fixture
def meter(monkeypatch):
    m = UsageMeter(clock=Clock(OCT20))
    monkeypatch.setattr(http_mod, "METER", m)
    monkeypatch.setattr(usage, "METER", m)
    return m


def on(client, handler):
    client.client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    return client


async def test_every_request_is_counted_by_client_and_method_retries_included_and_priced_on_the_billed_node(meter):
    meter.configure(HELIUS, 1_000_000)
    tries = []

    def rpc(request):
        body = json.loads(request.content)
        tries.append(body["method"])
        if body["method"] == "getBalance" and tries.count("getBalance") == 1:
            return httpx.Response(429, headers={"retry-after": "0.01"})
        return httpx.Response(200, json={"jsonrpc": "2.0", "id": body["id"], "result": {"value": []}})
    node = on(SolanaRpc(HELIUS, 1000.0), rpc)
    await node.call("getMultipleAccounts", [["A"]])
    await node.call("getProgramAccounts", ["P"])
    await node.get_balance_sol("W")
    alarm = on(SolanaRpc(HELIUS, 1000.0), rpc)
    alarm.meter_tag = "rpc:insider"
    await alarm.call("getMultipleAccounts", [["B"]])
    public = on(SolanaRpc("https://api.mainnet-beta.solana.com", 1000.0), rpc)
    await public.call("getMultipleAccounts", [["C"]])
    assert meter.counts[("rpc", "getMultipleAccounts")] == 2          # the main node's and the public one's
    assert meter.counts[("rpc", "getBalance")] == 2                   # the 429 and its retry: both cost quota
    assert meter.counts[("rpc:insider", "getMultipleAccounts")] == 1
    # Helius's table: 10 credits for getProgramAccounts, 1 for the rest; the public node costs none
    assert meter.billed[("rpc", "getProgramAccounts")] == 10.0 and meter.billed[("rpc", "getMultipleAccounts")] == 1.0
    assert meter.credits == 1 + 10 + 2 + 1


async def test_web_api_paths_fold_coins_and_batches_and_never_keep_a_query_or_a_key(meter):
    mint = "7xKXtg2CW87d97TXJSDpbD5jBkheTqA83TZRuJosgAsU"

    def ok(request):
        return httpx.Response(200, json=[])
    api = on(PumpSwapApi(rate_per_s=1000.0), ok)
    await api.candles(mint, 0, 1_790_000_000)
    await api.candles("So11111111111111111111111111111111111111112", 0, 1_790_000_000)
    dex = on(DexScreener("https://api.dexscreener.com", 1000.0), ok)
    await dex.tokens([mint, "So11111111111111111111111111111111111111112"])
    assert meter.counts[("pumpswap-api", "GET /v2/coins/*/candles")] == 2
    assert meter.counts[("dexscreener", "GET /tokens/v1/solana/*")] == 1
    assert label("GET", "https://api.telegram.org/bot123456:AAH-abcdefghijklmnopqrstuvwxyz/sendMessage?x=1") == \
        "GET /*/sendMessage"


def store_with(meter: UsageMeter, hours: int, per_hour: int, start: float) -> Store:
    store = Store(":memory:")
    meter.clock.t = start
    meter.since = start
    for _ in range(hours):
        for _ in range(per_hour):
            meter.request("rpc", "POST", "", {"jsonrpc": "2.0", "method": "getMultipleAccounts"}, HELIUS)
        meter.clock.t += 3600
        meter.flush(store)
    return store


def test_the_hours_go_to_the_journal_and_the_month_is_projected_at_the_last_days_rate(meter):
    meter.configure(HELIUS, 1_000_000)
    store = store_with(meter, 24, 1000, OCT20)       # 1,000 credits an hour from Oct 20 00:00
    m = store.kv_get(KV_KEY)
    assert m["credits"] == 24_000 and m["requests"] == 24_000 and m["metered_s"] == 24 * 3600
    assert m["by_credits"] == {"rpc getMultipleAccounts": 24_000.0}
    rows = store.query("SELECT data FROM events WHERE kind='usage'")
    assert len(rows) == 24 and json.loads(rows[0]["data"])["requests"] == {"rpc getMultipleAccounts": 1000}
    _, end = cycle_bounds(meter.clock.t)
    assert m["projected"] == pytest.approx(24_000 + 1000 * (end - meter.clock.t) / 3600)   # 11 days left
    assert not meter.tight                            # ~0.29M: well under the free plan's 1M
    # a new billing month starts from zero
    assert cycle_bounds(datetime(2026, 11, 3, tzinfo=timezone.utc).timestamp(), 5)[0] == \
        datetime(2026, 10, 5, tzinfo=timezone.utc).timestamp()


async def test_one_alert_when_the_projection_passes_the_budget_and_the_throttle_holds_until_its_back(meter):
    meter.configure(HELIUS, 100_000)
    store = store_with(meter, 4, 1000, OCT20)        # 1,000 an hour: on course for ~0.29M of 0.1M
    assert meter.tight and usage.budget_tight()
    notes = Notes()
    msg = await meter.check(store, notes)
    assert msg and "on course for" in msg and "rpc getMultipleAccounts 100%" in msg and notes.sent[0][0] == "status"
    assert await meter.check(store, notes) is None    # said once
    meter2 = UsageMeter(clock=Clock(meter.clock.t))   # a restart keeps the verdict until the next hour's flush
    meter2.configure(HELIUS, 100_000, store=store)
    assert meter2.tight
    meter2.configure(HELIUS, 100_000, throttle=False, store=store)
    assert not meter2.tight                           # api.rpc_throttle: false never slows anything
    m = store.kv_get(KV_KEY)
    m["credits"] = 100_000                            # the month's credits run out: an error, once
    store.kv_set(KV_KEY, m)
    msg = await meter.check(store, notes)
    assert notes.sent[-1][0] == "error" and "used up" in msg
    m = store.kv_get(KV_KEY)                          # and back under 90% of it: one message
    m.update(projected=50_000)
    store.kv_set(KV_KEY, m)
    assert "back on course" in await meter.check(store, notes)


def test_doctor_says_where_the_month_is_heading(meter):
    api = Config().api
    api.rpc_url = HELIUS
    meter.configure(HELIUS, api.rpc_monthly_credits)
    store = Store(":memory:")
    assert doctor_lines(store, api, OCT20)[0][0] is None                      # nothing metered yet: a note
    store = store_with(meter, 6, 1000, OCT20)
    [(ok, text)] = doctor_lines(store, api, meter.clock.t)
    assert ok and "on course for" in text and "of 1.00M" in text
    api.rpc_monthly_credits = 100_000
    [(ok, text)] = doctor_lines(store, api, meter.clock.t)
    assert ok is False and "over budget" in text and "RPC_BUDGET_OCT26" in text
    api.rpc_url = "https://api.mainnet-beta.solana.com"
    [(ok, text)] = doctor_lines(store, api, meter.clock.t)
    assert ok is None and "public RPC" in text


def test_the_api_settings_default_to_helius_free_and_leave_the_certification_alone():
    from memebot.strategy.boost import FILL_MODEL
    from memebot.strategy.certify import policy_fingerprint

    cfg = Config()
    assert cfg.api.rpc_monthly_credits == 1_000_000 and cfg.api.rpc_cycle_day == 1 and cfg.api.rpc_throttle
    before = policy_fingerprint(cfg, FILL_MODEL)
    cfg.api.rpc_monthly_credits, cfg.api.rpc_throttle = 10_000_000, False
    assert policy_fingerprint(cfg, FILL_MODEL) == before


async def test_over_budget_the_buyback_monitor_reads_only_the_bots_own_graduations(meter, monkeypatch):
    from memebot.strategy.buyback_watch import BuybackWatch

    class DueStore:
        def buyback_due(self, after, before):
            return [("OWN", 1.0), ("OTHER", 2.0)]
    bw = BuybackWatch(DueStore(), rpc=None, per_hour=12)
    assert [m for m, _ in bw._pick(1000.0, {"OWN"})] == ["OWN", "OTHER"]
    bw = BuybackWatch(DueStore(), rpc=None, per_hour=12)
    meter.tight = True
    assert [m for m, _ in bw._pick(1000.0, {"OWN"})] == ["OWN"]


async def test_over_budget_the_insider_watch_reads_once_a_minute_but_the_selling_alarm_and_exits_dont_slow(meter):
    from .test_boost import boost_engine

    eng = boost_engine([10.0] * 20)
    assert await eng.boost_once() == 1                # a coin held on the curve, for the exits below
    reads = []

    class Alarm:
        share = 0.1
        watches = {"M": SimpleNamespace(armed_at=eng.clock.now())}

        async def check(self, mint):
            reads.append(mint)
            return None

    class Curves:
        async def curve_prices(self, mints):
            reads.append("curve")
            return {}
    eng.insider_alarm, eng.pool_prices = Alarm(), Curves()

    async def polls(n):
        reads.clear()
        for _ in range(n):
            await eng.insider_alarm_once()
            eng.clock.advance(10)
        return reads.count("M")
    assert await polls(6) == 6                        # every 10 s
    meter.tight = True
    assert await polls(6) == 1                        # watch mode, over budget: once a minute
    eng.cfg.strategies.boost.insider_alarm = True
    assert await polls(6) == 6                        # the alarm that sells keeps its pace
    # the reads that price held coins never slow down
    assert len(eng.portfolio.open_positions()) == 1
    eng.sol_price = 150.0
    reads.clear()
    for _ in range(3):
        await eng.fast_exits_once()
        eng.clock.advance(2)
    assert reads.count("curve") == 3


async def test_the_simulated_bot_counts_its_requests_where_the_study_says():
    """research/rpc_budget_study.py: a simulated hour of the paper BOOST bot on fakes, counted by the meter."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "research"))
    import rpc_budget_study as study

    res = await study.run_sim(days=1 / 24, triggers=1200, grads=600, seed=3)
    feats = {f for f, _, _ in res["by_feature"]}
    assert {"boost", "_scan_curves", "shadow.holders_at_trigger", "buyback_watch"} <= feats
    assert res["counts"][("pumpfun:scan", "GET /coins/boards/graduating")] == 720   # one board read every 5 s
    rpc = sum(n for (c, m), n in res["counts"].items() if c.startswith("rpc"))
    # every RPC method it uses costs 1 Helius credit, but the chain tape's full transactions (Nov 6: 10 credits per
    # 100 returned, counted by data/chain_tape.py on top of the call), which the study wires since Nov 8
    over = {(c, m) for (c, m), v in res["billed"].items() if v != res["counts"][(c, m)]}
    assert all(m == "getTransactionsForAddress" for _, m in over) and res["credits"] >= rpc
    assert usage.METER is not None and http_mod.METER is usage.METER   # the study puts the process's meter back
