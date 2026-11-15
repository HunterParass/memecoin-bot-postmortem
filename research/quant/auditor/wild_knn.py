"""Auditor: strat-wild's kNN at the look (knn25>0: +8.11% on 518 walk-forward trades, its frozen finalist).

Reads strat-wild's cached decision samples (read only) and checks them with code of my own:
  A. features and labels of a random sample of its events, rebuilt from qlab (curve, pools, coins);
  B. the kNN itself re-implemented: the claim reproduced, then a purge (library events closed before the query's
     decision only), and a null (the library's labels shuffled within each day, 200 times).

  python research/quant/auditor/wild_knn.py [A|B|AB]
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, '/home/user/ClaudeBot/.claude/worktrees/agent-a7e5d21bc4b8c38b4/research/quant')
import qlab  # noqa: E402

WILD = Path('/home/user/ClaudeBot/.claude/worktrees/agent-a12be87a1a022f156/research/quant/strat-wild/cache/real')
OUT = Path(__file__).resolve().parent / 'cache'
G = qlab.G
PK, SK = 24, 16
BURN = 10


def events() -> pd.DataFrame:
    p = OUT / 'wild_events.parquet'
    if p.exists():
        return pd.read_parquet(p)
    cols = (['mint', 'day', 'q', 'x', 'since_seen', 'climb_s', 'entry_px', 'exit_px', 'exit_ts', 'exit_tag', 'venue']
            + [f'p{k}' for k in range(1, PK + 1)] + [f'f{k}' for k in range(1, PK + 1)]
            + [f's{k}' for k in range(SK)])
    parts = []
    for d in qlab.days('discovery'):
        f = WILD / f's85_{d}.parquet'
        if not f.exists():
            continue
        s = pd.read_parquet(f, columns=cols)
        first = s.groupby('mint')['q'].transform('min')
        parts.append(s[(s['q'] - first).round(1) == 15.0])
    E = pd.concat(parts, ignore_index=True)
    fd = E.groupby('mint')['day'].transform('min')          # each coin once, its first trigger day
    E = E[E['day'] == fd].reset_index(drop=True)
    c = qlab.costs()
    sell = np.where(E['venue'] == 'amm', c['sell_amm_pct'], c['sell_curve_pct'])
    E['ret'] = ((E['exit_px'] / E['entry_px']) * (1 - c['buy_pct'] / 100) * (1 - sell / 100)
                - c['fixed_pct'] / 100 - 1) * 100
    OUT.mkdir(exist_ok=True)
    E.to_parquet(p, index=False)
    return E


# ------------------------------------------------------------------ A: rebuild a sample from qlab


def check_A(E: pd.DataFrame, n: int = 160, seed: int = 3) -> None:
    rng = np.random.default_rng(seed)
    cdf = qlab.coins()
    cdf = cdf.sort_values('t60').drop_duplicates('mint').set_index('mint')
    pick = E.iloc[rng.choice(len(E), n, replace=False)]
    con = qlab.con()
    bad, rows = [], []
    for d, sub in pick.groupby('day'):
        tr = qlab.curve(d, list(sub['mint']), c=con)
        tg = {m: g for m, g in tr.groupby('mint')}
        gm = [m for m in sub['mint'] if not math.isnan(cdf.loc[m, 'g'])]
        pl = qlab.pools(gm, c=con) if gm else pd.DataFrame(columns=['mint', 'ts', 'px'])
        pg = {m: g for m, g in pl.groupby('mint')}
        for r in sub.itertuples():
            c = cdf.loc[r.mint]
            t = tg[r.mint]
            ts, px = t['ts'].to_numpy(float), t['px'].to_numpy(float)
            # the decision time: 15 s after the first poll that may act on a coin shown at 85%+
            first = math.ceil(max(c['t85'] + 1.0, c['seen_ts']) / 5.0) * 5.0
            q = first + 15.0
            seen_px = qlab.price_at(ts, px, q - 1.0)
            p5 = [math.log((qlab.price_at(ts, px, q - 1.0 - 5 * k) or float(px[0])) / seen_px) for k in (1, 6, 24)]
            g = None if math.isnan(c['g']) else float(c['g'])
            ent = qlab.fill_curve(ts, px, q, g)
            # the label: hold to the hybrid (1.1x the graduation price at g+30, else g+300) or the 2 h stop
            stop_at = min(q + 7200.0, c['t85'] + 245 * 60.0 - 60)
            if ent is None:
                lab_ret = float('nan')
            elif g is not None and q + 2 < g <= stop_at + 2:
                pp = pg.get(r.mint)
                if pp is None:
                    lab_ret = float('nan')
                else:
                    pts, ppx = pp['ts'].to_numpy(float), pp['px'].to_numpy(float)
                    s30 = qlab.price_at(pts, ppx, g + 30.0 - 1e-6)
                    if s30 is not None and s30 < 1.1 * G:
                        xp = qlab.price_at(pts, ppx, g + 32.0)
                    else:
                        xp = qlab.price_at(pts, ppx, g + 302.0)
                    lab_ret = qlab.net(ent, xp, 'amm') if xp else float('nan')
            else:
                lab_ret = qlab.net(ent, qlab.price_at(ts, px, stop_at + 2.0), 'curve')
            rows.append({'mint': r.mint, 'dq': r.q - q, 'dx': r.x - seen_px / G,
                         'dp1': r.p1 - p5[0], 'dp6': r.p6 - p5[1], 'dp24': r.p24 - p5[2],
                         'dret': r.ret - lab_ret, 'ret': r.ret, 'mine': lab_ret,
                         'dent': (r.entry_px / ent - 1) if ent else float('nan')})
    A = pd.DataFrame(rows)
    pd.set_option('display.width', 200)
    print(f'A: {len(A)} events rebuilt from qlab')
    print(A[['dq', 'dx', 'dp1', 'dp6', 'dp24', 'dent', 'dret']].describe(percentiles=[.05, .5, .95]).T.to_string())
    off = A[(A['dret'].abs() > 0.5) | (A['dq'].abs() > 0.1)]
    print(f'{len(off)} events off by > 0.5 points or a different decision time:')
    print(off.head(12).to_string())


# ------------------------------------------------------------------ B: the kNN


def space(E: pd.DataFrame) -> np.ndarray:
    p = E[[f'p{k}' for k in range(1, PK + 1)]].to_numpy(float)
    f = E[[f'f{k}' for k in range(1, PK + 1)]].to_numpy(float)
    s = E[[f's{k}' for k in range(SK)]].to_numpy(float)
    f = np.sign(f) * np.log1p(np.abs(f))
    extra = np.column_stack([E['x'], np.log1p(E['since_seen'].clip(lower=0)), np.log1p(E['climb_s'].fillna(0))])
    return np.nan_to_num(np.column_stack([p * 10, f, s * 3, extra]))


def knn_scores(E, X, y, ok, k=25, purge=False, perm=None):
    day = E['day'].to_numpy()
    q, xt = E['q'].to_numpy(float), E['exit_ts'].to_numpy(float)
    ds = sorted(set(day))[BURN:]
    sc = np.full(len(E), np.nan)
    yy = y if perm is None else y[perm]
    for d in ds:
        lib = np.flatnonzero((day < d) & ok)
        qi = np.flatnonzero(day == d)
        mu, sd = X[lib].mean(0), X[lib].std(0) + 1e-6
        L = (X[lib] - mu) / sd
        Q = (X[qi] - mu) / sd
        D = ((Q ** 2).sum(1)[:, None] + (L ** 2).sum(1)[None, :] - 2 * Q @ L.T)
        if purge:     # a library event counts only once its trade has closed before the query decides
            D = np.where(xt[lib][None, :] < q[qi][:, None] - 60, D, np.inf)
        nn = np.argpartition(D, k, axis=1)[:, :k]
        sc[qi] = yy[lib][nn].mean(1)
    return sc


def sim_mean(E, enter):
    r = E.loc[enter, ['day', 'ret', 'mint']]
    return qlab.evaluate(r.to_dict('records'), boot=500)


def check_B(E: pd.DataFrame, shuffles: int = 200) -> None:
    X = space(E)
    ret = E['ret'].to_numpy(float)
    ok = ~np.isnan(ret)
    y = np.clip(np.where(ok, ret, 0.0), -100, 200)
    inr = ((E['x'] >= 0.85) & (E['x'] <= 0.97)).to_numpy() & ok
    sc = knn_scores(E, X, y, ok)
    oos = ~np.isnan(sc)
    e_all = sim_mean(E, oos & inr)
    e_sel = sim_mean(E, oos & inr & (sc > 0))
    print(f"B: in-range walk-forward events {e_all['n']}, mean {e_all['mean']:+.2f}, wo1 {e_all['mean_wo_top1pct']:+.2f}")
    print(f"   knn25>0 (my code): n {e_sel['n']}, mean {e_sel['mean']:+.2f}, median {e_sel['median']:+.2f}, wo1 "
          f"{e_sel['mean_wo_top1pct']:+.2f}, P {e_sel['p_mean_le_0']:.3f}, weeks {e_sel['week_means']}")
    sp = knn_scores(E, X, y, ok, purge=True)
    e_p = sim_mean(E, oos & inr & (sp > 0))
    print(f"   purged (library closed 60 s before the query): n {e_p['n']}, mean {e_p['mean']:+.2f}, wo1 "
          f"{e_p['mean_wo_top1pct']:+.2f}")
    # null: the library's outcomes shuffled within each day (the day's level kept, the path-outcome link broken)
    rng = np.random.default_rng(17)
    day = E['day'].to_numpy()
    idx_by_day = [np.flatnonzero(day == d) for d in sorted(set(day))]
    nulls, nulls_wo = [], []
    for i in range(shuffles):
        perm = np.arange(len(E))
        for ii in idx_by_day:
            perm[ii] = rng.permutation(ii)
        s0 = knn_scores(E, X, y, ok, perm=perm)
        m = oos & inr & (s0 > 0)
        r = ret[m]
        nulls.append(r.mean())
        rs = np.sort(r)
        nulls_wo.append(rs[:max(1, len(rs) - len(rs) // 100)].mean())
        if i % 20 == 19:
            print(f'   shuffle {i + 1}: null mean so far {np.mean(nulls):+.2f}, p95 {np.quantile(nulls, .95):+.2f}',
                  flush=True)
    nulls, nulls_wo = np.array(nulls), np.array(nulls_wo)
    print(f"   null (labels shuffled within day, {shuffles}x): selected mean {nulls.mean():+.2f} "
          f"(p95 {np.quantile(nulls, .95):+.2f}); share >= the real {e_sel['mean']:+.2f}: "
          f"{np.mean(nulls >= e_sel['mean']):.3f}; without the top 1%: null p95 {np.quantile(nulls_wo, .95):+.2f}, "
          f"share >= real {np.mean(nulls_wo >= e_sel['mean_wo_top1pct']):.3f}")


if __name__ == '__main__':
    which = sys.argv[1] if len(sys.argv) > 1 else 'AB'
    E = events()
    print(f'{len(E)} events, {E["day"].nunique()} days')
    if 'A' in which:
        check_A(E)
    if 'B' in which:
        check_B(E, int(sys.argv[2]) if len(sys.argv) > 2 else 200)
