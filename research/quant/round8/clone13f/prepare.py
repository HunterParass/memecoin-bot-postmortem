"""Step 6: the price panel (PLAN section 3): Yahoo files -> one array of total-return values on SPY's calendar.

Data rules: missing closes carried up to 5 trading days (a longer gap ends the series until it trades again);
Amendment 3 (round 8's rule): a day where Yahoo's adjusted return and its close-plus-dividend return differ by more
than 3 points gets a 0 return; daily moves above +200% or below -80% are listed. Also: actual (unadjusted) closes
for the price check, S&P 500 membership masks (round 8's rule), and the calendar check against build.py's.
Writes scratch work/panel.npz and work/meta.json; repo: prep_stats.json.
"""
import csv
import datetime as dt
import gzip
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build  # noqa: E402
import common  # noqa: E402

sys.path.insert(0, common.HERE + '../pead/')
import mapping  # noqa: E402

Y = common.S + 'yahoo/'
W = common.S + 'work/'
END = dt.date(2026, 11, 27)
CUT = {'PARA': dt.date(2025, 8, 7)}  # Amendment 8: Paramount stopped trading (Skydance merger); later rows are junk


def load(sym):
    p = Y + f'{sym}.json.gz'
    if not os.path.exists(p):
        return None
    try:
        r = json.load(gzip.open(p))['chart']['result'][0]
    except Exception:
        return None
    ts = r.get('timestamp')
    if not ts:
        return None
    q = r['indicators']['quote'][0]
    adj = r['indicators'].get('adjclose', [{}])[0].get('adjclose') or [None] * len(ts)
    off = r['meta'].get('gmtoffset', -18000)
    days = [dt.datetime.fromtimestamp(t + off, dt.timezone.utc).date() for t in ts]
    ev = r.get('events', {})
    divs = {dt.datetime.fromtimestamp(int(k) + off, dt.timezone.utc).date(): v['amount']
            for k, v in ev.get('dividends', {}).items()}
    splits = [(dt.datetime.fromtimestamp(int(k) + off, dt.timezone.utc).date(), v['numerator'] / v['denominator'])
              for k, v in ev.get('splits', {}).items() if v.get('denominator')]
    out = {}
    for d, c, a in zip(days, q.get('close') or [None] * len(ts), adj):
        out[d] = (c, a)
    return {'days': out, 'divs': divs, 'splits': sorted(splits), 'type': r['meta'].get('instrumentType', ''),
            'name': r['meta'].get('longName') or r['meta'].get('shortName') or ''}


def main():
    os.makedirs(W, exist_ok=True)
    stats = {}
    spy = load('SPY')
    cal = sorted(d for d, (c, a) in spy['days'].items() if a is not None and dt.date(2011, 12, 1) <= d <= END)
    T = len(cal)
    rule = [d for d in (cal[0] + dt.timedelta(i) for i in range((END - cal[0]).days + 1)) if build.trading(d)]
    stats['calendar'] = {'first': str(cal[0]), 'last': str(cal[-1]), 'days': T,
                         'rule_not_in_spy': [str(d) for d in sorted(set(rule) - set(cal))],
                         'spy_not_in_rule': [str(d) for d in sorted(set(cal) - set(rule))]}
    ix = {d: i for i, d in enumerate(cal)}

    status = {r['symbol']: r['http'] for r in csv.DictReader(open(Y + '_status.csv'))}
    syms = sorted(s for s, h in status.items() if h in ('200', '-1'))
    V = np.full((T, len(syms)), np.nan)  # total-return value, carried <= 5 days, NaN when not trading
    ACT = np.full((T, len(syms)), np.nan)  # actual close (split-adjusted close x later splits)
    flags, jumps, types, names = [], [], {}, {}
    for j, s in enumerate(syms):
        y = load(s)
        if y is None:
            continue
        types[s], names[s] = y['type'], y['name']
        c = np.full(T, np.nan)
        a = np.full(T, np.nan)
        dv = np.zeros(T)
        for d, (cl, ad) in y['days'].items():
            if d in ix:
                if cl is not None:
                    c[ix[d]] = cl
                if ad is not None:
                    a[ix[d]] = ad
        for d, amt in y['divs'].items():
            if d in ix:
                dv[ix[d]] = amt
        fac = np.ones(T)
        for d, ratio in y['splits']:
            fac[np.array(cal) < d] *= ratio
        ACT[:, j] = c * fac
        # daily returns on days with a close; carry up to 5 days
        val = np.full(T, np.nan)
        last_i, v = None, None
        for i in range(T):
            if not np.isnan(a[i]) and a[i] > 0:
                if last_i is None or i - last_i > 6:
                    v = 1.0  # (re)start after a long gap: the simulation never spans a NaN, only ratios are used
                else:
                    r = a[i] / a[last_i] - 1
                    if not np.isnan(c[i]) and not np.isnan(c[last_i]) and c[last_i] > 0:
                        rc = (c[i] + dv[i]) / c[last_i] - 1
                        if abs(r - rc) > 0.03:
                            flags.append((s, str(cal[i]), round(r, 4), round(rc, 4)))
                            r = 0.0
                    if r > 2 or r < -0.8:
                        jumps.append((s, str(cal[i]), round(r, 4)))
                    v *= 1 + r
                last_i = i
                val[i] = v
            elif last_i is not None and i - last_i <= 5:
                val[i] = v
        if s in CUT:
            val[np.array(cal) >= CUT[s]] = np.nan
            ACT[np.array(cal) >= CUT[s], j] = np.nan
        V[:, j] = val
    stats['symbols'] = len(syms)
    stats['adjust_flags'] = len(flags)
    stats['jumps'] = [x for x in jumps if x[0] != '^IRX' and not (x[0] in CUT and x[1] >= str(CUT[x[0]]))]
    with open(common.HERE + 'adjust_flags.csv', 'w', newline='') as f:
        w = csv.writer(f)
        w.writerow(['symbol', 'date', 'r_adjusted', 'r_close_plus_dividend'])
        w.writerows(flags)

    # S&P 500 membership: per company (CIK) one ticker with prices (round 8's rule)
    uni = {r['ticker']: r for r in csv.DictReader(open(common.HERE + '../pead/universe_tickers.csv'))}
    col = {s: j for j, s in enumerate(syms)}
    caln = np.array([np.datetime64(d) for d in cal])
    memb = np.zeros((T, len(syms)), bool)
    tick_mem = {}
    for k, d0 in enumerate(build.MEM_DATES):
        d1 = build.MEM_DATES[k + 1] if k + 1 < len(build.MEM_DATES) else dt.date(2100, 1, 1)
        rows = np.where((caln >= np.datetime64(d0)) & (caln < np.datetime64(d1)))[0]
        if len(rows):
            for t in build.MEM_SETS[k]:
                tick_mem.setdefault(t, []).append(rows)
    by_cik = {}
    for r in mapping.usable():
        by_cik.setdefault(r['cik'], []).append(r['ticker'].replace('.', '-'))
    company = []  # (cik, ticker column)
    for cik, ticks in sorted(by_cik.items()):
        m = np.zeros(T, bool)
        for t in ticks:
            if t in tick_mem:
                m[np.concatenate(tick_mem[t])] = True
            u = uni.get(t.replace('-', '.'), uni.get(t, {}))
            if u.get('is_current') == '1' and u.get('wiki_added'):
                m[caln >= np.datetime64(u['wiki_added'])] = True
        best = [t for t in ticks if t in col and types.get(t) in ('EQUITY', '')]
        if not best:
            continue
        t = max(best, key=lambda t: (np.sum(~np.isnan(V[:, col[t]]) & m), t))
        memb[:, col[t]] |= m
        company.append((cik, t))
    # ticker-level member flag for costs: the day's list, or a current member since its date added
    memt = np.zeros((T, len(syms)), bool)
    for s, j in col.items():
        if s in tick_mem:
            memt[np.concatenate(tick_mem[s]), j] = True
        u = uni.get(s.replace('-', '.'), uni.get(s, {}))
        if u.get('is_current') == '1' and u.get('wiki_added'):
            memt[caln >= np.datetime64(u['wiki_added']), j] = True
    memt |= memb
    stats['sp_companies_with_prices'] = len(company)
    stats['sp_companies_usable'] = len(by_cik)
    np.savez_compressed(W + 'panel.npz', V=V, ACT=ACT, memb=memb, memt=memt)
    json.dump({'cal': [str(d) for d in cal], 'syms': syms, 'types': types, 'names': names, 'company': company},
              open(W + 'meta.json', 'w'))
    json.dump(stats, open(common.HERE + 'prep_stats.json', 'w'), indent=1)
    print(json.dumps({k: v for k, v in stats.items() if k != 'jumps'}, indent=1), len(jumps), 'jumps')


if __name__ == '__main__':
    main()
