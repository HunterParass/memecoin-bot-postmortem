"""x-audit's own loader (buy/sell round 2, Ideas #406): every eligible buy of the 48 days with its curve trades and
its pool swaps, read straight from qlab (curve, coins) and the pool files (my own file pick by span, qlab's dust
filter, swaps de-duplicated), independent of exits/exitsim.py. Cached under cache/ (one pickle a day)."""

from __future__ import annotations

import json
import math
import os
import pickle
import sys
from pathlib import Path

os.environ.setdefault("QLAB_HOLDOUT_FROM", "2099-12-31")
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
import numpy as np  # noqa: E402

import qlab as lab  # noqa: E402

CACHE = HERE / "cache"
V = 2


def nan(x) -> bool:
    return x is None or (isinstance(x, float) and math.isnan(x))


def _pool_spans():
    cov = json.loads((lab.DATA / "meta" / "coverage.json").read_text())
    sp = {}
    for r in cov:
        if r.get("topic") == "swap":
            sp[Path(r["path"]).name] = (float(r["first"]), float(r["last"]))
    return {f: sp.get(f.name) for f in sorted((lab.DATA / "pools").glob("*.parquet"))}


_SPANS = None


def pool_swaps(c, mints_g: dict):
    """Swaps of these coins from g to g+900 (dust out), de-duplicated across overlapping files."""
    global _SPANS
    if not mints_g:
        return {}
    _SPANS = _SPANS or _pool_spans()
    lo, hi = min(mints_g.values()), max(mints_g.values()) + lab.POOL_AFTER_S
    fs = [f for f, s in _SPANS.items() if s is None or (s[1] >= lo and s[0] <= hi)]
    src = ", ".join(f"'{lab.q(f)}'" for f in fs)
    ms = ", ".join("'" + m + "'" for m in mints_g)
    df = c.sql(f"""SELECT DISTINCT mint, slot, tx_index, wallet, is_buy, sol, tok, min(ts) OVER w AS ts
                   FROM (SELECT * FROM read_parquet([{src}]) WHERE mint IN ({ms}) AND ts >= {lo - 5} AND ts <= {hi + 5}
                         AND sol >= {lab.MIN_POOL_SOL} AND tok > 0
                         AND sol / tok BETWEEN {lab.POOL_PX[0] * lab.G!r} AND {lab.POOL_PX[1] * lab.G!r})
                   WINDOW w AS (PARTITION BY mint, slot, tx_index, wallet, is_buy, sol, tok)""").df()
    out = {}
    for m, g in df.groupby("mint"):
        gg = mints_g[m]
        g = g[(g["ts"] >= gg) & (g["ts"] <= gg + lab.POOL_AFTER_S)].sort_values(["ts", "slot", "tx_index"])
        out[m] = g
    return out


def day(d: str, refresh: bool = False):
    CACHE.mkdir(exist_ok=True)
    f = CACHE / f"xa_{d}_v{V}.pkl"
    if f.exists() and not refresh:
        return pickle.loads(f.read_bytes())
    cdf = lab.day_coins(d)
    e = cdf[(cdf["day"] == d) & cdf["eligible"]]
    out = []
    if len(e):
        c = lab.con()
        cv = lab.curve(d, list(e["mint"]), c)
        cvg = {m: g for m, g in cv.groupby("mint")}
        mg = {r.mint: float(r.g) for r in e.itertuples() if not nan(r.g)}
        pg = pool_swaps(c, mg)
        for r in e.itertuples(index=False):
            cc = cvg.get(r.mint)
            x = {k: getattr(r, k) for k in ("mint", "day", "entry_ts", "entry_px", "g", "t85", "t60", "seen_ts",
                                             "ret", "ret_look", "look_ts", "look_px", "reason", "exit_ts", "grad",
                                             "decision_ts")}
            for k in ("g", "t85", "ret", "ret_look", "look_px", "exit_ts", "look_ts"):
                x[k] = None if nan(x[k]) else float(x[k])
            x["cts"] = cc["ts"].to_numpy(float) if cc is not None else np.zeros(0)
            x["cpx"] = cc["px"].to_numpy(float) if cc is not None else np.zeros(0)
            x["csol"] = cc["sol"].to_numpy(float) if cc is not None else np.zeros(0)
            x["cbuy"] = cc["is_buy"].to_numpy(bool) if cc is not None else np.zeros(0, bool)
            p = pg.get(r.mint)
            if p is not None and len(p):
                x["pts"] = p["ts"].to_numpy(float)
                x["ppx"] = (p["sol"] / p["tok"]).to_numpy(float)
                x["psol"] = p["sol"].to_numpy(float)
                x["pbuy"] = p["is_buy"].fillna(False).to_numpy(bool)
                x["pwal"] = p["wallet"].astype(str).to_numpy()
            else:
                x["pts"] = x["ppx"] = x["psol"] = np.zeros(0)
                x["pbuy"] = np.zeros(0, bool)
                x["pwal"] = np.zeros(0, str)
            out.append(x)
    f.write_bytes(pickle.dumps(out))
    return out


def all_coins(verbose=False):
    out = []
    for d in lab.days("all"):
        out += day(d)
        if verbose:
            print(d, len(out), flush=True)
    return out


if __name__ == "__main__":
    xs = all_coins(verbose=True)
    print("buys", len(xs), "graduated", sum(x["g"] is not None for x in xs),
          "with pool swaps", sum(len(x["pts"]) > 0 for x in xs))
