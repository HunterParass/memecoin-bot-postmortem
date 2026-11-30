"""Descriptive tables: mean return by UTC hour and by session, per year; the first/last half-hour link per year."""
import numpy as np
import pandas as pd

import lib


def _t(x):
    x = np.asarray(x, dtype=float)
    x = x[np.isfinite(x)]
    if len(x) < 3 or x.std(ddof=1) == 0:
        return float("nan")
    return float(x.mean() / (x.std(ddof=1) / np.sqrt(len(x))))


def hourly(lp, start, end):
    """Hourly log returns in [start, end) as a DataFrame (time, year, hour, r)."""
    s, e = lib.point(start), lib.point(end)
    pts = np.arange(s, e, 2)
    r = lp[pts + 2] - lp[pts]
    t = lib.T0 + pts * lib.STEP
    return pd.DataFrame({"year": t.year, "hour": t.hour, "r": r})


def hour_profile(lp, start, end):
    """By UTC hour: mean (%), t-statistic, share of up hours; also each year's mean (%)."""
    h = hourly(lp, start, end).dropna()
    g = h.groupby("hour")["r"]
    out = pd.DataFrame({"mean_pct": g.mean() * 100, "t": g.apply(_t), "up_share": g.apply(lambda x: (x > 0).mean()),
                        "n": g.size()})
    by_year = h.pivot_table(index="hour", columns="year", values="r", aggfunc="mean") * 100
    return out, by_year


def daily_sessions(lp, start, end):
    """Per UTC day: the log return of each 8-hour block, the whole day, and (weekdays) US stock hours and the rest."""
    s, e = lib.point(start), lib.point(end)
    d0 = np.arange(s, e, 48)
    days = lib.T0 + d0 * lib.STEP
    df = pd.DataFrame({"day": days, "year": days.year})
    for name, (hr, L) in (("A", (0, 8)), ("E", (8, 8)), ("U", (16, 8))):
        df[name] = lp[d0 + 2 * hr + 2 * L] - lp[d0 + 2 * hr]
    df["day_total"] = lp[d0 + 48] - lp[d0]
    o, c = lib.ny_hours(start, end)
    ny = pd.Series(lp[c] - lp[o], index=lib.T0 + (o // 48 * 48) * lib.STEP)
    df["NY"] = ny.reindex(df["day"]).to_numpy()
    df["not_NY"] = np.where(np.isfinite(df["NY"]), df["day_total"] - df["NY"], df["day_total"])
    return df


def session_by_year(lp, start, end):
    """Per year and session: mean daily log return (%), t, share of up days, and the year's summed log return (%):
    what holding only that session would have made before costs."""
    df = daily_sessions(lp, start, end)
    rows = []
    for (yr), g in df.groupby("year"):
        for col in ("A", "E", "U", "NY", "not_NY", "day_total"):
            x = g[col].dropna()
            rows.append({"year": int(yr), "session": col, "days": len(x), "mean_pct": x.mean() * 100, "t": _t(x),
                         "up_share": float((x > 0).mean()), "sum_log_pct": x.sum() * 100})
    return pd.DataFrame(rows)


def session_overall(lp, start, end):
    df = daily_sessions(lp, start, end)
    rows = []
    for col in ("A", "E", "U", "NY", "not_NY", "day_total"):
        x = df[col].dropna()
        rows.append({"session": col, "days": len(x), "mean_pct": x.mean() * 100, "t": _t(x),
                     "up_share": float((x > 0).mean()), "ann_log_pct": x.mean() * 365 * 100})
    return pd.DataFrame(rows)


def momentum_by_year(trades):
    """Correlation of the last half-hour on the first, hit rate (same sign), mean gross and net per trade (%)."""
    t = trades.dropna(subset=["sig", "last"])
    t = t[t["side"] != 0]
    rows = []
    for yr, g in list(t.groupby(t["day"].dt.year)) + [("all", t)]:
        rows.append({"year": yr, "trades": len(g), "corr": float(np.corrcoef(g["sig"], g["last"])[0, 1]),
                     "hit_rate": float((np.sign(g["sig"]) == np.sign(g["last"])).mean()),
                     "gross_pct": g["gross"].mean() * 100, "net_pct": g["net"].mean() * 100,
                     "abs_last_pct": g["last"].abs().mean() * 100})
    return pd.DataFrame(rows)
