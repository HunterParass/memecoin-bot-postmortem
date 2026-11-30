"""Run the variants (PLAN.md section 6) over every monthly formation: the strategy, its context versions, and the
random-pairs null. Shared by run.py (fitting years, then scored years) and selftest.py.

A Market gives, for one formation: the eligible assets, their formation prices and the trading-period arrays.
"""
import numpy as np
import pandas as pd

import engine

DRAWS = 1000


def ffill5(a):
    """Carry a missing close forward at most 5 days, never past the series' last real close (PLAN.md 4)."""
    real = ~np.isnan(a)
    out = pd.DataFrame(a).ffill(limit=5).to_numpy(copy=True)
    last = np.where(real.any(0), a.shape[0] - 1 - np.argmax(real[::-1], 0), -1)
    out[np.arange(a.shape[0])[:, None] > last[None, :]] = np.nan
    return out


class Market:
    """Common fields: days (DatetimeIndex), months (sorted 'YYYY-MM'), and per-asset arrays (days x N)."""

    def month_index(self):
        per = self.days.to_period('M').astype(str)
        self.month_of_day = np.asarray(per)
        self.months = sorted(set(self.month_of_day))
        self.month_rows = {m: np.where(self.month_of_day == m)[0] for m in self.months}

    def windows(self, m):
        """(formation rows, trading rows incl. the formation's last day as row 0) for trading month m."""
        k = self.months.index(m)
        if k < 12:
            return None
        f = np.concatenate([self.month_rows[x] for x in self.months[k - 12:k]])
        t = np.concatenate([self.month_rows[x] for x in self.months[k:k + 6]])
        return f, np.concatenate([[f[-1]], t])


class Stocks(Market):
    def __init__(self, panel, end=None, cost=0.0010, borrow=0.005, big=0.04):
        d = pd.DatetimeIndex(panel['dates'])
        keep = np.ones(len(d), bool) if end is None else (d <= pd.Timestamp(end))
        self.days = d[keep]
        self.adj = panel['adj'][keep]
        self.real = panel['real'][keep]
        self.member = panel['member'][keep]
        self.price = panel['price'][keep]
        self.ind = panel['ind']
        self.names = panel['names']
        self.spy = panel['spy'][keep]
        self.irx = panel['irx'][keep]
        self.cost, self.borrow, self.big = cost, borrow, big
        self.month_index()

    def eligible(self, f):
        miss = (~self.real[f]).sum(0)
        ok = self.member[f[-1]] & (miss <= 5) & self.real[f[0]] & self.real[f[-1]]
        return np.where(ok)[0]

    def formation(self, f, el):
        p = self.adj[np.ix_(f, el)]
        return p / p[0]

    def trading(self, t, el, f0):
        P = self.adj[np.ix_(t, el)]
        r = np.full_like(P, np.nan)
        r[1:] = P[1:] / P[:-1] - 1
        c = np.where(np.abs(np.nan_to_num(r)) > self.big, 2 * self.cost, self.cost)
        carry = np.full_like(P, -self.borrow / 252)
        ok = ~np.isnan(P)
        last_ok = np.where(ok.all(0), len(t) - 1, np.argmin(ok, 0) - 1)
        bench = np.zeros(len(t))
        s = self.spy[t]
        bench[1:] = s[1:] / s[:-1] - 1
        legs = engine.Legs(r, r, c, c, carry, last_ok, bench)
        return P / P[0], P / self.adj[f0, el], legs


class Crypto(Market):
    def __init__(self, panel, end=None, spot_cost=0.0015, perp_cost=0.0010, big=0.10):
        d = pd.DatetimeIndex(panel['days'])
        keep = np.ones(len(d), bool) if end is None else (d <= pd.Timestamp(end))
        self.days = d[keep]
        self.spot_raw = panel['spot'][keep]  # real closes only: eligibility counts these
        self.spot = ffill5(self.spot_raw)
        self.perp_raw = panel['perp'][keep]
        self.perp = ffill5(self.perp_raw)
        self.qvol = panel['qvol'][keep]
        self.fund = panel['fund'][keep]
        self.perp_first = panel['perp_first']
        self.names = panel['syms']
        self.spot_cost, self.perp_cost, self.big = spot_cost, perp_cost, big
        self.month_index()

    def eligible(self, f):
        from prepare_crypto import crypto_universe
        # a perp close on the last day, or within the 5 days before it (Amendment 2: archive gaps)
        perp_ok = np.where(~np.isnan(self.perp[f[-1]]), self.perp_first, 10 ** 9)
        return np.sort(crypto_universe(self.spot_raw, self.qvol, perp_ok, f[0], f[-1]))

    def formation(self, f, el):
        p = pd.DataFrame(self.spot[np.ix_(f, el)]).ffill().values
        return p / p[0]

    def trading(self, t, el, f0):
        S = self.spot[np.ix_(t, el)]
        Q = self.perp[np.ix_(t, el)]
        rs = np.full_like(S, np.nan)
        rq = np.full_like(Q, np.nan)
        rs[1:] = S[1:] / S[:-1] - 1
        rq[1:] = Q[1:] / Q[:-1] - 1
        cl = np.where(np.abs(np.nan_to_num(rs)) > self.big, 2 * self.spot_cost, self.spot_cost)
        cs = np.where(np.abs(np.nan_to_num(rq)) > self.big, 2 * self.perp_cost, self.perp_cost)
        ok = ~np.isnan(S) & ~np.isnan(Q)
        last_ok = np.where(ok.all(0), len(t) - 1, np.argmin(ok, 0) - 1)
        legs = engine.Legs(rs, rq, cl, cs, self.fund[np.ix_(t, el)], last_ok, None)
        return S / S[0], S / self.spot[f0, el], legs


def random_pairs(n_assets, pool_mask, draws, per, rng):
    """`draws` x `per` random pairs (i < j) from the allowed pairs (pool_mask: N x N bool, upper triangle used)."""
    iu, ju = np.triu_indices(n_assets, 1)
    ok = pool_mask[iu, ju]
    iu, ju = iu[ok], ju[ok]
    if len(iu) < per:
        return None
    idx = np.stack([rng.choice(len(iu), per, replace=False) for _ in range(draws)])
    return iu[idx], ju[idx]


def distance_gap(pn_trade, pn_form, A, B):
    gap = pn_trade[:, A] - pn_trade[:, B]
    thr = 2 * (pn_form[:, A] - pn_form[:, B]).std(0, ddof=1)
    return gap, thr


def coint_gap(lp_form, lp_trade, dep, ind, a, b, sd):
    return lp_trade[:, dep] - b * lp_trade[:, ind] - a, 2 * sd


def coint_random(lp_form, i, j, chunk=5000):
    """Fitted line for random pairs (both orderings, the lower t-statistic), no test required."""
    out = [engine.eg_both(lp_form, i[s:s + chunk], j[s:s + chunk]) for s in range(0, len(i), chunk)]
    return [np.concatenate([o[q] for o in out]) for q in range(6)]


def monthly(daily, t_rows, month_of_day):
    """Compound daily portfolio returns (rows 1.. of `daily`, (T+1) x D) into calendar months."""
    mo = month_of_day[t_rows[1:]]
    out = {}
    for m in dict.fromkeys(mo):
        sel = np.where(mo == m)[0] + 1
        x = daily[sel]
        out[m] = np.prod(1 + np.nan_to_num(x), axis=0) - 1 if not np.isnan(x).all() else np.full(x.shape[1], np.nan)
    return out


def run_variant(mk, variant, months, draws=DRAWS, seed=20261130, context=True, record=True):
    """variant: dict(name, method 'distance'|'coint', top, industry bool, long_only bool).
    Returns dict with per-portfolio monthly returns for the strategy (+ context) and the null draws."""
    rng = np.random.default_rng(seed)
    res = {'port': {}, 'emp': {}, 'nowait': {}, 'gross': {}, 'stress': {}, 'null': {}, 'trades': [], 'pairs': {},
           'n_eligible': {}, 'n_coint_tested': {}}
    top, lo = variant['top'], variant.get('long_only', False)
    for m in months:
        w = mk.windows(m)
        if w is None:
            continue
        f, t = w
        el = mk.eligible(f)
        res['n_eligible'][m] = int(len(el))
        if len(el) < 4:
            continue
        pn_form = mk.formation(f, el)
        pn_trade, lp_base, legs = mk.trading(t, el, f[0])
        same = engine.same_asset_mask(pn_form)
        allowed = ~same
        if variant.get('industry'):
            ind = mk.ind[el]
            allowed &= (ind[:, None] == ind[None, :]) & (ind[:, None] != '')
        # The strategy's pairs.
        if variant['method'] == 'distance':
            pairs = engine.nearest_partner_pairs(pn_form, top, allowed if variant.get('industry') else None)
            if not pairs:
                continue
            A = np.array([p[0] for p in pairs])
            B = np.array([p[1] for p in pairs])
            gap, thr = distance_gap(pn_trade, pn_form, A, B)
        else:
            lp_form = np.log(pn_form)
            cp, tested = engine.coint_pairs(pn_form, top)
            res['n_coint_tested'][m] = tested
            if not cp:
                continue
            A = np.array([p[0] for p in cp])
            B = np.array([p[1] for p in cp])
            gap, thr = coint_gap(lp_form, np.log(lp_base), A, B, np.array([p[2] for p in cp]),
                                 np.array([p[3] for p in cp]), np.array([p[4] for p in cp]))
            pairs = [(p[0], p[1], p[5]) for p in cp]
        res['pairs'][m] = [(str(mk.names[el[a]]), str(mk.names[el[b]])) for a, b, _ in pairs]
        g1 = np.arange(len(A))[None, :]
        pnl, val, opened, trades = engine.simulate(gap, thr, A, B, legs, long_only=lo, record=record)
        res['port'][m] = monthly(engine.portfolio_returns(pnl, val, g1), t, mk.month_of_day)
        res['emp'][m] = monthly(engine.employed_returns(pnl, val, opened, g1), t, mk.month_of_day)
        for k, t0, t1, v0, prof, conv in trades:
            a, b = int(A[k]), int(B[k])
            res['trades'].append({'formed': m, 'a': str(mk.names[el[a]]), 'b': str(mk.names[el[b]]),
                                  'open': str(mk.days[t[t0]].date()), 'close': str(mk.days[t[t1]].date()),
                                  'days': t1 - t0, 'ret': prof / v0, 'converged': conv,
                                  'long': str(mk.names[el[b if gap[t0 - 1, k] > 0 else a]]) if t0 >= 1 else ''})
        res.setdefault('never_opened', {})[m] = int((~opened).sum())
        if context:
            p2, v2, _, _ = engine.simulate(gap, thr, A, B, legs, long_only=lo, wait=0)
            res['nowait'][m] = monthly(engine.portfolio_returns(p2, v2, g1), t, mk.month_of_day)
            zero = engine.Legs(legs.rl, legs.rs, legs.cl * 0, legs.cs * 0,
                               legs.carry * 0 if isinstance(mk, Stocks) else legs.carry, legs.last_ok, legs.bench)
            p3, v3, _, _ = engine.simulate(gap, thr, A, B, zero, long_only=lo)
            res['gross'][m] = monthly(engine.portfolio_returns(p3, v3, g1), t, mk.month_of_day)
            carry = legs.carry * 4 if isinstance(mk, Stocks) else legs.carry  # 0.5% -> 2% a year
            stress = engine.Legs(legs.rl, legs.rs, legs.cl * 2, legs.cs * 2, carry, legs.last_ok, legs.bench)
            p4, v4, _, _ = engine.simulate(gap, thr, A, B, stress, long_only=lo)
            res['stress'][m] = monthly(engine.portfolio_returns(p4, v4, g1), t, mk.month_of_day)
            if lo:  # long-only: also the plain return (the stock's own return while held; idle money earns 0)
                plain = engine.Legs(legs.rl, legs.rs, legs.cl, legs.cs, legs.carry, legs.last_ok, None)
                p5, v5, _, _ = engine.simulate(gap, thr, A, B, plain, long_only=True)
                res.setdefault('plain', {})[m] = monthly(engine.portfolio_returns(p5, v5, g1), t, mk.month_of_day)
        # The random-pairs null: `draws` portfolios of `top` random pairs, same rule and costs.
        if draws:
            rp = random_pairs(len(el), allowed, draws, top, rng)
            if rp is None:
                continue
            I, J = rp[0].ravel(), rp[1].ravel()
            if variant['method'] == 'distance':
                gap_r, thr_r = distance_gap(pn_trade, pn_form, I, J)
            else:
                lp_form = np.log(pn_form)
                _, dep, ind_, a_, b_, sd_ = coint_random(lp_form, I, J)
                I, J = dep, ind_
                gap_r, thr_r = coint_gap(lp_form, np.log(lp_base), I, J, a_, b_, sd_)
            pr, vr, _, _ = engine.simulate(gap_r, thr_r, I, J, legs, long_only=lo)
            groups = np.arange(len(I)).reshape(draws, top)
            res['null'][m] = monthly(engine.portfolio_returns(pr, vr, groups), t, mk.month_of_day)
    return res


def strategy_months(port, months):
    """Average of the portfolios trading in each calendar month (NaN portfolios left out)."""
    out = {}
    for c in months:
        xs = [v[c] for v in port.values() if c in v and np.isfinite(np.asarray(v[c], float)).all()]
        if xs:
            out[c] = float(np.mean([float(np.asarray(x).ravel()[0]) for x in xs]))
    return out


def null_months(null, months, draws):
    """draws x months matrix: each draw's monthly return (average over its active portfolios)."""
    M = np.full((draws, len(months)), np.nan)
    for q, c in enumerate(months):
        xs = [v[c] for v in null.values() if c in v]
        if xs:
            M[:, q] = np.mean(np.stack(xs), axis=0)
    return M
