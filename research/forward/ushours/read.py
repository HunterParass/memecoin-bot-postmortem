"""USHOURS forward read (research/forward/REGISTER.md, section USHOURS). Frozen on Dec 1, 2026.

The rule (round8/sessions V4, "avoid US hours", moved to the perpetual with maker fees): hold a 1x long in Binance's
BTCUSDT USD-M perpetual at all times except US stock hours (Mon-Fri 09:30-16:00 New York time, daylight saving
handled, US holidays not removed); out (USDT) during them. As in the source, the rule trades in cycles from each US
close to the next US open inside the window, and starts and ends the window in cash. Prices are 30-minute closes on
the hour or half-hour (the last trade before the boundary). Costs: 0.03% a side (0.02% maker fee + 0.01% slippage,
the source's "low" perpetual level). Funding: paid or received at every settlement while long (a settlement at the
exit instant is not paid; at the entry instant it is). Compared with holding the same perpetual through the window
(one entry, one exit, every settlement), and with two random-hours nulls (the source's, plus funding).

  python -I read.py --read interim|final          the registered reads (refuse to run before their dates)
  python -I read.py --historical START END        validation on a past window (END before 2026-12-01)
Options: --raw DIR, --out FILE, --spot (the source's spot version: spot prices, 0.12% a side, no funding).

Copied byte for byte from research/quant/round8/sessions/: lib.py (engine, bootstrap, nulls) and common.py.
"""
import argparse
import datetime as dt
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
import lib  # noqa: E402
from common import KCOLS, T0, read_zip_csv, to_ms  # noqa: E402

import fwcommon as fw  # noqa: E402

WINDOW = (dt.date(2026, 12, 1), dt.date(2027, 12, 1))
READS = {"interim": {"end": dt.date(2027, 6, 1), "not_before": dt.date(2027, 6, 8)},
         "final": {"end": dt.date(2027, 12, 1), "not_before": dt.date(2027, 12, 8)}}
COST_MAKER = 0.0003            # a side: 0.02% maker + 0.01% slippage (the source's "low" perpetual cost)
COST_TAKER = 0.0007            # a side: the source's base perpetual cost (context only)
COST_SPOT = 0.0012             # a side: the source's base spot cost (context and the spot validation)
ALPHA, ALPHA_EARLY = 0.05, 0.001
SEED = lib.SEED + 4            # the source's seed for V4
B = 20_000
SYM = "BTCUSDT"
VISION = "https://data.binance.vision/data"
T0MS = int(T0.value // 10**6)


def days_needed(start: dt.date, end: dt.date):
    """UTC days whose 30-minute bars the window needs: the day before the start (its last bar gives the price at the
    start) to the day before the end."""
    return [start - dt.timedelta(days=1) + dt.timedelta(days=k) for k in range((end - start).days + 1)]


def fetch_klines(raw: Path, kind: str, start: dt.date, end: dt.date) -> Path:
    """30-minute klines (kind 'perp' or 'spot'): monthly zips for whole months, daily zips otherwise (or when a
    monthly file is not there yet)."""
    pre = {"perp": "futures/um", "spot": "spot"}[kind]
    d = fw.newdir(raw, f"{kind}_30m")
    need = days_needed(start, end)
    by_month = {}
    for x in need:
        by_month.setdefault(x.strftime("%Y-%m"), []).append(x)
    for m, ds in sorted(by_month.items()):
        y, mo = int(m[:4]), int(m[5:])
        n_days = (dt.date(y + mo // 12, mo % 12 + 1, 1) - dt.date(y, mo, 1)).days
        got = False
        if len(ds) == n_days:
            f = d / f"{SYM}-30m-{m}.zip"
            if f.exists():
                continue
            b = fw.get(f"{VISION}/{pre}/monthly/klines/{SYM}/30m/{SYM}-30m-{m}.zip", ok404=True)
            if b is not None:
                f.write_bytes(b)
                got = True
        if not got:
            for x in ds:
                f = d / f"{SYM}-30m-{x}.zip"
                if f.exists():
                    continue
                b = fw.get(f"{VISION}/{pre}/daily/klines/{SYM}/30m/{SYM}-30m-{x}.zip", ok404=True)
                if b is None:
                    sys.exit(f"missing {kind} 30-minute file for {x}: run later")
                f.write_bytes(b)
    return d


def fetch_funding(raw: Path, start: dt.date, end: dt.date) -> Path:
    d = fw.newdir(raw, "funding")
    m = dt.date(start.year, start.month, 1)
    while m < end:
        f = d / f"{SYM}-fundingRate-{m:%Y-%m}.zip"
        if not f.exists():
            b = fw.get(f"{VISION}/futures/um/monthly/fundingRate/{SYM}/{SYM}-fundingRate-{m:%Y-%m}.zip", ok404=True)
            if b is None:
                sys.exit(f"missing funding file for {m:%Y-%m}: run later (monthly files appear a few days after)")
            f.write_bytes(b)
        m = dt.date(m.year + m.month // 12, m.month % 12 + 1, 1)
    return d


def load_prices(folder: Path, end: dt.date):
    """Log price at every grid point up to the end (point j: the close of the bar opening at j - 1), carried forward
    over missing bars (counted)."""
    n = lib.point(pd.Timestamp(end))
    close = np.full(n, np.nan)
    for f in sorted(folder.glob("*.zip")):
        df = read_zip_csv(f, names=KCOLS)
        i = (to_ms(df.iloc[:, 0]) - T0MS) // 1_800_000
        ok = (i >= 0) & (i < n)
        close[i[ok]] = df.iloc[:, 4].to_numpy(dtype="float64")[ok]
    first = int(np.argmax(np.isfinite(close)))
    missing = int((~np.isfinite(close[first:])).sum())
    c = pd.Series(close).ffill().to_numpy()
    p = np.full(n + 1, np.nan)
    p[1:] = c
    p[: first + 1] = np.nan
    return np.log(p), missing


def load_funding(folder: Path):
    """Settlements as (grid point, rate); Binance's stamps carry a few ms of jitter, so they are rounded."""
    pts, rates = [], []
    for f in sorted(folder.glob("*.zip")):
        df = read_zip_csv(f, names=["calc_time", "funding_interval_hours", "last_funding_rate"])
        ms = to_ms(df.iloc[:, 0])
        pts.append(np.rint((ms - T0MS) / 1_800_000).astype(np.int64))
        rates.append(pd.to_numeric(df.iloc[:, -1]).to_numpy(dtype="float64"))
    if not pts:
        return np.zeros(0, np.int64), np.zeros(0)
    p, r = np.concatenate(pts), np.concatenate(rates)
    o = np.argsort(p)
    return p[o], r[o]


def funding_daily(pos, fpts, frates, s, e):
    """Daily log funding of a 1x long: log(1 - rate) at each settlement held (pos at its grid point), by UTC day."""
    out = np.zeros((e - s) // 48)
    k = (fpts >= s) & (fpts < e)
    for p, r in zip(fpts[k], frates[k]):
        if pos[p - s]:
            out[(p - s) // 48] += np.log1p(-r)
    return out


def rule_pos(start, end):
    s, e = lib.point(start), lib.point(end)
    ent, ext = lib.avoid_ny_cycles(start, end)
    pos = np.zeros(e - s, dtype=bool)
    for a, b in zip(ent, ext):
        pos[a - s: b - s] = True
    return pos, ent, ext


def perp_ny_null(lp, fpts, frates, start, end, c, B=B, seed=SEED, chunk=500, circular=False):
    """lib.random_ny_null with funding: on each weekday an out-of-market block as long as that day's US stock hours,
    at a random half-hour start in the UTC day (anchored: 00:00-17:30, no wrap; circular: any start, wrapping to the
    same day's 00:00). A settlement inside the block is not paid. Same random draws as lib.random_ny_null."""
    s, e = lib.point(start), lib.point(end)
    k = (fpts >= s) & (fpts < e)
    fund_all = float(np.log1p(-frates[k]).sum())
    total = lp[e] - lp[s] + fund_all
    o, cl = lib.ny_hours(start, end)
    ln = cl - o
    day0 = (o // 48) * 48
    F = np.zeros((len(o), 48))
    row = {d: i for i, d in enumerate(day0)}
    for p, r in zip(fpts[k], frates[k]):
        i = row.get((p // 48) * 48)
        if i is not None:
            F[i, p % 48] += np.log1p(-r)
    Q = lp[day0[:, None] + np.arange(1, 49)[None, :]] - lp[day0[:, None] + np.arange(48)[None, :]] + F
    C = np.concatenate([np.zeros((len(o), 1)), np.cumsum(np.concatenate([Q, Q], axis=1), axis=1)], axis=1)
    rows = np.arange(len(o))
    t_rule = o - day0
    rule_out = (C[rows, t_rule + ln] - C[rows, t_rule]).sum()
    fixed = len(o) * 2 * np.log1p(-c)
    rule = total - rule_out + fixed
    rng = np.random.default_rng(seed)
    tot = []
    for i in range(0, B, chunk):
        m = min(chunk, B - i)
        if circular:
            t = rng.integers(0, 48, size=(m, len(o)))
        else:
            t = rng.integers(0, 48 - ln[None, :] + 1, size=(m, len(o)))
        out = (C[rows[None, :], t + ln[None, :]] - C[rows[None, :], t]).sum(axis=1)
        tot.append(total - out + fixed)
    tot = np.concatenate(tot)
    return float(rule), tot, float((1 + (tot >= rule).sum()) / (B + 1))


def evaluate(lp, fpts, frates, start, end, c=COST_MAKER, early=False, b=B, seed=SEED):
    """The rule against holding the same perpetual, both with funding; the source's bootstrap and both nulls."""
    st, en = pd.Timestamp(start), pd.Timestamp(end)
    s, e = lib.point(st), lib.point(en)
    if not np.isfinite(lp[s: e + 1]).all():
        sys.exit("prices missing inside the window")
    pos, ent, ext = rule_pos(st, en)
    rule_d = lib.daily_series(lp, ent, ext, c, st, en) + funding_daily(pos, fpts, frates, s, e)
    hold_d = lib.hold_daily(lp, st, en, c) + funding_daily(np.ones(e - s, bool), fpts, frates, s, e)
    t = lib.vs_hold_test(rule_d, hold_d, B=b, seed=seed)
    r1, n1, p1 = perp_ny_null(lp, fpts, frates, st, en, c, B=b, seed=seed)
    r2, n2, p2 = perp_ny_null(lp, fpts, frates, st, en, c, B=b, seed=seed, circular=True)
    a = ALPHA_EARLY if early else ALPHA
    passes = bool(t["d_ann_log"] > 0 and t["d_sharpe"] > 0 and t["p_ret"] < a and t["p_sharpe"] < a
                  and p1 < a and p2 < a)
    k = (fpts >= s) & (fpts < e)
    return {"window": [str(st), str(en)], "cost_a_side": c, "cycles": int(len(ent)),
            "time_in_market": float(pos.mean()), "settlements": int(k.sum()),
            "settlements_held_by_rule": int(pos[fpts[k] - s].sum()),
            "rule": lib.stats(rule_d, len(ent)), "hold_perp": lib.stats(hold_d, 1),
            "rule_funding_ann_log": float(funding_daily(pos, fpts, frates, s, e).sum() / (len(rule_d) / 365)),
            "hold_funding_ann_log": float(np.log1p(-frates[k]).sum() / (len(rule_d) / 365)),
            "test": {**t, "p_random": p1, "p_random_circular": p2, "null_rule_total_log": r1,
                     "null_median_total_log": float(np.median(n1)),
                     "null_circular_median_total_log": float(np.median(n2))},
            "alpha_used": a, "passes": passes, "verdict": "PASS" if passes else "FAIL",
            "_daily": {"rule": rule_d.tolist(), "hold": hold_d.tolist()}}


def spot_context(start: dt.date, end: dt.date):
    """Holding BTC spot over the window (context, not the bar): Binance's daily opens at the two ends."""
    out = []
    for x in (start, end):
        ms = int(dt.datetime(x.year, x.month, x.day, tzinfo=dt.timezone.utc).timestamp() * 1000)
        k = json.loads(fw.get(f"https://data-api.binance.vision/api/v3/klines?symbol={SYM}&interval=1d"
                              f"&startTime={ms}&limit=1"))
        if not k or k[0][0] != ms:
            return None
        out.append(float(k[0][1]))
    g = np.log(out[1] / out[0]) + 2 * np.log1p(-COST_SPOT)
    return {"open_start": out[0], "open_end": out[1], "net_log": float(g), "usd_2000": float(2000 * np.exp(g))}


def main():
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--read", choices=list(READS))
    g.add_argument("--historical", nargs=2, metavar=("START", "END"))
    ap.add_argument("--raw")
    ap.add_argument("--out")
    ap.add_argument("--spot", action="store_true", help="the source's spot version (validation only)")
    a = ap.parse_args()
    if a.read:
        start, end = WINDOW[0], READS[a.read]["end"]
        fw.guard("forward", end, READS[a.read]["not_before"])
        mode, early = a.read, a.read == "interim"
        if a.spot:
            sys.exit("--spot is for validation only")
    else:
        start, end = (dt.date.fromisoformat(x) for x in a.historical)
        fw.guard("historical", end)       # end itself (an exclusive end) must be before the registration day
        mode, early = "historical", False
    raw = Path(a.raw) if a.raw else fw.newdir(fw.SCRATCH, f"ushours_{mode}")
    kind = "spot" if a.spot else "perp"
    lp, missing = load_prices(fetch_klines(raw, kind, start, end), end)
    if a.spot:
        fpts, frates, c = np.zeros(0, np.int64), np.zeros(0), COST_SPOT
    else:
        fpts, frates = load_funding(fetch_funding(raw, start, end))
        c = COST_MAKER
    res = evaluate(lp, fpts, frates, start, end, c=c, early=early)
    res["mode"], res["instrument"], res["missing_bars_filled"] = mode, kind, missing
    if not a.spot:
        ctx = evaluate(lp, fpts, frates, start, end, c=COST_TAKER, b=2000)
        res["context_taker_cost"] = {k: ctx[k] for k in ("rule", "hold_perp")}
        res["context_hold_spot"] = spot_context(start, end)
    out = Path(a.out) if a.out else raw / "result.json"
    out.write_text(json.dumps(res, indent=1, default=float))
    print(json.dumps({k: v for k, v in res.items() if k != "_daily"}, indent=1, default=float))


if __name__ == "__main__":
    main()
