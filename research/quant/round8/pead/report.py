"""Write TABLES.md from train_results.json, results.json, checks.json and context.json (all in this folder)."""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__)) + '/'


def pct(x, d=2):
    return '' if x is None else f'{100 * x:+.{d}f}%'


def p_(x):
    return f'{x:.4f}' if x >= 0.0001 else '<0.0001'


def variants_table(res):
    rows = ['| Rule | Trades | A year | Mean net a trade | Median | Beat SPY | Over SPY (P) | Over random same-size, '
            'same-sector stocks (P) | Over random days, same stock (P) | Costs a round trip |',
            '|---|---|---|---|---|---|---|---|---|---|']
    for v, x in res['variants'].items():
        name = f"{v}: top {'10' if x['signal'] == 'top10' else '5'}%, {x['hold']} days"
        rows.append(f"| {name} | {x['n']} | {x['trades_a_year']} | {pct(x['mean_net'])} | {pct(x['median_net'])} | "
                    f"{100 * x['share_beat_spy']:.0f}% | {pct(x['x_spy']['mean'])} ({p_(x['x_spy']['P'])}) | "
                    f"{pct(x['x_null']['mean'])} ({p_(x['x_null']['P'])}) | {pct(x['x_days']['mean'])} "
                    f"({p_(x['x_days']['P'])}) | {pct(x['mean_cost_round_trip'])} |")
    return '\n'.join(rows)


def drift_table(res):
    t = res['drift_by_decile']
    rows = ['| Surprise decile | Announcements | Days -1..+1 (the surprise) | Days 2-5 | Days 2-20 | Days 2-60 |',
            '|---|---|---|---|---|---|']
    for d in map(str, range(1, 11)):
        x = t[d]
        rows.append(f"| {d}{' (worst)' if d == '1' else ' (best)' if d == '10' else ''} | {x['n']} | {pct(x['ear'])} | "
                    f"{pct(x['d2_5'])} | {pct(x['d2_20'])} | {pct(x['d2_60'])} |")
    tb = t['top_minus_bottom']
    rows.append(f"| best minus worst | | | {pct(tb['d2_5'])} | {pct(tb['d2_20'])} | {pct(tb['d2_60'])} |")
    return '\n'.join(rows)


def era_table(tr, res):
    rows = ['| Era | Announcements | Best 10%: days 2-60 vs SPY | Worst 10%: days 2-60 vs SPY | '
            'Best minus worst, 2-20 | '
            'Best minus worst, 2-60 |', '|---|---|---|---|---|---|']
    for r in (tr, res):
        for name, x in r['drift_by_era'].items():
            rows.append(f"| {name} | {x['n']} | {pct(x['top']['d2_60'])} | {pct(x['bottom']['d2_60'])} | "
                        f"{pct(x['top_minus_bottom']['d2_20'])} | {pct(x['top_minus_bottom']['d2_60'])} |")
    return '\n'.join(rows)


def rule_eras(tr, res):
    rows = ['| Rule | ' + ' | '.join(n for r in (tr, res) for n in next(iter(r['eras'].values()))) + ' |']
    rows.append('|---' * (1 + sum(len(next(iter(r['eras'].values()))) for r in (tr, res))) + '|')
    for v in tr['eras']:
        cells = []
        for r in (tr, res):
            for n, x in r['eras'][v].items():
                cells.append(f"{pct(x['x_spy'])} / {pct(x['x_null'])} ({x['n']})")
        rows.append(f'| {v} | ' + ' | '.join(cells) + ' |')
    return '\n'.join(rows)


def ls_table(tr, res):
    rows = ['| Period | Hold | Best 10% trades | Worst 10% trades | Spread before costs (P) | Spread after costs (P) | '
            'Worst 10% bought: over SPY after costs |', '|---|---|---|---|---|---|---|']
    for label, r in (('fitting', tr), ('scored', res)):
        for H, x in r['long_short'].items():
            rows.append(f"| {label} | {H} | {x['n_top']} | {x['n_bottom']} | {pct(x['spread_gross'])} "
                        f"({p_(x['P_gross'])}) | {pct(x['spread_net'])} ({p_(x['P_net'])}) | "
                        f"{pct(x['bottom_long_x_spy_net'])} |")
    return '\n'.join(rows)


def portfolio_table(res, ctx):
    rows = ['| Rule or holding | $2,000 became | A year | Worst drop | Positions open (mean / most) | Notes |',
            '|---|---|---|---|---|---|']
    for v, x in res['portfolio'].items():
        a = x['all_signals_equal_weight']
        rows.append(f"| {v}, every signal | ${a['end_2000']:,.0f} | {pct(a['cagr'], 1)} | {pct(a['max_dd'], 0)} | "
                    f"{a['positions_open_mean']} / {a['positions_open_max']} | "
                    f"idle {100 * a['days_with_no_position']:.0f}% "
                    f"of days |")
        s = x['ten_slots_2000']
        rows.append(f"| {v}, 10 slots of a tenth | ${s['end_2000']:,.0f} | {pct(s['cagr'], 1)} | "
                    f"{pct(s['max_dd'], 0)} | "
                    f"10 at most | took {s['taken']}, skipped {s['skipped']} |")
    for name, a in res['benchmarks'].items():
        rows.append(f"| {name} | ${a['end_2000']:,.0f} | {pct(a['cagr'], 1)} | {pct(a['max_dd'], 0)} | | |")
    for name, a in ctx.get('holding', {}).items():
        rows.append(f"| {name} | ${a['end_2000']:,.0f} | {pct(a['cagr'], 1)} | {pct(a['max_dd'], 0)} | | "
                    f"{a.get('note', '')} |")
    return '\n'.join(rows)


def stress_table(res):
    rows = ['| Rule | Over SPY, costs x2 (P) | Over random stocks, costs x2 (P) |', '|---|---|---|']
    for v, x in res['stress_costs_x2'].items():
        rows.append(f"| {v} | {pct(x['x_spy'][0])} ({p_(x['x_spy'][1])}) | "
                    f"{pct(x['x_null'][0])} ({p_(x['x_null'][1])}) |")
    return '\n'.join(rows)


def main():
    tr = json.load(open(HERE + 'train_results.json'))
    res = json.load(open(HERE + 'results.json'))
    ctx = json.load(open(HERE + 'context.json')) if os.path.exists(HERE + 'context.json') else {}
    out = ['# PEAD test: all tables', '',
           'Generated by `report.py` from train_results.json (fitting years), results.json (scored years) and '
           'context.json. Returns are per trade unless said otherwise; "over SPY" = the trade after costs minus SPY '
           'over the same days; P = the share of 10,000 block-bootstrap resamples of months at or below 0. The bar: '
           'both P < 0.01 on the scored years.', '',
           f"## 1. The rules on the fitting years ({tr['first_day']} to {tr['last_day']})", '', variants_table(tr), '',
           f"Headline rule chosen on these years: **{tr['headline']}**.", '',
           f"## 2. The rules on the scored years ({res['first_day']} to {res['last_day']}), scored once", '',
           variants_table(res), '',
           'Passes the bar: ' + (', '.join(v for v, x in res['variants'].items() if x['passes']) or 'none') + '.', '',
           '## 3. The drift by surprise decile (abnormal return = the stock minus SPY, buy and hold)', '',
           '### Fitting years', '', drift_table(tr), '', '### Scored years', '', drift_table(res), '',
           '## 4. By era', '', era_table(tr, res), '',
           '### The rules by era (over SPY / over random stocks, after costs; trades)', '', rule_eras(tr, res), '',
           '## 5. Long-short spread (context only; short-side borrow fees not counted)', '', ls_table(tr, res), '',
           '## 6. Costs doubled (scored years)', '', stress_table(res), '',
           f"## 7. Money: $2,000 from {res['first_day']} to {res['last_day']}", '', portfolio_table(res, ctx), '']
    open(HERE + 'TABLES.md', 'w').write('\n'.join(out))
    print('TABLES.md written')


if __name__ == '__main__':
    main()
