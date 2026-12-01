"""TABLES.md from results.json, train_results.json, checks.json, context.json and nasdaq_check.json (repo)."""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402

NAMES = {'V1': 'Splits, 3 months', 'V2': 'Splits, 12 months', 'V3': 'Buybacks >= X%, 12 months',
         'V4': 'All buybacks, 3 months', 'V5': 'Splits + buybacks >= X%, 12 months'}


def pct(x, d=2):
    return '' if x is None else f'{100 * x:+.{d}f}%'


def load(name):
    p = common.HERE + name
    return json.load(open(p)) if os.path.exists(p) else {}


def variant_rows(block, uncentred=True):
    out = ['| Rule | Trades | a year | Mean net | Median net | Beat SPY | vs SPY (P) | vs random stocks (P) |'
           + (' Random at least as good |' if uncentred else ''),
           '|---|---|---|---|---|---|---|---|' + ('---|' if uncentred else '')]
    for v, o in block.items():
        if not o or not o.get('n'):
            out.append(f'| {v} {NAMES.get(v, "")} | 0 | | | | | | |' + (' |' if uncentred else ''))
            continue
        row = (f"| {v} {NAMES.get(v, '')} | {o['n']} | {o['trades_a_year']} | {pct(o['mean_net'])} | "
               f"{pct(o['median_net'])} | {100 * o['share_beat_spy']:.0f}% | {pct(o['x_spy']['mean'])} "
               f"({o['x_spy']['P']:.3f}) | {pct(o['x_null']['mean'])} ({o['x_null']['P']:.3f}) |")
        if uncentred:
            u = o.get('uncentred_share_random_at_least_as_good')
            row += f" {'' if u is None else f'{100 * u:.1f}%'} |"
        out.append(row)
    return out


def main():
    r, t, c = load('results.json'), load('train_results.json'), load('checks.json')
    ctx, nq = load('context.json'), load('nasdaq_check.json')
    L = ['# Tables: split and buyback drift (all numbers from results.json, train_results.json, checks.json)', '']
    if r:
        L += [f"X (fitted on 2004-2014 events) = **{r['X']}%** of market value. Scored span {r['scored_span'][0]} to "
              f"{r['scored_span'][1]}. Bar: both means > 0, each P < 0.01. Passed: {r['passes'] or 'none'}.", '',
              '## Scored events (entries 2015 - Nov 2026), net of costs', '']
        L += variant_rows(r['variants'])
        L += ['', 'P = block bootstrap over months of entry (share of resamples with mean <= 0). "Random at least as '
              'good" = share of 2,000 random same-industry, same-size portfolios (same days) whose mean excess over '
              'SPY was at least the rule\'s (the uncentred position).', '',
              '## Fitting events (entries 2004-2014), net of costs', '']
        L += variant_rows(r['fit'], uncentred=False)
        L += ['', '## Cost stress (every stock cost doubled), scored events', '',
              '| Rule | Mean net | vs SPY (P) | vs random (P) |', '|---|---|---|---|']
        for v, o in r['stress'].items():
            if o.get('x_spy'):
                L.append(f"| {v} | {pct(o['mean_net'])} | {pct(o['x_spy']['mean'])} ({o['x_spy']['P']:.3f}) | "
                         f"{pct(o['x_null']['mean'])} ({o['x_null']['P']:.3f}) |")
        L += ['', '## Context: announcements outside earnings releases only (scored)', '',
              '| Rule | Trades | Mean net | vs SPY (P) | vs random (P) |', '|---|---|---|---|---|']
        for k, o in r['context'].items():
            if o.get('n'):
                L.append(f"| {k} | {o['n']} | {pct(o['mean_net'])} | {pct(o['x_spy']['mean'])} ({o['x_spy']['P']:.3f})"
                         f" | {pct(o['x_null']['mean'])} ({o['x_null']['P']:.3f}) |")
        L += ['', '## The average path after the announcement, by era (gross, before costs)', '',
              'Announcement = from the last close before the filing to the entry close. Then from the entry close to '
              '+N trading days. "vs SPY" and "vs random" are mean differences.', '']
        for name, eras in r['paths'].items():
            L += [f'**{name}**', '', '| Era | Events | Announcement vs SPY | +5 vs SPY | +21 vs SPY | +63 vs SPY | '
                  '+63 vs random | +126 vs SPY | +252 vs SPY | +252 vs random |', '|---|---|---|---|---|---|---|---|---|---|']
            for era, row in eras.items():
                def g(h, k):
                    return pct(row.get(h, {}).get(k)) if isinstance(row.get(h), dict) else ''
                L.append(f"| {era} | {row['n']} | {pct(row.get('announcement_x_spy'))} | {g('+5', 'x_spy')} | "
                         f"{g('+21', 'x_spy')} | {g('+63', 'x_spy')} | {g('+63', 'x_null')} | {g('+126', 'x_spy')} | "
                         f"{g('+252', 'x_spy')} | {g('+252', 'x_null')} |")
            L.append('')
        L += ['## Money: $2,000 from Jan 2, 2015 to Nov 27, 2026', '',
              '| Rule | All open positions, equal weights: end | a year | worst fall | positions (mean / most) | '
              '10 slots: end | a year | worst fall | signals taken / skipped |', '|---|---|---|---|---|---|---|---|---|']
        for v in ('V1', 'V2', 'V3', 'V4', 'V5'):
            o = r['portfolio'].get(v)
            if not o:
                continue
            a, b = o['equal_weight_all_open'], o['small_account_10_slots']
            L.append(f"| {v} | ${a['end_2000']:,.0f} | {pct(a['cagr'], 1)} | {pct(a['max_dd'], 0)} | "
                     f"{a['positions_open_mean']} / {a['positions_open_max']} | ${b['end_2000']:,.0f} | "
                     f"{pct(b['cagr'], 1)} | {pct(b['max_dd'], 0)} | {b['signals_taken']} / {b['signals_skipped']} |")
        for k in ('SPY', 'T-bills'):
            o = r['portfolio'][k]
            L.append(f"| {k} | ${o['end_2000']:,.0f} | {pct(o['cagr'], 1)} | {pct(o['max_dd'], 0)} | | | | | |")
        L.append('')
    if ctx:
        L += ['## Context: holding other things', '', '| Holding | From | $2,000 became | a year | worst fall |',
              '|---|---|---|---|---|']
        for k, o in ctx.items():
            L.append(f"| {k} | {o['from']} | ${o['end_2000']:,.0f} | {pct(o['cagr'], 1)} | {pct(o['max_dd'], 0)} |")
        L += ['| Memecoin rule (from the brief) | | about -5% a trade | | |', '']
    if t:
        L += ['## Fitting the size threshold X (V3 on 2004-2014 events with a size; 12-month hold)', '',
              '| X | V3 trades | V3 vs SPY | V3 vs random | V5 trades | V5 vs SPY | V5 vs random |',
              '|---|---|---|---|---|---|---|']
        for x, g in t['grid'].items():
            a, b = g['V3'], g['V5']
            L.append(f"| {x}% | {a.get('n', 0)} | {pct(a.get('x_spy', {}).get('mean'))} | "
                     f"{pct(a.get('x_null', {}).get('mean'))} | {b.get('n', 0)} | {pct(b.get('x_spy', {}).get('mean'))}"
                     f" | {pct(b.get('x_null', {}).get('mean'))} |")
        L += ['', f"Chosen: X = {t['X']}% ({t['X_rule']}). Fitting buybacks: {t['sized_fitting_buybacks']['all']}, "
              f"with a size: {t['sized_fitting_buybacks']['with_size']}.", '']
    if c:
        L += ['## Completeness and data checks', '', '**Splits: S&P 500 members\' forward splits (Yahoo) with an '
              'announcement 8-K found**, by ex-date year (splits, found):', '',
              ', '.join(f'{y}: {v[1]}/{v[0]}' for y, v in c['splits']['by_year_member_splits_found'].items()), '',
              f"Ratio words found in the announcement filing: {100 * c['splits']['ratio_words_found_share']:.0f}%. "
              f"Days from announcement to ex-date (5/25/50/75/95th percentile): "
              f"{', '.join(str(int(v)) for v in c['splits']['announcement_to_ex_days'].values())}.", '',
              '**Events by filing year** (events / priced / member / eligible / eligible with a size):', '']
        for typ, yrs in c['events_by_year'].items():
            L.append(f"- {'Splits' if typ == 'S' else 'Buybacks'}: " + ', '.join(
                f"{y}: {v['events']}/{v['priced']}/{v['member']}/{v['eligible']}/{v['eligible_with_size']}"
                for y, v in yrs.items()))
        L += ['', '**XBRL authorised-amount changes (member companies, from 2011) with a buyback event from 100 days '
              'before to 15 days after** (changes, with event): ' + ', '.join(
                  f'{y}: {v[1]}/{v[0]}' for y, v in c['xbrl_changes_with_event_nearby'].items()), '',
              f"**Survivorship gap.** Member events of searched companies without Yahoo prices: "
              + '; '.join(f"{k}: {v['without_prices']} of {v['member_events']} ({100 * v['share']:.1f}%)"
                          for k, v in c['survivorship_gap'].items())
              + '. The bigger gap is earlier: S&P 500 members the PEAD study could not map to an SEC company number '
              '(mostly taken over or bankrupt long ago) were never searched. Share of S&P 500 member-days covered by '
              'the searched companies, by year: ' + ', '.join(
                  f'{y}: {100 * v:.0f}%' for y, v in c['member_days_covered_by_searched_companies'].items()), '',
              f"**Buyback sizes**: {json.dumps(c['buyback_sizes']['size_pct_quantiles'])} (percent of market value, "
              f"5/25/50/75/95th percentiles); sources {json.dumps(c['buyback_sizes']['size_source'])}.", '',
              f"**Prices**: {c['prices']['companies_with_prices']} companies priced, "
              f"{c['prices']['companies_without_prices']} without; member-days without prices "
              f"{100 * c['prices']['member_days_without_prices_share']:.1f}%; broken-adjustment days zeroed "
              f"{c['prices']['adjust_flags']}; stitch cuts {len(c['prices']['stitch_cuts'])}; split ex-days moving "
              f"more than 25%: {c['prices']['split_exday_moves_over_25pct']}.", '']
    if nq:
        L += [f"**Nasdaq cross-check**: {nq['tickers_compared']} tickers, {nq['stock_days']} stock-days; daily moves "
              f"differ by more than 0.5 points on {100 * nq['share_moves_differ_over_0.5pt']:.2f}% of days and by "
              f"more than 2 points on {100 * nq['share_moves_differ_over_2pt']:.2f}%; split ex-days (Yahoo, Nasdaq "
              f"move): {nq['split_exdays_yahoo_vs_nasdaq_move']}.", '']
    open(common.HERE + 'TABLES.md', 'w').write('\n'.join(L) + '\n')
    print('\n'.join(L)[:3000])


if __name__ == '__main__':
    main()
