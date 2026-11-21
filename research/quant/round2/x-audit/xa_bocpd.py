"""x-hazard's best curve exit (wf_bocpd) rebuilt with x-audit's own code: my loader, my own Bayesian online
changepoint detector (Adams & MacKay 2007), my own hybrid as the reference.

Per buy, a 5-s grid from the entry to the graduation, the 2 h stop or the curve data's end. y_k = net SOL bought on
the curve in the step (trades with ts in (T_{k-1}, T_k], the first step from the entry), clipped at +-15. The
detector: Gaussian steps of known sd 3 with an unknown regime mean (prior N(0, 5^2)), a constant hazard 1/lam, run
lengths up to 120. Alarm when P(a change in the last 6 steps) >= p and the current regime's posterior mean <= -m0.
The first alarm sells on the curve, filled 2 s later (in the pool if the curve completed first). The 16 settings
plus "off" are picked per fold on the earlier weeks."""

from __future__ import annotations

import math
import pickle
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import xa_bar as B  # noqa: E402
import xa_sim as S  # noqa: E402

L, lab = S.L, S.lab
SIG, SIG0, R, RECENT = 3.0, 5.0, 120, 6
SETTINGS = [(lam, p, m0) for lam in (30, 120) for p in (0.5, 0.8) for m0 in (0.5, 1.0, 2.0, 4.0)]


def steps(c):
    e0, g = c["entry_ts"], c["g"]
    end = e0 + 7200.0 if g is None else min(e0 + 7200.0, g)
    if c["t85"] is not None:
        end = min(end, c["t85"] + 245 * 60 - S.LAT)
    n = int(math.floor((end - e0 - 1e-9) / 5.0))
    if n < 1 or not len(c["cts"]):
        return None, None
    T = e0 + 5.0 * np.arange(1, n + 1)
    cts, csol, cbuy = c["cts"], c["csol"], c["cbuy"]
    signed = np.where(cbuy, csol, -csol)
    cum = np.concatenate([[0.0], np.cumsum(signed)])
    i0 = int(np.searchsorted(cts, e0, side="right"))
    idx = np.searchsorted(cts, T, side="right")
    net = cum[idx] - cum[i0]
    y = np.diff(np.concatenate([[0.0], net]))
    return T, np.clip(y, -15, 15)


def detector(y, lam):
    """(P(run length < RECENT), the posterior mean of the current regime) after each step."""
    H = 1.0 / lam
    w = np.zeros(R + 1)
    w[0] = 1.0
    s = np.zeros(R + 1)     # sum of the regime's steps by run length
    n = np.zeros(R + 1)
    pr, mu_now = np.empty(len(y)), np.empty(len(y))
    for k, x in enumerate(y):
        prec = 1 / SIG0 ** 2 + n / SIG ** 2
        m = (s / SIG ** 2) / prec
        v = SIG ** 2 + 1 / prec
        pred = np.exp(-0.5 * (x - m) ** 2 / v) / np.sqrt(v)
        joint = w * pred
        nw = np.zeros(R + 1)
        nw[0] = joint.sum() * H
        nw[1:] = joint[:-1] * (1 - H)
        nw[R] += joint[R] * (1 - H)
        tot = nw.sum()
        w = nw / tot if tot > 0 else np.eye(1, R + 1)[0]
        ns, nn = np.empty(R + 1), np.empty(R + 1)
        ns[0], nn[0] = x, 1.0
        ns[1:], nn[1:] = s[:-1] + x, n[:-1] + 1
        ns[R], nn[R] = s[R] + x, n[R] + 1
        s, n = ns, nn
        prec = 1 / SIG0 ** 2 + n / SIG ** 2
        pr[k] = w[:RECENT].sum()
        mu_now[k] = float((w * (s / SIG ** 2) / prec).sum())
    return pr, mu_now


def sale(c, d):
    t = d + S.LAT
    ent = c["entry_px"]
    if c["g"] is not None and t >= c["g"]:
        if not len(c["pts"]):
            return None
        p = S.last_at(c["pts"], c["ppx"], t)     # no first-swap fallback: unpriced if no swap yet
        return None if p is None else S.net(ent, p, "amm")
    p = S.last_at(c["cts"], c["cpx"], t)
    return None if p is None else S.net(ent, p, "curve")


def table():
    f = L.CACHE / "bocpd_v1.pkl"
    if f.exists():
        return pickle.loads(f.read_bytes())
    coins = L.all_coins()
    ref, _ = S.run(coins)
    rb = {r["mint"]: r["ret"] for r in ref}
    out = {}
    for c in coins:
        if c["mint"] not in rb:
            continue
        T, y = steps(c)
        row = {"day": c["day"], "ref": rb[c["mint"]], "ng": c["g"] is None}
        if T is not None:
            for lam in (30, 120):
                pr, mu = detector(y, lam)
                for (lm, p, m0) in SETTINGS:
                    if lm != lam:
                        continue
                    hit = np.where((pr >= p) & (mu <= -m0))[0]
                    r = None
                    for k in hit:
                        r = sale(c, float(T[k]))
                        if r is not None:
                            break
                    row[(lm, p, m0)] = r
        out[c["mint"]] = row
    f.write_bytes(pickle.dumps(out))
    return out


def main():
    tab = table()
    ms = sorted(tab)
    wk = {m: B.week_of(tab[m]["day"]) for m in ms}

    def val(m, s):
        r = tab[m].get(s) if s != "off" else None
        return tab[m]["ref"] if r is None else r

    picks, cand = {}, []
    for w in B.FOLDS:
        best = max(["off"] + SETTINGS, key=lambda s: np.mean([val(m, s) - tab[m]["ref"] for m in ms if wk[m] < w]))
        picks[w] = best
        cand += [{"mint": m, "day": tab[m]["day"], "ret": val(m, best)} for m in ms if wk[m] == w]
    ref = [{"mint": m, "day": tab[m]["day"], "ret": tab[m]["ref"]} for m in ms]
    print("picks", picks)
    p = B.paired(cand, ref)
    print(B.line("x-audit's rebuild of wf_bocpd (16 settings + off)", p, 16))
    fired = [r for r in cand if B.week_of(r["day"]) in B.FOLDS and r["ret"] != tab[r["mint"]]["ref"]]
    print("fired", len(fired), "of which never-grads", sum(tab[r["mint"]]["ng"] for r in fired))
    for s in SETTINGS:
        q = B.paired([{"mint": m, "day": tab[m]["day"], "ret": val(m, s)} for m in ms], ref)
        print(f"  fixed {s}: gain {q['gain']:+.2f} (90% {q['lo']:+.2f} to {q['hi']:+.2f}), folds {q['folds_up']}/8")


if __name__ == "__main__":
    main()
