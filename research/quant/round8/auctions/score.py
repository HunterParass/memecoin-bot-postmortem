"""The scored run, once (PLAN.md section 7): the 5 frozen rules on Jan 2, 2019 - Nov 30, 2026, plus context (stress
cost, paper defaults, benchmarks, scored-period event paths). Writes results.json and TABLES.md."""
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402
import engine as E  # noqa: E402
import fit  # noqa: E402


def bench(r, lo, hi):
    sel = (r.index >= pd.Timestamp(lo)) & (r.index <= pd.Timestamp(hi))
    days = r.index[sel]
    rb = r.BILL.to_numpy()[sel]
    out = {}
    for t in ['IEF', 'TLT', 'SPY', 'BILL']:
        x = r[t].to_numpy()[sel]
        yr = pd.Series(np.log1p(x), index=days).groupby(days.year).sum()
        out[t] = dict(cagr=E.cagr(x, days), end_2000=float(2000 * np.prod(1 + x)), mdd=E.max_drawdown(x),
                      sharpe=E.sharpe(x, rb) if t != 'BILL' else None,
                      yearly={int(y): float(np.expm1(v)) for y, v in yr.items()})
    return out


def main():
    fz = json.load(open(common.HERE + 'frozen.json'))
    lo, hi = fz['score']
    draws, seed = fz['draws'], fz['seed']
    r, cal = E.panel()
    a = E.auction_positions(cal, common.load_auctions())
    res = dict(period=[lo, hi], tests={}, stress={}, defaults={}, bench=bench(r, lo, hi))
    for t, f in fz['frozen'].items():
        prm = f['prm']
        res['tests'][t] = E.evaluate(t, prm, a, r, cal, lo, hi, fz['cost'], draws, seed)
        res['stress'][t] = E.evaluate(t, prm, a, r, cal, lo, hi, common.COST_STRESS, draws, seed)
        if prm != f['default']:
            res['defaults'][t] = E.evaluate(t, f['default'], a, r, cal, lo, hi, fz['cost'], draws, seed)
        o = res['tests'][t]
        print(t, prm, 'cagr %.2f%% fund %.2f%% bill %.2f%%' % (o['cagr'] * 100, o['cagr_fund'] * 100,
                                                              o['cagr_bill'] * 100),
              'P fund %.4f bill %.4f random %.4f (non-auction %.4f) passes %s' % (
                  o['p_fund'], o['p_bill'], o['p_random'], o['p_random_nonauction'], o['passes']), flush=True)
    res['paths'] = fit.paths(a, r, common.load_curve(), lo, hi)
    with open(common.HERE + 'results.json', 'w') as f:
        json.dump(res, f, indent=1)
    write_md(res, fz)


def pct(x, d=2):
    return f'{x * 100:+.{d}f}%'


def write_md(res, fz):
    lo, hi = res['period']
    L = [f'# Scored run (once): {lo} to {hi}', '', 'Written by `score.py`. Main cost 2 bp a switch unless noted. '
         'P values: one-sided; "random" = the share of 10,000 random-timing paths (every within-month rotation) '
         'that did at least as well (the uncentred position); "non-auction" = the first-written random null '
         '(context only, Amendment 7).', '']
    L += ['## 1. The 5 frozen tests', '',
          '| Test | Setting | Yearly return | Hold the fund | T-bills | $2,000 became | Hold fund: $2,000 | '
          'P vs fund | P vs T-bills | P random | P non-auction | P vs fund (monthly) | Passes? |',
          '|---|---|---|---|---|---|---|---|---|---|---|---|---|']
    for t, o in res['tests'].items():
        L.append(f"| {t} {E.NAMES[t]} | {o['prm']} | {pct(o['cagr'])} | {pct(o['cagr_fund'])} | "
                 f"{pct(o['cagr_bill'])} | ${o['end_2000']:,.0f} | ${o['end_2000_fund']:,.0f} | {o['p_fund']:.4f} | "
                 f"{o['p_bill']:.4f} | {o['p_random']:.4f} | {o['p_random_nonauction']:.4f} | "
                 f"{o['p_fund_monthly']:.4f} | {'yes' if o['passes'] else 'no'} |")
    L += ['', '## 2. More numbers for each test', '',
          '| Test | Time in fund | Switches a year | Worst drop | Fund\'s worst drop | Sharpe | Fund\'s Sharpe | '
          'Gap vs fund a year | Gap vs T-bills a year | Random paths\' median yearly return |',
          '|---|---|---|---|---|---|---|---|---|---|']
    for t, o in res['tests'].items():
        L.append(f"| {t} | {o['share_in'] * 100:.0f}% | {o['switches_per_year']:.0f} | {pct(o['mdd'], 1)} | "
                 f"{pct(o['mdd_fund'], 1)} | {o['sharpe']:.2f} | {o['sharpe_fund']:.2f} | "
                 f"{pct(o['gap_fund_per_year'])} | {pct(o['gap_bill_per_year'])} | {pct(o['random_median_cagr'])} |")
    L += ['', '## 3. Stress cost (12 bp a switch: $1 commissions on $2,000)', '',
          '| Test | Yearly return | $2,000 became | P vs fund | P vs T-bills | P random |', '|---|---|---|---|---|---|']
    for t, o in res['stress'].items():
        L.append(f"| {t} | {pct(o['cagr'])} | ${o['end_2000']:,.0f} | {o['p_fund']:.4f} | {o['p_bill']:.4f} | "
                 f"{o['p_random']:.4f} |")
    if res['defaults']:
        L += ['', '## 4. Paper-default settings where the fit chose another (context, not a test)', '',
              '| Test | Setting | Yearly return | $2,000 became | P vs fund | P vs T-bills | P random |',
              '|---|---|---|---|---|---|---|']
        for t, o in res['defaults'].items():
            L.append(f"| {t} | {o['prm']} | {pct(o['cagr'])} | ${o['end_2000']:,.0f} | {o['p_fund']:.4f} | "
                     f"{o['p_bill']:.4f} | {o['p_random']:.4f} |")
    L += ['', '## 5. Benchmarks over the same days', '', '| Hold | Yearly return | $2,000 became | Worst drop | Sharpe |',
          '|---|---|---|---|---|']
    for t, o in res['bench'].items():
        sh = f"{o['sharpe']:.2f}" if o['sharpe'] is not None else '-'
        L.append(f"| {t} | {pct(o['cagr'])} | ${o['end_2000']:,.0f} | {pct(o['mdd'], 1)} | {sh} |")
    L += ['', '## 6. Each year (total return)', '']
    yrs = sorted(res['bench']['IEF']['yearly'])
    L.append('| Year | ' + ' | '.join(f'{t}' for t in res['tests']) + ' | IEF | TLT | T-bills | SPY |')
    L.append('|---|' + '---|' * (len(res['tests']) + 4))
    for y in yrs:
        cells = [pct(res['tests'][t]['yearly'][y]['rule'], 1) for t in res['tests']]
        cells += [pct(res['bench'][k]['yearly'][y], 1) for k in ['IEF', 'TLT', 'BILL', 'SPY']]
        L.append(f'| {y} | ' + ' | '.join(cells) + ' |')
    L += ['', '## 7. Scored-period event paths (descriptive)', '']
    keys = [k for k in res['paths'] if 'yield' not in k]
    L += ['| Series | Auctions | Before (-4..0): mean (s.e.) | After (+1..+5): mean (s.e.) | After minus before (t) |',
          '|---|---|---|---|---|']
    for k in keys:
        w = res['paths'][k]['windows']
        L.append(f"| {k} | {w['n']} | {w['pre_minus4_to_0']['mean_bp']:+.1f} ({w['pre_minus4_to_0']['se_bp']:.1f}) | "
                 f"{w['post_1_to_5']['mean_bp']:+.1f} ({w['post_1_to_5']['se_bp']:.1f}) | "
                 f"{w['post_minus_pre']['mean_bp']:+.1f} (t = {w['post_minus_pre']['t']:.2f}) |")
    L += ['', '| Day | ' + ' | '.join(keys[:3]) + ' |', '|---|---|---|---|']
    for j in range(-5, 6):
        cells = [f"{res['paths'][k]['by_day'][j]['mean_bp']:+.1f} ({res['paths'][k]['by_day'][j]['se_bp']:.1f})"
                 for k in keys[:3]]
        L.append(f'| {j:+d} | ' + ' | '.join(cells) + ' |')
    yk = [k for k in res['paths'] if 'yield' in k]
    L += ['', '| Day | ' + ' | '.join(yk) + ' |', '|---|---|---|']
    for j in range(-5, 6):
        cells = [f"{res['paths'][k]['by_day'][j]['mean_bp']:+.2f} ({res['paths'][k]['by_day'][j]['se_bp']:.2f})"
                 for k in yk]
        L.append(f'| {j:+d} | ' + ' | '.join(cells) + ' |')
    with open(common.HERE + 'TABLES.md', 'w') as f:
        f.write('\n'.join(L) + '\n')


if __name__ == '__main__':
    main()
