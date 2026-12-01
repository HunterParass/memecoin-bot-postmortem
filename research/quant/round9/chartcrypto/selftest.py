"""Self-tests on synthetic data only (PLAN.md section 10, step 3). Usage: python -I selftest.py"""
import hashlib
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)                      # -I leaves the script's folder off the path; this folder is ours
import analysis as A  # noqa: E402
import common as C  # noqa: E402
import patterns as P  # noqa: E402

rng = np.random.default_rng(0)
fails = []


def check(name, cond):
    print(("ok   " if cond else "FAIL ") + name)
    if not cond:
        fails.append(name)


# 1. the kernel slope against finite differences of the Nadaraya-Watson fit
def nw(w, t, h):
    k = np.exp(-0.5 * ((t - np.arange(P.WIN)) / h) ** 2)
    return (k * w).sum() / k.sum()


w = 100 * np.exp(np.cumsum(rng.normal(0, 0.03, P.WIN)))
for h in (1.0, P.H_FIXED, 3.0):
    s, ds = P.fit_ops(h)
    fit = s @ w
    slope = ds @ w
    num = np.array([(nw(w, t + 1e-5, h) - nw(w, t - 1e-5, h)) / 2e-5 for t in range(P.WIN)])
    check(f"fit matches NW at h={h}", np.allclose(fit, [nw(w, t, h) for t in range(P.WIN)]))
    check(f"slope matches finite differences at h={h}", np.allclose(slope, num, rtol=1e-4, atol=1e-6))


# 2. the pattern rules on hand-made extrema (kernel bar, is_max, price bar, price); last one on bar L-1 = 34
def ex(prices, first_max, bars=(10, 16, 22, 28, 34)):
    return [(b, (j % 2 == 0) == first_max, b, p) for j, (b, p) in enumerate(zip(bars, prices))]


check("HS", "HS" in P.classify(ex([100, 95, 110, 95.5, 101], True))[0])
check("not HS: shoulders 4% apart", "HS" not in P.classify(ex([100, 95, 110, 95.5, 104], True))[0])
check("IHS", "IHS" in P.classify(ex([100, 105, 90, 105.5, 99], False))[0])
check("BTOP", "BTOP" in P.classify(ex([100, 95, 104, 92, 108], True))[0])
check("BBOT", "BBOT" in P.classify(ex([100, 105, 96, 108, 92], False))[0])
check("TTOP", "TTOP" in P.classify(ex([110, 90, 106, 94, 102], True))[0])
check("TBOT", "TBOT" in P.classify(ex([90, 110, 94, 106, 98], False))[0])
check("RTOP", "RTOP" in P.classify(ex([100, 95, 100.5, 95.3, 99.8], True))[0])
check("RBOT", "RBOT" in P.classify(ex([95, 100, 95.3, 100.5, 94.9], False))[0])
check("not RTOP: a top 1.5% off", "RTOP" not in P.classify(ex([100, 95, 101.6, 95.3, 99.8], True))[0])
dt = [(2, True, 2, 100.0), (12, False, 12, 90.0), (20, True, 20, 96.0), (27, False, 27, 91.0), (34, True, 34, 100.8)]
check("DTOP", "DTOP" in P.classify(dt)[0])
dt2 = [(14, True, 14, 100.0), (20, False, 20, 90.0), (27, True, 27, 96.0), (30, False, 30, 91.0), (34, True, 34, 100.8)]
check("not DTOP: tops only 20 bars apart", "DTOP" not in P.classify(dt2)[0])
check("no pattern if the last extremum is not on bar 34",
      P.classify(ex([100, 95, 110, 95.5, 101], True, bars=(9, 15, 21, 27, 33)))[0] == [])

# 3. detection finds a planted head-and-shoulders in a smooth series
x = np.arange(P.WIN, dtype=float)
bumps = [(6.4, 6.0), (14.4, 12.0), (22.4, 6.0)]
base = 100 + sum(a * np.exp(-0.5 * ((x - c) / 2.2) ** 2) for c, a in bumps)
shift = 34 - 22
series = np.concatenate([np.full(shift, 100.0), base])[:P.WIN]
recs, _ = P.detect(np.concatenate([np.full(5, 100.0), series, np.full(5, 100.0)]))
check("planted HS is detected", any(r["pattern"] == "HS" for r in recs))


# 4. trade and portfolio accounting on a fake panel
class Fake:
    freq = "1d"

    def __init__(self, close, member=None):
        self.close = np.array(close, dtype=float)
        self.ret = np.full_like(self.close, np.nan)
        self.ret[:, 1:] = self.close[:, 1:] / self.close[:, :-1] - 1
        self.adv = np.full_like(self.close, 200e6)
        self.member = np.ones_like(self.close, dtype=bool) if member is None else member


fk = Fake([[100, 110, 121, 121, 100], [50, 50, 55, 60, 60]])
tr = A.make_trades(fk, [(0, 0, 1, "IHS"), (0, 1, 1, "IHS"), (1, 1, -1, "HS")], 2, 0, 4, borrow=0.0)
check("one position per coin: the overlapping signal is skipped", len(tr) == 2)
cost = C.FEE + 0.0002
check("long trade net = 21% - 2 x cost", abs(tr[0]["net"] - (0.21 - 2 * cost)) < 1e-12)
check("short trade net = -(60/50 - 1) - 2 x cost", abs(tr[1]["net"] - (-0.2 - 2 * cost)) < 1e-12)
pr, cnt = A.portfolio(fk, tr, 0, 4)
exp1 = 0.10 - cost                                    # bar 1: only the long trade (entered at bar 0)
exp2 = ((0.10 - cost) + (-0.10 - cost)) / 2           # bar 2: long +10% exit cost, short -10% entry cost
check("portfolio bar 1", abs(pr[1] - exp1) < 1e-12)
check("portfolio bar 2 averages open positions", abs(pr[2] - exp2) < 1e-12)
check("portfolio counts", list(cnt) == [0, 1, 2, 1, 0])

# 5. random placement: no overlap, inside the eligible bars, roughly uniform
e = np.concatenate([np.arange(10, 200), np.arange(300, 400)])
ent = A.place_entries(e, 6, 10, 2000, rng)
gaps_ok = np.all(np.diff(np.searchsorted(e, ent), axis=1) >= 11)
check("random entries are at least H+1 eligible bars apart", bool(gaps_ok))
check("random entries are eligible bars", bool(np.isin(ent, e).all()))
check("random entries reach both ends", ent.min() <= 12 and ent.max() >= 395)

# 6. the bootstrap: under the null (mean 0), P_centred < 0.05 about 5% of the time
ps = [A.block_bootstrap(rng.normal(0, 1, 500), n_boot=1000, seed=i)[1] for i in range(300)]
share = float(np.mean(np.array(ps) < 0.05))
check(f"bootstrap false-alarm rate near 5% (got {share:.3f})", 0.02 <= share <= 0.09)
mu, pc, pu = A.block_bootstrap(rng.normal(0.3, 1, 500), n_boot=2000, seed=1)
check("bootstrap finds a real mean", pc < 0.01 and pu < 0.01)

# 7. KS against a fixed reference equals scipy's two-sample KS
from scipy import stats  # noqa: E402

a, b = rng.normal(0, 1, 300), rng.normal(0.1, 1, 5000)
d_ref = A.ks_stat_vs_sorted(a[None, :], np.sort(b))[0]
check("KS distance matches scipy", abs(d_ref - stats.ks_2samp(a, b).statistic) < 1e-12)

# 8. eligibility and masking
el = C.eligible_bases(["BTCUSDT", "BTCUPUSDT", "BTCDOWNUSDT", "BULLUSDT", "JUPUSDT", "USDCUSDT", "PNUTUSDT",
                       "ETHUSDT", "SUPERUSDT"])
check("eligibility rules", el == {"BTC", "JUP", "ETH", "SUPER"})
C._MASK_HASHES.add(hashlib.sha256(b"zzqx").hexdigest()[:16])
check("masking by hashed word", C.needs_mask("AZZQXB") and not C.needs_mask("BTC"))

print("ALL OK" if not fails else f"{len(fails)} FAILED: {fails}")
sys.exit(1 if fails else 0)
