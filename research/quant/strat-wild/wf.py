"""strat-wild's walk-forward experiments (discovery only). Every model for day d is fitted on days before d.

  python wf.py gbm|knn|shape|regime|contagion|ensemble|early|all

Each family writes results/<family>.json: every variant it tried (its trades and its most positions open at once).
report.py reads them all and scores each with the total number of variants as `tried`.
"""

from __future__ import annotations

import json
import math
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wild  # noqa: E402
from wild import qlab  # noqa: E402

HERE = Path(__file__).resolve().parent
RES = HERE / "results" if wild.REAL else wild.CACHE / "results"
BURN = int(__import__("os").environ.get("WILD_BURN", 10))   # the first days only train; the walk-forward trades the rest
CLIP = (-100.0, 200.0)        # a label clip: one 30x coin shouldn't be the whole fit
GBM_PARAMS = dict(objective="huber", alpha=30.0, learning_rate=0.06, num_leaves=31, min_data_in_leaf=300,
                  feature_fraction=0.7, bagging_fraction=0.7, bagging_freq=1, lambda_l2=10.0, num_threads=2,
                  verbose=-1, seed=7)
GBM_ROUNDS = 200
MAX_TRAIN = 600_000
DROP = {"hour", "dow"}        # calendar features left out: 5 weeks can't teach a weekday


def days():
    return qlab.days("discovery")


def oos_days():
    return days()[BURN:]


def load(kind: str = "s85", cols: list[str] | None = None) -> pd.DataFrame:
    parts = []
    for d in days():
        p = wild.CACHE / f"{kind}_{d}.parquet"
        if p.exists():
            parts.append(pd.read_parquet(p, columns=cols))
    if not parts:
        return pd.DataFrame()
    S = pd.concat(parts, ignore_index=True)
    first = S.groupby("mint")["day"].transform("min")      # each coin once: its first trigger day
    S = S[S["day"] == first].reset_index(drop=True)
    return wild.finish(S, wild.disc_coins())               # the net at the audited costs; the rule's closed trades


events = wild.events


def gbm_feats(S: pd.DataFrame) -> list[str]:
    return [c for c in wild.feature_cols(S) if c not in DROP]


def save(family: str, variants: dict) -> None:
    RES.mkdir(exist_ok=True)
    out = {}
    for name, rows in variants.items():
        rows = [{k: (round(v, 4) if isinstance(v, float) else v) for k, v in r.items()} for r in rows]
        out[name] = {"rows": rows, "max_open": wild.max_open(rows) if rows else 0}
    (RES / f"{family}.json").write_text(json.dumps(out))
    for name, v in out.items():
        e = qlab.evaluate(v["rows"]) if v["rows"] else {"n": 0}
        if e["n"]:
            print(f"  {name}: n {e['n']}, mean {e['mean']:+.2f}, med {e['median']:+.2f}, wo1% "
                  f"{e['mean_wo_top1pct']:+.2f}, p {e['p_mean_le_0']:.3f}, weeks {e['weeks_up']}/{e['weeks']}, "
                  f"max open {v['max_open']}", flush=True)
        else:
            print(f"  {name}: no trades", flush=True)


# ------------------------------------------------------------------ GBM path model


def fit_gbm(tr: pd.DataFrame, feats: list[str], seed: int = 7, rounds: int = GBM_ROUNDS, params: dict | None = None):
    import lightgbm as lgb

    tr = tr[tr["ret"].notna()]
    if len(tr) > MAX_TRAIN:
        tr = tr.sample(MAX_TRAIN, random_state=seed)
    n = tr.groupby("mint")["q"].transform("size").to_numpy(float)
    w = 1.0 / np.sqrt(n)
    y = np.clip(tr["ret"].to_numpy(float), *CLIP)
    ds = lgb.Dataset(tr[feats].to_numpy(np.float32), label=y, weight=w, feature_name=feats, free_raw_data=True)
    return lgb.train({**GBM_PARAMS, **(params or {}), "seed": seed}, ds, num_boost_round=rounds)


def gbm_walk(S: pd.DataFrame, feats: list[str], every: int = 1, tag: str = "s85", params: dict | None = None) -> np.ndarray:
    """Out-of-sample predictions for every row of the walk-forward days (NaN on the burn-in days)."""
    cache = wild.CACHE / f"gbmpred_{tag}_{len(feats)}_{every}.npy"
    if cache.exists():
        p = np.load(cache)
        if len(p) == len(S):
            return p
    pred = np.full(len(S), np.nan)
    model = None
    for i, d in enumerate(oos_days()):
        t = time.time()
        if model is None or i % every == 0:
            model = fit_gbm(S[S["day"] < d], feats, params=params)
        m = (S["day"] == d).to_numpy()
        if m.any():
            pred[m] = model.predict(S.loc[m, feats].to_numpy(np.float32))
        print(f"   gbm {d}: {m.sum()} rows, {time.time() - t:.0f}s", flush=True)
    np.save(cache, pred)
    return pred


def run_gbm():
    S = load("s85")
    feats = gbm_feats(S)
    pred = gbm_walk(S, feats, every=2)
    oos = ~np.isnan(pred)
    S, pred = S[oos].reset_index(drop=True), pred[oos]
    v = {}
    for th in (5.0, 10.0, 20.0):
        v[f"gbm_enter>{th:g}"] = wild.simulate(S, pred > th)
    v["gbm_enter>10_cap2"] = wild.simulate(S, pred > 10, cap=2)
    # the model's own exit: sell on the curve once its forecast for buying now falls under -10%
    tapes, gs = model_exit_inputs(S, pred > 10)
    v["gbm_enter>10_exit<-10"] = wild.simulate(S, pred > 10, exit_sig=pred < -10, tapes=tapes, gs=gs)
    # capped Kelly-style sizing by predicted edge: 0.5x to 2x a stake (rows scored per stake)
    size = np.clip(pred / 20.0, 0.5, 2.0)
    v["gbm_enter>10_sized"] = stake_norm(wild.simulate(S, pred > 10, size=size))
    save("gbm", v)
    imp_report(S, feats)


def run_knn_diag():
    """Which part of the match carries knn25>0, and does it survive another k (diagnostics, each a variant)."""
    S = load("s85")
    E = events(S).reset_index(drop=True)
    v = {}
    for name, k, part in (("knn50>0", 50, "all"), ("knn25_path_only>0", 25, "path"),
                          ("knn25_climb_only>0", 25, "climb")):
        sc = knn_walk(E, k=k, part=part)
        ok = ~np.isnan(sc)
        v[name] = wild.simulate(E[ok], (sc[ok] > 0) & bot_range(E[ok]))
    save("knn_diag", v)


def look_walk(E: pd.DataFrame, feats: list[str], params: dict | None = None, rounds: int = 200) -> np.ndarray:
    """A GBM on the look events alone (one decision a coin, so no coin's many chances to look good): each
    walk-forward day predicted by a model of the days before it."""
    import lightgbm as lgb

    pred = np.full(len(E), np.nan)
    day = E["day"].to_numpy()
    y = np.clip(E["ret"].to_numpy(float), *CLIP)
    ok = ~np.isnan(y)
    X = E[feats].to_numpy(np.float32)
    p = {**GBM_PARAMS, "min_data_in_leaf": 50, "num_leaves": 15, **(params or {})}
    for d in oos_days():
        tr = (day < d) & ok
        m = lgb.train(p, lgb.Dataset(X[tr], label=y[tr], feature_name=feats), num_boost_round=rounds)
        q = day == d
        if q.any():
            pred[q] = m.predict(X[q])
    return pred


def run_look_gbm():
    """Added after the all-decision path models failed: the same features, one decision a coin (the look)."""
    S = load("s85")
    E = events(S).reset_index(drop=True)
    feats = gbm_feats(E)
    v = {}
    for name, params in (("look_gbm_huber>0", None), ("look_gbm_l2>0", L2)):
        pr = look_walk(E, feats, params)
        np.save(wild.CACHE / f"{name.split('>')[0]}.npy", pr)
        ok = ~np.isnan(pr)
        v[name] = wild.simulate(E[ok], (pr[ok] > 0) & bot_range(E[ok]))
        if params is None:   # the bot's two slots
            v[name + "_cap2"] = wild.simulate(E[ok], (pr[ok] > 0) & bot_range(E[ok]), cap=2)
    # the two pattern readers at the look together: the kNN's and the look GBM's (Huber) ranks, each against the
    # earlier days' scores only
    kn, gb = np.load(wild.CACHE / "knn_euc_25.npy"), np.load(wild.CACHE / "look_gbm_huber.npy")
    day = E["day"].to_numpy()
    z = []
    for col in (kn, gb):
        r = np.full(len(E), np.nan)
        for d in oos_days()[1:]:
            prior = col[(day < d) & ~np.isnan(col)]
            m = day == d
            r[m] = np.searchsorted(np.sort(prior), col[m]) / max(len(prior), 1)
        z.append(r)
    ens = (z[0] + z[1]) / 2
    ok = ~np.isnan(ens)
    v["look_knn+gbm_rank>0.5"] = wild.simulate(E[ok], (ens[ok] > 0.5) & bot_range(E[ok]))
    save("look_gbm", v)


L2 = {"objective": "regression"}    # the mean, not Huber's near-median: the score is the mean of the trades


def run_gbm_l2():
    """The same path model fitted to the mean (L2 on the clipped outcome). Added after the Huber fit's buys came out
    with a high median and a poor mean (it learns the typical coin, not the -85% non-graduates' weight)."""
    S = load("s85")
    feats = gbm_feats(S)
    pred = gbm_walk(S, feats, every=2, tag="s85_l2", params=L2)
    oos = ~np.isnan(pred)
    S, pred = S[oos].reset_index(drop=True), pred[oos]
    print("  prediction quantiles:", np.round(np.quantile(pred, [0.5, 0.9, 0.99, 0.999]), 1))
    v = {}
    for th in (5.0, 10.0, 20.0):
        v[f"gbm_l2>{th:g}"] = wild.simulate(S, pred > th)
    v["gbm_l2>10_cap2"] = wild.simulate(S, pred > 10, cap=2)
    tapes, gs = model_exit_inputs(S, pred > 10)
    v["gbm_l2>10_exit<-5"] = wild.simulate(S, pred > 10, exit_sig=pred < -5, tapes=tapes, gs=gs)
    save("gbm_l2", v)


def stake_norm(rows):
    """Sized rows as % a stake: ret * size / mean size, so evaluate()'s mean is the stake-weighted mean."""
    if not rows:
        return rows
    ms = np.mean([r["size"] for r in rows])
    return [{**r, "ret": r["ret"] * r["size"] / ms} for r in rows]


def model_exit_inputs(S, enter):
    mints = S.loc[np.asarray(enter, bool), "mint"].unique().tolist()
    c = wild.disc_coins()
    gday = {(m, d): g for m, d, g in zip(c["mint"], c["day"], c["g"])}
    mday = S.drop_duplicates("mint").set_index("mint")["day"]
    tapes = {}
    for d, ms in S[S["mint"].isin(mints)].groupby("day")["mint"]:
        tapes.update(wild.coin_arrays(qlab.curve(d, ms.unique().tolist())))
    gs = {m: float(gday[(m, mday[m])]) for m in mints}
    return tapes, gs


def imp_report(S, feats):
    m = fit_gbm(S, feats, rounds=150)
    imp = sorted(zip(feats, m.feature_importance("gain")), key=lambda x: -x[1])[:15]
    print("  top features (gain):", ", ".join(f"{f}" for f, _ in imp))


# ------------------------------------------------------------------ nearest neighbours and DTW at the look


knn_space = wild.knn_space


def dtw_band(a: np.ndarray, B: np.ndarray, band: int = 3) -> np.ndarray:
    """DTW distance of one path `a` (L) to each row of B (n, L), with a Sakoe-Chiba band."""
    L = len(a)
    n = B.shape[0]
    D = np.full((n, L + 1, L + 1), np.inf)
    D[:, 0, 0] = 0.0
    for i in range(1, L + 1):
        for j in range(max(1, i - band), min(L, i + band) + 1):
            c = (a[i - 1] - B[:, j - 1]) ** 2
            D[:, i, j] = c + np.minimum(np.minimum(D[:, i - 1, j], D[:, i, j - 1]), D[:, i - 1, j - 1])
    return np.sqrt(D[:, L, L])


def knn_walk(E: pd.DataFrame, k: int = 25, dtw: bool = False, part: str = "all") -> np.ndarray:
    """Each walk-forward day's events scored by their k nearest events of earlier days: the mean clipped outcome."""
    X = knn_space(E)
    if part == "path":          # the last two minutes of price and flow only
        X = X[:, :2 * wild.PATH_K]
    elif part == "climb":       # the climb from the first look only (its shape, its time, the price now)
        X = X[:, 2 * wild.PATH_K:]
    y = np.clip(E["ret"].to_numpy(float), *CLIP)
    ok = ~np.isnan(E["ret"].to_numpy(float))
    day = E["day"].to_numpy()
    score = np.full(len(E), np.nan)
    pcols = [f"p{j}" for j in range(wild.PATH_K, 0, -1)] + [f"s{j}" for j in range(wild.SHAPE_K)]
    P = np.nan_to_num(E[pcols].to_numpy(float))
    for d in oos_days():
        lib = np.flatnonzero((day < d) & ok)
        qi = np.flatnonzero(day == d)
        if len(lib) < k or not len(qi):
            continue
        mu, sd = X[lib].mean(0), X[lib].std(0) + 1e-6
        L = (X[lib] - mu) / sd
        Q = (X[qi] - mu) / sd
        for a, row in zip(qi, Q):
            dist = np.sqrt(((L - row) ** 2).sum(1))
            if dtw:
                pre = np.argsort(dist)[:200]
                dd = dtw_band(P[a], P[lib[pre]])
                nn = lib[pre[np.argsort(dd)[:k]]]
            else:
                nn = lib[np.argsort(dist)[:k]]
            score[a] = y[nn].mean()
    return score


def bot_range(E):
    return ((E["x"] >= 0.85) & (E["x"] <= 0.97)).to_numpy()


def run_knn():
    S = load("s85")
    E = events(S).reset_index(drop=True)
    v = {}
    for k, dtw in ((25, False), (25, True)):
        sc = knn_walk(E, k=k, dtw=dtw)
        np.save(wild.CACHE / f"knn_{'dtw' if dtw else 'euc'}_{k}.npy", sc)
        oos = ~np.isnan(sc)
        for th in (0.0, 10.0):
            v[f"knn{'_dtw' if dtw else ''}{k}>{th:g}"] = wild.simulate(E[oos], (sc[oos] > th) & bot_range(E[oos]))
        if not dtw:      # the bot's two slots
            v[f"knn{k}>0_cap2"] = wild.simulate(E[oos], (sc[oos] > 0) & bot_range(E[oos]), cap=2)
    # the library and the queries both the bot's own buys (85-97% at its look)
    B = E[bot_range(E)].reset_index(drop=True)
    inoos = B["day"].isin(set(oos_days())).to_numpy()
    v["baseline_replica_oos"] = wild.simulate(B[inoos], np.ones(inoos.sum(), bool))
    v["baseline_replica_oos_cap2"] = wild.simulate(B[inoos], np.ones(inoos.sum(), bool), cap=2)
    sb = knn_walk(B, k=25)
    np.save(wild.CACHE / "knn_inrange_25.npy", sb)
    ok = ~np.isnan(sb)
    v["knn25_inrange>0"] = wild.simulate(B[ok], sb[ok] > 0)
    save("knn", v)


# ------------------------------------------------------------------ climb shapes, clustered by earlier weeks


def shape_space(E):
    s = E[[f"s{k}" for k in range(wild.SHAPE_K)]].to_numpy(float)
    return np.nan_to_num(np.column_stack([s, np.log1p(E["since_seen"].clip(lower=0)) / 3,
                                          np.log1p(E["climb_s"].fillna(0)) / 3]))


def shape_walk(E: pd.DataFrame, k: int = 8, min_n: int = 30) -> np.ndarray:
    """Each walk-forward week's events scored by their climb cluster's mean outcome on the weeks before."""
    from sklearn.cluster import KMeans

    X = shape_space(E)
    y = np.clip(E["ret"].to_numpy(float), *CLIP)
    ok = ~np.isnan(E["ret"].to_numpy(float))
    wk = np.array([qlab.week_of(d) for d in E["day"]])
    first_oos = oos_days()[0] if oos_days() else None
    score = np.full(len(E), np.nan)
    for w in sorted(set(wk)):
        qi = np.flatnonzero((wk == w) & (E["day"].to_numpy() >= first_oos))
        lib = np.flatnonzero((E["day"].to_numpy() < max(first_oos, w)) & ok)
        if not len(qi) or len(lib) < k * min_n:
            continue
        km = KMeans(n_clusters=k, n_init=5, random_state=7).fit(X[lib])
        lab = km.labels_
        means = np.array([y[lib][lab == c].mean() if (lab == c).sum() >= min_n else np.nan for c in range(k)])
        score[qi] = means[km.predict(X[qi])]
    return score


def run_shape():
    S = load("s85")
    E = events(S).reset_index(drop=True)
    sc = shape_walk(E)
    np.save(wild.CACHE / "shape8.npy", sc)
    oos = ~np.isnan(sc)
    # (the first try clustered every event, most of them under 85%: no cluster paid, no trades)
    v = {"shape8_all_events>0": wild.simulate(E[oos], (sc[oos] > 0) & bot_range(E[oos]))}
    # the climbs of the buys the bot would make (85-97% at its look), clustered on those alone
    B = E[bot_range(E)].reset_index(drop=True)
    sb = shape_walk(B)
    print("  in-range cluster scores:", np.unique(np.round(sb[~np.isnan(sb)], 1)))
    ok = ~np.isnan(sb)
    v["shape8_inrange>0"] = wild.simulate(B[ok], sb[ok] > 0)
    save("shape", v)


# ------------------------------------------------------------------ regime and contagion on the rule's own buys


def rule_rows(days_: list[str]):
    return wild.baseline_rows(wild.disc_coins(), days_)


def run_regime():
    cdf = wild.disc_coins()
    mkt = wild.Market(cdf)
    base = rule_rows(oos_days())
    f = mkt.features(np.array([r["decision_ts"] for r in base]))
    v = {"baseline_oos": base}
    v["regime_mean10>0"] = [r for r, x in zip(base, f["r_mean10"]) if x > 0]
    v["regime_mean30>0"] = [r for r, x in zip(base, f["r_mean30"]) if x > 0]
    v["regime_win10>=0.5"] = [r for r, x in zip(base, f["r_win10"]) if x >= 0.5]
    # added after the three above read worse than the rule: the flip (trade while the recent trades LOSE), post hoc
    v["regime_mean10<=0_posthoc"] = [r for r, x in zip(base, f["r_mean10"]) if not x > 0]
    save("regime", v)


def run_contagion():
    cdf = wild.disc_coins()
    mkt = wild.Market(cdf)
    base = rule_rows(days())
    f = mkt.features(np.array([r["decision_ts"] for r in base]))
    oos = set(oos_days())
    v = {}
    for key in ("m_grad60", "m_active"):
        keep = []
        for d in oos_days():
            prior = [x for r, x in zip(base, f[key]) if r["day"] < d]
            cut = float(np.median(prior)) if prior else -np.inf
            keep += [r for r, x in zip(base, f[key]) if r["day"] == d and x >= cut]
        v[f"wave_{key}>=median_before"] = keep
    assert all(r["day"] in oos for rows in v.values() for r in rows)
    save("contagion", v)


# ------------------------------------------------------------------ ensemble at the look


def run_ensemble():
    S = load("s85")
    feats = gbm_feats(S)
    pred = gbm_walk(S, feats, every=2)
    S["gbm"] = pred
    E = events(S).reset_index(drop=True)
    kn = np.load(wild.CACHE / "knn_euc_25.npy")
    sh = np.load(wild.CACHE / "shape8.npy")
    assert len(kn) == len(E) == len(sh)
    Z = []
    day = E["day"].to_numpy()
    for col in (E["gbm"].to_numpy(float), kn, sh):
        z = np.full(len(E), np.nan)
        for d in oos_days():     # each score ranked against the earlier walk-forward days' scores only
            prior = col[(day < d) & ~np.isnan(col)]
            m = day == d
            if len(prior) >= 50:
                z[m] = np.searchsorted(np.sort(prior), col[m]) / len(prior)
        Z.append(z)
    Z = np.array(Z)
    ens = np.nanmean(Z, axis=0)
    ok = ~np.all(np.isnan(Z), axis=0)
    v = {}
    for th in (0.6, 0.7):
        v[f"ens_rank>{th:g}"] = wild.simulate(E[ok], (ens[ok] > th) & bot_range(E[ok]))
    v["gbm_at_look>10"] = wild.simulate(E[~np.isnan(E["gbm"])], (E["gbm"][~np.isnan(E["gbm"])] > 10).to_numpy()
                                        & bot_range(E[~np.isnan(E["gbm"])]))
    save("ensemble", v)


# ------------------------------------------------------------------ the early universe (wallets: every trigger)


def run_early():
    """The early universe (wallets(): every trigger coin, whether or not it reaches 85%): the path model over every
    moment from the scanner's first sight to 25 min after it (refitted every 4th day, on at most 300k rows)."""
    global MAX_TRAIN
    S = load("early")
    if S.empty:
        print("no early samples (wallets not pushed yet)")
        return
    feats = gbm_feats(S)
    MAX_TRAIN = 300_000
    pred = gbm_walk(S, feats, every=4, tag="early")
    oos = ~np.isnan(pred)
    S2, p2 = S[oos].reset_index(drop=True), pred[oos]
    del S
    print("  prediction quantiles:", np.round(np.quantile(p2, [0.5, 0.9, 0.99, 0.999]), 1))
    v = {}
    for th in (10.0, 20.0):
        v[f"early_gbm>{th:g}"] = wild.simulate(S2, p2 > th)
    v["early_gbm>20_cap2"] = wild.simulate(S2, p2 > 20, cap=2)
    save("early", v)


def run_early_events():
    """The early universe at one moment a coin, 60 s and 120 s after the scanner first sees it at 60%+ (set before
    any early result was read): the 25 nearest such moments of earlier days, and a small GBM of earlier days'
    moments, as the two look finalists do; buy (at 97% or under) when the score is above 0 (and > 10 for the kNN, as
    planned in phase 1); 2 slots for the finalists' twins. Plus the reference: buy every coin then."""
    S = load("early")
    if S.empty:
        print("no early samples (wallets not pushed yet)")
        return
    ev = {at: events(S, at_s=at).reset_index(drop=True) for at in (60.0, 120.0)}
    del S
    v = {}
    for at, E in ev.items():
        tag = f"at{int(at)}"
        top = (E["x"] <= 0.97).to_numpy()
        ins = E["day"].isin(set(oos_days())).to_numpy()
        v[f"early_reference_every_coin_{tag}"] = wild.simulate(E[ins], top[ins])
        v[f"early_reference_every_coin_{tag}_cap2"] = wild.simulate(E[ins], top[ins], cap=2)
        sc = knn_walk(E, k=25)
        np.save(wild.CACHE / f"early_knn_{tag}.npy", sc)
        ok = ~np.isnan(sc)
        if at == 60.0:
            v[f"early_knn25_{tag}>10"] = wild.simulate(E[ok], (sc[ok] > 10) & top[ok])
            v[f"early_knn25_{tag}>0"] = wild.simulate(E[ok], (sc[ok] > 0) & top[ok])
        v[f"early_knn25_{tag}>0_cap2"] = wild.simulate(E[ok], (sc[ok] > 0) & top[ok], cap=2)
        feats = gbm_feats(E)
        pr = look_walk(E, feats)
        np.save(wild.CACHE / f"early_look_gbm_{tag}.npy", pr)
        ok = ~np.isnan(pr)
        if at == 60.0:
            v[f"early_look_gbm_{tag}>0"] = wild.simulate(E[ok], (pr[ok] > 0) & top[ok])
        v[f"early_look_gbm_{tag}>0_cap2"] = wild.simulate(E[ok], (pr[ok] > 0) & top[ok], cap=2)
    save("early_events", v)


FAMILIES = {"gbm": run_gbm, "gbm_l2": run_gbm_l2, "look_gbm": run_look_gbm, "knn_diag": run_knn_diag, "knn": run_knn, "shape": run_shape, "regime": run_regime, "contagion": run_contagion,
            "ensemble": run_ensemble, "early": run_early, "early_events": run_early_events}

if __name__ == "__main__":
    which = sys.argv[1:] or ["all"]
    if which == ["all"]:
        which = list(FAMILIES)
    for w in which:
        t = time.time()
        print(f"== {w}", flush=True)
        FAMILIES[w]()
        print(f"== {w} done in {time.time() - t:.0f}s", flush=True)
