"""Score Elon Musk's coin posts as PLAN.md fixed them: the path, the speed, the follower, the nulls, the filters.

Reads posts.csv (events.py) and the 1-second store (fetch_prices.py). Writes events_scored.csv (one row an event:
ids, times, flags and returns; no post text) and results.json (every number the report shows).

    python -I score.py --posts posts.csv --store <scratch>/store --out-events events_scored.csv \
        --out-json results.json
"""
import argparse
import json
import math
from collections import OrderedDict

import numpy as np
import pandas as pd

OFFS = [-3600, -600, -300, -60, -10, 0, 5, 10, 20, 30, 60, 120, 300, 305, 330, 360, 600, 900, 905, 930, 960, 1200,
        3600, 3605, 3630, 3660, 3900]
COL = {o: i for i, o in enumerate(OFFS)}
PATH = [-600, -300, -60, -10, 5, 10, 30, 60, 120, 300, 900, 3600]
DELAYS = [30, 60, 300]
SALES = [300, 900, 3600]
CELLS = [(d, h) for d in DELAYS for h in SALES]
C = 0.0015          # a side: Binance spot taker 0.10% + slippage 0.05%
C_STRESS = 0.0035   # a side, stress line
STALE_S = 120
EXCL_MS = 3 * 3600 * 1000
NULL_B_N = 2000
B = 10_000
SEED = 7
SPLIT = pd.Timestamp('2022-01-01', tz='UTC')
PAIR_ID = {'DOGEUSDT': 1, 'BTCUSDT': 2, 'ETHUSDT': 3, 'SHIBUSDT': 4}
COINS = ['DOGE', 'BTC', 'ETH', 'SHIB']
K_ALL = 126
K_DISC = 99


def cell_name(d, h):
    return f'buy{d}s_sell{h // 60}m'


# ---------------------------------------------------------------------------------------------------- prices

class Store:
    def __init__(self, root, keep=10):
        self.root, self.keep, self.cache = root, keep, OrderedDict()

    def _load(self, pair, ym):
        key = (pair, ym)
        if key in self.cache:
            self.cache.move_to_end(key)
            return self.cache[key]
        try:
            z = np.load(f'{self.root}/{pair}_{ym}.npz')
        except FileNotFoundError:
            self.cache[key] = None
            return None
        s0 = int(z['s0'])
        close = z['close']
        idx = np.where(z['n'] > 0, np.arange(len(close)), -1)
        np.maximum.accumulate(idx, out=idx)
        last = np.where(idx >= 0, s0 + idx, -1).astype(np.int64)
        if (last < 0).any():  # no trade yet this month: the previous month's last trade
            prev = (pd.Period(ym, 'M') - 1).strftime('%Y-%m')
            pm = self._load(pair, prev)
            last[last < 0] = pm[2][-1] if pm is not None else -10 ** 9
        self.cache[key] = (s0, close, last)
        while len(self.cache) > self.keep:
            self.cache.popitem(last=False)
        return self.cache[key]

    def prices(self, pair, t_ms):
        """Close of the last complete 1-s candle before each t, and whether that price is stale."""
        t_ms = np.asarray(t_ms, dtype=np.int64)
        s = t_ms // 1000 - 1
        p = np.full(s.shape, np.nan)
        stale = np.ones(s.shape, bool)
        ym = pd.to_datetime(s, unit='s').strftime('%Y-%m').to_numpy()
        for m in np.unique(ym):
            sel = ym == m
            got = self._load(pair, m)
            if got is None:
                continue
            s0, close, last = got
            i = s[sel] - s0
            p[sel] = close[i]
            stale[sel] = (s[sel] - last[i]) > STALE_S
        return p, stale


def evaluate(store, pair, anchors_ms):
    a = np.asarray(anchors_ms, dtype=np.int64)
    if len(a) == 0:
        return np.zeros((0, len(OFFS))), np.zeros(0, bool)
    t = a[:, None] + np.array(OFFS, dtype=np.int64)[None, :] * 1000
    p, st = store.prices(pair, t.ravel())
    p, st = p.reshape(t.shape), st.reshape(t.shape)
    ok = ~st.any(axis=1) & np.isfinite(p).all(axis=1) & (p > 0).all(axis=1)
    return p, ok


def measures(P):
    """Every return the plan names, from a price matrix (rows: anchors, columns: OFFS)."""
    p0 = P[:, COL[0]]
    m = {}
    for x in PATH:
        m[f'r{x}'] = P[:, COL[x]] / p0 - 1
    m['r20'] = P[:, COL[20]] / p0 - 1
    m['pre10'] = p0 / P[:, COL[-600]] - 1
    m['pre60'] = p0 / P[:, COL[-3600]] - 1
    for d in [5] + DELAYS:
        for h in SALES:
            pb, ps = P[:, COL[d]], P[:, COL[d + h]]
            n = cell_name(d, h)
            m['net_' + n] = ps * (1 - C) / (pb * (1 + C)) - 1
            m['stress_' + n] = ps * (1 - C_STRESS) / (pb * (1 + C_STRESS)) - 1
            m['short_' + n] = (pb * (1 - C) - ps * (1 + C)) / pb
    m['insider'] = P[:, COL[300]] * (1 - C) / (P[:, COL[-60]] * (1 + C)) - 1
    return m


# ---------------------------------------------------------------------------------------------------- statistics

def day_weights(days, seed=SEED):
    u, inv = np.unique(days, return_inverse=True)
    rng = np.random.default_rng(seed)
    nd = len(u)
    draws = rng.integers(0, nd, size=(B, nd))
    flat = (np.arange(B)[:, None] * nd + draws).ravel()
    W = np.bincount(flat, minlength=B * nd).reshape(B, nd).astype(float)
    return W, inv, nd


def boot_means(v, days):
    v = np.asarray(v, float)
    W, inv, nd = day_weights(days)
    s = np.bincount(inv, weights=v, minlength=nd)
    c = np.bincount(inv, minlength=nd).astype(float)
    return (W @ s) / (W @ c)


def trimmed(v):
    v = np.sort(np.asarray(v, float))
    k = math.ceil(0.01 * len(v))
    return float(v[:len(v) - k].mean()) if len(v) > k else float('nan')


def summary(v, days):
    v = np.asarray(v, float)
    if len(v) == 0:
        return dict(n=0)
    bm = boot_means(v, days)
    return dict(n=int(len(v)), days=int(len(np.unique(days))), mean=float(v.mean()), median=float(np.median(v)),
                trim=trimmed(v), lo=float(np.quantile(bm, 0.05)), hi=float(np.quantile(bm, 0.95)),
                p_le0=float((bm <= 0).mean()), lose=float((v < 0).mean()))


def lift_test(v, nulls, days, seed=SEED):
    """v: event returns; nulls: list of arrays (each event's null draws). Events without draws are left out."""
    keep = np.array([len(x) > 0 for x in nulls])
    if keep.sum() == 0:
        return dict(n=0)
    v = np.asarray(v, float)[keep]
    nl = [np.asarray(x, float) for x, k in zip(nulls, keep) if k]
    days = np.asarray(days)[keep]
    nm = np.array([x.mean() for x in nl])
    lift = v - nm
    bm = boot_means(lift, days)
    rng = np.random.default_rng(seed)
    sims = np.zeros(B)
    for x in nl:
        sims += x[rng.integers(0, len(x), size=B)]
    sims /= len(nl)
    obs = v.mean()
    return dict(n=int(len(v)), mean=float(obs), null_mean=float(nm.mean()), lift=float(lift.mean()),
                lo=float(np.quantile(bm, 0.05)), hi=float(np.quantile(bm, 0.95)),
                p=float((1 + (sims >= obs).sum()) / (B + 1)))


def ratio_of_means(a, b, days):
    W, inv, nd = day_weights(days)
    c = np.bincount(inv, minlength=nd).astype(float)
    sa = np.bincount(inv, weights=a, minlength=nd)
    sb = np.bincount(inv, weights=b, minlength=nd)
    ra = (W @ sa) / (W @ c)
    rb = (W @ sb) / (W @ c)
    with np.errstate(divide='ignore', invalid='ignore'):
        r = ra / rb
    return dict(n=int(len(a)), ratio=float(np.mean(a) / np.mean(b)), lo=float(np.nanquantile(r, 0.05)),
                hi=float(np.nanquantile(r, 0.95)), mean_a=float(np.mean(a)), mean_b=float(np.mean(b)))


# ---------------------------------------------------------------------------------------------------- main

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--posts', required=True)
    ap.add_argument('--store', required=True)
    ap.add_argument('--out-events', required=True)
    ap.add_argument('--out-json', required=True)
    a = ap.parse_args()

    posts = pd.read_csv(a.posts)
    ev = posts[(posts.event == 1) & (posts.priceable == 1)].copy().reset_index(drop=True)
    ev['ts'] = pd.to_datetime(ev.ts_ms, unit='ms', utc=True)
    ev['day'] = ev.ts.dt.strftime('%Y-%m-%d')
    ev['ym'] = ev.ts.dt.strftime('%Y-%m')
    store = Store(a.store)
    post_ts = {pair: np.sort(posts[posts.pair == pair].ts_ms.to_numpy(np.int64)) for pair in PAIR_ID}

    def far_from_posts(pair, t):
        ts = post_ts[pair]
        i = np.searchsorted(ts, t)
        lo = np.abs(t - ts[np.clip(i - 1, 0, len(ts) - 1)])
        hi = np.abs(ts[np.clip(i, 0, len(ts) - 1)] - t)
        return np.minimum(lo, hi) >= EXCL_MS

    # events
    P, ok = np.zeros((len(ev), len(OFFS))), np.zeros(len(ev), bool)
    for pair in ev.pair.unique():
        sel = (ev.pair == pair).to_numpy()
        P[sel], ok[sel] = evaluate(store, pair, ev.ts_ms[sel])
    M = measures(P)
    ev['valid'] = ok.astype(int)

    # null B per pair-month: random times, thresholds and deciles of the 10-min move before
    nb = {}
    for (pair, ym), g in ev.groupby(['pair', 'ym']):
        y, mo = int(ym[:4]), int(ym[5:])
        rng = np.random.default_rng([SEED, PAIR_ID[pair], y, mo])
        s0 = int(pd.Timestamp(ym + '-01', tz='UTC').timestamp())
        n_sec = int((pd.Timestamp(ym + '-01', tz='UTC') + pd.offsets.MonthBegin(1)).timestamp()) - s0
        got_P, tries = [], 0
        while sum(len(x) for x in got_P) < NULL_B_N and tries < 10:
            t = (s0 + rng.integers(0, n_sec, NULL_B_N)) * 1000 + rng.integers(0, 1000, NULL_B_N)
            t = t[far_from_posts(pair, t)]
            Pn, okn = evaluate(store, pair, t)
            got_P.append(Pn[okn])
            tries += 1
        Pn = np.concatenate(got_P)[:NULL_B_N]
        Mn = measures(Pn)
        edges = np.quantile(Mn['pre10'], np.linspace(0, 1, 11)[1:-1])
        nb[(pair, ym)] = dict(M=Mn, n=len(Pn), edges=edges, dec=np.searchsorted(edges, Mn['pre10']),
                              med_abs_pre60=float(np.median(np.abs(Mn['pre60']))),
                              p90_r20=float(np.quantile(Mn['r20'], 0.9)),
                              p90_r300=float(np.quantile(Mn['r300'], 0.9)))

    # null A per event: same time of week, 1-4 weeks before and after
    WEEK = 7 * 86400 * 1000
    nullA = [dict() for _ in range(len(ev))]
    nullA_n = np.zeros(len(ev), int)
    for i, r in ev.iterrows():
        t = np.array([r.ts_ms + k * WEEK for k in (-4, -3, -2, -1, 1, 2, 3, 4)], dtype=np.int64)
        t = t[far_from_posts(r.pair, t)]
        Pn, okn = evaluate(store, r.pair, t)
        nullA[i] = measures(Pn[okn])
        nullA_n[i] = int(okn.sum())
    ev['nullA_n'] = nullA_n

    # null B matches and the filters' flags
    flat, jump, clear, decile = (np.zeros(len(ev), int) for _ in range(4))
    nullB = [dict() for _ in range(len(ev))]
    for i, r in ev.iterrows():
        q = nb[(r.pair, r.ym)]
        dec = int(np.searchsorted(q['edges'], M['pre10'][i])) if ok[i] else -1
        decile[i] = dec
        sel = q['dec'] == dec
        nullB[i] = {k: v[sel] for k, v in q['M'].items()}
        flat[i] = int(abs(M['pre60'][i]) < q['med_abs_pre60'])
        jump[i] = int(M['r20'][i] > q['p90_r20'])
        clear[i] = int(M['r300'][i] > q['p90_r300'])
    ev['flat'], ev['jump'], ev['clear_jump'], ev['pre10_decile'] = flat, jump, clear, decile

    for k, v in M.items():
        ev[k] = v
    nets = ['net_' + cell_name(d, h) for d, h in CELLS]
    for k in nets + ['net_' + cell_name(5, h) for h in SALES] + ['short_' + cell_name(d, h) for d, h in CELLS] + \
            ['r300', 'pre10', 'pre60', 'insider']:
        ev['nullA_' + k] = [x[k].mean() if len(x.get(k, [])) else np.nan for x in nullA]
        ev['nullB_' + k] = [x[k].mean() if len(x.get(k, [])) else np.nan for x in nullB]

    ev = ev[ev.valid == 1].reset_index(drop=True).copy()
    keep_idx = np.where(ok)[0]
    nullA = [nullA[i] for i in keep_idx]
    nullB = [nullB[i] for i in keep_idx]

    out = dict(meta=dict(events_listed=int((posts.event == 1).sum()),
                         events_priceable=int(len(P)), events_valid=int(ok.sum()),
                         dropped_stale=[dict(post_id=int(x), coin=c) for x, c, o in
                                        zip(posts[(posts.event == 1) & (posts.priceable == 1)].post_id,
                                            posts[(posts.event == 1) & (posts.priceable == 1)].coin, ok) if not o],
                         nullB_per_month={f'{p} {m}': q['n'] for (p, m), q in nb.items()},
                         nullA_draws=dict(mean=float(np.mean(ev.nullA_n)), zero=int((ev.nullA_n == 0).sum())),
                         cost_a_side=C, stress_a_side=C_STRESS, k_all=K_ALL, k_disc=K_DISC))

    def subset(mask):
        idx = np.where(mask)[0]
        return ev.iloc[idx], [nullA[i] for i in idx], [nullB[i] for i in idx]

    def set_block(mask):
        e, nA, nB = subset(mask)
        if len(e) == 0:
            return dict(n=0)
        days = e.day.to_numpy()
        blk = dict(n=int(len(e)), days=int(e.day.nunique()))
        blk['path'] = {str(x): summary(e[f'r{x}'], days) for x in PATH}
        blk['path_nullA'] = {str(x): float(np.nanmean([np.mean(z[f'r{x}']) if len(z.get(f'r{x}', [])) else np.nan
                                                       for z in nA])) for x in PATH}
        blk['pre'] = {k: dict(event=summary(e[k], days),
                              nullA=float(np.nanmean(e['nullA_' + k])), nullB=float(np.nanmean(e['nullB_' + k])))
                      for k in ['pre10', 'pre60']}
        sp = {}
        for lab, mm in [('all', np.ones(len(e), bool)), ('clear', e.clear_jump.to_numpy() == 1),
                        ('up5m', e.r300.to_numpy() > 0)]:
            if mm.sum() >= 3:
                sp[lab] = {str(x): ratio_of_means(e[f'r{x}'].to_numpy()[mm], e.r300.to_numpy()[mm], days[mm])
                           for x in [5, 30, 60]}
        blk['speed'] = sp
        blk['follower'] = {}
        for d in [5] + DELAYS:
            for h in SALES:
                n = cell_name(d, h)
                blk['follower'][n] = dict(
                    net=summary(e['net_' + n], days), stress=summary(e['stress_' + n], days),
                    liftA=lift_test(e['net_' + n], [z['net_' + n] for z in nA], days),
                    liftB=lift_test(e['net_' + n], [z['net_' + n] for z in nB], days))
        blk['insider'] = dict(net=summary(e.insider, days), liftA=lift_test(e.insider, [z['insider'] for z in nA],
                                                                             days))
        return blk

    coin_mask = ev.coin.isin(COINS).to_numpy()
    disc = (ev.ts < SPLIT).to_numpy()
    sets = {'pooled': coin_mask, 'DOGE': (ev.coin == 'DOGE').to_numpy(), 'BTC': (ev.coin == 'BTC').to_numpy(),
            'ETH': (ev.coin == 'ETH').to_numpy(), 'SHIB': (ev.coin == 'SHIB').to_numpy(),
            'GOVDOGE': (ev.coin == 'GOVDOGE').to_numpy()}
    out['sets'] = {}
    for name, mask in sets.items():
        out['sets'][name] = dict(all=set_block(mask), discovery=set_block(mask & disc),
                                 holdout=set_block(mask & ~disc))
        print('set', name, int(mask.sum()), flush=True)

    # the registered verdict on the follower (all years; pooled, DOGE, BTC)
    bar = 0.05 / K_ALL
    verdict = []
    for name in ['pooled', 'DOGE', 'BTC']:
        for d, h in CELLS:
            f = out['sets'][name]['all']['follower'][cell_name(d, h)]
            passes = (f['net']['n'] >= 30 and f['net']['p_le0'] < bar and f['liftA']['p'] < bar
                      and f['net']['trim'] > 0)
            verdict.append(dict(set=name, cell=cell_name(d, h), n=f['net']['n'], mean=f['net']['mean'],
                                p_le0=f['net']['p_le0'], liftA=f['liftA']['lift'], pA=f['liftA']['p'],
                                trim=f['net']['trim'], passes=bool(passes)))
    out['verdict_follower'] = dict(bar=bar, rows=verdict, any_pass=any(v['passes'] for v in verdict))

    # filters
    filt = {'F1_fresh': ev.fresh7.to_numpy() == 1, 'F2_flat': ev.flat.to_numpy() == 1,
            'F3_jump': ev.jump.to_numpy() == 1, 'F4_usday': ev.us_day.to_numpy() == 1,
            'F5_post': (ev.ptype == 'post').to_numpy()}
    out['filters'] = {}
    qualifiers = []
    for fname, fm in filt.items():
        for side, sm in [('kept', fm), ('other', ~fm)]:
            for per, pm in [('discovery', disc), ('holdout', ~disc), ('all', np.ones(len(ev), bool))]:
                mask = coin_mask & sm & pm
                e, nA, _ = subset(mask)
                days = e.day.to_numpy()
                cells = {}
                for d, h in CELLS:
                    n = cell_name(d, h)
                    if len(e) == 0:
                        cells[n] = dict(net=dict(n=0), liftA=dict(n=0))
                        continue
                    cells[n] = dict(net=summary(e['net_' + n], days),
                                    liftA=lift_test(e['net_' + n], [z['net_' + n] for z in nA], days))
                    if fname == 'F3_jump' and side == 'kept':
                        cells[n]['fade'] = dict(net=summary(e['short_' + n], days),
                                                liftA=lift_test(e['short_' + n], [z['short_' + n] for z in nA], days))
                out['filters'].setdefault(fname, {}).setdefault(side, {})[per] = dict(n=int(len(e)), cells=cells)
            dcells = out['filters'][fname][side]['discovery']['cells']
            for n, c in dcells.items():
                variants = [('long', c)] + ([('fade', c['fade'])] if 'fade' in c else [])
                for kind, cc in variants:
                    if cc['net'].get('n', 0) >= 20 and cc['liftA'].get('p', 1) < 0.05 / K_DISC \
                            and cc['net']['mean'] > 0 and cc['net']['trim'] > 0:
                        qualifiers.append(dict(filter=fname, side=side, cell=n, kind=kind))
        print('filter', fname, flush=True)
    m = len(qualifiers)
    for q in qualifiers:
        c = out['filters'][q['filter']][q['side']]['holdout']['cells'][q['cell']]
        cc = c['fade'] if q['kind'] == 'fade' else c
        q['holdout'] = dict(n=cc['net'].get('n', 0), mean=cc['net'].get('mean'), pA=cc['liftA'].get('p'))
        q['holds'] = bool(cc['net'].get('n', 0) > 0 and cc['liftA'].get('p', 1) < 0.05 / m
                          and cc['net']['mean'] > 0)
    out['qualifiers'] = qualifiers

    # by year
    yrs = {}
    for lab, cm in [('pooled', coin_mask), ('DOGE', (ev.coin == 'DOGE').to_numpy())]:
        for y in sorted(ev.ts.dt.year.unique()):
            mask = cm & (ev.ts.dt.year == y).to_numpy()
            if mask.sum() == 0:
                continue
            e, nA, _ = subset(mask)
            days = e.day.to_numpy()
            n = cell_name(30, 300)
            row = dict(n=int(len(e)), r300=summary(e.r300, days), absr300=float(np.mean(np.abs(e.r300))),
                       r30=float(e.r30.mean()), net=summary(e['net_' + n], days),
                       liftA=lift_test(e['net_' + n], [z['net_' + n] for z in nA], days),
                       nullA_abs300=float(np.nanmean([np.mean(np.abs(z['r300'])) if len(z.get('r300', [])) else
                                                      np.nan for z in nA])))
            if len(e) >= 3:
                row['share30'] = ratio_of_means(e.r30.to_numpy(), e.r300.to_numpy(), days)
                # added after the first run (descriptive): the share done by +5 s and a bot buying at +5 s
                row['share5'] = ratio_of_means(e.r5.to_numpy(), e.r300.to_numpy(), days)
            row['net5'] = summary(e['net_' + cell_name(5, 300)], days)
            row['r5'] = float(e.r5.mean())
            yrs.setdefault(lab, {})[str(y)] = row
    out['years'] = yrs

    # seconds to half the 5-minute move, clear jumps
    half = []
    for _, r in ev[ev.clear_jump == 1].iterrows():
        t = r.ts_ms + np.arange(0, 301) * 1000
        p, st = store.prices(r.pair, t)
        rr = p / p[0] - 1
        target = rr[-1] / 2
        hit = np.where(rr >= target)[0]
        half.append(int(hit[0]) if len(hit) else 300)
    out['half_time_clear'] = dict(n=len(half), median=float(np.median(half)) if half else None,
                                  share_by5=float(np.mean(np.array(half) <= 5)) if half else None,
                                  share_by30=float(np.mean(np.array(half) <= 30)) if half else None)

    cols = ['post_id', 'ts_utc', 'coin', 'pair', 'ptype', 'posts_in_event', 'fresh7', 'us_day', 'flat', 'jump',
            'clear_jump', 'pre10_decile', 'nullA_n'] + [f'r{x}' for x in PATH] + ['r20', 'pre10', 'pre60'] + \
        [c for c in ev.columns if c.startswith(('net_', 'stress_', 'short_', 'nullA_net', 'nullB_net', 'insider',
                                                'nullA_short'))]
    cols = list(OrderedDict.fromkeys(cols))
    ev[cols].to_csv(a.out_events, index=False, float_format='%.6g')
    with open(a.out_json, 'w') as f:
        json.dump(out, f, indent=1, default=float)
    print('done: valid events', int(ok.sum()), 'of', len(P), '; qualifiers', m, flush=True)


if __name__ == '__main__':
    main()
