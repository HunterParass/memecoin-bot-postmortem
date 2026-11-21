"""x-hazard: two-way change detection. BOCPD sells when a selling regime starts (as before) and buys the coin back
when a buying regime starts or the price recovers, while it is still on the curve (at most 3 times a coin). A
graduate sold in its dip then costs the gap between the sale and the buy-back plus a round trip, instead of its
whole recovery. Added after the one-way results (counted: 21 combinations).

The trade's net: the product over its holding spells of (exit / buy) x (1 - buy cost) x (1 - sale cost), less the
fixed cost once a round trip, less 1. The last spell, if still holding at the end, ends with today's exit (the
hybrid in the pool, or the 2 h stop on the curve). A buy-back fills 2 s after its decision on the curve only.

  python xh_switch.py [--look]
"""

import json
import sys

import numpy as np

import xh_panel as xp
import xh_run as XR
from xh_eval import FOLDS, Panel, boot_ci

C = json.loads((xp.qlab.DATA / "costs.json").read_text())
B, SC, SA, F = C["buy_pct"] / 100, C["sell_curve_pct"] / 100, C["sell_amm_pct"] / 100, C["fixed_pct"] / 100
look = "--look" in sys.argv
P = Panel(xp.load_panel(), look=look)
d = P.df
e = xp.xh_data.elig().set_index("mint")
entry_px = e.loc[P.mints, "entry_px"].to_numpy(float)
look_px = e.loc[P.mints, "look_px"].to_numpy(float)
ref = np.where(look & np.isfinite(look_px) & (look_px > 0), look_px, entry_px) if look else entry_px
gross = d["sell_px"].to_numpy(float) / ref[P.coin_of_row]
amm = d["sell_amm"].to_numpy(bool)
ok = P.okrow
x = d["x"].to_numpy(float)
# today's final exit as a price ratio to the entry (the venue: the pool for graduates, the curve for the time stop)
import pandas as pd  # noqa: E402

base = pd.read_parquet(xp.xh_data.CACHE / "base.parquet").set_index("mint").loc[P.mints]
venue_amm = (base["venue"] == "amm").to_numpy()
sf = np.where(venue_amm, SA, SC)
gross_f = (base["ret"].to_numpy(float) / 100 + 1 + F) / ((1 - B) * (1 - sf)) * entry_px / ref
today = (gross_f * (1 - B) * (1 - sf) - F - 1) * 100
z = np.load(xp.xh_data.CACHE / "bocpd_30.npz")
pr, mu = z["pr"], z["mu"]


def run(sell_a: np.ndarray, buy_a: np.ndarray | None, max_rebuys: int = 3) -> np.ndarray:
    out = today.copy()
    for i in range(len(P.mints)):
        s, en = P.start[i], P.end[i]
        sa = np.where(sell_a[s:en] & ok[s:en])[0]
        if not len(sa):
            continue
        ba = np.where(buy_a[s:en] & ok[s:en] & ~amm[s:en])[0] if buy_a is not None else np.zeros(0, int)
        mult, trips, last, inpos, r, rebuys = 1.0, 1, 1.0, True, 0, 0
        while True:
            if inpos:
                j = sa[np.searchsorted(sa, r)] if np.searchsorted(sa, r) < len(sa) else None
                if j is None:
                    break
                row = s + j
                mult *= gross[row] / last * (1 - B) * (1 - (SA if amm[row] else SC))
                inpos = False
                if amm[row] or rebuys >= max_rebuys or buy_a is None:
                    break
                r = j + 1
            else:
                k = np.searchsorted(ba, r)
                if k >= len(ba):
                    break
                j = ba[k]
                last = gross[s + j]
                inpos, trips, rebuys = True, trips + 1, rebuys + 1
                r = j + 1
        if inpos:
            mult *= gross_f[i] / last * (1 - B) * (1 - sf[i])
        out[i] = (mult - trips * F - 1) * 100
    return out - today


m = np.isin(P.week, FOLDS)
G = {"off": np.zeros(len(P.mints))}
for ms in (1.0, 2.0, 4.0):
    sell = (pr >= 0.5) & (mu <= -ms)
    G[f"sell mu<=-{ms:g}, no buy-back"] = run(sell, None)
    for mb in (1.0, 2.0, 4.0):
        G[f"sell mu<=-{ms:g}, buy back mu>=+{mb:g}"] = run(sell, (pr >= 0.5) & (mu >= mb))
    for c in (0.8, 0.9, 1.0):
        G[f"sell mu<=-{ms:g}, buy back at x>={c:g}"] = run(sell, x >= c)
gain = np.zeros(len(P.mints))
chosen = {}
for w in FOLDS:
    tr, te = P.week < w, P.week == w
    best = max(G, key=lambda k: G[k][tr].mean())
    gain[te] = G[best][te]
    chosen[w] = best
lo, hi, _ = boot_ci(gain[m], P.day[m])
folds = [gain[P.week == w].mean() for w in FOLDS]
rule = today + gain
keep = (rule < np.quantile(rule[m], 0.99)) & (today < np.quantile(today[m], 0.99)) & m
tag = " [look]" if look else ""
XR.log(f"wf_switch{tag}: gain {gain[m].mean():+.2f} a buy (90% {lo:+.2f} to {hi:+.2f}), folds + "
       f"{sum(v > 0 for v in folds)}/8 [{' '.join(f'{v:+.2f}' for v in folds)}], w/o top 1% {gain[keep].mean():+.2f}; "
       f"today {today[m].mean():+.2f}; never-grads {gain[m & P.ng].sum() / m.sum():+.2f}, graduates "
       f"{gain[m & ~P.ng].sum() / m.sum():+.2f} of it; variants 21")
XR.log(f"    chosen by fold: {chosen}")
for k in sorted(G, key=lambda k: -G[k][m].mean())[:8]:
    g = G[k]
    lo, hi, _ = boot_ci(g[m], P.day[m])
    XR.log(f"    fixed {k}: {g[m].mean():+.2f} (90% {lo:+.2f} to {hi:+.2f}), folds "
           + " ".join(f"{g[P.week == w].mean():+.2f}" for w in FOLDS)
           + f"; never-grads {g[m & P.ng].sum() / m.sum():+.2f}, graduates {g[m & ~P.ng].sum() / m.sum():+.2f}")
np.savez(xp.xh_data.CACHE / f"switch{'_look' if look else ''}.npz", gain=gain, mints=P.mints,
         **{k.replace(' ', '_'): v for k, v in G.items()})
