"""x-stop: the anatomy of one walked-forward policy: where its paired gain comes from, and its shape."""
import sys

import numpy as np

import xstop as S
from run2 import RC
from xpanel import FEATS, GRID, K, build

d = build()
kw = dict(RC)
name = "lsm_ridge_small_clip1"
if len(sys.argv) > 1 and sys.argv[1] == "cf":
    kw["cf"] = 5
    name += "_cf5"
F = S.F
taus, preds, coefs = {}, {}, []
for w in S.folds(d):
    tr, te = S.split(d, w)
    f = S.lsm_fit(d, tr, **kw)
    t, P = S.lsm_apply(d, te, f, want_pred=True)
    taus.update(dict(zip(te.tolist(), t.tolist())))
    for r, p in zip(te.tolist(), P):
        preds[r] = p
    coefs.append({k: m.w for k, m in f["models"].items()})
rows = S.rets(d, taus)
print(S.line(name, S.score(rows)))
print(S.line(name + " vs the agent-timed hybrid", S.score(S.rets(d, taus, key="refa"))))
dif = np.array([r["ret"] - r["ref"] for r in rows])
n1 = int(round(0.01 * len(rows)))
o = np.sort(dif)
print(f"paired difference: mean {dif.mean():+.2f}, median {np.median(dif):+.2f}, both 1% tails off "
      f"{o[n1:-n1].mean():+.2f}, both 5% tails off {o[5 * n1:-5 * n1].mean():+.2f}; better on "
      f"{np.mean(dif > 0.5):.0%}, worse on {np.mean(dif < -0.5):.0%}; top 1% of differences sum "
      f"{o[-n1:].sum():+.0f}, bottom 1% {o[:n1].sum():+.0f}, all {dif.sum():+.0f}")
meta = {m["mint"]: m for m in d["meta"]}
k30, k300 = S.k_of(30), S.k_of(300)
pool = [r for r in rows if r["pool"]]
hyb = {m["row"]: h for m, h in zip([m for m in d["meta"] if m["pool"]],
                                   S.hybrid_tau(d, np.array([m["row"] for m in d["meta"] if m["pool"]])))}
print("\ngain by the hybrid's own action (points of stake, over the group's buys):")
for nm, kk in (("hybrid sold at g+30", k30), ("hybrid held to g+300", k300)):
    g = [r for r in pool if hyb[meta[r["mint"]]["row"]] == kk]
    dd = np.array([r["ret"] - r["ref"] for r in g])
    ss = np.array([r["s"] for r in g])
    print(f"  {nm}: n {len(g)}, gain {dd.mean():+.2f} (median {np.median(dd):+.2f}), stakes {dd.sum() / 100:+.1f}; "
          f"the policy's sale time quartiles g+{np.quantile(ss, .25):.0f}/{np.median(ss):.0f}/"
          f"{np.quantile(ss, .75):.0f}; policy mean {np.mean([r['ret'] for r in g]):+.2f} vs hybrid "
          f"{np.mean([r['ref'] for r in g]):+.2f}; policy median {np.median([r['ret'] for r in g]):+.2f} vs "
          f"{np.median([r['ref'] for r in g]):+.2f}")
print("\nby the policy's sale time:")
for a, b in ((0, 30), (30, 60), (60, 120), (120, 200), (200, 280), (280, 340), (340, 900)):
    g = [r for r in pool if a < r["s"] <= b]
    if g:
        dd = np.array([r["ret"] - r["ref"] for r in g])
        print(f"  g+{a}-{b}: n {len(g)} ({len(g) / len(pool):.0%}), gain {dd.mean():+.2f}, median "
              f"{np.median(dd):+.2f}, policy mean ret {np.mean([r['ret'] for r in g]):+.2f}")
print("\nthe 8 biggest differences each way (policy ret, hybrid ret, sale time):")
srt = sorted(pool, key=lambda r: r["ret"] - r["ref"])
for r in srt[:8] + srt[-8:]:
    print(f"  {r['day']} {r['ret']:+8.1f} vs {r['ref']:+8.1f}  g+{r['s']:.0f}")
print("\nthe shape: who is sold when (test paths, walked forward). At each time, of the coins still held:")
rws = np.array(sorted(taus))
tau = np.array([taus[r] for r in rws])
X = d["X"][rws]
for s in (10, 30, 60, 90, 120, 180, 240, 270, 300, 320):
    k = S.k_of(s)
    alive = tau >= k
    sold = tau == k
    soon = (tau >= k) & (tau < k + 6)
    keep = tau >= k + 6

    def mm(m, f):
        return np.nanmedian(X[m, k, F[f]]) if m.any() else np.nan
    print(f"  g+{s:>3}: held {alive.mean():.0%}; sold in the next 30 s {soon.sum() / max(alive.sum(), 1):.0%}; "
          f"sold vs kept medians: price/G {np.exp(mm(soon, 'lx')):.2f} vs {np.exp(mm(keep, 'lx')):.2f}, "
          f"30 s move {100 * mm(soon, 'mom30'):+.1f}% vs {100 * mm(keep, 'mom30'):+.1f}%, off the high "
          f"{100 * mm(soon, 'ldd'):.0f}% vs {100 * mm(keep, 'ldd'):.0f}%, sells 30 s {mm(soon, 'sell30'):.1f} vs "
          f"{mm(keep, 'sell30'):.1f} SOL, buys 30 s {mm(soon, 'buy30'):.1f} vs {mm(keep, 'buy30'):.1f}, agent "
          f"since {mm(soon, 'ag_since'):.0f} vs {mm(keep, 'ag_since'):.0f} s")
names = S.SMALL + ["lx^2", "(lx-0.3)+", "lx*ag_left"]
print("\nridge weights (standardised, the last fold's fit), averaged over time blocks: + = wait, - = sell")
c = coefs[-1]
for a, b in ((5, 60), (60, 150), (150, 250), (250, 330), (330, 600)):
    ks = [k for k in c if a <= GRID[k] < b]
    w = np.mean([c[k] for k in ks], 0)
    print(f"  g+{a}-{b}: " + ", ".join(f"{n} {x * 100:+.1f}" for n, x in sorted(zip(names, w), key=lambda z: -abs(z[1]))[:7]))
