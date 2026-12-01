"""All tables (TABLES.md) from checks.json, seam.json, train_results.json, frozen.json, results.json, context.json.

Usage: python -I report.py [folder]   (default: this folder)."""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402

NAMES = {'T1': 'T1 skip a fifth (long only)', 'T2': 'T2 long-short, level', 'T3': 'T3 long-short, jump',
         'T4': 'T4 shorts leaving, N stocks', 'T5': 'T5 least shorted, N stocks'}


def load(d, f):
    p = d + f
    return json.load(open(p)) if os.path.exists(p) else None


def pct(x, k=1):
    return '' if x is None else f'{100 * x:+.{k}f}%'


def p0(x, k=1):
    return '' if x is None else f'{100 * x:.{k}f}%'


def cfg_s(c):
    s = f"L={c['L']}, {c['kind']}, {'high ratio bad' if c['dir'] == 'high_bad' else 'high ratio good'}"
    return s + (f", N={c['N']}" if 'N' in c else '')


def table(cols, rows):
    out = ['| ' + ' | '.join(cols) + ' |', '|' + '---|' * len(cols)]
    out += ['| ' + ' | '.join(str(x) for x in r) + ' |' for r in rows]
    return '\n'.join(out) + '\n'


def main():
    d = (sys.argv[1] if len(sys.argv) > 1 else common.HERE).rstrip('/') + '/'
    ck, seam, tr, fz, res, ctx = (load(d, f) for f in ('checks.json', 'seam.json', 'train_results.json',
                                                       'frozen.json', 'results.json', 'context.json'))
    L = ['# FINRA short volume: all tables\n', 'Made by `report.py` from the JSON files in this folder. Returns are '
         'price returns (no dividends). "Gap" = growth a year over the benchmark (mean monthly log return '
         'difference x 12).\n']
    if ck:
        L.append('## 1. Data checks\n')
        for key in ('coverage_by_year', 'finra_coverage_by_year', 'ratio_by_year', 'finra_share_of_volume',
                    'missing_price_share_by_ratio_fifth'):
            x = ck[key]
            L.append(f'**{key}**' + (f" ({x['note']})" if 'note' in x else '') + '\n')
            L.append(table(x['cols'], x['rows']))
        L.append(f"Companies: {ck['companies']}. FINRA days missing: {len(ck['finra_missing_days'])} "
                 f"({', '.join(ck['finra_missing_days'][:12])}{' ...' if len(ck['finra_missing_days']) > 12 else ''})."
                 f" Mean member ratio 20 days before / after the Aug 1, 2018 seam: "
                 f"{ck['seam_ratio_20d_before_after']}. Member-day moves beyond +-50%: "
                 f"{len(ck['moves_beyond_50pct'])}. 10x cuts: {ck['ten_x_cuts']}. Fixes: {ck['fixes']}.\n")
        miss = ck['priced_members_missing_in_finra_over_20_days']
        L.append(f'Priced members missing from FINRA on more than 20 member-days: {miss}\n')
    if seam:
        L.append(f"**Seam check** (facility sum vs consolidated, 24 days): passes = {seam['passes']}; "
                 f"{seam['overall']}\n")
    if tr:
        L.append(f"## 2. Fitting years ({tr['span'][0]} - {tr['span'][1]}): next-period return by fifth, before "
                 'costs\n')
        L.append('Each fifth\'s mean next-period return minus the mean of all eligible stocks (fifth 1 = lowest '
                 'ratio or biggest drop). t = Newey-West t-value. Top minus bottom a year = fifth 5 minus fifth 1, '
                 'times periods a year.\n')
        rows = []
        for k, v in tr['relation'].items():
            rows.append([k, v['periods']] + [pct(x, 3) for x in v['fifth_mean_excess']]
                        + [f"{v['top_minus_bottom_t']:.2f}", pct(v['top_minus_bottom_year'], 1),
                           p0(v['share_periods_top_above_bottom'], 0)])
        L.append(table(['signal', 'periods', 'fifth 1', '2', '3', '4', 'fifth 5', 't (5 minus 1)',
                        '5 minus 1 a year', 'periods 5 > 1'], rows))
        L.append('## 3. The grid on the fitting years (after costs; the chosen point per test in bold)\n')
        rows = []
        for k, v in tr['grid'].items():
            t = k.split()[0]
            mark = fz and fz['frozen'][t] == v['cfg']
            b = '**' if mark else ''
            rows.append([t, b + cfg_s(v['cfg']) + b, pct(v['gap_year']), pct(v['gap_year_before_costs']),
                         p0(v['cost_year']), f"{v['rebalances_year']:.0f}",
                         '/'.join(f'{x:.1f}' for x in v['names_replaced'])])
        L.append(table(['test', 'grid point', 'gap a year', 'before costs', 'costs a year', 'rebalances a year',
                        'names replaced (long/short)'], rows))
        L.append('**The chosen points on the fitting years**\n')
        rows = []
        for t, v in tr['chosen'].items():
            rows.append([NAMES[t], cfg_s(v['cfg']), p0(v['cagr']), p0(v['bench_cagr']), pct(v['gap_year']),
                         f"{v['p_centred']:.4f}", f"{v['position_200']:.3f}", pct(v['random_median_gap_year'])])
        L.append(table(['test', 'frozen', 'a year', 'benchmark a year', 'gap', 'P (centred)',
                        'random position (200)', 'random median gap'], rows))
        L.append(f"Equal-weight index on the fitting years: {p0(tr['ew_index']['cagr'])} a year, costs "
                 f"{p0(tr['ew_index']['cost_year'], 2)} a year.\n")
    if res:
        L.append(f"## 4. Scored years ({res['span'][0]} - {res['span'][1]}, {res['months']} months), run once\n")
        rows = []
        for t, v in res['tests'].items():
            rows.append([NAMES[t], cfg_s(v['cfg']), p0(v['cagr']), f"${v['end_2000']:,.0f}",
                         f"{p0(v['bench_cagr'])} / ${v['bench_end_2000']:,.0f}", pct(v['gap_year']),
                         f"{v['p_centred']:.4f} / {v['p_uncentred']:.4f}", f"{v['position']:.3f}",
                         f"{v['sharpe']:.2f}", p0(v['max_dd'], 0), p0(v['months_ahead'], 0),
                         'yes' if v['passes'] else 'no'])
        L.append(table(['test', 'frozen', 'a year', '$2,000 became', 'benchmark (a year / $2,000)', 'gap a year',
                        'P centred / uncentred', 'random position', 'Sharpe', 'worst fall', 'months ahead',
                        'passes'], rows))
        e, s, b = res['ew_index'], res['spy'], res['tbills']
        L.append(f"Equal-weight index: {p0(e['cagr'])} a year, $2,000 -> ${e['end_2000']:,.0f}, worst fall "
                 f"{p0(e['max_dd'], 0)}, Sharpe {e['sharpe']:.2f}, costs {p0(e['cost_year'], 2)} a year, "
                 f"{e['stocks']} stocks at the end. SPY (price only): {p0(s['cagr'])} a year, $2,000 -> "
                 f"${s['end_2000']:,.0f}, worst fall {p0(s['max_dd'], 0)}, Sharpe {s['sharpe']:.2f}. T-bills: "
                 f"{p0(b['cagr'])} a year, $2,000 -> ${b['end_2000']:,.0f}.\n")
        L.append('**Costs and turnover (scored years)**\n')
        rows = []
        for t, v in res['tests'].items():
            rows.append([NAMES[t], pct(v['gap_year_before_costs']), pct(v['gap_year']), pct(v['gap_year_stress']),
                         p0(v['cost_year']), f"{v['turnover_year']:.1f}x", f"{v['rebalances_year']:.0f}",
                         '/'.join(f'{x:.1f}' for x in v['names_replaced']), '/'.join(str(x) for x in v['size_last']),
                         pct(v['gap_year_vs_spy']), pct(v['random_median_gap_year']),
                         ' to '.join(pct(x) for x in v['random_p5_p95_gap_year'])])
        L.append(table(['test', 'gap before costs', 'after', 'stress (costs x2, borrow 3%)', 'costs a year',
                        'one-way turnover a year', 'rebalances a year', 'names replaced (long/short)',
                        'stocks held (long/short)', 'gap to SPY', 'random median gap', 'random 5th-95th'], rows))
        L.append('**By calendar year (rule / benchmark)**\n')
        years = sorted({y for v in res['tests'].values() for y in v['by_year']})
        rows = []
        for t, v in res['tests'].items():
            rows.append([NAMES[t]] + [f"{pct(v['by_year'][y][0], 0)} / {pct(v['by_year'][y][1], 0)}"
                                      if y in v['by_year'] else '' for y in years])
        L.append(table(['test'] + [str(y) for y in years], rows))
        for t in ('T4', 'T5'):
            v = res['tests'].get(t)
            if v and v['last_holdings']:
                hold = ', '.join(f'{a} (${p:,.0f})' for a, p in zip(v['last_holdings'], v['last_prices']))
                L.append(f"{NAMES[t]}, last picks (signal {v['last_signal_day']}; Nov 30 close): {hold}\n")
        L.append('**Scored years: next-period return by fifth, before costs (context, after scoring)**\n')
        rows = []
        for k, v in res['relation_scored'].items():
            rows.append([k, v['periods']] + [pct(x, 3) for x in v['fifth_mean_excess']]
                        + [f"{v['top_minus_bottom_t']:.2f}", p0(v['share_periods_top_above_bottom'], 0)])
        L.append(table(['signal', 'periods', 'fifth 1', '2', '3', '4', 'fifth 5', 't (5 minus 1)',
                        'periods 5 > 1'], rows))
    if ctx:
        L.append('## 5. Context over the scored span\n')
        rows = [[k, v['from'] + ' - ' + v['to'], p0(v['cagr']), f"${v['end_2000']:,.0f}", p0(v['max_dd'], 0)]
                for k, v in ctx.items()]
        L.append(table(['what', 'span', 'a year', '$2,000 became', 'worst fall'], rows))
    open(d + 'TABLES.md', 'w').write('\n'.join(L))
    print('wrote', d + 'TABLES.md')


if __name__ == '__main__':
    main()
