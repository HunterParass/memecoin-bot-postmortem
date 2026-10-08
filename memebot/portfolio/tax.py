"""`memebot tax-export` (Ideas #260): the journal's trades as records valued in Canadian dollars.

General information, not tax advice. In Canada a bot making dozens of short trades a day is likely carrying on a
business, every swap is a disposition valued in CAD at the time, and records are kept for 6 years. What counts as
income or capital, and how SOL itself is treated, is for an accountant to decide; this gives them the numbers:

  transactions.csv   every order that landed (and failed ones, which still paid their network fee), with SOL/USD at
                     the fill, the Bank of Canada's USD/CAD for that day, and the CAD value of the SOL and the fees
  positions.csv      every closed position: SOL in and out, fees, and the result in SOL and in CAD (each leg valued
                     on its own day)
  summary.txt        the year's totals and what the files don't cover

USD/CAD is the Bank of Canada's daily average (Valet API, series FXUSDCAD), the rate the CRA accepts; a weekend or
holiday takes the last published day. Rates are cached in the journal (kv "fx_usdcad"), so a later export works
offline. SOL/USD is recorded with each trade since Oct 8 (trades.sol_usd); older rows use the fill's own price
(price_usd x tokens / SOL), which is the same number for live fills.
"""

from __future__ import annotations

import csv
import datetime as dt
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

BOC_URL = "https://www.bankofcanada.ca/valet/observations/FXUSDCAD/json"
FX_KEY = "fx_usdcad"
FX_LOOKBACK_DAYS = 10          # enough to reach the last published rate before a long weekend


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


def day_of(ts: float) -> str:
    return dt.datetime.fromtimestamp(ts, dt.timezone.utc).strftime("%Y-%m-%d")


def usdcad_for(days: list[str], cache: dict[str, float],
               fetch: Callable[[str, str], dict[str, float]] | None) -> dict[str, float | None]:
    """USD/CAD for each ISO day: the Bank's rate that day, or the last one published before it. Fetches what the
    cache lacks (unless `fetch` is None) and adds it to `cache`."""
    need = sorted(set(days))
    if not need:
        return {}

    def lookup(d: str) -> float | None:
        pub = [k for k in cache if k <= d and k >= _shift(d, -FX_LOOKBACK_DAYS)]
        return cache[max(pub)] if pub else None

    missing = [d for d in need if lookup(d) is None]
    if missing and fetch is not None:
        cache.update(fetch(_shift(missing[0], -FX_LOOKBACK_DAYS), missing[-1]))
    return {d: lookup(d) for d in need}


def _shift(day: str, n: int) -> str:
    return (dt.date.fromisoformat(day) + dt.timedelta(days=n)).isoformat()


def sol_usd_of(row) -> float | None:
    """SOL/USD at a trade: recorded since Oct 8, else from the fill's own price (token USD x tokens / SOL)."""
    keys = row.keys()
    if "sol_usd" in keys and row["sol_usd"]:
        return float(row["sol_usd"])
    if row["price_usd"] and row["token_amount"] and row["sol_amount"]:
        return float(row["price_usd"]) * float(row["token_amount"]) / float(row["sol_amount"])
    return None


@dataclass
class Export:
    transactions: list[dict] = field(default_factory=list)
    positions: list[dict] = field(default_factory=list)
    missing_fx: int = 0
    missing_sol_usd: int = 0


def build(store, year: int, include_paper: bool = False,
          fetch: Callable[[str, str], dict[str, float]] | None = fetch_boc) -> Export:
    """Rows for the year's trades and closed positions, valued in CAD (journal timestamps are UTC)."""
    start = dt.datetime(year, 1, 1, tzinfo=dt.timezone.utc).timestamp()
    end = dt.datetime(year + 1, 1, 1, tzinfo=dt.timezone.utc).timestamp()
    paper = "" if include_paper else " AND simulated = 0"
    trades = store.query(f"SELECT * FROM trades WHERE ts >= ? AND ts < ?{paper} ORDER BY ts", (start, end))
    positions = [p for p in store.query("SELECT * FROM positions WHERE status='closed' AND closed_at >= ? AND "
                                        "closed_at < ? ORDER BY closed_at", (start, end))]
    if not include_paper:   # a paper position: its sales (journaled with its id) or its buy (without) were simulated
        sim = {r["position_id"] for r in store.query("SELECT DISTINCT position_id FROM trades WHERE simulated = 1")}
        positions = [p for p in positions if p["id"] not in sim and not _paper_position(store, p)]
    cache = dict(store.kv_get(FX_KEY) or {})
    days = [day_of(r["ts"]) for r in trades] + [day_of(p["opened_at"]) for p in positions if p["opened_at"]] + \
           [day_of(p["closed_at"]) for p in positions]
    try:
        fx = usdcad_for(days, cache, fetch)
    except Exception:   # no network: what's cached
        fx = usdcad_for(days, cache, None)
    store.kv_set(FX_KEY, cache)
    out = Export()
    sol_usd_by_pos: dict[str, list[tuple[float, float]]] = {}
    for r in trades:
        d = day_of(r["ts"])
        su, uc = sol_usd_of(r), fx.get(d)
        out.missing_fx += uc is None
        out.missing_sol_usd += su is None
        sol_cad = su * uc if su and uc else None
        if r["position_id"] and r["side"] == "sell" and r["success"]:
            sol_usd_by_pos.setdefault(r["position_id"], []).append((r["sol_amount"] or 0.0, sol_cad or 0.0))
        out.transactions.append({
            "utc_time": dt.datetime.fromtimestamp(r["ts"], dt.timezone.utc).strftime("%Y-%m-%d %H:%M:%S"),
            "side": r["side"], "landed": "yes" if r["success"] else "no (fee only)",
            "symbol": r["symbol"], "mint": r["mint"],
            "sol_amount": _r(r["sol_amount"] if r["success"] else 0.0, 9),
            "token_amount": _r(r["token_amount"] if r["success"] else 0.0, 6),
            "fees_sol": _r(r["fees_sol"], 9), "sol_usd": _r(su, 4), "usd_cad": _r(uc, 4), "sol_cad": _r(sol_cad, 4),
            "value_cad": _r((r["sol_amount"] or 0.0) * sol_cad if sol_cad and r["success"] else None, 2),
            "fees_cad": _r((r["fees_sol"] or 0.0) * sol_cad if sol_cad else None, 2),
            "signature": r["signature"] or "", "strategy": r["strategy"], "reason": r["reason"] or "",
            "paper": "yes" if r["simulated"] else "no"})
    sol_usd_at = _sol_usd_lookup(trades)
    for p in positions:
        su_o, su_c = sol_usd_at(p["opened_at"]), sol_usd_at(p["closed_at"])
        uc_o, uc_c = fx.get(day_of(p["opened_at"])), fx.get(day_of(p["closed_at"]))
        cost_cad = p["entry_sol"] * su_o * uc_o if su_o and uc_o else None
        legs = sol_usd_by_pos.get(p["id"])
        if legs and all(c for _, c in legs):
            proceeds_cad = sum(s * c for s, c in legs)
        else:
            proceeds_cad = (p["realized_sol"] or 0.0) * su_c * uc_c if su_c and uc_c else None
        out.positions.append({
            "opened_utc": _utc(p["opened_at"]), "closed_utc": _utc(p["closed_at"]), "symbol": p["symbol"],
            "mint": p["mint"], "strategy": p["strategy"], "cost_sol": _r(p["entry_sol"], 9),
            "proceeds_sol": _r(p["realized_sol"], 9), "fees_sol": _r(p["fees_sol"], 9),
            "result_sol": _r((p["realized_sol"] or 0.0) - (p["entry_sol"] or 0.0), 9),
            "cost_cad": _r(cost_cad, 2), "proceeds_cad": _r(proceeds_cad, 2),
            "result_cad": _r(proceeds_cad - cost_cad if cost_cad is not None and proceeds_cad is not None else None, 2),
            "exit_reason": p["exit_reason"] or ""})
    return out


def _paper_position(store, p) -> bool:
    """A closed position whose buy was simulated (buys are journaled without the position id)."""
    rows = store.query("SELECT simulated FROM trades WHERE mint = ? AND side = 'buy' AND success = 1 AND ts <= ? "
                       "ORDER BY ts DESC LIMIT 1", (p["mint"], (p["opened_at"] or 0) + 5))
    return bool(rows and rows[0]["simulated"])


def _sol_usd_lookup(trades) -> Callable[[float | None], float | None]:
    pts = [(r["ts"], sol_usd_of(r)) for r in trades if sol_usd_of(r)]

    def at(ts: float | None) -> float | None:
        if ts is None or not pts:
            return None
        return min(pts, key=lambda x: abs(x[0] - ts))[1]
    return at


def _r(x, n: int):
    return "" if x is None else round(float(x), n)


def _utc(ts: float | None) -> str:
    return "" if ts is None else dt.datetime.fromtimestamp(ts, dt.timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def summary_lines(ex: Export, year: int, include_paper: bool) -> list[str]:
    tx = ex.transactions
    landed = [t for t in tx if t["landed"] == "yes"]
    failed = [t for t in tx if t["landed"] != "yes"]

    def tot(rows, k):
        vals = [r[k] for r in rows if r[k] != ""]
        return sum(vals), len(vals) < len(rows)

    res_sol, _ = tot(ex.positions, "result_sol")
    res_cad, gap_cad = tot(ex.positions, "result_cad")
    fees_sol, _ = tot(tx, "fees_sol")       # every order of the year, failed ones and open positions' buys too
    fees_cad, gap_fees = tot(tx, "fees_cad")
    bought = sum(t["sol_amount"] for t in landed if t["side"] == "buy")
    sold = sum(t["sol_amount"] for t in landed if t["side"] == "sell")
    lines = [
        f"memebot tax export, {year} (UTC dates){' - PAPER TRADES INCLUDED, not real' if include_paper else ''}",
        "General information, not tax advice: give these files to an accountant.",
        "",
        f"Orders: {len(landed)} landed ({sum(t['side'] == 'buy' for t in landed)} buys, "
        f"{sum(t['side'] == 'sell' for t in landed)} sells), {len(failed)} failed (they still paid their network fee).",
        f"SOL spent on buys {bought:.6f}, received from sells {sold:.6f}.",
        f"Closed positions: {len(ex.positions)}; result {res_sol:+.6f} SOL, {res_cad:+,.2f} CAD"
        + (" (some positions lack a rate: see the blank cells)" if gap_cad else "") + ".",
        f"Fees on all of the year's orders (failed ones and still-open positions' buys included): {fees_sol:.6f} SOL, "
        f"{fees_cad:,.2f} CAD" + (" (some without a rate)" if gap_fees else "") + ".",
        "",
        "How the CAD values are made: SOL/USD at each fill (recorded by the bot) x the Bank of Canada's daily USD/CAD "
        "(the last published day for weekends and holidays). Each position's cost is valued on its buy day and its "
        "proceeds on its sale day(s).",
        f"Rows without a USD/CAD rate: {ex.missing_fx}; without a SOL/USD price: {ex.missing_sol_usd}"
        + (" (run it again with a network connection)" if ex.missing_fx else "") + ".",
        "",
        "Not in these files: SOL moved into or out of the wallet (deposits, withdrawals, the profit sweep's USDC "
        "if you use it), the gain or loss on SOL itself while you hold it, and token-account rent (refunded when "
        "the account is closed, so it nets to zero apart from the close's fee). Keep these files and the wallet's "
        "own history (a block explorer export) for 6 years.",
    ]
    return lines


def write(ex: Export, folder: Path, year: int, include_paper: bool) -> list[Path]:
    folder.mkdir(parents=True, exist_ok=True)
    paths = []
    for name, rows in (("transactions.csv", ex.transactions), ("positions.csv", ex.positions)):
        p = folder / name
        with p.open("w", newline="", encoding="utf-8-sig") as f:   # the BOM lets Excel read symbols correctly
            if rows:
                w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
                w.writeheader()
                w.writerows(rows)
        paths.append(p)
    p = folder / "summary.txt"
    p.write_text("\n".join(summary_lines(ex, year, include_paper)) + "\n", encoding="utf-8")
    paths.append(p)
    return paths
