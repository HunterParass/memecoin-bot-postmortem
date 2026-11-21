"""r2-nevergrad follow-up: the x_ features (the coin's wallets' record on earlier coins, 7 days) from cheaper
registries. The coin's own wallet list at the decision is the same for every cut (the bot fetches the looked-at
coin's trades anyway); only the registry behind the lookup changes.

Cuts (CUTS): which (wallet, coin) rows the registry keeps, and whether a row's sums cover the coin's window to 1 h
after the trigger or only the trades up to the bot's look."""
import os
import sys
from pathlib import Path

os.environ.setdefault("QLAB_HOLDOUT_FROM", "2099-12-31")
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

import qlab  # noqa: E402
import ng_feats as F  # noqa: E402

CACHE = HERE / "cache"
LOOKBACK = 7 * 86400.0
# name: (row filter, sums up to the look only?)
CUTS = {
    "full": (lambda r: np.ones(len(r), bool), False),
    "a_looks": (lambda r: r["looked"].to_numpy(bool), False),
    "a_r85": (lambda r: r["r85"].to_numpy(bool), False),
    "b_r75": (lambda r: r["r75"].fillna(False).to_numpy(bool), False),
    "c_top20": (lambda r: (r["rank"] <= 20).to_numpy(), False),
    "c_looks_top20": (lambda r: (r["looked"] & (r["rank"] <= 20)).to_numpy(), False),
    "d_prelook": (lambda r: (r["looked"] & (r["n_tr_pre"] > 0)).to_numpy(), True),
    "d_prelook_top20": (lambda r: (r["looked"] & (r["n_tr_pre"] > 0) & (r["rank_pre"] <= 20)).to_numpy(), True),
}


class Reg:
    def __init__(self, r, keep, pre):
        r = r[keep]
        self.wh = r["wh"].to_numpy(np.int64)
        self.mc = r["mc"].to_numpy(np.int32)
        self.R = r["R"].to_numpy(float)
        self.grad = r["grad"].to_numpy(np.int8)
        pnl = r["pnl_pre" if pre else "pnl"].to_numpy(np.float32)
        self.lp = np.log(np.clip(np.nan_to_num(pnl, nan=1.0), 0.05, 20.0))
        self.haspnl = ~np.isnan(pnl)
        self.sold = np.nan_to_num(r["sold_pre" if pre else "sold"].to_numpy(np.float32), nan=0.0)
        self.cr = r["is_creator"].to_numpy(bool)
        self.trades = int(r["n_tr_pre" if pre else "n_tr"].sum())
        self.coins = int(r["mc"].nunique())


def setup():
    r = pd.read_parquet(CACHE / "registry2.parquet")
    mu = pd.read_parquet(CACHE / "registry2_mints.parquet")["mint"]
    mcode = {m: i for i, m in enumerate(mu)}
    regs = {k: Reg(r, f(r), pre) for k, (f, pre) in CUTS.items()}
    # what each cut must FETCH: every trade of each coin it keeps (a wallet cut stores less but fetches the same);
    # the pre-look cuts fetch only up to the look
    per_coin = r.groupby("mc").agg(n=("n_tr", "sum"), npre=("n_tr_pre", "sum"), looked=("looked", "first"),
                                   r85=("r85", "first"), r75=("r75", "first"))
    cost = {"full": per_coin["n"].sum(), "a_looks": per_coin.loc[per_coin["looked"], "n"].sum(),
            "a_r85": per_coin.loc[per_coin["r85"], "n"].sum(),
            "b_r75": per_coin.loc[per_coin["r75"].fillna(False).astype(bool), "n"].sum(),
            "c_top20": per_coin["n"].sum(), "c_looks_top20": per_coin.loc[per_coin["looked"], "n"].sum(),
            "d_prelook": per_coin.loc[per_coin["looked"], "npre"].sum(),
            "d_prelook_top20": per_coin.loc[per_coin["looked"], "npre"].sum()}
    meta = pd.DataFrame([{"cut": k, "coins": regs[k].coins, "trades_stored": regs[k].trades,
                          "trades_fetched": int(cost[k])} for k in CUTS])
    meta.to_csv(HERE / "out_cuts_cost.csv", index=False)
    return regs, mcode


def lookup(reg, whs, net, held, buyer, creator_i, mcode_x, cut):
    nw = len(whs)
    lo = np.searchsorted(reg.wh, whs, "left")
    hi = np.searchsorted(reg.wh, whs, "right")
    cnt = hi - lo
    tot = int(cnt.sum())
    idx = np.repeat(np.arange(nw), cnt)
    rows = np.repeat(lo, cnt) + (np.arange(tot) - np.repeat(np.cumsum(cnt) - cnt, cnt))
    R = reg.R[rows]
    ok = (R < cut) & (R >= cut - LOOKBACK) & (reg.mc[rows] != mcode_x)
    rows, idx = rows[ok], idx[ok]
    n = np.bincount(idx, None, nw).astype(float)
    ng = np.bincount(idx, reg.grad[rows].astype(float), nw)
    hp = reg.haspnl[rows]
    npnl = np.bincount(idx, hp.astype(float), nw)
    slp = np.bincount(idx, reg.lp[rows] * hp, nw)
    ssold = np.bincount(idx, reg.sold[rows] * hp, nw)
    ncr = np.bincount(idx, reg.cr[rows].astype(float), nw)
    ncrg = np.bincount(idx, (reg.cr[rows] & (reg.grad[rows] == 1)).astype(float), nw)
    nb = max(int(buyer.sum()), 1)
    hold = net > 0

    def share(mask):
        return float(net[mask].sum() / held) if held > 0 else np.nan

    def wmean(v, mask):
        mask = mask & hold
        return float((v[mask] * net[mask]).sum() / net[mask].sum()) if mask.any() and net[mask].sum() > 0 else np.nan

    dead_rate = 1 - ng / np.maximum(n, 1)
    mlp = slp / np.maximum(npnl, 1)
    msold = ssold / np.maximum(npnl, 1)
    o = {}
    o["x_known_b"] = float((buyer & (n >= 1)).sum() / nb)
    o["x_known_held"] = share(n >= 1)
    o["x_heavy_held"] = share(n >= 10)
    o["x_heavy_b"] = float((buyer & (n >= 10)).sum() / nb)
    o["x_logn_b"] = float(np.log1p(n[buyer]).mean()) if buyer.any() else np.nan
    k3 = n >= 3
    o["x_dead_held"] = wmean(dead_rate, k3)
    o["x_dead_b"] = float(dead_rate[buyer & k3].mean()) if (buyer & k3).any() else np.nan
    p3 = npnl >= 3
    o["x_pnl_held"] = wmean(mlp, p3)
    o["x_pnl_b"] = float(mlp[buyer & p3].mean()) if (buyer & p3).any() else np.nan
    smart = (npnl >= 5) & (mlp > 0.1)
    loser = (npnl >= 5) & (mlp < -0.3)
    o["x_smart_b"] = float((buyer & smart).sum() / nb)
    o["x_smart_held"] = share(smart)
    o["x_smart_n"] = int((buyer & smart).sum())
    o["x_loser_b"] = float((buyer & loser).sum() / nb)
    o["x_loser_held"] = share(loser)
    o["x_dumper_held"] = share(p3 & (msold >= 0.9))
    o["x_holder_held"] = share(p3 & (msold <= 0.3))
    top = np.argsort(net)[::-1][:10]
    top = top[net[top] > 0]
    tk = top[npnl[top] >= 3]
    o["x_top10_known"] = int(len(tk))
    o["x_top10_heavy"] = int((n[top] >= 10).sum())
    if len(tk):
        o["x_top10_sold"] = float(msold[tk].mean())
        o["x_top10_dead"] = float(dead_rate[tk].mean())
        o["x_top10_pnl"] = float(mlp[tk].mean())
        o["x_top10_smart"] = int(smart[tk].sum())
    o["x_top10_new_held"] = share(np.isin(np.arange(nw), top[n[top] == 0]))
    o["x_sold_held"] = wmean(msold, p3)
    o["x_new_held"] = share(n == 0)
    o["x_serialcr_held"] = share(ncr >= 1)
    o["x_serialcr_n"] = int((buyer & (ncr >= 1)).sum())
    o["x_cr_n"] = float(ncr[creator_i])
    o["x_cr_grad"] = float(ncrg[creator_i] / ncr[creator_i]) if ncr[creator_i] > 0 else np.nan
    o["x_cr_seen"] = float(n[creator_i])
    o["x_cr_pnl"] = float(mlp[creator_i]) if npnl[creator_i] >= 2 else np.nan
    bm = buyer[idx]
    if bm.any():
        mcs = reg.mc[rows][bm]
        u, c = np.unique(mcs, return_counts=True)
        j = int(np.argmax(c))
        o["x_overlap_max"] = float(c[j] / nb)
        o["x_overlap_n"] = int(c[j])
        gr = reg.grad[rows][bm]
        dead_c = np.unique(mcs[gr == 0], return_counts=True)[1]
        o["x_overlap_dead"] = float(dead_c.max() / nb) if len(dead_c) else 0.0
        topc = np.argsort(c)[-5:]
        gof = dict(zip(mcs.tolist(), gr.tolist()))
        o["x_overlap_top5_dead"] = float(np.mean([1 - gof[int(u[t])] for t in topc]))
    else:
        o["x_overlap_max"], o["x_overlap_n"], o["x_overlap_dead"] = 0.0, 0, 0.0
    return o


def build(days, tag):
    regs, mcode = setup()
    p = F.population()
    c = qlab.con(threads=1, memory_gb=1.5)
    rows = {k: [] for k in CUTS}
    for d in days:
        pd_ = p[p["day"] == d]
        wal = qlab.wallets(d, list(pd_["mint"].unique()), c=c)
        wby = {m: g for m, g in wal.groupby("mint", sort=False)}
        for r in pd_.itertuples():
            cut = float(r.D) - 1
            w = wby.get(r.mint)
            if w is not None:
                w = w[w["ts"] <= cut]
            if w is None or not len(w):
                for k in CUTS:
                    rows[k].append({"mint": r.mint, "day": d})
                continue
            code, uniq = pd.factorize(w["wallet"], sort=False)
            nw = len(uniq)
            isb = w["is_buy"].to_numpy(bool)
            tok = w["tok"].to_numpy(float)
            tb = np.bincount(code, tok * isb, nw)
            net = np.clip(tb - np.bincount(code, tok * ~isb, nw), 0, None)
            held = net.sum()
            buyer = tb > 0
            whs = pd.util.hash_array(np.asarray(uniq, dtype=object)).view(np.int64)
            for k, reg in regs.items():
                o = {"mint": r.mint, "day": d}
                if held > 0:
                    o.update(lookup(reg, whs, net, held, buyer, int(code[0]), mcode.get(r.mint, -1), cut))
                rows[k].append(o)
        print(d, flush=True)
    for k in CUTS:
        pd.DataFrame(rows[k]).to_parquet(CACHE / f"x2_{k}_{tag}.parquet", index=False)


if __name__ == "__main__":
    p = F.population()
    ds = sorted(p["day"].unique())
    tag = sys.argv[1]
    build(ds[int(tag)::2], tag)
