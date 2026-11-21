"""farm-free: the farmer-held share at every decision row, from each registry, and (e)'s x_ features at the same
density. One table per seed (the live bot's looks: a random 40% of this data's) plus `full` (every look, for the
reproduction checks).

Registries (a farmer = a wallet with a fact in the 7 days before the decision, never the judged coin's own):
- F0  the full registry (r2-nevergrad's ng_farm facts): every graduated trigger coin's pool sellers in g..g+330 s,
      the agent left out, public at g + 330. The reference; not sampled.
- Fa  the decision-path recorder v4 (free): the sampled looks' coins that graduated within the 2 h stop, their pool
      sellers in the two windows it reads (g+28..g+44, g+292..g+322), the agent left out; public when the record is
      read, the look + 2.2 h (boost.dpath_due), never before g + 322.
- Fa' the same coins read over the whole g..g+330 window (not free: what a full read of the bot's own graduates
      would add); public at g + 330.
- Fb  the crowd read's store (free): the late buyers at each sampled look (store.late_buyers); a farmer is a late
      buyer of 3+ other coins before the decision (store.late_buyer_counts' definition: no 7-day window).
- Fc  SD300's lists (free): a wallet still holding (bought more than it sold) in a sampled look's last 300 trades of
      a coin that then graduated; public at g + 330.

Holdings: f0_all is r2-nevergrad's f_farm_held (every holder's net tokens since the coin's creation); every other
feature is over the top 19 holders (getTokenLargestAccounts' read at the look, which the bot already makes).

python ff_feats.py SEED|full"""

from __future__ import annotations

import pickle
import sys

import ff_build as B
import ff_common as C
import numpy as np
import pandas as pd

qlab = C.qlab
NOGRAD_S = 4 * 3600.0
DROP = ("x_cr_n", "x_cr_grad", "x_cr_seen", "x_cr_pnl", "x_serialcr_held", "x_serialcr_n")


def registries(lk: pd.DataFrame, keep: np.ndarray, mcode: dict):
    import fix_reg as FR  # r2-audit's registry class (read only)

    slk = lk[keep]
    pf = pd.read_parquet(C.CACHE / "poolfacts.parquet")
    l3 = pd.read_parquet(C.CACHE / "list300.parquet")
    cr = pd.read_parquet(C.CACHE / "crowd.parquet")
    regs, meta = {}, {}
    # the bot's own graduates: the first sampled look of each coin whose graduation came within the 2 h stop
    gl = slk[slk["g"].notna() & (slk["g"] <= slk["look_ts"] + C.STOP_REACH)].sort_values("look_ts")
    gl = gl.drop_duplicates("mint")[["mint", "look_ts", "g"]]
    own = pf.merge(gl, on="mint", how="inner")
    own = own[~own["agent"]]
    fa = own[own["sell_win"] > 0]
    regs["fa"] = C.Facts(fa["wh"], fa["mint"].map(mcode), np.maximum(fa["g"] + C.V4_WINDOWS[1][1],
                                                                       fa["look_ts"] + C.V4_DELAY))
    fap = own[own["sell_sol"] > 0]
    regs["fap"] = C.Facts(fap["wh"], fap["mint"].map(mcode), fap["g"] + C.WIN)
    meta.update(own_graduates=len(gl), fa_facts=len(fa), fap_facts=len(fap))
    # SD300's lists: still holding at the look, the coin graduated
    sk = slk[["mint", "day", "look_ts", "t60", "g"]]
    l3s = l3.merge(sk, on=["mint", "day"], how="inner")
    fc = l3s[(l3s["buy_tok"] > l3s["sell_tok"]) & (l3s["buy_tok"] > 0) & l3s["g"].notna()]
    fc = fc.sort_values("g").drop_duplicates(["wh", "mint"])
    regs["fc"] = C.Facts(fc["wh"], fc["mint"].map(mcode), fc["g"] + C.WIN)
    # the crowd store: one row a (mint, wallet), its first look's time (INSERT OR IGNORE)
    crs = cr.merge(sk[["mint", "day", "look_ts"]], on=["mint", "day"], how="inner").sort_values("look_ts")
    crs = crs.drop_duplicates(["mint", "wh"])
    regs["fb"] = C.Facts(crs["wh"], crs["mint"].map(mcode), crs["look_ts"] + 15.0)
    meta.update(fc_facts=len(fc), fb_rows=len(crs))
    # (e)'s registry (r2-audit's fix_tape.py, both fixes) from the sampled looks' lists
    r = l3s.sort_values("day", kind="stable").drop_duplicates(["wh", "mint"])
    grad = r["g"].notna()
    left = (r["buy_tok"] - r["sell_tok"]).clip(lower=0)
    val = r["sell_sol"] + np.where(grad, left * qlab.G, 0.0)
    reg_df = pd.DataFrame({
        "wh": r["wh"].to_numpy(np.int64), "mint": r["mint"].to_numpy(),
        "R": np.where(grad, r["g"], r["t60"] + NOGRAD_S), "grad": grad.astype(np.int8).to_numpy(),
        "pnl": np.where(r["buy_sol"] > 0, val / r["buy_sol"].clip(lower=1e-9), np.nan).astype(np.float32),
        "sold": np.where(r["buy_tok"] > 0, (r["sell_tok"] / r["buy_tok"].clip(lower=1e-9)).clip(upper=1),
                         np.nan).astype(np.float32), "is_creator": False}).sort_values("wh", kind="stable")
    regs["e"] = FR.Reg(reg_df.reset_index(drop=True), mcode)
    meta.update(e_rows=len(reg_df), e_coins=int(reg_df["mint"].nunique()), looks=int(keep.sum()),
                looks_a_day=round(keep.sum() / lk["day"].nunique(), 1))
    return regs, meta, own, l3s, crs


def fact_agreement(own: pd.DataFrame, l3s: pd.DataFrame, crs: pd.DataFrame) -> dict:
    """On the sampled looks' own graduates: how much of each coin's full-window selling (the full registry's facts
    on that coin) each free source catches, and how much of what it flags is a full-window seller."""
    f0 = own[own["sell_sol"] > 0]
    out = {"coins": int(own["mint"].nunique()), "f0_sellers_a_coin": float(f0.groupby("mint").size().median())}
    fa = f0["sell_win"] > 0
    out["fa_recall_wallets"] = float(fa.mean())
    out["fa_recall_sol"] = float(f0.loc[fa, "sell_sol"].sum() / f0["sell_sol"].sum())
    key0 = set(zip(f0["mint"], f0["wh"]))
    for name, df in (("fc", l3s[(l3s["buy_tok"] > l3s["sell_tok"]) & l3s["g"].notna()]), ("fb", crs)):
        df = df[df["mint"].isin(set(own["mint"]))]
        k = set(zip(df["mint"], df["wh"]))
        both = len(k & key0)
        out[f"{name}_precision"] = both / max(len(k), 1)
        out[f"{name}_recall_wallets"] = both / max(len(key0), 1)
    return out


def main():
    tag = sys.argv[1]
    lk = B.looks()
    rows = C.base_rows()
    f0 = pd.read_parquet(C.NG_CACHE / "farm.parquet")
    mints = pd.unique(pd.concat([lk["mint"], rows["mint"], f0["mint"]], ignore_index=True))
    mcode = {m: i for i, m in enumerate(mints)}
    F0 = C.Facts(f0["wh"], f0["mint"].map(mcode), f0["known"])
    del f0
    keep = np.ones(len(lk), bool) if tag == "full" else C.sample_looks(lk, int(tag))
    regs, meta, own, l3s, crs = registries(lk, keep, mcode)
    meta.update(fact_agreement(own, l3s, crs))
    print(tag, meta, flush=True)
    import ng_x2 as X  # r2-nevergrad's x_ lookup (read only)

    hold = pickle.loads((C.CACHE / "hold.pkl").read_bytes())
    out = []
    for i, r in rows.iterrows():
        o = {"mint": r["mint"], "day": r["day"]}
        h = hold[i]
        cut, mx = float(r["D"]) - 1, mcode.get(r["mint"], -1)
        if h["all"] is not None and h["all"][1].sum() > 0:
            whs, net, _ = h["all"]
            o["f0_all"] = C.share(net, F0.count(whs, cut, mx) >= 1)
            top = np.argsort(-net, kind="stable")[:C.TOP_N]
            w19, n19 = whs[top], net[top]
            o["top19_of_held"] = float(n19.sum() / net.sum())
            flags = {"f0": F0.count(w19, cut, mx) >= 1}
            for k in ("fa", "fap", "fc"):
                flags[k] = regs[k].count(w19, cut, mx) >= 1
            flags["fb"] = regs["fb"].count(w19, cut, mx, lookback=None) >= C.CROWD_MIN
            s = n19.sum()
            for k, v in flags.items():
                o[f"{k}_19"] = float(n19[v].sum() / s) if s > 0 else np.nan
                if k != "f0":   # the farmer set at this decision against the full registry's, token-weighted
                    o[f"agree_{k}_both"] = float(n19[v & flags["f0"]].sum() / s) if s > 0 else np.nan
        if h["l300"] is not None and h["l300"][1].sum() > 0:
            whs, net, tb = h["l300"]
            x = X.lookup(regs["e"], whs, net, net.sum(), tb > 0, 0, mx, cut)
            for k in DROP:
                x.pop(k, None)
            o.update(x)
        out.append(o)
    df = pd.DataFrame(out)
    df.to_parquet(C.CACHE / f"feats_{tag}.parquet", index=False)
    pd.Series(meta).to_json(C.CACHE / f"meta_{tag}.json")
    print("written", len(df), flush=True)


if __name__ == "__main__":
    main()
