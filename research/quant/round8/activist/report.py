"""TABLES.md from event_stats.json, checks.json, fit_results.json, results.json, money.json and fates.json."""
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script's folder
import common  # noqa: E402

NAMES = {'V1': 'V1 ACT, 12 months', 'V2': 'V2 ACT, 6 months', 'V3': 'V3 ALL, 12 months',
         'V4': 'V4 ACT small (DV < $10M), 12 months', 'V5': 'V5 ACT, entry 5 days later, 12 months',
         'ALL_6m': 'ALL, 6 months (context)', 'ACT_large_12m': 'ACT large (DV >= $10M), 12 months (context)',
         'ACT_groupA_12m': 'ACT group A only, 12 months (context)', 'ACT_3m': 'ACT, 3 months (context)',
         'ALL_3m': 'ALL, 3 months (context)'}


def load(name):
    p = common.HERE + name
    return json.load(open(p)) if os.path.exists(p) else None


def pct(x, d=1):
    return '' if x is None else f'{100 * x:+.{d}f}%'


def p3(x):
    return '' if x is None else (f'{x:.4f}' if x < 0.001 else f'{x:.3f}')


def verdict(k, s):
    if s.get('passes'):
        return 'yes'
    return 'no' if k in ('V1', 'V2', 'V3', 'V4', 'V5') and 'uncentred_share' in s else ''


def rules_table(res, title):
    out = [f'### {title}', '',
           '| Rule | Trades | a year | Open at once (mean) | Mean net / trade | SPY same days | Null same days | '
           'Beat SPY | Month vs SPY (P) | vs SPY+div (P) | Month vs null (P) | Uncentred | Passes |',
           '|---|---|---|---|---|---|---|---|---|---|---|---|---|']
    for k, nm in NAMES.items():
        s = res.get(k) or {}
        if not s.get('trades'):
            out.append(f'| {nm} | 0 | | | | | | | | | | | |')
            continue
        out.append(
            f"| {nm} | {s['trades']} | {s['trades_a_year']} | {s['positions_open_mean']} | {pct(s['mean_net'])} | "
            f"{pct(s['mean_spy'])} | {pct(s['mean_null'])} | {100 * s['share_beat_spy']:.0f}% | "
            f"{pct(s['month_excess_spy'], 2)} ({p3(s['P_spy'])}) | {pct(s['month_excess_spy_tr'], 2)} "
            f"({p3(s['P_spy_tr'])}) | {pct(s['month_excess_null'], 2)} ({p3(s['P_null'])}) | "
            f"{p3(s.get('uncentred_share'))} | {verdict(k, s)} |")
    out.append('')
    out.append('Per trade (context; overlapping holds make these P values optimistic):')
    out.append('')
    out.append('| Rule | Median net | Excess vs SPY / trade (P) | Excess vs null / trade (P) | '
               'Growth a year: rule / SPY / null '
               '| Cost x2: month vs SPY (P), vs null (P) |')
    out.append('|---|---|---|---|---|---|')
    for k, nm in NAMES.items():
        s = res.get(k) or {}
        if not s.get('trades'):
            continue
        stress = ''
        if 'stress_month_excess_spy' in s:
            stress = (f"{pct(s['stress_month_excess_spy'], 2)} ({p3(s['stress_P_spy'])}), "
                      f"{pct(s['stress_month_excess_null'], 2)} ({p3(s['stress_P_null'])})")
        out.append(f"| {nm} | {pct(s['median_net'])} | {pct(s['trade_excess_spy'])} ({p3(s['trade_P_spy'])}) | "
                   f"{pct(s['trade_excess_null'])} ({p3(s['trade_P_null'])}) | {pct(s['port_growth_a_year'])} / "
                   f"{pct(s['spy_growth_a_year'])} / {pct(s['null_growth_a_year'])} | {stress} |")
    out.append('')
    return out


def paths_table(res, title):
    out = [f'### {title}', '', '| Universe | Trades | Filing-day jump vs SPY (mean / median) | Day -10 | Day -5 | '
           'Day -1 | Day 0 | Day +5 | +1 month vs SPY (net) | +3 months | +6 months | +12 months | '
           '+12 months vs null (net) |',
           '|---|---|---|---|---|---|---|---|---|---|---|---|---|']
    for k, nm in (('V1', 'ACT'), ('V3', 'ALL')):
        s = (res.get(k) or {}).get('paths')
        if not s:
            continue
        out.append(f"| {nm} | {res[k]['trades']} | {pct(s['filing_jump_vs_spy_mean'])} / "
                   f"{pct(s['filing_jump_vs_spy_median'])} | {pct(s['day-10'])} | {pct(s['day-5'])} | "
                   f"{pct(s['day-1'])} | {pct(s['day+0'])} | {pct(s['day+5'])} | {pct(s.get('+21_net_vs_spy'))} | "
                   f"{pct(s.get('+63_net_vs_spy'))} | {pct(s.get('+126_net_vs_spy'))} | "
                   f"{pct(s.get('+252_net_vs_spy'))} | "
                   f"{pct(s.get('+252_net_vs_null'))} |")
    out.append('')
    out.append('Days -10 to +5: the gross move above SPY from the close 11 trading days before day 0 '
               '(day 0 = the entry '
               'close). Months: from the entry close, after costs.')
    out.append('')
    return out


def eras():
    """Per-trade excess by era of entry (context), from the saved trade arrays of V1 and V3 (both periods)."""
    p = common.raw('work', 'panel.npz')
    if not os.path.exists(p):
        return []
    cal = np.load(p)['cal']
    cuts = [(2005, 2008), (2009, 2012), (2013, 2016), (2017, 2020), (2021, 2025)]
    out = ['### Per trade by era of entry (context; 12-month holds, after costs)', '',
           '| Rule | Era | Trades | Mean net | vs SPY | vs null | Share beating SPY |', '|---|---|---|---|---|---|---|']
    for name in ('V1', 'V3'):
        parts = [common.raw('work', f'{per}_{name}.npz') for per in ('fit', 'score')]
        zs = [np.load(x) for x in parts if os.path.exists(x)]
        if not zs:
            continue
        t0 = np.concatenate([z['t0'] for z in zs])
        net = np.concatenate([z['net'] for z in zs])
        spy = np.concatenate([z['spy'] for z in zs])
        nul = np.concatenate([z['null_net'] for z in zs])
        yr = cal[t0] // 10000
        for a, b in cuts:
            m = (yr >= a) & (yr <= b)
            if m.sum() == 0:
                continue
            out.append(f"| {NAMES[name]} | {a}-{b} | {int(m.sum())} | {pct(net[m].mean())} | "
                       f"{pct((net[m] - spy[m]).mean())} | {pct((net[m] - nul[m]).mean())} | "
                       f"{100 * np.mean(net[m] > spy[m]):.0f}% |")
    out.append('')
    return out


def main():
    st = load('event_stats.json')
    fit = load('fit_results.json')
    sc = load('results.json')
    money = load('money.json')
    fates = load('fates.json')
    L = ['# Activist 13D study: all tables', '', 'Generated by `report.py`. Percentages are per trade unless marked '
         '"month" (the mean monthly excess of the calendar-time portfolio, the bar\'s statistic).', '']
    if st:
        L += ['## 1. Filings and events by year', '',
              '| Year | Initial 13Ds | Filer = subject | Fund/shell target | ALL events | ... with a ticker | '
              'ALL priced '
              '& eligible | ACT filings | ACT events | ... with a ticker | ACT priced & eligible |',
              '|---|---|---|---|---|---|---|---|---|---|---|']
        cov = (fit or {}).get('coverage') or {}
        for y in sorted(st):
            d = st[y]
            ea = (cov.get('all') or {}).get(y, {}).get('priced_eligible', '')
            ec = (cov.get('act') or {}).get(y, {}).get('priced_eligible', '')
            L.append(f"| {y} | {d['initial']} | {d['excluded_filer_is_subject']} | {d['excluded_fund_or_shell']} | "
                     f"{d['events_all']} | {d['events_all_with_ticker']} | {ea} | {d['act_filings']} | "
                     f"{d['events_act']} | {d['events_act_with_ticker']} | {ec} |")
        L.append('')
        if cov:
            L += ['Why events were not traded (all years):', '', '| Universe | Reason | Events |', '|---|---|---|']
            for u in ('all', 'act'):
                tot = {}
                for y, d in cov[u].items():
                    for k, v in d.items():
                        tot[k] = tot.get(k, 0) + v
                for k, v in sorted(tot.items()):
                    if k != 'events':
                        L.append(f'| {u.upper()} | {k.replace("_", " ")} | {v} |')
            L.append('')
    if fates:
        L += ['## 2. What happened to targets without prices (EDGAR filings after the 13D)', '',
              '| Group | Subjects | Acquired | Bankrupt | Other delisting / deregistration | Still filing in 2026 | '
              'Unknown |',
              '|---|---|---|---|---|---|---|']
        for g, d in fates.items():
            L.append(f"| {g} | {d['n']} | {d['acquired']} | {d['bankrupt']} | {d['delisted']} | {d['still_filing']} | "
                     f"{d['unknown']} |")
        L.append('')
    if fit:
        L += ['## 3. Fitting events (day 0 in 2005-2016)', '']
        L += paths_table(fit, 'The jump and the drift, fitting events')
        L += rules_table(fit, 'The rules on fitting events')
    if sc:
        L += ['## 4. Scored events (day 0 from Jan 3, 2017), scored once', '']
        L += rules_table(sc, 'The rules on scored events')
        L += paths_table(sc, 'The jump and the drift, scored events')
    L += eras()
    if money:
        L += ['## 5. Money: $2,000 from Jan 3, 2017', '', '| Holding | End value | a year | Worst fall |',
              '|---|---|---|---|']
        for k in ('SPY_price_only', 'SPY_with_dividends', 'T_bills'):
            d = money[k]
            L.append(f"| {k.replace('_', ' ')} | ${d['end']:,.0f} | {pct(d['a_year'])} | {pct(d.get('worst_fall'))} |")
        for k in NAMES:
            d = money.get(k)
            if d:
                L.append(f"| {NAMES[k]}: 10 slots, idle cash in T-bills | ${d['small_account_end']:,.0f} | "
                         f"{pct(d['small_account_a_year'])} | {pct(d['small_account_worst_fall'])} |")
        for k in ('BTC-USD', 'SOL-USD'):
            d = money.get(k)
            if d:
                L.append(f"| {k} bought once (from {d['from']}) | ${d['end_value']:,.0f} | | |")
        if money.get('SOL-USD'):
            L.append(f"| SOL staked at ~5% a year (assumed) | ${money['SOL-USD']['staked_5pct_end_value']:,.0f} | | |")
        L.append('')
        L += ['| Rule | All signals, equal $: growth a year | Worst monthly fall | 10-slot account: signals taken | '
              'skipped (slots full) |', '|---|---|---|---|---|']
        for k in NAMES:
            d = money.get(k)
            if d:
                L.append(f"| {NAMES[k]} | {pct(d['all_signals_growth_a_year'])} | "
                         f"{pct(d['all_signals_worst_month_fall'])} | {d['signals_taken']} | "
                         f"{d['signals_skipped_slots_full']} |")
        L.append('')
    open(common.HERE + 'TABLES.md', 'w').write('\n'.join(L) + '\n')
    print('TABLES.md', len(L), 'lines')


if __name__ == '__main__':
    main()
