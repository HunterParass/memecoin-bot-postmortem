"""TABLES.md from train_results.json, results.json, checks.json, selftest.json (no new calculation)."""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__)) + '/'
NAMES = {'T1': 'T1 equal weight, idle in SPY', 'T2': 'T2 value weight (trading-value stand-in), idle in SPY',
         'T3': 'T3 high expected volume only, idle in SPY', 'T4': 'T4 equal weight, idle in T-bills'}


def pct(x, d=2):
    return '' if x is None else f'{100 * x:+.{d}f}%'


def p_(x):
    return '' if x is None else (f'{x:.4f}' if x < 0.01 else f'{x:.2f}')


def test_rows(tests, verdict=False):
    head = ('| Test | A year | $2,000 became | Worst fall | Per month vs SPY (P) | Sharpe (SPY) (P) | Placebo P | '
            'Stocks held: mean / most | Idle share | Costs a year |' + (' Passes? |' if verdict else ''))
    out = [head, '|' + '---|' * (10 + verdict)]
    for t, r in tests.items():
        pf = r['perf']
        row = (f"| {NAMES.get(t, t)} | {pct(pf['cagr'], 1)} | ${pf['end_2000']:,.0f} | {pct(pf['max_dd'], 0)} | "
               f"{pct(r['diff_month'])} ({p_(r['P_return'])}) | {r['sharpe']:.2f} ({r['spy_sharpe']:.2f}) "
               f"({p_(r['P_sharpe'])}) | {p_(r['placebo']['P']) if r.get('placebo') else ''} | "
               f"{r['stocks_held']['mean']:.0f} / {r['stocks_held']['max']} | {100 * r['idle_share_mean']:.0f}% | "
               f"{100 * r['cost_a_year']:.1f}% |")
        if verdict:
            row += ' **yes** |' if r['passes'] else ' no |'
        out.append(row)
    return out


def extra_rows(tests):
    out = ['| Test | SPY: a year / $2,000 | Before costs: a year | Turnover a year (entries+exits / rebalancing) | '
           'Placebo: mean per month (5-95%) | Placebo ending >= test / > SPY | Held days in stocks with ex-dates | '
           'Ex-dividend share of held days: test / placebo |', '|---|---|---|---|---|---|---|---|']
    for t, r in tests.items():
        pl = r.get('placebo') or {}
        to = r['turnover_a_year']
        out.append(f"| {t} | {pct(r['spy_perf']['cagr'], 1)} / ${r['spy_perf']['end_2000']:,.0f} | "
                   f"{pct(r['gross_perf']['cagr'], 1)} | {to['entry_exit']:.0f}x / {to['rebalance']:.0f}x | "
                   f"{pct(pl.get('mean_month_avg'))} ({pct(pl.get('mean_month_p5_p95', [None])[0])} to "
                   f"{pct(pl.get('mean_month_p5_p95', [None, None])[1])}) | "
                   f"{pct(pl.get('share_end_at_least_strategy'), 1)} / {pct(pl.get('share_end_above_spy'), 1)} | "
                   f"{pct(r.get('held_stock_days_with_dividend_history'), 1)} | "
                   f"{pct(r.get('exdiv_share_of_held_days'))} / {pct(pl.get('exdiv_share_of_held_days_first50'))} |")
    return out


def window_rows(tab):
    out = ['| Era | Windows | Stock minus SPY, before costs (median) | After a round trip | Round trip cost | '
           'Beat SPY after costs | Random stocks, same days, after costs | Minus random stocks |',
           '|---|---|---|---|---|---|---|---|']
    for era, v in tab.items():
        out.append(f"| {era} | {v['windows']:,} | {pct(v['gross_minus_spy'])} ({pct(v['gross_minus_spy_median'])}) | "
                   f"{pct(v['net_minus_spy'])} | {pct(v['round_trip_cost'])} | {pct(v['share_beat_spy_net'], 0)} | "
                   f"{pct(v.get('placebo_net_minus_spy'))} | {pct(v.get('net_minus_placebo'))} |")
    return out


def acc_rows(tab):
    out = ['| Era | Windows | Announcement inside the window | Same day | Within 1 day | Within 2 | Within 5 | '
           'Earlier than the window | Later | None within 20 days |', '|---|---|---|---|---|---|---|---|---|---|']
    for era, v in tab.items():
        out.append(f"| {era} | {v['windows']:,} | {pct(v['announcement_inside_window'], 0)} | "
                   f"{pct(v['same_day'], 0)} | {pct(v['within_1'], 0)} | {pct(v['within_2'], 0)} | "
                   f"{pct(v['within_5'], 0)} | "
                   f"{pct(v['earlier_than_window'], 0)} | {pct(v['later_than_window'], 0)} | "
                   f"{pct(v['none_within_20'], 0)} |")
    return out


def ls_rows(tab):
    out = ['| Era | Days | In-window stocks a day | Other members a day | Difference a day | x 252 (a year) | t |',
           '|---|---|---|---|---|---|---|']
    for era, v in tab.items():
        out.append(f"| {era} | {v['days']:,} | {pct(v['announcers_a_day'], 3)} | {pct(v['others_a_day'], 3)} | "
                   f"{pct(v['mean_a_day'], 3)} | {pct(v['a_year_252'], 1)} | {v['t_stat_days']:.2f} |")
    return out


def main():
    L = ['# Tables: the earnings announcement premium test', '',
         'All returns after costs unless marked. "Per month vs SPY" = mean monthly return minus SPY\'s; P from a '
         'block bootstrap of months (share of resamples at or below 0). "Placebo P" = the uncentred share of 1,000 '
         'placebo portfolios (random stocks on the same days) with a mean monthly return at least as high.', '']
    tr = json.load(open(HERE + 'train_results.json'))
    L += [f"## Fitting years ({tr['span'][0]} to {tr['span'][1]})", '', '### T1 with both windows', '']
    L += test_rows({f"T1 {w}": v['T1'] for w, v in tr['windows'].items()})
    L += ['', f"Chosen window: **{tr['chosen_window']}**. Windows forecast / traded / skipped (already reported) / "
          "not eligible: " + '; '.join(f"{w}: {v['forecasts']:,} / {v['traded']:,} / {v['skipped']:,} / "
                                       f"{v['not_eligible']:,}" for w, v in tr['windows'].items()), '',
          '### The four tests (chosen window)', '']
    L += test_rows(tr['tests']) + [''] + extra_rows(tr['tests'])
    for w, tab in tr['window_table'].items():
        L += ['', f'### Window returns by era, {w} (fitting years)', ''] + window_rows(tab)
    L += ['', '### Hindsight: the same window around the actual announcement (not tradable)', '']
    L += window_rows(tr['window_table_hindsight'])
    if os.path.exists(HERE + 'results.json'):
        r = json.load(open(HERE + 'results.json'))
        L += ['', f"## Scored years ({r['span'][0]} to {r['span'][1]}), window {r['window']}, scored once", '']
        L += test_rows(r['tests'], verdict=True) + [''] + extra_rows(r['tests'])
        L += ['', '### Costs doubled (stress, no verdict)', '',
              '| Test | A year | $2,000 became | Per month vs SPY (P) | Sharpe (P) |', '|---|---|---|---|---|']
        for t, s in r['stress_costs_x2'].items():
            L.append(f"| {t} | {pct(s['perf']['cagr'], 1)} | ${s['perf']['end_2000']:,.0f} | {pct(s['diff_month'])} "
                     f"({p_(s['P_return'])}) | {s['sharpe']:.2f} ({p_(s['P_sharpe'])}) |")
        L += ['', '### Window returns by era (all years, chosen window)', ''] + window_rows(r['window_table'])
        L += ['', '### Hindsight windows (actual dates), all years', ''] + window_rows(r['window_table_hindsight'])
        L += ['', '### How good is last year\'s date? (traded windows)', ''] + acc_rows(r['accuracy'])
        L += ['', 'All forecasts (before the skip rule and eligibility):', ''] + acc_rows(r['accuracy_all_forecasts'])
        L += ['', '### The premium as a long-short (context, before costs)', ''] + ls_rows(r['long_short'])
        L += ['', '### Year by year (after costs)', '', '| Year | ' + ' | '.join(list(r['by_year'].values())[0]) + ' |',
              '|---|' + '---|' * len(list(r['by_year'].values())[0])]
        for y, v in r['by_year'].items():
            L.append(f'| {y} | ' + ' | '.join(pct(x, 1) for x in v.values()) + ' |')
        L += ['', f"T-bills over the scored years: $2,000 became ${r['tbill_perf']['end_2000']:,.0f} "
              f"({pct(r['tbill_perf']['cagr'], 1)} a year)."]
    else:
        L += ['', '### How good is last year\'s date? (fitting years, traded windows)', '']
        for w, tab in tr['accuracy'].items():
            L += ['', w, ''] + acc_rows(tab)
        L += ['', '### Long-short (fitting years, context)', ''] + ls_rows(tr['long_short'])
    if os.path.exists(HERE + 'selftest.json'):
        st = json.load(open(HERE + 'selftest.json'))
        L += ['', '## Self-test (fitting years, synthetic changes)', '', '```', json.dumps(st, indent=1), '```']
    open(HERE + 'TABLES.md', 'w').write('\n'.join(L) + '\n')
    print('\n'.join(L))


if __name__ == '__main__':
    main()
