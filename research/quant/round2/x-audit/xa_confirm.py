"""x-entry's F4 "confirmation" entries rebuilt with x-audit's own code on the look's universe: after the look, buy at
the first 5-s scan (k >= 1, within k_h scans) whose visible trades (ts <= scan - 1 s) show net30 >= X SOL or a 30 s
move >= Y; 'buy' buys at the deadline scan if none did, 'skip' buys nothing. Filled at the curve 2 s after the scan
(missed if the curve completed first: 0), sold by my own hybrid (agent-timed sale, 2 h stop from the fill), paired
with the look's own buy. The walk-forward picks one of the 16 per fold on the earlier weeks.

The gain is split into its two parts: the timing on the coins it buys (its result minus the look's) and the skip
(minus the look's result on the coins it doesn't buy), and the skip part is set against random skips of the same
number of coins a day."""

from __future__ import annotations

import pickle
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import xa_bar as B  # noqa: E402
import xa_entry as E  # noqa: E402
import xa_lookuni as U  # noqa: E402

LAG, POLL = 1.0, 5.0


def state(c, p, w=30.0):
    cts, cpx = c["cts"], c["cpx"]
    i = int(np.searchsorted(cts, p - LAG, side="right"))
    if i == 0:
        return None
    j = int(np.searchsorted(cts, p - LAG - w, side="right"))
    s, b = c["csol"][j:i], c["cbuy"][j:i]
    net = float(s[b].sum() - s[~b].sum())
    x0 = cpx[j - 1] if j >= 1 else cpx[i - 1]
    return net, float(cpx[i - 1] / x0 - 1)


VARIANTS = [(kind, thr, kh, fb) for kind, thr in (("net", 1.0), ("net", 3.0), ("mom", 0.01), ("mom", 0.03))
            for kh in (6, 24) for fb in ("buy", "skip")]


def policy(c, kind, thr, kh, fb):
    """(k bought or None, ret or 0.0 if missed / skipped, None if unpriced)."""
    for k in range(1, kh + 1):
        p = c["look_ts"] + POLL * k
        if c["g"] is not None and c["g"] + LAG <= p:
            return None, 0.0     # the curve completed: the coin is gone
        st = state(c, p)
        if st is None:
            continue
        ok = st[0] >= thr if kind == "net" else st[1] >= thr
        if ok or (k == kh and fb == "buy"):
            r = E.ret_after(c, p)
            return k, (0.0 if r == "missed" else r)
    return None, 0.0


def main():
    f = U.L.CACHE / "confirm_v1.pkl"
    cs = U.coins(U.universe())
    for c in cs:
        if "csol" not in c:
            pass
    if f.exists():
        tab = pickle.loads(f.read_bytes())
    else:
        tab = {}
        for c in cs:
            r0 = E.ret_after(c, c["look_ts"])
            if not isinstance(r0, float):
                continue
            tab[c["mint"]] = {"day": c["day"], "ref": r0, "elig": c["elig"],
                              **{v: policy(c, *v) for v in VARIANTS}}
        f.write_bytes(pickle.dumps(tab))
    ms = sorted(tab)
    wk = {m: B.week_of(tab[m]["day"]) for m in ms}
    ref = [{"mint": m, "day": tab[m]["day"], "ret": tab[m]["ref"]} for m in ms]

    def rows(v, sel):
        return [{"mint": m, "day": tab[m]["day"], "ret": tab[m][v][1]} for m in sel if tab[m][v][1] is not None]

    for v in VARIANTS:
        p = B.paired(rows(v, ms), ref)
        print(f"{v}: gain {p['gain']:+.2f} (90% {p['lo']:+.2f} to {p['hi']:+.2f}), folds {p['folds_up']}/8, "
              f"bought {np.mean([tab[m][v][0] is not None and tab[m][v][1] != 0.0 for m in ms]):.0%}")
    # walk-forward by mean paired gain on the earlier weeks
    cand, picks = [], {}
    for w in B.FOLDS:
        best = max(VARIANTS, key=lambda v: np.mean([tab[m][v][1] - tab[m]["ref"] for m in ms
                                                    if wk[m] < w and tab[m][v][1] is not None]))
        picks[w] = best
        cand += [{"mint": m, "day": tab[m]["day"], "ret": tab[m][best][1], "k": tab[m][best][0]}
                 for m in ms if wk[m] == w and tab[m][best][1] is not None]
    print("picks", picks)
    p = B.paired(cand, ref)
    print(B.line("x-audit WF of F4 confirmation (16 variants), look universe", p, 16))
    # the two parts of the gain
    rb = {m: tab[m]["ref"] for m in ms}
    oos = [r for r in cand if B.week_of(r["day"]) in B.FOLDS]
    bought = [r for r in oos if r["k"] is not None and r["ret"] != 0.0]
    skipped = [r for r in oos if not (r["k"] is not None and r["ret"] != 0.0)]
    n = len(oos)
    timing = sum(r["ret"] - rb[r["mint"]] for r in bought) / n
    skip = sum(-rb[r["mint"]] for r in skipped) / n
    print(f"OOS {n} buys: bought {len(bought)} ({len(bought) / n:.0%}); timing part {timing:+.2f}, skip part "
          f"{skip:+.2f} a buy")
    # the skip part against random skips of the same number of coins a day
    rng = np.random.default_rng(3)
    by: dict = {}
    for r in oos:
        by.setdefault(r["day"], []).append(r)
    null = []
    for _ in range(2000):
        s = 0.0
        for d, rs in by.items():
            k = sum(1 for r in rs if r in skipped)
            if k:
                idx = rng.choice(len(rs), k, replace=False)
                s += sum(-rb[rs[i]["mint"]] for i in idx)
        null.append(s / n)
    null = np.array(null)
    print(f"random skips of the same count a day: mean {null.mean():+.2f}, 95th {np.quantile(null, .95):+.2f}; "
          f"P(null >= the skip part) {np.mean(null >= skip):.3f}")
    print(f"the gain less the random skip's mean: {p['gain'] - null.mean():+.2f}")
    # eligible vs not, for the same walk-forward
    for name, keep in (("eligible", True), ("not eligible", False)):
        sub = [r for r in cand if tab[r["mint"]]["elig"] == keep]
        q = B.paired(sub, [x for x in ref if tab[x["mint"]]["elig"] == keep])
        print(f"  {name}: gain {q['gain']:+.2f} (90% {q['lo']:+.2f} to {q['hi']:+.2f}), folds {q['folds_up']}/8")


if __name__ == "__main__":
    main()
