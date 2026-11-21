"""x-stop: what the paths offer (no tuning): the panel against the simulator, the fixed-time curve, the right tail."""
import numpy as np

import xstop as S
from xpanel import GRID, K, build

d = build()
meta = d["meta"]
fw = set(S.folds(d))
print("buys", len(meta), "in the 8 fold weeks", sum(m["week"] in fw for m in meta), "pool-phase rows",
      sum(m["pool"] for m in meta))
pm = [m for m in meta if m["pool"]]
rows = np.array([m["row"] for m in pm])
ent = np.array([m["entry_px"] for m in pm])
ref = np.array([m["ref"] for m in pm])
refa = np.array([m["refa"] for m in pm])
allref = np.array([m["ref"] for m in meta])
print(f"reference hybrid, all buys {allref.mean():+.2f}; qlab ret {np.nanmean([m['ret'] for m in meta]):+.2f}; "
      f"pool rows {ref.mean():+.2f}; agent-timed sale on pool rows {refa.mean():+.2f}")

# 1. the panel's hybrid against exitsim's
tau = S.hybrid_tau(d, rows)
mine = S.net(ent, d["fill"][rows, tau])
gap = mine - ref
print(f"panel hybrid vs exitsim hybrid: mean gap {gap.mean():+.3f}, exact {np.mean(np.abs(gap) < 1e-6):.1%}, "
      f"within 1 point {np.mean(np.abs(gap) < 1):.1%}")

# 2. sell everything at a fixed time
print("\nfixed sale time: mean net of pool rows, minus the hybrid")
for s in (5, 10, 15, 20, 30, 45, 60, 90, 120, 180, 240, 300, 330, 360, 450, 600, 898):
    k = S.k_of(s)
    r = S.net(ent, d["fill"][rows, k])
    print(f"  g+{s:>3}: {r.mean():+7.2f}  median {np.median(r):+7.2f}  vs hybrid {(r - ref).mean():+6.2f}")

# 3. the right tail: what a seer could get, and where the peaks are
F = d["fill"][rows]
best = F.max(1)
kbest = F.argmax(1)
seer = S.net(ent, best)
print(f"\nseer (sells every coin at its best grid fill): {seer.mean():+.2f} a pool row, median {np.median(seer):+.2f}")
print("time of the best fill (share of coins):")
for a, b in ((0, 30), (30, 60), (60, 120), (120, 240), (240, 330), (330, 450), (450, 600), (600, 900)):
    m = (GRID[kbest] > a) & (GRID[kbest] <= b)
    print(f"  g+{a}-{b}: {m.mean():.1%}  (mean best/G {np.mean(best[m] / S.lab.G):.2f})")
k30, k300 = S.k_of(30), S.k_of(300)
x30 = d["px"][rows, k30] / S.lab.G
sold30 = tau == k30
print(f"\nhybrid: sold at g+30 {sold30.mean():.1%}, held to g+300 {1 - sold30.mean():.1%}")
for nm, m in (("sold at g+30", sold30), ("held to g+300", ~sold30)):
    r = ref[m]
    later = F[m][:, k30 + 1:].max(1) / F[m][:, k30]
    print(f"  {nm}: hybrid mean {r.mean():+.2f}, median {np.median(r):+.2f}, wins {np.mean(r > 0):.0%}; "
          f"best later fill / g+30 fill: median {np.median(later):.2f}, 2x+ {np.mean(later >= 2):.1%}, "
          f"5x+ {np.mean(later >= 5):.1%}; at g+300 vs g+30: mean "
          f"{np.mean(F[m][:, k300] / F[m][:, k30]):.3f}, median {np.median(F[m][:, k300] / F[m][:, k30]):.3f}")
print("\nby the pool's price at g+30 (x G): hold to g+300 minus sell at g+30, points of stake; and to the best "
      "fixed time")
edges = [0, 0.8, 0.9, 1.0, 1.1, 1.2, 1.35, 1.5, 2.0, 99]
r30, r300 = S.net(ent, F[:, k30]), S.net(ent, F[:, k300])
for a, b in zip(edges[:-1], edges[1:]):
    m = (x30 >= a) & (x30 < b)
    if m.sum() < 5:
        continue
    cur = np.array([S.net(ent[m], F[m][:, k]).mean() for k in range(k30, K)])
    kb = int(cur.argmax())
    print(f"  {a:.2f}-{b:.2f}x: n {m.sum():4d}, g+30 {r30[m].mean():+7.2f}, g+300 {r300[m].mean():+7.2f}, "
          f"hold-sell {(r300[m] - r30[m]).mean():+6.2f} (median {np.median(r300[m] - r30[m]):+6.2f}); best fixed "
          f"g+{GRID[k30 + kb]:.0f} {cur.max():+7.2f}")
# return distribution of the hybrid
q = np.quantile(allref, [0.01, 0.05, 0.25, 0.5, 0.75, 0.95, 0.99])
print("\nhybrid's returns, all buys: quantiles 1/5/25/50/75/95/99%:", " ".join(f"{x:+.0f}" for x in q),
      f"; wins {np.mean(allref > 0):.0%}; share of wins under +30: {np.mean((allref > 0) & (allref < 30)) / np.mean(allref > 0):.0%}")
