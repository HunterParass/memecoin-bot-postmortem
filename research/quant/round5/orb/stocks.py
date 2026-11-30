"""Stage 2 (PLAN.md section 4): paper B's 5-minute ORB on "stocks in play", on every ticker in mito0o852/OHLCV-1m.

Pass 1, one month at a time (download the month's parquet, process, delete it):
  python -I stocks.py month --file DL/ohlcv_YYYY-MM.parquet --state STATE --out TRADES
    - per ticker-day: regular-session daily bar, the first 5 minutes (O, H, L, C, V);
    - the 14-day look-backs from STATE (earlier months) and this month: average daily volume, ATR14, relative volume;
    - for every eligible ticker-day (open > $5, 14-day average volume >= 1M shares, ATR14 > $0.50, not a doji):
      both directions simulated (a buy stop at the 5-minute high, a sell stop at the low; stop 10% of ATR14 from the
      fill; exit at the close), so the rule (the candle's direction) and the random-direction null come from one pass.
Pass 2:
  python -I stocks.py score --trades TRADES --out stocks_results.json

Excluded: tickers of 5+ letters ending in F or Y (OTC foreign shares). No survivorship fix is possible here.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

NY = "America/New_York"
NBAR = 390
SLIP, STOP_EXTRA, COMM = 5e-4, 5e-4, 0.0035      # 5 bps a side, stop exits 10 bps, $0.0035 a share a side
K, B, SEED = 54, 20_000, 20261130
BAR = 0.05 / K


def regular(df: pd.DataFrame) -> pd.DataFrame:
    ts = df["timestamp"].dt.tz_convert(NY)
    idx = (ts.dt.hour * 60 + ts.dt.minute - 570).to_numpy()
    df = df.assign(date=ts.dt.strftime("%Y-%m-%d").to_numpy(), idx=idx)
    return df[(df["idx"] >= 0) & (df["idx"] < NBAR)]


def otc(t: pd.Series) -> np.ndarray:
    return ((t.str.len() >= 5) & t.str[-1].isin(["F", "Y"])).to_numpy()


def daily(df: pd.DataFrame) -> pd.DataFrame:
    g = df.groupby(["ticker", "date"], sort=True)
    d = g.agg(o=("open", "first"), h=("high", "max"), l=("low", "min"), c=("close", "last"), v=("volume", "sum"),
              first_idx=("idx", "min"))
    f5 = df[df["idx"] < 5].groupby(["ticker", "date"])
    d5 = f5.agg(o5=("open", "first"), h5=("high", "max"), l5=("low", "min"), c5=("close", "last"),
                v5=("volume", "sum"))
    d = d.join(d5, how="left").reset_index()
    return d


def lookbacks(hist: pd.DataFrame) -> pd.DataFrame:
    """hist: daily rows for many tickers (sorted by ticker, date). Adds the previous-14-session features."""
    hist = hist.sort_values(["ticker", "date"]).reset_index(drop=True)
    g = hist.groupby("ticker", sort=False)
    pc = g["c"].shift(1)
    tr = np.fmax(hist["h"], pc) - np.fmin(hist["l"], pc)
    tr = tr.where(pc.notna(), hist["h"] - hist["l"])
    hist["tr"] = tr
    roll = lambda s: s.rolling(14, min_periods=14).mean().shift(1)  # noqa: E731
    hist["atr14"] = g["tr"].transform(roll)
    hist["avgv14"] = g["v"].transform(roll)
    hist["avgv5_14"] = g["v5"].transform(lambda s: s.fillna(0).rolling(14, min_periods=14).mean().shift(1))
    with np.errstate(divide="ignore", invalid="ignore"):
        hist["rv"] = hist["v5"].astype(float) / hist["avgv5_14"].astype(float).replace(0, np.nan)
    return hist


def sim_both(paths: dict, rows: pd.DataFrame) -> pd.DataFrame:
    """Both directions for each ticker-day: a buy stop at h5 (long) and a sell stop at l5 (short)."""
    O, H, L, C = paths["O"], paths["H"], paths["L"], paths["C"]
    n = len(rows)
    out = {}
    last = np.array([np.flatnonzero(np.isfinite(r))[-1] if np.isfinite(r).any() else -1 for r in C])
    close = np.where(last >= 0, C[np.arange(n), np.clip(last, 0, None)], np.nan)
    atr = rows["atr14"].to_numpy()
    for side, lvl in ((1, rows["h5"].to_numpy()), (-1, rows["l5"].to_numpy())):
        Hp, Lp, Op, Cp = H[:, 5:], L[:, 5:], O[:, 5:], C[:, 5:]
        with np.errstate(invalid="ignore"):
            trig = (Hp >= lvl[:, None]) if side > 0 else (Lp <= lvl[:, None])
        has = trig.any(1)
        j = np.where(has, trig.argmax(1), 0)
        r = np.arange(n)
        oj = Op[r, j]
        fill = np.where(np.isfinite(oj), np.fmax(lvl, oj) if side > 0 else np.fmin(lvl, oj), lvl)
        stop = fill - side * 0.1 * atr
        m = Hp.shape[1]
        cols = np.arange(m)[None, :]
        with np.errstate(invalid="ignore"):
            hit = (Lp <= stop[:, None]) if side > 0 else (Hp >= stop[:, None])
            hit = hit & (cols > j[:, None])
            # the entry bar itself counts only if it closed beyond the stop (the price was there after the fill)
            same = (Cp[r, j] <= stop) if side > 0 else (Cp[r, j] >= stop)
        hs = hit.any(1)
        k = np.where(hs, hit.argmax(1), m)
        ok_ = np.where(np.isfinite(Op[r, np.clip(k, 0, m - 1)]), Op[r, np.clip(k, 0, m - 1)], stop)
        sfill = np.where(side > 0, np.fmin(stop, ok_), np.fmax(stop, ok_))
        X = np.where(same, Cp[r, j], np.where(hs, sfill, close))
        kind = np.where(same | hs, 1, 0)
        gross = side * (X - fill) / fill
        net = gross - 2 * SLIP - STOP_EXTRA * kind - COMM / fill - COMM / X
        key = "L" if side > 0 else "S"
        out[key + "_trig"] = has & np.isfinite(atr)
        out[key + "_net"] = np.where(has, net, np.nan)
        out[key + "_gross"] = np.where(has, gross, np.nan)
        out[key + "_stop"] = kind
        out[key + "_rfrac"] = 0.1 * atr / fill
    return pd.DataFrame(out)


def cmd_month(a) -> None:
    state_p = Path(a.state)
    hist = pd.read_parquet(state_p) if state_p.exists() else pd.DataFrame()
    pf = pq.ParquetFile(a.file)
    days_parts, trade_parts = [], []
    for i in range(pf.metadata.num_row_groups):
        df = pf.read_row_group(i, columns=["timestamp", "open", "high", "low", "close", "volume", "ticker"]).to_pandas()
        df = df[~otc(df["ticker"])]
        df = regular(df)
        if df.empty:
            continue
        dd = daily(df)
        days_parts.append(dd)
        # look-backs with the earlier months of the same tickers
        if len(hist):
            h0 = hist[hist["ticker"].isin(dd["ticker"].unique())][dd.columns]
            both = lookbacks(pd.concat([h0, dd], ignore_index=True))
        else:
            both = lookbacks(dd.copy())
        cur = both.merge(dd[["ticker", "date"]], on=["ticker", "date"], how="inner")
        dirn = np.sign(np.round(cur["c5"], 2) - np.round(cur["o5"], 2))
        elig = ((cur["o"] > 5) & (cur["avgv14"] >= 1_000_000) & (cur["atr14"] > 0.5) & (dirn != 0)
                & (cur["first_idx"] == 0) & cur["h5"].notna())
        cur = cur[elig].assign(dir=dirn[elig]).reset_index(drop=True)
        if cur.empty:
            continue
        # minute paths of the eligible ticker-days
        key = pd.MultiIndex.from_frame(cur[["ticker", "date"]])
        pos = pd.Series(np.arange(len(cur)), index=key)
        sub = df.set_index(["ticker", "date"])
        sub = sub[sub.index.isin(key)]
        rr = pos.reindex(sub.index).to_numpy()
        cc = sub["idx"].to_numpy()
        paths = {k: np.full((len(cur), NBAR), np.nan) for k in "OHLC"}
        for k, col in (("O", "open"), ("H", "high"), ("L", "low"), ("C", "close")):
            paths[k][rr, cc] = sub[col].to_numpy()
        sim = sim_both(paths, cur)
        trade_parts.append(pd.concat([cur[["ticker", "date", "o", "rv", "dir", "atr14", "avgv14"]], sim], axis=1))
    month_days = pd.concat(days_parts, ignore_index=True)
    trades = pd.concat(trade_parts, ignore_index=True) if trade_parts else pd.DataFrame()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    tag = Path(a.file).stem.replace("ohlcv_", "")
    trades.to_parquet(out / f"trades_{tag}.parquet")
    # keep the last 20 sessions of each ticker for the next month's look-backs
    new = pd.concat([hist, month_days], ignore_index=True) if len(hist) else month_days
    new = new.sort_values(["ticker", "date"]).groupby("ticker", sort=False).tail(20)
    new.to_parquet(state_p)
    print(tag, "ticker-days", len(month_days), "eligible", len(trades),
          "days", month_days["date"].nunique(), flush=True)


# ---------------------------------------------------------------- pass 2

def day_boot_p(day_sum: np.ndarray, day_n: np.ndarray, rng) -> float:
    nd = len(day_sum)
    cnt = 0
    for _ in range(B // 1000):
        idx = rng.integers(0, nd, size=(1000, nd))
        m = day_sum[idx].sum(1) / day_n[idx].sum(1)
        cnt += int((m <= 0).sum())
    return (cnt + 1) / (B + 1)


def score_set(t: pd.DataFrame, rng, label: str) -> dict:
    """t: one row per candidate with the rule's side chosen; trades = triggered rows."""
    side_long = t["dir"] > 0
    trig = np.where(side_long, t["L_trig"], t["S_trig"])
    net = np.where(side_long, t["L_net"], t["S_net"])
    gross = np.where(side_long, t["L_gross"], t["S_gross"])
    stop = np.where(side_long, t["L_stop"], t["S_stop"])
    rfrac = np.where(side_long, t["L_rfrac"], t["S_rfrac"])
    tt = t.assign(trig=trig, net=net, gross=gross, stop=stop, rfrac=rfrac)
    tr = tt[tt["trig"]].copy()
    x = tr["net"].to_numpy()
    n = len(x)
    if n == 0:
        return {"label": label, "n": 0}
    srt = np.sort(x)
    drop = int(np.ceil(0.01 * n))
    days = tr.groupby("date")["net"].agg(["sum", "size"])
    # 1x portfolio: 20 slots of 1/20 each (S1) or equal weight across the day's trades (S0)
    res = {"label": label, "n": n, "days": int(len(days)), "trades_a_day": float(days["size"].mean()),
           "mean_bps": x.mean() * 1e4, "median_bps": float(np.median(x)) * 1e4,
           "mean_wo_top1_bps": srt[:n - drop].mean() * 1e4, "win_rate": float((x > 0).mean()),
           "avg_win_bps": x[x > 0].mean() * 1e4, "avg_loss_bps": x[x <= 0].mean() * 1e4,
           "gross_mean_bps": float(np.nanmean(tr["gross"])) * 1e4, "mean_R": float((tr["net"] / tr["rfrac"]).mean()),
           "stops": float(tr["stop"].mean()), "share_long": float((tr["dir"] > 0).mean()),
           "triggered_share": float(tt["trig"].mean()),
           "median_rfrac_bps": float(np.median(tr["rfrac"])) * 1e4,
           "gross_mean_R": float((tr["gross"] / tr["rfrac"]).mean())}
    # cost sensitivity (means only, not tests): the fill is 0.1 x ATR / rfrac
    fill = 0.1 * tr["atr14"].to_numpy() / tr["rfrac"].to_numpy()
    g = tr["gross"].to_numpy()
    st = tr["stop"].to_numpy()
    res["mean_bps_paper_costs"] = float(np.mean(g - 2 * COMM / fill)) * 1e4
    res["mean_bps_half_ours"] = float(np.mean(g - SLIP - STOP_EXTRA / 2 * st - 2 * COMM / fill)) * 1e4
    res["mean_bps_double"] = float(np.mean(g - 4 * SLIP - 2 * STOP_EXTRA * st - 4 * COMM / fill)) * 1e4
    res["p_mean_le0"] = day_boot_p(days["sum"].to_numpy(), days["size"].to_numpy(), rng)
    # random direction: per candidate a coin picks the long or short simulation (same stop rule)
    tl, ts_ = t["L_trig"].to_numpy(), t["S_trig"].to_numpy()
    nl, ns = np.nan_to_num(t["L_net"].to_numpy()), np.nan_to_num(t["S_net"].to_numpy())
    cnt = 0
    obs = x.mean()
    chunk = int(max(1, min(500, 10_000_000 // max(len(t), 1))))     # keep each block near 10M cells
    done = 0
    while done < B:
        c = min(chunk, B - done)
        pick = rng.integers(0, 2, size=(c, len(t))).astype(bool)
        trg = np.where(pick, tl, ts_)
        val = np.where(pick, nl, ns) * trg
        m = val.sum(1) / np.maximum(trg.sum(1), 1)
        cnt += int((m >= obs).sum())
        done += c
    res["p_null_random_dir"] = (cnt + 1) / (B + 1)
    res["passes"] = bool(res["p_mean_le0"] < BAR and res["p_null_random_dir"] < BAR and res["mean_wo_top1_bps"] > 0)
    y = pd.to_datetime(tr["date"]).dt.year
    res["yearly"] = {int(k): {"n": int(v.size), "mean_bps": v.mean() * 1e4} for k, v in tr.groupby(y)["net"]}
    # portfolio returns
    if label.startswith("S1"):
        port = days["sum"] / 20.0
    else:
        port = days["sum"] / days["size"]
    res["port_1x_daily_mean_bps"] = float(port.mean() * 1e4)
    res["port_1x_year_pct"] = float(port.mean() * 252 * 100)
    res["port_1x_max_dd_pct"] = float(np.max(np.maximum.accumulate(np.r_[0, port.cumsum()])[1:] - port.cumsum()) * 100)
    # the paper's sizing: 1% risk a trade, each of 20 slots capped at 4x/20 of equity, compounded daily
    if label.startswith("S1"):
        A = 25_000.0
        eq = []
        for dte, g in tr.groupby("date"):
            notional = np.minimum(0.01 * A / g["rfrac"].to_numpy(), 4 * A / 20)
            A += float((notional * g["net"].to_numpy()).sum())
            eq.append(A)
        eq = np.array(eq)
        peak = np.maximum.accumulate(np.r_[25_000.0, eq])[1:]
        res["paper_sizing"] = {"end": float(A), "total_pct": (A / 25_000 - 1) * 100,
                               "max_dd_pct": float(np.max(1 - eq / peak) * 100)}
    return res


def cmd_score(a) -> None:
    rng = np.random.default_rng(SEED + 7)
    t_all = pd.concat([pd.read_parquet(p) for p in sorted(Path(a.trades).glob("trades_*.parquet"))],
                      ignore_index=True)
    # S0: every eligible ticker-day; S1: relative volume >= 1, the top 20 a day (picked per day, before any cut)
    s1_all = (t_all[t_all["rv"] >= 1].sort_values(["date", "rv"], ascending=[True, False])
              .groupby("date").head(20).reset_index(drop=True))
    t = t_all[t_all["date"] >= a.start].reset_index(drop=True)
    s1 = s1_all[s1_all["date"] >= a.start].reset_index(drop=True)
    out = {"from": a.start, "to": t["date"].max(), "candidates": len(t)}
    out["S0"] = score_set(t, rng, "S0 all eligible")
    out["S1"] = score_set(s1, rng, "S1 top-20 relative volume")
    if a.sanity_to:
        sel0 = (t_all["date"] >= a.sanity_from) & (t_all["date"] <= a.sanity_to)
        sel1 = (s1_all["date"] >= a.sanity_from) & (s1_all["date"] <= a.sanity_to)
        out["S0_sanity"] = score_set(t_all[sel0].reset_index(drop=True), rng, "S0 sanity")
        out["S1_sanity"] = score_set(s1_all[sel1].reset_index(drop=True), rng, "S1 sanity")
    Path(a.out).write_text(json.dumps(out, indent=1, default=float))
    print(json.dumps({k: (v if not isinstance(v, dict) else {kk: vv for kk, vv in v.items() if kk != "yearly"})
                      for k, v in out.items()}, indent=1, default=float))


def main():
    ap = argparse.ArgumentParser()
    sp = ap.add_subparsers(dest="cmd", required=True)
    m = sp.add_parser("month")
    m.add_argument("--file", required=True)
    m.add_argument("--state", required=True)
    m.add_argument("--out", required=True)
    s = sp.add_parser("score")
    s.add_argument("--trades", required=True)
    s.add_argument("--out", required=True)
    s.add_argument("--start", default="2024-01-01")
    s.add_argument("--sanity-from", default="2023-01-01")
    s.add_argument("--sanity-to", default="")
    a = ap.parse_args()
    cmd_month(a) if a.cmd == "month" else cmd_score(a)


if __name__ == "__main__":
    main()
