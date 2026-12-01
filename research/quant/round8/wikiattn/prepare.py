"""Build the weekly panel from the raw downloads (no strategy, no verdict).

  python -I prepare.py views      -> <scratch>/panel/views_daily.npz   (summed daily views per coin)
  python -I prepare.py panel      -> <scratch>/panel/panel.npz          (weekly J, universe, spot returns, T-bills)
                                     universe_counts.csv, perps_needed.json (repo; no returns in either)
  python -I prepare.py perps      -> adds perpetual returns and funding to panel.npz

Definitions (PLAN.md section 4): decisions on Mondays 00:00 UTC from 2018-01-01 to 2026-11-23; views of the 7 days
ending 2 days before the decision; baseline = median of the B weekly sums before; J = ln((W0+1)/(B+1)).
"""
import csv
import os
import sys
from datetime import date, datetime, timedelta, timezone

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I leaves the script's folder off the path
from coins import CANDIDATES, SEGMENT_END  # noqa: E402
from common import HERE, SCRATCH, dump, load  # noqa: E402

D0 = date(2017, 6, 1)          # first day of views
DAYS = (date(2026, 11, 30) - D0).days  # day index range [0, DAYS)
FIRST_DEC, LAST_DEC = date(2018, 1, 1), date(2026, 11, 23)
DECS = [FIRST_DEC + timedelta(weeks=i) for i in range((LAST_DEC - FIRST_DEC).days // 7 + 1)]
BASES = (4, 8, 13)
MIN_BASE8 = 70        # views a week
MIN_VOL = 5e6         # median daily quote volume, USDT, 28 days
MIN_SPOT_DAYS = 56
MIN_ARTICLE_DAYS = 98  # article existed this long before the 7-day window
MIN_WEEK_VIEWS = 7     # ... with views in every one of those 13 weeks (no break, e.g. a spell in draft space)
TOP_N = 20
BLIND = date(2026, 10, 17)
PANEL = SCRATCH / "panel"


def di(d):
    return (d - D0).days


def parse_day(s):
    return date(int(s[:4]), int(s[4:6]), int(s[6:8])) if "-" not in s else date.fromisoformat(s)


def kept():
    return load(HERE / "decisions.json")["kept"]


def title_intervals(v):
    """Days each title counts for the article: while it was the title, and (not current) afterwards only if it
    still redirects to the article. Returns {title: boolean day mask}."""
    moves = sorted(v["moves"], key=lambda m: m["time"])
    cur = v["article"]
    still = {m["from"]: m["still_redirects_here"] for m in moves}
    main = {m["from"]: m["main_namespace"] for m in moves}
    main[cur] = True
    titles = [cur] + [m["from"] for m in moves if m["from"] != cur]
    masks = {}
    for title in dict.fromkeys(titles):
        if not main.get(title, False):
            continue
        # a title is the article's title from a move into it (or the window's start, if its first event is a move
        # out of it) to the next move out of it (inclusive of the move day; or the window's end)
        ev = [(di(date.fromisoformat(m["time"][:10])), "in" if m["to"] == title else "out")
              for m in moves if title in (m["to"], m["from"])]
        mk = np.zeros(DAYS, bool)
        start = 0 if (not ev or ev[0][1] == "out") else None
        last_end = -1
        for d, kind in ev:
            if kind == "in" and start is None:
                start = d
            elif kind == "out" and start is not None:
                mk[max(start, 0):d + 1] = True
                last_end, start = d, None
        if start is not None:
            mk[max(start, 0):] = True
        elif title != cur and still.get(title, False):
            mk[last_end + 1:] = True  # afterwards a redirect to the article: its traffic still lands there
        masks[title] = mk
    return masks


def views():
    amap = load(HERE / "article_map.json")["coins"]
    out, first = {}, {}
    for coin in kept():
        v = amap[coin]
        masks = title_intervals(v)
        titles = [v["article"]] + [m["from"] for m in v["moves"] if m["main_namespace"]]
        seen, tot = [], np.zeros(DAYS)
        for i, t in enumerate(titles):
            if t in seen:
                continue
            seen.append(t)
            f = SCRATCH / "views" / f"{coin}__{i}.csv"
            arr = np.zeros(DAYS)
            for r in csv.DictReader(f.open()):
                k = di(parse_day(r["date"]))
                if 0 <= k < DAYS:
                    arr[k] = float(r["views"])
            tot += np.where(masks.get(t, np.zeros(DAYS, bool)), arr, 0.0)
        out[coin] = tot
        nz = np.nonzero(tot)[0]
        first[coin] = int(nz[0]) if len(nz) else DAYS
    PANEL.mkdir(parents=True, exist_ok=True)
    coins = sorted(out)
    np.savez_compressed(PANEL / "views_daily.npz", coins=np.array(coins),
                        views=np.array([out[c] for c in coins]), first=np.array([first[c] for c in coins]))
    print(f"{len(coins)} coins of daily views")


def load_ohlc(path):
    rows = {}
    if path.exists():
        for r in csv.DictReader(path.open()):
            rows[date.fromisoformat(r["date"])] = (float(r["close"]), float(r["quote_volume"]))
    return rows


def coin_series(coin, syms, folder, end_rule=True):
    """Daily close, quote volume and symbol id per coin across its symbols in date order; a later symbol's candles
    are used only after the earlier symbol's last used candle. Returns arrays over the day index."""
    close = np.full(DAYS, np.nan)
    vol = np.zeros(DAYS)
    sym = np.full(DAYS, -1)
    last = -1
    for j, s in enumerate(syms):
        rows = load_ohlc(SCRATCH / folder / f"{s}.csv")
        end = SEGMENT_END.get((coin, s)) if end_rule else None
        used = []
        for d, (c, v) in sorted(rows.items()):
            k = di(d)
            if k < 0 or k >= DAYS or k <= last:
                continue
            if end and d > date.fromisoformat(end):
                continue
            close[k], vol[k], sym[k] = c, v, j
            used.append(k)
        if used:
            last = max(last, max(used))
    return close, vol, sym


def week_returns(close, sym, dec_idx):
    """Return over each decision week on the symbol held at entry; forced exit if that symbol has no close on the
    exit Sunday (sold at its last close in the week, or at the entry close if none)."""
    T = len(dec_idx)
    r = np.full(T, np.nan)
    forced = np.zeros(T, bool)
    for t, k in enumerate(dec_idx):
        e = k - 1
        if e < 0 or np.isnan(close[e]):
            continue
        x = e + 7
        if x < DAYS and sym[x] == sym[e] and not np.isnan(close[x]):
            r[t] = close[x] / close[e] - 1
            continue
        forced[t] = True
        px = close[e]
        for j in range(e + 1, min(e + 8, DAYS)):
            if sym[j] == sym[e] and not np.isnan(close[j]):
                px = close[j]
        r[t] = px / close[e] - 1
    return r, forced


def tbill_weekly(dec_idx):
    rates = {}
    for y in range(2017, 2027):
        f = SCRATCH / "tbill" / f"{y}.csv"
        rd = csv.DictReader(f.open())
        col = [c for c in rd.fieldnames if "13 WEEK" in c.upper() and "COUPON" in c.upper()]
        assert col, rd.fieldnames
        for r in rd:
            if r[col[0]].strip():
                rates[datetime.strptime(r["Date"], "%m/%d/%Y").date()] = float(r[col[0]])
    days = sorted(rates)
    out = []
    for k in dec_idx:
        sun = D0 + timedelta(days=k - 1)
        prev = [d for d in days if d <= sun][-1]
        out.append((1 + rates[prev] / 100) ** (7 / 365) - 1)
    return np.array(out)


def panel():
    V = np.load(PANEL / "views_daily.npz")
    coins = list(V["coins"])
    views, first = V["views"], V["first"]
    cand = {c[0]: c for c in CANDIDATES}
    dec_idx = np.array([di(d) for d in DECS])
    T, N = len(DECS), len(coins)
    J = {b: np.full((T, N), np.nan) for b in BASES}
    base8 = np.full((T, N), np.nan)
    vol28 = np.zeros((T, N))
    ok_spot = np.zeros((T, N), bool)
    r_spot = np.full((T, N), np.nan)
    forced = np.zeros((T, N), bool)
    past1 = np.full((T, N), np.nan)
    first_spot = {}
    jumps = []
    for n, c in enumerate(coins):
        close, vol, sym = coin_series(c, cand[c][1], "spot")
        have = np.nonzero(~np.isnan(close))[0]
        first_spot[c] = int(have[0]) if len(have) else DAYS
        # same-symbol day-over-day moves beyond 20x either way (redenomination check)
        for a, b in zip(have[:-1], have[1:]):
            if b == a + 1 and sym[a] == sym[b]:
                q = close[b] / close[a]
                if q > 20 or q < 1 / 20:
                    jumps.append([c, str(D0 + timedelta(days=int(b))), round(float(q), 4)])
        rr, ff = week_returns(close, sym, dec_idx)
        r_spot[:, n], forced[:, n] = rr, ff
        for t, k in enumerate(dec_idx):
            w0 = views[n, k - 8:k - 1].sum()
            sums = [views[n, k - 8 - 7 * j:k - 1 - 7 * j].sum() for j in range(1, 14)]
            for b in BASES:
                J[b][t, n] = np.log((w0 + 1) / (np.median(sums[:b]) + 1))
            base8[t, n] = np.median(sums[:8])
            vol28[t, n] = np.median(vol[k - 28:k])
            e = k - 1
            if not np.isnan(close[e]) and not np.isnan(close[e - 7]) and sym[e] == sym[e - 7]:
                past1[t, n] = close[e] / close[e - 7] - 1
            ok_spot[t, n] = (not np.isnan(close[e])) and first_spot[c] <= k - MIN_SPOT_DAYS
    # the article existed in the main namespace without a break: each of the 13 weeks before the window has views
    # (pages moved to draft space for a while, e.g. Cardano 2018-2020, have none)
    wk = np.array([[[views[n, k - 8 - 7 * j:k - 1 - 7 * j].sum() for j in range(1, 14)] for n in range(N)]
                   for k in dec_idx])
    art_ok = np.array([[first[n] <= k - 8 - MIN_ARTICLE_DAYS for n in range(N)] for k in dec_idx]) & \
        (wk.min(axis=2) >= MIN_WEEK_VIEWS)
    blind_ok = np.array([D0 + timedelta(days=first_spot[c]) < BLIND for c in coins])
    elig = ok_spot & (vol28 >= MIN_VOL) & art_ok & (base8 >= MIN_BASE8) & blind_ok[None, :]
    universe = np.zeros((T, N), bool)
    for t in range(T):
        idx = np.nonzero(elig[t])[0]
        top = idx[np.argsort(-vol28[t, idx], kind="stable")][:TOP_N]
        universe[t, top] = True
    tb = tbill_weekly(dec_idx)
    np.savez_compressed(PANEL / "panel.npz", coins=np.array(coins), decs=np.array([str(d) for d in DECS]),
                        J4=J[4], J8=J[8], J13=J[13], base8=base8, vol28=vol28, elig=elig, universe=universe,
                        r_spot=r_spot, forced=forced, past1=past1, tbill=tb)
    with open(HERE / "universe_counts.csv", "w") as fh:
        fh.write("decision_monday,eligible,universe,members\n")
        for t, d in enumerate(DECS):
            mem = " ".join(coins[n] for n in np.nonzero(universe[t])[0])
            fh.write(f"{d},{int(elig[t].sum())},{int(universe[t].sum())},{mem}\n")
    dump({"note": "same-symbol day-over-day close changes beyond 20x either way (checked by hand)", "jumps": jumps},
         HERE / "jumps.json")
    # perpetuals: every perp symbol of a coin that is in the universe in some week from Jan 2020
    t2020 = DECS.index(date(2019, 12, 30))
    ever = sorted({coins[n] for n in np.nonzero(universe[t2020:].any(axis=0))[0]})
    dump({"note": "coins in the universe at some week from Dec 30, 2019; their USD-M perp symbols",
          "coins": ever, "symbols": {s: [] for c in ever for s in cand[c][2]}}, HERE / "perps_needed.json")
    print(f"T={T} N={N}; universe size median {np.median(universe.sum(1)):.0f}, min {universe.sum(1).min()};"
          f" {len(jumps)} jumps flagged; {len(ever)} coins need perps")


def perps():
    P = dict(np.load(PANEL / "panel.npz"))
    coins = list(P["coins"])
    cand = {c[0]: c for c in CANDIDATES}
    dec_idx = np.array([di(date.fromisoformat(str(d))) for d in P["decs"]])
    T, N = len(dec_idx), len(coins)
    r_perp = np.full((T, N), np.nan)
    forced_p = np.zeros((T, N), bool)
    fund = np.full((T, N), np.nan)
    ok_perp = np.zeros((T, N), bool)
    # the archive's end: the last week whose funding payments are all published (BTC's file is the reference)
    bt = [int(r["time_ms"]) for r in csv.DictReader((SCRATCH / "funding" / "BTCUSDT.csv").open())]
    cover_end = max(bt) + 8 * 3_600_000
    week_end = np.array([(datetime.combine(D0 + timedelta(days=int(k) + 7), datetime.min.time(), timezone.utc)
                          .timestamp() * 1000) - 60_000 for k in dec_idx])
    fund_last_t = int(np.nonzero(week_end <= cover_end)[0].max())
    for n, c in enumerate(coins):
        syms = cand[c][2]
        if not syms or not all((SCRATCH / "perp" / f"{s}.csv").exists() for s in syms):
            continue
        close, vol, sym = coin_series(c, syms, "perp")
        have = np.nonzero(~np.isnan(close))[0]
        if not len(have):
            continue
        fp = int(have[0])
        rr, ff = week_returns(close, sym, dec_idx)
        r_perp[:, n], forced_p[:, n] = rr, ff
        # funding: payments at [Monday 00:00, next Monday 00:00) on the symbol held at entry
        pay = []
        for j, s in enumerate(syms):
            for r in csv.DictReader((SCRATCH / "funding" / f"{s}.csv").open()):
                pay.append((int(r["time_ms"]), j, float(r["rate"])))
        pay.sort()
        tms = np.array([p[0] for p in pay]) if pay else np.zeros(0)
        first_pay = tms[0] if len(tms) else None
        for t, k in enumerate(dec_idx):
            e = k - 1
            if np.isnan(close[e]) or t > fund_last_t:
                continue
            a = (datetime.combine(D0 + timedelta(days=int(k)), datetime.min.time(), timezone.utc).timestamp()
                 * 1000) - 60_000
            b = a + 7 * 86_400_000
            if first_pay is None or first_pay > a:
                continue  # no funding record yet for this week
            lo, hi = np.searchsorted(tms, a), np.searchsorted(tms, b)
            fund[t, n] = sum(p[2] for p in pay[lo:hi] if p[1] == sym[e])
            ok_perp[t, n] = fp <= k - 28
    P.update(r_perp=r_perp, forced_perp=forced_p, funding=fund, ok_perp=ok_perp, fund_last_t=np.array(fund_last_t))
    np.savez_compressed(PANEL / "panel.npz", **P)
    print("perps added:", int(ok_perp.any(axis=0).sum()), "coins with perps; funding archive covers decisions to",
          P["decs"][fund_last_t])


if __name__ == "__main__":
    {"views": views, "panel": panel, "perps": perps}[sys.argv[1]]()
