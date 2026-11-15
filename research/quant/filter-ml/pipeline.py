"""filter-ml's pipeline (the quant round, Ideas #404; research/quant/BRIEF.md): one model over the rule's buys, with
the market's state, to skip the worst of them. Discovery only (qlab refuses the rest).

  python pipeline.py build              features of every discovery buy -> cache/features.parquet
  python pipeline.py wf                 purged walk-forward by week: every model x skip share, stability
  python pipeline.py distill            2-3 condition rules chosen inside the same walk-forward
  python pipeline.py final NAME Q       fit NAME on all of discovery, freeze it with the skip share Q -> model/
  python pipeline.py --fake wf          the code paths on made-up features (no data needed)

The walk-forward: test on each week from the third on, train on every week before it; training buys still open at
the test week's start are purged. A skip share q means: skip a buy whose score is under the q-quantile of the
training buys' own scores (a fixed number, frozen with the model).
"""

from __future__ import annotations

import json
import os
import random
import statistics
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))

import qlab  # noqa: E402
import fml_feats as F  # noqa: E402
import fml_model as M  # noqa: E402

CACHE = HERE / "cache"
FEATS = CACHE / "features.parquet"
QS = (0.1, 0.2, 0.3, 0.4, 0.5)
MIN_TRAIN_DAYS = 6   # the first week has 6 days (Aug 13 is missing)
FAKE = False

# coin features kept small (the brief: the time from creation to the trigger and to 85%, trades and buy share in the
# last minutes, the 5-min volume, how far under its high)
COIN_SMALL = ["age_trig_min", "age85_min", "climb_s", "n_1m", "bshare_1m", "bshare_5m", "vol_5m", "under_high"]
MARKET_SMALL = ["trig_1h", "grad_1h", "grad_6h", "rule_mean_6h", "rule_last10", "held_6h", "hour", "weekday",
                "flow_1h"]

CONFIGS = {
    "lgb_pos_all": dict(kind="lgb", target="pos", feats=F.MARKET + F.COIN),
    "lgb_pos_small": dict(kind="lgb", target="pos", feats=MARKET_SMALL + COIN_SMALL),
    "lgb_ret_small": dict(kind="lgb", target="ret_w", feats=MARKET_SMALL + COIN_SMALL),
    "lgb_held_small": dict(kind="lgb", target="held", feats=MARKET_SMALL + COIN_SMALL),
    "lgb_grad_small": dict(kind="lgb", target="grad", feats=MARKET_SMALL + COIN_SMALL),
    "logit_pos_small": dict(kind="logit", target="pos", feats=MARKET_SMALL + COIN_SMALL),
    "lgb_pos_market": dict(kind="lgb", target="pos", feats=MARKET_SMALL),
    "lgb_pos_coin": dict(kind="lgb", target="pos", feats=COIN_SMALL),
    # round 2, chosen after round 1 (P(ret > 0) skipped winners; P(graduated) was the only target with a lift):
    # the graduation target with the distance-and-pace features, linear and tree, and the coin's tape alone
    "lgb_grad_eta": dict(kind="lgb", target="grad", feats=MARKET_SMALL + COIN_SMALL + F.ETA),
    "logit_grad_eta": dict(kind="logit", target="grad", feats=MARKET_SMALL + COIN_SMALL + F.ETA),
    "lgb_grad_coin": dict(kind="lgb", target="grad", feats=COIN_SMALL + F.ETA),
}
ROUND1 = ["lgb_pos_all", "lgb_pos_small", "lgb_ret_small", "lgb_held_small", "lgb_grad_small", "logit_pos_small",
          "lgb_pos_market", "lgb_pos_coin"]


# ------------------------------------------------------------------ features


def prep() -> None:
    """The market tables of every discovery day (mechanism data only: curve SOL a minute, graduates' pool prices),
    cached under cache/ so build() is quick."""
    CACHE.mkdir(exist_ok=True)
    for d in qlab.days("discovery"):
        fp, pp = CACHE / f"flow_{d}.parquet", CACHE / f"pool_{d}.parquet"
        if not fp.exists():
            F.minute_flow(qlab, d).to_parquet(fp, index=False)
        if not pp.exists():
            F.pool_summary(qlab, qlab.day_coins(d)).to_parquet(pp, index=False)
        print(f"{d}: prepared", flush=True)


def _disk_cache() -> dict:
    cache: dict = {}
    for d in qlab.days("discovery"):
        fp, pp = CACHE / f"flow_{d}.parquet", CACHE / f"pool_{d}.parquet"
        if fp.exists():
            cache[("flow", d)] = pd.read_parquet(fp)
        if pp.exists():
            cache[("pool", d)] = pd.read_parquet(pp)
    return cache


def build() -> pd.DataFrame:
    """Every discovery buy's features through fml_feats.day_features, the very path finalists.py takes."""
    CACHE.mkdir(exist_ok=True)
    cache = _disk_cache()
    if os.environ.get("FML_NO_POOLS"):            # the pools still arriving: the pool features left empty
        for d in qlab.days("discovery"):
            cache[("pool", d)] = pd.DataFrame({"mint": [], "g": [], "px30": [], "px300": []})
    parts = []
    for d in qlab.days("discovery"):
        f = F.day_features(qlab, d, cache)
        if not f.empty:
            parts.append(f)
        for k in [k for k in cache if k[0] == "coins" and k[1] < F.prev_day(d)]:
            del cache[k]
        print(f"{d}: {len(f)} buys", flush=True)
    df = pd.concat(parts, ignore_index=True)
    df["grad"] = df["grad"].astype("boolean").fillna(False).astype(bool)
    df["held"] = df["reason"].fillna("").str.contains("held past").astype(bool)
    df["week"] = [qlab.week_of(d) for d in df["day"]]
    df.to_parquet(FEATS, index=False)
    print(f"{len(df)} buys on {df['day'].nunique()} days -> {FEATS}")
    return df


def fake(n_days: int = 35, per_day: int = 40, seed: int = 3) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    rows = []
    t0 = datetime(2026, 8, 9, tzinfo=timezone.utc).timestamp()
    for d in range(n_days):
        for _ in range(per_day):
            dec = t0 + d * 86400 + rng.uniform(0, 86400)
            x = {k: rng.normal() for k in F.ALL}
            x["hour"] = datetime.fromtimestamp(dec, tz=timezone.utc).hour
            r = float(np.exp(rng.normal(0, 0.8) + 0.3 * x["grad_1h"]) * 60 - 75)
            x.update(mint=f"m{d}_{_}", day=qlab.day_of(dec), dec=dec, entry_ts=dec + 2, exit_ts=dec + 900, ret=r,
                     grad=r > -40, held=r > 0, reason="held past 30s" if r > 0 else "time stop")
            rows.append(x)
    df = pd.DataFrame(rows)
    df["week"] = [qlab.week_of(d) for d in df["day"]]
    return df


def load() -> pd.DataFrame:
    if FAKE:
        return fake()
    if not FEATS.exists():
        return build()
    return pd.read_parquet(FEATS)


def cmd_uni() -> None:
    """A diagnostic (it chooses nothing): each feature's Spearman with ret by week, and the ret of its bottom and top
    thirds over all discovery."""
    df = load()
    weeks = sorted(df["week"].unique())
    print(f"{'feature':14s} cover " + " ".join(f"{w[5:]:>6s}" for w in weeks)
          + "   lo3    mid3   hi3  (mean ret)  grad lo/hi")
    for f in F.ALL:
        v = df[f]
        rh = [df.loc[df["week"] == w, f].corr(df.loc[df["week"] == w, "ret"], method="spearman") for w in weeks]
        ok = v.notna()
        t = pd.qcut(v[ok].rank(method="first"), 3, labels=False)
        m = df.loc[ok].groupby(t)["ret"].mean()
        gr = df.loc[ok].groupby(t)["grad"].mean()
        print(f"{f:14s} {ok.mean():5.2f} " + " ".join(f"{x:+6.2f}" for x in rh)
              + "  " + " ".join(f"{x:+6.1f}" for x in m.to_numpy()) + f"   {gr.iloc[0]:.2f}/{gr.iloc[-1]:.2f}")


# ------------------------------------------------------------------ walk-forward


def folds(df: pd.DataFrame):
    """(test week, train index, test index) for each week with MIN_TRAIN_DAYS of discovery before it; training buys
    still open at the test week's start are purged."""
    out = []
    for w in sorted(df["week"].unique()):
        start = datetime.strptime(w, "%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp()
        tr = df[(df["week"] < w)]
        if tr["day"].nunique() < MIN_TRAIN_DAYS:
            continue
        ex = tr["exit_ts"].fillna(tr["dec"] + 7200).to_numpy(float)
        tr = tr[ex < start]
        te = df[df["week"] == w]
        out.append((w, tr.index.to_numpy(), te.index.to_numpy()))
    return out


def walk_forward(df: pd.DataFrame, cfg: dict) -> tuple[pd.DataFrame, list[dict]]:
    """OOS scores for every test buy, and each fold's thresholds (by skip share) and importances."""
    oos = []
    info = []
    for w, itr, ite in folds(df):
        tr, te = df.loc[itr], df.loc[ite]
        m = M.make(cfg).fit(tr, M.target(tr, cfg["target"]))
        s_tr, s_te = m.predict(tr), m.predict(te)
        thr = {q: float(np.quantile(s_tr, q)) for q in QS}
        o = te[["mint", "day", "week", "ret", "dec"]].copy()
        o["score"] = s_te
        for q in QS:
            o[f"keep_{q}"] = s_te >= thr[q]
        oos.append(o)
        auc = _auc(M.target(te, "pos"), s_te)
        info.append({"week": w, "n_train": len(tr), "n_test": len(te), "thr": thr, "imp": m.importance(),
                     "auc_pos": auc, "kept": {q: float(np.mean(s_te >= thr[q])) for q in QS},
                     "rho_ret": float(pd.Series(s_te).corr(te["ret"].reset_index(drop=True), method="spearman"))})
    return pd.concat(oos), info


def _auc(y, s) -> float:
    from sklearn.metrics import roc_auc_score

    y = np.asarray(y)
    return float(roc_auc_score(y, s)) if 0 < y.sum() < len(y) else float("nan")


def rows_of(d: pd.DataFrame) -> list[dict]:
    return [{"day": a, "ret": float(b), "mint": c} for a, b, c in zip(d["day"], d["ret"], d["mint"])]


def diff_ci(o: pd.DataFrame, keep: np.ndarray, boot: int = 2000, seed: int = 7) -> dict:
    """The kept buys' mean minus all buys' mean on the same weeks, and the skipped buys' mean minus the kept ones',
    with 90% intervals by resampling whole days."""
    keep = np.asarray(keep, bool)
    r = o["ret"].to_numpy(float)
    codes, days = pd.factorize(o["day"])
    nd = len(days)
    ka = np.bincount(codes, weights=r * keep, minlength=nd)
    kn = np.bincount(codes, weights=keep.astype(float), minlength=nd)
    sa = np.bincount(codes, weights=r * ~keep, minlength=nd)
    sn = np.bincount(codes, weights=(~keep).astype(float), minlength=nd)
    rng = np.random.default_rng(seed)
    w = np.stack([np.bincount(rng.integers(0, nd, nd), minlength=nd) for _ in range(boot)]).astype(float)
    with np.errstate(invalid="ignore", divide="ignore"):
        km, sm = (w @ ka) / (w @ kn), (w @ sa) / (w @ sn)
        am = (w @ (ka + sa)) / (w @ (kn + sn))
    ok = np.isfinite(km) & np.isfinite(sm)
    lift, gap = np.sort((km - am)[ok]), np.sort((sm - km)[ok])
    k_mean = r[keep].mean() if keep.any() else float("nan")
    s_mean = r[~keep].mean() if (~keep).any() else float("nan")
    q = (lambda a, p: float(a[int(p * len(a))]) if len(a) else float("nan"))
    return {"lift": k_mean - r.mean(), "lift_lo": q(lift, .05), "lift_hi": q(lift, .95),
            "p_lift_le_0": float(np.mean(lift <= 0)) if len(lift) else float("nan"),
            "skipped_mean": s_mean, "gap": s_mean - k_mean, "gap_lo": q(gap, .05), "gap_hi": q(gap, .95),
            "kept_share": float(keep.mean())}


def nested_q(oos: pd.DataFrame) -> pd.Series:
    """The skip share chosen by walk-forward too: for each test week, the q whose kept buys did best (mean) on the
    earlier test weeks; the first test week has none before it and keeps every buy (no skip)."""
    weeks = sorted(oos["week"].unique())
    keep = pd.Series(True, index=oos.index)
    chosen = {}
    for i, w in enumerate(weeks):
        prev = oos[oos["week"].isin(weeks[:i])]
        if prev.empty:
            chosen[w] = None
            continue
        best = max(QS, key=lambda q: prev.loc[prev[f"keep_{q}"], "ret"].clip(*F.RET_CLIP).mean())
        base = prev["ret"].clip(*F.RET_CLIP).mean()
        if prev.loc[prev[f"keep_{best}"], "ret"].clip(*F.RET_CLIP).mean() <= base:
            chosen[w] = None
            continue
        chosen[w] = best
        m = oos["week"] == w
        keep[m] = oos.loc[m, f"keep_{best}"]
    return keep, chosen


def cmd_wf(names=None) -> dict:
    df = load()
    base_all = qlab.evaluate(rows_of(df))
    print(f"all discovery buys: n {base_all['n']}, mean {base_all['mean']:+.2f}, weeks {base_all['week_means']}")
    print(qlab.report("baseline (all discovery buys)", qlab.baseline() if not FAKE else rows_of(df), 1))
    res = {}
    n_tried = 0
    for name, cfg in CONFIGS.items():
        if names and name not in names:
            continue
        oos, info = walk_forward(df, cfg)
        base = rows_of(oos)
        eb = qlab.evaluate(base)
        print(f"\n== {name} ({len(cfg['feats'])} features, target {cfg['target']})  OOS weeks "
              f"{[i['week'] for i in info]}: baseline on them n {eb['n']} mean {eb['mean']:+.2f}")
        print("   per fold: " + "; ".join(f"{i['week']} AUC {i['auc_pos']:.3f} rho {i['rho_ret']:+.3f}" for i in info))
        r = {"folds": info, "q": {}}
        for q in QS:
            n_tried += 1
            k = oos[f"keep_{q}"].to_numpy()
            kept = oos[k]
            e = qlab.evaluate(rows_of(kept))
            dc = diff_ci(oos, k)
            r["q"][q] = {"eval": {a: b for a, b in e.items()}, "diff": dc}
            wk = kept.groupby("week")["ret"].mean() - oos.groupby("week")["ret"].mean()
            print(f"   skip {q:.0%}: kept {dc['kept_share']:.0%} mean {e['mean']:+.2f} (lift {dc['lift']:+.2f}, 90% "
                  f"{dc['lift_lo']:+.2f}..{dc['lift_hi']:+.2f}, P<=0 {dc['p_lift_le_0']:.3f}) w/o top1% "
                  f"{e['mean_wo_top1pct']:+.2f}; skipped mean {dc['skipped_mean']:+.2f}; lift by week "
                  + " ".join(f"{v:+.1f}" for v in wk.to_numpy()))
        keep, chosen = nested_q(oos)
        nq = oos[keep.to_numpy()]
        later = oos[oos["week"] > min(oos["week"])]
        dc = diff_ci(later, keep.loc[later.index].to_numpy())
        e = qlab.evaluate(rows_of(nq[nq["week"] > min(oos["week"])]))
        print(f"   nested q {chosen}: on the later weeks kept {dc['kept_share']:.0%} mean {e.get('mean', 0):+.2f} "
              f"lift {dc['lift']:+.2f} (90% {dc['lift_lo']:+.2f}..{dc['lift_hi']:+.2f})")
        r["nested"] = {"chosen": chosen, "eval": e, "diff": dc}
        imp = pd.DataFrame([i["imp"] for i in info], index=[i["week"] for i in info]).T
        imp["mean"] = imp.mean(axis=1)
        imp = imp.sort_values("mean", ascending=False)
        rk = imp.drop(columns="mean").rank(ascending=False)
        rho = rk.corr(method="spearman").to_numpy()
        off = rho[np.triu_indices_from(rho, 1)]
        print(f"   importances (gain share, by fold; rank agreement between folds {np.mean(off):+.2f}):")
        for f_, v in imp.head(8).iterrows():
            print(f"     {f_:14s} " + " ".join(f"{x:.2f}" for x in v.to_numpy()))
        thr = pd.DataFrame([i["thr"] for i in info], index=[i["week"] for i in info])
        kept_sh = pd.DataFrame([i["kept"] for i in info], index=[i["week"] for i in info])
        print("   thresholds by fold (q=0.2, 0.3): " + "; ".join(
            f"{w} {thr.loc[w, 0.2]:.3f}/{thr.loc[w, 0.3]:.3f} kept {kept_sh.loc[w, 0.2]:.0%}/{kept_sh.loc[w, 0.3]:.0%}"
            for w in thr.index))
        r["imp_rank_agreement"] = float(np.mean(off))
        r["importance"] = imp["mean"].to_dict()
        res[name] = r
        oos.to_parquet(CACHE / f"oos_{name}.parquet") if not FAKE else None
    print(f"\nvariants (model x skip share) evaluated out of sample: {n_tried}")
    out = CACHE / ("wf_fake.json" if FAKE else ("wf.json" if not names else "wf_" + "_".join(names)[:80] + ".json"))
    CACHE.mkdir(exist_ok=True)
    out.write_text(json.dumps(res, indent=1, default=str))
    return res


# ------------------------------------------------------------------ distill


def rule_keep(df: pd.DataFrame, conds: list[tuple[str, str, float]]) -> np.ndarray:
    """Keep a buy unless any condition says skip: (feature, '<' or '>', cut); a missing value never skips."""
    skip = np.zeros(len(df), bool)
    for f, op, c in conds:
        v = df[f].to_numpy(float)
        skip |= (v < c) if op == "<" else (v > c)
    return ~skip


def fit_rule(tr: pd.DataFrame, feats: list[str], max_conds: int = 2, min_keep: float = 0.5, max_keep: float = 0.9):
    """The skip rule that avoided the most (winsorized) loss on the training buys: one or two conditions on `feats`,
    cuts at the training deciles, keeping 50-90% of the buys."""
    r = tr["ret"].clip(*F.RET_CLIP).to_numpy()
    cands = []
    for f in feats:
        v = tr[f].to_numpy(float)
        qs = np.nanquantile(v, [0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9]) if np.isfinite(v).any() else []
        for c in np.unique(qs):
            cands += [(f, "<", float(c)), (f, ">", float(c))]
    best, best_v = [], 0.0

    def val(conds):
        k = rule_keep(tr, conds)
        if not (min_keep <= k.mean() <= max_keep):
            return None
        return -r[~k].sum()           # the loss avoided, in winsorized %

    singles = []
    for c in cands:
        v = val([c])
        if v is not None:
            singles.append((v, c))
            if v > best_v:
                best, best_v = [c], v
    if max_conds >= 2:
        top = [c for _, c in sorted(singles, reverse=True)[:12]]
        for i, a in enumerate(top):
            for b in top[i + 1:]:
                if a[0] == b[0]:
                    continue
                v = val([a, b])
                if v is not None and v > best_v * 1.1:
                    best, best_v = [a, b], v
    return best, best_v, len(cands)


def cmd_distill(model_name: str = "lgb_pos_small", top_k: int = 5) -> dict:
    df = load()
    wf = json.loads((CACHE / ("wf_fake.json" if FAKE else "wf.json")).read_text())
    variants = {
        "rule_top_from_model": (None, 0.5),                 # each fold's own model's top features
        "rule_market_small": (MARKET_SMALL, 0.5),
        "rule_coin_small": (COIN_SMALL, 0.5),
        "rule_all_small": (MARKET_SMALL + COIN_SMALL, 0.5),
    }
    if os.environ.get("FML_ROUND2"):          # round 2: the pace features; a rule that keeps 70%+ of the buys
        variants = {"rule_coin_eta": (COIN_SMALL + F.ETA, 0.5), "rule_coin_small_k70": (COIN_SMALL, 0.7),
                    "rule_coin_eta_k70": (COIN_SMALL + F.ETA, 0.7)}
    out = {}
    for vname, (feats, min_keep) in variants.items():
        keep = pd.Series(True, index=df.index)
        chosen = {}
        test_idx = []
        for (w, itr, ite), fi in zip(folds(df), wf[model_name]["folds"]):
            tr = df.loc[itr]
            fs = feats or [k for k, _ in sorted(fi["imp"].items(), key=lambda x: -x[1])[:top_k]]
            conds, v, nc = fit_rule(tr, fs, min_keep=min_keep)
            chosen[w] = conds
            te = df.loc[ite]
            keep[ite] = rule_keep(te, conds)
            test_idx += list(ite)
        o = df.loc[test_idx]
        k = keep[test_idx].to_numpy()
        e = qlab.evaluate(rows_of(o[k]))
        dc = diff_ci(o, k)
        wk = o[k].groupby("week")["ret"].mean() - o.groupby("week")["ret"].mean()
        print(f"{vname}: kept {dc['kept_share']:.0%} mean {e['mean']:+.2f} lift {dc['lift']:+.2f} (90% "
              f"{dc['lift_lo']:+.2f}..{dc['lift_hi']:+.2f}) skipped {dc['skipped_mean']:+.2f}; by week "
              + " ".join(f"{x:+.1f}" for x in wk.to_numpy()))
        for w, c in chosen.items():
            print(f"    {w}: " + " OR ".join(f"{f} {op} {cut:.4g}" for f, op, cut in c))
        out[vname] = {"eval": e, "diff": dc, "chosen": {w: c for w, c in chosen.items()}}
    name = "distill_fake.json" if FAKE else ("distill_r2.json" if os.environ.get("FML_ROUND2") else "distill.json")
    (CACHE / name).write_text(json.dumps(out, indent=1, default=str))
    return out


# ------------------------------------------------------------------ freeze


def cmd_null(n: int = 30, seed: int = 11) -> None:
    """How much lift the two finalists' procedures find in noise: the buys' outcomes (ret, grad, held together)
    shuffled among the buys of each day, then the same walk-forward (the graduation model's skip-10% lift, and the
    rule search's stitched lift). The share of shuffles at or above the real lift is a p-value for each procedure
    on its own (it knows nothing of the other variants tried)."""
    df = load()
    rng = np.random.default_rng(seed)
    cfg = CONFIGS["lgb_grad_eta"]

    def lifts(d):
        oos, _ = walk_forward(d, cfg)
        a = diff_ci(oos, oos["keep_0.1"].to_numpy(), boot=10)["lift"]
        keep = pd.Series(True, index=d.index)
        idx = []
        for w, itr, ite in folds(d):
            conds, _, _ = fit_rule(d.loc[itr], COIN_SMALL)
            keep[ite] = rule_keep(d.loc[ite], conds)
            idx += list(ite)
        b = diff_ci(d.loc[idx], keep[idx].to_numpy(), boot=10)["lift"]
        return a, b

    real = lifts(df)
    print(f"real: model skip-10% lift {real[0]:+.2f}, rule search lift {real[1]:+.2f}", flush=True)
    null = []
    for i in range(n):
        d = df.copy()
        for _, ix in d.groupby("day").groups.items():
            ix = np.asarray(ix)
            perm = rng.permutation(ix)
            d.loc[ix, ["ret", "grad", "held", "exit_ts"]] = df.loc[perm, ["ret", "grad", "held", "exit_ts"]].to_numpy()
        null.append(lifts(d))
        print(f"  shuffle {i + 1}: {null[-1][0]:+.2f} {null[-1][1]:+.2f}", flush=True)
    a = np.array(null)
    print(f"null model lift: mean {a[:, 0].mean():+.2f}, sd {a[:, 0].std():.2f}, share >= real "
          f"{np.mean(a[:, 0] >= real[0]):.2f}")
    print(f"null rule lift: mean {a[:, 1].mean():+.2f}, sd {a[:, 1].std():.2f}, share >= real "
          f"{np.mean(a[:, 1] >= real[1]):.2f}")
    (CACHE / "null.json").write_text(json.dumps({"real": real, "null": a.tolist()}))


def cmd_final(name: str, q: float, rule: str | None = None) -> None:
    """Fit CONFIGS[name] on every discovery buy and save it with its skip threshold (the q-quantile of its own
    training scores, as the walk-forward did) to model/<name>/."""
    df = load()
    cfg = CONFIGS[name]
    m = M.make(cfg).fit(df, M.target(df, cfg["target"]))
    s = m.predict(df)
    thr = float(np.quantile(s, q))
    folder = HERE / "model" / name
    m.save(folder)
    meta = {"name": name, "cfg": {k: v for k, v in cfg.items()}, "q": q, "threshold": thr, "n_train": len(df),
            "days": [df["day"].min(), df["day"].max()], "importance": m.importance(),
            "kept_in_sample": float(np.mean(s >= thr))}
    (folder / "meta.json").write_text(json.dumps(meta, indent=1, default=str))
    k = s >= thr
    print(f"{name}: threshold {thr:.4f} (q {q}); in-sample kept {k.mean():.0%} mean {df.loc[k, 'ret'].mean():+.2f} "
          f"vs {df['ret'].mean():+.2f}")
    print("importance: " + ", ".join(f"{a} {b:.2f}" for a, b in sorted(meta["importance"].items(),
                                                                        key=lambda x: -x[1])[:10]))


def cmd_final_rule(feats_name: str = "rule_all_small") -> None:
    df = load()
    feats = {"rule_market_small": MARKET_SMALL, "rule_coin_small": COIN_SMALL,
             "rule_all_small": MARKET_SMALL + COIN_SMALL}[feats_name]
    conds, v, nc = fit_rule(df, feats)
    folder = HERE / "model"
    folder.mkdir(exist_ok=True)
    (folder / f"{feats_name}.json").write_text(json.dumps({"conds": conds, "fit_on": [df["day"].min(),
                                                                                      df["day"].max()]}, indent=1))
    k = rule_keep(df, conds)
    print(f"{feats_name}: " + " OR ".join(f"{f} {op} {c:.4g}" for f, op, c in conds)
          + f"; in-sample kept {k.mean():.0%} mean {df.loc[k, 'ret'].mean():+.2f} vs {df['ret'].mean():+.2f}")


if __name__ == "__main__":
    args = sys.argv[1:]
    if args and args[0] == "--fake":
        FAKE = True
        CACHE = HERE / "cache"
        args = args[1:]
    cmd = args[0] if args else "wf"
    if cmd == "prep":
        prep()
    elif cmd == "build":
        build()
    elif cmd == "uni":
        cmd_uni()
    elif cmd == "wf":
        cmd_wf(args[1:] or None)
    elif cmd == "distill":
        cmd_distill(*(args[1:2] or []))
    elif cmd == "final":
        cmd_final(args[1], float(args[2]))
    elif cmd == "final_rule":
        cmd_final_rule(*(args[1:2] or []))
    elif cmd == "null":
        cmd_null(*(int(a) for a in args[1:2]))
    else:
        raise SystemExit(__doc__)
