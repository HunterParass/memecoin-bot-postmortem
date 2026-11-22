"""The regime study's power check (HYPOTHESES.md, "Diagnostics"): if a day-level state really tracked the week's
regime, how often would this walk-forward find it?

The "true" regime of a day: the rule's mean over the other days of its ISO week (leave one day out; realized, so a
little rosier than a real regime). A synthetic state = rho x that regime (standardized) + sqrt(1 - rho^2) x noise, the
noise independent each day. Each synthetic state runs the primary rule (skip the bad third of days by all earlier
days, direction known) and is scored like H1-H10. Reported: the share of 1,000 draws whose stitched lift clears
+2 points, N1's 99.5% line for a primary (from out/score.json), and the full registered bar's non-null parts.

  QLAB_FINAL_EXAM=1 .venv/bin/python research/quant/round3/regime/rg_power.py
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import numpy as np  # noqa: E402
import rg_score as R  # noqa: E402

RHOS = (1.0, 0.8, 0.6, 0.4, 0.2)
DRAWS = 1000


def main() -> int:
    if os.environ.get("QLAB_FINAL_EXAM") != "1":
        print("set QLAB_FINAL_EXAM=1")
        return 2
    sc = json.loads((R.OUT / "score.json").read_text())
    line = max(v["q995"] for v in sc["null_N1_primary_q"].values())
    buys, ds, _ = R.load_buys()
    loaded = set(ds)
    lab = R.Lab(buys, {}, loaded)
    wk_sum = buys.groupby("week")["ret"].agg(["sum", "count"])
    d_sum = buys.groupby("dix")["ret"].agg(["sum", "count"])
    reg = np.full(R.L, np.nan)
    for d in d_sum.index:
        w = buys.loc[buys["dix"] == d, "week"].iloc[0]
        n = wk_sum.loc[w, "count"] - d_sum.loc[d, "count"]
        reg[d] = (wk_sum.loc[w, "sum"] - d_sum.loc[d, "sum"]) / n if n > 0 else np.nan
    ok = np.isfinite(reg)
    z = np.where(ok, (reg - np.nanmean(reg)) / np.nanstd(reg), np.nan)
    rng = np.random.default_rng(11)
    out = {"n1_q995_line": line, "rhos": {}}
    for rho in RHOS:
        lifts, bar = [], 0
        for _ in range(DRAWS):
            x = rho * z + np.sqrt(1 - rho ** 2) * rng.standard_normal(R.L)
            x = np.where(ok, x, np.nan)
            sk, _ = lab.walk(x[lab.dix], lab.cuts(x[:, None], "abs"), "abs", fixed=(+1, 1))
            r = lab.read(sk, boot=200)
            lifts.append(r["lift"])
            bar += (r["lift"] >= 2 and r["lo90"] > 0 and r["folds_up"] >= 6 and r["kept_share"] >= 0.5
                    and r["lift_look"] > 0 and r["lift_wo_top1pct"] > 0)
        a = np.array(lifts)
        out["rhos"][rho] = {"median_lift": float(np.median(a)), "share_ge_2": float((a >= 2).mean()),
                            "share_ge_line": float((a >= line).mean()), "share_bar_wo_nulls": bar / DRAWS}
        print(f"rho {rho:.1f}: median lift {np.median(a):+.2f}, >= +2 in {(a >= 2).mean():.0%}, >= N1 line "
              f"{line:+.2f} in {(a >= line).mean():.0%}, the registered bar (nulls aside) in {bar / DRAWS:.0%}")
    (R.OUT / "power.json").write_text(json.dumps(out, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
