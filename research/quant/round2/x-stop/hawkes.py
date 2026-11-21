"""x-stop (optional part): a self-exciting (Hawkes) model of the pool's buy flow, in 1-second bins.

    lambda_t = mu + n * sum_{s<t} beta * exp(-beta * (t - s)) * N_s        (N_s: buys in second s, the agent's
                                                                            own flagged buys left out)
n is the branching ratio (the share of buys set off by earlier buys), log(2)/beta the half-life. (mu, n) by
Poisson maximum likelihood for each beta on a grid, pooled over the training weeks' coins, seconds g+0..330.
Then, walked forward: does the fitted intensity forecast (a) the next 30 s of buys, (b) the price's next move?
"""
import numpy as np
from scipy.optimize import minimize
from scipy.signal import lfilter

import xstop as S
from xload import coins
from xpanel import GRID, build

T = 330
d = build()
cs = {c["mint"]: c for c in coins()}
pm = [m for m in d["meta"] if m["pool"]]
N = np.zeros((len(pm), T))          # buys a second, without the agent's flagged buys
NS = np.zeros((len(pm), T))         # sells a second
for i, m in enumerate(pm):
    c = cs[m["mint"]]
    sec = np.floor(c["pts"] - c["g"]).astype(int)
    ok = (sec >= 0) & (sec < T)
    b = ok & c["pbuy"] & ~c["pagent"]
    np.add.at(N[i], sec[b], 1)
    np.add.at(NS[i], sec[ok & ~c["pbuy"]], 1)
print("coins", len(pm), "non-agent buys a coin in g+0..330: mean", N.sum(1).mean().round(1), "median",
      np.median(N.sum(1)), "; sells mean", NS.sum(1).mean().round(1))
# the flow's own shape: where is the buy flow's peak?
prof = N.mean(0)
print("mean buys a second by time: " + ", ".join(f"g+{a}-{b}: {prof[a:b].mean():.2f}" for a, b in (
    (0, 5), (5, 15), (15, 30), (30, 60), (60, 120), (120, 240), (240, 330))))
peak = np.array([np.argmax(np.convolve(x, np.ones(10), "valid")) for x in N])
print("the busiest 10 s of each coin starts at (quartiles): g+", np.quantile(peak, [0.25, 0.5, 0.75]),
      f"; within the first 30 s on {np.mean(peak < 30):.0%}")


def excite(Nm, beta):
    """sum_{s<t} beta exp(-beta (t-s)) N_s for each second t (strictly earlier seconds)."""
    a = np.exp(-beta)
    prev = np.concatenate([np.zeros((len(Nm), 1)), Nm[:, :-1]], 1)
    return lfilter([beta * a], [1.0, -a], prev, axis=1) / a * a   # e_t = a * e_{t-1} + beta * a * N_{t-1}


def fit(Nm):
    best = None
    for hl in (1, 2, 4, 8, 15, 30, 60):
        beta = np.log(2) / hl
        E = excite(Nm, beta)

        def nll(p):
            mu, n = np.exp(p[0]), np.exp(p[1])
            lam = mu + n * E
            return (lam - Nm * np.log(lam)).sum() / Nm.size
        r = minimize(nll, [np.log(0.3), np.log(0.5)], method="Nelder-Mead")
        if best is None or r.fun < best[0]:
            best = (r.fun, np.exp(r.x[0]), np.exp(r.x[1]), hl)
    return best


rows = np.array([m["row"] for m in pm])
weeks = np.array([m["week"] for m in pm])
allp, ally30, alln30, allnaive, allr30, allr120 = [], [], [], [], [], []
print("\nwalk-forward fits (earlier weeks only): mu a second, branching ratio n, half-life")
for w in S.folds(d):
    tr, te = weeks < w, weeks == w
    _, mu, n, hl = fit(N[tr])
    print(f"  {w}: mu {mu:.3f}, n {n:.2f}, half-life {hl} s")
    beta = np.log(2) / hl
    E = excite(N[te], beta)
    for s in range(30, 300, 15):
        lam = mu + n * E[:, s]
        # expected buys in the next 30 s under the model: the baseline plus the excitation's decay, compounded
        # by the branching (the mean-field forecast)
        k = beta * (1 - n)
        fc = mu / (1 - n) * 30 + (lam - mu / (1 - n)) * (1 - np.exp(-k * 30)) / k if n < 1 else lam * 30
        allp.append(fc)
        alln30.append(N[te][:, s:s + 30].sum(1))
        allnaive.append(N[te][:, s - 30:s].sum(1))
        kk = S.k_of(s)
        r = rows[te]
        allr30.append(d["fill"][r, kk + 6] / d["px"][r, kk] - 1)
        allr120.append(d["fill"][r, kk + 24] / d["px"][r, kk] - 1)
p, y, nv, r30, r120 = map(np.concatenate, (allp, alln30, allnaive, allr30, allr120))


def r2(y, f):
    return 1 - np.sum((y - f) ** 2) / np.sum((y - y.mean()) ** 2)


print(f"\nforecasting the next 30 s of buys, out of sample: Hawkes R2 {r2(y, p):+.3f}; the plain last-30-s count "
      f"R2 {r2(y, nv):+.3f}; correlation {np.corrcoef(y, p)[0, 1]:.2f} vs {np.corrcoef(y, nv)[0, 1]:.2f}")
ok = np.isfinite(r30) & np.isfinite(r120)
b = np.digitize(p[ok], np.quantile(p[ok], [0.2, 0.4, 0.6, 0.8]))
print("the price's next move by the Hawkes forecast's fifth (quiet to hot): 30 s mean % "
      + " ".join(f"{100 * r30[ok][b == i].mean():+.2f}" for i in range(5)) + " | 120 s mean % "
      + " ".join(f"{100 * r120[ok][b == i].mean():+.2f}" for i in range(5)) + " | 120 s median % "
      + " ".join(f"{100 * np.median(r120[ok][b == i]):+.2f}" for i in range(5)))
print(f"correlation of the forecast with the 30 s move {np.corrcoef(p[ok], r30[ok])[0, 1]:+.3f}, with the 120 s "
      f"move {np.corrcoef(p[ok], r120[ok])[0, 1]:+.3f}")
