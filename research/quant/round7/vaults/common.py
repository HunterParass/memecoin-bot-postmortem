"""Shared loaders and return math for the vault study (PLAN.md section 2). No network access here.

A vault's history (vaultDetails, portfolio "allTime") is a list of points (time, account value AV, cumulative pnl P).
Between two points the depositor's return is
    closure (AV_i < 1% of AV_{i-1}):  r = dP / AV_{i-1}
    otherwise (Modified Dietz):        r = dP / (AV_{i-1} + 0.5 F),  F = dAV - dP
      but if that is under 0.25 AV_{i-1} (net withdrawals over 1.5x the start: money came and went inside the
      interval):                       r = dP / max(AV_{i-1}, AV_i, |F|)               (amendment 3, revised)
with r = 0 when the denominator is under $10 and r floored at -99.99% (amendment 2). The growth index is the product
of (1 + r). FORMULA["mode"] = "registered" gives the plan's original floor (0.25 max(AV_{i-1}, AV_i)), kept as a
sensitivity.
"""
import datetime as dt
import gzip
import json
import os

import numpy as np

DAY_MS = 86_400_000
HLP = "0xdfc24b077bc1425ad1dea75bcb6f8158e10df303"
PROFIT_SHARE = 0.10        # docs: vault leaders get 10% of profits (protocol vaults: none)
MONTHLY_COST = 0.0005      # 0.6% a year: one bridge round trip and Hyperliquid's $1 withdrawal, spread over the year
TEST_START = dt.datetime(2025, 12, 1, tzinfo=dt.timezone.utc)
WIPE = -0.9999             # the floor of one interval's return: a wipe-out
SEED = 20261130
FORMULA = {"mode": "main"}  # "main" (amendment 3) or "registered" (the plan's original floor; a sensitivity)


def ms(d):
    return int(d.timestamp() * 1000)


def month_starts(first, last):
    """Month starts (datetime, UTC) from first to last inclusive."""
    out, d = [], dt.datetime(first.year, first.month, 1, tzinfo=dt.timezone.utc)
    while d <= last:
        out.append(d)
        d = dt.datetime(d.year + (d.month == 12), d.month % 12 + 1, 1, tzinfo=dt.timezone.utc)
    return out


def load_list(raw):
    lst = json.loads(gzip.open(os.path.join(raw, "hl_list", "vaults_list.json.gz")).read())
    rows = []
    for v in lst:
        s = v["summary"]
        rows.append({"addr": s["vaultAddress"].lower(), "name": s["name"], "leader": s["leader"].lower(),
                     "create_ms": int(s["createTimeMillis"]), "is_closed": bool(s["isClosed"]),
                     "tvl_now": float(s["tvl"]), "apr_now": float(v.get("apr") or 0.0),
                     "rel": (s.get("relationship") or {}).get("type", "normal")})
    return rows


def load_details(raw, addr):
    f = os.path.join(raw, "hl_details", addr + ".json.gz")
    if not os.path.exists(f):
        return None
    return json.loads(gzip.open(f).read())


def window(det, name="allTime"):
    """(ts int64 ms, av float, pnl float) of one portfolio window, sorted, duplicate times dropped."""
    for w, d in det["portfolio"]:
        if w == name:
            av = {int(t): float(x) for t, x in d["accountValueHistory"]}
            pn = {int(t): float(x) for t, x in d["pnlHistory"]}
            ts = np.array(sorted(set(av) & set(pn)), dtype=np.int64)
            return ts, np.array([av[t] for t in ts]), np.array([pn[t] for t in ts])
    return np.zeros(0, np.int64), np.zeros(0), np.zeros(0)


def interval_returns(av, pnl, guards=None):
    """Per-interval returns (len n-1) by the rule in the module docstring; guards counts each special case."""
    n = len(av)
    r = np.zeros(max(n - 1, 0))
    g = guards if guards is not None else {}
    for i in range(1, n):
        a0, a1 = av[i - 1], av[i]
        dp = pnl[i] - pnl[i - 1]
        f = (a1 - a0) - dp
        if a1 < 0.01 * a0:                          # everyone left or the vault closed in this interval
            if a0 >= 10:
                r[i - 1] = dp / a0
                g["closure"] = g.get("closure", 0) + 1
            else:
                g["empty"] = g.get("empty", 0) + 1
                continue
        else:
            d = a0 + 0.5 * f
            if FORMULA["mode"] == "registered":
                if d < 0.25 * max(a0, a1):
                    d = 0.25 * max(a0, a1)
                    g["floor"] = g.get("floor", 0) + 1
            elif d < 0.25 * a0:
                # amendment 3: net withdrawals over 1.5x the start value mean money came and went inside the
                # interval and made the pnl unseen: the capital was at least the start, the end and what left
                d = max(a0, a1, abs(f))
                g["floor"] = g.get("floor", 0) + 1
            if d < 10:
                g["empty"] = g.get("empty", 0) + 1
                continue
            r[i - 1] = dp / d
        # amendment 2: every interval (closures too) floored at -99.99%, so the index stays positive and a vault
        # refilled after a wipe-out keeps a usable history for later depositors
        if r[i - 1] < WIPE:
            r[i - 1] = WIPE
            g["minus100"] = g.get("minus100", 0) + 1
    return r


def growth_index(r):
    idx = np.ones(len(r) + 1)
    if len(r):
        idx[1:] = np.cumprod(1 + r)
    return idx


def interp_index(ts, idx, t):
    """Index at time t: NaN before the first point, flat after the last, log-linear in between."""
    if len(ts) == 0 or t < ts[0]:
        return np.nan
    if t >= ts[-1]:
        return idx[-1]
    j = int(np.searchsorted(ts, t, side="right")) - 1
    t0, t1, a, b = ts[j], ts[j + 1], idx[j], idx[j + 1]
    w = (t - t0) / (t1 - t0)
    if a <= 1e-12 or b <= 1e-12:
        return a + w * (b - a)
    return float(np.exp(np.log(a) + w * (np.log(b) - np.log(a))))


class Vault:
    """One vault's allTime history, optionally cut at a time (training mode: nothing after the cut exists)."""

    def __init__(self, meta, det, cut_ms=None, guards=None):
        self.meta = meta
        self.addr = meta["addr"]
        ts, av, pn = window(det, "allTime")
        if cut_ms is not None:
            keep = ts <= cut_ms
            ts, av, pn = ts[keep], av[keep], pn[keep]
        self.ts, self.av, self.pnl = ts, av, pn
        self.idx = growth_index(interval_returns(av, pn, guards))
        self.user = meta["rel"] == "normal" and self.addr != HLP
        # emptied: the first point from which AV stays under $10 for good (NaN if never)
        self.emptied_ms = np.nan
        if len(av) and av[-1] < 10:
            nz = np.nonzero(av >= 10)[0]
            self.emptied_ms = float(ts[nz[-1] + 1]) if len(nz) else float(ts[0])

    def last_j(self, t):
        return int(np.searchsorted(self.ts, t, side="right")) - 1

    def tvl_at(self, t):
        j = self.last_j(t)
        return self.av[j] if j >= 0 else np.nan

    def first_j(self, t):
        """The first point at or after t (the last point if none: data ends or is cut)."""
        return min(int(np.searchsorted(self.ts, t, side="left")), len(self.ts) - 1)

    # Amendment 1 (PLAN.md): returns are measured between the vault's own history points, never interpolated.
    def trailing(self, t, days):
        """Trailing return from the first point at or after (last point <= t) - `days` to the last point <= t:
        points <= t only; NaN if the vault's history does not reach back that far."""
        j = self.last_j(t)
        if j < 0:
            return np.nan
        start = self.ts[j] - days * DAY_MS
        if start < self.ts[0]:
            return np.nan
        i0 = int(np.searchsorted(self.ts[:j + 1], start, side="left"))
        if i0 >= j or self.idx[i0] <= 0:
            return np.nan
        return self.idx[j] / self.idx[i0] - 1

    def hold(self, t0, t1):
        """Held from the first point at or after t0 to the first point at or after t1 (no look-ahead: the
        signal uses points <= t0)."""
        if len(self.ts) == 0 or self.ts[0] > t0:     # the vault did not exist yet
            return np.nan
        i0, i1 = self.first_j(t0), self.first_j(t1)
        if self.idx[i0] <= 0:
            return np.nan
        return self.idx[i1] / self.idx[i0] - 1

    def hold_interp(self, t0, t1):
        """The registered (interpolated) version, kept for the record; not used after amendment 1."""
        a, b = interp_index(self.ts, self.idx, t0), interp_index(self.ts, self.idx, t1)
        if np.isnan(a) or a <= 1e-12:
            return np.nan
        return b / a - 1


def net_user(r):
    """A user vault's return to a depositor who withdraws at the end: 10% of a gain goes to the leader."""
    return r - PROFIT_SHARE * max(r, 0.0)


def cagr(monthly):
    m = np.asarray(monthly, float)
    if len(m) == 0:
        return np.nan
    g = np.prod(1 + m)
    return g ** (12 / len(m)) - 1 if g > 0 else -1.0


def max_drawdown(monthly):
    v = np.concatenate([[1.0], np.cumprod(1 + np.asarray(monthly, float))])
    peak = np.maximum.accumulate(v)
    return float(np.min(v / peak - 1))


def block_boot_p(diff, block=3, n=10_000, seed=SEED):
    """One-sided P that mean(diff) > 0: circular block bootstrap, centred on the observed mean."""
    d = np.asarray(diff, float)
    m = len(d)
    obs = d.mean()
    rng = np.random.default_rng(seed)
    nb = int(np.ceil(m / block))
    starts = rng.integers(0, m, size=(n, nb))
    idx = (starts[:, :, None] + np.arange(block)[None, None, :]) % m
    idx = idx.reshape(n, -1)[:, :m]
    means = d[idx].mean(axis=1)
    return float((1 + np.sum(means - obs >= obs)) / (n + 1)), float(obs)


def selftest():
    # no flows: +10% then -50%
    r = interval_returns(np.array([100.0, 110.0, 55.0]), np.array([0.0, 10.0, -45.0]))
    assert np.allclose(r, [0.10, -0.5]), r
    # a deposit of 100 mid-interval with pnl +10: Dietz 10 / (100 + 50) = 6.67%
    r = interval_returns(np.array([100.0, 210.0]), np.array([0.0, 10.0]))
    assert np.allclose(r, [10 / 150]), r
    # closure with profit: AV 100 -> 0, pnl +5 -> +5%
    r = interval_returns(np.array([100.0, 0.0]), np.array([0.0, 5.0]))
    assert np.allclose(r, [0.05]), r
    # a near-empty vault that made $46k on money that came and went inside the interval: not +9,000%
    r = interval_returns(np.array([1585.0, 2040.0]), np.array([0.0, 46135.0]))
    assert abs(r[0] - 46135 / 45680) < 1e-9, r
    # genuine growth with no flows ($241k -> $1.34M on $1.1M of pnl) is left to Dietz, not shrunk
    r = interval_returns(np.array([241430.0, 1338350.0]), np.array([0.0, 1116991.0]))
    f = 1338350.0 - 241430.0 - 1116991.0
    assert abs(r[0] - 1116991.0 / (241430.0 + 0.5 * f)) < 1e-9, r
    # blow-up: AV 100 -> 0 by losses -> the -99.99% floor
    r = interval_returns(np.array([100.0, 0.0]), np.array([0.0, -100.0]))
    assert np.allclose(r, [WIPE]), r
    # closure with losses bigger than the starting value (deposits lost too): floored, never below
    r = interval_returns(np.array([100.0, 0.0]), np.array([0.0, -300.0]))
    assert np.allclose(r, [WIPE]), r
    # refilled after a wipe: the next interval's +10% still counts
    v0 = growth_index(interval_returns(np.array([100.0, 0.5, 1000.0, 1100.0]), np.array([0.0, -99.5, -99.5, 0.5])))
    assert v0[-1] > 0 and abs(v0[3] / v0[2] - 1.1) < 1e-9, v0
    # interpolation: halfway between index 1 and 1.21 is 1.1 (log-linear)
    assert abs(interp_index(np.array([0, 10]), np.array([1.0, 1.21]), 5) - 1.1) < 1e-12
    assert np.isnan(interp_index(np.array([5, 10]), np.array([1.0, 1.1]), 4))
    assert interp_index(np.array([5, 10]), np.array([1.0, 1.1]), 99) == 1.1
    assert abs(net_user(0.10) - 0.09) < 1e-12 and net_user(-0.1) == -0.1
    # grid-aligned holding and trailing returns (amendment 1)
    v = Vault({"addr": "x", "rel": "normal"}, {"portfolio": [["allTime", {
        "accountValueHistory": [[0, "100"], [10 * DAY_MS, "110"], [20 * DAY_MS, "121"], [40 * DAY_MS, "121"]],
        "pnlHistory": [[0, "0"], [10 * DAY_MS, "10"], [20 * DAY_MS, "21"], [40 * DAY_MS, "21"]]}]]})
    assert abs(v.hold(5 * DAY_MS, 15 * DAY_MS) - 0.10) < 1e-12        # from point 10d to point 20d
    assert abs(v.hold(1 * DAY_MS, 50 * DAY_MS) - 0.10) < 1e-12        # 10d to the last point (40d)
    assert np.isnan(v.trailing(25 * DAY_MS, 30))                     # history not long enough
    assert abs(v.trailing(25 * DAY_MS, 15) - 0.10) < 1e-12           # from the point at 10d to the point at 20d
    p, _ = block_boot_p(np.full(12, 0.01) + np.random.default_rng(1).normal(0, 0.001, 12))
    assert p < 0.001, p
    p, _ = block_boot_p(np.random.default_rng(2).normal(0, 0.01, 12) - 0.02)
    assert p > 0.5, p
    print("selftest ok")


if __name__ == "__main__":
    selftest()
