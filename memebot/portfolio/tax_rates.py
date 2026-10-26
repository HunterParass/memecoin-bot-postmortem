"""SOL/CAD at a transaction's time, for `memebot tax-export` (research/TAX_CANADA_OCT26.md).

General information, not tax advice. The CRA accepts a reasonable valuation method used consistently, such as an
average of high/low/open/close values on a high-volume exchange ("Valuing your crypto-assets", 2025-11-10), and a
USD amount is converted at the Bank of Canada's rate for its day, or the closest preceding day with one (Income Tax
Act s.261(1) "relevant spot rate", s.261(2)(b)). So a rate here is SOL/USD x USD/CAD:

  coinbase (default)  SOL/USD from Coinbase Exchange's public hourly candles (no API key): the average of the
                      hour's open, high, low and close
  fill                the SOL/USD the bot recorded at each fill (Jupiter's price)

and the Bank of Canada's daily average USD/CAD (Valet API, series FXUSDCAD) for the transaction's local day. Both
tables are cached in the journal (kv), so a later export works offline and gives the same numbers. A source is
anything with load() and price() (SolUsdSource), so another exchange can be added without touching the ledger.
"""

from __future__ import annotations

import datetime as dt
import time
from dataclasses import dataclass
from typing import Callable, Iterable, Protocol

BOC_URL = "https://www.bankofcanada.ca/valet/observations/FXUSDCAD/json"
COINBASE_URL = "https://api.exchange.coinbase.com/products/SOL-USD/candles"
FX_KEY = "fx_usdcad"                  # journal kv: {"YYYY-MM-DD": USD/CAD}
SOL_KEY = "sol_usd_1h_coinbase"       # journal kv: {"<hour start, epoch s>": SOL/USD or null (no candle)}
FX_LOOKBACK_DAYS = 10                 # enough to reach the last published rate before a long weekend
HOUR = 3600
CANDLES_PER_CALL = 300                # Coinbase's most candles a request
NEAREST_HOURS = 3                     # an hour without a candle (no trades on Coinbase): the nearest within 3 h


def fetch_boc(start: str, end: str) -> dict[str, float]:
    """Bank of Canada daily USD/CAD between two ISO dates: {"YYYY-MM-DD": rate}."""
    import httpx

    r = httpx.get(BOC_URL, params={"start_date": start, "end_date": end}, timeout=30.0)
    r.raise_for_status()
    out = {}
    for o in r.json().get("observations") or []:
        try:
            out[o["d"]] = float(o["FXUSDCAD"]["v"])
        except (KeyError, TypeError, ValueError):
            continue
    return out


def _shift(day: str, n: int) -> str:
    return (dt.date.fromisoformat(day) + dt.timedelta(days=n)).isoformat()


def usdcad_for(days: Iterable[str], cache: dict[str, float],
               fetch: Callable[[str, str], dict[str, float]] | None) -> dict[str, float | None]:
    """USD/CAD for each ISO day: the Bank's rate that day, or the last one published before it. Fetches what the
    cache lacks (unless `fetch` is None) and adds it to `cache`."""
    need = sorted(set(days))
    if not need:
        return {}

    def lookup(d: str) -> float | None:
        pub = [k for k in cache if _shift(d, -FX_LOOKBACK_DAYS) <= k <= d]
        return cache[max(pub)] if pub else None

    missing = [d for d in need if lookup(d) is None]
    if missing and fetch is not None:
        cache.update(fetch(_shift(missing[0], -FX_LOOKBACK_DAYS), missing[-1]))
    return {d: lookup(d) for d in need}


def _iso(ts: int) -> str:
    return dt.datetime.fromtimestamp(ts, dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def fetch_coinbase(start: int, end: int) -> dict[int, float]:
    """SOL/USD for each hour from `start` to `end` (hour starts, epoch s, inclusive) on Coinbase Exchange: the average
    of the hour's open, high, low and close. Public candles, no API key; at most 300 hours a request."""
    import httpx

    out: dict[int, float] = {}
    with httpx.Client(timeout=30.0, headers={"User-Agent": "memebot-tax-export"}) as client:
        t = start
        while t <= end:
            stop = min(end, t + (CANDLES_PER_CALL - 1) * HOUR)
            r = client.get(COINBASE_URL, params={"granularity": HOUR, "start": _iso(t), "end": _iso(stop)})
            r.raise_for_status()
            for row in r.json():   # [time, low, high, open, close, volume]
                try:
                    out[int(row[0])] = (float(row[1]) + float(row[2]) + float(row[3]) + float(row[4])) / 4
                except (TypeError, ValueError, IndexError):
                    continue
            t = stop + HOUR
            if t <= end:
                time.sleep(0.2)   # well under the public limit (10 requests a second)
    return out


class SolUsdSource(Protocol):
    name: str

    def load(self, times: Iterable[float]) -> None: ...   # fetch what its cache lacks; may raise (offline)

    def price(self, ts: float) -> float | None: ...


class CoinbaseHourly:
    """SOL/USD for the hour a transaction happened in, from Coinbase Exchange, cached by hour."""
    name = "Coinbase SOL-USD 1h (OHLC average)"

    def __init__(self, cache: dict, fetch: Callable[[int, int], dict[int, float]] | None = fetch_coinbase,
                 now: Callable[[], float] = time.time) -> None:
        self.cache = cache   # str(hour) -> price, or None once fetched and found without a candle
        self.fetch = fetch
        self.now = now
        self.recent: dict[int, float] = {}   # hours not over yet: used, never cached (their candle can still move)

    def load(self, times: Iterable[float]) -> None:
        if self.fetch is None:
            return
        this_hour = int(self.now()) // HOUR * HOUR
        final_until = this_hour - HOUR
        missing = sorted({int(t) // HOUR * HOUR for t in times} - {int(k) for k in self.cache})
        i = 0
        while i < len(missing) and missing[i] <= this_hour:   # one request: 300 hours from the first one missing
            start = missing[i]
            end = min(start + (CANDLES_PER_CALL - 1) * HOUR, this_hour)
            got = self.fetch(start, end)
            for h in range(start, end + HOUR, HOUR):
                if h <= final_until:
                    self.cache[str(h)] = got.get(h)
                elif h in got:
                    self.recent[h] = got[h]
            while i < len(missing) and missing[i] <= end:
                i += 1

    def price(self, ts: float) -> float | None:
        h = int(ts) // HOUR * HOUR
        for k in sorted(range(-NEAREST_HOURS, NEAREST_HOURS + 1), key=abs):
            px = self.cache.get(str(h + k * HOUR)) or self.recent.get(h + k * HOUR)
            if px:
                return float(px)
        return None


class BocDaily:
    """The Bank of Canada's daily USD/CAD (the closest preceding published day), cached by day."""
    name = "Bank of Canada daily USD/CAD"

    def __init__(self, cache: dict, fetch: Callable[[str, str], dict[str, float]] | None = fetch_boc) -> None:
        self.cache = cache
        self.fetch = fetch
        self.rates: dict[str, float | None] = {}

    def load(self, days: Iterable[str]) -> None:
        days = list(days)
        try:
            self.rates.update(usdcad_for(days, self.cache, self.fetch))
        except Exception:   # no network: what's cached
            self.rates.update(usdcad_for(days, self.cache, None))
            raise

    def rate(self, day: str) -> float | None:
        if day not in self.rates:
            self.rates.update(usdcad_for([day], self.cache, None))
        return self.rates.get(day)


@dataclass
class Rate:
    sol_usd: float | None
    usd_cad: float | None
    source: str

    @property
    def sol_cad(self) -> float | None:
        return self.sol_usd * self.usd_cad if self.sol_usd and self.usd_cad else None


class Rates:
    """SOL/CAD and USD/CAD at given times: `sol` (None: the fill's own price) x `fx`, by the local day `day_of`."""

    def __init__(self, sol: SolUsdSource | None, fx: BocDaily, day_of: Callable[[float], str]) -> None:
        self.sol, self.fx, self.day_of = sol, fx, day_of
        self.errors: list[str] = []
        self.fallbacks = 0   # rows priced from the fill's own price because the exchange had none

    def load(self, times: list[float]) -> None:
        """Fetch what the caches lack for these times; a source that can't be reached is noted, not fatal."""
        if self.sol is not None:
            try:
                self.sol.load(times)
            except Exception as exc:
                self.errors.append(f"{self.sol.name}: {exc}")
        try:
            self.fx.load(self.day_of(t) for t in times)
        except Exception as exc:
            self.errors.append(f"{self.fx.name}: {exc}")

    def at(self, ts: float, fill_sol_usd: float | None = None) -> Rate:
        uc = self.fx.rate(self.day_of(ts))
        if self.sol is None:
            return Rate(fill_sol_usd, uc, "fill x BoC")
        px = self.sol.price(ts)
        if px is None and fill_sol_usd:
            self.fallbacks += 1   # mixed sources are flagged in the summary: run it online for one source
            return Rate(fill_sol_usd, uc, "fill x BoC (no exchange price)")
        return Rate(px, uc, "coinbase x BoC")
