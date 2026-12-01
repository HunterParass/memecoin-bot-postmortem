"""The options-implied (risk-neutral) probability that BTC ends above a threshold, from Deribit trades (PLAN.md s. 5).

    python -I options.py check --deribit <scratch>/deribit      # method check of the forward (calls vs puts)

Library use: `Deribit(folder)` loads every saved trade; `.prob(t, T, K)` gives P(S_T > K) at decision time t (unix s)
for a payoff at T, with K in Deribit-index dollars, and diagnostics.
"""
import argparse
import glob
import math
import os
import sys
from datetime import datetime, timezone

import numpy as np
import pandas as pd
from scipy.optimize import brentq
from scipy.stats import norm

YEAR = 365.0 * 86400
MON = {m: i + 1 for i, m in enumerate(["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV",
                                       "DEC"])}


def black(F, K, s, tau, call):
    if s <= 0 or tau <= 0:
        return max(F - K, 0.0) if call else max(K - F, 0.0)
    sd = s * math.sqrt(tau)
    d1 = (math.log(F / K) + 0.5 * sd * sd) / sd
    d2 = d1 - sd
    if call:
        return F * norm.cdf(d1) - K * norm.cdf(d2)
    return K * norm.cdf(-d2) - F * norm.cdf(-d1)


def parse_instrument(name):
    """BTC-13JUN25-105000-C -> (expiry unix s at 08:00 UTC, strike, is_call)."""
    _, d, k, cp = name.split("-")
    day, mon, yy = int(d[:-5]), MON[d[-5:-2]], int(d[-2:])
    exp = datetime(2000 + yy, mon, day, 8, tzinfo=timezone.utc).timestamp()
    return exp, float(k), cp == "C"


class Deribit:
    def __init__(self, folder, convention="index", legacy=False):
        parts = []
        for p in sorted(glob.glob(os.path.join(folder, "*.csv.gz"))):
            try:
                parts.append(pd.read_csv(p))
            except (pd.errors.EmptyDataError, ValueError):
                continue
        df = pd.concat(parts, ignore_index=True).drop_duplicates("trade_id")
        df = df[(df["iv"] > 0) & (df["price"] > 0) & (df["index"] > 0)]
        meta = {n: parse_instrument(n) for n in df["instrument"].unique()}
        df["exp"] = df["instrument"].map(lambda n: meta[n][0])
        df["K"] = df["instrument"].map(lambda n: meta[n][1])
        df["call"] = df["instrument"].map(lambda n: meta[n][2])
        df["t"] = df["ts"] / 1000.0
        df = df.sort_values("t").reset_index(drop=True)
        self.t = df["t"].to_numpy()
        self.exp = df["exp"].to_numpy()
        self.K = df["K"].to_numpy()
        self.call = df["call"].to_numpy()
        self.price = df["price"].to_numpy()
        self.iv = df["iv"].to_numpy() / 100.0
        self.index = df["index"].to_numpy()
        self.convention = convention
        self.legacy = legacy   # the first build's forward (PLAN.md amendment of Dec 1 ~04:35), kept for comparison
        self._cache = {}

    def window(self, t, half):
        i0, i1 = np.searchsorted(self.t, [t - half, t + half])
        return slice(i0, i1)

    def spot(self, t):
        for half in (300, 1800):
            sl = self.window(t, half)
            if sl.stop > sl.start:
                return float(np.median(self.index[sl]))
        return None

    def forward(self, sl, e, t, S, only_call=None):
        """Median forward basis (F / index - 1) of expiry e, each near-the-money trade's forward solved from its own
        price and IV (Black-76; the option's coin price times the trade's index price is its dollar value, Deribit's
        coin-margined convention) and divided by that trade's own index price. None if absent or implausible."""
        lk = np.abs(np.log(self.K[sl] / self.index[sl]))
        m = (self.exp[sl] == e) & (lk < 0.05) & (self.price[sl] >= 0.0005)
        if only_call is not None:
            m &= self.call[sl] == only_call
        idx = np.nonzero(m)[0]
        idx = idx[np.argsort(lk[idx])][:200] + sl.start
        out = []
        for i in idx:
            ix = self.index[i]
            usd = self.price[i] * (ix if self.convention == "index" else 1.0)
            K, s, c = self.K[i], self.iv[i], bool(self.call[i])
            tau = (e - self.t[i]) / YEAR

            def f(F):
                v = black(F, K, s, tau, c)
                return v - (usd if self.convention == "index" else self.price[i] * F)
            try:
                out.append(brentq(f, 0.7 * ix, 1.3 * ix, xtol=1e-7 * ix) / ix - 1)
            except ValueError:
                continue
        if not out:
            return None
        b = float(np.median(out))
        return b if abs(b) <= 0.003 + 0.5 * (e - t) / YEAR else None

    def legacy_forward(self, sl, e, t, S):
        """The first build's forward, kept only to show results as first built: the median of the first 60
        near-the-money trades' solved forwards, compared with the index at t (wrong when BTC moved in the hour)."""
        m = (self.exp[sl] == e) & (np.abs(np.log(self.K[sl] / S)) < 0.15) & (self.price[sl] >= 0.0005)
        out = []
        tau = (e - t) / YEAR
        for i in (np.nonzero(m)[0] + sl.start)[:60]:
            K, s, c, usd = self.K[i], self.iv[i], bool(self.call[i]), self.price[i] * self.index[i]
            try:
                out.append(brentq(lambda F: black(F, K, s, tau, c) - usd, 0.7 * S, 1.3 * S, xtol=1e-6 * S))
            except ValueError:
                continue
        return float(np.median(out)) if out else None

    def smiles(self, t):
        """{expiry: (tau, F, a, b, c, kmin, kmax, n_trades, n_strikes, half)} fitted from trades around t."""
        if t in self._cache:
            return self._cache[t]
        S = self.spot(t)
        res = {}
        if S is None:
            self._cache[t] = (None, res)
            return None, res
        wide = self.window(t, 3600)
        for e in np.unique(self.exp[wide]):
            if e <= t + 600:
                continue
            for half in (1800, 3600):
                sl = self.window(t, half)
                m = self.exp[sl] == e
                if m.sum() >= 5 and len(np.unique(self.K[sl][m])) >= 2:
                    break
            else:
                continue
            tau = (e - t) / YEAR
            Ks, ivs = self.K[sl][m], self.iv[sl][m]
            s0 = float(np.median(ivs)) * math.sqrt(tau)
            if self.legacy:
                F = self.legacy_forward(sl, e, t, S) or S
                ks = np.log(Ks / F)
            else:
                basis = self.forward(sl, e, t, S) or 0.0
                F = S * (1 + basis)
                ks = np.log(Ks / (self.index[sl][m] * (1 + basis)))   # each trade's moneyness at its own index
            keep = np.abs(ks) <= max(4 * s0, 0.01)
            if keep.sum() < 1:
                continue
            g = pd.DataFrame({"k": ks[keep], "iv": ivs[keep], "K": Ks[keep]}).groupby("K").agg(
                k=("k", "first"), iv=("iv", "median"), n=("iv", "size"))
            k, iv, w = g["k"].to_numpy(), g["iv"].to_numpy(), np.sqrt(g["n"].to_numpy())
            a = b = c = 0.0
            if len(k) >= 3:
                X = np.vstack([np.ones_like(k), k, k * k]).T * w[:, None]
                a, b, c = np.linalg.lstsq(X, iv * w, rcond=None)[0]
            if len(k) < 3 or c < 0:
                if len(k) >= 2:
                    X = np.vstack([np.ones_like(k), k]).T * w[:, None]
                    a, b = np.linalg.lstsq(X, iv * w, rcond=None)[0]
                    c = 0.0
                else:
                    a, b, c = float(iv[0]), 0.0, 0.0
            res[float(e)] = (tau, F, float(a), float(b), float(c), float(k.min()), float(k.max()), int(m.sum()),
                             len(k), half)
        self._cache[t] = (S, res)
        return S, res

    @staticmethod
    def _sig(sm, k):
        tau, F, a, b, c, kmin, kmax = sm[:7]
        kk = min(max(k, kmin), kmax)
        s = a + b * kk + c * kk * kk
        ds = (b + 2 * c * kk) if kmin < k < kmax else 0.0
        return s, ds

    def prob(self, t, T, K):
        """P(S_T > K), risk-neutral, at time t; K in Deribit-index dollars. Returns (p or None, diagnostics)."""
        S, sm = self.smiles(t)
        if S is None or not sm:
            return None, {"why": "no trades"}
        tau_s = (T - t) / YEAR
        exps = sorted(sm)
        lo = [e for e in exps if e <= T]
        hi = [e for e in exps if e > T]
        if not hi:
            return None, {"why": "no expiry after T"}
        e2 = hi[0]
        t2, F2 = sm[e2][0], sm[e2][1]
        if lo:
            e1 = lo[-1]
            t1, F1 = sm[e1][0], sm[e1][1]
        else:
            e1, t1, F1 = None, 0.0, S
        al = (tau_s - t1) / (t2 - t1)
        F = F1 + al * (F2 - F1)
        k = math.log(K / F)
        s2, d2s = self._sig(sm[e2], k)
        w2, w2k = s2 * s2 * t2, 2 * s2 * d2s * t2
        if e1 is not None:
            s1, d1s = self._sig(sm[e1], k)
            w1, w1k = s1 * s1 * t1, 2 * s1 * d1s * t1
        else:
            w1 = w1k = 0.0
        w = w1 + al * (w2 - w1)
        wk = w1k + al * (w2k - w1k)
        if w <= 0:
            return None, {"why": "no variance"}
        sw = math.sqrt(w)
        d2 = -k / sw - sw / 2
        p = norm.cdf(d2) - norm.pdf(d2) * wk / (2 * sw)
        diag = {"S": S, "F": F, "k": k, "vol": sw / math.sqrt(tau_s), "e1": e1, "e2": e2,
                "n1": sm[e1][7] if e1 else 0, "n2": sm[e2][7], "extrap": not (sm[e2][5] <= k <= sm[e2][6])}
        if p < -0.02 or p > 1.02:
            return None, dict(diag, why="out of range")
        return min(max(p, 0.0), 1.0), diag


def cmd_check(a):
    """Forward method check: per (time, expiry), the forward solved from calls vs from puts, both conventions."""
    rng = np.random.default_rng(1)
    for conv in ("index", "forward"):
        D = Deribit(a.deribit, conv)
        diffs, basis = [], []
        ts = rng.choice(D.t, size=min(300, len(D.t)), replace=False)
        for t in ts:
            S = D.spot(t)
            sl = D.window(t, 1800)
            for e in np.unique(D.exp[sl])[:4]:
                if e <= t + 3600:
                    continue
                fc = D.forward(sl, e, t, S, only_call=True)
                fp = D.forward(sl, e, t, S, only_call=False)
                if fc is not None and fp is not None:
                    diffs.append(fc - fp)
                    basis.append(((fc + fp) / 2, (e - t) / 86400))
        d = np.array(diffs)
        b = np.array(basis)
        print(conv, "pairs", len(d), "median |basis call - put| %.5f" % np.median(np.abs(d)),
              "p90 %.5f" % np.quantile(np.abs(d), 0.9), "median basis %.5f" % np.median(b[:, 0]),
              "median days %.1f" % np.median(b[:, 1]))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["check"])
    ap.add_argument("--deribit", required=True)
    a = ap.parse_args()
    sys.exit(cmd_check(a))
