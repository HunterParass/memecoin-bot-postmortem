"""Load the daily panels into engine arrays, cut at `end` before anything is computed (the fit never sees later days).

Fill rules (PLAN section 4 and the checks): inside a coin's span (first to last day with both closes), a missing close
is carried forward (no P&L that day), a missing high is the close, missing funding is 0. Outside the span: NaN and
never held. The liquidation high is the mark-price high where the liquidation rule downloaded one, else the
last-price high.
"""
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script dir
from common import HERE, panel_dir, universe


def _arrays(frames, names, end, high_col="perp_high", spot_col="spot_close", use_mark=True):
    days = frames[0].index[frames[0].index <= end]
    C, T = len(frames), len(days)
    S, F, H, f = (np.full((C, T), np.nan) for _ in range(4))
    ok = np.zeros((C, T), dtype=bool)
    has_mark = np.zeros((C, T), dtype=bool)
    span = []
    for c, df in enumerate(frames):
        df = df.reindex(days)
        if "mark_high" in df:
            has_mark[c] = df["mark_high"].notna().values
        both = df[spot_col].notna() & df["perp_close"].notna()
        if not both.any():
            span.append((-1, -1))
            continue
        i0, i1 = days.get_loc(both.idxmax()), days.get_loc(both[::-1].idxmax())
        span.append((i0, i1))
        sl = slice(i0, i1 + 1)
        s = df[spot_col].ffill().values[sl]
        p = df["perp_close"].ffill().values[sl]
        hi = df[high_col].copy()
        if use_mark and "mark_high" in df:
            hi = df["mark_high"].where(df["mark_high"].notna(), hi)
        h = np.fmax(hi.values[sl], p)
        S[c, sl], F[c, sl], H[c, sl] = s, p, np.where(np.isfinite(h), h, p)
        f[c, sl] = df["fund_day"].fillna(0.0).values[sl]
        ok[c, sl] = True
    return {"days": days, "names": names, "S": S, "F": F, "H": H, "f": f, "ok": ok, "span": span,
            "has_mark": has_mark}


def binance(end, coins=None, use_mark=True):
    uni = universe()
    if coins is not None:
        uni = [u for u in uni if u["symbol"] in coins]
    frames = [pd.read_csv(panel_dir() / f"{u['binance']}_daily.csv", index_col="day", parse_dates=["day"]) for u in uni]
    # PLAN section 2: a coin whose November rebuild failed its check gets zero funding on the rebuilt days
    chk = json.loads((HERE / "checks.json").read_text())["binance"]
    for u, df in zip(uni, frames):
        if chk[u["symbol"]]["rebuild_check"]["passes"] is False:
            df.loc[df["fund_src"] == "rebuilt", "fund_day"] = 0.0
    return _arrays(frames, [u["symbol"] for u in uni], end, use_mark=use_mark)


def deribit(end):
    frames = []
    for c in ("BTC", "ETH"):
        df = pd.read_csv(panel_dir() / f"DERIBIT_{c}_daily.csv", index_col="day", parse_dates=["day"])
        frames.append(df)
    return _arrays(frames, ["BTC", "ETH"], end, spot_col="index_close")


def rates(end):
    df = pd.read_csv(panel_dir() / "rates_daily.csv", index_col="day", parse_dates=["day"])
    df = df[df.index <= end]
    tb = (df["tbill_pct"] / 100.0 / 365.0).values
    lend = ((1 + df["lend_apy_pct"] / 100.0) ** (1 / 365.0) - 1).values
    return {"days": df.index, "tb": tb, "lend": lend, "df": df}


def fill_for_engine(a):
    """NaN -> harmless values for the engine (it never holds a coin outside its span)."""
    S = np.where(np.isfinite(a["S"]), a["S"], 1.0)
    F = np.where(np.isfinite(a["F"]), a["F"], 1.0)
    H = np.where(np.isfinite(a["H"]), a["H"], F)
    f = np.where(np.isfinite(a["f"]), a["f"], 0.0)
    return S, F, H, f
