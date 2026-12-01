"""CEF recorder for the registered forward test of round8/cef's rule 3 (research/forward/REGISTER.md, section CEF).

Free data drop a dead closed-end fund's price history within weeks (round8/deadcef), so rule 3 can only be checked
for survivors' bias going forward, from data saved at the time. Run once a month, a few days after the month ends:

  python -I record.py YYYY-MM              (e.g. 2026-11; refuses a month that has not ended)
  python -I record.py YYYY-MM --mid        (optional mid-month run: same file, catches a fund that dies early)

It writes snapshots/YYYY-MM.csv (safe to re-run: rows already saved are kept, new ones added, nothing deleted) and
updates funds.csv (every fund ever seen, never removed). Per fund, for the month (from 12 days before its first day,
so the previous month-end is saved again on today's scale, to its last day; the first snapshot from Sep 1, 2026):
  - day   Nasdaq's daily close and volume (assetclass=stocks) and NAV and adjusted NAV (its "X...X" NAV symbol);
  - div   Yahoo's distributions (ex-date, amount), split  Yahoo's share splits (ratio, new shares per old);
  - yday  Yahoo's close and volume, only when Nasdaq has no price for the fund that month (a backup);
  - fund  one status row per run (NAV symbol, listed today or not, rows found, first price date);
  - meta  one row per run (the month, the date range, the time, counts).
The universe: round8/cef's universe.csv (322 funds, copied unchanged) plus any listed fund newly matched to a Nasdaq
NAV symbol by round8/cef's universe.py rules (copied unchanged: the screener and the "X" + ticker + "X" convention).
SPY is recorded too (benchmark). Prices, NAVs and distributions only: no return is computed here.
Sources: nasdaqtrader.com symbol directory, api.nasdaq.com (curl, at least 2 s apart), Yahoo's chart API (at least
2 s apart; 5 minutes' wait after a 429), all keyless, User-Agent "research-script".
"""
import argparse
import csv
import datetime as dt
import json
import re
import sys
import urllib.parse
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
import universe as U  # noqa: E402  (round8/cef's universe.py, copied unchanged)

import fwcommon as fw  # noqa: E402

SNAP = HERE / "snapshots"
REG = HERE / "funds.csv"
BASE = HERE / "universe.csv"
FIRST_MONTH = "2026-11"
FIRST_FROM = dt.date(2026, 9, 1)       # the first snapshot also holds the 63 trading days before Dec 30, 2026
AGE_FROM = dt.date(2026, 4, 1)         # first-price dates are looked for from here (rule 3 needs 126 trading days)
COLS = ["kind", "ticker", "date", "close", "volume", "nav", "adj_nav", "value", "info"]
REG_COLS = ["ticker", "nav_symbol", "listed_name", "nav_name", "type", "first_seen", "first_price"]
NASDAQ = "https://api.nasdaq.com/api/quote/{s}/historical?assetclass={a}&fromdate={f}&todate={t}&limit=9999"
YAHOO = "https://query{h}.finance.yahoo.com/v8/finance/chart/{s}?period1={a}&period2={b}&interval=1d&events=div,split"


def num(x):
    try:
        return float(str(x).replace("$", "").replace(",", ""))
    except ValueError:
        return None


def iso(mdy):
    m, d, y = mdy.split("/")
    return f"{y}-{m}-{d}"


def month_days(m):
    y, mo = int(m[:4]), int(m[5:])
    a = dt.date(y, mo, 1)
    b = dt.date(y + mo // 12, mo % 12 + 1, 1) - dt.timedelta(days=1)
    return a, b


def nasdaq(sym, asset, a, b):
    """{date: (close, volume, adj)} from Nasdaq's historical endpoint (empty on no data)."""
    try:
        body = fw.curl(NASDAQ.format(s=urllib.parse.quote(sym), a=asset, f=a, t=b), gap=2.0)
        rows = ((json.loads(body).get("data") or {}).get("tradesTable") or {}).get("rows") or []
    except (RuntimeError, ValueError):
        return None
    out = {}
    for r in rows:
        c = num(r.get("close"))
        if c and c > 0:
            out[iso(r["date"])] = (c, num(r.get("volume")), num(r.get("adjustedClose")))
    return out


YFAIL = [0, 0]       # consecutive Yahoo failures; requests made (alternates its two hosts)


def yahoo(sym, a, b):
    """(prices {date: (close, volume)}, dividends {date: amount}, splits {date: ratio}) or None on failure.
    Dates as round8/cef's prepare.load_yahoo dates them (the exchange's local day)."""
    p1 = int(dt.datetime(a.year, a.month, a.day, tzinfo=dt.timezone.utc).timestamp())
    p2 = int(dt.datetime(b.year, b.month, b.day, tzinfo=dt.timezone.utc).timestamp()) + 86400
    if YFAIL[0] >= 3:                  # Yahoo is refusing: skip it for the rest of this run (a re-run fills in)
        return None
    for k in range(1):
        try:                           # one try; a 429 waits 5 minutes inside fw.get, then counts as a failure
            body = fw.get(YAHOO.format(h=1 + YFAIL[1] % 2, s=urllib.parse.quote(sym), a=p1, b=p2), gap=2.0,
                          ok404=True, tries=1)
            YFAIL[1] += 1
        except (RuntimeError, OSError):
            YFAIL[0] += 1
            YFAIL[1] += 1
            continue
        YFAIL[0] = 0
        if body is None:
            return {}, {}, {}
        try:
            res = json.loads(body)["chart"]["result"]
        except (ValueError, KeyError, TypeError):
            continue
        if not res:
            return {}, {}, {}
        r = res[0]
        off = r["meta"].get("gmtoffset", -18000)

        def day(ts):
            return dt.datetime.fromtimestamp(ts + off, dt.timezone.utc).strftime("%Y-%m-%d")

        q = (r["indicators"].get("quote") or [{}])[0]
        px = {}
        for i, ts in enumerate(r.get("timestamp") or []):
            c = (q.get("close") or [None])[i]
            if c is not None and c > 0:
                px[day(ts)] = (c, (q.get("volume") or [None])[i] or 0)
        ev = r.get("events") or {}
        div = {day(int(t)): v["amount"] for t, v in (ev.get("dividends") or {}).items()}
        spl = {day(int(t)): v["numerator"] / v["denominator"] for t, v in (ev.get("splits") or {}).items()}
        return px, div, spl
    return None


def load_registry():
    if REG.exists():
        return {r["ticker"]: r for r in csv.DictReader(open(REG))}
    reg = {}
    for r in csv.DictReader(open(BASE)):
        reg[r["ticker"]] = {"ticker": r["ticker"], "nav_symbol": r["nav_symbol"], "listed_name": r["listed_name"],
                            "nav_name": r["nav_name"], "type": r["type"], "first_seen": FIRST_MONTH, "first_price": ""}
    return reg


def new_funds(raw, reg, month):
    """Listed funds newly matched to a NAV symbol (round8/cef's rules), and today's listed tickers."""
    d = fw.newdir(raw, "nasdaqtrader")
    for f in ("nasdaqlisted.txt", "otherlisted.txt"):
        (d / f).write_bytes(fw.curl(f"https://www.nasdaqtrader.com/dynamic/symdir/{f}", accept="text/plain"))
    s = fw.newdir(raw, "screener")
    first = json.loads(fw.curl("https://api.nasdaq.com/api/screener/mutualfunds?tableonly=true&limit=1&offset=0"))
    total = first["data"]["records"]["totalrecords"]
    lo, hi = 0, total - 1
    while hi - lo > 500:                       # round8/cef's fetch_lists.py: find where the "X..." symbols start
        mid = (lo + hi) // 2
        j = json.loads(fw.curl(f"https://api.nasdaq.com/api/screener/mutualfunds?tableonly=true&limit=1&offset={mid}"))
        lo, hi = (mid, hi) if j["data"]["records"]["data"]["rows"][0]["symbol"] < "X" else (lo, mid)
    for off in range(max(0, lo - 1000), min(total, hi + 2000), 1000):
        (s / f"mf_{off}.json").write_bytes(fw.curl(
            f"https://api.nasdaq.com/api/screener/mutualfunds?tableonly=true&limit=1000&offset={off}"))
    lst = U.listed(str(raw))
    navs = U.nav_symbols(str(raw))
    m = U.best_match(navs, lst, {t: U.words(n) for t, n in lst.items()})
    have_nav = {r["nav_symbol"] for r in reg.values()}
    added = []
    by_t = {}
    for sym, (t, j, x) in m.items():
        if t not in by_t or (x, j) > (by_t[t][2], by_t[t][1]):
            by_t[t] = (sym, j, x)
    for t, (sym, j, x) in sorted(by_t.items()):
        if t in reg or sym in have_nav or not re.fullmatch(r"[A-Z]{1,5}", t):
            continue
        reg[t] = {"ticker": t, "nav_symbol": sym, "listed_name": lst[t], "nav_name": navs[sym],
                  "type": U.fund_type(navs[sym]), "first_seen": month, "first_price": ""}
        added.append(t)
    return set(lst), added


def first_traded(rows):
    """round8/cef's prepare.py: the first traded day that starts regular trading (15 of the next 21 rows traded)."""
    ds = sorted(rows)
    tr = [1 if (rows[x][1] or 0) > 0 else 0 for x in ds]
    for i, x in enumerate(ds):
        if tr[i] and sum(tr[i:i + 21]) >= 15:
            return x
    return None


def merge(path, new_rows):
    """Keep every row already saved; add rows whose (kind, ticker, date) key is new. Sorted."""
    have = {}
    if path.exists():
        for r in csv.DictReader(open(path)):
            have[(r["kind"], r["ticker"], r["date"])] = r
    added = 0
    for r in new_rows:
        k = (r["kind"], r["ticker"], r["date"])
        if k not in have:
            have[k] = r
            added += 1
    rows = sorted(have.values(), key=lambda r: (r["kind"], r["ticker"], r["date"]))
    tmp = path.with_suffix(".tmp")
    with open(tmp, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLS)
        w.writeheader()
        for r in rows:
            w.writerow({c: r.get(c, "") for c in COLS})
    tmp.replace(path)
    return added, len(rows)


def fmt(x, nd=6):
    return "" if x is None else (f"{x:.{nd}f}".rstrip("0").rstrip(".") if isinstance(x, float) else str(x))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("month")
    ap.add_argument("--mid", action="store_true", help="mid-month run: the month so far")
    ap.add_argument("--raw", help="scratch folder for the symbol lists (default <scratch>/cef_record_<month>)")
    ap.add_argument("--only", help="comma-separated tickers (testing)")
    a = ap.parse_args()
    if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", a.month) or a.month < FIRST_MONTH:
        sys.exit(f"month must be YYYY-MM, from {FIRST_MONTH}")
    m0, m1 = month_days(a.month)
    today = fw.today_utc()
    if a.mid:
        if not (m0 < today <= m1 + dt.timedelta(days=1)):
            sys.exit("a mid-month run is for the current month")
        m1 = min(m1, today - dt.timedelta(days=1))
    elif today <= m1:
        sys.exit(f"refused: {a.month} has not ended (today is {today})")
    raw = Path(a.raw) if a.raw else fw.newdir(fw.SCRATCH, f"cef_record_{a.month}")
    SNAP.mkdir(exist_ok=True)
    reg = load_registry()
    if a.only:          # a test run: no symbol lists, written to the scratch folder, funds.csv untouched
        listed, added = set(), []
    else:
        listed, added = new_funds(raw, reg, a.month)
    store_from = FIRST_FROM if a.month == FIRST_MONTH else m0 - dt.timedelta(days=12)
    todo = sorted(reg) if not a.only else a.only.split(",")
    cache = fw.newdir(raw, "funds")            # one file per fund: a crash or a re-run resumes from here
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M")
    rows, stats = [], {"funds": 0, "with_price": 0, "with_nav": 0, "yahoo_ok": 0, "new_funds": len(added)}
    for n, t in enumerate(todo + ["SPY"]):
        r = reg.get(t, {"nav_symbol": "", "first_price": "x"})
        cf = cache / f"{t}.json"
        c = json.loads(cf.read_text()) if cf.exists() else None
        if c is None:
            need_age = t != "SPY" and not r.get("first_price")
            fetch_from = min(store_from, AGE_FROM if a.month == FIRST_MONTH else m0 - dt.timedelta(days=400)) \
                if need_age else store_from
            px = nasdaq(t, "etf" if t == "SPY" else "stocks", fetch_from, m1)
            nav = nasdaq(r["nav_symbol"], "mutualfunds", store_from, m1) if r.get("nav_symbol") else {}
            fp = r.get("first_price", "")
            if need_age and px:
                ft = first_traded(px)
                fp = ft if ft and ft > (fetch_from + dt.timedelta(days=7)).isoformat() else f"before {fetch_from}"
            c = {"px": px, "nav": nav, "y": None, "first_price": fp}
        if c["y"] is None:                     # Yahoo again on a re-run if it failed or was skipped
            c["y"] = yahoo(t, store_from, m1)
        cf.write_text(json.dumps(c))
        px, nav, y = c["px"], c["nav"], c["y"]
        if t in reg and c["first_price"]:
            reg[t]["first_price"] = c["first_price"]
        days = sorted(d for d in set(px or {}) | set(nav or {}) if store_from.isoformat() <= d <= m1.isoformat())
        for d in days:
            cl, v, _ = (px or {}).get(d, (None, None, None))
            nv, _, na = (nav or {}).get(d, (None, None, None))
            rows.append({"kind": "day", "ticker": t, "date": d, "close": fmt(cl), "volume": fmt(v, 0),
                         "nav": fmt(nv), "adj_nav": fmt(na)})
        if y is not None:
            ypx, ydiv, yspl = y
            for d, v in ydiv.items():
                if store_from.isoformat() <= d <= m1.isoformat():
                    rows.append({"kind": "div", "ticker": t, "date": d, "value": fmt(float(v), 8)})
            for d, v in yspl.items():
                if store_from.isoformat() <= d <= m1.isoformat():
                    rows.append({"kind": "split", "ticker": t, "date": d, "value": fmt(float(v), 8)})
            if not any(d in (px or {}) for d in days):
                for d, (cl, v) in ypx.items():
                    if store_from.isoformat() <= d <= m1.isoformat():
                        rows.append({"kind": "yday", "ticker": t, "date": d, "close": fmt(float(cl)),
                                     "volume": fmt(v, 0)})
        n_px = sum(1 for d in days if d in (px or {}))
        n_nav = sum(1 for d in days if d in (nav or {}))
        rows.append({"kind": "fund", "ticker": t, "date": stamp,
                     "info": f"nav={r.get('nav_symbol', '')};listed={int(t in listed)};price_rows={n_px};"
                             f"nav_rows={n_nav};nasdaq={'ok' if px is not None else 'failed'};"
                             f"yahoo={'ok' if y is not None else 'failed'};first_price={c['first_price']}"})
        stats["funds"] += t != "SPY"
        stats["with_price"] += n_px > 0
        stats["with_nav"] += n_nav > 0
        stats["yahoo_ok"] += y is not None
        if n % 25 == 0:
            print(n, len(todo) + 1, t, n_px, n_nav, "yahoo ok" if y is not None else "yahoo missing", flush=True)
    if stats["yahoo_ok"] < stats["funds"] + 1:
        print(f"Yahoo missing for {stats['funds'] + 1 - stats['yahoo_ok']} funds: run the same command again later "
              "(it resumes and asks Yahoo only for those)", flush=True)
    rows.append({"kind": "meta", "ticker": "", "date": stamp,
                 "info": f"month={a.month};mid={int(a.mid)};from={store_from};to={m1};" +
                         ";".join(f"{k}={v}" for k, v in stats.items())
                         + (f";added={','.join(added)}" if added else "")})
    got, total = merge((raw / "test_snapshot.csv") if a.only else (SNAP / f"{a.month}.csv"), rows)
    if not a.only:
        with open(REG, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=REG_COLS)
            w.writeheader()
            for t in sorted(reg):
                w.writerow({c: reg[t].get(c, "") for c in REG_COLS})
    print(json.dumps({"month": a.month, "rows_added": got, "rows_in_file": total, **stats, "added": added}))


if __name__ == "__main__":
    main()
