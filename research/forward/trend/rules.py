"""The assets, the grid of variants and running one variant (PLAN.md sections 3-5)."""
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402

# first public year of each family; "before" ends Dec 31 of the year before, "after" starts Jan 1 of AFTER[f]
TUNE_END = {"FABER": "2005-12-31", "MA": "1989-12-31", "ABS": "2012-12-31", "GEM": "2013-12-31",
            "VOL": "2015-12-31"}
AFTER = {"FABER": "2007-01-01", "MA": "1993-01-01", "ABS": "2014-01-01", "GEM": "2015-01-01", "VOL": "2017-01-01"}
CRYPTO_TUNE_END = "2023-11-30"
LAST3 = "2023-12-01"

GRID = {
    "FABER": [{"n": n} for n in (6, 8, 10, 12)],
    "MA": [{"n": n} for n in (50, 100, 150, 200)],
    "ABS": [{"months": m} for m in (6, 9, 12)],
    "VOL": [{"window": w, "target": t} for w in (21, 63) for t in (0.10, 0.15)],
    "GEM": [{"months": m} for m in (6, 9, 12)],
    "CMA": [{"n": n} for n in (20, 50, 100, 200)],
    "CX": [{"fast": f, "slow": s} for f, s in ((20, 50), (50, 100), (50, 200), (100, 200))],
    "CVOL": [{"window": w, "target": t} for w in (30, 90) for t in (0.40, 0.60)],
}
DEFAULT = {"FABER": {"n": 10}, "MA": {"n": 200}, "ABS": {"months": 12}, "VOL": {"window": 21, "target": 0.10},
           "GEM": {"months": 12}, "CMA": {"n": 200}, "CX": {"fast": 50, "slow": 200},
           "CVOL": {"window": 30, "target": 0.60}}
STOCK_FAMILIES = ["FABER", "MA", "ABS", "VOL"]
CRYPTO_FAMILIES = ["CMA", "CX", "CVOL"]
COINS = ["BTCUSDT", "ETHUSDT", "SOLUSDT"]


def label(params):
    return ",".join(f"{k}={v}" for k, v in params.items())


# ---------------------------------------------------------------- assets: DataFrame with ret, level, cash, cash_level

def _frame(index, ret, level, cash, ann, kind, side, cash_side):
    df = pd.DataFrame({"ret": np.asarray(ret, float), "level": np.asarray(level, float),
                       "cash": np.asarray(cash, float)}, index=index)
    df["cash_level"] = (1 + df["cash"]).cumprod()
    df.attrs.update({"ann": ann, "kind": kind, "side": side, "cash_side": cash_side})
    return df


def french_asset(cutoff=None):
    fr = C.load_french_us()
    if cutoff is not None:
        fr = fr[fr.index <= pd.Timestamp(cutoff)]          # cut before anything is computed
    level = (1 + fr["ret"]).cumprod()
    return _frame(fr.index, fr["ret"], level, fr["rf"], 252, "stock", C.STOCK_SIDE, C.STOCK_SIDE)


def stock_asset(t):
    df = C.load_yahoo(t)
    level = C.tr_level(df)
    ret = level.pct_change().fillna(0.0)
    cash = C.stock_cash(df.index)
    return _frame(df.index, ret, level, cash, 252, "stock", C.STOCK_SIDE, C.STOCK_SIDE)


def crypto_asset(sym, cutoff=None, staked=None, cash_rate=0.0):
    p = C.load_binance(sym)
    if cutoff is not None:
        p = p[p.index <= pd.Timestamp(cutoff)]
    ret = p.pct_change().fillna(0.0)
    if staked is None:
        staked = sym == "SOLUSDT"
    held_ret = (1 + ret) * (1 + C.SOL_STAKE) ** (1 / 365) - 1 if staked else ret
    cash = np.full(len(p), (1 + cash_rate) ** (1 / 365) - 1)
    side = C.SOL_SIDE if staked else C.CRYPTO_SIDE
    df = _frame(p.index, held_ret, p.values, cash, 365, "crypto", side, 0.0)
    df["price_ret"] = ret.values                           # volatility is measured on the price alone
    return df


def gem_assets(train, cutoff=None):
    """US, Intl, Bonds on one calendar. Tuning: French US, French developed ex-US, VBMFX. Scored: SPY, VEU, AGG."""
    if train:
        us = C.load_french_us()
        dx = C.load_french_devexus()
        if cutoff is not None:
            us, dx = us[us.index <= pd.Timestamp(cutoff)], dx[dx.index <= pd.Timestamp(cutoff)]
        us = us[us.index >= dx.index[0]]
        idx = us.index
        lv_us = (1 + us["ret"]).cumprod()
        lv_dx = (1 + dx["ret"]).cumprod().reindex(idx.union(dx.index)).ffill().reindex(idx)
        b = C.load_yahoo("VBMFX")
        b = b[b.index <= idx[-1]]
        lv_b = C.tr_level(b).reindex(idx.union(b.index)).ffill().reindex(idx)
        cash = us["rf"]
    else:
        s = C.load_yahoo("SPY")
        idx = s.index
        lv_us = C.tr_level(s)
        lvs = []
        for t in ("VEU", "AGG"):
            d = C.load_yahoo(t)
            lvs.append(C.tr_level(d).reindex(idx.union(d.index)).ffill().reindex(idx))
        lv_dx, lv_b = lvs
        cash = C.stock_cash(idx)
    levels = [np.asarray(x, float) for x in (lv_us, lv_dx, lv_b)]
    rets = [np.concatenate([[0.0], lv[1:] / lv[:-1] - 1]) for lv in levels]
    df = _frame(idx, rets[0], levels[0], cash, 252, "gem", C.STOCK_SIDE, C.STOCK_SIDE)
    df.attrs["levels"], df.attrs["rets"] = levels, rets
    return df


# ---------------------------------------------------------------- one variant

def run(family, params, a, lag=1):
    """Returns held weight (or asset index for GEM), the daily net returns (whole history, nan before the rule can
    trade), the random-timing kind and, for VOL, the month block ids."""
    idx, ann = a.index, a.attrs["ann"]
    lv, r = a["level"].values, a["ret"].values
    block = None
    if family in ("FABER",):
        tgt, kind = C.sig_faber(idx, lv, params["n"]), "binary"
    elif family in ("MA", "CMA"):
        tgt, kind = C.sig_sma(lv, params["n"]), "binary"
    elif family == "CX":
        tgt, kind = C.sig_cross(lv, params["fast"], params["slow"]), "binary"
    elif family == "ABS":
        tgt, kind = C.sig_abs(idx, lv, a["cash_level"].values, params["months"]), "binary"
    elif family in ("VOL", "CVOL"):
        pr = a["price_ret"].values if "price_ret" in a else r
        tgt, kind = C.sig_vol(idx, pr, params["window"], params["target"], ann), "blocks"
        me = C.month_end_mask(idx)
        block = C.held_from_target(np.cumsum(me).astype(float), lag)
    elif family == "GEM":
        tgt, kind = C.sig_gem(idx, a.attrs["levels"], a["cash_level"].values, params["months"]), "spells"
    else:
        raise ValueError(family)
    held = C.held_from_target(tgt, lag)
    return {"held": held, "kind": kind, "block": block}


def period_returns(family, a, out, start, end):
    """Net and hold returns inside [start, end], with costs only for trades inside the period."""
    idx = a.index
    m = (idx >= pd.Timestamp(start)) & (idx <= pd.Timestamp(end))
    h = out["held"][m]
    if np.isnan(h).any():
        raise ValueError(f"{family}: rule cannot trade on the whole period {start}..{end}")
    c = a["cash"].values[m]
    if family == "GEM":
        rets = [x[m] for x in a.attrs["rets"]]
        mk = lambda hh: C.net_returns_multi(hh, rets, a.attrs["side"])  # noqa: E731
        hold = rets[0]
    else:
        r = a["ret"].values[m]
        side, cside = a.attrs["side"], a.attrs["cash_side"]
        mk = lambda hh: C.net_returns(hh, r, c, side, cside)  # noqa: E731
        hold = r
    blk = out["block"][m] if out["block"] is not None else None
    return {"dates": idx[m], "held": h, "net": mk(h), "hold": hold, "cash": c, "make": mk, "block": blk,
            "level": a["level"].values[m]}


def first_valid(outs):
    """First position where every variant's held weight is known."""
    return max(int(np.argmax(~np.isnan(o["held"]))) for o in outs)
