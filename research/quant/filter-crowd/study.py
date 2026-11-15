"""filter-crowd's study: which of the rule's eligible buys to skip, from who is trading the coin (BRIEF.md).

  python study.py build              # the feature table of discovery's eligible buys (cached a day)
  python study.py scan               # every feature: per-week rank correlation with ret, AUC for not graduating,
                                     # and fixed skip rules (in-sample: exploratory, counted)
  python study.py walk               # walk forward by week: pick the rule / fit the model on earlier weeks, score
                                     # the next week (the honest estimate of the procedure)
  python study.py all

Every number is discovery only (qlab refuses the holdout). Each variant scored on discovery is counted in TRIED.
"""

from __future__ import annotations

import argparse
import json
import random
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))

import features as F  # noqa: E402
import qlab  # noqa: E402

FEAT_V = 5                      # bump to rebuild the cached feature days
QS = (0.1, 0.2, 0.3)            # the skip shares a rule may take
MIN_TRAIN_WEEKS = 2
OUT = F.CACHE


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


# ------------------------------------------------------------------ the table


def build(force: bool = False, with_wallets: bool | None = None) -> pd.DataFrame:
    coins = qlab.coins("discovery")
    days = qlab.days("discovery")
    wal = qlab.has_wallets() if with_wallets is None else with_wallets
    if wal:
        # never cache a day (or a registry) built from a part-pushed wallets folder
        man = json.loads((qlab.DATA / "MANIFEST.json").read_text())["files"]
        need = [f for f in man if f.startswith("wallets/") and f.split("_")[1][:10] in set(days)]
        miss = [f for f in need if not (qlab.DATA / f).exists()]
        if not need or miss:
            raise SystemExit(f"wallets incomplete: {len(miss)} of {len(need)} discovery files missing")
    tag = f"v{FEAT_V}_{'w' if wal else 'c'}"
    d_out = OUT / "feat" / tag
    d_out.mkdir(parents=True, exist_ok=True)
    parts = []
    for day in days:
        p = d_out / f"day_{day}.parquet"
        if p.exists() and not force:
            parts.append(pd.read_parquet(p))
            continue
        t0 = time.time()
        cd = coins[coins["day"] == day]
        # every coin the bot's look bought (a superset of the certification's eligible buys)
        if wal:      # the wallet pass is slow: the eligible buys only
            buys = cd[cd["eligible"]]
        else:
            buys = cd[(cd["look"] == "bought") | cd["eligible"]] if "eligible" in cd else cd[cd["look"] == "bought"]
        df = F.day_features(qlab, day, coins, buys, with_wallets=wal)
        df.to_parquet(p, index=False)
        parts.append(df)
        log(f"{day}: {len(df)} buys, {time.time() - t0:.0f} s")
    feat = pd.concat([p for p in parts if len(p)], ignore_index=True)
    if "eligible" not in coins:
        log("no outcomes yet: features cached, nothing to score")
        return None
    base = coins[coins["eligible"]][["mint", "day", "ret", "ret_look", "grad", "entry_ts", "exit_ts", "look_ts", "t60"]]
    df = base.merge(feat.drop_duplicates(["mint", "day"]), on=["mint", "day"], how="left")
    assert len(df) == len(base)
    df["grad"] = df["grad"].fillna(False).astype(bool)
    df["week"] = weeks_of(df["day"])
    return df.reset_index(drop=True)


def weeks_of(day: pd.Series) -> pd.Series:
    """qlab's weeks, with a first week of fewer than 3 days folded into the next."""
    wk = day.map(qlab.week_of)
    ws = sorted(wk.unique())
    if len(ws) > 1 and day[wk == ws[0]].nunique() < 3:
        wk = wk.replace(ws[0], ws[1])
    return wk


def feat_cols(df: pd.DataFrame) -> list[str]:
    return [c for c in df.columns if c[:3] in ("cf_", "wf_", "xf_") and df[c].notna().mean() > 0.5
            and df[c].nunique() > 2]


# ------------------------------------------------------------------ scores


def rows_of(df: pd.DataFrame) -> list[dict]:
    return [{"day": d, "ret": r, "mint": m} for d, r, m in zip(df["day"], df["ret"], df["mint"])]


def diff_boot(df: pd.DataFrame, keep: np.ndarray, boot: int = 2000, seed: int = 7) -> dict:
    """kept-buys mean minus all-buys mean, resampling whole days (the same days for both)."""
    keep = np.asarray(keep, bool)
    days = df["day"].to_numpy()
    ret = df["ret"].to_numpy(float)
    ud, inv = np.unique(days, return_inverse=True)
    s_all = np.bincount(inv, ret, len(ud))
    n_all = np.bincount(inv, None, len(ud))
    s_k = np.bincount(inv, ret * keep, len(ud))
    n_k = np.bincount(inv, keep.astype(float), len(ud))
    rng = np.random.default_rng(seed)
    pick = rng.integers(0, len(ud), (boot, len(ud)))
    mk = s_k[pick].sum(1) / np.maximum(n_k[pick].sum(1), 1)
    ma = s_all[pick].sum(1) / n_all[pick].sum(1)
    d = np.sort(mk - ma)
    point = ret[keep].mean() - ret.mean() if keep.any() else np.nan
    return {"diff": point, "lo90": d[int(0.05 * boot)], "hi90": d[int(0.95 * boot)],
            "p_le_0": float(np.mean(d <= 0)), "kept": float(keep.mean())}


def week_diffs(df: pd.DataFrame, keep: np.ndarray) -> dict:
    out = {}
    for w, g in df.groupby("week"):
        k = keep[g.index.to_numpy()]
        out[w] = round(float(g["ret"][k].mean() - g["ret"].mean()), 2) if k.any() else np.nan
    return out


def skip_mask(x: pd.Series, thr: float, side: str) -> np.ndarray:
    v = x.to_numpy(float)
    skip = (v > thr) if side == "high" else (v < thr)
    return ~np.nan_to_num(skip, nan=False).astype(bool)


def auc(y: np.ndarray, s: np.ndarray) -> float:
    ok = ~np.isnan(s)
    y, s = y[ok], s[ok]
    if y.sum() == 0 or y.sum() == len(y):
        return np.nan
    r = pd.Series(s).rank().to_numpy()
    n1 = y.sum()
    return float((r[y].sum() - n1 * (n1 + 1) / 2) / (n1 * (len(y) - n1)))


# ------------------------------------------------------------------ scan (in-sample: exploratory)


def scan(df: pd.DataFrame) -> tuple[pd.DataFrame, int]:
    cols = feat_cols(df)
    weeks = sorted(df["week"].unique())
    y_ng = ~df["grad"].to_numpy(bool)
    rows, tried = [], 0
    for c in cols:
        x = df[c]
        rec = {"feature": c, "nonnull": round(float(x.notna().mean()), 2)}
        rec["auc_nograd"] = round(auc(y_ng, x.to_numpy(float)), 3)
        rho = []
        for w in weeks:
            g = df[df["week"] == w]
            rho.append(g[c].corr(g["ret"], method="spearman"))
        rec["rho_weeks"] = [round(r, 2) if r == r else None for r in rho]
        rec["rho_same_sign"] = int(max(np.sum(np.array(rho) > 0), np.sum(np.array(rho) < 0)))
        best = None
        for side in ("high", "low"):
            for q in QS:
                thr = x.quantile(1 - q if side == "high" else q)
                keep = skip_mask(x, thr, side)
                tried += 1
                wd = week_diffs(df, keep)
                d = float(df["ret"][keep].mean() - df["ret"].mean())
                up = sum(v > 0 for v in wd.values() if v == v)
                cand = (up, d, side, q, thr, wd)
                if best is None or (cand[0], cand[1]) > (best[0], best[1]):
                    best = cand
        rec.update({"best_side": best[2], "best_q": best[3], "best_thr": best[4], "best_diff": round(best[1], 2),
                    "best_weeks_up": f"{best[0]}/{len(weeks)}", "best_week_diffs": best[5]})
        rows.append(rec)
    out = pd.DataFrame(rows).sort_values(["rho_same_sign", "best_diff"], ascending=False)
    return out, tried


# ------------------------------------------------------------------ walk forward


def wf_rule(df: pd.DataFrame, criterion: str = "diff", cols: list[str] | None = None) -> tuple[np.ndarray, np.ndarray, list]:
    """For each test week: the single (feature, side, share) skip rule that did best on the earlier weeks, with its
    threshold at the earlier weeks' quantile, applied to the test week. Returns the keep mask on the test weeks
    (others True) and the picks."""
    cols = cols or feat_cols(df)
    weeks = sorted(df["week"].unique())
    keep = np.ones(len(df), bool)
    tested = np.zeros(len(df), bool)
    picks = []
    for i, w in enumerate(weeks):
        if i < MIN_TRAIN_WEEKS:
            continue
        tr = df[df["week"] < w]
        te_idx = df.index[df["week"] == w].to_numpy()
        best = None
        for c in cols:
            x = tr[c]
            if x.notna().mean() < 0.5:
                continue
            for side in ("high", "low"):
                for q in QS:
                    thr = x.quantile(1 - q if side == "high" else q)
                    k = skip_mask(x, thr, side)
                    if criterion == "diff":
                        s = float(tr["ret"][k].mean() - tr["ret"].mean())
                    elif criterion == "minweek":
                        wd = week_diffs(tr.reset_index(drop=True), k)
                        s = min(v for v in wd.values() if v == v)
                    elif criterion == "trim":   # the kept mean without its top 1%
                        rr = np.sort(tr["ret"][k].to_numpy())
                        s = float(rr[:max(1, len(rr) - len(rr) // 100)].mean())
                    else:
                        raise ValueError(criterion)
                    if best is None or s > best[0]:
                        best = (s, c, side, q, thr)
        _, c, side, q, thr = best
        keep[te_idx] = skip_mask(df.loc[te_idx, c], thr, side)
        tested[te_idx] = True
        picks.append({"week": w, "feature": c, "side": side, "q": q, "thr": float(thr), "train_score": best[0],
                      "kept": float(keep[te_idx].mean())})
    return keep, tested, picks


def wf_model(df: pd.DataFrame, kind: str = "logit", target: str = "nograd", skip: float = 0.2,
             cols: list[str] | None = None) -> tuple[np.ndarray, np.ndarray, list]:
    """For each test week: a model of the crowd features fitted on the earlier weeks; skip the test week's buys whose
    score is past the earlier weeks' (1 - skip) quantile of in-train scores."""
    from sklearn.linear_model import LogisticRegression, Ridge
    from sklearn.preprocessing import QuantileTransformer

    cols = cols or feat_cols(df)
    weeks = sorted(df["week"].unique())
    keep = np.ones(len(df), bool)
    tested = np.zeros(len(df), bool)
    info = []
    for i, w in enumerate(weeks):
        if i < MIN_TRAIN_WEEKS:
            continue
        tr = df[df["week"] < w]
        te = df[df["week"] == w]
        med = tr[cols].median()
        Xtr, Xte = tr[cols].fillna(med).to_numpy(float), te[cols].fillna(med).to_numpy(float)
        qt = QuantileTransformer(n_quantiles=min(200, len(tr)), output_distribution="normal")
        Xtr, Xte = qt.fit_transform(Xtr), qt.transform(Xte)
        if target == "nograd":
            y = (~tr["grad"].to_numpy(bool)).astype(int)
        else:   # a loss score: minus the return, clipped so jackpots don't steer it
            y = -np.clip(tr["ret"].to_numpy(float), -100, 100)
        if kind == "logit":
            m = LogisticRegression(C=0.05, max_iter=2000) if target == "nograd" else Ridge(alpha=50.0)
            m.fit(Xtr, y)
            s_tr = m.predict_proba(Xtr)[:, 1] if target == "nograd" else m.predict(Xtr)
            s_te = m.predict_proba(Xte)[:, 1] if target == "nograd" else m.predict(Xte)
        elif kind == "lgbm":
            import lightgbm as lgb
            m = (lgb.LGBMClassifier if target == "nograd" else lgb.LGBMRegressor)(
                n_estimators=150, learning_rate=0.03, num_leaves=7, min_child_samples=40, subsample=0.8,
                subsample_freq=1, colsample_bytree=0.7, reg_lambda=5.0, verbose=-1, n_jobs=2)
            m.fit(Xtr, y)
            s_tr = m.predict_proba(Xtr)[:, 1] if target == "nograd" else m.predict(Xtr)
            s_te = m.predict_proba(Xte)[:, 1] if target == "nograd" else m.predict(Xte)
        else:
            raise ValueError(kind)
        thr = np.quantile(s_tr, 1 - skip)
        keep[te.index.to_numpy()] = s_te <= thr
        tested[te.index.to_numpy()] = True
        y_te = ~te["grad"].to_numpy(bool)
        info.append({"week": w, "kept": float(np.mean(s_te <= thr)), "auc_nograd_test": round(auc(y_te, s_te), 3)})
    return keep, tested, info


def line(name: str, df: pd.DataFrame, keep: np.ndarray, tested: np.ndarray, tried: int) -> str:
    sub = df[tested].reset_index(drop=True)
    k = keep[tested]
    base = qlab.report(f"{name} [baseline, same weeks]", rows_of(sub), 1)
    kept = qlab.report(name, rows_of(sub[k]), tried)
    d = diff_boot(sub, k)
    wd = week_diffs(sub, k)
    out = (f"{kept}\n  {base}\n  kept {d['kept']:.0%} of buys; kept minus all {d['diff']:+.2f} points (90% "
           f"{d['lo90']:+.2f} to {d['hi90']:+.2f}, P<=0 {d['p_le_0']:.3f}); by week {wd}")
    if "ret_look" in sub:
        # the same buys bought at the bot's own look (qlab's ret_look): a filter must hold on it too
        ok = sub["ret_look"].notna().to_numpy()
        sl = sub[ok].assign(ret=sub["ret_look"][ok]).reset_index(drop=True)
        kl = k[ok]
        dl = diff_boot(sl, kl)
        out += (f"\n  ret_look: {qlab.report(name + ' [ret_look]', rows_of(sl[kl]), tried)}\n  ret_look: kept "
                f"minus all {dl['diff']:+.2f} points (90% {dl['lo90']:+.2f} to {dl['hi90']:+.2f}, P<=0 "
                f"{dl['p_le_0']:.3f}) on {len(sl)} buys; by week {week_diffs(sl, kl)}")
    return out


# Hypotheses named before looking at this data, each from an earlier study on other data (Ideas.txt): the feature and
# the side are fixed; the skip share is fixed at 20%; only the threshold is taken, from the earlier weeks' quantile.
HYPS = [
    ("thin-crowd-curve", "cf_n_all", "low", "#323: few buyers before the trigger went with not graduating"),
    ("one-big-buy-curve", "cf_top_buy_share", "high", "#198: one wallet pushing the climb did worse"),
    ("bundled-curve", "cf_slot3_share", "high", "#184/#185: spikes are same-slot bundles"),
    ("thin-crowd", "wf_buyers", "low", "#323 (test T): few distinct buyers"),
    ("top10-heavy", "wf_top10", "high", "#323: more held by the top holders"),
    ("one-wallet-climb", "wf_late_top1", "high", "#198: one wallet did 45%+ of the climb's buying"),
    ("churn", "wf_trades_per_wallet", "high", "#323: more churn per wallet"),
    ("creator-holds", "wf_creator_held", "high", "#107: a big creator bag"),
    ("bundle-held", "wf_bundle_held", "high", "#332: supply held by same-slot cohorts"),
    ("snipers-hold", "wf_snipe_held", "high", "snipers still holding: a dump to come"),
    ("farmer-crowd", "xf_farm_held", "high", "#180/#205: a coin crowded by the buyback's farmers"),
]
HYP_Q = 0.2


def hyp(df: pd.DataFrame, feature: str, side: str, q: float = HYP_Q, min_train: int = 1):
    """One fixed hypothesis walked forward: the threshold from the earlier weeks' quantile, scored on the next."""
    weeks = sorted(df["week"].unique())
    keep = np.ones(len(df), bool)
    tested = np.zeros(len(df), bool)
    for i, w in enumerate(weeks):
        if i < min_train:
            continue
        tr = df[df["week"] < w]
        te = df.index[df["week"] == w].to_numpy()
        thr = tr[feature].quantile(1 - q if side == "high" else q)
        keep[te] = skip_mask(df.loc[te, feature], thr, side)
        tested[te] = True
    return keep, tested


def freeze_logit(df: pd.DataFrame, cols: list[str], skip: float = 0.2, C: float = 0.05) -> dict:
    """The walk-forward's logistic for not graduating, fitted once on all of discovery and stored as plain numbers
    (finalists.py applies it without scikit-learn's objects): the quantile map, the medians, the weights and the
    score past which the in-sample top `skip` share lies."""
    from sklearn.linear_model import LogisticRegression
    from sklearn.preprocessing import QuantileTransformer

    med = df[cols].median()
    X = df[cols].fillna(med).to_numpy(float)
    qt = QuantileTransformer(n_quantiles=min(200, len(df)), output_distribution="normal").fit(X)
    m = LogisticRegression(C=C, max_iter=2000).fit(qt.transform(X), (~df["grad"].to_numpy(bool)).astype(int))
    s = m.predict_proba(qt.transform(X))[:, 1]
    return {"cols": cols, "quantiles": qt.quantiles_.T.tolist(), "medians": [float(med[c]) for c in cols],
            "coef": m.coef_[0].tolist(), "intercept": float(m.intercept_[0]), "thr": float(np.quantile(s, 1 - skip)),
            "skip": skip, "C": C, "fitted_on": f"discovery, {len(df)} eligible buys", "_scores": s}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["build", "scan", "walk", "hyp", "all", "freeze"])
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--curve-only", action="store_true", help="leave the wallets out (before they are pushed)")
    ap.add_argument("--name", help="freeze: the finalist's name in frozen.json")
    ap.add_argument("--prefixes", default="cf_", help="freeze: the feature families, e.g. cf_,wf_,xf_")
    a = ap.parse_args(argv)
    df = build(a.force, with_wallets=False if a.curve_only else None)
    if df is None:
        return 0
    log(f"{len(df)} eligible buys on {df['day'].nunique()} days; weeks {df.groupby('week').size().to_dict()}")
    log(qlab.report("baseline (all eligible buys)", rows_of(df), 1))
    tag = "c" if a.curve_only or not qlab.has_wallets() else "w"
    if a.cmd == "freeze":
        cols = [c for c in feat_cols(df) if c.startswith(tuple(a.prefixes.split(",")))]
        m = freeze_logit(df, cols)
        s = m.pop("_scores")
        path = HERE / "frozen.json"
        frozen = json.loads(path.read_text()) if path.exists() else {}
        frozen[a.name] = {"model": m}
        path.write_text(json.dumps(frozen, indent=1))
        keep = s <= m["thr"]
        print(line(f"{a.name} (in-sample: fitted on these buys)", df, keep, np.ones(len(df), bool), 1))
        print("  weights:", {c: round(w, 3) for c, w in sorted(zip(cols, m["coef"]), key=lambda t: t[1])})
        df[["mint", "day"]].assign(keep=keep).to_parquet(OUT / f"keep_{a.name}.parquet", index=False)
        return 0
    if a.cmd in ("scan", "all"):
        s, tried = scan(df)
        s.to_csv(OUT / f"scan_{tag}.csv", index=False)
        pd.set_option("display.width", 250)
        pd.set_option("display.max_columns", 20)
        pd.set_option("display.max_colwidth", 60)
        print(s.drop(columns=["best_week_diffs"]).to_string(index=False))
        log(f"scan: {tried} fixed rules scored in-sample")
    if a.cmd in ("walk", "all"):
        res = {}
        for crit in ("diff", "minweek", "trim"):
            keep, tested, picks = wf_rule(df, crit)
            print(line(f"wf-rule-{crit}", df, keep, tested, 1))
            print("  picks:", json.dumps(picks, default=str))
            res[f"rule-{crit}"] = picks
        for kind in ("logit", "lgbm"):
            for target in ("nograd", "loss"):
                keep, tested, info = wf_model(df, kind, target)
                print(line(f"wf-{kind}-{target}-skip20", df, keep, tested, 1))
                print("  weeks:", json.dumps(info, default=str))
                res[f"{kind}-{target}"] = info
        (OUT / f"walk_{tag}.json").write_text(json.dumps(res, indent=1, default=str))
    if a.cmd in ("hyp", "all"):
        for name, feat, side, why in HYPS:
            if feat not in df or df[feat].notna().mean() < 0.5:
                print(f"{name}: {feat} not available")
                continue
            keep, tested = hyp(df, feat, side)
            print(f"{name} ({feat} {side} 20%; {why})")
            print("  " + line(f"hyp-{name}", df, keep, tested, 1).replace("\n", "\n  "))
            thr = df[feat].quantile(1 - HYP_Q if side == "high" else HYP_Q)
            k = skip_mask(df[feat], thr, side)
            d = diff_boot(df, k)
            print(f"  in-sample, all weeks (thr {thr:.4g}): kept {d['kept']:.0%}, kept minus all {d['diff']:+.2f} "
                  f"(90% {d['lo90']:+.2f} to {d['hi90']:+.2f}); by week {week_diffs(df, k)}; skipped never-graduate "
                  f"share {float((~df['grad'][~k]).mean()):.1%} vs kept {float((~df['grad'][k]).mean()):.1%}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
