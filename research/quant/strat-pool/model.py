"""Family E: a model of the pool's state. At g + w (w in WAITS), what a live reader knows (the curve's end, the pool's
swaps so far, the agent's buys so far) -> the net return of buying then (fill 2 s later) and selling into the agent
at g+294 (AGENT exit). Fitted on the earlier half of discovery only; the later half checks it; the frozen model for
finalists.py is fitted on all of discovery and saved under this folder (model_*.json / .txt), never at exam time.

  python research/quant/strat-pool/model.py table      # build cache/feat.parquet (every graduate, every w)
  python research/quant/strat-pool/model.py fit        # choose on train, check on test (prints report lines)
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import families as fam  # noqa: E402
import poolsim as ps  # noqa: E402
import qlab  # noqa: E402

G = ps.G
WAITS = (2.0, 15.0, 30.0, 60.0)
FEATS = ["w", "x", "hi_x", "open_x", "x_vs_open", "flow30", "flow_all", "sells30", "buys30", "nwal", "agent_n",
         "agent_sol", "agent_seen", "agent_first", "n_swaps", "big_sell30", "climb_s", "curve_buys60", "last_buy",
         "hour"]


def features(c: dict, w: float) -> dict | None:
    """The state at decision g+w from swaps with ts <= g+w and curve trades before g."""
    g = c["g"]
    t = g + w
    pts = c["pts"]
    k = int(np.searchsorted(pts, t, side="right"))
    if k == 0:
        return None
    px, sol, buy, wal = c["ppx"][:k], c["psol"][:k], c["pbuy"][:k], c["pwal"][:k]
    aidx = ps.agent_index(c, t)
    isag = np.zeros(k, bool)
    isag[aidx] = True
    j = int(np.searchsorted(pts, t - 30, side="left"))
    win = slice(j, k)
    na = ~isag
    flow = lambda s: float((sol[s] * np.where(buy[s], 1, -1) * na[s]).sum())  # noqa: E731
    sells30 = int((~buy[win] & na[win]).sum())
    buys30 = int((buy[win] & na[win]).sum())
    big = float((sol[win] * (~buy[win])).max()) if (~buy[win]).any() else 0.0
    cts, cpx, csol, cbuy = c["cts"], c["cpx"], c["csol"], c["cbuy"]
    below = np.nonzero(cpx < 0.85 * G)[0]
    climb = g - (cts[below[-1] + 1] if len(below) and below[-1] + 1 < len(cts) else cts[0])
    i60 = int(np.searchsorted(cts, g - 60, side="left"))
    cb60 = float(csol[i60:][cbuy[i60:]].sum())
    n_a, spent, _ = ps.agent_spent(c, t)
    first_a = float(pts[aidx[0]] - g) if len(aidx) else -1.0
    return {"w": w, "x": float(px[-1]) / G, "hi_x": float(px.max()) / float(px[-1]), "open_x": float(px[0]) / G,
            "x_vs_open": float(px[-1] / px[0]), "flow30": flow(win), "flow_all": flow(slice(0, k)),
            "sells30": sells30, "buys30": buys30, "nwal": int(len(np.unique(wal))), "agent_n": n_a,
            "agent_sol": spent, "agent_seen": int(n_a >= 2), "agent_first": first_a, "n_swaps": k,
            "big_sell30": big, "climb_s": float(climb), "curve_buys60": cb60, "last_buy": float(csol[-1]),
            "hour": int((t % 86400) // 3600)}


def table(ds=None):
    import pandas as pd

    ds = ds or qlab.days("discovery")
    rows = []
    for d in ds:
        for c in ps.load_day(d):
            if c["g"] is None or c.get("pts") is None:
                continue
            for w in WAITS:
                f = features(c, w)
                if f is None:
                    continue
                e = fam.pool_entry(c, w)
                if e is None:
                    continue
                dec, ets, epx = e
                out = {"mint": c["mint"], "day": d, "entry_ts": ets, "night": ps.night(ets), **f}
                for name, spec in (("agent", fam.AGENT), ("g30", {"kind": "fixed", "T": 30.0}),
                                   ("g120", {"kind": "fixed", "T": 120.0}), ("left3", {"kind": "left", "k": 3})):
                    r = ps.pool_exit(c, spec, epx, ets)
                    out[f"ret_{name}"] = np.nan if r is None else qlab.net(epx, r[1], "amm", r[2])
                    out[f"exit_{name}"] = np.nan if r is None else r[0]
                rows.append(out)
    df = pd.DataFrame(rows)
    df.to_parquet(ps.CACHE / "feat.parquet", index=False)
    return df


def rows_of(df, target: str):
    return [{"day": d, "ret": r, "mint": m, "entry_ts": e, "exit_ts": x, "grad": True}
            for d, r, m, e, x in zip(df["day"], df[f"ret_{target}"], df["mint"], df["entry_ts"],
                                     df[f"exit_{target}"])]


def fit(target: str = "agent", night: bool = False, tried: int = 1):
    import lightgbm as lgb
    import pandas as pd

    df = pd.read_parquet(ps.CACHE / "feat.parquet")
    df = df[df[f"ret_{target}"].notna()]
    if not night:
        df = df[~df["night"]]
    train_d, test_d = ps.split_days(sorted(df["day"].unique()))
    tr, te = df[df["day"].isin(train_d)], df[df["day"].isin(test_d)]
    y = tr[f"ret_{target}"].clip(-100, 300)       # a few jackpots don't run the fit
    params = dict(objective="huber", alpha=20.0, learning_rate=0.03, n_estimators=300, num_leaves=8,
                  min_child_samples=80, subsample=0.8, subsample_freq=1, colsample_bytree=0.8, verbose=-1,
                  n_jobs=2, random_state=7)
    m = lgb.LGBMRegressor(**params).fit(tr[FEATS], y)
    # the cut chosen on train only (out of fold: a model scored on its own fit is optimistic)
    from sklearn.model_selection import GroupKFold

    oof = np.zeros(len(tr))
    for a, b in GroupKFold(5).split(tr, y, tr["day"]):
        mm = lgb.LGBMRegressor(**params).fit(tr.iloc[a][FEATS], y.iloc[a])
        oof[b] = mm.predict(tr.iloc[b][FEATS])
    cuts = {}
    for qq in (0.5, 0.7, 0.85):
        cut = float(np.quantile(oof, qq))
        sel = tr[oof >= cut]
        cuts[qq] = (cut, float(sel[f"ret_{target}"].mean()), len(sel))
    best_q = max(cuts, key=lambda k: cuts[k][1])
    cut = cuts[best_q][0]
    pred = m.predict(te[FEATS])
    one = te[pred >= cut].sort_values("entry_ts").drop_duplicates("mint", keep="first")
    print(f"E target {target}: train oof cuts {cuts}; chosen q{best_q} cut {cut:.2f}")
    print(qlab.report(f"E model {target} q{best_q} (test half)", rows_of(one, target), tried))
    imp = sorted(zip(FEATS, m.feature_importances_), key=lambda z: -z[1])[:10]
    print("  importance:", imp)
    return m, cut


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["table", "fit"])
    ap.add_argument("--target", default="agent")
    ap.add_argument("--tried", type=int, default=1)
    a = ap.parse_args(argv)
    if a.cmd == "table":
        df = table()
        print(df.shape, df.groupby("w")[["ret_agent", "ret_g30", "ret_g120", "ret_left3"]].mean())
    else:
        fit(a.target, tried=a.tried)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
