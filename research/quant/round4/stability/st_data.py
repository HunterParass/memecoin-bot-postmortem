"""Round 4, stability: the data, once (PLAN.md, "Data and blinding", "Definitions").

  python st_data.py outcomes   # the mirror and the rule's outcomes + look prices on the 58 days (~5 min)
  python st_data.py features   # the population, labels, A / (e) / farmer features, frozen scores (~20 min, ~5 GB)

Outputs in cache/: pop.parquet (every decision: the eligible buys and the other looks that said "bought", with
their outcome, labels, features and frozen scores). The features are the registered scorer's own
(round3/fresh-data/score_fresh.py: the fixed registries, ng_feats.wallet_feats, ng_x2.lookup, farmers on block
times), computed on all 58 days with the registries over all 58 days, as the fresh run did.
"""
from __future__ import annotations

import json
import sys
import time

import st_common as S


def outcomes():
    S.mirror()
    q = S.lab()
    ds = S.check_days(q.days("all"))
    print(f"{len(ds)} days: {ds[0]} .. {ds[-1]}")
    if not (S.DATA / "outcomes_holdout.parquet").exists():
        t = time.time()
        print(q.build_outcomes(which="all"), flush=True)
        print("look prices:", q.build_look_prices("all"), round(time.time() - t), "s", flush=True)
    df = q.coins("all")
    el = df[df["eligible"]]
    for per, g in el.groupby(el["day"].map(S.period)):
        print(per, len(g), "eligible buys, mean", round(g["ret"].mean(), 2), "ret_look", round(g["ret_look"].mean(), 2))


def features():
    import numpy as np
    import pandas as pd

    q = S.lab()
    sf = S.score_fresh()
    ds = S.check_days(q.days("all"))
    c = q.con(threads=2, memory_gb=2.5)
    t0 = time.time()
    looks, reg_looks = sf.day_file_looks(q, ds)
    df, moved = sf.decisions(q, ds, looks)
    pop = df[(df["look"] == "bought") | df["eligible"].astype(bool)].copy()
    pop = pop[pop["D"].notna()].reset_index(drop=True)
    pop["eligible"] = pop["eligible"].astype(bool)
    g_ok = pop["g"].notna() & (pop["g"] - pop["D"] <= 7500)
    grad = pop["grad"].astype("boolean").fillna(False).astype(bool)
    pop["dead"] = np.where(pop["eligible"], ~grad, ~g_ok).astype(int)
    print(f"population {len(pop)} ({int(pop['eligible'].sum())} eligible); D moved by the day-keyed look on "
          f"{moved} eligible buys", flush=True)
    # labels (the future, for training and the sudden-death label only): ng_labels.py's way
    rows = []
    for d, grp in pop.groupby("day"):
        cur = q.curve(d, list(grp["mint"].unique()), c=c)
        by = {m: g for m, g in cur.groupby("mint", sort=False)}
        for r in grp.itertuples():
            o = {"mint": r.mint, "day": d}
            t = by.get(r.mint)
            if t is not None:
                ts, px = t["ts"].to_numpy(float), t["px"].to_numpy(float)
                p0 = q.price_at(ts, px, r.D - 1)
                if p0:
                    for s in (60, 120, 300, 900):
                        o[f"px_{s}"] = q.price_at(ts, px, r.D - 1 + s) / p0
                    w = (ts > r.D - 1) & (ts <= r.D - 1 + 300)
                    o["pxmin_300"] = float(px[w].min() / p0) if w.any() else 1.0
            rows.append(o)
    lab = pd.DataFrame(rows)
    pop = pop.merge(lab, on=["mint", "day"], how="left")
    pop["fast"] = ((pop["dead"] == 1) & (pop["px_300"] < 0.5)).astype(int)
    pop["slow"] = ((pop["dead"] == 1) & ~(pop["px_300"] < 0.5)).astype(int)
    print(f"labels done ({time.time() - t0:.0f} s)", flush=True)
    co = sf.triggers(q, ds, c)
    regA, mcA = sf.registry_full(q, ds, co, c)
    regE, mcE = sf.registry_tape(q, ds, reg_looks, co, c)
    fa = sf.farm_facts(q, co, sf._day_ts(ds[0]) - sf.LOOKBACK_S - sf.FARM_WIN_S - 86400, sf._day_ts(ds[-1]) + 86400, c)
    print(f"registries done ({time.time() - t0:.0f} s)", flush=True)
    feats = sf.features(q, pop, regA, mcA, regE, mcE, fa, c, log=lambda *a: None)
    del regA, regE, fa
    print(f"features done ({time.time() - t0:.0f} s)", flush=True)
    key = list(zip(pop["mint"], pop["day"]))
    cand = json.loads((S.ROOT / sf.CANDIDATE).read_text())
    model = json.loads((S.ROOT / sf.SD300_MODEL).read_text())
    fx = pd.DataFrame([{**{f"A:{a}": b for a, b in feats[k]["A"].items()},
                        **{f"e:{a}": b for a, b in feats[k]["e"].items()},
                        "f_farm_held": feats[k]["f_farm_held"]} for k in key])
    pop = pd.concat([pop.reset_index(drop=True), fx], axis=1)
    pop["A_score"] = sf.linear_scores(cand, [feats[k]["A"] for k in key])
    pop["A_skip"] = pop["A_score"] > cand["threshold"]
    pop["B_skip"] = pop["A_skip"] | (pop["f_farm_held"] > cand["combined_rule_B"]["farm_threshold"])
    pop["e_score"] = sf.linear_scores(model, [feats[k]["e"] for k in key])
    el = pop[pop["eligible"]]
    cuts = sf.rolling_cuts(el["D"].astype(float).tolist(), el["e_score"].tolist())
    pop["e_cut"], pop["e_cut_n"] = np.nan, 0
    pop.loc[el.index, "e_cut"] = [x[0] if x[0] is not None else np.nan for x in cuts]
    pop.loc[el.index, "e_cut_n"] = [x[1] for x in cuts]
    pop["e_skip"] = pop["e_cut"].notna() & (pop["e_score"] > pop["e_cut"])
    pop["period"] = pop["day"].map(S.period)
    pop["week"] = pop["day"].map(S.week_of)
    keep = [x for x in pop.columns if x not in ("look",)]
    pop[keep].to_parquet(S.CACHE / "pop.parquet", index=False)
    print(f"written cache/pop.parquet: {len(pop)} rows ({time.time() - t0:.0f} s)")
    check(pop)


def check(pop=None):
    """The frozen scores against the registered fresh run's own output (every fresh buy)."""
    import numpy as np
    import pandas as pd

    if pop is None:
        pop = pd.read_parquet(S.CACHE / "pop.parquet")
    j = json.loads((S.QUANT / "round3/fresh-data/score_fresh_2026-10-07_2026-10-16.json").read_text())
    b = pd.DataFrame(j["buys"])
    m = b.merge(pop[pop["eligible"]], on=["mint", "day"], suffixes=("_j", ""), how="left")
    print(f"fresh JSON buys {len(b)}, matched {int(m['A_score'].notna().sum())}")
    for col in ("A_score", "e_score", "e_cut", "f_farm_held", "ret", "ret_look", "D"):
        d = (m[col + "_j"].astype(float) - m[col].astype(float)).abs()
        print(f"  {col}: largest gap {np.nanmax(d):.3g}; equal (<1e-9) on {int((d < 1e-9).sum())}/{len(m)}")
    for col in ("A_skip", "B_skip", "e_skip"):
        print(f"  {col}: agree on {int((m[col + '_j'].astype(bool) == m[col].astype(bool)).sum())}/{len(m)}")
    print(f"  grad: agree on {int((m['grad_j'].astype(bool) == m['grad'].astype(bool)).sum())}/{len(m)}")


def adopt():
    """Added after the plan (RESULTS.md, "Changes after the plan"): on the fresh days, the registered run's own A and
    (e) scores, (e)'s cut and every flag (the fresh JSON) replace this study's recomputation, so every fresh number
    here is the registered read's. The recomputation differs only through the tie-sensitive x_overlap_top5_dead (the
    audit's A16): A's flags agree on 681 of 681, (e)'s on 673. Kept beside as *_mine."""
    import pandas as pd

    pop = pd.read_parquet(S.CACHE / "pop.parquet")
    if "e_skip_mine" in pop:
        print("already adopted")
        return
    j = pd.DataFrame(json.loads((S.QUANT / "round3/fresh-data/score_fresh_2026-10-07_2026-10-16.json").read_text())
                     ["buys"])
    cols = ["A_score", "A_skip", "B_skip", "e_score", "e_cut", "e_skip"]
    for c in cols:
        pop[c + "_mine"] = pop[c]
    idx = pop.reset_index().merge(j[["mint", "day"] + cols], on=["mint", "day"], suffixes=("", "_j"))
    idx = idx[pop.loc[idx["index"], "eligible"].to_numpy()]
    for c in cols:
        pop.loc[idx["index"].to_numpy(), c] = idx[c + "_j"].to_numpy()
    print(f"adopted the registered run's values on {len(idx)} fresh eligible buys; (e) flags changed on "
          f"{int((pop['e_skip'] != pop['e_skip_mine']).sum())}")
    pop.to_parquet(S.CACHE / "pop.parquet", index=False)


if __name__ == "__main__":
    {"outcomes": outcomes, "features": features, "check": check, "adopt": adopt}[sys.argv[1]]()
