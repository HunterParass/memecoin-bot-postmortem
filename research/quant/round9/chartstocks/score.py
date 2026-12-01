"""The scored years (entries Jan 2, 2019 - Nov 30, 2026), run once for the frozen choices (PLAN.md sections 6-10).

Writes results.json: the 5 frozen tests with the bar, the nulls, costs x2 / zero cost, long and short sides, a
$2,000 and a $700 account, the paper's distribution test and the average paths on the scored years, the pattern
frequencies by period, and the context numbers (T-bills, SPY, BTC, staking, the memecoin rule)."""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)) + '/'
sys.path.insert(0, HERE)
import common  # noqa: E402
import core  # noqa: E402
import fit  # noqa: E402
import patterns as PT  # noqa: E402


def yahoo_close(sym, field):
    """Daily series from the one Yahoo request per symbol (context only)."""
    j = json.load(open(common.S + f'yahoo/{sym}.json'))['chart']['result'][0]
    ts = np.array(j['timestamp'], 'datetime64[s]').astype('datetime64[D]')
    if field == 'adjclose':
        v = np.array(j['indicators']['adjclose'][0]['adjclose'], float)
    else:
        v = np.array(j['indicators']['quote'][0]['close'], float)
    ok = np.isfinite(v)
    return ts[ok], v[ok]


def value_between(ts, v, a, b):
    """Close on the last day <= a and on the last day <= b."""
    ia = np.searchsorted(ts, np.datetime64(a), side='right') - 1
    ib = np.searchsorted(ts, np.datetime64(b), side='right') - 1
    return float(v[ia]), float(v[ib]), str(ts[ia]), str(ts[ib])


def main():
    P, det = fit.load()
    frozen = json.load(open(HERE + 'frozen.json'))['frozen']
    s0 = P.idx('2019-01-02')
    end = P.T - 1
    d0, fit_end = fit.fit_range(P)
    yrs = (end - s0) / 252
    res = {'period': [str(P.dates[s0]), str(P.dates[end])], 'years': yrs, 'tests': {}}
    for t, f in frozen.items():
        o, tr, r = core.evaluate(P, det, t, f['H'], s0, end, seed=common.SEED)
        o['label'] = f['label']
        o['slots_2000'] = core.slots(P, tr, s0, end, 10, 2000.0, seed=common.SEED)
        o['slots_700'] = core.slots(P, tr, s0, end, 7, 700.0, seed=common.SEED)
        price = P.px[tr['e'], tr['j']]
        o['share_entries_price_above_200'] = float((price > 200).mean()) if len(price) else 0.0
        o['share_entries_price_above_100'] = float((price > 100).mean()) if len(price) else 0.0
        o['median_entry_price'] = float(np.median(price)) if len(price) else 0.0
        o['by_pattern'] = {}
        net = core.trade_returns(P, tr)
        for k in np.unique(tr['p']):
            sel = tr['p'] == k
            for sgn in (1, -1):
                ss = sel & (tr['s'] == sgn)
                if ss.any():
                    o['by_pattern'][f'{PT.NAMES[k]} {"long" if sgn > 0 else "short"}'] = {
                        'trades': int(ss.sum()), 'avg_net': float(net[ss].mean()),
                        'hit_rate': float((net[ss] > 0).mean())}
        res['tests'][t] = o
        print(t, f['H'], o['trades'], 'growth', round(o['strategy']['growth_a_year'], 4), 'bench',
              round(o['benchmark']['growth_a_year'], 4), 'P', o['P_beats_holding'], 'null',
              o['null_same_stock_share_at_least_as_good'], 'pass', o['passes'], flush=True)

    res['ks_scored'] = core.ks_table(P, det, s0, end)
    res['paths_scored'] = core.paths(P, det, s0, end, seed=common.SEED)

    # Frequencies by period (detections on member days; windows of 38 real closes ending on a member day)
    st = ~P.is_etf
    okw = np.zeros(P.real.shape, bool)
    rr = P.real.astype(int)
    cs = np.concatenate([np.zeros((1, P.N), int), np.cumsum(rr, 0)])
    okw[PT.W - 1:] = (cs[PT.W:] - cs[:-PT.W]) == PT.W
    freq = {}
    for lab, a, b in [('fit', d0, fit_end), ('scored', s0, end)]:
        rows = np.zeros(P.T, bool)
        rows[a:b + 1] = True
        win_st = int((okw & P.member & rows[:, None])[:, st].sum())
        win_etf = int((okw & rows[:, None])[:, ~st].sum())
        inp = (det['D'] >= a) & (det['D'] <= b)
        f_ = {'stock_windows': win_st, 'etf_windows': win_etf}
        for k, n in enumerate(PT.NAMES):
            cst = int(((det['pat'] == k) & inp & st[det['col']]).sum())
            cet = int(((det['pat'] == k) & inp & ~st[det['col']]).sum())
            f_[n] = {'stocks': cst, 'per_1000_windows': 1000 * cst / win_st, 'per_stock_year': 252 * cst / win_st,
                     'etfs': cet}
        freq[lab] = f_
    res['frequencies'] = freq

    # Context over the scored period (entries from the close of Jan 2, 2019 to Nov 30, 2026)
    a, b = str(P.dates[s0]), str(P.dates[end])
    tb = P.tbill[s0 + 1:end + 1]
    ctx = {'tbills': core.summary(tb, tb), 'ew_members': core.summary(P.ew[s0 + 1:end + 1], tb),
           'spy_price': core.summary(P.R[s0 + 1:end + 1, list(P.ticks).index('SPY')], tb)}
    for e in common.ETFS:
        ctx[f'{e}_price'] = core.summary(P.R[s0 + 1:end + 1, list(P.ticks).index(e)], tb)
    ctx['etf_trio'] = core.summary(P.etf_bench[s0 + 1:end + 1], tb)
    try:
        ts, v = yahoo_close('SPY', 'adjclose')
        va, vb, da, db = value_between(ts, v, a, b)
        ctx['spy_total_return'] = {'from': da, 'to': db, 'usd_2000_became': 2000 * vb / va,
                                   'growth_a_year': (vb / va) ** (1 / yrs) - 1}
    except Exception as ex:  # context only
        ctx['spy_total_return'] = {'error': str(ex)[:100]}
    try:
        ts, v = yahoo_close('BTC-USD', 'close')
        va, vb, da, db = value_between(ts, v, a, b)
        px_ = v[(ts >= np.datetime64(a)) & (ts <= np.datetime64(b))]
        dd = float((px_ / np.maximum.accumulate(px_) - 1).min())
        ctx['btc'] = {'from': da, 'to': db, 'usd_2000_became': 2000 * vb / va,
                      'growth_a_year': (vb / va) ** (1 / yrs) - 1, 'worst_drawdown': dd}
    except Exception as ex:
        ctx['btc'] = {'error': str(ex)[:100]}
    ctx['sol_staking_5pct'] = {'usd_2000_became_from_yield_alone': 2000 * 1.05 ** yrs,
                               'note': 'the staking yield only (~5% a year, assumed); SOL price moves not included'}
    ctx['memecoin_rule'] = 'about -5% a trade (from the brief)'
    res['context'] = ctx
    json.dump(res, open(HERE + 'results.json', 'w'), indent=1)


if __name__ == '__main__':
    main()
