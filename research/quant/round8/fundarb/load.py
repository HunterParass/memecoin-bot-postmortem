"""Loading the daily panels and the study's fixed dates (PLAN section 3)."""
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script dir
from common import HERE, panel_dir
from engine import Coin

FIRST_DAY = pd.Timestamp("2023-05-12")
FIT_D0 = pd.Timestamp("2023-06-10")  # first decision of every fit run (after the longest 30-day window)
FIT_END = pd.Timestamp("2025-09-30")
SCORE_D0 = pd.Timestamp("2025-09-30")  # the scored run's first decision (fresh capital); P&L from Oct 1, 2025
LAST_DAY = pd.Timestamp("2026-11-29")
GRID = [(X, Y, D) for X in (5, 10, 20, 40) for Y in (0, "half") for D in (3, 7, 30)]
FIXED = (10, 5, 7)


def grid_point(g):
    X, Y, D = g
    return (X, X / 2 if Y == "half" else Y, D)


def universe():
    return json.loads((HERE / "universe.json").read_text())


def variants():
    u = universe()
    return {"V1": ["BTC"], "V2": ["BTC", "ETH", "SOL"], "V3": u["top10"], "V4": ["BTC", "ETH", "SOL"],
            "V5": u["top10"]}


def panel(coin, cut=None):
    p = pd.read_csv(panel_dir() / f"{coin}_daily.csv", index_col="day", parse_dates=["day"])
    return p.loc[:cut] if cut is not None else p


def margins(coin):
    """(HL maintenance margin, BN maintenance margin, HL max leverage), PLAN section 4."""
    lev = universe()["hl_meta"][coin]["maxLeverage"]
    return max(0.02, 1 / (2 * lev)), (0.02 if coin in ("BTC", "ETH") else 0.05), lev


REBUILD_STOP = pd.Timestamp("2026-10-31")


def rebuild_failed():
    """Coins whose November 2026 BN funding rebuild failed its check (checks.json): not traded after Oct 31."""
    chk = json.loads((HERE / "checks.json").read_text())["coins"]
    return {c for c, x in chk.items() if x["rebuild_check"].get("passes") is False}


def make_coins(names, d0, d1, cut=None):
    bad = rebuild_failed()
    return [Coin(c, panel(c, cut), d0, d1, *margins(c), stop_after=REBUILD_STOP if c in bad else None)
            for c in names]


def rates(cut=None):
    r = pd.read_csv(panel_dir() / "rates_daily.csv", index_col="day", parse_dates=["day"])
    return r.loc[:cut] if cut is not None else r


def tbill_daily(days, cut=None):
    r = rates(cut)
    return (r["tbill_pct"].reindex(days).ffill().values / 100 / 365).astype(float)


def daily_returns(eq, C):
    """Daily returns for days 1..T-1 (day 0, the first decision's close, is folded into day 1)."""
    eq = np.atleast_2d(eq)
    prev = np.concatenate([np.full((eq.shape[0], 1), C), eq[:, 1:-1]], axis=1)
    return eq[:, 1:] / prev - 1
