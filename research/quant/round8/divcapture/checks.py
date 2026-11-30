"""Step 4: data checks before any return (PLAN.md section 2). Writes checks.json and scratch bad_days.json.

Usage: python -I checks.py list    -> the big single-day moves and the stocks to cross-check with Yahoo
       python -I checks.py final   -> everything, after fetch_other.py check <stocks> has run
No strategy return, drop or trade outcome is computed here; only prices, factors, dates and counts.
"""
import csv
import datetime as dt
import gzip
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402
import score  # noqa: E402

S = common.SCRATCH
KNOWN_SPLITS = {'AAPL': [('2020-08-31', 4.0)], 'NVDA': [('2021-07-20', 4.0), ('2024-06-10', 10.0)],
                'WMT': [('2024-02-26', 3.0)], 'AVGO': [('2024-07-15', 10.0)]}


def factor_changes(P, k):
    a = P.A[k]
    out = []
    last = None
    for i in range(P.n):
        if not np.isfinite(a[i]):
            continue
        if last is not None and abs(a[i] - a[last]) > 1e-9:
            out.append((P.days[i], round(float(a[last] / a[i]), 4)))
        last = i
    return out


def big_moves(P):
    out = []
    for k, s in enumerate(P.syms):
        r = P.TR[k]
        for i in np.where(np.isfinite(r) & (np.abs(r) > 0.25))[0]:
            out.append((s, P.days[i], round(float(r[i]), 4)))
    return out


def windows(P):
    evs, _ = score.stock_events(P)
    w = {}
    for e in evs:
        w.setdefault(e['sym'], []).append((e['iC'], e['iE'] + 5))
    return w


def main():
    what = sys.argv[1]
    P = score.Panel()
    moves = big_moves(P)
    win = windows(P)
    in_win = sorted({s for s, d, _ in moves
                     if any(a <= P.di[d] <= b for a, b in win.get(s, []))})
    to_check = in_win[:15]
    if what == 'list':
        print('moves beyond +-25%:', len(moves))
        for m in moves:
            print(' ', m)
        print('in trade windows:', in_win)
        print('to check with Yahoo:', ' '.join(to_check))
        return
    # ---- final checks
    chk = {'prep': json.load(open(common.HERE + 'prep_stats.json'))}
    chk['big_moves'] = moves
    chk['big_moves_in_trade_windows'] = in_win
    # amendment 3: none falls inside a trade window, so no Yahoo request is needed for the trades; every such day is
    # kept out of the random-day draws and the rotation's holding windows (HON's -51% on Jun 29, 2026 is a spin-off
    # Nasdaq did not adjust)
    bad = {}
    for s2, day, _ in moves:
        bad.setdefault(s2, []).append(day)
    chk['bad_days'] = bad
    json.dump(bad, open(S + 'bad_days.json', 'w'), indent=1)

    # ---- events
    ev = []
    with gzip.open(common.HERE + 'events.csv.gz', 'rt') as f:
        ev = list(csv.DictReader(f))
    st = [e for e in ev if e['kind'] == 'stock' and e['ex_date'] >= '2016-11-28']
    lead = []
    for e in st:
        if e['declared']:
            lead.append((dt.date.fromisoformat(e['ex_date']) - dt.date.fromisoformat(e['declared'])).days)
    lead = np.array(lead)
    chk['events'] = {'stock_events_since_nov_2016': len(st), 'companies': len({e['symbol'] for e in st}),
                     'no_declaration_date': sum(1 for e in st if not e['declared']),
                     'rows_summed_same_ex_date': sum(1 for e in st if int(e['rows']) > 1),
                     'declared_days_before_ex': {'p5': float(np.percentile(lead, 5)),
                                                 'median': float(np.median(lead)),
                                                 'p95': float(np.percentile(lead, 95)),
                                                 'share_under_3_days': float(np.mean(lead < 3)),
                                                 'share_negative': float(np.mean(lead < 0))},
                     'per_company_year_median': float(np.median(list(
                         __import__('collections').Counter((e['symbol'], e['ex_date'][:4]) for e in st
                                                           if '2017' <= e['ex_date'][:4] <= '2025').values())))}
    evs, counts = score.stock_events(P)
    chk['eligibility'] = counts
    chk['eligible_by_year'] = {y: sum(1 for e in evs if P.days[e['iC']][:4] == y)
                               for y in sorted({P.days[e['iC']][:4] for e in evs})}
    big = [(e['sym'], e['ex'], round(e['y'], 4)) for e in evs if e['y'] > 0.05]
    chk['yield_above_5pct'] = big
    chk['etf_events'] = {s: sum(1 for e in ev if e['symbol'] == s and e['ex_date'] >= '2017-01-01')
                         for s in common.ETFS_V5}

    # ---- payout-yield steps (a missed split would show as a lasting step of about the split ratio)
    steps = {}
    for s, evs_s in P.events.items():
        if s not in P.si:
            continue
        k = P.si[s]
        ys = []
        for e in evs_s:
            i = P.di.get(e['ex_date'])
            if i is None or i < 1 or not np.isfinite(P.A[k, i]) or not np.isfinite(P.C[k, i - 1]):
                continue
            ys.append((e['ex_date'], float(e['amount']) / P.A[k, i] / P.C[k, i - 1]))
        for j in range(3, len(ys) - 3):
            before = np.median([y for _, y in ys[j - 3:j]])
            after = np.median([y for _, y in ys[j:j + 3]])
            r = after / before
            if r > 1.8 or r < 0.55:
                steps.setdefault(s, []).append((ys[j - 1][0], ys[j][0], round(float(r), 2)))
    chk['payout_yield_steps'] = steps

    # ---- split factors
    ch = {}
    for k, s in enumerate(P.syms):
        c = factor_changes(P, k)
        if c:
            ch[s] = c
    chk['split_factor_changes'] = ch
    chk['days_without_factor'] = {s: int(np.sum(np.isfinite(P.C[k]) & ~np.isfinite(P.A[k])))
                                  for k, s in enumerate(P.syms)
                                  if np.sum(np.isfinite(P.C[k]) & ~np.isfinite(P.A[k])) > 0}
    chk['known_splits'] = {s: {'expected': v, 'found': ch.get(s, 'not in panel' if s not in P.si else [])}
                           for s, v in KNOWN_SPLITS.items()}

    # ---- Nasdaq against Yahoo for the 6 Nasdaq names
    yc = {}
    for s in common.YAHOO_NASDAQ:
        p = S + f'yahoo/{s}.json'
        if s not in P.si or not os.path.exists(p):
            yc[s] = 'missing'
            continue
        k = P.si[s]
        days, o, c, v, divs, splits = score.yahoo_series(p)
        yi = {d: i for i, d in enumerate(days)}
        both = [(P.C[k, i], c[yi[d]]) for i, d in enumerate(P.days) if d in yi and np.isfinite(P.C[k, i])]
        x = np.array(both)
        within = float(np.mean(np.abs(x[:, 0] / x[:, 1] - 1) < 0.005))
        nd = {e['ex_date']: float(e['amount']) / P.A[k, P.di[e['ex_date']]] for e in ev
              if e['symbol'] == s and e['ex_date'] in P.di and np.isfinite(P.A[k, P.di[e['ex_date']]])}
        yd = {d: a for d, a in divs.items() if P.days[0] <= d <= P.days[-1]}
        same = [d for d in nd if d in yd]
        amt_ok = sum(1 for d in same if abs(nd[d] / yd[d] - 1) < 0.01)
        yc[s] = {'common_days': len(x), 'closes_within_0.5pct': within, 'nasdaq_ex_dates': len(nd),
                 'yahoo_ex_dates': len(yd), 'same_dates': len(same), 'amounts_within_1pct': amt_ok,
                 'only_nasdaq': sorted(set(nd) - set(yd))[:10], 'only_yahoo': sorted(set(yd) - set(nd))[:10],
                 'yahoo_splits': [sp for sp in splits if sp[0] >= P.days[0]], 'nasdaq_factor_changes': ch.get(s, [])}
    chk['nasdaq_vs_yahoo'] = yc
    # ---- SPY: Nasdaq closes + Yahoo dividends against Yahoo's adjusted close (yearly drift)
    if not os.path.exists(S + 'yahoo/SPY.json'):
        json.dump(chk, open(common.HERE + 'checks.json', 'w'), indent=1, default=str)
        print('SPY from Yahoo missing: partial checks written')
        print(json.dumps({k: chk[k] for k in ('events', 'eligibility', 'known_splits', 'nasdaq_vs_yahoo',
                                             'days_without_factor', 'etf_events')}, indent=1, default=str))
        return
    d = json.load(open(S + 'yahoo/SPY.json'))['chart']['result'][0]
    ts = [(dt.datetime.fromtimestamp(t, dt.timezone.utc) - dt.timedelta(hours=5)).date().isoformat()
          for t in d['timestamp']]
    adj = dict(zip(ts, d['indicators']['adjclose'][0]['adjclose']))
    ycl = dict(zip(ts, d['indicators']['quote'][0]['close']))
    yrs = {}
    for y in range(2017, 2027):
        dd = [x for x in P.days if x[:4] == str(y)]
        i0, i1 = P.di[dd[0]] - 1, P.di[dd[-1]]
        mine = P.spy(i0, i1)
        yah = adj[P.days[i1]] / adj[P.days[i0]] - 1
        yrs[y] = round(float(mine - yah), 5)
    chk['spy_total_return_vs_yahoo_adjclose_yearly_diff'] = yrs
    chk['spy_close_vs_yahoo_within_0.5pct'] = float(np.mean([abs(P.spy_close[i] / ycl[x] - 1) < 0.005
                                                             for i, x in enumerate(P.days) if ycl.get(x)]))
    chk['tbill_rate_range'] = [float(np.nanmin(P.tb_rate)), float(np.nanmax(P.tb_rate))]
    chk['price_gaps'] = {s: int(np.sum(P.MEM[k] & ~np.isfinite(P.C[k]))) for k, s in enumerate(P.syms)
                         if np.sum(P.MEM[k] & ~np.isfinite(P.C[k])) > 0}
    json.dump(chk, open(common.HERE + 'checks.json', 'w'), indent=1, default=str)
    print(json.dumps({k: chk[k] for k in ('events', 'eligibility', 'known_splits', 'nasdaq_vs_yahoo',
                                         'spy_total_return_vs_yahoo_adjclose_yearly_diff', 'bad_days',
                                         'days_without_factor', 'price_gaps', 'etf_events')},
                     indent=1, default=str))


if __name__ == '__main__':
    main()
