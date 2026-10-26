"""`memebot tax-export` (Ideas #260; research/TAX_CANADA_OCT26.md): the journal's real trades as a Canadian tax ledger.

General information, not tax advice: the numbers an accountant needs, under the treatment they choose.

Every swap is a disposition (CRA, "Reporting income from crypto-asset transactions"): a buy disposes of SOL and
acquires the coin, a sale disposes of the coin and acquires SOL, a profit sweep disposes of SOL for USDC, and a
failed order's fee disposes of SOL for a service. Each leg is valued in CAD at its time (tax_rates.py) from the SOL
side of the swap, and costed at the average cost of the identical units held (s.47 for capital property; average
cost for inventory). A buy's SOL includes its fees (a cost of acquiring the coin); a sale's is what it brought
after them (the wallet's SOL change). Refundable token-account rent isn't a disposition: it stays in an account the
wallet controls and comes back when the bot closes it; the close's fee is part of the buy's cost.

  business (default)  the likely treatment for a bot trading all day: the coins and the SOL are inventory, each
                      disposal's profit is income in full, a failed order's fee is an expense, and at each year end
                      what's held is valued at the lower of cost and market (s.10(1); --inventory fmv: all at market,
                      Reg. 1801), which is the next year's cost (s.10(2)). No superficial-loss rule (s.54 is for
                      capital property; s.18(14) only for adventures in the nature of trade).
  capital             capital property: a gain or loss per disposal, half of the year's net gain taxable (s.38);
                      a loss is denied in proportion when identical units were acquired within 30 days either side
                      and are still held 30 days after (s.54 "superficial loss", s.40(2)(g)(i)), and that part is
                      added to the cost of what's held (s.53(1)(f)): almost every loss on SOL, which the bot rebuys
                      all day. Failed orders' fees aren't deductible.

Files: the ledger (one row per leg, plus each year end's holdings with their cost), koinly.csv (Koinly's universal
import format, one row per transaction) and a summary with every year's totals. The journal doesn't see SOL coming
into or leaving the wallet: SOL spent beyond what the journal saw arrive is booked as "SOL from outside the journal",
at --sol-cost a SOL when given, else at its market value then (flagged).
"""

from __future__ import annotations

import bisect
import csv
import datetime as dt
import sqlite3
import time
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from ..constants import SOL_MINT, USDC_MINT
from .tax_rates import FX_KEY, SOL_KEY, BocDaily, CoinbaseHourly, Rates, fetch_boc, fetch_coinbase

LAMPORTS = 1e9
DAY = 86_400.0
SUPERFICIAL_WINDOW = 30 * DAY
SAME = 1e-9              # a disposal within this share of the units held takes all of them (float dust)
INCLUSION = 0.5          # s.38(a): half of a capital gain is taxable (the 2/3 proposal was cancelled in March 2025)
METHODS = ("business", "capital")


@dataclass
class Tx:
    """One journaled transaction: a landed buy or sale, a failed order (its fee only) or a profit sweep."""
    ts: float
    kind: str               # buy | sell | failed | sweep
    mint: str
    symbol: str
    sol: float              # SOL out (buy, sweep: fees included) or in (sell: after fees, may be negative)
    units: float            # the coin's units, or USDC for a sweep
    fee_sol: float          # network + priority fee (inside `sol` for a landed order; all a failed one cost)
    signature: str = ""
    position_id: str = ""
    strategy: str = ""
    side: str = ""          # the order's side (a failed order's too)
    paper: bool = False
    fill_sol_usd: float | None = None


@dataclass
class Leg:
    ts: float
    leg: str                # acquire | dispose | fee | outside | year-end
    asset: str              # mint
    symbol: str
    units: float
    tx: Tx | None = None
    note: str = ""
    fill_sol_usd: float | None = None   # a leg without a transaction (SOL from outside): the spend's fill price


@dataclass
class Pool:
    units: float = 0.0
    cost: float = 0.0       # CAD


@dataclass
class YearTotals:
    disposals: int = 0
    proceeds: float = 0.0
    cost: float = 0.0
    gains: float = 0.0
    losses: float = 0.0
    denied: float = 0.0     # the superficial part of the losses (capital)
    by_group: dict[str, float] = field(default_factory=lambda: defaultdict(float))
    failed: int = 0
    expenses: float = 0.0   # failed orders' fees
    inventory: float = 0.0  # year-end valuation (business)
    missing: int = 0        # legs without a rate

    def net(self, method: str) -> float:
        if method == "business":
            return self.gains + self.losses - self.expenses + self.inventory
        return self.gains + self.losses + self.denied


@dataclass
class Export:
    method: str
    year: int
    source: str = "coinbase"                                # where SOL/USD came from
    year_over: bool = True
    rows: list[dict] = field(default_factory=list)          # the year's ledger rows
    koinly: list[dict] = field(default_factory=list)        # the year's transactions in Koinly's format
    totals: dict[int, YearTotals] = field(default_factory=dict)
    notes: list[str] = field(default_factory=list)
    rate_errors: list[str] = field(default_factory=list)
    fallbacks: int = 0
    outside: list[tuple[float, float, bool]] = field(default_factory=list)   # (ts, SOL, cost given) per top-up
    open_windows: int = 0   # capital: losses whose 30 days after hadn't passed at export time
    txs: int = 0


def tz_of(name: str | None) -> dt.tzinfo | None:
    """A time zone by name: "local" (the computer's, the default), "UTC", or an IANA name (America/Toronto; on
    Windows that needs `pip install tzdata`). None means local."""
    if not name or name == "local":
        return None
    if name.upper() == "UTC":
        return dt.timezone.utc
    from zoneinfo import ZoneInfo

    return ZoneInfo(name)


def _local(ts: float, tz: dt.tzinfo | None) -> dt.datetime:
    return dt.datetime.fromtimestamp(ts, tz) if tz is not None else dt.datetime.fromtimestamp(ts).astimezone()


def year_end(year: int, tz: dt.tzinfo | None) -> float:
    """The first instant of `year` + 1 in the local time zone (a year's holdings are valued just before it)."""
    start = dt.datetime(year + 1, 1, 1, tzinfo=tz) if tz is not None else dt.datetime(year + 1, 1, 1).astimezone()
    return start.timestamp()


def _f(x) -> float:
    try:
        return float(x or 0.0)
    except (TypeError, ValueError):
        return 0.0


def load(store, include_paper: bool = False) -> list[Tx]:
    """The journal's transactions, oldest first. A trade's time is its block time when its order attempt recorded one
    (the chain's own clock), else the journal's."""
    paper = "" if include_paper else " AND COALESCE(simulated, 0) = 0"
    att: dict[str, sqlite3.Row] = {}
    try:   # since Oct 26: each order's block time and fee, by signature
        for a in store.query("SELECT signature, block_time, fee_lamports FROM order_attempts "
                             "WHERE signature IS NOT NULL ORDER BY id"):
            att[a["signature"]] = a
    except sqlite3.OperationalError:
        pass
    out: list[Tx] = []
    for r in store.query(f"SELECT * FROM trades WHERE 1=1{paper} ORDER BY ts, id"):
        a = att.get(r["signature"] or "")
        ts = float(a["block_time"]) if a is not None and a["block_time"] else float(r["ts"])
        fee = _f(r["fees_sol"])
        if r["success"]:
            kind = r["side"]
        elif fee > 0:
            kind = "failed"   # it landed with an error (or was dropped after paying): only its fee was spent
        else:
            continue          # never sent, expired, or of unknown outcome: no SOL moved
        out.append(Tx(ts, kind, r["mint"] or "", r["symbol"] or "", _f(r["sol_amount"]) if r["success"] else 0.0,
                      _f(r["token_amount"]) if r["success"] else 0.0, fee, r["signature"] or "",
                      r["position_id"] or "", r["strategy"] or "", r["side"] or "", bool(r["simulated"]),
                      _sol_usd_of(r)))
    for r in store.query(f"SELECT * FROM vault_sweeps WHERE 1=1{paper} ORDER BY ts"):
        a = att.get(r["signature"] or "")
        fee = _f(a["fee_lamports"]) / LAMPORTS if a is not None else 0.0   # the vault keeps only the amount swapped
        ts = float(a["block_time"]) if a is not None and a["block_time"] else float(r["ts"])
        su = _f(r["usd_amount"]) / _f(r["sol_amount"]) if _f(r["sol_amount"]) > 0 else None
        out.append(Tx(ts, "sweep", USDC_MINT, "USDC", _f(r["sol_amount"]) + fee, _f(r["usd_amount"]), fee,
                      r["signature"] or "", "", "sweep", "sell", bool(r["simulated"]), su))
    out.sort(key=lambda t: t.ts)
    return out


def _sol_usd_of(row) -> float | None:
    """SOL/USD the bot recorded at a fill (since Oct 8), else from the fill's own price (token USD x tokens / SOL)."""
    if "sol_usd" in row.keys() and row["sol_usd"]:
        return float(row["sol_usd"])
    if row["price_usd"] and row["token_amount"] and row["sol_amount"]:
        return float(row["price_usd"]) * float(row["token_amount"]) / float(row["sol_amount"])
    return None


def legs_of(tx: Tx) -> list[Leg]:
    """A transaction's acquisitions and disposals (SOL's are under SOL_MINT)."""
    sym = tx.symbol or tx.mint[:6]
    if tx.kind == "buy":
        return [Leg(tx.ts, "dispose", SOL_MINT, "SOL", tx.sol, tx), Leg(tx.ts, "acquire", tx.mint, sym, tx.units, tx)]
    if tx.kind == "sell":
        coin = Leg(tx.ts, "dispose", tx.mint, sym, tx.units, tx)
        if tx.sol >= 0:
            return [coin, Leg(tx.ts, "acquire", SOL_MINT, "SOL", tx.sol, tx)]
        return [coin, Leg(tx.ts, "dispose", SOL_MINT, "SOL", -tx.sol, tx, "its fees were more than it brought")]
    if tx.kind == "sweep":
        return [Leg(tx.ts, "dispose", SOL_MINT, "SOL", tx.sol, tx, "profit sweep"),
                Leg(tx.ts, "acquire", USDC_MINT, "USDC", tx.units, tx, "profit sweep")]
    return [Leg(tx.ts, "fee", SOL_MINT, "SOL", tx.fee_sol, tx, f"failed {tx.side or 'order'}: its network fee")]


def build(store, year: int, method: str = "business", include_paper: bool = False, *,
          inventory: str = "lcm", rates: Rates | None = None, tz: dt.tzinfo | None = None,
          sol_cost: float | None = None, now: float | None = None) -> Export:
    """The ledger for `year` (local calendar year in `tz`, None = this computer's), computed from the journal's first
    transaction so costs carry over, and every year's totals."""
    if method not in METHODS:
        raise ValueError(f"method must be one of {METHODS}")
    now = time.time() if now is None else now
    if rates is None:
        rates = default_rates(store, "coinbase", local_day(tz))
    txs = load(store, include_paper)
    ex = Export(method, year, source="fill" if rates.sol is None else "coinbase",
                txs=sum(1 for t in txs if _local(t.ts, tz).year == year))
    years = sorted({_local(t.ts, tz).year for t in txs} | {year})
    # each finished year's end: holdings listed (and, for a business, valued); the year still running has none yet
    ends = [year_end(y, tz) - 1e-3 for y in range(years[0], years[-1] + 1) if year_end(y, tz) <= now]
    ex.year_over = year_end(year, tz) <= now
    rates.load([t.ts for t in txs] + ends)
    ex.rate_errors = list(rates.errors)
    legs = _with_outside_sol([leg for t in txs for leg in legs_of(t)])
    timeline, acquired = _units_timeline(legs)
    marks = [Leg(ts, "year-end", "", "", 0.0) for ts in ends]
    events = sorted(legs + marks, key=lambda leg: leg.ts)   # stable: a transaction's legs keep their order
    opened = _open_spans(store)
    fills = [(t.ts, t.fill_sol_usd) for t in txs if t.fill_sol_usd]
    fill_times, fill_prices = [f[0] for f in fills], [f[1] for f in fills]
    pools: dict[str, Pool] = defaultdict(Pool)
    symbols: dict[str, str] = {SOL_MINT: "SOL", USDC_MINT: "USDC"}
    for e in events:
        y = _local(e.ts, tz).year
        tot = ex.totals.setdefault(y, YearTotals())
        if e.leg == "year-end":
            # the bot's own price, for --rates fill (or an exchange gap): its last fill before the year end
            i = bisect.bisect_right(fill_times, e.ts)
            rows = _year_end(e.ts, pools, symbols, rates.at(e.ts, fill_prices[i - 1] if i else None), method,
                             inventory, opened, tot)
        else:
            symbols.setdefault(e.asset, e.symbol)
            rate = rates.at(e.ts, e.tx.fill_sol_usd if e.tx else e.fill_sol_usd)
            rows = [_apply(e, pools[e.asset], rate, method, tot, timeline, acquired, sol_cost, now, ex)]
        if y == year:
            for row in rows:
                row["date"] = _local(e.ts, tz).strftime("%Y-%m-%d %H:%M:%S")
                row["time_utc"] = dt.datetime.fromtimestamp(e.ts, dt.timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
                ex.rows.append(row)
    ex.fallbacks = sum(1 for r in ex.rows if "no exchange price" in r["rate_source"])
    ex.koinly = [koinly_row(t, rates.at(t.ts, t.fill_sol_usd)) for t in txs if _local(t.ts, tz).year == year]
    if not include_paper:
        for r in ex.rows:   # in place: a year at 100 round trips a day is ~150,000 rows
            r.pop("paper", None)
    return ex


def local_day(tz: dt.tzinfo | None) -> Callable[[float], str]:
    """A time's local date, the day whose Bank of Canada rate applies."""
    return lambda ts: _local(ts, tz).strftime("%Y-%m-%d")


def default_rates(store, source: str, day_of: Callable[[float], str], online: bool = True) -> Rates:
    """The journal-cached rates: `source` "coinbase" (Coinbase hourly SOL/USD) or "fill" (the bot's own), each x the
    Bank of Canada's USD/CAD. save_rates() writes the caches back."""
    fx = BocDaily(dict(store.kv_get(FX_KEY) or {}), fetch_boc if online else None)
    sol = CoinbaseHourly(dict(store.kv_get(SOL_KEY) or {}), fetch_coinbase if online else None) \
        if source == "coinbase" else None
    return Rates(sol, fx, day_of)


def save_rates(store, rates: Rates) -> None:
    store.kv_set(FX_KEY, rates.fx.cache)
    if isinstance(rates.sol, CoinbaseHourly):
        store.kv_set(SOL_KEY, rates.sol.cache)


def _with_outside_sol(legs: list[Leg]) -> list[Leg]:
    """SOL spent beyond what the journal saw arrive came from outside it (the owner's deposits): a leg for it just
    before the spend, so every disposal has units to take."""
    out, held = [], 0.0
    for leg in legs:
        if leg.asset == SOL_MINT and leg.leg in ("dispose", "fee") and leg.units > held * (1 + SAME) + 1e-12:
            need = leg.units - held
            out.append(Leg(leg.ts, "outside", SOL_MINT, "SOL", need, None,
                           "SOL the journal didn't see arrive (deposits): give its real cost (--sol-cost)",
                           leg.tx.fill_sol_usd if leg.tx else None))
            held += need
        if leg.asset == SOL_MINT:
            held += leg.units if leg.leg in ("acquire", "outside") else -leg.units
        out.append(leg)
    return out


def _units_timeline(legs: list[Leg]) -> tuple[dict, dict]:
    """Per asset: (times, units held after each leg), and (times, cumulative units acquired) for the 30-day tests.
    Units don't depend on costs, so this pass sees the future the superficial-loss test needs."""
    held: dict[str, float] = defaultdict(float)
    timeline: dict[str, tuple[list, list]] = defaultdict(lambda: ([], []))
    acquired: dict[str, tuple[list, list]] = defaultdict(lambda: ([], []))
    for leg in legs:
        if leg.leg in ("acquire", "outside"):
            held[leg.asset] += leg.units
        else:
            held[leg.asset] = max(0.0, held[leg.asset] - leg.units)
        times, units = timeline[leg.asset]
        times.append(leg.ts)
        units.append(held[leg.asset])
        if leg.leg == "acquire":   # a deposit from another wallet of yours isn't an acquisition
            a_times, a_cum = acquired[leg.asset]
            a_times.append(leg.ts)
            a_cum.append((a_cum[-1] if a_cum else 0.0) + leg.units)
    return timeline, acquired


def _held_at(timeline, asset: str, ts: float) -> float:
    times, units = timeline.get(asset, ([], []))
    i = bisect.bisect_right(times, ts)
    return units[i - 1] if i else 0.0


def _acquired_between(acquired, asset: str, a: float, b: float) -> float:
    times, cum = acquired.get(asset, ([], []))
    hi, lo = bisect.bisect_right(times, b), bisect.bisect_left(times, a)
    return (cum[hi - 1] if hi else 0.0) - (cum[lo - 1] if lo else 0.0)


def _take(pool: Pool, units: float) -> tuple[float, float]:
    """Remove `units` at their average cost: (their cost, units beyond what the pool held)."""
    if pool.units <= 0:
        return 0.0, units
    if units >= pool.units * (1 - SAME):
        cost, extra = pool.cost, max(0.0, units - pool.units)
        pool.units, pool.cost = 0.0, 0.0
        return cost, extra
    cost = pool.cost * units / pool.units
    pool.units -= units
    pool.cost -= cost
    return cost, 0.0


def _group(asset: str) -> str:
    return "SOL" if asset == SOL_MINT else "USDC" if asset == USDC_MINT else "coins"


def _value(e: Leg, sol_cad: float | None, sol_cost: float | None) -> float | None:
    """A leg's CAD value from the SOL side of its swap: SOL legs are the SOL itself; a coin bought (or USDC swept)
    is worth the SOL given, a coin sold the SOL it brought (after fees: negative when they were more)."""
    if e.leg == "outside" and sol_cost is not None:
        return e.units * sol_cost
    if sol_cad is None:
        return None
    return (e.units if e.asset == SOL_MINT else e.tx.sol) * sol_cad


def _apply(e: Leg, pool: Pool, rate, method: str, tot: YearTotals, timeline, acquired, sol_cost: float | None,
           now: float, ex: Export) -> dict:
    """One leg against its asset's pool: the ledger row, and the year's totals updated."""
    tx = e.tx
    sol_cad = rate.sol_cad
    value = _value(e, sol_cad, sol_cost)
    if e.leg == "outside":
        ex.outside.append((e.ts, e.units, sol_cost is not None))
    note = e.note
    if value is None:
        tot.missing += 1
        note = (note + "; " if note else "") + "no rate for this time: CAD left blank, totals incomplete"
    row = {"order": _order(e), "leg": e.leg, "asset": e.symbol, "mint": e.asset, "units": _r(e.units, 9),
           "value_cad": _r(value, 4), "cost_cad": "", "gain_cad": "", "denied_loss_cad": "", "expense_cad": ""}
    if e.leg in ("acquire", "outside"):
        pool.units += e.units
        pool.cost += value or 0.0
    else:
        cost, extra = _take(pool, e.units)
        gain = (value or 0.0) - cost
        if extra > e.units * SAME and e.asset != SOL_MINT:
            note = (note + "; " if note else "") + "sold more than the journal shows bought: the extra had no cost"
        denied = 0.0
        if method == "capital" and gain < 0:
            denied = _superficial(e, -gain, timeline, acquired, now, ex)
            pool.cost += denied   # s.53(1)(f): onto the identical units held (or the next ones bought)
        tot.disposals += 1
        tot.proceeds += value or 0.0
        tot.cost += cost
        tot.gains += max(gain, 0.0)
        tot.losses += min(gain, 0.0)
        tot.denied += denied
        tot.by_group[_group(e.asset)] += gain + denied
        row.update(cost_cad=_r(cost, 4), gain_cad=_r(gain, 4), denied_loss_cad=_r(denied or None, 4))
        if e.leg == "fee":
            tot.failed += 1
            tot.expenses += value or 0.0
            row["expense_cad"] = _r(value, 4)
            if method == "capital":
                note += " (not deductible as a capital cost; the SOL paid is a disposal)"
    row.update(units_held_after=_r(pool.units, 9), cost_held_after_cad=_r(pool.cost, 4),
               sol_amount=_r(tx.sol if tx is not None and tx.kind != "failed" else None, 9),
               fee_sol=_r(tx.fee_sol if tx is not None else None, 9),
               sol_usd=_r(rate.sol_usd, 4), usd_cad=_r(rate.usd_cad, 4), sol_cad=_r(sol_cad, 4),
               rate_source=rate.source, signature=tx.signature if tx else "", position_id=tx.position_id if tx else "",
               note=note, paper="yes" if tx is not None and tx.paper else "")
    return row


def _order(e: Leg) -> str:
    if e.leg == "outside":
        return "SOL from outside the journal"
    tx = e.tx
    if tx.kind == "failed":
        return f"failed {tx.side or 'order'}"
    if tx.kind == "sweep":
        return "profit sweep"
    return f"{tx.kind} {tx.symbol or tx.mint[:6]}"


def _superficial(e: Leg, loss: float, timeline, acquired, now: float, ex: Export) -> float:
    """The superficial part of a loss on capital property (s.54): identical units acquired from 30 days before to 30
    days after, and still held at the end, deny it in proportion: loss x min(disposed, acquired, held) / disposed
    (the proration tax software uses; s.54 itself has no formula: an accountant question). The end of a window
    still to come assumes what's held now stays held."""
    end = e.ts + SUPERFICIAL_WINDOW
    if end > now:
        ex.open_windows += 1
    got = _acquired_between(acquired, e.asset, e.ts - SUPERFICIAL_WINDOW, end)
    held = _held_at(timeline, e.asset, end)
    share = min(e.units, got, held) / e.units if e.units > 0 else 0.0
    return loss * max(0.0, min(1.0, share))


def _open_spans(store) -> dict[str, list[tuple[float, float | None]]]:
    spans: dict[str, list] = defaultdict(list)
    for p in store.query("SELECT mint, opened_at, closed_at FROM positions"):
        spans[p["mint"]].append((p["opened_at"] or 0.0, p["closed_at"]))
    return spans


def _year_end(ts: float, pools: dict[str, Pool], symbols: dict[str, str], rate, method: str,
              inventory: str, opened, tot: YearTotals) -> list[dict]:
    """Each year end's holdings with their cost and value (CRA: keep each year's opening and closing balances and
    their cost). Business: valued at the lower of cost and market (or market), which becomes their cost."""
    rows = []
    for asset, pool in sorted(pools.items(), key=lambda kv: (_group(kv[0]) != "SOL", symbols.get(kv[0], ""))):
        if pool.units <= 0 and abs(pool.cost) < 1e-9:
            continue
        note = "held at year end" if pool.units > 0 else "none held: a denied loss waiting for the next ones bought"
        if asset in (SOL_MINT, USDC_MINT):
            unit = rate.sol_cad if asset == SOL_MINT else rate.usd_cad
            fmv = pool.units * unit if unit is not None else None
            if fmv is None:
                tot.missing += 1
                note += "; no rate at year end: valued at cost"
        elif any(o <= ts and (c is None or c > ts) for o, c in opened.get(asset, [])):
            fmv, note = None, "an open position: its value at year end isn't in the journal (valued at cost)"
        else:
            fmv, note = 0.0, "left over after the bot closed it (dust or unsellable): valued at nil"
        cost = pool.cost
        row = {"order": "year end", "leg": "year-end", "asset": symbols.get(asset, asset[:6]), "mint": asset,
               "units": _r(pool.units, 9), "value_cad": _r(fmv, 4), "cost_cad": _r(cost, 4), "gain_cad": "",
               "denied_loss_cad": "", "expense_cad": "", "units_held_after": _r(pool.units, 9),
               "cost_held_after_cad": _r(cost, 4), "sol_amount": "", "fee_sol": "", "sol_usd": _r(rate.sol_usd, 4),
               "usd_cad": _r(rate.usd_cad, 4), "sol_cad": _r(rate.sol_cad, 4), "rate_source": rate.source,
               "signature": "", "position_id": "", "note": note, "paper": ""}
        if method == "business":
            value = cost if fmv is None else (min(cost, fmv) if inventory == "lcm" else fmv)
            adj = value - cost
            pool.cost = value   # s.10(2): next year starts from this value
            tot.inventory += adj
            tot.by_group[_group(asset)] += adj
            row.update(gain_cad=_r(adj, 4), cost_held_after_cad=_r(value, 4),
                       note=note + ("; lower of cost and market" if inventory == "lcm" else "; at market (Reg. 1801)"))
        rows.append(row)
    return rows


def koinly_row(tx: Tx, rate) -> dict:
    """One transaction in Koinly's universal import format: amounts gross, the fee separate (it comes off the
    balance too), the CAD value given so Koinly needs no price for a memecoin, a coin named SYMBOL:MINT."""
    coin = f"{_clean(tx.symbol) or 'TOKEN'}:{tx.mint}"
    sol_cad = rate.sol_cad
    row = {"Date": dt.datetime.fromtimestamp(tx.ts, dt.timezone.utc).strftime("%Y-%m-%d %H:%M:%S"),
           "Sent Amount": "", "Sent Currency": "", "Received Amount": "", "Received Currency": "",
           "Fee Amount": "", "Fee Currency": "", "Net Worth Amount": "", "Net Worth Currency": "", "Tag": "",
           "Description": "", "TxHash": tx.signature}
    if tx.kind == "buy":
        sent, fee = max(0.0, tx.sol - tx.fee_sol), min(tx.fee_sol, tx.sol)
        row.update({"Sent Amount": _r(sent, 9), "Sent Currency": "SOL", "Received Amount": _r(tx.units, 9),
                    "Received Currency": coin, "Description": f"memebot buy {tx.symbol} ({tx.strategy})"})
        worth = sent
    elif tx.kind == "sell":
        got = max(0.0, tx.sol + tx.fee_sol)
        fee = got - tx.sol          # so that received - fee is the wallet's SOL change
        row.update({"Sent Amount": _r(tx.units, 9), "Sent Currency": coin, "Received Amount": _r(got, 9),
                    "Received Currency": "SOL", "Description": f"memebot sell {tx.symbol} ({tx.strategy})"})
        worth = got
    elif tx.kind == "sweep":
        sent, fee = tx.sol - tx.fee_sol, tx.fee_sol
        row.update({"Sent Amount": _r(sent, 9), "Sent Currency": "SOL", "Received Amount": _r(tx.units, 6),
                    "Received Currency": "USDC", "Description": "memebot profit sweep"})
        worth = sent
    else:
        row.update({"Sent Amount": _r(tx.fee_sol, 9), "Sent Currency": "SOL", "Tag": "cost",
                    "Description": f"memebot failed {tx.side or 'order'}: network fee"})
        fee, worth = 0.0, tx.fee_sol
    if fee > 0:
        row.update({"Fee Amount": _r(fee, 9), "Fee Currency": "SOL"})
    if sol_cad is not None:
        row.update({"Net Worth Amount": _r(worth * sol_cad, 4), "Net Worth Currency": "CAD"})
    return row


def _clean(symbol: str) -> str:
    return "".join(ch for ch in (symbol or "") if ch not in ":,;\"'\n\r\t ")[:20]


def _r(x, n: int):
    return "" if x is None else round(float(x), n)


def summary_lines(ex: Export, include_paper: bool, sol_cost: float | None = None, inventory: str = "lcm") -> list[str]:
    m, y = ex.method, ex.year
    t = ex.totals.get(y, YearTotals())
    paper = " - PAPER TRADES INCLUDED, not real" if include_paper else ""
    lines = [f"memebot tax export, {y}, method: {m}{paper}",
             "General information, not tax advice: give these files to an accountant (research/TAX_CANADA_OCT26.md).",
             "", f"{ex.txs} transactions in {y}; {t.disposals} disposals (each buy disposes of SOL, each sale of a "
                 "coin)."]
    groups = ", ".join(f"{g} {t.by_group.get(g, 0.0):+,.2f}" for g in ("coins", "SOL", "USDC") if g in t.by_group)
    if m == "business":
        lines += [f"Proceeds {t.proceeds:,.2f} CAD, cost of what was disposed of {t.cost:,.2f} CAD.",
                  f"Failed orders: {t.failed}, fees {t.expenses:,.2f} CAD (expenses).",
                  f"Year-end inventory valuation ({'lower of cost and market' if inventory == 'lcm' else 'market'}): "
                  f"{t.inventory:+,.2f} CAD.",
                  f"Business income (loss): {t.net(m):+,.2f} CAD, all of it taxable (T2125); by asset: {groups}.",
                  "A profit is self-employment income: CPP contributions apply on Schedule 8."]
    else:
        net = t.net(m)
        lines += [f"Proceeds {t.proceeds:,.2f} CAD, adjusted cost base {t.cost:,.2f} CAD.",
                  f"Gains {t.gains:,.2f}, losses {t.losses:,.2f}, of which superficial (denied, added to the cost of "
                  f"what's still held) {t.denied:,.2f} CAD.",
                  f"Net capital gain (loss): {net:+,.2f} CAD; by asset: {groups}.",
                  (f"Taxable capital gain (half): {net * INCLUSION:,.2f} CAD (Schedule 3)." if net > 0 else
                   f"Net capital loss: {net:,.2f} CAD (half, {net * INCLUSION:,.2f}, carries back 3 years or "
                   "forward against capital gains)."),
                  f"Failed orders: {t.failed}, fees {t.expenses:,.2f} CAD: not deductible against capital gains."]
        if ex.open_windows:
            lines.append(f"{ex.open_windows} losses are less than 30 days old: their superficial-loss test assumed "
                         "what's held now is still held 30 days after. Run it again later for the final figure.")
    lines += ["", "Every year in the journal (CAD):"]
    for yy in sorted(ex.totals):
        tt = ex.totals[yy]
        if tt.disposals or tt.inventory:
            lines.append(f"  {yy}: {tt.disposals} disposals, proceeds {tt.proceeds:,.2f}, "
                         f"{'income' if m == 'business' else 'net gain'} {tt.net(m):+,.2f}"
                         + (f" (taxable {max(0.0, tt.net(m)) * INCLUSION:,.2f})" if m == "capital" else "")
                         + (f", {tt.missing} legs without a rate" if tt.missing else ""))
    if not ex.year_over:
        lines.append(f"{y} isn't over: no year-end holdings or valuation yet (run it again in January).")
    src = "Coinbase's hourly candles (the hour's open/high/low/close average)" if ex.source == "coinbase" else \
        "the price the bot recorded at each fill (Jupiter's)"
    lines += ["", "How the CAD values are made: SOL/USD x the Bank of Canada's daily USD/CAD for the local day "
              f"(the last published day on weekends and holidays); SOL/USD from {src}. Each leg is valued from the "
              "SOL side of its swap; costs are the average cost of the identical units held. CAD to 4 decimals so "
              "tiny fees add up: round the totals."]
    if t.missing:
        lines.append(f"INCOMPLETE: {t.missing} legs have no rate (blank CAD cells). Run it again with a connection.")
    if ex.fallbacks:
        lines.append(f"{ex.fallbacks} rows used the bot's own SOL/USD because the exchange had no price: run it again "
                     "online so one source values everything.")
    for err in ex.rate_errors:
        lines.append(f"Rate source unreachable ({err[:120]}): cached rates used.")
    out_sol = sum(u for _, u, _ in ex.outside)
    if ex.outside:
        how = f"at {sol_cost:,.2f} CAD a SOL (--sol-cost)" if sol_cost is not None else \
            "at its market value when first spent: give your accountant its real cost, or pass --sol-cost"
        lines.append(f"SOL from outside the journal (your deposits), since it began: {out_sol:.6f} SOL in "
                     f"{len(ex.outside)} steps, costed {how}.")
    if m == "capital":
        lines.append("Capital method: the cost of SOL is the average over ALL the SOL you own (other wallets and "
                     "exchanges too, s.47): give the accountant those holdings; this file sees only the bot's.")
    lines += ["", "Not in these files: SOL or USDC moved into or out of the wallet (deposits, withdrawals, the vault's "
              "USDC sent elsewhere), your wallet address, and other wallets. Keep these files, the journal and the "
              "wallet's own history (a block explorer export) for 6 years after the year they relate to."]
    return lines


def paths_for(out: str | None, year: int, method: str, include_paper: bool) -> tuple[Path, Path, Path]:
    """(ledger, koinly, summary): `out` ending in .csv is the ledger's file, with _koinly.csv and _summary.txt
    beside it; any other `out` (default tax_<year>) is a folder."""
    if out and out.lower().endswith(".csv"):
        p = Path(out)
        return p, p.with_name(f"{p.stem}_koinly.csv"), p.with_name(f"{p.stem}_summary.txt")
    folder = Path(out or f"tax_{year}{'_paper' if include_paper else ''}")
    return folder / f"ledger_{method}.csv", folder / "koinly.csv", folder / f"summary_{method}.txt"


def write(ex: Export, ledger: Path, koinly: Path, summary: Path, lines: list[str]) -> list[Path]:
    for p in (ledger, koinly, summary):
        p.parent.mkdir(parents=True, exist_ok=True)
    for p, rows, head in ((ledger, ex.rows, LEDGER_COLUMNS), (koinly, ex.koinly, KOINLY_COLUMNS)):
        cols = head + [k for k in (rows[0] if rows else {}) if k not in head]
        with p.open("w", newline="", encoding="utf-8-sig") as f:   # the BOM lets Excel read symbols correctly
            w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
            w.writeheader()
            w.writerows(rows)
    summary.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return [ledger, koinly, summary]


LEDGER_COLUMNS = ["date", "time_utc", "order", "leg", "asset", "mint", "units", "value_cad", "cost_cad", "gain_cad",
                  "denied_loss_cad", "expense_cad", "units_held_after", "cost_held_after_cad", "sol_amount", "fee_sol",
                  "sol_usd", "usd_cad", "sol_cad", "rate_source", "signature", "position_id", "note"]
KOINLY_COLUMNS = ["Date", "Sent Amount", "Sent Currency", "Received Amount", "Received Currency", "Fee Amount",
                  "Fee Currency", "Net Worth Amount", "Net Worth Currency", "Tag", "Description", "TxHash"]
