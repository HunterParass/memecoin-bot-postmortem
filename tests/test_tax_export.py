"""`memebot tax-export` (Ideas #260; research/TAX_CANADA_OCT26.md): the journal's real trades as a Canadian tax ledger,
business or capital, each leg valued in CAD. No network: the rate sources are faked."""

import argparse
import csv
import datetime as dt

import pytest

from memebot.constants import SOL_MINT, USDC_MINT
from memebot.models import Fill, Side
from memebot.portfolio import tax, tax_rates
from memebot.portfolio.store import Store
from memebot.portfolio.tax_rates import BocDaily, CoinbaseHourly, Rates

UTC = dt.timezone.utc
ET = dt.timezone(dt.timedelta(hours=-5))   # a fixed zone: the tests don't depend on this machine's
LATER = dt.datetime(2028, 6, 1, tzinfo=UTC).timestamp()   # "now": every 30-day window and year end is over


def ts(when: str) -> float:
    return dt.datetime.fromisoformat(when).replace(tzinfo=UTC).timestamp()


def fx_every_day(rate: float):
    def fetch(start, end):
        d0, d1 = dt.date.fromisoformat(start), dt.date.fromisoformat(end)
        return {(d0 + dt.timedelta(n)).isoformat(): rate for n in range((d1 - d0).days + 1)}
    return fetch


def rates(sol_cad, tz=UTC, usdcad=1.5) -> Rates:
    """SOL/CAD from `sol_cad(t)` (a number or a function of the time), USD/CAD constant."""
    class Src:
        name = "fake exchange"

        def load(self, times):
            pass

        def price(self, t):
            return (sol_cad(t) if callable(sol_cad) else sol_cad) / usdcad
    return Rates(Src(), BocDaily({}, fx_every_day(usdcad)), tax.local_day(tz))


def buy(store, when, mint, sol, units, fee=0.001, sig=None, pos=None, simulated=False):
    store.trade(when, pos, mint[:3], "boost", Fill(True, Side.BUY, mint, sol_amount=sol, token_amount=units,
                fees_sol=fee, signature=sig or f"b{when}", simulated=simulated), "buy", sol_usd=100.0)


def sell(store, when, mint, sol, units, fee=0.001, sig=None, pos="P", simulated=False):
    store.trade(when, pos, mint[:3], "boost", Fill(True, Side.SELL, mint, sol_amount=sol, token_amount=units,
                fees_sol=fee, signature=sig or f"s{when}", simulated=simulated), "sell", sol_usd=100.0)


def failed(store, when, mint, fee, side=Side.SELL):
    store.trade(when, "P", mint[:3], "boost", Fill(False, side, mint, fees_sol=fee, signature=f"f{when}",
                error="tx error: slippage"), "sell")


def position(store, pid, mint, opened, closed=None):
    store.conn.execute("INSERT INTO positions(id, mint, opened_at, closed_at, status) VALUES (?,?,?,?,?)",
                       (pid, mint, opened, closed, "closed" if closed else "open"))
    store.conn.commit()


def legs(ex, asset=None, leg=None):
    return [r for r in ex.rows if (asset is None or r["asset"] == asset) and (leg is None or r["leg"] == leg)]


# ------------------------------------------------------------------ rates


def test_usdcad_takes_the_last_published_day_and_caches():
    calls, cache = [], {}
    rates_ = {"2026-09-28": 1.40, "2026-10-01": 1.42, "2026-10-02": 1.43, "2026-10-05": 1.45}

    def fetch(start, end):
        calls.append((start, end))
        return {d: r for d, r in rates_.items() if start <= d <= end}
    got = tax_rates.usdcad_for(["2026-10-03", "2026-10-04", "2026-10-05"], cache, fetch)
    assert got == {"2026-10-03": 1.43, "2026-10-04": 1.43, "2026-10-05": 1.45}   # the weekend: Friday's rate
    assert len(calls) == 1 and calls[0][0] == "2026-09-23"                       # fetched from 10 days before
    assert tax_rates.usdcad_for(["2026-10-04"], cache, None) == {"2026-10-04": 1.43}   # offline: the cache
    assert tax_rates.usdcad_for(["2026-12-31"], cache, None) == {"2026-12-31": None}   # nothing within 10 days


def test_coinbase_hours_fetched_300_at_a_time_cached_and_the_running_hour_not_kept():
    t0 = ts("2026-03-01T00:00:00")
    calls = []

    def fetch(start, end):
        calls.append((start, end))
        return {h: 100.0 + (h - t0) / 3600 for h in range(int(start), int(end) + 1, 3600) if h != t0 + 5 * 3600}
    cache = {}
    src = CoinbaseHourly(cache, fetch, now=lambda: t0 + 400 * 3600 + 1800)   # half-way through hour 400
    times = [t0 + 600, t0 + 5 * 3600 + 60, t0 + 10 * 3600, t0 + 400 * 3600 + 100]
    src.load(times)
    assert calls == [(t0, t0 + 299 * 3600), (t0 + 400 * 3600, t0 + 400 * 3600)]   # two requests, clipped to now
    assert src.price(t0 + 600) == 100.0 and src.price(t0 + 10 * 3600) == 110.0
    assert src.price(t0 + 5 * 3600 + 60) == 104.0          # no candle that hour: the nearest one
    assert cache[str(int(t0 + 5 * 3600))] is None           # remembered as checked, not fetched again
    assert str(int(t0 + 400 * 3600)) not in cache and src.price(t0 + 400 * 3600 + 100) == 500.0   # still running
    CoinbaseHourly(cache, fetch, now=lambda: t0 + 400 * 3600 + 1800).load(times[:3])
    assert len(calls) == 2                                  # all cached: no request
    offline = CoinbaseHourly(dict(cache), None)
    offline.load([t0 + 900 * 3600])
    assert offline.price(t0 + 900 * 3600) is None and offline.price(t0) == 100.0


def test_fetch_coinbase_averages_the_hour_and_asks_300_hours_a_request(monkeypatch):
    import httpx

    asked = []

    class Resp:
        def __init__(self, rows):
            self.rows = rows

        def raise_for_status(self):
            pass

        def json(self):
            return self.rows

    class Client:
        def __init__(self, **kw):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *a):
            pass

        def get(self, url, params):
            asked.append(params)
            return Resp([[1767225600, 98.0, 106.0, 100.0, 104.0, 1.0]])   # time, low, high, open, close, volume
    monkeypatch.setattr(httpx, "Client", Client)
    monkeypatch.setattr(tax_rates.time, "sleep", lambda s: None)
    got = tax_rates.fetch_coinbase(1767225600, 1767225600 + 399 * 3600)
    assert got == {1767225600: 102.0}
    assert len(asked) == 2 and asked[0]["granularity"] == 3600 and asked[0]["start"] == "2026-01-01T00:00:00Z"
    assert asked[0]["end"] == "2026-01-13T11:00:00Z" and asked[1]["start"] == "2026-01-13T12:00:00Z"


def test_fill_prices_value_every_leg_sol_from_outside_too(tmp_path):
    store = Store(tmp_path / "j.db")
    buy(store, ts("2026-03-01T12:00:00"), "AAAmint", 0.1, 1000)   # the bot recorded SOL at 100 USD
    sell(store, ts("2026-03-01T12:05:00"), "AAAmint", 0.12, 1000)
    fill = Rates(None, BocDaily({}, fx_every_day(1.4)), tax.local_day(UTC))
    ex = tax.build(store, 2026, "business", rates=fill, tz=UTC, now=LATER)
    outside = legs(ex, "SOL", "outside")[0]
    assert outside["value_cad"] == pytest.approx(14.0) and outside["rate_source"] == "fill x BoC"
    assert legs(ex, "SOL", "dispose")[0]["gain_cad"] == pytest.approx(0.0)   # spent at what it was worth
    assert ex.totals[2026].missing == 0 and ex.source == "fill"


def test_rates_fall_back_to_the_fill_price_and_say_so():
    class Empty:
        name = "empty"

        def load(self, times):
            raise RuntimeError("unreachable")

        def price(self, t):
            return None
    r = Rates(Empty(), BocDaily({"2026-03-01": 1.4}, None), tax.local_day(UTC))
    r.load([ts("2026-03-01T12:00:00")])
    rate = r.at(ts("2026-03-01T12:00:00"), 120.0)
    assert rate.sol_cad == pytest.approx(168.0) and "no exchange price" in rate.source
    assert r.fallbacks == 1 and "unreachable" in r.errors[0]
    assert r.at(ts("2026-03-01T12:00:00")).sol_cad is None   # no fill price either: no rate


# ------------------------------------------------------------------ capital


def test_capital_every_swap_is_two_legs_at_the_average_cost(tmp_path):
    store = Store(tmp_path / "j.db")
    buy(store, ts("2026-01-10T12:00:00"), "AAAmint", 0.1, 1000)
    buy(store, ts("2026-01-10T13:00:00"), "AAAmint", 0.2, 1000)
    sell(store, ts("2026-01-10T14:00:00"), "AAAmint", 0.1, 500)
    sell(store, ts("2026-01-10T15:00:00"), "AAAmint", 0.15, 1500)

    def price(t):   # SOL 150 CAD at the buys, 180 at the sales
        return 150.0 if t < ts("2026-01-10T13:30:00") else 180.0
    ex = tax.build(store, 2026, "capital", rates=rates(price), tz=UTC, sol_cost=140.0, now=LATER)
    coin = legs(ex, "AAA")
    assert [r["leg"] for r in coin][:4] == ["acquire", "acquire", "dispose", "dispose"]
    assert coin[0]["value_cad"] == pytest.approx(15.0) and coin[1]["value_cad"] == pytest.approx(30.0)
    s1, s2 = coin[2], coin[3]
    assert s1["value_cad"] == pytest.approx(18.0) and s1["cost_cad"] == pytest.approx(45.0 * 500 / 2000)   # s.47
    assert s1["gain_cad"] == pytest.approx(6.75) and s2["gain_cad"] == pytest.approx(27.0 - 33.75)
    assert s2["denied_loss_cad"] == "" and s2["units_held_after"] == 0   # nothing held 30 days later: allowed
    sol = legs(ex, "SOL")
    outside = [r for r in sol if r["leg"] == "outside"]
    assert [r["units"] for r in outside] == [0.1, 0.2] and outside[0]["value_cad"] == pytest.approx(14.0)
    disposals = [r for r in sol if r["leg"] == "dispose"]
    assert [r["gain_cad"] for r in disposals] == [pytest.approx(1.0), pytest.approx(2.0)]   # 150 a SOL vs 140
    t = ex.totals[2026]
    assert t.net("capital") == pytest.approx(3.0) and t.by_group["coins"] == pytest.approx(0.0)
    lines = "\n".join(tax.summary_lines(ex, False, 140.0))
    assert "Taxable capital gain (half): 1.50 CAD" in lines and "at 140.00 CAD a SOL" in lines
    assert "ALL the SOL you own" in lines and "not tax advice" in lines


def test_capital_superficial_loss_on_sol_is_denied_and_added_to_its_cost(tmp_path):
    store = Store(tmp_path / "j.db")
    buy(store, ts("2026-02-01T12:00:00"), "BBBmint", 0.1, 1000)
    sell(store, ts("2026-02-01T12:10:00"), "BBBmint", 0.12, 1000)
    ex = tax.build(store, 2026, "capital", rates=rates(150.0), tz=UTC, sol_cost=200.0, now=LATER)
    [d] = legs(ex, "SOL", "dispose")
    assert d["gain_cad"] == pytest.approx(-5.0)                # 0.1 SOL that cost 20 CAD, spent at 15
    assert d["denied_loss_cad"] == pytest.approx(5.0)          # SOL rebought within 30 days and still held
    assert d["cost_held_after_cad"] == pytest.approx(5.0)      # s.53(1)(f): onto the SOL held next
    [a] = legs(ex, "SOL", "acquire")
    assert a["cost_held_after_cad"] == pytest.approx(5.0 + 18.0)
    assert ex.totals[2026].net("capital") == pytest.approx(0.0 + 0.0 + 3.0)   # the coin's +3 CAD only
    # the same journal as a business: no superficial-loss rule
    biz = tax.build(store, 2026, "business", rates=rates(150.0), tz=UTC, sol_cost=200.0, now=LATER)
    [d] = legs(biz, "SOL", "dispose")
    assert d["denied_loss_cad"] == "" and biz.totals[2026].gains + biz.totals[2026].losses == pytest.approx(-2.0)


def test_capital_superficial_share_when_fewer_are_held_and_the_open_window(tmp_path):
    store = Store(tmp_path / "j.db")
    buy(store, ts("2026-03-01T12:00:00"), "CCCmint", 0.1, 1000)
    sell(store, ts("2026-03-02T12:00:00"), "CCCmint", 0.05, 1000)    # a loss of 7.50 CAD
    buy(store, ts("2026-03-10T12:00:00"), "CCCmint", 0.03, 400)      # 400 rebought within 30 days, still held
    position(store, "P2", "CCCmint", ts("2026-03-10T12:00:00"))
    ex = tax.build(store, 2026, "capital", rates=rates(150.0), tz=UTC, sol_cost=150.0, now=LATER)
    loss = [r for r in legs(ex, "CCC", "dispose")][0]
    assert loss["gain_cad"] == pytest.approx(-7.5)
    assert loss["denied_loss_cad"] == pytest.approx(7.5 * 400 / 1000)   # min(1000 sold, 1400 bought, 400 held)
    rebuy = legs(ex, "CCC", "acquire")[-1]
    assert rebuy["cost_held_after_cad"] == pytest.approx(3.0 + 4.5)      # its cost, plus the denied part
    assert ex.open_windows == 0
    early = tax.build(store, 2026, "capital", rates=rates(150.0), tz=UTC, sol_cost=150.0,
                      now=ts("2026-03-12T00:00:00"))
    assert early.open_windows == 1
    assert "less than 30 days old" in "\n".join(tax.summary_lines(early, False))


# ------------------------------------------------------------------ business


def test_business_fees_are_expenses_and_year_end_is_lower_of_cost_and_market(tmp_path):
    store = Store(tmp_path / "j.db")
    buy(store, ts("2026-03-01T12:00:00"), "DDDmint", 0.1, 1000)
    sell(store, ts("2026-03-01T12:05:00"), "DDDmint", 0.2, 1000)
    failed(store, ts("2026-03-02T12:00:00"), "DDDmint", 0.001)
    buy(store, ts("2026-12-30T12:00:00"), "FFFmint", 0.05, 500)           # still open at year end
    position(store, "PF", "FFFmint", ts("2026-12-30T12:00:00"))
    buy(store, ts("2026-12-30T13:00:00"), "GGGmint", 0.04, 1000)
    sell(store, ts("2026-12-30T13:05:00"), "GGGmint", 0.03, 900)          # 100 left over after the close
    position(store, "PG", "GGGmint", ts("2026-12-30T13:00:00"), ts("2026-12-30T13:05:00"))
    buy(store, ts("2027-01-05T12:00:00"), "HHHmint", 0.1, 1000)

    def price(t):
        return 150.0 if t < ts("2026-12-31T00:00:00") else 100.0
    ex = tax.build(store, 2026, "business", rates=rates(price), tz=UTC, sol_cost=150.0, now=LATER)
    [fee] = legs(ex, "SOL", "fee")
    assert fee["expense_cad"] == pytest.approx(0.15) and fee["gain_cad"] == pytest.approx(0.0)
    ends = {r["asset"]: r for r in legs(ex, leg="year-end")}
    assert set(ends) == {"SOL", "FFF", "GGG"}
    sol = ends["SOL"]
    held = 0.2 - 0.001 - 0.05 - 0.04 + 0.03
    assert sol["units"] == pytest.approx(held) and sol["value_cad"] == pytest.approx(held * 100)
    assert sol["gain_cad"] == pytest.approx(held * 100 - sol["cost_cad"])   # written down to market
    assert ends["FFF"]["gain_cad"] == 0 and "open position" in ends["FFF"]["note"]   # no value known: at cost
    assert ends["GGG"]["value_cad"] == 0 and ends["GGG"]["gain_cad"] == pytest.approx(-6.0 * 100 / 1000)
    t = ex.totals[2026]
    # DDD +15; GGG: 900 of 1000 sold for 4.50 that cost 5.40; the failed fee 0.15; SOL 0.139 written down from
    # 20.85 to 13.90 and GGG's 100 left over from 0.60 to nil
    assert t.inventory == pytest.approx(-6.95 - 0.6) and t.expenses == pytest.approx(0.15)
    assert t.net("business") == pytest.approx(15.0 - 0.9 - 0.15 - 7.55)
    lines = "\n".join(tax.summary_lines(ex, False))
    assert "all of it taxable (T2125)" in lines and "CPP" in lines
    # s.10(2): 2027 starts from the written-down value, so a SOL spent at 100 has no gain
    nxt = tax.build(store, 2027, "business", rates=rates(price), tz=UTC, sol_cost=150.0, now=LATER)
    [d] = legs(nxt, "SOL", "dispose")
    assert d["cost_cad"] == pytest.approx(10.0) and d["gain_cad"] == pytest.approx(0.0)
    # at market (Reg. 1801): a rise is booked too
    up = tax.build(store, 2026, "business", inventory="fmv", rates=rates(lambda t: 150.0 if t < ts(
        "2026-12-31T00:00:00") else 200.0), tz=UTC, sol_cost=150.0, now=LATER)
    assert {r["asset"]: r for r in legs(up, leg="year-end")}["SOL"]["gain_cad"] > 0


def test_a_flat_market_business_income_is_the_sol_the_bot_made(tmp_path):
    store = Store(tmp_path / "j.db")
    buy(store, ts("2026-05-01T12:00:00"), "AAAmint", 0.05, 1000)
    sell(store, ts("2026-05-01T12:07:00"), "AAAmint", 0.06, 1000)
    failed(store, ts("2026-05-01T12:08:00"), "AAAmint", 0.0001, Side.BUY)
    buy(store, ts("2026-05-01T13:00:00"), "BBBmint", 0.05, 800)
    sell(store, ts("2026-05-01T13:09:00"), "BBBmint", 0.04, 800)
    ex = tax.build(store, 2026, "business", rates=rates(200.0), tz=UTC, now=LATER)
    assert ex.totals[2026].net("business") == pytest.approx((0.06 - 0.05 - 0.0001 + 0.04 - 0.05) * 200)
    assert len(ex.rows) == 2 * 4 + 1 + 1 + 1   # 4 swaps of two legs, the fee, SOL from outside, the year end
    assert "market value when first spent" in "\n".join(tax.summary_lines(ex, False))


# ------------------------------------------------------------------ journal reading


def test_paper_left_out_unless_asked_and_block_times_used(tmp_path):
    store = Store(tmp_path / "j.db")
    buy(store, ts("2026-04-01T12:00:00"), "AAAmint", 0.05, 1000, simulated=True)
    sell(store, ts("2026-04-01T12:05:00"), "AAAmint", 0.06, 1000, simulated=True)
    buy(store, ts("2026-04-02T12:00:00"), "BBBmint", 0.05, 1000, sig="REAL1")
    store.conn.execute("INSERT INTO order_attempts(ts, side, mint, signature, block_time, fee_lamports, "
                       "priority_fee_lamports) VALUES (?,?,?,?,?,?,?)",
                       (ts("2026-04-02T12:00:00"), "buy", "BBBmint", "REAL1", ts("2026-04-02T12:00:07"), 105000,
                        100000))
    store.conn.commit()
    ex = tax.build(store, 2026, "business", rates=rates(150.0), tz=UTC, now=LATER)
    assert {r["asset"] for r in ex.rows} == {"SOL", "BBB"} and "paper" not in ex.rows[0]
    assert legs(ex, "BBB")[0]["time_utc"] == "2026-04-02 12:00:07"   # the chain's own time
    marked = tax.build(store, 2026, "business", True, rates=rates(150.0), tz=UTC, now=LATER)
    assert {r["paper"] for r in legs(marked, "AAA")} == {"yes"} and ex.txs == 1 and marked.txs == 3
    assert "PAPER TRADES INCLUDED" in tax.summary_lines(marked, True)[0]


def test_sweeps_dispose_of_sol_for_usdc(tmp_path):
    store = Store(tmp_path / "j.db")
    sell(store, ts("2026-06-01T12:00:00"), "AAAmint", 0.5, 1000)
    store.conn.execute("INSERT INTO vault_sweeps(ts, sol_amount, usd_amount, signature, simulated) "
                       "VALUES (?,?,?,?,0)", (ts("2026-06-01T13:00:00"), 0.2, 20.0, "SW1"))
    store.conn.execute("INSERT INTO order_attempts(ts, side, mint, signature, fee_lamports) VALUES (?,?,?,?,?)",
                       (ts("2026-06-01T13:00:00"), "buy", USDC_MINT, "SW1", 10000))
    store.conn.commit()
    ex = tax.build(store, 2026, "capital", rates=rates(150.0), tz=UTC, now=LATER)
    sweep = [r for r in ex.rows if r["order"] == "profit sweep"]
    assert [(r["leg"], r["asset"]) for r in sweep] == [("dispose", "SOL"), ("acquire", "USDC")]
    assert sweep[0]["units"] == pytest.approx(0.20001) and sweep[1]["units"] == 20.0
    [k] = [k for k in ex.koinly if k["Received Currency"] == "USDC"]
    assert k["Sent Amount"] == pytest.approx(0.2) and k["Fee Amount"] == pytest.approx(0.00001)
    ends = {r["asset"]: r for r in legs(ex, leg="year-end")}
    assert ends["USDC"]["value_cad"] == pytest.approx(20.0 * 1.5)   # at the Bank's USD/CAD


def test_the_tax_year_is_local(tmp_path):
    store = Store(tmp_path / "j.db")
    buy(store, ts("2027-01-01T03:00:00"), "AAAmint", 0.05, 1000)   # Dec 31, 10 pm in Toronto (UTC-5)
    seen = []
    r = rates(150.0, tz=ET)
    real_at = r.at

    def at(t, fill=None):
        seen.append(r.day_of(t))
        return real_at(t, fill)
    r.at = at
    ex = tax.build(store, 2026, "business", rates=r, tz=ET, now=LATER)
    assert ex.txs == 1 and ex.rows[0]["date"] == "2026-12-31 22:00:00" and "2026-12-31" in seen
    assert tax.build(store, 2027, "business", rates=rates(150.0, tz=ET), tz=ET, now=LATER).txs == 0


def test_koinly_rows_are_gross_with_the_fee_apart_and_balance_to_the_journal(tmp_path):
    store = Store(tmp_path / "j.db")
    buy(store, ts("2026-07-01T12:00:00"), "AAAmint", 0.05, 1000, fee=0.0007)
    sell(store, ts("2026-07-01T12:05:00"), "AAAmint", 0.06, 1000, fee=0.0008)
    failed(store, ts("2026-07-01T12:06:00"), "AAAmint", 0.0001)
    store.trade(ts("2026-07-01T12:07:00"), "P", "B:B,", "boost", Fill(True, Side.BUY, "BBBmint", sol_amount=0.02,
                token_amount=5.0, fees_sol=0.0005, signature="x"), "buy")
    ex = tax.build(store, 2026, "business", rates=rates(150.0), tz=UTC, now=LATER)
    b, s, f, b2 = ex.koinly
    assert (b["Sent Amount"], b["Sent Currency"], b["Fee Amount"]) == (pytest.approx(0.0493), "SOL", 0.0007)
    assert b["Received Currency"] == "AAA:AAAmint" and b["Net Worth Currency"] == "CAD"
    assert s["Received Amount"] == pytest.approx(0.0608) and s["Fee Amount"] == pytest.approx(0.0008)
    assert f["Tag"] == "cost" and f["Sent Amount"] == 0.0001 and f["Fee Amount"] == ""
    assert b2["Received Currency"] == "BB:BBBmint"              # separators taken out of the symbol
    sol = sum(_n(k["Received Amount"]) if k["Received Currency"] == "SOL" else 0 for k in ex.koinly) \
        - sum(_n(k["Sent Amount"]) if k["Sent Currency"] == "SOL" else 0 for k in ex.koinly) \
        - sum(_n(k["Fee Amount"]) for k in ex.koinly if k["Fee Currency"] == "SOL")
    assert sol == pytest.approx(-0.05 + 0.06 - 0.0001 - 0.02)   # the wallet's SOL change


def _n(x):
    return float(x) if x != "" else 0.0


# ------------------------------------------------------------------ the command


def test_command_writes_the_ledger_koinly_and_summary_offline_from_the_cache(tmp_path, capsys):
    from memebot.cli import cmd_tax_export

    db = tmp_path / "j.db"
    store = Store(db)
    t1, t2 = ts("2026-10-02T12:00:00"), ts("2026-10-03T12:00:00")
    buy(store, t1, "AAAmint", 0.05, 1000, sig="S1")
    sell(store, t2, "AAAmint", 0.06, 1000, sig="S2")
    store.kv_set(tax_rates.FX_KEY, {"2026-10-02": 1.43})          # Saturday the 3rd takes Friday's rate
    store.kv_set(tax_rates.SOL_KEY, {str(int(t1)): 150.0, str(int(t2)): 160.0})
    store.close()
    cfg = tmp_path / "config.yaml"
    cfg.write_text("mode: paper\n", encoding="utf-8")

    def run(**kw):
        a = dict(config=str(cfg), db=str(db), year=2026, out=None, method="capital", inventory="lcm",
                 rates="coinbase", sol_cost=None, tz="UTC", include_paper=False, offline=True)
        a.update(kw)
        return cmd_tax_export(argparse.Namespace(**a))
    assert run(out=str(tmp_path / "t26.csv")) == 0
    rows = list(csv.DictReader((tmp_path / "t26.csv").open(encoding="utf-8-sig")))
    assert [r["leg"] for r in rows] == ["outside", "dispose", "acquire", "dispose", "acquire"]
    assert float(rows[3]["value_cad"]) == pytest.approx(0.06 * 160 * 1.43, abs=1e-3)
    assert rows[3]["rate_source"] == "coinbase x BoC" and rows[0]["mint"] == SOL_MINT
    kr = list(csv.DictReader((tmp_path / "t26_koinly.csv").open(encoding="utf-8-sig")))
    assert [k["TxHash"] for k in kr] == ["S1", "S2"] and list(kr[0])[:2] == ["Date", "Sent Amount"]
    text = (tmp_path / "t26_summary.txt").read_text(encoding="utf-8")
    assert "not tax advice" in text and "method: capital" in text and "INCOMPLETE" not in text
    assert "Wrote" in capsys.readouterr().out
    assert run(out=str(tmp_path / "folder"), method="business") == 0
    assert (tmp_path / "folder" / "ledger_business.csv").exists() and (tmp_path / "folder" / "koinly.csv").exists()
    # another year with nothing cached, offline: blank CAD cells and a note, no crash
    store = Store(db)
    buy(store, ts("2025-05-01T12:00:00"), "OLDmint", 0.05, 1000)
    store.close()
    assert run(year=2025, out=str(tmp_path / "t25.csv")) == 0
    text = (tmp_path / "t25_summary.txt").read_text(encoding="utf-8")
    assert "INCOMPLETE" in text
    assert run(tz="Not/AZone") == 2
