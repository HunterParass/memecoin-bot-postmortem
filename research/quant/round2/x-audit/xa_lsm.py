"""x-stop's best claim (lsm_ridge_small_clip1) rebuilt with x-audit's own code: my loader, my pool panel (the bot's
own causal agent rule, no first-swap fill), my Longstaff-Schwartz, scored against my agent-timed hybrid.

The policy (x-stop's spec, xstop.py): decision grid g+5..g+895 every 5 s and the forced sale at g+898. At each grid
time the state is read from swaps with ts <= g+s; a sale fills at the last swap by g+s+2. Backward from the end, a
ridge regression (lam 0.05 x n on standardised features, the next 6 grid times pooled, targets clipped at +-1) of
(continuation fill - fill now) / price now on a small basis; sell at the first grid time whose forecast is < 0.
Fitted per fold on the weeks before it only."""

from __future__ import annotations

import pickle
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import xa_bar as B  # noqa: E402
import xa_sim as S  # noqa: E402

L, lab = S.L, S.lab
GRID = np.concatenate([np.arange(5.0, 896.0, 5.0), [898.0]])
K = len(GRID)
BUDGET = 17.58
AGENT_RULE = "bot"     # "bot": boost._agent_buys_causal (80% of gaps 8-16 s); "exitsim": exitsim.agent_flags
FILL_FIRST = False     # True: a fill with no swap known by then takes the first swap's price (exitsim's fallback)
NAMES = ["lx", "ldd", "mom10", "mom30", "mom60", "ag_left", "ag_since", "ag_seen", "buy30", "sell30", "n30"]


def coin_panel(c):
    g, pts, ppx, buy, sol = c["g"], c["pts"], c["ppx"], c["pbuy"], c["psol"]
    t = g + GRID
    i = np.searchsorted(pts, t, side="right") - 1
    known = i >= 0
    ii = np.maximum(i, 0)
    px = ppx[ii]
    j = np.searchsorted(pts, np.minimum(t + S.LAT, g + lab.POOL_AFTER_S), side="right") - 1
    fill = np.where(j >= 0, ppx[np.maximum(j, 0)], ppx[0] if FILL_FIRST else np.nan)
    cmax = np.maximum.accumulate(ppx)
    if AGENT_RULE == "exitsim":
        sys.path.insert(0, str(HERE.parents[1] / "exits"))
        import exitsim
        flag, spent, _ = exitsim.agent_flags(pts, c["pwal"], buy, sol, g)
    else:
        ag = S.agent_buys(c)
        flag = np.isin(pts, ag) & buy
        spent = np.zeros(len(pts))
    # the agent wallet's cumulative SOL at its flagged buys (its spend so far)
    if flag.any() and AGENT_RULE != "exitsim":
        w = c["pwal"]
        cum = {}
        for n in range(len(pts)):
            if w[n] not in cum:
                cum[w[n]] = 0.0
            cum[w[n]] += sol[n]
            if flag[n]:
                spent[n] = cum[w[n]]
    sp = np.maximum.accumulate(np.where(flag, spent, 0.0))
    nflag = np.concatenate([[0], np.cumsum(flag)])
    lastf = np.maximum.accumulate(np.where(flag, pts, -np.inf))

    def back(d):
        b = np.searchsorted(pts, t - d, side="right") - 1
        return np.where(b >= 0, ppx[np.maximum(b, 0)], ppx[0])

    cb = np.concatenate([[0], np.cumsum(np.where(buy & ~flag, sol, 0.0))])
    cs = np.concatenate([[0], np.cumsum(np.where(~buy, sol, 0.0))])
    b30 = np.searchsorted(pts, t - 30, side="right") - 1
    X = np.stack([
        np.log(px / lab.G), np.log(cmax[ii] / px), np.log(px / back(10)), np.log(px / back(30)),
        np.log(px / back(60)), BUDGET - np.where(known, sp[ii], 0.0),
        np.clip(np.where(known, t - lastf[ii], np.inf), 0, 120), (nflag[i + 1] > 0).astype(float),
        cb[i + 1] - cb[b30 + 1], cs[i + 1] - cs[b30 + 1], (i + 1 - (b30 + 1)).astype(float)], -1)
    return X, fill, known & np.isfinite(fill), px


def basis(X):
    B_ = X.copy()
    for n in (8, 9, 10):
        B_[..., n] = np.log1p(np.maximum(B_[..., n], 0))
    lx = X[..., 0]
    return np.concatenate([B_, np.stack([lx ** 2, np.maximum(lx - 0.3, 0), lx * X[..., 5] / BUDGET], -1)], -1)


def build():
    f = L.CACHE / f"lsm_panel_v1_{AGENT_RULE}_{int(FILL_FIRST)}.pkl"
    if f.exists():
        return pickle.loads(f.read_bytes())
    coins = L.all_coins()
    ref, _ = S.run(coins)
    rb = {r["mint"]: r for r in ref}
    meta, Xs, Fs, Ks, Ps = [], [], [], [], []
    for c in coins:
        if c["mint"] not in rb:
            continue
        pool = c["g"] is not None and c["g"] <= c["entry_ts"] + 7200.0 and len(c["pts"]) > 0
        m = {"mint": c["mint"], "day": c["day"], "ent": c["entry_px"], "ref": rb[c["mint"]]["ret"], "row": -1}
        if pool:
            X, fill, known, px = coin_panel(c)
            m["row"] = len(Xs)
            Xs.append(basis(X))
            Fs.append(fill)
            Ks.append(known)
            Ps.append(px)
        meta.append(m)
    d = {"meta": meta, "B": np.stack(Xs), "fill": np.stack(Fs), "known": np.stack(Ks), "px": np.stack(Ps)}
    f.write_bytes(pickle.dumps(d))
    return d


class Ridge:
    def fit(self, Z, y, lam):
        self.mu, self.sd = Z.mean(0), Z.std(0) + 1e-9
        Zs = (Z - self.mu) / self.sd
        self.b0 = y.mean()
        self.w = np.linalg.solve(Zs.T @ Zs + lam * len(y) * np.eye(Zs.shape[1]), Zs.T @ (y - self.b0))
        return self

    def predict(self, Z):
        return self.b0 + ((Z - self.mu) / self.sd) @ self.w


def fit(d, rows, lam=0.05, win=6, clip=1.0):
    Bm, fill, known, px = d["B"][rows], d["fill"][rows], d["known"][rows], d["px"][rows]
    cont = np.where(np.isfinite(fill[:, K - 1]), fill[:, K - 1], px[:, K - 1])
    Y = np.full((len(rows), K), np.nan)
    models = {}
    for k in range(K - 2, -1, -1):
        Y[:, k] = (cont - fill[:, k]) / px[:, k]
        kk = list(range(k, min(K - 1, k + win)))
        m = known[:, kk] & np.isfinite(Y[:, kk])
        y = np.clip(Y[:, kk][m], -clip, clip)
        if len(y) < 50:
            continue
        mdl = Ridge().fit(Bm[:, kk][m], y, lam)
        models[k] = mdl
        pred = np.full(len(rows), np.inf)
        ok = known[:, k]
        pred[ok] = mdl.predict(Bm[ok, k])
        cont = np.where(pred < 0, fill[:, k], cont)
    return models


def apply(d, rows, models):
    Bm, known = d["B"][rows], d["known"][rows]
    tau = np.full(len(rows), K - 1)
    done = np.zeros(len(rows), bool)
    for k in sorted(models):
        ok = known[:, k] & ~done
        if not ok.any():
            continue
        pred = np.full(len(rows), np.inf)
        pred[ok] = models[k].predict(Bm[ok, k])
        ex = pred < 0
        tau[ex] = k
        done |= ex
    return tau


def main():
    d = build()
    meta = d["meta"]
    wk = np.array([B.week_of(m["day"]) for m in meta])
    prow = np.array([m["row"] for m in meta])
    cand = []
    unp = 0
    for w in B.FOLDS:
        tr = prow[(wk < w) & (prow >= 0)]
        te_i = np.where((wk == w) & (prow >= 0))[0]
        models = fit(d, tr)
        tau = apply(d, prow[te_i], models)
        for i, k in zip(te_i, tau):
            m = meta[i]
            f = d["fill"][m["row"], k]
            if not np.isfinite(f):
                unp += 1
                continue
            cand.append({"mint": m["mint"], "day": m["day"], "ret": S.net(m["ent"], f, "amm"), "s": GRID[k]})
    have = {r["mint"] for r in cand}
    for m, w_ in zip(meta, wk):
        if w_ in B.FOLDS and m["row"] < 0:
            cand.append({"mint": m["mint"], "day": m["day"], "ret": m["ref"]})
    ref = [{"mint": m["mint"], "day": m["day"], "ret": m["ref"]} for m in meta]
    print("pool rows", int((prow >= 0).sum()), "unpriced policy sales", unp)
    print(B.line("x-audit's rebuild of lsm_ridge_small_clip1 vs today's agent-timed hybrid", B.paired(cand, ref), 24))
    s = np.array([r["s"] for r in cand if "s" in r])
    print("sale time g+ quantiles 10/25/50/75/90:", np.quantile(s, [0.1, 0.25, 0.5, 0.75, 0.9]))


if __name__ == "__main__":
    for a in sys.argv[1:]:
        if a in ("bot", "exitsim"):
            AGENT_RULE = a
        if a == "fill_first":
            FILL_FIRST = True
    print("agent rule", AGENT_RULE, "| first-swap fill", FILL_FIRST)
    main()
