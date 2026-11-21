"""r2-nevergrad: features at the bot's decision for every coin the bot's look said "bought" (the rule's eligible
buys, the night buys, and the looks the shadow book had no room for: more labels for "will it graduate").

Every feature reads trades with ts <= D - 1 s only (D = qlab's decision_ts; the look's own time where the book
didn't trade). Cross-coin facts come from the registry (ng_registry.py) with R < D - 1 s: the other coin's outcome
was already public. Never g, t85, ret or anything after D.

t_* the tape (qlab.curve), w_* the coin's own wallets (qlab.wallets, which end 1 h after the trigger: w_stale marks
later decisions), x_* the wallets' record on earlier coins of the last 7 days.
"""
import os
import sys
from pathlib import Path

os.environ.setdefault("QLAB_HOLDOUT_FROM", "2099-12-31")
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

import qlab  # noqa: E402

CACHE = HERE / "cache"
G = qlab.G
LAG = 1.0
LOOKBACK = 7 * 86400.0


def population():
    df = qlab.coins("all")
    p = df[(df["look"] == "bought") | df["eligible"]].copy()
    p["D"] = p["decision_ts"].where(p["entry_ts"].notna(), p["look_ts"]).fillna(p["look_ts"])
    g_ok = p["g"].notna() & (p["g"] - p["D"] <= 7500)
    p["dead"] = np.where(p["eligible"], ~(p["grad"].astype("boolean").fillna(False).astype(bool)), ~g_ok).astype(int)
    return p.reset_index(drop=True)


def tape_feats(ts, px, sol, isb, cut, created, t60):
    m = ts <= cut
    ts, px, sol, isb = ts[m], px[m], sol[m], isb[m]
    o = {"t_n": len(ts)}
    if not len(ts):
        return o
    p = px[-1]
    o["t_pxf"] = p / G
    o["t_age"] = cut - created
    o["t_pre"] = t60 - created
    o["t_since60"] = cut - t60
    for s in (30, 60, 120, 300):
        w = ts > cut - s
        b = w & isb
        sl = w & ~isb
        o[f"t_n_{s}"] = int(w.sum())
        o[f"t_nsell_{s}"] = int(sl.sum())
        o[f"t_sellsol_{s}"] = float(sol[sl].sum())
        o[f"t_buysol_{s}"] = float(sol[b].sum())
        o[f"t_net_{s}"] = o[f"t_buysol_{s}"] - o[f"t_sellsol_{s}"]
        o[f"t_bshare_{s}"] = float(b.sum() / w.sum()) if w.any() else np.nan
        i = np.searchsorted(ts, cut - s, side="right") - 1
        o[f"t_ret_{s}"] = float(p / px[i] - 1) if i >= 0 else np.nan
        o[f"t_maxsell_{s}"] = float(sol[sl].max()) if sl.any() else 0.0
    for s in (5, 10):
        o[f"t_nsell_{s}"] = int(((ts > cut - s) & ~isb).sum())
    si = np.flatnonzero(~isb)
    o["t_since_sell"] = float(cut - ts[si[-1]]) if len(si) else 9999.0
    bi = np.flatnonzero(isb)
    o["t_since_buy"] = float(cut - ts[bi[-1]]) if len(bi) else 9999.0
    o["t_since_trade"] = float(cut - ts[-1])
    i = np.searchsorted(ts, cut - 10, side="right") - 1
    o["t_ret_10"] = float(p / px[i] - 1) if i >= 0 else np.nan
    for s in (20, 60):
        w = ts > cut - s
        o[f"t_dd_{s}"] = float(1 - p / px[w].max()) if w.any() else 0.0
    o["t_need_sol"] = float(115.0 * (1 - np.sqrt(min(p / G, 1.0))))
    o["t_under_high"] = float(1 - p / px.max())
    o["t_sell_accel"] = o["t_sellsol_60"] / (o["t_sellsol_300"] / 5 + 0.05)
    o["t_n_accel"] = o["t_n_60"] / (o["t_n_300"] / 5 + 1)
    # the climb: from the first visible 60% to the first visible 85%
    i60 = np.flatnonzero(px >= 0.60 * G)
    i85 = np.flatnonzero(px >= 0.85 * G)
    if len(i85) and len(i60):
        a, b_ = i60[0], i85[0]
        o["t_climb_s"] = float(ts[b_] - ts[a])
        o["t_wait_s"] = float(cut - ts[b_])
        cl = slice(a, b_ + 1)
        cs, cb = sol[cl], isb[cl]
        o["t_climb_n"] = int(b_ - a + 1)
        o["t_climb_sellshare"] = float(cs[~cb].sum() / max(cs.sum(), 1e-9))
        o["t_climb_topbuy"] = float(cs[cb].max() / max(cs[cb].sum(), 1e-9)) if cb.any() else np.nan
        o["t_climb_avgbuy"] = float(cs[cb].mean()) if cb.any() else np.nan
        cp = px[cl]
        o["t_climb_eff"] = float((cp[-1] - cp[0]) / max(np.abs(np.diff(cp)).sum(), 1e-18)) if len(cp) > 1 else 1.0
        af = px[b_:]
        o["t_min_since85"] = float(af.min() / (0.85 * G))
        under = af < 0.85 * G
        o["t_falls85"] = int(np.sum(under[1:] & ~under[:-1]))
        o["t_post85_n"] = int(len(af))
        o["t_post85_sellshare"] = float(sol[b_:][~isb[b_:]].sum() / max(sol[b_:].sum(), 1e-9))
    # the last 10 trades
    k = min(10, len(ts))
    o["t_last10_s"] = float(cut - ts[-k])
    o["t_last10_bshare"] = float(isb[-k:].mean())
    return o


class Registry:
    def __init__(self):
        r = pd.read_parquet(CACHE / "registry.parquet")
        self.wh = r["wh"].to_numpy(np.int64)
        self.mc = r["mc"].to_numpy(np.int32)
        self.R = r["R"].to_numpy(float)
        self.grad = r["grad"].to_numpy(np.int8)
        self.lp = np.log(np.clip(np.nan_to_num(r["pnl"].to_numpy(np.float32), nan=1.0), 0.05, 20.0))
        self.haspnl = ~np.isnan(r["pnl"].to_numpy(np.float32))
        self.sold = np.nan_to_num(r["sold_frac"].to_numpy(np.float32), nan=0.0)
        self.cr = r["is_creator"].to_numpy(bool)
        mu = pd.read_parquet(CACHE / "registry_mints.parquet")["mint"]
        self.mcode = {m: i for i, m in enumerate(mu)}
        self.nm = len(mu)

    def lookup(self, uniq, net, held, buyer, creator_i, mint, cut):
        nw = len(uniq)
        whs = pd.util.hash_array(np.asarray(uniq, dtype=object)).view(np.int64)
        lo = np.searchsorted(self.wh, whs, "left")
        hi = np.searchsorted(self.wh, whs, "right")
        cnt = hi - lo
        tot = int(cnt.sum())
        idx = np.repeat(np.arange(nw), cnt)
        rows = np.repeat(lo, cnt) + (np.arange(tot) - np.repeat(np.cumsum(cnt) - cnt, cnt))
        R = self.R[rows]
        ok = (R < cut) & (R >= cut - LOOKBACK) & (self.mc[rows] != self.mcode.get(mint, -1))
        rows, idx = rows[ok], idx[ok]
        n = np.bincount(idx, None, nw).astype(float)
        ng = np.bincount(idx, self.grad[rows].astype(float), nw)
        hp = self.haspnl[rows]
        npnl = np.bincount(idx, hp.astype(float), nw)
        slp = np.bincount(idx, self.lp[rows] * hp, nw)
        ssold = np.bincount(idx, self.sold[rows] * hp, nw)
        ncr = np.bincount(idx, self.cr[rows].astype(float), nw)
        ncrg = np.bincount(idx, (self.cr[rows] & (self.grad[rows] == 1)).astype(float), nw)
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
        # the ten biggest bags' owners: what they did on earlier coins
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
        # a recurring cohort: the earlier coin most of this coin's buyers were in together
        bm = buyer[idx]
        if bm.any():
            mcs = self.mc[rows][bm]
            u, c = np.unique(mcs, return_counts=True)
            j = int(np.argmax(c))
            o["x_overlap_max"] = float(c[j] / nb)
            o["x_overlap_n"] = int(c[j])
            gr = self.grad[rows][bm]
            dead_c = np.unique(mcs[gr == 0], return_counts=True)[1]
            o["x_overlap_dead"] = float(dead_c.max() / nb) if len(dead_c) else 0.0
            top = np.argsort(c)[-5:]
            gof = {int(a): int(b) for a, b in zip(mcs, gr)}
            o["x_overlap_top5_dead"] = float(np.mean([1 - gof[int(u[t])] for t in top]))
        else:
            o["x_overlap_max"] = 0.0
            o["x_overlap_n"] = 0
            o["x_overlap_dead"] = 0.0
        return o


def wallet_feats(w, cut, reg, mint):
    w = w[w["ts"] <= cut]
    o = {"w_n": len(w)}
    if not len(w):
        return o
    code, uniq = pd.factorize(w["wallet"], sort=False)
    nw = len(uniq)
    isb = w["is_buy"].to_numpy(bool)
    tok = w["tok"].to_numpy(float)
    sol = w["sol"].to_numpy(float)
    ts = w["ts"].to_numpy(float)
    slot = w["slot"].to_numpy(np.int64)
    px = float(w["px"].to_numpy(float)[-1])
    tb = np.bincount(code, tok * isb, nw)
    tsl = np.bincount(code, tok * ~isb, nw)
    sb = np.bincount(code, sol * isb, nw)
    nbuy = np.bincount(code, isb.astype(float), nw)
    nsel = np.bincount(code, (~isb).astype(float), nw)
    net = np.clip(tb - tsl, 0, None)
    held = net.sum()
    buyer = nbuy > 0
    if held <= 0:
        return o

    def share(mask):
        return float(net[mask].sum() / held)

    srt = np.sort(net)[::-1]
    o["w_wallets"] = nw
    o["w_buyers"] = int(buyer.sum())
    o["w_holders"] = int((net > 1e-6 * held).sum())
    o["w_top1"] = float(srt[0] / held)
    o["w_top5"] = float(srt[:5].sum() / held)
    o["w_top10"] = float(srt[:10].sum() / held)
    o["w_hhi"] = float(((net / held) ** 2).sum())
    o["w_top1_sol"] = float(srt[0] * px)
    o["w_churn"] = float(tsl.sum() / max(tb.sum(), 1e-9))
    o["w_out_share"] = float((buyer & (tsl >= 0.9 * tb)).sum() / max(buyer.sum(), 1))
    o["w_trades_per_wallet"] = len(w) / nw
    # the creator: the first trade's wallet
    cr = int(code[0])
    o["w_cr_held"] = share(np.arange(nw) == cr)
    o["w_cr_sold"] = float(min(1.0, tsl[cr] / tb[cr])) if tb[cr] > 0 else np.nan
    o["w_cr_buy_sol"] = float(sb[cr])
    o["w_cr_bag_sol"] = float(net[cr] * px)
    slot0 = slot[0]
    launch = np.zeros(nw, bool)
    launch[np.unique(code[(slot == slot0) & isb])] = True
    o["w_launch_n"] = int(launch.sum())
    o["w_launch_held"] = share(launch)
    o["w_launch_bought"] = float(tb[launch].sum() / 1e9)
    early = np.zeros(nw, bool)
    early[np.unique(code[(slot <= slot0 + 10) & isb])] = True
    o["w_snipe_n"] = int(early.sum())
    o["w_snipe_held"] = share(early)
    o["w_snipe_sold"] = float(tsl[early].sum() / tb[early].sum()) if tb[early].sum() > 0 else np.nan
    # the first minute's buyers (insiders and bundles tend to be here)
    m1 = np.zeros(nw, bool)
    m1[np.unique(code[(ts <= ts[0] + 60) & isb])] = True
    o["w_min1_held"] = share(m1)
    o["w_min1_bag_sol"] = float(net[m1].sum() * px)
    # the bags' paper gain: the price now over each holder's average cost
    cost = sb / np.maximum(tb, 1e-9)
    gain = np.where(tb > 0, px / np.maximum(cost, 1e-18), np.nan)
    hold = net > 0
    lg = np.log(np.clip(gain, 0.2, 50))
    o["w_gain_held"] = float(np.nansum(lg[hold] * net[hold]) / held)
    o["w_gain2_held"] = share(hold & (gain >= 2))
    o["w_gain5_held"] = share(hold & (gain >= 5))
    o["w_flat_held"] = share(hold & (gain <= 1.1))
    o["w_unreal_sol"] = float(np.nansum(net[hold] * (px - cost[hold])))
    o["w_bag2_sol"] = float(net[hold & (gain >= 2)].sum() * px)
    need = 115.0 * (1 - np.sqrt(min(px / G, 1.0)))
    o["w_top10_bag_sol"] = float(srt[:10].sum() * px)
    o["w_top10_over_need"] = float(srt[:10].sum() * px / (need + 1.0))
    # the big early buyers: still in or already out
    topb = np.argsort(tb)[::-1][:10]
    o["w_top10b_kept"] = float(net[topb].sum() / max(tb[topb].sum(), 1e-9))
    o["w_top10b_out"] = int((tsl[topb] >= 0.9 * tb[topb]).sum())
    o["w_top10b_bought"] = float(tb[topb].sum() / max(tb.sum(), 1e-9))
    # the last 120 s: who sells, who buys
    for s in (120,):
        r = ts > cut - s
        pre_net = np.clip(np.bincount(code[~r], (tok * np.where(isb, 1, -1))[~r], nw), 0, None)
        big = np.zeros(nw, bool)
        big[np.argsort(pre_net)[::-1][:10]] = True
        big &= pre_net > 0
        rs = r & ~isb
        rb = r & isb
        o[f"w_bigsell_{s}"] = float(sol[rs & big[code]].sum())
        o[f"w_bigsell_tokshare_{s}"] = float(tok[rs & big[code]].sum() / max(pre_net[big].sum(), 1e-9))
        o[f"w_sellers_{s}"] = int(len(np.unique(code[rs])))
        o[f"w_buyers_{s}"] = int(len(np.unique(code[rb])))
        first_i = np.full(nw, len(ts), np.int64)
        u, fi = np.unique(code, return_index=True)
        first_i[u] = fi
        newm = ts[np.minimum(first_i, len(ts) - 1)] > cut - s
        o[f"w_new_buyers_{s}"] = int((newm & buyer).sum())
        bs_r = sol[rb].sum()
        o[f"w_new_buysol_share_{s}"] = float(sol[rb & newm[code]].sum() / bs_r) if bs_r > 0 else np.nan
        if rb.any():
            per = np.bincount(code[rb], sol[rb], nw)
            o[f"w_topbuyer_share_{s}"] = float(per.max() / bs_r)
        # sellers' loss: sells in the window by wallets selling under their cost (capitulation) vs in profit
        if rs.any():
            sp = sol[rs] / np.maximum(tok[rs], 1e-9)
            o[f"w_sell_loss_share_{s}"] = float(sol[rs][sp < cost[code[rs]]].sum() / sol[rs].sum())
    # wash: wallets going both ways again and again
    churner = (nbuy >= 2) & (nsel >= 2)
    o["w_churner_trades"] = float((nbuy[churner] + nsel[churner]).sum() / len(w))
    o["w_churner_n"] = int(churner.sum())
    o["w_top_trader_share"] = float((nbuy + nsel).max() / len(w))
    # same-slot bundles (3+ wallets buying in one slot)
    bi = np.flatnonzero(isb)
    pairs = np.unique(np.stack([slot[bi], code[bi]]), axis=1)
    sl, cnt = np.unique(pairs[0], return_counts=True)
    bsl = sl[cnt >= 3]
    bund = np.zeros(nw, bool)
    bund[np.unique(pairs[1][np.isin(pairs[0], bsl)])] = True
    o["w_bundle_slots"] = int(len(bsl))
    o["w_bundle_held"] = share(bund)
    # small bags: how much is in many little hands
    bag_sol = net * px
    o["w_small_held"] = share(hold & (bag_sol < 0.5))
    o["w_whale_n"] = int((bag_sol >= 3).sum())
    o["w_whale_held"] = share(bag_sol >= 3)
    if reg is not None:
        o.update(reg.lookup(uniq, net, held, buyer, cr, mint, cut))
    return o


def build(days=None):
    p = population()
    reg = Registry()
    c = qlab.con(threads=2, memory_gb=2.0)
    out = []
    for d in (days or sorted(p["day"].unique())):
        f = CACHE / f"feats2_{d}.parquet"
        if f.exists():
            out.append(pd.read_parquet(f))
            continue
        pd_ = p[p["day"] == d]
        mints = list(pd_["mint"].unique())
        wal = qlab.wallets(d, mints, c=c)
        cur = qlab.curve(d, mints, c=c)
        wby = {m: g for m, g in wal.groupby("mint", sort=False)}
        cby = {m: g for m, g in cur.groupby("mint", sort=False)}
        rows = []
        for r in pd_.itertuples():
            cut = float(r.D) - LAG
            o = {"mint": r.mint, "day": d}
            t = cby.get(r.mint)
            if t is not None:
                o.update(tape_feats(t["ts"].to_numpy(float), t["px"].to_numpy(float), t["sol"].to_numpy(float),
                                    t["is_buy"].to_numpy(bool), cut, float(r.created), float(r.t60)))
            w = wby.get(r.mint)
            if w is not None:
                o.update(wallet_feats(w, cut, reg, r.mint))
            o["w_stale"] = max(0.0, cut - (float(r.t60) + 3600))
            rows.append(o)
        df = pd.DataFrame(rows)
        df.to_parquet(f, index=False)
        out.append(df)
        print(d, len(df), flush=True)
    return pd.concat(out, ignore_index=True)


if __name__ == "__main__":
    f = build()
    p = population()
    keep = ["mint", "day", "D", "dead", "eligible", "bought", "ret", "ret_look", "t60", "g", "created", "look_ts",
            "entry_ts", "standard", "grad"]
    a = p[keep].merge(f, on=["mint", "day"], how="left")
    a.to_parquet(CACHE / "feats_all.parquet", index=False)
    print(a.shape)
