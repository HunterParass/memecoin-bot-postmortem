"""All tables (TABLES.md) from checks.json, calibration.json, train_results.json, frozen.json and results.json."""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__)) + '/'
sys.path.insert(0, HERE)
import common  # noqa: E402
import patterns as PT  # noqa: E402

PAPER_REAL = {  # LMW Table I and II, 'Entire' rows: counts and windows
    'NYSE/AMEX': (423556, dict(HS=1611, IHS=1654, BTOP=725, BBOT=748, TTOP=1294, TBOT=1193, RTOP=1482, RBOT=1616,
                               DTOP=2076, DBOT=2075)),
    'Nasdaq': (411010, dict(HS=919, IHS=817, BTOP=414, BBOT=508, TTOP=850, TBOT=789, RTOP=1134, RBOT=1320, DTOP=1208,
                            DBOT=1147))}
# LMW Tables VII and VIII, all stocks 1962-1996: KS statistic (gamma) and P
PAPER_KS = {'NYSE/AMEX': dict(HS=(1.89, .002), IHS=(1.22, .104), BTOP=(1.15, .139), BBOT=(1.76, .004),
                              TTOP=(0.90, .393), TBOT=(1.09, .185), RTOP=(1.84, .002), RBOT=(2.45, .000),
                              DTOP=(1.51, .021), DBOT=(1.06, .215)),
            'Nasdaq': dict(HS=(2.31, .000), IHS=(2.68, .000), BTOP=(1.60, .012), BBOT=(1.84, .002),
                           TTOP=(2.81, .000), TBOT=(2.34, .000), RTOP=(2.69, .000), RBOT=(1.90, .001),
                           DTOP=(2.29, .000), DBOT=(2.06, .000))}


def pct(x, d=1):
    return f'{100 * x:+.{d}f}%'


def p(x, d=1):
    return f'{100 * x:.{d}f}%'


def usd(x):
    return f'${x:,.0f}'


def main():
    ck = json.load(open(HERE + 'checks.json'))
    cal = json.load(open(HERE + 'calibration.json'))
    tr = json.load(open(HERE + 'train_results.json'))
    fr = json.load(open(HERE + 'frozen.json'))['frozen']
    rs = json.load(open(HERE + 'results.json')) if os.path.exists(HERE + 'results.json') else None
    L = ['# Chart patterns on US stocks: all tables', '',
         'Made by `report.py` from the JSON files in this folder. Returns are price only (no dividends), after the '
         'costs in PLAN.md section 4 unless stated.', '']

    L += ['## Data', '', f"Companies with a usable SEC match: {ck['companies']['usable_ciks']}; priced by Nasdaq: "
          f"{ck['companies']['priced']}; no Nasdaq history: {ck['companies']['no_nasdaq_history']} "
          f"({', '.join(x[0] for x in ck['no_price'])}). Calendar: {ck['calendar'][0]} to {ck['calendar'][1]} "
          f"({ck['calendar'][2]} days). 10x cuts: {len(ck['ten_x_cuts'])}; fixes applied: {len(ck['fixes'])}; "
          f"member-day moves beyond +-50%: {len(ck['moves_beyond_50pct'])}.", '',
          '| Year | Priced members a day | Members a day | Share priced |', '|---|---|---|---|']
    for y, a, b, s in ck['coverage_by_year']['rows']:
        L.append(f'| {y} | {a:.0f} | {b:.0f} | {p(s, 0)} |')
    L += ['', f"Share of member-days priced: 2004-2018 {p(ck['coverage_2004_2018'], 0)}, 2019-2026 "
          f"{p(ck['coverage_2019_2026'], 0)}.", '']

    L += ['## Bandwidth calibration (synthetic random walks only)', '',
          'Patterns per 1,000 windows. "Paper (sim.)" = LMW Table I, simulated prices. The chosen fixed bandwidth is '
          f"{cal['chosen_h']} trading days.", '',
          '| Bandwidth (days) | ' + ' | '.join(PT.NAMES) + ' | RMS log ratio |', '|---' * 12 + '|',
          '| Paper (sim.) | ' + ' | '.join(f"{cal['paper_sim_gbm_per_1000_windows'][k]:.2f}" for k in PT.NAMES)
          + ' | |']
    for r in cal['rows']:
        L.append(f"| {r['h']} | " + ' | '.join(f"{r['per_1000_windows'][k]:.2f}" for k in PT.NAMES)
                 + f" | {r['rms_log_ratio']:.2f} |")
    lit = cal['literal_rule']
    L.append('| Literal 0.3 x CV | ' + ' | '.join(f"{lit['per_1000_windows'][k]:.2f}" for k in PT.NAMES) + ' | |')
    L += ['', f"Cross-validated bandwidths on random walks: median {lit['cv_bandwidth_median_p10_p90'][0]} days "
          f"(the grid's floor is {lit['grid_min']}).", '']

    if rs:
        fq = rs['frequencies']
        L += ['## Pattern frequencies', '', 'Per 1,000 windows of 38 days (S&P 500 members on the detection day); the '
              "paper's real-data rates for comparison (1962-1996).", '',
              '| Pattern | 2004-2018 count | per 1,000 | per stock-year | 2019-2026 count | per 1,000 | per stock-year '
              '| Paper NYSE/AMEX | Paper Nasdaq | ETFs 2004-2026 |', '|---' * 10 + '|']
        for k in PT.NAMES:
            a, b = fq['fit'][k], fq['scored'][k]
            pr = [PAPER_REAL[m][1][k] / PAPER_REAL[m][0] * 1000 for m in PAPER_REAL]
            L.append(f"| {k} | {a['stocks']:,} | {a['per_1000_windows']:.2f} | {a['per_stock_year']:.2f} | "
                     f"{b['stocks']:,} | {b['per_1000_windows']:.2f} | {b['per_stock_year']:.2f} | {pr[0]:.2f} | "
                     f"{pr[1]:.2f} | {a['etfs'] + b['etfs']} |")
        L += ['', f"Windows: 2004-2018 {fq['fit']['stock_windows']:,} stock windows; 2019-2026 "
              f"{fq['scored']['stock_windows']:,}.", '']

    def path_table(pa, title):
        out = [f'### {title}', '', 'Average return after the pattern, from the entry close (D+1), minus the '
               'equal-weight index of members over the same days; 95% range from a bootstrap over months. "Wait day" '
               '= detection close to entry close.', '',
               '| Pattern | n | Wait day | 1 day | 3 days | 5 days | 10 days | 10 days raw |', '|---' * 8 + '|']
        for k in PT.NAMES + ['random days']:
            d = pa[k]
            if d['n'] == 0:
                continue
            cells = []
            for key in ['wait_day', '1d', '3d', '5d', '10d']:
                m, lo, hi = d[f'{key}_vs_index']
                cells.append(f'{pct(m, 2)} ({pct(lo, 2)} to {pct(hi, 2)})')
            m, lo, hi = d['10d_raw']
            out.append(f"| {k} | {d['n']:,} | " + ' | '.join(cells) + f' | {pct(m, 2)} |')
        return out + ['']

    L += ['## Average path after each pattern vs random days', '']
    if rs:
        L += path_table(rs['paths_scored'], 'Scored years (detections 2019 - Nov 2026)')
    L += path_table(tr['paths_fit'], 'Fitting years (detections 2004-2018), for the record')

    def ks_tab(ks, title):
        out = [f'### {title}', '', "The paper's test: next-day-but-one log return (D+1 to D+2), normalized per stock, "
               'vs all normalized daily returns. Bonferroni line for 10 patterns: P < 0.005.', '',
               '| Pattern | n | Mean (sd units) | SD | KS statistic (gamma) | KS P | Decile Q | Q P | Paper 1962-96: '
               'NYSE/AMEX gamma (P) | Nasdaq gamma (P) |', '|---' * 10 + '|']
        for k, d in ks.items():
            pk = [f'{PAPER_KS[m][k][0]:.2f} ({PAPER_KS[m][k][1]:.3f})' if k in PAPER_KS[m] else ''
                  for m in PAPER_KS]
            if 'ks_p' not in d:
                out.append(f"| {k} | {d['n']} | | | | | | | {pk[0]} | {pk[1]} |")
                continue
            out.append(f"| {k} | {d['n']:,} | {d['mean']:+.3f} | {d['sd']:.3f} | {d['ks_gamma']:.2f} | "
                       f"{d['ks_p']:.3f} | {d['Q']:.1f} | {d['Q_p']:.3f} | {pk[0]} | {pk[1]} |")
        return out + ['']

    L += ['## The paper\'s distribution test (Kolmogorov-Smirnov)', '']
    if rs:
        L += ks_tab(rs['ks_scored'], 'Scored years (2019 - Nov 2026)')
    L += ks_tab(tr['ks_fit'], 'Fitting years (2004-2018)')

    L += ['## Fitting years: the 20 runs (holding period choice)', '',
          '| Test | H (days) | Trades | Growth a year | Benchmark | Gap a year (log) | Random-null position |',
          '|---' * 7 + '|']
    for r in tr['runs']:
        mark = ' **(chosen)**' if fr[r['test']]['H'] == r['H'] else ''
        L.append(f"| {r['test']} {r['label']} | {r['H']}{mark} | {r['trades']:,} | "
                 f"{pct(r['strategy']['growth_a_year'])} | {pct(r['benchmark']['growth_a_year'])} | "
                 f"{pct(r['mean_daily_log_excess'] * 252)} | {r['null_same_stock_share_at_least_as_good']:.2f} |")
    L += ['', 'Random-null position = the share of random-entry portfolios at least as good (200 paths here).', '']

    if rs:
        T = rs['tests']
        L += ['## The 5 frozen tests, scored years (entries Jan 2, 2019 - Nov 30, 2026), run once', '',
              '| Test | H | Trades a year | Growth a year | Benchmark | $2,000 became (benchmark) | Sharpe (bench.) | '
              'Worst fall | P beats holding | P centred | Random-null median / position | Pass |', '|---' * 12 + '|']
        for t, o in T.items():
            s, b = o['strategy'], o['benchmark']
            L.append(f"| {t} {o['label']} | {o['H']} | {o['trades_a_year']:.0f} | {pct(s['growth_a_year'])} | "
                     f"{pct(b['growth_a_year'])} | {usd(s['usd_2000_became'])} ({usd(b['usd_2000_became'])}) | "
                     f"{s['sharpe']:.2f} ({b['sharpe']:.2f}) | {p(s['worst_drawdown'], 0)} | "
                     f"{o['P_beats_holding']:.4f} | {o['P_beats_holding_centred']:.4f} | "
                     f"{pct(o['null_same_stock_median_growth'])} / {o['null_same_stock_share_at_least_as_good']:.3f} | "
                     f"{'yes' if o['passes'] else 'no'} |")
        L += ['', 'Benchmark: the equal-weight index of members (T1-T4) or the equal-weight SPY/QQQ/IWM trio (T5). '
              'Position = the share of 1,000 random-entry portfolios (same stock, direction and holding, random day '
              'of the same year) at least as good: the bar needs both P and position below 0.01.', '',
              '### Trades, costs and the other nulls', '',
              '| Test | Trades | Hit rate | Avg per trade before costs | after costs | Open positions a day | '
              'Days with none | Costs a year | Long share | vs SPY gap a year (P) | Same-day random-stock null '
              'median / position |', '|---' * 11 + '|']
        for t, o in T.items():
            L.append(f"| {t} | {o['trades']:,} | {p(o['hit_rate'], 0)} | {pct(o['avg_gross_per_trade'], 2)} | "
                     f"{pct(o['avg_net_per_trade'], 2)} | {o['avg_open_positions']:.1f} | "
                     f"{p(o['days_with_no_trade'], 0)} | {p(o['cost_a_year'])} | {p(o['long_share'], 0)} | "
                     f"{pct(o['vs_spy']['gap_log_a_year'])} ({o['vs_spy']['P']:.3f}) | "
                     f"{pct(o['context_null_same_day_median_growth'])} / "
                     f"{o['context_null_same_day_share_at_least_as_good']:.3f} |")
        L += ['', '### Before and after costs, and each side alone (growth a year; $2,000 became)', '',
              '| Test | Zero cost | Planned costs | Costs x2 | Long side only | Short side only |', '|---' * 6 + '|']
        for t, o in T.items():
            cells = []
            for k in ['zero_cost', 'strategy', 'costs_x2', 'long_side', 'short_side']:
                cells.append(f"{pct(o[k]['growth_a_year'])}; {usd(o[k]['usd_2000_became'])}")
            L.append(f'| {t} | ' + ' | '.join(cells) + ' |')
        L += ['', '### By pattern and side (scored trades)', '',
              '| Test | Pattern, side | Trades | Avg net | Hit rate |',
              '|---' * 5 + '|']
        for t, o in T.items():
            for k, d in o['by_pattern'].items():
                L.append(f"| {t} | {k} | {d['trades']:,} | {pct(d['avg_net'], 2)} | {p(d['hit_rate'], 0)} |")
        L += ['', '### A small account (slots; median and 5-95% range over 200 random orders of same-day signals)', '',
              '| Test | $2,000, 10 slots of $200 | trades a year | $700, 7 slots of $100 | One share above $200 / $100 '
              '| Median entry price |', '|---' * 6 + '|']
        for t, o in T.items():
            a, b = o['slots_2000'], o['slots_700']
            L.append(f"| {t} | {usd(a['median'])} ({usd(a['p5'])}-{usd(a['p95'])}) | {a['trades_a_year']:.0f} | "
                     f"{usd(b['median'])} ({usd(b['p5'])}-{usd(b['p95'])}) | "
                     f"{p(o['share_entries_price_above_200'], 0)} / {p(o['share_entries_price_above_100'], 0)} | "
                     f"${o['median_entry_price']:.0f} |")
        c = rs['context']
        L += ['', '## Context over the scored years ($2,000 from Jan 2, 2019 to Nov 30, 2026)', '',
              '| Option | $2,000 became | Growth a year | Worst fall |', '|---|---|---|---|']
        for lab, k in [('T-bills', 'tbills'), ('Equal-weight members (price)', 'ew_members'),
                       ('SPY (price)', 'spy_price'), ('QQQ (price)', 'QQQ_price'), ('IWM (price)', 'IWM_price'),
                       ('SPY/QQQ/IWM equal weight (price)', 'etf_trio')]:
            d = c[k]
            L.append(f"| {lab} | {usd(d['usd_2000_became'])} | {pct(d['growth_a_year'])} | "
                     f"{p(d['worst_drawdown'], 0)} |")
        if 'usd_2000_became' in c['spy_total_return']:
            d = c['spy_total_return']
            L.append(f"| SPY with dividends | {usd(d['usd_2000_became'])} | {pct(d['growth_a_year'])} | |")
        if 'usd_2000_became' in c['btc']:
            d = c['btc']
            L.append(f"| BTC | {usd(d['usd_2000_became'])} | {pct(d['growth_a_year'])} | "
                     f"{p(d['worst_drawdown'], 0)} |")
        stake = c['sol_staking_5pct']['usd_2000_became_from_yield_alone']
        L.append(f'| Staking yield alone (~5% a year) | {usd(stake)}'
                 ' | +5.0% | (SOL price moves not included) |')
        L.append('| The memecoin rule | about -5% a trade | | |')
    if os.path.exists(HERE + 'extra.json'):
        ex = json.load(open(HERE + 'extra.json'))
        L += ['', '## Year by year (added after scoring; context, no verdict)', '',
              'Return in each calendar year: the strategy, the median of 200 random-entry copies, the share of copies '
              'at least as good, and the benchmark (equal-weight members).', '',
              '| Test | ' + ' | '.join(str(d['year']) for d in ex['T1']['by_year']) + ' |',
              '|---' * (1 + len(ex['T1']['by_year'])) + '|']
        for t, o in ex.items():
            L.append(f'| {t} strategy | ' + ' | '.join(pct(d['strategy'], 0) for d in o['by_year']) + ' |')
            L.append(f'| {t} random median | ' + ' | '.join(pct(d['null_median'], 0) for d in o['by_year']) + ' |')
            L.append(f'| {t} share of copies as good | '
                     + ' | '.join(f"{d['share_null_at_least_as_good']:.2f}" for d in o['by_year']) + ' |')
        L.append('| Benchmark | ' + ' | '.join(pct(d['benchmark'], 0) for d in ex['T1']['by_year']) + ' |')
    txt ='\n'.join(common.clean_label(x) for x in L) + '\n'
    open(HERE + 'TABLES.md', 'w').write(txt)
    print('wrote TABLES.md', len(L), 'lines')


if __name__ == '__main__':
    main()
