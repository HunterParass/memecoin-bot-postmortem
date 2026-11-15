"""Auditor: strat-wild's second finalist, wild_look_gbm (a LightGBM a walk-forward day on the look events; cap 2:
413 trades, +6.17%). With my own code:
  A. a sample of its look features rebuilt from qlab (flow, returns, the market counts, the rule's recent results);
  B. the walk-forward re-fitted with its parameters, and a null: the outcomes shuffled within each day, 10 times.
"""
import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, '/home/user/ClaudeBot/.claude/worktrees/agent-a7e5d21bc4b8c38b4/research/quant')
import qlab  # noqa: E402

WILD = Path('/home/user/ClaudeBot/.claude/worktrees/agent-a12be87a1a022f156/research/quant/strat-wild')
OUT = Path(__file__).resolve().parent / 'cache'
G = qlab.G
PARAMS = dict(objective='huber', alpha=30.0, learning_rate=0.06, num_leaves=15, min_data_in_leaf=50,
              feature_fraction=0.7, bagging_fraction=0.7, bagging_freq=1, lambda_l2=10.0, num_threads=2,
              verbose=-1, seed=7)
FEATS = json.loads((WILD / 'models' / 'look_gbm.json').read_text())['feats']
REG = [f for f in FEATS if f.startswith('r_')]
BURN = 10


def rule_trades():
    c = qlab.coins()
    o = c[c.bought & c.ret.notna() & c.exit_ts.notna()].sort_values('exit_ts')
    return o.exit_ts.to_numpy(float), np.clip(o.ret.to_numpy(float), -100, 300)


def regime(q, ox, r):
    """The rule's last n closed trades (closed 60 s before q): mean, win share, jackpot share; mine."""
    out = {}
    cr = np.concatenate([[0.0], np.cumsum(r)])
    cw = np.concatenate([[0.0], np.cumsum(r > 0)])
    cj = np.concatenate([[0.0], np.cumsum(r >= 100)])
    k = np.searchsorted(ox, q - 60, 'right')
    for n in (10, 30):
        lo = np.maximum(k - n, 0)
        cnt = np.maximum(k - lo, 1)
        out[f'r_mean{n}'] = np.where(k > 0, (cr[k] - cr[lo]) / cnt, np.nan)
        out[f'r_win{n}'] = np.where(k > 0, (cw[k] - cw[lo]) / cnt, np.nan)
        out[f'r_jack{n}'] = np.where(k > 0, (cj[k] - cj[lo]) / cnt, np.nan)
    return out


def events():
    p = OUT / 'wild_look_all.parquet'
    if p.exists():
        return pd.read_parquet(p)
    cols = ['mint', 'day', 'q', 'entry_px', 'exit_px', 'exit_ts', 'venue'] + [f for f in FEATS if f not in REG]
    parts = []
    for d in qlab.days('discovery'):
        f = WILD / 'cache' / 'real' / f's85_{d}.parquet'
        s = pd.read_parquet(f, columns=cols)
        first = s.groupby('mint')['q'].transform('min')
        parts.append(s[(s['q'] - first).round(1) == 15.0])
    E = pd.concat(parts, ignore_index=True)
    E = E[E['day'] == E.groupby('mint')['day'].transform('min')].reset_index(drop=True)
    c = qlab.costs()
    sell = np.where(E['venue'] == 'amm', c['sell_amm_pct'], c['sell_curve_pct'])
    E['ret'] = ((E['exit_px'] / E['entry_px']) * (1 - c['buy_pct'] / 100) * (1 - sell / 100)
                - c['fixed_pct'] / 100 - 1) * 100
    ox, r = rule_trades()
    for k, v in regime(E['q'].to_numpy(float), ox, r).items():
        E[k] = v
    E.to_parquet(p, index=False)
    return E


def check_A(E, n=120, seed=8):
    rng = np.random.default_rng(seed)
    pick = E.iloc[rng.choice(len(E), n, replace=False)]
    allc = qlab.coins()
    cdf = allc.sort_values('t60').drop_duplicates('mint').set_index('mint')
    con = qlab.con()
    rows = []
    for d, sub in pick.groupby('day'):
        tr = qlab.curve(d, list(sub.mint), c=con)
        tg = {m: g for m, g in tr.groupby('mint')}
        known = allc[allc.day <= d]
        age = known.seen_ts - known.created.fillna(known.t60)
        u = known[known.seen_ts.notna() & known.standard & (known.cfee60.fillna(0) <= 100) & (age <= 12 * 3600)]
        gg = np.sort(u.g.dropna().to_numpy(float))
        t6 = np.sort(u.t60.to_numpy(float))
        for r in sub.itertuples():
            t = tg[r.mint]
            ts, px, sol, b = t.ts.to_numpy(float), t.px.to_numpy(float), t.sol.to_numpy(float), t.is_buy.to_numpy(bool)
            q = r.q
            p_now = qlab.price_at(ts, px, q - 1)
            p_60 = qlab.price_at(ts, px, q - 61) or float(px[0])
            w30 = (ts >= q - 30) & (ts <= q - 1)
            w10 = (ts >= q - 10) & (ts <= q - 1)
            c = cdf.loc[r.mint]
            rows.append({'d_lr60': r.lr60 - math.log(p_now / p_60),
                         'd_bv30': r.bv30 - sol[w30 & b].sum(), 'd_sv30': r.sv30 - sol[w30 & ~b].sum(),
                         'd_nb10': r.nb10 - (w10 & b).sum(),
                         'd_since_t85': r.since_t85 - (q - c.t85),
                         'd_m_grad60': r.m_grad60 - (np.searchsorted(gg, q - 1, 'right') - np.searchsorted(gg, q - 3600, 'right')),
                         'd_m_trig60': r.m_trig60 - (np.searchsorted(t6, q - 1, 'right') - np.searchsorted(t6, q - 3600, 'right'))})
    A = pd.DataFrame(rows)
    pd.set_option('display.width', 200)
    print(f'A: {len(A)} look events, their feature minus mine:')
    print(A.describe(percentiles=[.05, .5, .95]).T[['mean', '5%', '50%', '95%', 'max']].to_string())


def walk(E, y, perm=None):
    import lightgbm as lgb
    yy = y if perm is None else y[perm]
    day = E['day'].to_numpy()
    ok = ~np.isnan(yy)
    X = E[FEATS].to_numpy(np.float32)
    pred = np.full(len(E), np.nan)
    for d in sorted(set(day))[BURN:]:
        tr = (day < d) & ok
        m = lgb.train(PARAMS, lgb.Dataset(X[tr], label=yy[tr]), num_boost_round=200)
        q = day == d
        pred[q] = m.predict(X[q])
    return pred


def sim2(E, enter):
    ok = enter & E['ret'].notna().to_numpy()
    idx = np.flatnonzero(ok)
    idx = idx[np.argsort(E['q'].to_numpy()[idx], kind='stable')]
    q, xt = E['q'].to_numpy(float), E['exit_ts'].to_numpy(float)
    keep, open_ = [], []
    for i in idx:
        open_ = [x for x in open_ if x > q[i]]
        if len(open_) >= 2:
            continue
        open_.append(xt[i])
        keep.append(i)
    return E.iloc[keep]


def check_B(E, shuffles=10):
    y = np.clip(E['ret'].to_numpy(float), -100, 200)
    inr = ((E['x'] >= 0.85) & (E['x'] <= 0.97)).to_numpy()
    pred = walk(E, y)
    z = sim2(E, ~np.isnan(pred) & (pred > 0) & inr)
    print(qlab.report('mine look_gbm>0 cap2', z[['day', 'ret', 'mint']].to_dict('records'), 35))
    rng = np.random.default_rng(3)
    day = E['day'].to_numpy()
    by = [np.flatnonzero(day == d) for d in sorted(set(day))]
    nm = []
    for i in range(shuffles):
        perm = np.arange(len(E))
        for ii in by:
            perm[ii] = rng.permutation(ii)
        p0 = walk(E, y, perm)
        zz = sim2(E, ~np.isnan(p0) & (p0 > 0) & inr)
        nm.append(zz.ret.mean())
        print(f'   shuffle {i}: {len(zz)} trades, mean {nm[-1]:+.2f}', flush=True)
    nm = np.array(nm)
    print(f'null: mean {nm.mean():+.2f}, max {nm.max():+.2f}; share >= real {z.ret.mean():+.2f}: {np.mean(nm >= z.ret.mean()):.2f}')


if __name__ == '__main__':
    E = events()
    print(f'{len(E)} look events')
    which = sys.argv[1] if len(sys.argv) > 1 else 'AB'
    if 'A' in which:
        check_A(E)
    if 'B' in which:
        check_B(E)
