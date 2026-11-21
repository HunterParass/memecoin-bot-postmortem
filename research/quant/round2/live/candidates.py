"""r2-live: the round-2 candidates as the live bot could compute them, and their direction on F (read-only from the
other agents' worktrees: their candidate.json and, for r2-nevergrad, its feature table).

1. r2-stack's QF|TQ (candidate.json): skip if n_1m < 12, or bshare_1m > 0.75, or no sell in the last 5 s.
   Rebuilt on the old history's eligible buys (48 days) four ways:
   - the trades (the candidate itself);
   - one 100-trade page at the look for QF plus the CurveFeed for TQ (the cheapest exact-ish live build);
   - the CurveFeed alone;
   - a finalized read 13 s stale.
2. r2-nevergrad's sudden-death score (candidate.json, frozen on all 48 days): its score on its own feature table.
   Each is then scored on F's overlap buys (F's own results).

    python candidates.py       writes out/candidates.txt
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import live_parity as L  # noqa: E402

qlab = L.qlab
WT = L.ROOT.parent
STACK = Path(os.environ.get("R2LIVE_STACK")
             or WT / "agent-a5c74e6d6c6f8543f" / "research" / "quant" / "round2" / "stack")
NG = Path(os.environ.get("R2LIVE_NG") or WT / "agent-ad820b8dbe7cc7ab9" / "research" / "quant" / "round2" / "nevergrad")


def stack_views() -> pd.DataFrame:
    rows = []
    c = qlab.con()
    for d in qlab.all_days():
        co = qlab.day_coins(d)
        b = co[co["eligible"] & co["decision_ts"].notna()]
        if not len(b):
            continue
        tr = qlab.curve(d, mints=list(b["mint"]), c=c)
        by = {m: x.sort_values("ord") for m, x in tr.groupby("mint")}
        for _, r in b.iterrows():
            t = by.get(r["mint"])
            x = {"day": d, "mint": r["mint"], "ret": r["ret"], "ret_look": r.get("ret_look"),
                 "entry_ts": r["entry_ts"]}
            if t is not None:
                now = float(r["decision_ts"]) - 1.0
                ts, px, isb = t["ts"].to_numpy(float), t["px"].to_numpy(float), t["is_buy"].to_numpy(bool)
                slot = t["slot"].to_numpy(np.int64)
                for tag, cut in (("tr", now), ("fin", now - 12.0)):
                    m1 = (ts <= cut) & (ts > cut - 60)
                    x[f"n_{tag}"] = int(m1.sum())
                    x[f"b_{tag}"] = float(isb[m1].mean()) if m1.any() else np.nan
                    x[f"s_{tag}"] = int(((ts <= cut) & (ts > cut - 5) & ~isb).sum())
                vis = np.flatnonzero(ts <= now)
                top = np.zeros(len(ts), bool)
                top[vis[-100:]] = True
                m1 = (ts <= now) & (ts > now - 60)
                x["b_page"] = float(isb[m1 & top].mean()) if (m1 & top).any() else np.nan
                fv = L.feed_view(ts[ts <= now], px[ts <= now], None, None, slot[ts <= now])
                if len(fv):
                    f1 = fv[fv["ts"] > now - 60]
                    x["n_feed"] = len(f1)
                    x["b_feed"] = float(f1["up"].mean()) if len(f1) else np.nan
                    x["s_feed"] = int(fv[fv["ts"] > now - 5]["down"].sum())
            rows.append(x)
    return pd.DataFrame(rows)


def qftq(n, b, s, rule) -> np.ndarray:
    """Skip flags: n_1m < below, or bshare_1m > above, or sells in 5 s < 1 (a missing value never skips)."""
    n, b, s = (np.asarray(v, float) for v in (n, b, s))
    return (n < rule["n_1m_below"]) | (b > rule["bshare_1m_above"]) | (s < rule["nsell_5_below"])


def f_overlap(t: pd.DataFrame, which: str) -> pd.DataFrame:
    """F's overlap buys joined to the data's eligible buy of the same coin (entries within an hour)."""
    f = L.load_f()
    b = L.f_buys(f, which)
    b = b[b["buy_day"].isin(L.OVERLAP) & b["f_entry"].notna()]
    by = {m: g for m, g in t.groupby("mint")}
    pairs = []
    for i, r in b.iterrows():
        g = by.get(r["mint"])
        if g is None:
            continue
        j = (g["entry_ts"] - r["f_entry"]).abs().idxmin()
        if abs(g.loc[j, "entry_ts"] - r["f_entry"]) <= 3600:
            pairs.append((i, j))
    mt = pd.concat([b.loc[[i for i, _ in pairs]].reset_index(drop=True),
                    t.loc[[j for _, j in pairs]].reset_index(drop=True).add_prefix("s_")], axis=1)
    mt["day"] = mt["buy_day"]
    mt["ret_c"] = mt["ret"].clip(upper=200.0)
    mt["gr"] = mt["grad"].astype(str).isin(["True", "1", "1.0"]).astype(float) * 100
    return mt


def main() -> list[str]:
    out = []
    # r2-stack's candidate.json as read at ~16:55 UTC (the file was withdrawn a few minutes later, for a revision)
    rule = (json.loads((STACK / "candidate.json").read_text())["rule"] if (STACK / "candidate.json").exists()
            else {"n_1m_below": 12.0, "bshare_1m_above": 0.75, "nsell_5_below": 1})
    v = stack_views()
    v.to_csv(L.CACHE / "candidates_stack.csv", index=False)
    page_n = np.where(v["n_tr"] >= 100, 100, v["n_tr"])
    builds = {"the trades (the candidate)": qftq(v["n_tr"], v["b_tr"], v["s_tr"], rule),
              "one 100-trade page (QF) + the CurveFeed (TQ)": qftq(page_n, v["b_page"], v["s_feed"], rule),
              "the CurveFeed alone (slots for trades)": qftq(v["n_feed"], v["b_feed"], v["s_feed"], rule),
              "a finalized read, 13 s stale (QF and TQ)": qftq(v["n_fin"], v["b_fin"], v["s_fin"], rule)}
    base = builds["the trades (the candidate)"]
    out.append(f"r2-stack's QF|TQ ({rule}) on the old history's {len(v)} eligible buys, 48 days:")
    for name, skip in builds.items():
        for col in ("ret", "ret_look"):
            out.append(f"  {name}, {col}: " + L.lift_line("", L.lift(v, ~skip, col)))
        out.append("    " + L.skip_agree(base, skip, "skips against the candidate's own", "candidate", "this build"))
    v["skip_tr"] = base
    v["skip_live"] = builds["one 100-trade page (QF) + the CurveFeed (TQ)"]
    for which in ("rule", "look"):
        mt = f_overlap(v, which)
        for k, lab in (("skip_tr", "the candidate"), ("skip_live", "its live build")):
            keep = ~mt["s_" + k].to_numpy(bool)
            out.append(f"  F's {which} buys on the overlap ({len(mt)}), {lab}: "
                       + L.lift_line("F's results", L.lift(mt, keep, "ret")))
            c, g = L.lift(mt, keep, "ret_c"), L.lift(mt, keep, "gr")
            out.append(f"    clipped at +200% {c['lift']:+.2f} ({c['lo90']:+.2f} to {c['hi90']:+.2f}); graduation "
                       f"rate kept minus all {g['lift']:+.1f} points ({g['lo90']:+.1f} to {g['hi90']:+.1f})")
    out.append("")

    cand = json.loads((NG / "candidate.json").read_text())
    a = pd.read_parquet(NG / "cache" / "feats_all.parquet")
    score = np.zeros(len(a))
    for f in cand["features"]:
        x = a[f["name"]].astype(float).to_numpy()
        z = np.clip((x - f["median"]) / (f["iqr"] or 1.0), -3, 3)
        score += f["coef"] * np.where(np.isfinite(z), z, 0.0)
    a["skip"] = score > cand["threshold"]
    el = a[a["eligible"]].copy()
    fams = {}
    for f in cand["features"]:
        fams.setdefault(f["name"].split("_")[0], []).append(f["name"])
    out.append(f"r2-nevergrad's sudden-death score: {len(cand['features'])} features "
               + ", ".join(f"{k}_* {len(v_)}" for k, v_ in fams.items())
               + f"; frozen on all 48 days (in-sample here); {len(el)} eligible buys")
    for col in ("ret", "ret_look"):
        out.append(f"  {col}: " + L.lift_line("in-sample, 48 days", L.lift(el, ~el["skip"].to_numpy(), col)))
    st = el["w_stale"].astype(float) if "w_stale" in el else pd.Series(np.nan, index=el.index)
    out.append(f"  w_stale (the decision past the data's wallets table, 1 h after the trigger; no such thing live): "
               f"{np.mean(st.to_numpy(float) > 0):.1%} of eligible buys, coefficient "
               f"{next(f['coef'] for f in cand['features'] if f['name'] == 'w_stale'):+.3f}")
    for which in ("rule", "look"):
        mt = f_overlap(el.reset_index(drop=True), which)
        keep = ~mt["s_skip"].to_numpy(bool)
        out.append(f"  F's {which} buys on the overlap ({len(mt)}): "
                   + L.lift_line("F's results", L.lift(mt, keep, "ret")))
        c, g = L.lift(mt, keep, "ret_c"), L.lift(mt, keep, "gr")
        out.append(f"    clipped at +200% {c['lift']:+.2f} ({c['lo90']:+.2f} to {c['hi90']:+.2f}); graduation rate "
                   f"kept minus all {g['lift']:+.1f} points ({g['lo90']:+.1f} to {g['hi90']:+.1f})")
    return out


if __name__ == "__main__":
    L.CACHE.mkdir(parents=True, exist_ok=True)
    text = "\n".join(main()) + "\n"
    (HERE / "out" / "candidates.txt").write_text(text)
    print(text)
