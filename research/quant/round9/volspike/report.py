"""Write TABLES.md from checks.json, relation_*.json, results_fit.json, frozen.json and results_scored.json.

  python -I report.py            (the universe-size table needs the coin panel in R9VOLSPIKE_RAW)
"""
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common  # noqa: E402

HERE = common.HERE
NAMES = {'T1': 'Stocks, high volume + normal return, long-only', 'T2': 'Stocks, long high / short low volume',
         'T3': 'Coins, high volume + normal return, long-only', 'T4_stocks': 'Stocks, up on high volume',
         'T4_coins': 'Coins, up on high volume', 'T5_stocks': 'Stocks, down on high volume',
         'T5_coins': 'Coins, down on high volume'}


def load(name):
    p = HERE / name
    return json.loads(p.read_text()) if p.exists() else None


def pct(x, d=1):
    return '' if x is None else f'{100 * x:+.{d}f}%'


def table(cols, rows):
    out = ['| ' + ' | '.join(cols) + ' |', '|' + '---|' * len(cols)]
    out += ['| ' + ' | '.join(str(c) for c in r) + ' |' for r in rows]
    return '\n'.join(out) + '\n'


def universe_sizes():
    try:
        import core
        mk = core.Market('coins')
    except Exception:
        return None
    rows = []
    for y in range(2018, 2027):
        m = (mk.dates.year == y) & mk.week_end
        u = mk.universe[m].sum(1)
        dead = [s for s, st in zip(mk.names, np.load(common.RAW / 'panel' / 'coins.npz')['status']) if st == 'BREAK']
        dj = np.array([n in set(dead) for n in mk.names])
        rows.append([y, round(float(u.mean()), 1), int(u.min()), int(u.max()),
                     int((mk.universe[m][:, dj]).any(0).sum())])
    return rows


def relation_section(rel, title):
    out = [f'## {title}\n']
    for mname, H in (('stocks', [5, 10, 20, 50]), ('coins', [7, 14, 28, 49])):
        r = rel[mname]
        nb = 10 if mname == 'stocks' else 5
        for window in ('day', 'week'):
            t = r[window]
            out.append(f'### {mname}, {window} window: next-h-day return minus the equal-weight universe, by shock '
                       f'{"decile" if nb == 10 else "quintile"} (1 = calmest volume, {nb} = biggest jump), % '
                       f'(decisions: {t["decisions"]})\n')
            for g in ('all', 'normal_return'):
                rows = [[g, h] + t['buckets_by_shock'][g][str(h)] for h in H]
                out.append(table(['names', 'h days'] + [str(k + 1) for k in range(nb)], rows))
            pc = t['paper_classes_normal_return']
            rows = [[h] + [f'{pc[str(h)][c][0]} ({pc[str(h)][c][1]})' for c in ('high', 'normal', 'low')]
                    + [t['share_top_beats_bottom_normal_return'][str(h)]] for h in H]
            out.append('The paper\'s classes among normal-return names, mean % (decisions with any):\n\n' +
                       table(['h days', 'high volume', 'normal volume', 'low volume',
                              'share of decisions top bucket beat bottom'], rows))
        ev = r['events_move_by_volume']
        out.append(f'### {mname}: the day\'s move (z, own volatility) by volume ratio (vs 50-day average): mean '
                   'next-h-day return minus the universe, % (events)\n')
        keys = list(ev[str(H[0])].keys())
        rows = []
        for k in keys:
            rows.append([k] + [f'{ev[str(h)][k][0]} ({ev[str(h)][k][1]})' for h in H])
        out.append(table(['move, volume', *[f'{h} d' for h in H]], rows))
    return '\n'.join(out)


def main():
    out = ['# Volume spikes: tables (written by report.py)\n']
    ch = load('checks.json') or {}
    s = ch.get('stocks')
    if s:
        out.append('## Data checks: stocks\n')
        out.append(f'Calendar {s["calendar"]}; companies {s["companies"]}; 10x cuts {s["ten_x_cuts"]}; '
                   f'fixes {s["fixes"]}; member-days with a real close {s["member_days_real"]}, of which zero or '
                   f'missing volume {s["member_days_zero_or_missing_volume"]}. Coverage 2004-2018 '
                   f'{s["coverage_2004_2018"]}, 2019-2026 {s["coverage_2019_2026"]}.\n')
        out.append(table(s['coverage_by_year']['cols'], s['coverage_by_year']['rows']))
        out.append(table(s['split_volume_check']['cols'], s['split_volume_check']['rows']))
        out.append(f'Member-day moves beyond +-50%: {len(s["moves_beyond_50pct"])}: ' +
                   '; '.join(f'{a} {b} {c:+.0%}' for a, b, c in s['moves_beyond_50pct']) + '\n')
    c = ch.get('coins')
    if c:
        out.append('## Data checks: coins\n')
        out.append(f'Pairs kept {c["pairs_kept"]}; history series {c["series"]} ({c["series_by_status"]}); candles '
                   f'{c["candles"]}; pairs without candles {len(c["pairs_without_candles"])}; history splits '
                   f'{len(c["history_splits"])}.\n')
        out.append(table(c['vision_crosscheck']['cols'], c['vision_crosscheck']['rows']))
        us = universe_sizes()
        if us:
            out.append('Universe size on weekly decision days (top 50 by baseline quote volume, at least $5M a day):'
                       '\n\n' + table(['year', 'mean', 'min', 'max', 'delisted pairs that were in it'], us))
    rel = load('relation_fit.json')
    if rel:
        out.append(relation_section(rel, 'The fit-period relation (fit years only)'))
    fit = load('results_fit.json')
    if fit:
        out.append('## The fit grid (after costs)\n')
        for test, rows in fit.items():
            out.append(f'### {test}: {NAMES[test]}\n')
            out.append(table(['window', 'hold', 'excess log/yr', 'growth/yr', 'benchmark/yr', 'worst fall', 'Sharpe',
                              'names held', 'cohort size', 'active', 'traded/yr', 'cost/yr'],
                             [[r['window'], r['hold'], pct(r['excess_log_per_year']), pct(r['growth_per_year']),
                               pct(r['bench_growth_per_year']), pct(r['worst_fall'], 0), r['sharpe'],
                               r['names_held_avg'], r['cohort_size_when_active'], r['share_of_decisions_active'],
                               r['traded_per_year'], pct(r['cost_per_year'])] for r in rows]))
    fr = load('frozen.json')
    if fr:
        out.append('## Frozen choices\n\n' + table(['test', 'window', 'hold'],
                                                     [[k, v['window'], v['hold']] for k, v in fr.items()]))
    sc = load('results_scored.json')
    if sc:
        out.append('## The frozen tests on the scored years (run once)\n')
        rows = []
        for t, r in sc.items():
            rows.append([t, r['window'], r['hold'], pct(r['growth_per_year']), pct(r['bench_growth_per_year']),
                         pct(r['excess_log_per_year']), pct(r['worst_fall'], 0), r['sharpe'],
                         round(r['boot_p_centred'], 4), round(r['boot_p_percentile'], 4),
                         r['random_null']['uncentred_position'], r['alpha'], 'PASS' if r['passes'] else 'fail'])
        out.append(table(['test', 'window', 'hold', 'growth/yr', 'benchmark/yr', 'excess log/yr', 'worst fall',
                          'Sharpe', 'P centred', 'P percentile', 'random-null position', 'alpha', 'verdict'], rows))
        rows = [[t, r['usd_2000_end'], r['bench_usd_2000_end'], r['names_held_avg'], r['cohort_size_when_active'],
                 r['share_of_decisions_active'], r['traded_per_year'], pct(r['cost_per_year']),
                 r['rule_log_growth_minus_bench'], r['random_null']['median_log_growth_minus_bench'],
                 f'{r["random_null"]["p05"]} to {r["random_null"]["p95"]}',
                 {k: round(v, 3) for k, v in r['boot_p_centred_blocks'].items()}] for t, r in sc.items()]
        out.append(table(['test', '$2,000 ->', 'benchmark $2,000 ->', 'names held', 'cohort size', 'active',
                          'traded/yr', 'cost/yr', 'rule log growth - bench', 'random median', 'random 5-95%',
                          'P centred, 2/8/13-week blocks'], rows))
        rows = []
        for t, r in sc.items():
            for k, v in r['context'].items():
                rows.append([t, k, pct(v.get('excess_log_per_year')), round(v.get('boot_p_centred', np.nan), 4),
                             pct(v.get('growth_per_year')) if 'growth_per_year' in v else '',
                             v.get('cohort_size_when_active', ''), pct(v.get('ref_growth_per_year'))
                             if 'ref_growth_per_year' in v else ''])
        out.append('### Context (no verdict)\n\n' + table(['test', 'variant', 'excess log/yr', 'P centred',
                                                          'growth/yr', 'cohort size', 'reference growth/yr'], rows))
        st = {t: r['selftest'] for t, r in sc.items() if 'selftest' in r}
        out.append('### Self-test (false alarms of the centred bootstrap on pairs of random paths)\n\n' +
                   table(['test', 'pairs', 'share P < 0.01', 'share P < 0.05'],
                         [[t, v['pairs'], v['share_P_below_0.01'], v['share_P_below_0.05']] for t, v in st.items()]))
        seen = {}
        for t, r in sc.items():
            o = r['others_same_dates']
            seen[(o['from'], o['to'])] = o
        rows = [[f'{a} to {b}', o['years'], o['usd_2000']['T_bills'], o['usd_2000']['SPY_price'],
                 o['usd_2000']['BTCUSDT'], o['usd_2000']['SOLUSDT'], o['usd_2000']['SOL_staked_5pct']]
                for (a, b), o in seen.items()]
        out.append('### $2,000 in the owner\'s other options over the same dates\n\n' +
                   table(['dates', 'years', 'T-bills', 'SPY (price only)', 'BTC', 'SOL', 'SOL staked ~5%'], rows))
    rel = load('relation_scored.json')
    if rel:
        out.append(relation_section(rel, 'The same relation tables on the scored years (context)'))
    (HERE / 'TABLES.md').write_text('\n'.join(out))
    print('TABLES.md written', len('\n'.join(out)))


if __name__ == '__main__':
    main()
