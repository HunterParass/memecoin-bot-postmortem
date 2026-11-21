"""x-entry: sizing today's buys (bought at the look as today) by a per-buy forecast, walk-forward, scored in stakes,
in log-wealth and drawdown over the stitched 8 weeks. Forecasts:
  ng   r2-nevergrad's sudden-death score D (its own walk-forward, out of sample in every fold; its in-fold 30% skip
       flag) from that agent's cache (candidate_rows.parquet);
  gbm  a small LightGBM on what the bot sees at the look (xsim.state at k = 0), target the buy's net % clipped at
       +-100, fitted on the weeks before each fold;
  qr   LightGBM quantile models (25% and 75%) on the same features: the interval's width, conformalized on the
       latest training week (CQR), for 'size down where the forecast is unsure'.
Sizes in stakes of 0.07 SOL; capped at 1 (the bot's limit) or 3 (impact charged, xsize.impact). Writes out/size.txt.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

import xpol
import xsim
import xsize
import xlsm

HERE = Path(__file__).resolve().parent
NG = Path("/home/user/ClaudeBot/.claude/worktrees/agent-ad820b8dbe7cc7ab9/research/quant/round2/nevergrad/cache/"
          "candidate_rows.parquet")
FEATS = [f for f in xlsm.FEATS if f not in ("k", "x0")]


def exits(ct, uni="elig"):
    if uni == "elig":
        coins = xsim.load()
    else:
        import xlookbuild
        coins = xlookbuild.look_coins()
    e0, e1 = {}, {}
    for ci in ct.index:
        c = coins[ci]
        r = xsim.ret_at(c, c["look_ts"])
        e0[ci], e1[ci] = r[2], r[3]
    return pd.Series(e0), pd.Series(e1)


def gbm_fit(X, y, obj="regression", alpha=None):
    import lightgbm as lgb

    kw = dict(n_estimators=200, learning_rate=0.03, num_leaves=7, min_child_samples=80, subsample=0.8,
              subsample_freq=1, colsample_bytree=0.8, verbose=-1, n_jobs=2, random_state=1)
    if obj == "quantile":
        m = lgb.LGBMRegressor(objective="quantile", alpha=alpha, **kw)
    else:
        m = lgb.LGBMRegressor(**kw)
    return m.fit(X, y)


def kelly_sizes(fc_tr, r_tr, fc_te, kappa, s_max, nb=3):
    """Kelly a forecast bucket: f = max(0, mean) / mean square of the training buys' returns in that bucket (as a
    fraction of the wallet), times kappa, in stakes of 0.7% of the wallet, capped at s_max."""
    qs = np.quantile(fc_tr, np.linspace(0, 1, nb + 1)[1:-1])
    btr, bte = np.digitize(fc_tr, qs), np.digitize(fc_te, qs)
    s = np.ones(len(fc_te))
    for b in range(nb):
        rr = r_tr[btr == b] / 100.0
        if len(rr) < 30:
            continue
        f = max(0.0, rr.mean()) / (rr ** 2).mean()
        s[bte == b] = min(s_max, kappa * f / xsize.BASE_F)
    return s


def main(uni="elig"):
    ct, st = xpol.load(uni)
    tag = "" if uni == "elig" else "_" + uni.replace(":", "_")
    oos = xpol.oos_mask(ct)
    e0, e1 = exits(ct, uni)
    k0 = st[st["k"] == 0].set_index("ci").reindex(ct.index)
    X_all, _ = xlsm.design(k0.assign(k=0, x0=k0["x"]))
    df = pd.DataFrame({"day": ct["day"], "week": ct["week"], "ret": ct["ref"], "entry_ts": e0, "exit_ts": e1},
                      index=ct.index)
    # r2-nevergrad's walk-forward score
    ng = pd.read_parquet(NG)[["mint", "day", "D", "skip"]]
    df = df.join(ct[["mint"]])
    df = df.merge(ng, on=["mint", "day"], how="left").set_index(ct.index)
    sizes = {}
    # forecasts, fold by fold
    fc = pd.DataFrame(index=ct.index, columns=["gbm", "q25", "q75", "width"], dtype=float)
    for w in xpol.FOLDS:
        tr = (ct["week"] < w).to_numpy()
        te = (ct["week"] == w).to_numpy()
        y = np.clip(ct["ref"].to_numpy(), -100, 100)
        # stats from the training rows only
        Xtr, stats = xlsm.design(k0[tr].assign(k=0, x0=k0["x"][tr]))
        Xte, _ = xlsm.design(k0[te].assign(k=0, x0=k0["x"][te]), stats)
        fc.loc[te, "gbm"] = gbm_fit(Xtr, y[tr]).predict(Xte)
        # CQR: fit the quantiles on all but the latest training week, calibrate the width on it
        wk = ct["week"].to_numpy()
        last = sorted(set(wk[tr]))[-1]
        fit_m, cal_m = tr & (wk != last), tr & (wk == last)
        if fit_m.sum() < 100:     # the first fold has one training week: no calibration split (its sizes are 1)
            fit_m = cal_m = tr
        Xf, st2 = xlsm.design(k0[fit_m].assign(k=0, x0=k0["x"][fit_m]))
        Xc, _ = xlsm.design(k0[cal_m].assign(k=0, x0=k0["x"][cal_m]), st2)
        Xt2, _ = xlsm.design(k0[te].assign(k=0, x0=k0["x"][te]), st2)
        m25, m75 = gbm_fit(Xf, y[fit_m], "quantile", 0.25), gbm_fit(Xf, y[fit_m], "quantile", 0.75)
        sc = np.maximum(m25.predict(Xc) - y[cal_m], y[cal_m] - m75.predict(Xc))
        qhat = np.quantile(sc, 0.5)
        fc.loc[te, "q25"] = m25.predict(Xt2) - qhat
        fc.loc[te, "q75"] = m75.predict(Xt2) + qhat
        fc.loc[te, "width"] = fc.loc[te, "q75"] - fc.loc[te, "q25"]

    # in-fold training forecasts for the Kelly buckets: refit per fold on the weeks before, scored on those weeks
    # out of sample only where they have one (the earlier folds' own predictions)
    r = df["ret"].to_numpy()
    o = oos.to_numpy()
    wk = ct["week"].to_numpy()

    def per_fold(make):
        s = np.ones(len(df))
        for w in xpol.FOLDS:
            te = wk == w
            prev = o & (wk < w)
            s[te] = make(te, prev)
        return s

    # nevergrad: its own skip flag (its fold's 30% threshold) -> a smaller size
    for s_low in (0.0, 0.25, 0.5):
        sizes[f"ng skip-flag size {s_low:g}"] = np.where(df["skip"].fillna(False).to_numpy(bool), s_low, 1.0)
    for kappa in (0.25, 0.5):
        for s_max in (1.0, 3.0):
            def mk(te, prev, kappa=kappa, s_max=s_max):
                D = -df["D"].to_numpy()
                ok = prev & ~np.isnan(D)
                if ok.sum() < 150:
                    return np.ones(te.sum())
                return kelly_sizes(D[ok], r[ok], np.nan_to_num(D[te], nan=np.nanmedian(D[ok])), kappa, s_max)
            sizes[f"ng Kelly x{kappa:g} cap {s_max:g}"] = per_fold(mk)
    # own GBM forecast
    g = fc["gbm"].to_numpy(float)
    for kappa in (0.25, 0.5):
        for s_max in (1.0, 3.0):
            def mk(te, prev, kappa=kappa, s_max=s_max):
                if prev.sum() < 150:
                    return np.ones(te.sum())
                return kelly_sizes(g[prev], r[prev], g[te], kappa, s_max)
            sizes[f"gbm Kelly x{kappa:g} cap {s_max:g}"] = per_fold(mk)
    for s_low in (0.0, 0.5):
        def mk(te, prev, s_low=s_low):
            if prev.sum() < 150:
                return np.ones(te.sum())
            return np.where(g[te] <= np.quantile(g[prev], 0.3), s_low, 1.0)
        sizes[f"gbm bottom 30% size {s_low:g}"] = per_fold(mk)
    # conformal width: size down where the forecast is unsure
    wd = fc["width"].to_numpy(float)
    lo = fc["q25"].to_numpy(float)
    for s_low in (0.0, 0.5):
        def mk(te, prev, s_low=s_low):
            if prev.sum() < 150:
                return np.ones(te.sum())
            return np.where(wd[te] >= np.quantile(wd[prev], 0.7), s_low, 1.0)
        sizes[f"cqr widest 30% size {s_low:g}"] = per_fold(mk)
        def mk2(te, prev, s_low=s_low):
            if prev.sum() < 150:
                return np.ones(te.sum())
            return np.where(lo[te] <= np.quantile(lo[prev], 0.3), s_low, 1.0)
        sizes[f"cqr lowest 30% lower bound size {s_low:g}"] = per_fold(mk2)

    lines = [f"sizing variants: {len(sizes)}; the 8 OOS weeks, {o.sum()} buys bought at the look as today",
             "forecast quality out of sample (Spearman with the buy's net %): " + json.dumps({
                 "ng -D": round(pd.Series(-df['D'][oos]).corr(df['ret'][oos], method='spearman'), 3),
                 "gbm": round(fc['gbm'][oos].astype(float).corr(df['ret'][oos], method='spearman'), 3),
                 "cqr lower": round(fc['q25'][oos].astype(float).corr(df['ret'][oos], method='spearman'), 3),
                 "cqr -width": round((-fc['width'][oos].astype(float)).corr(df['ret'][oos], method='spearman'), 3)})]
    dfo = df[oos]
    for name, s in sizes.items():
        so = np.asarray(s)[o]
        m = xsize.summary(dfo, so)
        p = xsize.shuffle_p(dfo, so, n=500)
        lines.append(xsize.fmt(name, m, p))
        lines.append("    folds " + json.dumps(m["by_week"]))
        print(lines[-2], flush=True)
    pd.DataFrame(sizes, index=ct.index).to_parquet(HERE / "cache" / f"sizes{tag}.parquet")
    (HERE / "out" / f"size{tag}.txt").write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "elig"))
