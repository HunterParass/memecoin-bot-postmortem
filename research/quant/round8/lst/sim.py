"""The rules of PLAN.md sections 3-6 on the hourly table (build.py), for one period at a time.

Everything is in JitoSOL units: the money starts as 1.0 unit of JitoSOL; `val` is what it is worth in JitoSOL units
each hour, so holding JitoSOL is exactly 1.0 throughout and val - 1 is the extra over holding it.
"""

from __future__ import annotations

import numpy as np

MAJORS = ("JitoSOL", "mSOL", "jupSOL", "bSOL")
CANDS = ("mSOL", "jupSOL", "bSOL")
# delayed-unstake fees, fees.json (read on chain Nov 30 2026)
FEE = {"JitoSOL": 0.001, "mSOL": 0.002, "jupSOL": 0.001, "bSOL": 0.001, "dSOL": 0.001, "hSOL": 0.001,
       "vSOL": 0.001, "bnSOL": 0.001, "JSOL": 0.0038, "pSOL": 0.001, "bbSOL": 0.001, "dfdvSOL": 0.001}
C = 0.0005            # swap fee + slippage a leg at 10 SOL (PLAN section 4)
NET_RT = 0.0001       # 0.001 SOL network cost a round trip on 10 SOL
LOCK_H = 60           # delayed unstake: 2.5 days, no reward meanwhile
MAX_HOLD_H = 30 * 24  # variant 2's time-out
CALM = 0.005         # amendment 2: a reading counts only if SOL moved less than 0.5% since the previous hour
MAX_PREMIUM = 0.003  # amendment 2: and the LST reads no more than 30 bps above its value
GRID = {1: (0.0025, 0.005, 0.01, 0.02, 0.03), 2: (0.0025, 0.005, 0.01, 0.02, 0.03),
        3: (0.001, 0.0025, 0.005, 0.01, 0.02)}


class Data:
    """The hourly table cut to [lo, hi) hours; d = 1 - P / V."""

    def __init__(self, npz: dict, lo: int, hi: int, clean: bool = True):
        h = npz["hours"]
        m = (h >= lo) & (h < hi)
        self.h = h[m]
        self.P = {k[2:]: npz[k][m].copy() for k in npz if k.startswith("P_")}
        self.V = {k[2:]: npz[k][m] for k in npz if k.startswith("V_")}
        self.n = len(self.h)
        self.dropped = {}
        if clean:
            # amendment 2 (PLAN.md): drop readings taken while SOL moved >= CALM in the hour (DefiLlama's LST prices lag
            # SOL's) and readings above value by more than MAX_PREMIUM (impossible: anyone can mint at value)
            sol = npz["SOLUSD"][m]
            r1 = np.full(self.n, np.nan)
            r1[1:] = sol[1:] / sol[:-1] - 1
            calm = np.abs(r1) < CALM
            for n, p in self.P.items():
                bad = ~calm | (1 - p / self.V[n] < -MAX_PREMIUM)
                self.dropped[n] = float((bad & np.isfinite(p)).sum() / max(1, np.isfinite(p).sum()))
                p[bad] = np.nan
        self.d = {n: 1 - self.P[n] / self.V[n] for n in self.P}


def rel(D: Data, x: str, base: str, i: int) -> float:
    return D.d[x][i] - D.d[base][i]


def finite(*xs) -> bool:
    return all(np.isfinite(x) for x in xs)


def v1_trade(D: Data, x: str, e: int) -> tuple[float, int] | None:
    """Swap JitoSOL to x at hour e (2 legs), withdraw stake (fee), wait LOCK_H hours, deposit the SOL into JitoSOL.
    Returns (JitoSOL units after / before, the hour index the money is back)."""
    j = "JitoSOL"
    b = e + LOCK_H
    if b >= D.n or not finite(D.P[j][e], D.P[x][e], D.V[x][e], D.V[j][b]):
        return None
    sol = D.P[j][e] / D.P[x][e] * (1 - C) ** 2 * D.V[x][e] * (1 - FEE[x]) * (1 - NET_RT)
    return sol / D.V[j][b], b


def swap(D: Data, frm: str, to: str, i: int, net: float) -> float | None:
    """Units of `to` for one unit of `frm` at hour i (2 legs through SOL)."""
    if not finite(D.P[frm][i], D.P[to][i]):
        return None
    return D.P[frm][i] / D.P[to][i] * (1 - C) ** 2 * (1 - net)


def mark(D: Data, hold: str, i: int) -> float:
    """What one unit of `hold` is worth in JitoSOL units at hour i: its value less its unstake fee (JitoSOL: 1)."""
    if hold == "JitoSOL":
        return 1.0
    return D.V[hold][i] * (1 - FEE[hold]) / D.V["JitoSOL"][i]


def signal(D: Data, i: int, thr: float, base: str, cands) -> str | None:
    """The candidate whose discount beyond `base` is >= thr at readings i-1 and i (the largest at i)."""
    best, bv = None, -1.0
    for x in cands:
        if x == base:
            continue
        r0, r1 = rel(D, x, base, i - 1), rel(D, x, base, i)
        if np.isfinite(r0) and np.isfinite(r1) and r0 >= thr and r1 >= thr and r1 > bv:
            best, bv = x, r1
    return best


def run(D: Data, variant: int, thr: float) -> dict:
    """One variant at one threshold over the whole of D. Returns val (hourly, JitoSOL units) and the trades."""
    val = np.full(D.n, np.nan)
    trades = []
    q, i = 1.0, 1
    val[0] = 1.0
    if variant == 1:
        while i < D.n - 1:
            val[i] = q
            x = signal(D, i, thr, "JitoSOL", CANDS)
            if x is None:
                i += 1
                continue
            e = i + 1
            res = v1_trade(D, x, e)
            if res is None:
                i += 1
                continue
            ratio, b = res
            sol = q * ratio * D.V["JitoSOL"][b]
            for k in range(e, b):
                val[k] = sol / D.V["JitoSOL"][k] if np.isfinite(D.V["JitoSOL"][k]) else np.nan
            trades.append({"x": x, "e": e, "b": b, "r": ratio - 1, "rel_at_fill": rel(D, x, "JitoSOL", e)})
            q *= ratio
            i = b
        val[i:] = q
    elif variant == 2:
        while i < D.n - 1:
            val[i] = q
            x = signal(D, i, thr, "JitoSOL", CANDS)
            u = swap(D, "JitoSOL", x, i + 1, NET_RT / 2) if x else None
            if u is None or not np.isfinite(D.V[x][i + 1]):
                i += 1
                continue
            e = i + 1
            units = q * u
            k = e
            out = None
            while k < D.n - 1:
                val[k] = units * mark(D, x, k) if np.isfinite(D.V[x][k]) else val[k - 1]
                r = rel(D, x, "JitoSOL", k)
                if (np.isfinite(r) and r <= thr / 4) or k - e >= MAX_HOLD_H:
                    back = swap(D, x, "JitoSOL", k + 1, NET_RT / 2)
                    if back is not None:
                        out = k + 1
                        break
                k += 1
            if out is None:     # the period ended while holding: swapped back at the last reading with prices
                for kk in range(D.n - 1, e, -1):
                    back = swap(D, x, "JitoSOL", kk, NET_RT / 2)
                    if back is not None:
                        out = kk
                        break
            if out is None:
                break
            newq = units * back
            trades.append({"x": x, "e": e, "b": out, "r": newq / q - 1, "rel_at_fill": rel(D, x, "JitoSOL", e)})
            q = newq
            val[out] = q
            i = out + 1
        val[i:] = q
    elif variant == 3:
        hold, u = "JitoSOL", 1.0
        while i < D.n - 1:
            val[i] = u * mark(D, hold, i) if np.isfinite(D.V[hold][i]) else val[i - 1]
            y = signal(D, i, thr, hold, MAJORS)
            s = swap(D, hold, y, i + 1, NET_RT / 2) if y else None
            if s is None or not np.isfinite(D.V[y][i + 1]):
                i += 1
                continue
            trades.append({"x": y, "frm": hold, "e": i + 1, "rel_at_fill": rel(D, y, hold, i + 1)})
            u, hold = u * s, y
            i += 1
        if hold != "JitoSOL":
            for kk in range(D.n - 1, 0, -1):
                back = swap(D, hold, "JitoSOL", kk, NET_RT / 2)
                if back is not None:
                    u *= back
                    break
            hold = "JitoSOL"
        val[i:] = u
    # carry the last mark over hours without data
    for k in range(1, D.n):
        if not np.isfinite(val[k]):
            val[k] = val[k - 1]
    return {"val": val, "trades": trades, "total": float(val[-1] - 1)}


def weekly(val: np.ndarray) -> np.ndarray:
    ends = np.arange(167, len(val), 168)
    v = np.concatenate([[1.0], val[ends]])
    return v[1:] / v[:-1] - 1


def boot_p(x: np.ndarray, block: float = 4.0, n: int = 10_000, seed: int = 12345) -> float:
    """One-sided P that the mean is <= 0: stationary bootstrap (mean block `block`), re-centred."""
    rng = np.random.default_rng(seed)
    m = len(x)
    if m == 0 or np.all(x == 0):
        return 1.0
    obs = x.mean()
    means = np.empty(n)
    for b in range(n):
        idx = np.empty(m, int)
        k = rng.integers(m)
        for t in range(m):
            if t > 0 and rng.random() < 1 / block:
                k = rng.integers(m)
            else:
                k = (k + 1) % m if t > 0 else k
            idx[t] = k
        means[b] = x[idx].mean()
    return float((1 + np.sum(means - obs >= obs)) / (n + 1))


def random_null(D: Data, variant: int, res: dict, n: int = 1000, seed: int = 7) -> np.ndarray:
    """The same trades (same LSTs, same holding times) at random hours, no overlap: the total of each run."""
    rng = np.random.default_rng(seed)
    tr = res["trades"]
    out = np.zeros(n)
    if not tr:
        return out
    for r in range(n):
        if variant in (1, 2):
            durs = [(t["x"], t["b"] - t["e"]) for t in tr]
            taken = np.zeros(D.n, bool)
            tot = 1.0
            for x, dur in rng.permutation(np.array(durs, dtype=object)):
                dur = int(dur)
                for _ in range(200):
                    e = int(rng.integers(2, D.n - dur - 2))
                    if taken[e:e + dur + 1].any():
                        continue
                    if variant == 1:
                        got = v1_trade(D, x, e)
                        ratio = got[0] if got else None
                    else:
                        a = swap(D, "JitoSOL", x, e, NET_RT / 2)
                        b = swap(D, x, "JitoSOL", e + dur, NET_RT / 2)
                        ratio = a * b if a is not None and b is not None else None
                    if ratio is None:
                        continue
                    taken[e:e + dur + 1] = True
                    tot *= ratio
                    break
            out[r] = tot - 1
        else:
            seq = [t["x"] for t in tr]
            ks = np.sort(rng.choice(np.arange(2, D.n - 2), size=len(seq), replace=False))
            hold, u = "JitoSOL", 1.0
            for y, k in zip(seq, ks):
                if y == hold:
                    continue
                s = None
                for kk in range(k, min(k + 24, D.n)):
                    s = swap(D, hold, y, kk, NET_RT / 2)
                    if s is not None:
                        break
                if s is None:
                    continue
                u, hold = u * s, y
            if hold != "JitoSOL":
                for kk in range(D.n - 1, 0, -1):
                    back = swap(D, hold, "JitoSOL", kk, NET_RT / 2)
                    if back is not None:
                        u *= back
                        break
            out[r] = u - 1      # unit counts carry each holding's growth: the final swap prices embed its value
    return out


def hold_value(D: Data, x: str) -> float:
    """Passive: swap JitoSOL to x at the first hour with prices, swap back at the last (JitoSOL units, minus 1)."""
    ok = [i for i in range(D.n) if finite(D.P[x][i], D.P["JitoSOL"][i])]
    if not ok:
        return float("nan")
    a = swap(D, "JitoSOL", x, ok[0], NET_RT / 2)
    b = swap(D, x, "JitoSOL", ok[-1], NET_RT / 2)
    return a * b - 1


def describe(D: Data, names) -> dict:
    """How often, how deep, how long: per LST, on the hourly readings of D."""
    out = {}
    for n in names:
        d = D.d[n]
        ok = np.isfinite(d)
        if ok.sum() < 100:
            continue
        line = C + FEE[n] + NET_RT + 0.055 * LOCK_H / 8760      # a SOL holder's buy-and-redeem cost
        two = np.zeros_like(ok)
        two[1:] = ok[1:] & ok[:-1] & (np.nan_to_num(d[1:], nan=-1) >= line) & (np.nan_to_num(d[:-1], nan=-1) >= line)
        above = ok & (np.nan_to_num(d, nan=-1) >= line)
        runs, cur = [], 0
        for a in above:
            if a:
                cur += 1
            elif cur:
                runs.append(cur)
                cur = 0
        if cur:
            runs.append(cur)
        dd = d[ok]
        out[n] = {"hours": int(ok.sum()), "cost_line_bps": round(line * 1e4, 1),
                  "share_above_line": float(above.sum() / ok.sum()),
                  "share_above_line_2_readings": float(two.sum() / ok.sum()),
                  "share_ge_1pct": float((dd >= 0.01).mean()), "share_ge_2pct": float((dd >= 0.02).mean()),
                  "median_bps": float(np.median(dd) * 1e4), "p5_bps": float(np.percentile(dd, 5) * 1e4),
                  "p95_bps": float(np.percentile(dd, 95) * 1e4), "max_bps": float(dd.max() * 1e4),
                  "lag1_autocorr": float(np.corrcoef(d[1:][ok[1:] & ok[:-1]], d[:-1][ok[1:] & ok[:-1]])[0, 1]),
                  "episodes_above_line": len(runs), "longest_run_h": int(max(runs) if runs else 0),
                  "median_run_h": float(np.median(runs) if runs else 0)}
    return out


def events(D: Data, names, day0_h: int, thr: float = 0.02, merge_days: int = 7) -> list[dict]:
    """Variant 4: days whose median hourly discount is >= thr; days within merge_days merge into one event; what a
    patient buyer earned deciding on the first day and buying at the next day's median price."""
    out = []
    for n in names:
        d = D.d[n]
        day = (D.h - day0_h) // 24
        days = np.unique(day)
        med = {}
        for k in days:
            v = d[day == k]
            v = v[np.isfinite(v)]
            if len(v) >= 6:
                med[int(k)] = float(np.median(v))
        hit = sorted(k for k, v in med.items() if v >= thr)
        groups = []
        for k in hit:
            if groups and k - groups[-1][-1] <= merge_days:
                groups[-1].append(k)
            else:
                groups.append([k])
        for g in groups:
            first, last = g[0], g[-1]
            win = (day >= first) & (day <= last + 3)
            dh = d[win]
            nxt = first + 1
            m = day == nxt
            dj = D.d["JitoSOL"][m] if n != "JitoSOL" else np.zeros(m.sum())
            dn = np.nanmedian(d[m]) if m.any() else np.nan
            djn = np.nanmedian(dj) if m.any() else np.nan
            y_lock = 0.055 * LOCK_H / 8760
            vs_sol = (1 - C) * (1 - FEE[n]) * (1 - NET_RT) / (1 - dn) - 1 - y_lock
            vs_j = ((1 - djn) / (1 - dn) * (1 - C) ** 2 * (1 - FEE[n]) * (1 - NET_RT) - 1 - y_lock
                    if n != "JitoSOL" else np.nan)
            days_ge1 = sum(1 for k in range(first, last + 4) if med.get(k, 0) >= 0.01)
            out.append({"lst": n, "first_day": int(first), "last_day": int(last),
                        "peak_daily_median_bps": round(max(med[k] for k in g) * 1e4, 1),
                        "peak_hourly_bps": round(float(np.nanmax(dh)) * 1e4, 1),
                        "hours_ge_2pct": int(np.sum(dh >= 0.02)), "days_ge_1pct": days_ge1,
                        "next_day_median_bps": round(dn * 1e4, 1) if np.isfinite(dn) else None,
                        "buyer_vs_sol_bps": round(vs_sol * 1e4, 1) if np.isfinite(vs_sol) else None,
                        "buyer_vs_jitosol_bps": round(vs_j * 1e4, 1) if np.isfinite(vs_j) else None})
    return out
