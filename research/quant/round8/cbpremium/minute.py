"""Variant 5 at minute resolution (descriptive, after the scored run): BTC's premium minute by minute on the sample
days (one random day a month), the event windows and the days of the 10 largest hourly gaps.

Writes minute.json.
"""
import glob
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import engine as E  # noqa: E402
from common import EVENT_DAYS, HERE, ROOT, load_all, sample_days  # noqa: E402

LADDER = [0.001, 0.0025, 0.005, 0.01, 0.02]
COSTS = {"pro, inventory (0.10%)": 0.001, "small account (1.0%)": 0.01, "Coinbase app (2.1%)": 0.021}


def cb_minutes(folder, prod):
    frames = []
    for path in sorted(glob.glob(os.path.join(ROOT, folder, f"{prod}-60-*.jsonl"))):
        rows = []
        with open(path) as f:
            for line in f:
                if line.strip():
                    rows += json.loads(line)["rows"]
        if rows:
            a = np.array(rows, dtype=float)
            frames.append(pd.Series(a[:, 4], index=pd.to_datetime(a[:, 0].astype(np.int64), unit="s", utc=True)))
    s = pd.concat(frames)
    return s[~s.index.duplicated()].sort_index()


def bn_minutes(folder, sym):
    from common import _read_zip, _times
    frames = []
    for path in sorted(glob.glob(os.path.join(ROOT, folder, f"{sym}-1m-*.zip"))):
        df = _read_zip(path)
        frames.append(pd.Series(df.iloc[:, 4].astype(float).to_numpy(), index=_times(df.iloc[:, 0])))
    s = pd.concat(frames)
    return s[~s.index.duplicated()].sort_index()


def minute_premium(cbf, bnf, u_hour):
    c = cb_minutes(cbf, "BTC-USD")
    b = bn_minutes(bnf, "BTCUSDT")
    try:
        cu = cb_minutes(cbf, "USDT-USD")
    except ValueError:
        cu = pd.Series(dtype=float)
    uc = 1.0 / bn_minutes(bnf, "USDCUSDT")
    mins = c.index.union(b.index)
    u1 = cu.reindex(cu.index.union(mins)).ffill(limit=60).reindex(mins)
    u2 = uc.reindex(uc.index.union(mins)).ffill(limit=60).reindex(mins)
    u3 = u_hour.reindex(mins.floor("h")).to_numpy()
    u = u1.combine_first(u2).fillna(pd.Series(u3, index=mins))
    df = pd.DataFrame({"c": c.reindex(mins), "b": b.reindex(mins), "u": u}).dropna()
    return df["c"] / (df["b"] * df["u"]) - 1, df


def stats(p, df):
    """Ladder shares, persistence and captures on a set of whole days of minute premia."""
    out = {"minutes": int(len(p)), "days": int(len(set(p.index.date))),
           "max": float(p.max()), "min": float(p.min()), "abs_mean": float(p.abs().mean())}
    nxt = p.shift(-1, freq="min").reindex(p.index)
    later = p.shift(-60, freq="min").reindex(p.index)
    for th in LADDER:
        hit = p.abs() > th
        out[f"{th:.4f}"] = {
            "share_minutes": float(hit.mean()),
            "share_still_after_1min": float(((np.sign(nxt) == np.sign(p)) & (nxt.abs() > th))[hit].mean())
            if hit.any() else None,
            "share_still_after_60min": float(((np.sign(later) == np.sign(p)) & (later.abs() > th))[hit].mean())
            if hit.any() else None}
    caps = {}
    for name, cost in COSTS.items():
        hit = p.abs() > cost
        if name.startswith("pro"):
            net = (np.sign(p) * nxt - cost)[hit].dropna()
        else:  # move the coins: sell an hour later where it was dear (the coin's own move included)
            b60 = df["b"].shift(-60, freq="min").reindex(p.index)
            u60 = df["u"].shift(-60, freq="min").reindex(p.index)
            b, u, c = df["b"].reindex(p.index), df["u"].reindex(p.index), df["c"].reindex(p.index)
            up = b60 * u60 * (1 + later) / (b * u) - 1
            dn = b60 * u60 / c - 1
            fee = 0.0002 * b * u / 2000 + 5 / 2000
            net = (pd.Series(np.where(p > 0, up, dn), index=p.index) - cost - fee)[hit].dropna()
        caps[name] = {"minutes_above_cost": int(hit.sum()), "mean_net_capture": float(net.mean()) if len(net) else None,
                      "share_positive": float((net > 0).mean()) if len(net) else None}
    out["captures"] = caps
    return out


def main():
    d = load_all()
    prem = E.premia(d, pd.Timestamp("2026-11-30", tz="UTC"))
    p, df = minute_premium("coinbase_minute", "binance_minute", prem["U"])
    out = {"note": "BTC premium, minute closes; one random day a month + event windows (PLAN section 3)."}
    samp = set(sample_days())
    ps = p[np.isin(p.index.date, list(samp))]
    out["sample_days_all"] = stats(ps, df)
    out["sample_days_by_year"] = {str(y): stats(g, df) for y, g in ps.groupby(ps.index.year)}
    ev = {}
    for name, (a, b) in EVENT_DAYS.items():
        g = p[(p.index >= pd.Timestamp(a, tz="UTC")) & (p.index < pd.Timestamp(b, tz="UTC") + pd.Timedelta(days=1))]
        if len(g):
            s = stats(g, df)
            s["max_at"], s["min_at"] = str(g.idxmax()), str(g.idxmin())
            ev[name] = s
    out["events"] = ev
    if os.path.isdir(os.path.join(ROOT, "coinbase_minute_extra")):
        px, dfx = minute_premium("coinbase_minute_extra", "binance_minute_extra", prem["U"])
        rows = {}
        for day, g in px.groupby(px.index.date):
            s = stats(g, dfx)
            s["max_at"], s["min_at"] = str(g.idxmax()), str(g.idxmin())
            rows[str(day)] = s
        out["top_gap_days"] = rows
    out["usdt_minutes_coverage"] = {"cb_usdt_minutes": int(len(cb_minutes("coinbase_minute", "USDT-USD")))}
    with open(os.path.join(HERE, "minute.json"), "w") as f:
        json.dump(out, f, indent=1, default=float)
    print(json.dumps(out["sample_days_all"], indent=1)[:3000])


if __name__ == "__main__":
    main()
