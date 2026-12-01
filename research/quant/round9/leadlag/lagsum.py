"""Accumulate the lead-lag sufficient statistics over months and summarise them by year (PLAN.md section 3)."""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script dir
import engine as E  # noqa: E402


class Acc:
    def __init__(self, step):
        self.step = step
        self.lags = E.LAGS_X if step == 1 else E.LAGS_X5
        self.nl = E.NL if step == 1 else E.NL5
        self.d = {}

    def add(self, year, syms, res):
        for j, s in enumerate(syms):
            if res["n"][j] <= 0:
                continue
            k = (year, s)
            if k not in self.d:
                self.d[k] = {x: np.zeros_like(res[x][j]) for x in ("n", "xx", "xy", "yy", "cc")}
            for x in ("n", "xx", "xy", "yy", "cc"):
                self.d[k][x] = self.d[k][x] + res[x][j]

    def metrics(self, st):
        nl, step = self.nl, self.step
        try:
            b = np.linalg.solve(st["xx"], st["xy"])
        except np.linalg.LinAlgError:
            return None
        bb = b[1:nl + 2]  # b_0..b_nl
        tot = bb.sum()
        cum = np.cumsum(bb)
        out = {"b": bb.round(4).tolist(), "b0": float(bb[0]), "total": float(tot)}
        out["L5"] = float(bb[1:6].sum()) if step == 1 else float(bb[1:2].sum())
        out["lagged_share"] = float(bb[1:].sum() / tot) if tot > 0 else None
        for q in (0.9, 0.99):
            hit = np.nonzero(cum >= q * tot)[0] if tot > 0 else []
            out[f"lag{int(q * 100)}_min"] = int(hit[0]) * step if len(hit) else None
        cc = st["cc"]
        rho = []
        for i in range(len(self.lags)):
            n, sa, sb, saa, sbb, sab = cc[i]
            va, vb = saa / n - (sa / n) ** 2, sbb / n - (sb / n) ** 2
            rho.append(float((sab / n - sa / n * sb / n) / np.sqrt(va * vb)) if va > 0 and vb > 0 else None)
        out["rho"] = dict(zip([str(k) for k in self.lags], rho))
        r1 = out["rho"]["1"]
        out["pred_r2_next_bar"] = r1 * r1 if r1 is not None else None
        out["n_bars"] = int(st["n"])
        return out

    def per_symbol(self):
        pooled = {}
        for (y, s), st in self.d.items():
            p = pooled.setdefault(s, {x: 0 for x in st})
            for x in st:
                p[x] = p[x] + st[x]
        return {s: self.metrics(st) or {"L5": None} for s, st in pooled.items()}


def summarise(acc):
    """By year: the median across the year's altcoins of each measure, the pooled regression across them, and the
    number of altcoins."""
    years = sorted({y for y, _ in acc.d})
    out = {}
    for y in years:
        ms = {s: acc.metrics(st) for (yy, s), st in acc.d.items() if yy == y}
        ms = {s: v for s, v in ms.items() if v is not None}
        pooled = None
        for (yy, s), st in acc.d.items():
            if yy == y:
                pooled = {x: st[x].copy() for x in st} if pooled is None else {x: pooled[x] + st[x] for x in st}
        med = {}
        for key in ("b0", "total", "L5", "lagged_share", "lag90_min", "lag99_min", "pred_r2_next_bar"):
            v = [m[key] for m in ms.values() if m.get(key) is not None]
            med[key] = float(np.median(v)) if v else None
        med["rho"] = {k: float(np.median([m["rho"][k] for m in ms.values() if m["rho"][k] is not None]))
                      for k in (str(x) for x in acc.lags)}
        out[y] = {"n_altcoins": len(ms), "median": med, "pooled": acc.metrics(pooled) if pooled else None}
    return out
