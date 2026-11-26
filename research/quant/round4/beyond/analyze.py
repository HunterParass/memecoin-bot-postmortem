"""Beyond memecoins: what steady, legitimate yields earned on Solana, Nov 2024 - Nov 2026 (round 4).

Reads the raw files fetch.py downloaded and writes the small result files next to this script:
  lst_monthly.csv       JitoSOL's realized yield by month (from the pool's own SOL per token), plus others' claims
  funding_monthly.csv   SOL perp funding by month and venue (% a year, and the share of hours shorts paid)
  carry_monthly.csv     the delta-neutral carry simulation, month by month, per venue and variant
  lending_monthly.csv   Kamino main-market SOL/USDC/USDT supply and SOL borrow rates by month, plus others' claims
  loop_monthly.csv      a 2x JitoSOL-on-SOL loop (supply JitoSOL, borrow SOL) by month
  summary.json          every headline number in RESULTS.md

  python analyze.py --raw /path/to/scratch/dl

No trading, no keys: arithmetic on public history only.
"""

from __future__ import annotations

import argparse
import datetime as dt
import glob
import io
import json
import math
import os
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

OUT = Path(__file__).resolve().parent
HOURS_YEAR = 8760.0
T0 = pd.Timestamp("2024-11-01", tz="UTC")
T_END = pd.Timestamp("2026-11-26", tz="UTC")       # last full day ends here (exclusive)
Y1 = (pd.Timestamp("2024-11-01", tz="UTC"), pd.Timestamp("2025-11-01", tz="UTC"))
Y2 = (pd.Timestamp("2025-11-01", tz="UTC"), T_END)


# ------------------------------------------------------------------------------------------------ loaders
def utc(ms_or_s, unit="ms"):
    return pd.to_datetime(ms_or_s, unit=unit, utc=True)


def load_sol_hourly(raw: Path) -> pd.DataFrame:
    frames = []
    for f in sorted(glob.glob(str(raw / "binance" / "spot1h" / "*.zip"))):
        with zipfile.ZipFile(f) as z:
            df = pd.read_csv(io.BytesIO(z.read(z.namelist()[0])), header=None)
        df = df.iloc[:, :5]
        df.columns = ["t", "open", "high", "low", "close"]
        if df["t"].iloc[0] > 1e14:          # Binance spot files use microseconds from 2025
            df["t"] = df["t"] // 1000
        frames.append(df)
    df = pd.concat(frames).drop_duplicates("t").sort_values("t")
    df.index = utc(df.pop("t"))
    return df.astype(float)


def load_hl(raw: Path) -> pd.Series:
    rows = []
    for f in glob.glob(str(raw / "hl" / "*.json")):
        rows += json.load(open(f))
    s = pd.Series({r["time"]: float(r["fundingRate"]) for r in rows}).sort_index()
    s.index = utc(s.index).floor("h")
    return s[~s.index.duplicated()]


def load_binance_funding(raw: Path) -> pd.Series:
    frames = []
    for f in sorted(glob.glob(str(raw / "binance" / "funding" / "*.zip"))):
        with zipfile.ZipFile(f) as z:
            frames.append(pd.read_csv(io.BytesIO(z.read(z.namelist()[0]))))
    df = pd.concat(frames)
    s = pd.Series(df["last_funding_rate"].values, index=utc(df["calc_time"].values).floor("h"))
    nov = raw / "binance" / "funding_nov2026_api.json"
    if nov.exists():
        try:
            extra = json.load(open(nov))
            s2 = pd.Series({r["fundingTime"]: float(r["fundingRate"]) for r in extra})
            s2.index = utc(s2.index).floor("h")
            s = pd.concat([s, s2])
        except (ValueError, KeyError, TypeError):
            pass
    s = s.sort_index()
    return s[~s.index.duplicated()]                 # per 8 h print


def load_okx(raw: Path) -> pd.Series:
    rows = json.load(open(raw / "okx" / "funding_api.json"))
    s = pd.Series({int(r["fundingTime"]): float(r["realizedRate"] or r["fundingRate"]) for r in rows}).sort_index()
    s.index = utc(s.index).floor("h")
    return s                                        # per 8 h print


def load_velocity(raw: Path) -> pd.DataFrame:
    rows = []
    for f in sorted(glob.glob(str(raw / "velocity" / "SOL-PERP_*.json"))):
        rows += json.load(open(f)).get("records", [])
    df = pd.DataFrame(rows)
    if df.empty:
        return df
    df = df.drop_duplicates("recordId")
    for c in ("fundingRate", "fundingRateLong", "fundingRateShort", "oraclePriceTwap", "markPriceTwap",
              "baseAssetAmountWithAmm"):
        df[c] = df[c].astype(float)
    df.index = pd.DatetimeIndex(utc(df["ts"].astype(int).values, unit="s")).floor("h")
    df = df.sort_index()
    df = df[~df.index.duplicated()]
    # quote per base for the hour -> a fraction of the price per hour; positive = longs pay, shorts receive
    df["short_rate"] = df["fundingRateShort"] / df["oraclePriceTwap"]
    df["long_rate"] = df["fundingRateLong"] / df["oraclePriceTwap"]
    return df


def load_pacifica(raw: Path) -> pd.Series:
    f = raw / "pacifica" / "funding_SOL.json"
    if not f.exists():
        return pd.Series(dtype=float)
    rows = json.load(open(f))
    s = pd.Series({r["created_at"]: float(r["funding_rate"]) for r in rows}).sort_index()
    s.index = utc(s.index).floor("h")
    return s[~s.index.duplicated()]                 # per hour


def load_jito(raw: Path) -> pd.Series:
    d = json.load(open(raw / "jito" / "stake_pool_stats.json"))
    rate = {}
    for a, b in zip(d["tvl"], d["supply"]):
        t = pd.Timestamp(a["date"]).floor("D")
        rate[t] = a["data"] / 1e9 / b["data"]          # SOL per JitoSOL (pool lamports / pool token supply)
    s = pd.Series(rate).sort_index()
    return s[~s.index.duplicated(keep="last")]


def load_jito_claimed_apy(raw: Path) -> pd.Series:
    d = json.load(open(raw / "jito" / "stake_pool_stats.json"))
    s = pd.Series({pd.Timestamp(a["date"]).floor("D"): a["data"] for a in d["apy"]}).sort_index()
    return s[~s.index.duplicated(keep="last")]


def load_kamino(raw: Path, sym: str) -> pd.DataFrame:
    rows = []
    for f in sorted(glob.glob(str(raw / "kamino" / f"{sym}_*.json"))):
        rows += json.load(open(f))["history"]
    recs = {}
    for h in rows:
        m = h["metrics"]
        recs[pd.Timestamp(h["timestamp"]).floor("D")] = {
            "supply_apy": m["supplyInterestAPY"], "borrow_apy": m["borrowInterestAPY"],
            "xr": float(m["exchangeRate"]), "deposit_usd": float(m["depositTvl"]), "borrow_usd": float(m["borrowTvl"]),
            "ltv": m.get("loanToValue"), "liq_threshold": m.get("liquidationThreshold")}
    df = pd.DataFrame.from_dict(recs, orient="index").sort_index()
    df["util"] = df["borrow_usd"] / df["deposit_usd"]
    df["value_per_ctoken"] = 1.0 / df["xr"]          # the deposit's tokens per cToken: grows with interest earned
    return df


def load_llama_chart(raw: Path, name: str) -> pd.Series:
    f = raw / "llama" / f"chart_{name}.json"
    if not f.exists():
        return pd.Series(dtype=float)
    d = json.load(open(f))["data"]
    s = pd.Series({pd.Timestamp(r["timestamp"]).floor("D"): r.get("apyBase") if r.get("apyBase") is not None
                   else r.get("apy") for r in d}).astype(float).sort_index()
    return s[~s.index.duplicated(keep="last")]


def load_llama_prices(raw: Path) -> pd.DataFrame:
    out = {}
    for f in sorted(glob.glob(str(raw / "llama" / "prices_*.json"))):
        d = json.load(open(f))["coins"]
        for coin, v in d.items():
            for p in v["prices"]:
                out.setdefault(coin, {})[pd.Timestamp(p["timestamp"], unit="s", tz="UTC").floor("D")] = p["price"]
    return pd.DataFrame(out).sort_index()


# ------------------------------------------------------------------------------------------------ helpers
def ann_from_ratio(r: float, days: float) -> float:
    return r ** (365.0 / days) - 1.0


def window_growth(s: pd.Series, a: pd.Timestamp, b: pd.Timestamp) -> tuple[float, float]:
    """Growth of a level series between the first point >= a and the last point < b, and the days between."""
    w = s[(s.index >= a) & (s.index < b)].dropna()
    if len(w) < 2:
        return float("nan"), 0.0
    days = (w.index[-1] - w.index[0]).total_seconds() / 86400
    return w.iloc[-1] / w.iloc[0], days


def month_key(idx) -> pd.Index:
    return idx.tz_convert(None).to_period("M").astype(str)


def rolling12(monthly: pd.Series) -> dict:
    """Every run of 12 calendar months back to back (monthly returns as fractions): the worst, median, best."""
    m = monthly.dropna()
    vals = [float(np.prod(1 + m.iloc[i:i + 12].to_numpy()) - 1) for i in range(len(m) - 11)]
    if not vals:
        return {}
    return {"windows": len(vals), "min": min(vals), "median": float(np.median(vals)), "max": max(vals)}


def monthly_from_level(level: pd.Series) -> pd.Series:
    """Month-by-month growth of a level series (each month's last value over the previous month's last)."""
    last = level.groupby(month_key(level.index)).last()
    prev = last.shift(1)
    prev.iloc[0] = level.iloc[0]                   # the first month is measured from the first day's value
    return last / prev - 1


# ------------------------------------------------------------------------------------------------ 1. LSTs
LST_MINTS = {
    "JitoSOL": "solana:J1toso1uCk3RLmjorhTtrVwY9HJ7X8V9yYac6Y7kGCPn",
    "mSOL": "solana:mSoLzYCxHdYgdzU16g5QSh3i5K3z3KZK7ytfqcJm7So",
    "INF": "solana:5oVNBeEEQvYi1cX3ir8Dx5n1P7pdxydbGF2X4TxVusJm",
    "jupSOL": "solana:jupSoLaHXQiZZTSfEWMTRRgpnyFm8f6sZdosWBjx93v",
}


def lst_study(raw: Path, summary: dict) -> pd.Series:
    jito = load_jito(raw)
    jito = jito[(jito.index >= T0) & (jito.index <= T_END)]
    claimed = load_jito_claimed_apy(raw)
    res = {"source": "Jito kobe API stake_pool_stats: pool lamports / JitoSOL supply, daily"}
    for name, (a, b) in (("y1", Y1), ("y2", Y2), ("all", (T0, T_END + pd.Timedelta(days=1)))):
        g, days = window_growth(jito, a, b)
        res[name] = {"growth": g - 1, "days": days, "annual": ann_from_ratio(g, days)}
    # rolling 12-month windows, starting each month
    roll = []
    for m in pd.date_range(T0, T_END - pd.DateOffset(years=1), freq="MS", tz="UTC"):
        g, days = window_growth(jito, m, m + pd.DateOffset(years=1) + pd.Timedelta(days=1))
        if days > 360:
            roll.append(ann_from_ratio(g, days))
    res["rolling12_min"], res["rolling12_median"], res["rolling12_max"] = min(roll), float(np.median(roll)), max(roll)
    g, days = window_growth(jito, T_END - pd.Timedelta(days=90), T_END + pd.Timedelta(days=1))
    res["last90_annual"] = ann_from_ratio(g, days)
    # monthly realized (annualized) and the daily changes (any day the pool lost SOL?)
    daily = jito.pct_change().dropna()
    res["days_down"] = int((daily < 0).sum())
    res["worst_day"] = float(daily.min())
    mon = []
    for k, g in jito.groupby(month_key(jito.index)):
        nxt = jito[jito.index > g.index[-1]]
        end = nxt.iloc[0] if len(nxt) else g.iloc[-1]
        end_t = nxt.index[0] if len(nxt) else g.index[-1]
        days = (end_t - g.index[0]).total_seconds() / 86400
        if days >= 20:
            mon.append({"month": k, "jitosol_realized_pct_yr": 100 * ann_from_ratio(end / g.iloc[0], days),
                        "jitosol_claimed_apy_pct": 100 * float(claimed[(claimed.index >= g.index[0]) &
                                                                       (claimed.index <= g.index[-1])].mean())})
    mdf = pd.DataFrame(mon).set_index("month")
    res["month_min"] = float(mdf["jitosol_realized_pct_yr"].min())
    res["month_max"] = float(mdf["jitosol_realized_pct_yr"].max())
    res["months_negative"] = int((mdf["jitosol_realized_pct_yr"] < 0).sum())
    # others: DefiLlama's APY claims, and the market price ratio LST/SOL from DefiLlama's prices
    prices = load_llama_prices(raw)
    others = {}
    for lst, coin in LST_MINTS.items():
        claim = load_llama_chart(raw, lst.lower())
        if len(claim):
            mdf[f"{lst.lower()}_llama_claimed_apy_pct"] = claim.groupby(month_key(claim.index)).mean()
        if coin in prices and "coingecko:solana" in prices:
            # DefiLlama's daily prices of the LST and of SOL are taken at different moments of the day, so a single
            # day's ratio is noisy (+-10% swings on volatile days). The yield is the slope of a straight line through
            # log(ratio) over each year, refitted after dropping points more than 3 robust deviations off the line.
            ratio = (prices[coin] / prices["coingecko:solana"]).dropna()
            ratio = ratio[(ratio.index >= T0) & (ratio.index <= T_END)]
            o = {"days_with_both_prices": int(len(ratio))}
            for name, (a, b) in (("y1", Y1), ("y2", Y2), ("all", (T0, T_END + pd.Timedelta(days=1)))):
                w = ratio[(ratio.index >= a) & (ratio.index < b)]
                if len(w) < 100:
                    continue
                x = (w.index - w.index[0]).total_seconds().to_numpy() / 86400 / 365
                y = np.log(w.to_numpy())
                keep = np.ones(len(y), bool)
                for _ in range(3):
                    k_, c_ = np.polyfit(x[keep], y[keep], 1)
                    resid = y - (k_ * x + c_)
                    mad = np.median(np.abs(resid[keep] - np.median(resid[keep]))) * 1.4826
                    keep = np.abs(resid) < 3 * mad
                o[f"{name}_trend_yield"] = math.expm1(k_)
                o[f"{name}_points_kept"] = int(keep.sum())
            others[lst] = o
    # the method's check: the same fit on JitoSOL against Jito's own exact pool value
    if "JitoSOL" in others:
        others["JitoSOL"]["exact_from_pool_y1"] = res["y1"]["annual"]
        others["JitoSOL"]["exact_from_pool_y2"] = res["y2"]["annual"]
    if "msol_price_sol" in summary.get("chain_snapshot", {}):
        others.setdefault("mSOL", {})["today_sol_per_msol_marinade_api"] = summary["chain_snapshot"]["msol_price_sol"]
    res["others_market_ratio"] = others
    mdf.round(3).to_csv(OUT / "lst_monthly.csv")
    summary["lst"] = res
    return jito


# ------------------------------------------------------------------------------------------------ 2. funding
def funding_study(raw: Path, summary: dict) -> dict:
    hl = load_hl(raw)
    bn = load_binance_funding(raw)
    okx = load_okx(raw)
    vel = load_velocity(raw)
    pac = load_pacifica(raw)
    series = {"hyperliquid": (hl, 1), "binance": (bn, 8), "okx": (okx, 8), "pacifica": (pac, 1)}
    if len(vel):
        series["velocity"] = (vel["short_rate"], 1)
    res = {}
    rows = {}
    for name, (s, h) in series.items():
        s = s[(s.index >= T0) & (s.index < T_END + pd.Timedelta(days=1))]
        if not len(s):
            continue
        ann = s * (HOURS_YEAR / h)
        res[name] = {"first": str(s.index[0]), "last": str(s.index[-1]), "prints": int(len(s)),
                     "hours_per_print": h,
                     "mean_pct_yr": 100 * float(ann.mean()), "median_pct_yr": 100 * float(ann.median()),
                     "share_negative": float((s < 0).mean()),
                     "share_at_baseline": float((np.abs(s * (8 / h) - 0.0001) < 1e-7).mean())}
        expected = (s.index[-1] - s.index[0]).total_seconds() / 3600 / h + 1
        res[name]["coverage"] = float(len(s) / expected)
        res[name]["last90_pct_yr"] = 100 * float(ann[ann.index >= s.index[-1] - pd.Timedelta(days=90)].mean())
        for k, g in ann.groupby(month_key(ann.index)):
            rows.setdefault(k, {})[f"{name}_pct_yr"] = 100 * g.mean()
            rows[k][f"{name}_share_neg"] = float((g < 0).mean())
        for yname, (a, b) in (("y1", Y1), ("y2", Y2)):
            w = ann[(ann.index >= a) & (ann.index < b)]
            if len(w) > 0.8 * (b - a).total_seconds() / 3600 / h:
                res[name][f"{yname}_pct_yr"] = 100 * float(w.mean())
    mdf = pd.DataFrame.from_dict(rows, orient="index").sort_index()
    mdf.round(3).to_csv(OUT / "funding_monthly.csv")
    # overlaps: how closely do the venues agree? daily means, % a year
    daily = {}
    for name, (s, h) in series.items():
        if len(s):
            daily[name] = (s * (HOURS_YEAR / h)).groupby(s.index.floor("D")).mean() * 100
    dd = pd.DataFrame(daily)
    comp = {}
    for other in [c for c in dd.columns if c != "hyperliquid"]:
        both = dd[["hyperliquid", other]].dropna()
        both = both[(both.index >= T0) & (both.index < T_END)]
        if len(both) > 20:
            comp[other] = {"days": int(len(both)), "from": str(both.index[0].date()), "to": str(both.index[-1].date()),
                           "hl_mean": float(both["hyperliquid"].mean()), "other_mean": float(both[other].mean()),
                           "corr_daily": float(both.corr().iloc[0, 1]),
                           "other_minus_hl_mean": float((both[other] - both["hyperliquid"]).mean())}
    res["overlap_vs_hyperliquid"] = comp
    # basis between venues: each week, short the perp where last week's funding was higher and buy it where it was
    # lower (no SOL exposure). Switching both legs costs 4 taker fills (~0.17% of the position). Read after the fact.
    basis = {}
    for other, fee in (("pacifica", 2 * (0.0004 + 0.00045)), ("velocity", 2 * (0.0002 + 0.00045))):
        if other not in dd:
            continue
        both = dd[["hyperliquid", other]].dropna()
        wk = (both[other] - both["hyperliquid"]).resample("W").mean().dropna()       # % a year
        nxt = wk.shift(-1)
        sign = np.sign(wk)
        gain_week = (sign * nxt / 100 / 52).dropna()                                  # fraction of notional
        switches = (sign != sign.shift(1)).iloc[:len(gain_week)].sum()
        net = gain_week.sum() - switches * fee - fee                                  # plus the first entry
        years = len(gain_week) / 52
        basis[other] = {"weeks": int(len(wk)), "mean_spread_pct_yr": float(wk.mean()),
                        "mean_abs_spread_pct_yr": float(wk.abs().mean()),
                        "week_to_week_corr": float(wk.corr(nxt)),
                        "follow_last_week_gross_pct_yr": float(100 * gain_week.sum() / years),
                        "switches": int(switches),
                        "best3_weeks_share_of_gross": float(gain_week.nlargest(3).sum() / gain_week.sum())
                        if gain_week.sum() > 0 else None,
                        "follow_last_week_net_pct_yr_of_notional": float(100 * net / years)}
    res["cross_venue_basis"] = basis
    if len(vel):
        res["velocity_long_short_differ_share"] = float((np.abs(vel["long_rate"] - vel["short_rate"]) > 1e-12).mean())
    summary["funding"] = res
    return {"hyperliquid": (hl, 1), "binance": (bn, 8), "velocity": (vel["short_rate"] if len(vel) else None, 1),
            "pacifica": (pac, 1), "okx": (okx, 8)}


# ------------------------------------------------------------------------------------------------ 3. carry simulation
VENUE_COSTS = {
    # taker fee a side; fixed cost (US$) of each margin transfer; maintenance margin; extra cost a transfer (bridging)
    "hyperliquid": {"taker": 0.00045, "fixed_usd": 1.0, "mm": 0.025, "bridge": 0.001},
    "velocity": {"taker": 0.0002, "fixed_usd": 0.01, "mm": 0.05, "bridge": 0.0},
    "pacifica": {"taker": 0.0004, "fixed_usd": 0.01, "mm": 0.05, "bridge": 0.0},
    "binance": {"taker": 0.0005, "fixed_usd": 1.0, "mm": 0.025, "bridge": 0.0},
}
SWAP = 0.0005          # a Jupiter swap SOL<->USDC plus JitoSOL<->SOL at 10-20 SOL, with room for impact: 5 bps


def hourly_funding(s: pd.Series, h: int, index: pd.DatetimeIndex) -> pd.Series:
    """Funding a short received in each hour of `index` (a fraction of notional). 8-hour prints land on their hour."""
    s = s[~s.index.duplicated()]
    out = pd.Series(0.0, index=index)
    common = s.index.intersection(index)
    out.loc[common] = s.loc[common].values
    return out


def simulate_carry(sol: pd.DataFrame, fund: pd.Series, h: int, jito: pd.Series | None, venue: str,
                   start: pd.Timestamp, end: pd.Timestamp, capital_sol: float = 10.0, m_target: float = 0.5,
                   m_low: float = 0.30, m_high: float = 0.80, one_venue: bool = False, check_every: int = 24,
                   usd_rates: pd.DataFrame | None = None) -> dict:
    """Hold SOL (or JitoSOL) and short the same amount of SOL perp; `venue` sets the costs, `fund` the funding.

    Split version (one_venue=False): the wallet keeps the long leg; the venue holds US$ margin worth m_target of the
    short. Every `check_every` hours the bot moves money between them when the margin ratio (margin / short value)
    leaves [m_low, m_high]: it sells or buys SOL on Jupiter and resizes the short so it still equals the wallet's SOL.
    Liquidation is checked against every hour's high (the margin ratio falling under the maintenance margin). Idle
    margin earns nothing (Hyperliquid and Pacifica pay no interest on it).

    One-venue version: the whole stake sits on the venue as collateral (as Drift allowed with SOL and LSTs), so no
    transfers are needed. When the short is underwater its loss is a US$ debt that pays the borrow rate; when it is in
    profit the gain earns the supply rate (Kamino's USDC rates stand in for the venue's own, which aren't public).
    Collateral is counted at full value; with a 90% maintenance weight it would still survive SOL rising 6x.
    """
    c = VENUE_COSTS[venue]
    px = sol[(sol.index >= start) & (sol.index < end)]
    idx = px.index
    f = hourly_funding(fund, h, idx)
    if jito is not None:
        jd = jito.reindex(pd.date_range(jito.index[0], jito.index[-1], freq="D")).interpolate()
        stake_daily = jd.pct_change().fillna(0.0)
        stake_hour = (stake_daily.reindex(idx.floor("D")).fillna(0.0).values) / 24.0
    else:
        stake_hour = np.zeros(len(idx))
    if usd_rates is not None:
        ur = usd_rates[["borrow_apy", "supply_apy"]].reindex(idx.floor("D")).ffill().bfill()
        bor_h = np.log1p(ur["borrow_apy"].to_numpy()) / HOURS_YEAR
        sup_h = np.log1p(ur["supply_apy"].to_numpy()) / HOURS_YEAR
    else:
        bor_h = sup_h = np.zeros(len(idx))
    interest_usd = 0.0
    p0 = px["close"].iloc[0]
    hedge_frac = 1.0 if one_venue else 1.0 / (1.0 + m_target)
    S = capital_sol * hedge_frac                       # SOL in the wallet (or as collateral)
    N = S                                              # short size, SOL
    usd_out = capital_sol * (1 - hedge_frac) * p0
    E = usd_out * (1 - SWAP) - c["fixed_usd"] - usd_out * c["bridge"]   # margin equity, US$
    E -= N * p0 * c["taker"]                           # open the short
    entry = p0
    costs = capital_sol * (1 - hedge_frac) * p0 * SWAP + N * p0 * c["taker"] + c["fixed_usd"] + usd_out * c["bridge"]
    funding_usd = 0.0
    transfers = 0
    liquidations = 0
    min_ratio = 9.0
    values = []
    prev_close = p0
    highs, closes, fr = px["high"].to_numpy(), px["close"].to_numpy(), f.to_numpy()
    hours = idx.hour.to_numpy()
    for i in range(len(idx)):
        hi, cl = highs[i], closes[i]
        if not one_venue:
            # mark the short to this hour's high: would it have been liquidated?
            e_hi = E + N * (prev_close - hi)
            min_ratio = min(min_ratio, e_hi / (N * hi))
            if e_hi < c["mm"] * N * hi:
                liquidations += 1
            E += N * (prev_close - cl)                 # move to the close
        else:
            if S * hi + E + N * (entry - hi) < c["mm"] * N * hi:
                liquidations += 1
            usd = N * (entry - cl) + E                 # the US$ side: short P&L plus funding and interest so far
            it = usd * (sup_h[i] if usd > 0 else bor_h[i])
            E += it
            interest_usd += it
        fu = N * cl * fr[i]                            # the hour's funding and staking
        E += fu
        funding_usd += fu
        S *= 1 + stake_hour[i]
        prev_close = cl
        # the bot's check
        if not one_venue and i > 0 and hours[i] % check_every == 0:
            ratio = E / (N * cl)
            if ratio < m_low or ratio > m_high:
                V = S * cl + E
                S_new = V / (cl * (1 + m_target))
                dS = S_new - S
                move = abs(dS) * cl
                cost = move * SWAP + move * c["taker"] + c["fixed_usd"] + move * c["bridge"]
                S = S_new
                N = S_new
                E = V - S_new * cl - cost
                costs += cost
                transfers += 1
        V = (S * cl + E) if not one_venue else (S * cl + E + N * (entry - cl))
        values.append(V)
    # close: buy back the short and turn the dollars back into SOL
    cl = closes[-1]
    usd_back = E if not one_venue else max(0.0, E + N * (entry - cl))
    close_cost = N * cl * c["taker"] + usd_back * SWAP + c["fixed_usd"]
    costs += close_cost
    values[-1] -= close_cost
    v = pd.Series(values, index=idx)
    v0 = capital_sol * p0
    days = (idx[-1] - idx[0]).total_seconds() / 86400 + 1 / 24
    total = v.iloc[-1] / v0
    # month by month: the value's change within each calendar month (the first month includes the entry costs)
    mon = {}
    prev = v0
    for k, g in v.groupby(month_key(v.index)):
        mon[k] = g.iloc[-1] / prev - 1
        prev = g.iloc[-1]
    mon = pd.Series(mon)
    dd = (v / v.cummax() - 1).min()
    return {"venue_costs": venue, "start": str(idx[0]), "end": str(idx[-1]), "days": days,
            "total_return": total - 1, "annual": ann_from_ratio(total, days),
            "funding_pct_of_capital": funding_usd / v0, "costs_pct_of_capital": costs / v0,
            "interest_pct_of_capital": interest_usd / v0,
            "transfers": transfers, "liquidation_hours": liquidations,
            "min_margin_ratio": None if one_venue else min_ratio,
            "months": mon, "months_negative": int((mon < 0).sum()), "n_months": int(len(mon)),
            "worst_month": float(mon.min()), "best_month": float(mon.max()), "max_drawdown": float(dd),
            "hedged_share": hedge_frac, "check_every_h": check_every, "m_target": m_target}


def sol_moves(sol: pd.DataFrame, start, end) -> dict:
    px = sol[(sol.index >= start) & (sol.index < end)]
    c = px["close"]
    d = c.resample("D").last()
    out = {"sol_first": float(c.iloc[0]), "sol_last": float(c.iloc[-1]), "sol_change": float(c.iloc[-1] / c.iloc[0] - 1),
           "sol_max": float(px["high"].max()), "sol_min": float(px["low"].min())}
    # the biggest rise the short had to survive: from any close to the highest high in the next 1 / 7 / 30 days
    for days in (1, 7, 30):
        hi = px["high"][::-1].rolling(f"{days}D").max()[::-1]
        rise = (hi / c - 1)
        out[f"max_rise_{days}d"] = float(rise.max())
        out[f"max_rise_{days}d_from"] = str(rise.idxmax())
    yearly = {}
    for name, (a, b) in (("y1", Y1), ("y2", Y2)):
        w = d[(d.index >= a) & (d.index < b)]
        yearly[name] = float(w.iloc[-1] / w.iloc[0] - 1)
    out["yearly_change"] = yearly
    return out


def carry_study(raw: Path, sol: pd.DataFrame, fund: dict, jito: pd.Series, usdc: pd.DataFrame | None,
                summary: dict) -> None:
    res = {"moves": sol_moves(sol, T0, T_END)}
    rows = {}
    runs = []
    hl, _ = fund["hyperliquid"]
    bn, _ = fund["binance"]
    vel, _ = fund["velocity"]
    pac, _ = fund["pacifica"]
    bn_end = min(T_END, bn.index[-1] + pd.Timedelta(hours=8))
    # two full years. Pacifica's funding matched Hyperliquid's over the 542 days both have (funding_study), so the
    # main estimate is "a Solana venue paying the market's funding": Hyperliquid's funding at Pacifica's costs.
    two_year = (
        ("main_hlfunding_solcosts_daily", hl, 1, "pacifica", jito, {}),
        ("main_hlfunding_solcosts_hourly", hl, 1, "pacifica", jito, {"check_every": 1}),
        ("hl_venue_daily", hl, 1, "hyperliquid", jito, {}),
        ("plain_sol_leg_daily", hl, 1, "pacifica", None, {}),
        ("binance_funding_daily", bn, 8, "binance", jito, {}),
        ("one_venue_hlfunding", hl, 1, "velocity", jito, {"one_venue": True, "usd_rates": usdc}),
    )
    for label, s, h, venue, lst, kw in two_year:
        end = bn_end if s is bn else T_END
        r = simulate_carry(sol, s, h, lst, venue, T0, end, **kw)
        r["label"] = label
        runs.append(r)
        for yname, (a, b) in (("y1", Y1), ("y2", Y2)):
            ry = simulate_carry(sol, s, h, lst, venue, a, min(b, end), **kw)
            for key in ("annual", "worst_month", "months_negative", "n_months", "transfers", "liquidation_hours",
                        "min_margin_ratio", "costs_pct_of_capital", "funding_pct_of_capital"):
                r[f"{yname}_{key}"] = ry[key]
    # the Solana venues over the windows they have, with Hyperliquid's funding (same costs) over the same hours
    for name, s in (("velocity", vel), ("pacifica", pac)):
        if s is None or not len(s):
            continue
        a = max(s.index[0].ceil("D"), T0)
        b = min(s.index[-1].floor("D"), T_END)
        r = simulate_carry(sol, s, 1, jito, name, a, b)
        r["label"] = f"{name}_own_window"
        runs.append(r)
        r2 = simulate_carry(sol, hl, 1, jito, name, a, b)
        r2["label"] = f"hlfunding_{name}_window"
        runs.append(r2)
    for r in runs:
        for k, v in r["months"].items():
            rows.setdefault(k, {})[r["label"] + "_pct"] = 100 * v
        res[r["label"]] = {k: v for k, v in r.items() if k != "months"}
        res[r["label"]]["rolling12"] = rolling12(r["months"])
    pd.DataFrame.from_dict(rows, orient="index").sort_index().round(3).to_csv(OUT / "carry_monthly.csv")
    # how much spare margin, checked how often (Hyperliquid's funding at Pacifica's costs, two years)
    sens = {}
    for m_t, lo, hi in ((0.25, 0.12, 0.45), (0.5, 0.30, 0.80), (1.0, 0.6, 1.6)):
        for every in (24, 1):
            r = simulate_carry(sol, hl, 1, jito, "pacifica", T0, T_END, m_target=m_t, m_low=lo, m_high=hi,
                               check_every=every)
            sens[f"m{m_t}_every{every}h"] = {k: r[k] for k in (
                "annual", "transfers", "liquidation_hours", "min_margin_ratio", "worst_month", "months_negative",
                "hedged_share", "costs_pct_of_capital")}
    res["margin_sensitivity"] = sens
    summary["carry"] = res


# ------------------------------------------------------------------------------------------------ 4. lending and loop
def lending_study(raw: Path, jito: pd.Series, summary: dict) -> None:
    res = {}
    rows = {}
    k = {}
    for sym in ("SOL", "USDC", "USDT"):
        try:
            df = load_kamino(raw, sym)
        except (FileNotFoundError, KeyError, ValueError):
            continue
        df = df[(df.index >= T0) & (df.index <= T_END)]
        k[sym] = df
        r = {"days": int(len(df)), "first": str(df.index[0].date()), "last": str(df.index[-1].date())}
        for name, (a, b) in (("y1", Y1), ("y2", Y2), ("all", (T0, T_END + pd.Timedelta(days=1)))):
            g, days = window_growth(df["value_per_ctoken"], a, b)
            r[f"{name}_realized"] = ann_from_ratio(g, days) if days else float("nan")
            w = df[(df.index >= a) & (df.index < b)]
            r[f"{name}_claimed_supply_apy_mean"] = float(w["supply_apy"].mean())
            r[f"{name}_borrow_apy_mean"] = float(w["borrow_apy"].mean())
        r["util_max"] = float(df["util"].max())
        r["util_max_day"] = str(df["util"].idxmax().date())
        r["days_util_over_95"] = int((df["util"] > 0.95).sum())
        r["deposit_usd_first"], r["deposit_usd_last"] = float(df["deposit_usd"].iloc[0]), float(df["deposit_usd"].iloc[-1])
        r["supply_apy_daily_max"] = float(df["supply_apy"].max())
        r["last30_supply_apy"] = float(df["supply_apy"].iloc[-30:].mean())
        r["last30_borrow_apy"] = float(df["borrow_apy"].iloc[-30:].mean())
        mon = monthly_from_level(df["value_per_ctoken"])
        r["rolling12_realized"] = rolling12(mon)
        r["months_negative_realized"] = int((mon < 0).sum())
        res[f"kamino_{sym}"] = r
        g = df.groupby(month_key(df.index))
        for mk, gg in g:
            rows.setdefault(mk, {})[f"kamino_{sym.lower()}_supply_pct"] = 100 * gg["supply_apy"].mean()
            if sym == "SOL":
                rows[mk]["kamino_sol_borrow_pct"] = 100 * gg["borrow_apy"].mean()
                rows[mk]["kamino_sol_util"] = gg["util"].mean()
    for name in ("save_sol", "save_usdc", "jupiterlend_usdc", "jupiterlend_wsol", "loopscale_usdc"):
        s = load_llama_chart(raw, name)
        s = s[(s.index >= T0) & (s.index <= T_END)]
        if len(s):
            res[f"llama_{name}"] = {"first": str(s.index[0].date()), "mean_pct": float(s.mean()),
                                    "y1_mean_pct": float(s[(s.index >= Y1[0]) & (s.index < Y1[1])].mean()),
                                    "y2_mean_pct": float(s[(s.index >= Y2[0]) & (s.index < Y2[1])].mean())}
            for mk, gg in s.groupby(month_key(s.index)):
                rows.setdefault(mk, {})[f"{name}_claimed_pct"] = gg.mean()
    mg = sorted(glob.glob(str(raw / "llama" / "chart_marginfi_*.json")))
    if mg:
        res["llama_marginfi_pools"] = {Path(f).stem.replace("chart_", ""): float(load_llama_chart(
            raw, Path(f).stem.replace("chart_", "")).iloc[-30:].mean()) for f in mg}
    pd.DataFrame.from_dict(rows, orient="index").sort_index().round(3).to_csv(OUT / "lending_monthly.csv")
    summary["lending"] = res

    # the 2x loop: 2 SOL of JitoSOL as collateral for every 1 SOL borrowed (supply JitoSOL, borrow SOL; ~50% LTV)
    if "SOL" in k:
        sol_b = k["SOL"]["borrow_apy"]
        jd = jito.reindex(pd.date_range(T0, T_END, freq="D", tz="UTC")).interpolate()
        stake = jd.pct_change().dropna()
        bor = sol_b.reindex(stake.index).ffill() / 365.0          # the borrow rate, a day (Kamino's figure)
        net_daily = 2 * stake - bor                               # per unit of own capital, in SOL
        lvl = (1 + net_daily).cumprod()
        entry_exit = 0.002                                        # the loop's swaps and flash loan in and out, ~0.2%
        lp = {"source": "JitoSOL realized (Jito) x2 minus Kamino main-market SOL borrow APY (Kamino's figure)",
              "entry_exit_cost": entry_exit}
        for name, (a, b) in (("y1", Y1), ("y2", Y2), ("all", (T0, T_END + pd.Timedelta(days=1)))):
            g, days = window_growth(lvl, a, b)
            lp[f"{name}_annual"] = ann_from_ratio(g * (1 - entry_exit), days)
        mon = (1 + net_daily).groupby(month_key(net_daily.index)).prod() - 1
        stake_mon = (1 + stake).groupby(month_key(stake.index)).prod() - 1
        lp["months_negative"] = int((mon < 0).sum())
        lp["worst_month"] = float(mon.min())
        lp["rolling12"] = rolling12(mon)
        lp["months_behind_plain_staking"] = int((mon < stake_mon).sum())
        lp["n_months"] = int(len(mon))
        # per month, the borrow rate against the staking yield (both % a year)
        bm = sol_b.groupby(month_key(sol_b.index)).mean()
        sm = stake_mon * 12
        lp["months_borrow_above_stake"] = int((bm.reindex(sm.index) > sm).sum())
        lp["sol_borrow_apy_max"] = float(sol_b.max())
        lp["sol_borrow_apy_max_day"] = str(sol_b.idxmax().date())
        summary["loop2x"] = lp
        pd.DataFrame({"loop2x_month_pct": 100 * mon, "stake_month_pct": 100 * stake_mon,
                      "sol_borrow_pct_yr": 100 * bm.reindex(mon.index)}).round(4).to_csv(OUT / "loop_monthly.csv")


# ------------------------------------------------------------------------------------------------ main
def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", default=os.environ.get("BEYOND_RAW"))
    a = ap.parse_args()
    raw = Path(a.raw)
    summary: dict = {"made": dt.datetime.now(dt.timezone.utc).isoformat(timespec="minutes"),
                     "window": [str(T0.date()), str(T_END.date())]}
    snap = raw / "chain" / "snapshot.json"
    if snap.exists():
        summary["chain_snapshot"] = json.load(open(snap))
    jito = lst_study(raw, summary)
    fund = funding_study(raw, summary)
    sol = load_sol_hourly(raw)
    summary["sol_hours"] = {"first": str(sol.index[0]), "last": str(sol.index[-1]), "n": int(len(sol))}
    try:
        usdc = load_kamino(raw, "USDC")
    except (FileNotFoundError, KeyError, ValueError):
        usdc = None
    carry_study(raw, sol, fund, jito, usdc, summary)
    lending_study(raw, jito, summary)

    def clean(o):
        if isinstance(o, dict):
            return {str(k): clean(v) for k, v in o.items()}
        if isinstance(o, (list, tuple)):
            return [clean(v) for v in o]
        if isinstance(o, (np.floating, float)):
            return None if (o != o) else round(float(o), 6)
        if isinstance(o, (np.integer,)):
            return int(o)
        return o

    (OUT / "summary.json").write_text(json.dumps(clean(summary), indent=1))
    print(json.dumps(clean(summary), indent=1)[:20000])


if __name__ == "__main__":
    main()
