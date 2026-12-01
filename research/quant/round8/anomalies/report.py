"""Write TABLES.md from checks.json, train_results.json, results.json and context.json (no computation)."""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402

H = common.HERE


def pc(x, d=1):
    return f'{x * 100:+.{d}f}%'


def p(x):
    return f'{x * 100:.{1}f}%'


def usd(x):
    return f'${x:,.0f}'


def pv(x):
    return '<0.0001' if x < 0.0001 else f'{x:.4f}'


def main():
    ck = json.load(open(H + 'checks.json'))
    tr = json.load(open(H + 'train_results.json'))
    rs = json.load(open(H + 'results.json'))
    cx = json.load(open(H + 'context.json'))
    L = ['# Tables (written by report.py)', '',
         'All returns are price returns (no dividends) for the stocks, the random portfolios and SPY alike. "Gap" = '
         'the mean monthly log return minus SPY\'s, times 12 (the gap in growth a year). Costs are in unless marked '
         '"gross".', '']

    L += ['## 1. Scored years (Jan 2017 - Nov 2026), scored once', '',
          '| Variant | N, schedule | A year | $2,000 became | Gap to SPY a year (P) | Sharpe vs SPY (P) | Random paths as good: growth / Sharpe | Worst fall | Months ahead | Passes? |',
          '|---|---|---|---|---|---|---|---|---|---|']
    for v, o in rs['variants'].items():
        s, r = o['scored'], o['random']
        L.append(f"| {v} {o['variant']} | {o['n']}, {o['schedule']} | {p(s['cagr'])} | {usd(s['end_2000'])} | "
                 f"{pc(s['growth_gap_year'])} ({pv(s['p_growth'])}) | {s['sharpe']:.2f} vs {s['sharpe_spy']:.2f} "
                 f"({pv(s['p_sharpe'])}) | {p(r['share_growth'])} / {p(r['share_sharpe'])} | {p(s['max_dd'])} | "
                 f"{p(s['months_ahead'])} | {'yes' if o['passes'] else 'no'} |")
    s0 = next(iter(rs['variants'].values()))['scored']
    L += ['', f"SPY over the same months: {p(s0['cagr_spy'])} a year, $2,000 became {usd(s0['end_2000_spy'])} (price "
          f"only). Bar: gap > 0 with P < 0.01, Sharpe gap > 0 with P < 0.01, and fewer than 1% of 1,000 random "
          f"same-size, same-turnover portfolios as good on growth and on Sharpe.", '']
    L += ['Null-centred bootstrap P (no verdict): ' + '; '.join(
        f"{v} growth {pv(o['scored']['p_growth_centred'])}, Sharpe {pv(o['scored']['p_sharpe_centred'])}"
        for v, o in rs['variants'].items()), '']

    L += ['## 2. Before and after costs (scored years)', '',
          '| Variant | Gap a year, gross | Net (base costs) | Net (costs x2) | Random median: a year / gap | Costs a year | One-way turnover a year | Names replaced per rebalance | Rebalances a year |',
          '|---|---|---|---|---|---|---|---|---|']
    for v, o in rs['variants'].items():
        t = o['turnover']
        L.append(f"| {v} | {pc(o['scored_gross']['growth_gap_year'])} | {pc(o['scored']['growth_gap_year'])} | "
                 f"{pc(o['scored_cost_x2']['growth_gap_year'])} | {p(o['random']['median_cagr'])} / "
                 f"{pc(o['random']['median_growth_gap_year'])} | {p(t['cost_year'])} | {p(t['one_way_turnover_year'])} | "
                 f"{t['replaced_mean']:.1f} of {o['n']} | {t['trades_a_year']:.0f} |")
    L.append('')

    L += ['## 3. By era (gap to SPY a year; the chosen N and schedule)', '',
          '| Variant | Era | Gross | Net | Random median net | Strategy a year | SPY a year |', '|---|---|---|---|---|---|---|']
    for v, o in rs['variants'].items():
        for e in o['eras']:
            L.append(f"| {v} | {e['era']} | {pc(e['gap_year_gross'])} | {pc(e['gap_year_net'])} | "
                     f"{pc(e['random_median_gap_year'])} | {p(e['cagr'])} | {p(e['cagr_spy'])} |")
    L += ['', 'Papers: Jegadeesh & Titman 1993 (momentum), Lehmann 1990 and Jegadeesh 1990 (reversal), George & Hwang '
          '2004 (52-week high), Ang et al. 2006 and Baker, Bradley & Wurgler 2011 (low volatility). Every era here is '
          'after the first three; 2005-2010 is before the 2011 low-volatility paper.', '']

    L += ['## 4. Fitting years (Jan 2005 - Dec 2016): the 30 grid points', '',
          '| Variant | Schedule | N | Gap a year net | Gross | Sharpe (SPY) | A year | Worst fall | Costs a year | Chosen |',
          '|---|---|---|---|---|---|---|---|---|---|']
    for g in tr['grid']:
        ch = tr['chosen'][g['variant']]
        mark = 'yes' if (ch['schedule'], ch['n']) == (g['schedule'], g['n']) else ''
        L.append(f"| {g['variant']} | {g['schedule']} | {g['n']} | {pc(g['growth_gap_year'])} | "
                 f"{pc(g['growth_gap_year_gross'])} | {g['sharpe']:.2f} ({g['sharpe_spy']:.2f}) | {p(g['cagr'])} | "
                 f"{p(g['max_dd'])} | {p(g['cost_year'])} | {mark} |")
    L += ['', 'Random null on the fitting years for the chosen points (share of 1,000 paths as good, growth / Sharpe): '
          + '; '.join(f"{v} {p(c['fit_random']['share_growth'])} / {p(c['fit_random']['share_sharpe'])}"
                      for v, c in tr['chosen'].items()), '']

    L += ['## 5. A $2,000 account: the last scored rebalance', '',
          '| Variant | Date | Stocks | Slot on $2,000 | Picks priced above that slot | Picks |', '|---|---|---|---|---|---|']
    for v, o in rs['variants'].items():
        lp = o['last_picks']
        L.append(f"| {v} | {lp['date']} | {o['n']} | {usd(lp['slot_on_2000'])} | {lp['above_2000_slot']} | "
                 f"{', '.join(lp['tickers'])} |")
    L.append('')

    c = rs['context']
    ew = c['equal_weight_all']
    L += ['## 6. Context (no verdict)', '',
          f"- Equal weight of all eligible members (about {ew['stocks_mean']:.0f} stocks, monthly, same costs): scored "
          f"{p(ew['scored']['cagr'])} a year (gap {pc(ew['scored']['growth_gap_year'])}, Sharpe "
          f"{ew['scored']['sharpe']:.2f} vs {ew['scored']['sharpe_spy']:.2f}); fitting {p(ew['fitting']['cagr'])} "
          f"(gap {pc(ew['fitting']['growth_gap_year'])}).",
          '- Weekly reversal before costs, gap a year: traded at the signal-day close (impossible) vs the next close: '
          + '; '.join(f"{k} {pc(c['reversal_signal_close_gross'][k])} vs {pc(c['reversal_next_close_gross'][k])}"
                      for k in c['reversal_signal_close_gross'])]
    if 'dividend_sensitivity' in rs['variants'].get('V3', {}):
        d = rs['variants']['V3']['dividend_sensitivity']
        L.append(f"- Low volatility + 1.5% a year (dividend allowance): gap {pc(d['growth_gap_year'])} (P "
                 f"{pv(d['p_growth'])}), Sharpe {d['sharpe']:.2f} vs {d['sharpe_spy']:.2f} (P {pv(d['p_sharpe'])}).")
    sp = c['spy']
    L.append(f"- SPY {sp['from']} - {sp['to']}: price only {usd(sp['price_end_2000'])} ({p(sp['price_cagr'])} a year)"
             + (f"; with dividends (Yahoo) {usd(sp['total_end_2000'])} ({p(sp['total_cagr'])} a year)."
                if 'total_cagr' in sp else '.'))
    h = c['pead_context']['holding']
    L.append(f"- BTC from {h['BTC-USD']['from']}: $2,000 -> {usd(h['BTC-USD']['end_2000'])} ({p(h['BTC-USD']['cagr'])} "
             f"a year, worst fall {p(h['BTC-USD']['max_dd'])}); SOL from {h['SOL-USD']['from']}: "
             f"{usd(h['SOL-USD']['end_2000'])} (staked {usd(h['SOL staked']['end_2000'])}).")
    t = c['ties_at_52w_high_scored']
    L += [f"- Stocks exactly at their 52-week high on monthly signal days (scored years): median {t['median']:.0f}, "
          f"most {t['max']}; more than 10 on {p(t['share_over_10'])} of them, more than 20 on {p(t['share_over_20'])}. "
          f"Eligible stocks a signal day: about {c['eligible_a_day_scored']:.0f}.", '']

    L += ['## 7. Reversal before and after its papers (Ken French, all US stocks, monthly, before costs)', '',
          '| Span | Reversal factor (low minus high last month), % a year (t) | Big-stock losers minus the market (t) |',
          '|---|---|---|']
    for k, e in cx['eras'].items():
        a, b = e['reversal_factor'], e['big_losers_minus_market']
        L.append(f"| {k} ({a['from']}-{a['to']}) | {a['pct_a_year']:+.2f} ({a['t']}) | {b['pct_a_year']:+.2f} ({b['t']}) |")
    L.append('')

    L += ['## 8. Data checks', '',
          f"- Calendar {ck['calendar'][0]} - {ck['calendar'][1]} ({ck['calendar'][2]} days). Companies: "
          f"{ck['companies']['usable_ciks']} matched, {ck['companies']['priced']} priced by Nasdaq, "
          f"{ck['companies']['no_nasdaq_history']} without Nasdaq history.",
          f"- Member-days covered: {p(ck['coverage_2005_2016'])} on the fitting years, {p(ck['coverage_2017_2026'])} "
          f"on the scored years.", '',
          '| Year | Priced members a day | Members a day | Share |', '|---|---|---|---|']
    for y, a, b, s in ck['coverage_by_year']['rows']:
        L.append(f'| {y} | {a} | {b} | {p(s)} |')
    L += ['', f"- Fixes applied: {ck['fixes']}; 10x cuts: {ck['ten_x_cuts']}.",
          f"- Member-day moves beyond +-50%: {len(ck['moves_beyond_50pct'])} (listed in checks.json).", '']
    open(H + 'TABLES.md', 'w').write('\n'.join(L) + '\n')
    print('\n'.join(L[:20]))


if __name__ == '__main__':
    main()
