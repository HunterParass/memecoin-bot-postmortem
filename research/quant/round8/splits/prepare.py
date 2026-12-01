"""Build the price panel (no strategy return is computed here; the PEAD study's prepare step, adapted).

Reads the PEAD study's universe_tickers.csv, ticker_cik.csv (+ overrides), members.csv.gz, companies.csv, this
folder's acceptance.csv.gz (SIC codes for companies the PEAD file lacks), adjust_flags.csv and the scratch Yahoo
files. Writes scratch panel/panel.npz (dates, ciks, ticks, adj, close, unsplit factor, med63, vdays, member, ind,
spy, irx, first/last close) and repo prep_stats.json (coverage, survivorship gap, data-rule hits).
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
import common  # noqa: E402

S = common.S
HERE = common.HERE
PEAD = common.PEAD
START, END = '2003-01-02', '2026-11-27'
FFILL = 5
FLAGS = {}
if os.path.exists(HERE + 'adjust_flags.csv'):
    for _r in csv.DictReader(open(HERE + 'adjust_flags.csv')):
        FLAGS.setdefault(_r['symbol'], []).append(_r['date'])


def ff12_map():
    rng = []
    cur = None
    for line in open(S + 'french/Siccodes12.txt'):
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
    p = S + f'yahoo/{sym}.json.gz'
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
    adj = r['indicators'].get('adjclose', [{}])[0].get('adjclose')
    idx = pd.to_datetime(ts, unit='s', utc=True).tz_convert('America/New_York').normalize().tz_localize(None)
    df = pd.DataFrame({'close': q.get('close'), 'volume': q.get('volume'), 'adj': adj}, index=idx, dtype=float)
    df = df[~df.index.duplicated(keep='last')]
    # The PEAD study's Amendment 2 rule: on a flagged day (broken spin-off adjustment) the day's return is set to 0.
    for d in FLAGS.get(sym, ()):
        a = df['adj'].dropna()
        k = a.index.searchsorted(pd.Timestamp(d))
        if 0 < k < len(a) and a.index[k] == pd.Timestamp(d):
            df.loc[df.index < a.index[k], 'adj'] *= a.iloc[k] / a.iloc[k - 1]
    splits = []
    for v in (r.get('events') or {}).get('splits', {}).values():
        d = pd.Timestamp(v['date'], unit='s', tz='UTC').tz_convert('America/New_York').normalize().tz_localize(None)
        if v['denominator'] > 0:
            splits.append((d, v['numerator'] / v['denominator']))
    return df, r['meta'].get('instrumentType', ''), splits


def main():
    stats = {}
    spy, _, _ = load_yahoo('SPY')
    cal = spy.index[(spy.index >= START) & (spy.index <= END)]
    cal = cal[spy.loc[cal, 'adj'].notna().values]
    T = len(cal)
    stats['calendar'] = [str(cal[0].date()), str(cal[-1].date()), T]

    uni = {r['ticker']: r for r in csv.DictReader(open(PEAD + 'universe_tickers.csv'))}
    comps = {r['cik']: r for r in csv.DictReader(open(PEAD + 'companies.csv'))}
    sic_extra = {}
    if os.path.exists(HERE + 'acceptance.csv.gz'):
        for r in csv.DictReader(gzip.open(HERE + 'acceptance.csv.gz', 'rt')):
            if r['sic']:
                sic_extra[r['cik']] = r['sic']
    snaps = [(pd.Timestamp(d), set(t.split(','))) for d, t in csv.reader(gzip.open(PEAD + 'members.csv.gz', 'rt'))
             if d != 'date']
    snap_dates = pd.DatetimeIndex([d for d, _ in snaps])
    pos = snap_dates.searchsorted(cal, side='right') - 1
    tick_member = {}
    for k, (d, s) in enumerate(snaps):
        rows = np.where(pos == k)[0]
        for t in s:
            tick_member.setdefault(t, []).append(rows)
    tick_member = {t: np.concatenate(v) for t, v in tick_member.items()}

    by_cik = {}
    for r in common.usable_tickers():
        by_cik.setdefault(r['cik'], []).append(r['ticker'])

    ff = ff12_map()
    ciks, series, tick_used, members, n_days_member, split_lists = [], [], [], [], [], []
    no_price, stitch_cuts = [], []
    for cik, ticks in sorted(by_cik.items()):
        mem = np.zeros(T, bool)
        for t in ticks:
            if t in tick_member:
                mem[tick_member[t]] = True
            u = uni.get(t, {})
            if u.get('is_current') == '1' and u.get('wiki_added'):
                mem[cal >= pd.Timestamp(u['wiki_added'])] = True
        best = None
        for t in sorted(ticks, key=lambda t: (-len(tick_member.get(t, [])), t)):
            y = load_yahoo(t.replace('.', '-'))
            if y is not None and y[1] in ('EQUITY', ''):
                best = (t, y[0], y[2])
                break
        if best is None:
            no_price.append((cik, ticks, int(mem.sum())))
            continue
        t, df, spl = best
        df = df.reindex(cal)
        a = df['adj'].values
        prev = pd.Series(a).ffill().shift(1).values
        ratio = a / prev
        bad = np.where((ratio > 10) | (ratio < 0.1))[0]
        if len(bad):
            cut = bad[-1]
            stitch_cuts.append((t, str(cal[cut].date())))
            df.iloc[:cut] = np.nan
        ciks.append(cik)
        tick_used.append(t)
        series.append(df)
        members.append(mem)
        n_days_member.append(int(mem.sum()))
        split_lists.append(spl)
    N = len(ciks)
    stats['companies_with_prices'] = N
    stats['companies_without_prices'] = len(no_price)
    stats['member_days_without_prices_share'] = round(sum(x[2] for x in no_price) /
                                                      (sum(x[2] for x in no_price) + sum(n_days_member)), 4)
    stats['no_price'] = [(c, '/'.join(t), n) for c, t, n in no_price]
    stats['stitch_cuts'] = stitch_cuts

    raw_adj = np.column_stack([s['adj'].values for s in series])
    close = np.column_stack([s['close'].values for s in series])
    vol = np.column_stack([s['volume'].values for s in series])
    has_raw = ~np.isnan(raw_adj)
    adj = pd.DataFrame(raw_adj).ffill(limit=FFILL).to_numpy(copy=True)
    last_raw = np.array([np.where(has_raw[:, j])[0].max() if has_raw[:, j].any() else -1 for j in range(N)])
    first_raw = np.array([np.where(has_raw[:, j])[0].min() if has_raw[:, j].any() else T for j in range(N)])
    for j in range(N):
        adj[last_raw[j] + 1:, j] = np.nan
    dvol = close * vol
    dvol[~has_raw] = np.nan
    med63 = pd.DataFrame(dvol).rolling(63, min_periods=40).median().shift(1).values  # the 63 days before day t
    vdays = pd.DataFrame((vol > 0) & has_raw).astype(float).rolling(63, min_periods=1).sum().shift(1).values
    member = np.column_stack(members)
    ind = np.array([ff(comps.get(c, {}).get('sic') or sic_extra.get(c)) for c in ciks])
    # Unsplit factor: Yahoo's close is adjusted for every later split; the close as printed that day = close x
    # the product of the ratios of splits with an ex-date after that day.
    unsplit = np.ones((T, N), np.float32)
    for j, spl in enumerate(split_lists):
        for d, r in spl:
            k = cal.searchsorted(d)  # first calendar day on/after the ex-date
            unsplit[:k, j] *= r
    spy_adj = spy['adj'].reindex(cal).values
    irx = load_yahoo('^IRX')[0]['close'].reindex(cal).ffill().values

    os.makedirs(S + 'panel', exist_ok=True)
    np.savez_compressed(S + 'panel/panel.npz', dates=cal.values.astype('datetime64[D]'), ciks=np.array(ciks),
                        ticks=np.array(tick_used), adj=adj.astype(np.float64), raw_has=has_raw, close=close,
                        unsplit=unsplit, med63=med63, vdays=vdays, member=member, ind=ind, spy=spy_adj, irx=irx,
                        last_raw=last_raw, first_raw=first_raw)
    stats['industries'] = pd.Series(ind).value_counts().to_dict()
    json.dump(stats, open(HERE + 'prep_stats.json', 'w'), indent=1, default=str)
    print(json.dumps({k: v for k, v in stats.items() if k not in ('stitch_cuts', 'no_price')}, indent=1, default=str))
    print('stitch cuts', len(stitch_cuts), 'no price', len(no_price))


if __name__ == '__main__':
    sys.exit(main())
