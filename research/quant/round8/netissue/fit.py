"""The fit months only (to Dec 31, 2021): the relation by issuance fifth, the 20 grid runs and the frozen choices.

The panel is cut at FIT_END before anything is computed, so no later price can be touched.
Writes train_results.json and frozen.json (PLAN.md sections 5 and 8)."""
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402
import core  # noqa: E402
import issuance  # noqa: E402


def months_in(me, P, lo, hi):
    d = P['dates'][me]
    return (d >= lo) & (d <= hi)


def relation(P, d0, label):
    """Next-year (June formations) and next-month (monthly formations) gross return by issuance fifth."""
    out = {}
    for win in core.WINDOWS if core.POOL_NEED == ('i12', 'i36') else ('i12',):
        yearly, monthly_ = {}, {}
        for q in range(1, 6):
            sel, _, _, _ = core.selections(P, f'Q{q}', win, 'yearly', d0)
            V, _ = core.run(P, sel, cost_mult=0.0)
            ts = [t for t, _ in sel]
            yr = []
            for a, b in zip(ts[:-1], ts[1:]):
                yr.append([str(P['dates'][a].date()), float(V[0, b] / V[0, a] - 1)])
            yearly[q] = {'by_year': yr, 'mean': float(np.mean([x[1] for x in yr])) if yr else None,
                         'n_stocks': float(np.mean([len(c) for _, c in sel]))}
            selm, _, _, _ = core.selections(P, f'Q{q}', win, 'monthly', d0)
            Vm, _ = core.run(P, selm, cost_mult=0.0)
            r, me = core.monthly(Vm, P, selm[0][0])
            ok = months_in(me, P, P['dates'][0], core.FIT_END)
            monthly_[q] = {'mean_month_x12': float(r[0][ok].mean() * 12), 'n_months': int(ok.sum())}
        out[win] = {'yearly_june': yearly, 'monthly': monthly_}
    return {label: out}


def main():
    splits = issuance.split_list()
    P = core.prepare(core.load_panel(end=core.FIT_END), splits)
    d0 = core.start_row(P)
    res = {'D0': str(P['dates'][d0].date()), 'fit_end': str(core.FIT_END.date()), 'runs': [], 'relation': {}}
    print('D0', res['D0'], flush=True)

    # 1. The relation first (PLAN.md section 8, item 1).
    res['relation'].update(relation(P, d0, 'pool_both_windows'))
    core.POOL_NEED = ('i12',)
    d12 = core.start_row(P, need='i12')
    res['D0_i12_only'] = str(P['dates'][d12].date())
    res['relation'].update(relation(P, d12, 'i12_only_from_' + res['D0_i12_only']))
    core.POOL_NEED = ('i12', 'i36')
    print('relation done', flush=True)

    # 2. The grid.
    ew_cache = {}
    first_trade = d0 + 1
    spy_r = core.series_monthly(P['spy'], P, first_trade)
    rf = core.rf_monthly(P, first_trade)
    for v in ('V1', 'V2', 'V3', 'V4'):
        for win in core.WINDOWS:
            for sched in core.SCHEDS:
                for n in (core.GRID_N if v == 'V3' else (None,)):
                    sel, short, ew, _ = core.selections(P, v, win, sched, d0, n=n)
                    assert sel[0][0] == first_trade
                    if sched not in ew_cache:
                        Ve, _ = core.run(P, ew)
                        ew_cache[sched] = core.monthly(Ve, P, first_trade)[0][0]
                    e = ew_cache[sched]
                    V, st = core.run(P, sel)
                    r = core.monthly(V, P, first_trade)[0][0]
                    yrs = len(r) / 12
                    row = {'variant': v, 'window': win, 'schedule': sched, 'N': n,
                           'months': len(r), 'cagr': float(np.prod(1 + r) ** (1 / yrs) - 1),
                           'cagr_ew': float(np.prod(1 + e) ** (1 / yrs) - 1),
                           'cagr_spy': float(np.prod(1 + spy_r) ** (1 / yrs) - 1),
                           'gap_ew_year': float((np.log1p(r) - np.log1p(e)).mean() * 12),
                           'gap_spy_year': float((np.log1p(r) - np.log1p(spy_r)).mean() * 12),
                           'sharpe': float(core.sharpe(r, rf)), 'sharpe_ew': float(core.sharpe(e, rf)),
                           'turnover_year': float(np.sum(st['turnover'][1:]) / yrs),
                           'cost_year': float(np.sum(st['cost']) / yrs),
                           'avg_holdings': float(np.mean([len(c) for _, c in sel])),
                           'names_added_per_rebalance': float(np.mean(core.added(sel)[1:]))}
                    if v == 'V4':
                        Vs, sts = core.run(P, short)
                        s = core.monthly(Vs, P, first_trade)[0][0]
                        x = r - s - core.BORROW / 12
                        row.update(spread_year=float(x.mean() * 12), long_cagr=row['cagr'],
                                   short_cagr=float(np.prod(1 + s) ** (1 / yrs) - 1),
                                   cost_year=row['cost_year'] + float(np.sum(sts['cost']) / yrs))
                        row['criterion'] = row['spread_year']
                    else:
                        row['criterion'] = row['gap_ew_year']
                    res['runs'].append(row)
                    print(v, win, sched, n, round(row['criterion'], 4), flush=True)
    frozen = {}
    for v in ('V1', 'V2', 'V3', 'V4'):
        runs = [r for r in res['runs'] if r['variant'] == v]
        b = max(runs, key=lambda r: r['criterion'])
        frozen[v] = {'window': b['window'], 'schedule': b['schedule'], 'N': b['N'], 'fit_criterion': b['criterion']}
    res['frozen'] = frozen
    json.dump(res, open(common.HERE + 'train_results.json', 'w'), indent=1)
    json.dump({'D0': res['D0'], 'frozen': frozen}, open(common.HERE + 'frozen.json', 'w'), indent=1)
    print(json.dumps(frozen, indent=1))


if __name__ == '__main__':
    main()
