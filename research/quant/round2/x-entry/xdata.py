"""x-entry (buy/sell round 2, Ideas #406): the data, once. Today's rule's eligible buys on all 48 days, with every
curve trade from 15 min before the trigger to the data's end (t85 + 245 min) and the pool's swaps g .. g+900 s with
the buyback agent's buys flagged causally (exitsim.agent_flags). Cached a day at a time in cache/.

QLAB_HOLDOUT_FROM=2099-12-31 must be set before qlab is imported (filter round 2: the holdout is spent).
"""

from __future__ import annotations

import math
import os
import pickle
import sys
from pathlib import Path

import numpy as np

os.environ.setdefault("QLAB_HOLDOUT_FROM", "2099-12-31")
HERE = Path(__file__).resolve().parent
QUANT = HERE.parents[1]
sys.path.insert(0, str(QUANT))
sys.path.insert(0, str(QUANT / "exits"))

import qlab  # noqa: E402
import exitsim as xs  # noqa: E402

CACHE = HERE / "cache"
V = 1


def isnan(x) -> bool:
    return x is None or (isinstance(x, float) and math.isnan(x))


def coins_all():
    import pandas as pd

    f = CACHE / "coins_all.parquet"
    if f.exists():
        return pd.read_parquet(f)
    df = qlab.coins("discovery")
    CACHE.mkdir(exist_ok=True)
    df.to_parquet(f)
    return df


_LU = {}


def look_universe(cdf):
    """x-audit's look universe (Nov 21; its xa_lookuni.py, the same definition): every coin the bot's 5-s look bought,
    daytime (the look from 06 UTC), that passes the scanner's checks (first seen not past 97%, not 15%+ under its
    high, a standard curve, creator fee <= 1%, <= 12 h old, first judged that day), one row a mint (its first
    trigger), eligible or not. The eligible set is the shadow book's buys, which it picks AFTER the look (its candle
    entry fired; the race cut drops coins that graduated before the candle after its close): a universe chosen
    with the future for any entry-timing study."""
    if "u" in _LU:
        return _LU["u"]
    import pandas as pd

    df = cdf.copy()
    df["look_ts"] = pd.to_numeric(df["look_ts"], errors="coerce")
    lk = df[(df["look"] == "bought") & df["look_ts"].notna()].copy()
    lk["hour"] = ((lk["look_ts"] // 3600) % 24).astype(int)
    first_day = df[df["seen_ts"].notna() & df["standard"]].groupby("mint")["day"].min()
    G = qlab.G
    lk["skip"] = ((lk["seen_px"] > 0.97 * G) | ((1 - lk["seen_px"] / lk["seen_high"]) > 0.15) | ~lk["standard"]
                  | (lk["cfee60"].fillna(0) > 100) | ((lk["seen_ts"] - lk["created"].fillna(lk["t60"])) > 12 * 3600)
                  | (lk["mint"].map(first_day) < lk["day"]))
    lk["elig"] = lk["mint"].isin(set(df.loc[df["eligible"], "mint"]))
    lk = lk.sort_values("t60").drop_duplicates("mint")
    _LU["u"] = lk[(lk["hour"] >= 6) & ~lk["skip"]].copy()
    return _LU["u"]


def build_day(day: str, cdf, c=None, which: str = "eligible") -> list[dict]:
    """which: 'eligible' (the certification's buys) or 'night' (the look bought it and the shadow book traded it,
    but outside the eligible set: mostly 00-06 UTC; never used to choose anything here: an out-of-universe check)."""
    f = CACHE / {"eligible": f"xday_{day}_v{V}.pkl", "night": f"xnight_{day}_v{V}.pkl",
                 "lookx": f"xlookx_{day}_v{V}.pkl"}[which]
    if f.exists():
        return pickle.loads(f.read_bytes())
    import pandas as pd

    if which == "eligible":
        e = cdf[(cdf["day"] == day) & cdf["eligible"]].copy()
    elif which == "night":
        e = cdf[(cdf["day"] == day) & ~cdf["eligible"] & (cdf["look"] == "bought") & (cdf["decision"] == "bought")
                & cdf["entry_ts"].notna()].copy()
    else:   # the look universe's coins that are not eligible (x-audit's finding, Nov 21: see look_universe)
        u = look_universe(cdf)
        e = u[(u["day"] == day) & ~u["elig"]].copy()
    out = []
    if len(e):
        cv = qlab.curve(day, list(e["mint"]), c)
        gm = [m for m, g in zip(e["mint"], e["g"]) if not isnan(g)]
        pl = qlab.pools(gm, c) if gm else None
        if pl is not None and len(pl):
            pl = pl.drop_duplicates(["mint", "slot", "tx_index", "wallet", "is_buy", "sol", "tok"])
        cvg = dict(tuple(cv.groupby("mint"))) if len(cv) else {}
        plg = dict(tuple(pl.groupby("mint"))) if pl is not None and len(pl) else {}
        for r in e.itertuples(index=False):
            g = None if isnan(r.g) else float(r.g)
            lt = pd.to_numeric(r.look_ts, errors="coerce")
            coin = {"mint": r.mint, "day": day, "t60": float(r.t60), "seen_ts": float(r.seen_ts),
                    "seen_px": float(r.seen_px), "t85": None if isnan(r.t85) else float(r.t85), "g": g,
                    "look": r.look, "look_ts": None if isnan(lt) else float(lt),
                    "look_px": None if isnan(r.look_px) else float(r.look_px),
                    "entry_ts": None if isnan(r.entry_ts) else float(r.entry_ts),
                    "entry_px": None if isnan(r.entry_px) else float(r.entry_px),
                    "ret": None if isnan(r.ret) else float(r.ret),
                    "ret_look": None if isnan(r.ret_look) else float(r.ret_look),
                    "created": None if isnan(r.created) else float(r.created),
                    "tape_vol": None if isnan(r.tape_vol) else float(r.tape_vol),
                    "tape_n": None if isnan(r.tape_n) else float(r.tape_n),
                    "base_exit_ts": None if isnan(r.exit_ts) else float(r.exit_ts), "reason": r.reason}
            cc = cvg.get(r.mint)
            if cc is not None:
                coin["cts"] = cc["ts"].to_numpy(float)
                coin["cpx"] = cc["px"].to_numpy(float)
                coin["csol"] = cc["sol"].to_numpy(float)
                coin["cbuy"] = cc["is_buy"].to_numpy(bool)
            else:
                coin["cts"] = coin["cpx"] = coin["csol"] = np.zeros(0)
                coin["cbuy"] = np.zeros(0, bool)
            coin["curve_end"] = (coin["t85"] + xs.CURVE_AFTER_T85_S) if coin["t85"] else None
            pp = plg.get(r.mint)
            if g is not None and pp is not None and len(pp):
                pp = pp[(pp["ts"] >= g) & (pp["ts"] <= g + xs.POOL_END)]
                ts = pp["ts"].to_numpy(float)
                wal = pp["wallet"].astype(str).to_numpy()
                buy = pp["is_buy"].fillna(False).to_numpy(bool)
                sol = pp["sol"].to_numpy(float)
                coin["pts"], coin["ppx"], coin["pbuy"], coin["psol"] = ts, pp["px"].to_numpy(float), buy, sol
                fl, sp, ag = xs.agent_flags(ts, wal, buy, sol, g)
                coin["pagent"], coin["pspent"] = fl, sp
                coin["pisagent"] = (wal == ag) if ag is not None else np.zeros(len(ts), bool)
            else:
                coin["pts"] = coin["ppx"] = coin["psol"] = coin["pspent"] = np.zeros(0)
                coin["pbuy"] = coin["pagent"] = coin["pisagent"] = np.zeros(0, bool)
            out.append(coin)
    f.write_bytes(pickle.dumps(out))
    return out


def load(days=None, verbose=False, which: str = "eligible") -> list[dict]:
    CACHE.mkdir(exist_ok=True)
    cdf = coins_all()
    ds = days or sorted(cdf["day"].unique())
    c = qlab.con()
    out = []
    for d in ds:
        out += build_day(d, cdf, c, which)
        if verbose:
            print(d, len(out), flush=True)
    return out


if __name__ == "__main__":
    cs = load(verbose=True)
    print(len(cs), sum(len(c["cts"]) for c in cs), "curve trades")
