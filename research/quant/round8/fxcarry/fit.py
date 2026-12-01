"""Fit years only (decision months Feb 1999 - Dec 2016): the relation behind each rule, all five rules, and V4's one
setting (PLAN.md sections 4, 5 and 10). Every series is cut at the end of decision month Dec 2016 before anything is
computed. Writes fit_results.json and frozen.json."""
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402

GRID_T = [20, 25, 30]
DEFAULT_T = 25
NAMED = ['2008-09', '2008-10', '2008-11', '2008-12', '2011-08', '2015-01']


def relation(p, months, sigfun):
    """Average next-month excess return (rx, % a year) by signal rank (1 = highest) and the top-3 minus bottom-3
    gap."""
    by_rank = {k: [] for k in range(1, len(p.curs) + 1)}
    gaps = []
    for m in months:
        s = sigfun(m)
        if s is None:
            continue
        order = sorted(s.index, key=lambda c: (-s[c], c))
        rx = p.rx.loc[m]
        for k, c in enumerate(order, 1):
            by_rank[k].append(rx[c])
        gaps.append(np.mean([rx[c] for c in order[:3]]) - np.mean([rx[c] for c in order[-3:]]))
    g = np.array(gaps)
    return {'months': len(g), 'first': str(months[0]) if len(months) else None,
            'rx_by_rank_pct_a_year': {k: round(float(np.mean(v) * 1200), 2) for k, v in by_rank.items()},
            'top3_minus_bottom3_pct_a_year': round(float(g.mean() * 1200), 2),
            't_stat': round(float(g.mean() / g.std(ddof=1) * np.sqrt(len(g))), 2),
            'share_months_positive': round(float(np.mean(g > 0)), 3)}


def stats(p, res, months):
    rf = C.tbill(p, months).to_numpy()
    s = C.summarize(res['net'].to_numpy(), rf)
    s.update({'first': str(months[0]), 'last': str(months[-1]),
              'gross_cagr': C.cagr(res['gross'].to_numpy()), 'cost_pct_a_year': float(res['cost'].mean() * 1200),
              'trades_a_month': float(res['trades'].mean()), 'turnover_a_month': float(res['turnover'].mean())})
    worst = res['net'].sort_values().head(5)
    s['worst_5_months'] = [[str(k), round(float(v) * 100, 2)] for k, v in worst.items()]
    s['named_months_pct'] = {m: round(float(res['net'].get(pd.Period(m, 'M'), np.nan)) * 100, 2) for m in NAMED}
    yrs = res['net'].groupby(res.index.year).apply(lambda r: float(np.prod(1 + r) - 1))
    s['calendar_years_pct'] = {int(y): round(v * 100, 2) for y, v in yrs.items()}
    return s


def main():
    p = C.build(C.G10, cut=C.FIT_END)
    assert p.months[-1] == C.FIT_END and p.spot.index[-1] <= C.FIT_END and p.rate.index[-1] <= C.FIT_END - 1
    months = [m for m in p.months if m <= C.FIT_END]
    out = {'cut': str(C.FIT_END), 'data_last_spot': str(p.spot.index[-1]), 'data_last_rate': str(p.rate.index[-1])}
    rel = {'carry_rate_m_minus_2': relation(p, months, lambda m: p.carry_signal(m))}
    for n in (1, 3, 6, 12):
        rel[f'momentum_{n}m'] = relation(p, months, lambda m, n=n: p.mom_signal(m, n))
    out['relation'] = rel

    rules = {}
    for rule in ['V1', 'V2', 'V3', 'V5', 'EW']:
        ms = C.runnable(p, rule, months)
        rules[rule] = stats(p, C.run(p, rule, ms), ms)
    grid = {}
    for T in GRID_T:
        ms = C.runnable(p, 'V4', months, setting={'T': T})
        res = C.run(p, 'V4', ms, setting={'T': T})
        grid[T] = stats(p, res, ms)
        grid[T]['months_off'] = int(sum(1 for w in res['w'] if all(abs(v) < 1e-12 for v in w.values())))
    sh = {T: grid[T]['sharpe'] for T in GRID_T}
    best = max(GRID_T, key=lambda T: (sh[T], -abs(T - DEFAULT_T)))
    chosen = best if sh[best] > sh[DEFAULT_T] + 0.02 else DEFAULT_T
    out['V4_grid'] = grid
    out['V4_choice'] = {'sharpe_by_T': sh, 'best': best, 'chosen': chosen,
                        'rule': 'keep 25 unless another T is more than 0.02 Sharpe higher'}
    rules['V4'] = grid[chosen]
    ms = [m for m in months if m >= pd.Period('1999-02', 'M')]
    rules['TBILL'] = C.summarize(C.tbill(p, ms).to_numpy(), C.tbill(p, ms).to_numpy())
    rules['TBILL'].update({'first': str(ms[0]), 'last': str(ms[-1])})
    # the common window, Feb 2000 - Dec 2016
    common = [m for m in months if m >= pd.Period('2000-02', 'M')]
    cw = {}
    for rule, st in [('V1', None), ('V2', None), ('V3', None), ('V4', {'T': chosen}), ('V5', None), ('EW', None)]:
        cw[rule] = stats(p, C.run(p, rule, common, setting=st), common)
    cw['TBILL'] = C.summarize(C.tbill(p, common).to_numpy(), C.tbill(p, common).to_numpy())
    out['rules_own_window'] = rules
    out['rules_common_window_2000_02_2016_12'] = cw
    with open(C.HERE + 'fit_results.json', 'w') as f:
        json.dump(out, f, indent=1, default=str)
    frozen = {
        'written': 'fit.py, fit years only (decision months Feb 1999 - Dec 2016)',
        'universe': C.G10,
        'V1': 'carry long-only: top 3 of the 10 by the OECD 3-month rate of month m-2, 1/3 each, USD slot = T-bills',
        'V2': 'carry long-short: long top 3, short bottom 3 of the 10 (1/3 each), on T-bills',
        'V3': 'momentum long-short: 12-month excess return, long top 3, short bottom 3, on T-bills',
        'V4': {'rule': 'V2, overlay off when VIX closed above T on the last trading day of m-1', 'T': chosen},
        'V5': 'half V2 plus half V3 (netted), on T-bills',
        'costs': {'etf_expense_a_year': C.ETF_EXP, 'etf_per_side': C.ETF_SIDE, 'tbill_per_side': C.TBILL_SIDE,
                  'fx_per_side': C.FX_SIDE, 'financing_a_year_g10': C.FIN_G10, 'financing_a_year_em': C.FIN_EM},
        'scored_months': [str(C.SCORE_START), str(C.SCORE_END)],
        'bar': {'alpha_each': C.ALPHA, 'block': C.BLOCK, 'nboot': C.NBOOT, 'nrand': C.NRAND, 'seed': C.SEED},
    }
    with open(C.HERE + 'frozen.json', 'w') as f:
        json.dump(frozen, f, indent=1)
    # short console summary
    print('relation (fit):')
    for k, v in rel.items():
        print(' ', k, v['months'], 'gap %.2f%%/yr t=%.2f' % (v['top3_minus_bottom3_pct_a_year'], v['t_stat']),
              v['rx_by_rank_pct_a_year'])
    print('V4 Sharpe by T:', {T: round(s, 3) for T, s in sh.items()}, '-> T =', chosen)
    for k, s in rules.items():
        print(f"  {k:6s} {s.get('first')}..{s.get('last')} cagr {s['cagr']*100:6.2f}% sharpe {s['sharpe']:.2f} "
              f"maxdd {s['max_dd']*100:6.1f}% end ${s['end_2000']:,.0f}")


if __name__ == '__main__':
    main()
