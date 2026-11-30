"""Build the stock price panel (no strategy returns are computed here).

Reads ../pead/ (membership, hand-reviewed ticker -> CIK map, SIC codes), ticker_review.csv (this study's name
review) and the scratch Yahoo files. Writes:
  scratch panel/stocks.npz   dates, adj (total-return close), price (actual share price), member, ind, names...
  repo adjust_flags.csv      days with a broken spin-off adjustment (return set to 0), PLAN.md section 3
  repo big_moves.csv         single-day moves above +-50% in a member (looked at by price only)
  repo stock_prep_stats.json coverage and data-rule counts
"""
import csv
import gzip
import json
import os
import re
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import HERE, PEAD, raw_dir  # noqa: E402

sys.path.insert(0, PEAD)
import mapping as pead_mapping  # noqa: E402

START, END = '1999-01-04', '2026-11-27'
FFILL = 5


def ff12_map():
    rng, cur = [], None
    for line in open(raw_dir('french') + 'Siccodes12.txt'):
        m = re.match(r'\s*(\d+)\s+(\w+)', line)
        if m and not re.match(r'\s*\d{4}-\d{4}', line):
            cur = m.group(2)
            continue
        m = re.match(r'\s*(\d{4})-(\d{4})', line)
        if m and cur:
            rng.append((int(m.group(1)), int(m.group(2)), cur))

    def f(sic):
        try:
            s = int(sic)
        except (TypeError, ValueError):
            return 'Other'
        for a, b, name in rng:
            if a <= s <= b:
                return name
        return 'Other'
    return f


def load_yahoo(sym):
    p = raw_dir('yahoo') + sym + '.json.gz'
    if not os.path.exists(p):
        return None
    try:
        r = json.load(gzip.open(p))['chart']['result'][0]
    except Exception:
        return None
    ts = r.get('timestamp')
    if not ts or 'adjclose' not in r['indicators']:
        return None
    q = r['indicators']['quote'][0]
    idx = pd.to_datetime(ts, unit='s', utc=True).tz_convert('America/New_York').normalize().tz_localize(None)
    df = pd.DataFrame({'close': q.get('close'), 'adj': r['indicators']['adjclose'][0]['adjclose']}, index=idx,
                      dtype=float)
    df = df[~df.index.duplicated(keep='last')]
    ev = r.get('events', {})
    div = pd.Series(0.0, index=df.index)
    for v in ev.get('dividends', {}).values():
        d = pd.Timestamp(v['date'], unit='s', tz='UTC').tz_convert('America/New_York').normalize().tz_localize(None)
        if d in div.index:
            div[d] += v['amount']
    # Actual share price = split-adjusted close x the splits that came after.
    fac = pd.Series(1.0, index=df.index)
    for v in ev.get('splits', {}).values():
        d = pd.Timestamp(v['date'], unit='s', tz='UTC').tz_convert('America/New_York').normalize().tz_localize(None)
        if v.get('denominator'):
            fac[df.index < d] *= v['numerator'] / v['denominator']
    df['price'] = df['close'] * fac
    df['div'] = div
    return df, r['meta'].get('instrumentType', '')


def adjust_flags(sym, df):
    """PLAN.md section 3: days where the adjusted return differs from close + dividend by more than 3 points."""
    x = df.dropna(subset=['close', 'adj'])
    ra = x['adj'].pct_change()
    rc = (x['close'] + x['div']) / x['close'].shift(1) - 1
    bad = (ra - rc).abs() > 0.03
    return [(d, ra[d], rc[d]) for d in x.index[bad]]


def main():
    stats = {}
    spy, _ = load_yahoo('SPY')
    cal = spy.index[(spy.index >= START) & (spy.index <= END) & spy['adj'].notna().values]
    T = len(cal)
    stats['calendar'] = [str(cal[0].date()), str(cal[-1].date()), T]

    snaps = [(pd.Timestamp(d), set(t.split(','))) for d, t in csv.reader(gzip.open(PEAD + 'members.csv.gz', 'rt'))
             if d != 'date']
    pos = pd.DatetimeIndex([d for d, _ in snaps]).searchsorted(cal, side='right') - 1
    tick_member = {}
    for k, (_, s) in enumerate(snaps):
        rows = np.where(pos == k)[0]
        if len(rows):
            for t in s:
                tick_member.setdefault(t, []).append(rows)
    tick_member = {t: np.concatenate(v) for t, v in tick_member.items()}
    uni = {r['ticker']: r for r in csv.DictReader(open(PEAD + 'universe_tickers.csv'))}
    comps = {r['cik']: r for r in csv.DictReader(open(PEAD + 'companies.csv'))}

    by_co = {}
    for r in pead_mapping.usable():
        by_co.setdefault(r['cik'], []).append(r['ticker'])
    review = list(csv.DictReader(open(HERE + 'ticker_review.csv')))
    for r in review:
        if r['decision'] == 'keep':
            by_co.setdefault('T:' + r['ticker'], []).append(r['ticker'])
    stats['companies_pead_map'] = sum(not c.startswith('T:') for c in by_co)
    stats['companies_name_review_kept'] = sum(c.startswith('T:') for c in by_co)
    stats['name_review_dropped'] = sum(r['decision'] != 'keep' for r in review)

    ff = ff12_map()
    names, cos, inds, adjs, prices, reals, members = [], [], [], [], [], [], []
    flags, big, stitch, no_price = [], [], [], []
    for co, ticks in sorted(by_co.items()):
        mem = np.zeros(T, bool)
        for t in ticks:
            if t in tick_member:
                mem[tick_member[t]] = True
            u = uni.get(t, {})
            if u.get('is_current') == '1' and u.get('wiki_added'):
                mem[cal >= pd.Timestamp(u['wiki_added'])] = True
        if not mem.any():
            continue
        best = None
        for t in sorted(ticks, key=lambda t: (-len(tick_member.get(t, [])), t)):
            y = load_yahoo(t.replace('.', '-'))
            if y is not None and y[1] in ('EQUITY', ''):
                best = (t, y[0])
                break
        if best is None:
            no_price.append(co)
            continue
        t, df = best
        for d, ra, rc in adjust_flags(t, df):
            flags.append([t, str(d.date()), round(ra, 4), round(rc, 4)])
            a = df['adj']
            k = a.index.get_loc(d)
            prev = a.iloc[:k].last_valid_index()
            if prev is not None:
                df.loc[df.index < d, 'adj'] *= a.loc[d] / a.loc[prev]
        df = df.reindex(cal)
        a = df['adj'].values
        ratio = a / pd.Series(a).ffill().shift(1).values
        bad = np.where((ratio > 10) | (ratio < 0.1))[0]
        if len(bad):
            stitch.append([t, str(cal[bad[-1]].date())])
            df.iloc[:bad[-1]] = np.nan
        real = df['adj'].notna().values
        r = df['adj'].pct_change(fill_method=None).values
        for k in np.where((np.abs(r) > 0.5) & mem)[0]:
            big.append([t, str(cal[k].date()), round(float(r[k]), 4)])
        adj = df['adj'].ffill(limit=FFILL).to_numpy(copy=True)
        if real.any():
            first, last = np.where(real)[0][[0, -1]]
            adj[:first] = np.nan
            adj[last + 1:] = np.nan
        names.append(t)
        cos.append(co)
        inds.append(ff(comps.get(co, {}).get('sic')) if not co.startswith('T:') else '')
        adjs.append(adj)
        prices.append(df['price'].ffill(limit=FFILL).values)
        reals.append(real)
        members.append(mem)
    N = len(names)
    adj = np.column_stack(adjs)
    member = np.column_stack(members)
    real = np.column_stack(reals)
    stats['companies_with_prices'] = N
    stats['companies_without_prices'] = len(no_price)
    stats['adjust_flags'] = len(flags)
    stats['stitch_cuts'] = stitch
    stats['big_moves_in_members'] = len(big)

    # Coverage: member tickers on each day whose company has a real price that day (share classes counted apart).
    tick_co = {t: j for j, co in enumerate(cos) for t in by_co[co]}
    years = cal.year.values
    cov = {}
    for k, (_, s) in enumerate(snaps):
        rows = np.where(pos == k)[0]
        if not len(rows):
            continue
        for row in rows[::5]:  # every 5th day is plenty for a yearly share
            have = sum(1 for t in s if t in tick_co and real[row, tick_co[t]])
            y = int(years[row])
            c = cov.setdefault(y, [0, 0])
            c[0] += have
            c[1] += len(s)
    stats['member_tickers_with_prices_share_by_year'] = {y: round(a / b, 3) for y, (a, b) in sorted(cov.items())}

    irx = load_yahoo('^IRX')[0]['close'].reindex(cal).ffill().values
    np.savez_compressed(raw_dir('panel') + 'stocks.npz', dates=cal.values.astype('datetime64[D]'),
                        names=np.array(names), cos=np.array(cos), ind=np.array(inds), adj=adj,
                        price=np.column_stack(prices), real=real, member=member,
                        spy=spy['adj'].reindex(cal).values, irx=irx)
    with open(HERE + 'adjust_flags.csv', 'w', newline='') as f:
        w = csv.writer(f)
        w.writerow(['symbol', 'date', 'r_adjusted', 'r_close_plus_dividend'])
        w.writerows(flags)
    with open(HERE + 'big_moves.csv', 'w', newline='') as f:
        w = csv.writer(f)
        w.writerow(['symbol', 'date', 'return'])
        w.writerows(big)
    json.dump(stats, open(HERE + 'stock_prep_stats.json', 'w'), indent=1)
    print(json.dumps({k: v for k, v in stats.items() if k != 'member_tickers_with_prices_share_by_year'}))


if __name__ == '__main__':
    main()
