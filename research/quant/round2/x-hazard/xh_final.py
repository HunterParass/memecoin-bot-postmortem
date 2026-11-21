"""x-hazard: the bar check of the main procedures (out_final.txt).

For each: the stitched walk-forward on ret (from cache/wf_<name>.npz), the same sales on ret_look's entries (the
sale decided by the ret-world rule; a sale decided before the bot's look could have bought moves to the first
decision after it), without the top 1%, the folds, never-graduates caught and graduates lost, the same-share random
sale, and the gain on the buys r2-nevergrad's filter A keeps and skips."""

from pathlib import Path

import numpy as np
import pandas as pd

import xh_panel as xp
import xh_run as XR
from xh_eval import FOLDS, Panel, _null, boot_ci, fmt, summary

HERE = Path(__file__).resolve().parent
OUT = HERE / "out_final.txt"
MAIN = [("dead_coin", "round 1's dead-coin sale (0.3x for 3 min), fixed"),
        ("insider179_asbuilt", "insider alarm as built (#179: top-10 sold 10%), fixed"),
        ("wf_insider", "insider alarm, walk-forward over 90 settings"),
        ("wf_cusum2", "CUSUM on the curve's net flow, walk-forward over 42"),
        ("wf_bocpd", "Bayesian online changepoint on the net flow, walk-forward over 16 (28 wider: same choice)"),
        ("wf_landmark", "time on the curve with the price holding (landmark), walk-forward over 48"),
        ("hz_rise_flow+hold_lin", "hazard: P(never graduates) risen since the buy, flow + holders' selling"),
        ("hz_value_flow+hold_lin", "hazard: value of holding, flow + holders' selling (post-buy only)"),
        ("hz_value_all_gbm", "hazard: value of holding, boosted trees, all features incl. who held at the buy"),
        ("hz_ng_all_gbm", "hazard: P(never graduates), boosted trees, all features")]

P = Panel(xp.load_panel())
PL = Panel(xp.load_panel(), look=True)
assert (P.mints == PL.mints).all()
m = np.isin(P.week, FOLDS)
bl = P.df["before_look"].to_numpy(bool)
# the next row of the same buy at or after this one where the look could have bought
nxt = np.full(len(bl), -1)
for i in range(len(P.mints)):
    s, e = P.start[i], P.end[i]
    ok = np.where(~bl[s:e])[0]
    if not len(ok):
        continue
    idx = np.searchsorted(ok, np.arange(e - s))
    good = idx < len(ok)
    nxt[s:e] = np.where(good, s + ok[np.minimum(idx, len(ok) - 1)], -1)
lsell = P.df["look_sell_ret"].to_numpy(float)
lbase = PL.base
skipA = None
if XR.CACHE.exists():
    f = Path("/home/user/ClaudeBot/.claude/worktrees/agent-ad820b8dbe7cc7ab9/research/quant/round2/nevergrad/cache/"
             "candidate_rows.parquet")
    if f.exists():
        a = pd.read_parquet(f).drop_duplicates("mint").set_index("mint")["skip"]
        skipA = np.array([a.get(x) for x in P.mints], dtype=object)

lines = []
for nm, what in MAIN:
    z = np.load(XR.CACHE / f"wf_{nm}.npz", allow_pickle=True)
    fa = z["fa"]
    g = np.where(fa >= 0, P.sell[np.maximum(fa, 0)] - P.base, 0.0)
    s = summary(P, g, fa >= 0, mask=m)
    fl = np.where(fa >= 0, nxt[np.maximum(fa, 0)], -1)
    gl = np.where(fl >= 0, lsell[np.maximum(fl, 0)] - lbase, 0.0)
    gl = np.where(np.isfinite(gl), gl, 0.0)
    lo, hi, _ = boot_ci(gl[m], P.day[m])
    lf = [gl[P.week == w].mean() for w in FOLDS]
    _, nmean, p, q95 = _null(P, fa, P.df["age"].to_numpy(float), np.random.default_rng(5), 300) if s["fired"] \
        else (0, 0.0, 1.0, 0.0)
    age = np.where(fa >= 0, P.df["age"].to_numpy(float)[np.maximum(fa, 0)], np.nan)
    early = m & (fa >= 0) & (age <= 30)
    lines.append(f"## {nm}: {what}")
    lines.append(fmt("ret", s))
    lines.append(f"ret_look: gain {gl[m].mean():+.2f} (90% {lo:+.2f} to {hi:+.2f}), folds + {sum(v > 0 for v in lf)}/8 "
                 f"[{' '.join(f'{v:+.2f}' for v in lf)}]")
    lines.append(f"same-share random sale (the rule's sale ages, random buys of the day): {nmean:+.2f} "
                 f"(95th {q95:+.2f}), p {p:.3f}; sales within 30 s of the buy: {early.sum()} "
                 f"({g[early].sum() / m.sum():+.2f} of the gain)")
    if skipA is not None:
        kept = m & np.array([v is False or v is np.False_ for v in skipA])
        sk = m & np.array([v is True or v is np.True_ for v in skipA])
        lines.append(f"beside r2-nevergrad's filter A: on the buys it keeps {g[kept].mean():+.2f} a buy ({kept.sum()}), "
                     f"on the buys it skips {g[sk].mean():+.2f} ({sk.sum()})")
    lines.append("")
OUT.write_text("\n".join(lines))
print("\n".join(lines))
