"""r2-live: the six survivors at the decision on F's buys of the overlap (FILTER_ROUND2.md item 4: the direction on F's
own results), as lifts (the amended bar).

Two builds:
- (a) r2-stack's buy table (read-only; R2LIVE_STACK_TABLE, default its worktree's cache/table.parquet): every eligible
  buy of the 48 days with each survivor's features at qlab's decision_ts, built with each agent's own code. F's buy
  joins the data's eligible buy of the same coin (entries within an hour). All six survivors at their frozen
  round-1 cuts.
- (b) quiet/frenzy and the 5-s sells rebuilt here at F's own decision (the data's emulated look, or F's priced entry
  less 2 s if earlier).

    python on_f.py         writes out/on_f.txt
"""

from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import live_parity as L  # noqa: E402

qlab = L.qlab
WT = L.ROOT.parent   # the worktrees' folder
STACK_TABLE = Path(os.environ.get("R2LIVE_STACK_TABLE") or WT / "agent-a5c74e6d6c6f8543f" / "research" / "quant"
                   / "round2" / "stack" / "cache" / "table.parquet")
SURV = {"QF": "quiet/frenzy (n_1m < 30 or bshare_1m > 0.70)", "TQ": "no sell in the last 5 s (tape_quiet_5s)",
        "CF": "farmer crowd > 90.7% (crowd-farmer)", "KS": "known share < q25 of the last 3 days",
        "SS": "smart share < q50 of the last 3 days", "ML": "graduation model < 0.7857 (ml_grad_skip10)"}


def stack_flags(t: pd.DataFrame) -> pd.DataFrame:
    """The survivors' skip flags at their frozen round-1 cuts (a missing feature never skips)."""
    spec = importlib.util.spec_from_file_location("r2l_fml_model5", L.QUANT / "filter-ml" / "fml_model.py")
    fm = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(fm)
    model = fm.load(L.QUANT / "filter-ml" / "model" / "lgb_grad_eta")
    t = t.copy()
    t["ml"] = model.predict(t)
    days = sorted(t["day"].unique())
    cut_k, cut_s = {}, {}
    for i, d in enumerate(days):
        ref = t[t["day"].isin(days[max(0, i - 3):i])]
        cut_k[d] = np.nanquantile(ref["kh"], 0.25) if i >= 3 else np.nan
        cut_s[d] = np.nanquantile(ref["sh"], 0.50) if i >= 3 else np.nan
    t["QF"] = (t["n_1m"] < 30) | (t["bshare_1m"] > 0.70)
    t["TQ"] = t["nsell_5"] < 0.5
    t["CF"] = t["xf_farm_held"] > 0.907
    t["KS"] = t["kh"] < t["day"].map(cut_k)
    t["SS"] = t["sh"] < t["day"].map(cut_s)
    t["ML"] = t["ml"] < 0.7857
    return t


def main() -> list[str]:
    f = L.load_f()
    t = stack_flags(pd.read_parquet(STACK_TABLE))
    t.to_csv(L.CACHE / "stack_flags.csv", index=False)
    out = [f"r2-stack's table: {len(t)} eligible buys (read-only)"]
    tov = t[t["day"].isin(L.OVERLAP)].copy()
    out.append(f"The old data's own eligible buys on the overlap's data days: {len(tov)}")
    for k, name in SURV.items():
        out.append("  " + L.lift_line(f"{name}, the data's own results", L.lift(tov, ~tov[k].to_numpy(bool), "ret")))
    out.append("")
    by = {m: g for m, g in t.groupby("mint")}
    for which in ("rule", "look"):
        b = L.f_buys(f, which)
        b = b[b["buy_day"].isin(L.OVERLAP) & b["f_entry"].notna()].copy()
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
        gap = (mt["s_entry_ts"] - mt["f_entry"]).abs()
        out.append(f"F's {which} buys (daytime) on the overlap's data days: {len(b)}; also an eligible buy in the "
                   f"data: {len(mt)}({len(mt) / max(len(b), 1):.0%}); entries a median {gap.median():.0f} s apart; all "
                   f"{mt['ret'].mean():+.2f}% on F's results, {mt['s_ret'].mean():+.2f}% on the data's")
        for k, name in SURV.items():
            keep = ~mt["s_" + k].to_numpy(bool)
            out.append("  " + L.lift_line(f"{name} on F's results", L.lift(mt, keep, "ret")))
            out.append("    " + L.lift_line("the same coins, the data's results", L.lift(mt, keep, "s_ret")))
        keep = np.ones(len(mt), bool)
        for k in SURV:
            keep &= ~mt["s_" + k].to_numpy(bool)
        out.append("  " + L.lift_line("all six together, on F's results", L.lift(mt, keep, "ret")))
        out.append("    " + L.lift_line("the same coins, the data's results", L.lift(mt, keep, "s_ret")))
        mt.to_csv(L.CACHE / f"on_f_{which}.csv", index=False)
        # (b) rebuilt at F's own decision
        co = L.coins_near(L.OVERLAP)
        mq = L.match(b, co, at="f_entry")
        look = pd.to_numeric(mq["q_look_ts"], errors="coerce").to_numpy(float)
        ent = mq["f_entry"].to_numpy(float) - qlab.LATENCY_S
        mq["D"] = np.where(np.isfinite(look), np.minimum(look, ent), ent)
        sv = L.survivors_at(mq)
        mq = mq.merge(sv, on=["f_row", "D"], how="left")
        mq["day"] = mq["buy_day"]
        mq.to_csv(L.CACHE / f"decision_{which}.csv", index=False)
        n1, bs, ns = (mq[k].astype(float) for k in ("n_1m", "bshare_1m", "nsell_5"))
        out.append(f"  rebuilt at F's own decision ({len(mq)} buys; the data's look first on "
                   f"{np.mean(np.isfinite(look) & (look <= ent)):.0%}):")
        out.append("    " + L.lift_line("quiet/frenzy", L.lift(mq, ~((n1 < 30) | (bs > 0.7)).to_numpy(), "ret")))
        out.append("    " + L.lift_line("no sell in 5 s", L.lift(mq, ~(ns < 0.5).to_numpy(), "ret")))
        out.append("")
    return out


if __name__ == "__main__":
    L.CACHE.mkdir(parents=True, exist_ok=True)
    text = "\n".join(main()) + "\n"
    (HERE / "out" / "on_f.txt").write_text(text)
    print(text)
