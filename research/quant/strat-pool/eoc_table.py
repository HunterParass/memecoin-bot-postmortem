"""Family A6: which late-curve buys stall? One row per end-of-curve entry (x of the graduation price, the first trade
there after the look), its features from the curve's trades up to the decision only, and its results under the
A5 exits (the 20% curve stop, then g+30 or the agent's buy from g+294).

  python research/quant/strat-pool/eoc_table.py      # writes cache/eoc_<x>.parquet
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import families as fam  # noqa: E402
import poolsim as ps  # noqa: E402
import qlab  # noqa: E402

G = ps.G
FEATS = ["x_dec", "hit_sol", "hit_jump", "buy30", "sell30", "n30", "buy120", "sell120", "n120", "net30", "net120",
         "climb_s", "age_s", "since_t60", "seen_x", "hi_before", "dd_before", "tries95", "big_sell120",
         "tape_vol", "hour", "max_buy120"]


def curve_feats(c: dict, i: int, dec: float) -> dict:
    """Features of coin c at decision dec, the trade i that reached the level: trades with ts <= dec only."""
    r = c["row"]
    cts, cpx, csol, cbuy = c["cts"], c["cpx"], c["csol"], c["cbuy"]
    k = int(np.searchsorted(cts, dec, side="right"))

    def win(s):
        j = int(np.searchsorted(cts, dec - s, side="left"))
        sl = slice(j, k)
        b, so = cbuy[sl], csol[sl]
        return float(so[b].sum()), float(so[~b].sum()), int(k - j), float(so[~b].max()) if (~b).any() else 0.0, \
            float(so[b].max()) if b.any() else 0.0

    b30, s30, n30, _, _ = win(30)
    b120, s120, n120, bs120, mb120 = win(120)
    below = np.nonzero(cpx[:i + 1] < 0.85 * G)[0]
    start = cts[below[-1] + 1] if len(below) and below[-1] + 1 <= i else cts[0]
    prev = cpx[i - 1] if i > 0 else cpx[i]
    hi = float(cpx[:i].max()) if i > 0 else float(cpx[i])
    x95 = cpx[:i] >= 0.95 * G
    tries = int(((~x95[:-1]) & x95[1:]).sum()) if i > 1 else 0
    created = r["created"] if not ps._isnan(r["created"]) else r["t60"]
    return {"x_dec": float(cpx[k - 1]) / G, "hit_sol": float(csol[i]), "hit_jump": float(cpx[i] / prev),
            "buy30": b30, "sell30": s30, "n30": n30, "buy120": b120, "sell120": s120, "n120": n120,
            "net30": b30 - s30, "net120": b120 - s120, "climb_s": float(dec - start), "age_s": float(dec - created),
            "since_t60": float(dec - r["t60"]), "seen_x": float(r["seen_px"]) / G, "hi_before": hi / G,
            "dd_before": float(cpx[i] / hi), "tries95": tries, "big_sell120": bs120,
            "tape_vol": float(r["tape_vol"]) if not ps._isnan(r["tape_vol"]) else 0.0,
            "hour": int((dec % 86400) // 3600), "max_buy120": mb120}


def entry_index(c: dict, x: float):
    r = c["row"]
    cts, cpx = c["cts"], c["cpx"]
    t0 = float(r["seen_ts"])
    t1 = min(float(r["t60"]), t0) + ps.WAIT_S
    i0 = int(np.searchsorted(cts, t0, side="left"))
    i1 = int(np.searchsorted(cts, t1, side="right"))
    hit = np.nonzero(cpx[i0:i1] >= x * G)[0]
    return None if not len(hit) else i0 + int(hit[0])


def table(x: float, ds=None):
    import pandas as pd

    ds = ds or qlab.days("discovery")
    rows = []
    for d in ds:
        for c in ps.load_day(d):
            e = ps.eoc_entry(c, x)
            if e is None:
                continue
            dec, ets, epx = e
            i = entry_index(c, x)
            f = curve_feats(c, i, dec)
            out = {"mint": c["mint"], "day": d, "entry_ts": ets, "night": ps.night(ets), "grad": c["g"] is not None,
                   "x_in": epx / G, **f}
            for name, spec in (("g30", {"kind": "fixed", "T": 30.0}), ("agent", fam.AGENT)):
                ex = ps.position_exit(c, spec, ets, epx, dec, curve_drop=0.20)
                out[f"ret_{name}"] = np.nan if ex is None else qlab.net(epx, ex["exit_px"], ex["venue"],
                                                                         extra_sells=ex["extra"])
                out[f"exit_{name}"] = np.nan if ex is None else ex["exit_ts"]
                out[f"venue_{name}"] = None if ex is None else ex["venue"]
            rows.append(out)
    df = pd.DataFrame(rows)
    df.to_parquet(ps.CACHE / f"eoc_{x:.2f}.parquet", index=False)
    return df


if __name__ == "__main__":
    for x in (0.97, 0.99):
        df = table(x)
        print(x, df.shape, df[["ret_g30", "ret_agent"]].mean().round(2).to_dict(),
              (df["venue_g30"] == "curve").mean().round(3))
