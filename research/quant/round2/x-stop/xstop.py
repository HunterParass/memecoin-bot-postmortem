"""x-stop: the sale after graduation as an optimal stopping problem.

The payoff of a sale is linear in the fill price (qlab.net), and waiting costs nothing by itself (one sale either
way), so the stopping rule doesn't depend on the entry: at each decision time sell iff
    E[ fill(now) | state ]  >  E[ fill(tau*) | state ]      (tau* the best later stopping time)
The regressions are fitted on  y = (continuation fill - fill now) / price now  (a relative advantage of waiting),
and the policy sells at the first grid time with yhat < 0.

Methods (each is `fit(train) -> policy`, `policy(test) -> stop index a path`):
  lsm_ridge   Longstaff-Schwartz, backward over the 180 grid times, a ridge regression at each time (rows of the
              next `win` grid times pooled, their targets already final), on a small basis of the state
  lsm_gbm     the same backward sweep with gradient-boosted trees on the whole state
  dp_grid     fitted value iteration on a discretised state (time x price/G bucket [x agent still buying]): a
              Markov chain estimated on the training weeks, solved exactly backward; its policy is a time-varying
              sell boundary
  fixed/hybrid families: the walk-forward best fixed sale time, and the hybrid's own (judge, bar, sale) retuned
"""
import numpy as np

from xpanel import FEATS, GRID, K, build
from xload import lab

F = {k: n for n, k in enumerate(FEATS)}
COST = lab.costs()
A_MULT = (1 - COST["buy_pct"] / 100) * (1 - COST["sell_amm_pct"] / 100)


def net(ent, fill, extra=0):
    return (fill / ent * A_MULT - COST["fixed_pct"] / 100 - extra * COST["extra_sell_pct"] / 100 - 1) * 100


# ------------------------------------------------------------------ bases


SMALL = ["lx", "ldd", "mom10", "mom30", "mom60", "ag_left", "ag_since", "ag_seen", "buy30", "sell30", "n30"]


def basis_small(X):
    cols = [X[..., F[k]] for k in SMALL]
    lx = X[..., F["lx"]]
    cols += [lx ** 2, np.maximum(lx - 0.3, 0), lx * X[..., F["ag_left"]] / 17.58]
    B = np.stack(cols, -1).astype(np.float64)
    for n, k in enumerate(SMALL):
        if k in ("buy30", "sell30", "n30"):
            B[..., n] = np.log1p(B[..., n])
    return B


def basis_tiny(X):
    lx = X[..., F["lx"]].astype(np.float64)
    return np.stack([lx, lx ** 2, X[..., F["mom30"]], X[..., F["ldd"]]], -1)


BASES = {"small": basis_small, "tiny": basis_tiny}


# ------------------------------------------------------------------ Longstaff-Schwartz


class Ridge:
    def __init__(self, lam):
        self.lam = lam

    def fit(self, B, y):
        self.mu = B.mean(0)
        self.sd = B.std(0) + 1e-9
        Z = (B - self.mu) / self.sd
        self.b0 = y.mean()
        n = Z.shape[1]
        self.w = np.linalg.solve(Z.T @ Z + self.lam * len(y) * np.eye(n), Z.T @ (y - self.b0))
        return self

    def predict(self, B):
        return self.b0 + ((B - self.mu) / self.sd) @ self.w


def _gbm(params):
    import lightgbm as lgb

    p = dict(n_estimators=60, learning_rate=0.08, num_leaves=8, min_child_samples=150, subsample=0.8,
             subsample_freq=1, colsample_bytree=0.8, reg_lambda=5.0, n_jobs=1, verbose=-1, random_state=3)
    p.update(params or {})
    return lgb.LGBMRegressor(**p)


def lsm_fit(d, rows, model="ridge", basis="small", lam=0.05, win=6, clip=None, margin=0.0, from_k=0, gbm=None,
            step=1, last_s=898.0, cf=0):
    """Backward induction on the training paths `rows`. Returns the fitted models by grid index.
    clip: winsorise the targets at +-clip (None: raw; the mean is what we maximise, the jackpots count).
    step: decide every `step` grid times (a coarser decision grid, fewer fits).
    last_s: the forced sale (898: the data's end; 330: the agent's budget is spent by then, a structural prior).
    cf: cross-fitting. Longstaff-Schwartz decides each training path's exercise with a regression fitted on that
        same path (foresight bias: the continuation values come out too rosy, worse the more flexible the model).
        With cf > 1 the training days are split in cf groups and each path's exercise uses a model fitted on the
        other groups; the model kept for the test week is still fitted on all of them."""
    X, fill, known, px = d["X"][rows], d["fill"][rows], d["known"][rows], d["px"][rows]
    n = len(rows)
    KL = k_of(last_s)
    B = BASES[basis](X) if model == "ridge" else X.astype(np.float64)
    cont = fill[:, KL].copy()
    Y = np.full((n, K), np.nan)
    models = {}
    grp = None
    if cf and cf > 1:
        dayof = d["rowday"][rows]
        ud = np.unique(dayof)
        grp = np.searchsorted(ud, dayof) % cf if len(ud) >= cf else None

    def mk():
        return Ridge(lam) if model == "ridge" else _gbm(gbm)
    ks = [k for k in range(KL - 1, from_k - 1, -1) if (k - from_k) % step == 0]
    for k in ks:
        Y[:, k] = (cont - fill[:, k]) / px[:, k]
        hi = min(KL, k + win * step)
        kk = [j for j in range(k, hi, step)]
        m = known[:, kk] & np.isfinite(Y[:, kk])
        yy = Y[:, kk][m]
        if clip is not None:
            yy = np.clip(yy, -clip, clip)
        BB = B[:, kk][m]
        if len(yy) < 50:
            continue
        mdl = mk().fit(BB, yy)
        models[k] = mdl
        ok = known[:, k]
        pred = np.full(n, np.inf)
        if grp is None:
            pred[ok] = mdl.predict(B[ok, k])
        else:
            gg = np.repeat(grp[:, None], len(kk), 1)[m]
            for j in range(cf):
                te = ok & (grp == j)
                if te.any():
                    pred[te] = mk().fit(BB[gg != j], yy[gg != j]).predict(B[te, k])
        ex = pred < -margin
        cont = np.where(ex, fill[:, k], cont)
    return {"models": models, "model": model, "basis": basis, "margin": margin, "KL": KL}


def lsm_apply(d, rows, fit, want_pred=False):
    X, known = d["X"][rows], d["known"][rows]
    n = len(rows)
    B = BASES[fit["basis"]](X) if fit["model"] == "ridge" else X.astype(np.float64)
    tau = np.full(n, fit["KL"])
    done = np.zeros(n, bool)
    P = np.full((n, K), np.nan)
    for k in sorted(fit["models"]):
        ok = known[:, k]
        pred = np.full(n, np.inf)
        if ok.any():
            pred[ok] = fit["models"][k].predict(B[ok, k])
        P[:, k] = pred
        ex = (pred < -fit["margin"]) & ~done
        tau[ex] = k
        done |= ex
    return (tau, P) if want_pred else tau


# ------------------------------------------------------------------ fitted value iteration on a grid


LX_EDGES = np.log(np.array([0.5, 0.65, 0.8, 0.9, 1.0, 1.1, 1.2, 1.35, 1.5, 1.75, 2.0, 2.5, 3.5]))


def _cell(d, rows, use_agent, use_mom=False):
    X, known = d["X"][rows], d["known"][rows]
    c = np.digitize(X[..., F["lx"]], LX_EDGES)            # 0..13
    nb = len(LX_EDGES) + 1
    if use_agent:
        a = (X[..., F["ag_since"]] <= 25).astype(int)     # the agent bought in the last 25 s
        c = c + nb * a
        nb *= 2
    if use_mom:
        m = (X[..., F["mom30"]] > 0).astype(int)
        c = c + nb * m
        nb *= 2
    c = np.where(known, c, -1)
    return c, nb


def dp_fit(d, rows, tstep=3, use_agent=False, use_mom=False, prior=20.0):
    """State: (time index, cell). Value in units of the price now: V = max(E[fill/px], E[px'/px * V']).
    Transitions and price ratios are averaged per (time block, cell) on the training paths; `prior` pseudo-rows
    of the block's all-cell average shrink thin cells. Decisions every tstep grid times (15 s)."""
    fill, px = d["fill"][rows], d["px"][rows]
    cell, nb = _cell(d, rows, use_agent, use_mom)
    ks = list(range(0, K - 1, tstep))
    if ks[-1] != K - 1:
        ks.append(K - 1)
    V = {}
    pol = {}
    adv = {}
    k_last = ks[-1]
    Vn = np.ones(nb)                  # at the forced sale: value/px = E[fill/px], ~1
    m = cell[:, k_last] >= 0
    r = np.where(m, fill[:, k_last] / px[:, k_last], np.nan)
    for b in range(nb):
        s = m & (cell[:, k_last] == b)
        Vn[b] = (np.nansum(r[s]) + prior * np.nanmean(r)) / (s.sum() + prior)
    V[k_last] = Vn
    for a in range(len(ks) - 2, -1, -1):
        k, k2 = ks[a], ks[a + 1]
        m = (cell[:, k] >= 0) & (cell[:, k2] >= 0)
        now = fill[:, k] / px[:, k]
        nxt = px[:, k2] / px[:, k] * V[k2][np.maximum(cell[:, k2], 0)]
        g_now, g_next = np.nanmean(now[m]), np.nanmean(nxt[m])
        Vk = np.ones(nb)
        pk = np.zeros(nb, bool)
        ak = np.zeros(nb)
        for b in range(nb):
            s = m & (cell[:, k] == b)
            e_now = (now[s].sum() + prior * g_now) / (s.sum() + prior)
            e_next = (nxt[s].sum() + prior * g_next) / (s.sum() + prior)
            pk[b] = e_now > e_next
            ak[b] = e_next - e_now
            Vk[b] = max(e_now, e_next)
        V[k], pol[k], adv[k] = Vk, pk, ak
    return {"pol": pol, "V": V, "adv": adv, "use_agent": use_agent, "use_mom": use_mom, "nb": nb}


def dp_apply(d, rows, fit):
    cell, _ = _cell(d, rows, fit["use_agent"], fit["use_mom"])
    n = len(rows)
    tau = np.full(n, K - 1)
    done = np.zeros(n, bool)
    for k in sorted(fit["pol"]):
        ok = cell[:, k] >= 0
        ex = ok & fit["pol"][k][np.maximum(cell[:, k], 0)] & ~done
        tau[ex] = k
        done |= ex
    return tau


# ------------------------------------------------------------------ simple families


def k_of(s):
    return int(np.argmin(np.abs(GRID - s)))


def hybrid_tau(d, rows, judge=30.0, bar=1.1, sale=300.0, pop=None):
    """The hybrid on the panel's grid: at g+judge sell if under bar x G (or, with pop, at pop x G or more), else at
    g+sale."""
    kj, ks = k_of(judge), k_of(sale)
    lx = d["X"][rows][:, kj, F["lx"]]
    kn = d["known"][rows][:, kj]
    tau = np.full(len(rows), ks)
    sell = kn & (lx < np.log(max(bar, 1e-12)))
    if pop is not None:
        sell |= kn & (lx >= np.log(pop))
    tau[sell] = kj
    return tau


# ------------------------------------------------------------------ evaluation


def folds(d):
    weeks = sorted({m["week"] for m in d["meta"]})
    return [w for w in weeks if "2026-08-17" <= w <= "2026-10-05"]


def split(d, week):
    tr = np.array([m["row"] for m in d["meta"] if m["pool"] and m["week"] < week], int)
    te = np.array([m["row"] for m in d["meta"] if m["pool"] and m["week"] == week], int)
    return tr, te


def walk(d, fit_apply, verbose=False):
    """fit_apply(d, train rows, test rows) -> stop index for each test row. Returns {row: tau} stitched."""
    out = {}
    for w in folds(d):
        tr, te = split(d, w)
        tau = fit_apply(d, tr, te)
        out.update(dict(zip(te.tolist(), np.asarray(tau).tolist())))
        if verbose:
            print("  fold", w, len(tr), len(te), flush=True)
    return out


def rets(d, taus, key="ref"):
    """One row a buy of the 8 fold weeks: the policy's net return and the reference's (never-graduates and
    curve-sold buys are the same on both sides)."""
    ent_by_row = {}
    rows = []
    fw = set(folds(d))
    for m in d["meta"]:
        if m["week"] not in fw:
            continue
        if m["pool"] and m["row"] in taus:
            t = taus[m["row"]]
            if isinstance(t, (list, tuple)):       # a split sale: [(share, k), ...]
                ks = {k for _, k in t}
                r = sum(sh * net(m["entry_px"], d["fill"][m["row"], k]) for sh, k in t) - (len(ks) - 1) * COST[
                    "extra_sell_pct"]
                kk = max(ks)
            else:
                r = net(m["entry_px"], d["fill"][m["row"], t])
                kk = t
            rows.append({"day": m["day"], "week": m["week"], "ret": float(r), "ref": m[key], "pool": True,
                         "s": float(GRID[kk]), "mint": m["mint"]})
        else:
            rows.append({"day": m["day"], "week": m["week"], "ret": m[key], "ref": m[key], "pool": False,
                         "s": np.nan, "mint": m["mint"]})
    return rows


def score(rows, boot=2000, seed=11):
    rng = np.random.default_rng(seed)
    dif = np.array([r["ret"] - r["ref"] for r in rows])
    ret = np.array([r["ret"] for r in rows])
    days = np.array([r["day"] for r in rows])
    weeks = np.array([r["week"] for r in rows])
    ud = np.unique(days)
    sums = np.array([dif[days == x].sum() for x in ud])
    cnts = np.array([(days == x).sum() for x in ud])
    idx = rng.integers(0, len(ud), (boot, len(ud)))
    bm = sums[idx].sum(1) / cnts[idx].sum(1)
    wk = {w: float(dif[weeks == w].mean()) for w in np.unique(weeks)}
    n1 = max(1, int(round(0.01 * len(rows))))
    o = np.argsort(-ret)
    keep = np.ones(len(rows), bool)
    keep[o[:n1]] = False
    o2 = np.argsort(-dif)
    keep2 = np.ones(len(rows), bool)
    keep2[o2[:n1]] = False
    o3 = np.argsort(-np.maximum(ret, np.array([r["ref"] for r in rows])))
    keep3 = np.ones(len(rows), bool)
    keep3[o3[:n1]] = False
    return {"n": len(rows), "gain": float(dif.mean()), "lo": float(np.quantile(bm, 0.05)),
            "hi": float(np.quantile(bm, 0.95)), "p_le0": float((bm <= 0).mean()), "weeks": wk,
            "folds_pos": int(sum(v > 0 for v in wk.values())), "wo_top1_ret": float(dif[keep].mean()),
            "wo_top1_diff": float(dif[keep2].mean()), "wo_top1_either": float(dif[keep3].mean()),
            "mean_ret": float(ret.mean()), "mean_ref": float(np.mean([r["ref"] for r in rows])),
            "median_ret": float(np.median(ret)), "changed": float((np.abs(dif) > 1e-9).mean())}


def line(name, sc):
    wk = " ".join(f"{v:+.1f}" for v in sc["weeks"].values())
    return (f"{name}: gain {sc['gain']:+.2f} (90% {sc['lo']:+.2f} to {sc['hi']:+.2f}), folds+ {sc['folds_pos']}/"
            f"{len(sc['weeks'])} [{wk}], w/o top1% (by ret {sc['wo_top1_ret']:+.2f}, by diff "
            f"{sc['wo_top1_diff']:+.2f}, either {sc['wo_top1_either']:+.2f}), mean {sc['mean_ret']:+.2f} vs ref "
            f"{sc['mean_ref']:+.2f}, median {sc['median_ret']:+.2f}, changed {sc['changed']:.0%}, n {sc['n']}")


if __name__ == "__main__":
    d = build()
    print(len(d["meta"]), d["X"].shape)
