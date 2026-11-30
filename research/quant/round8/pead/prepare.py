"""Step 5: build the price panels and the announcement table (no strategy returns are computed here).

Reads the repo's universe_tickers.csv, ticker_cik.csv, members.csv.gz, companies.csv, filings_8k.csv.gz and the
scratch Yahoo files. Writes:
  scratch panel/panel.npz  dates, ciks, adj (total-return close), close, dvol (close x volume), member, ff12 ...
  repo announcements.csv.gz  one row per announcement (day 0s, EAR, eligibility, size, industry)
  repo prep_stats.json  counts (coverage, survivorship gaps, data-rule hits)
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
import mapping  # noqa: E402

S = '/tmp/claude-0/-home-user-ClaudeBot/f62d2d9a-0cec-5214-adbc-86d9abf319f5/scratchpad/r8pead/'
HERE = os.path.dirname(os.path.abspath(__file__)) + '/'
START, END = '2003-01-02', '2026-11-27'  # END = the last complete trading day before this work
FFILL = 5
FLAGS = {}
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
    # Amendment 2: on a day where Yahoo's adjusted return disagrees with its close plus dividend by more than 3
    # points (a broken spin-off adjustment; listed in adjust_flags.csv), that day's return is set to 0.
    for d in FLAGS.get(sym, ()):
        a = df['adj'].dropna()
        k = a.index.searchsorted(pd.Timestamp(d))
        if 0 < k < len(a) and a.index[k] == pd.Timestamp(d):
            df.loc[df.index < a.index[k], 'adj'] *= a.iloc[k] / a.iloc[k - 1]
    return df, r['meta'].get('instrumentType', '')


def main():
    stats = {}
    spy, _ = load_yahoo('SPY')
    cal = spy.index[(spy.index >= START) & (spy.index <= END)]
    cal = cal[spy.loc[cal, 'adj'].notna().values]
    T = len(cal)
    stats['calendar'] = [str(cal[0].date()), str(cal[-1].date()), T]

    tc = list(csv.DictReader(open(HERE + 'ticker_cik.csv')))
    uni = {r['ticker']: r for r in csv.DictReader(open(HERE + 'universe_tickers.csv'))}
    comps = {r['cik']: r for r in csv.DictReader(open(HERE + 'companies.csv'))}
    snaps = [(pd.Timestamp(d), set(t.split(','))) for d, t in csv.reader(gzip.open(HERE + 'members.csv.gz', 'rt'))
             if d != 'date']

    # Member days per ticker on the calendar.
    snap_dates = pd.DatetimeIndex([d for d, _ in snaps])
    pos = snap_dates.searchsorted(cal, side='right') - 1
    tick_member = {}
    for k, (d, s) in enumerate(snaps):
        rows = np.where(pos == k)[0]
        for t in s:
            tick_member.setdefault(t, []).append(rows)
    tick_member = {t: np.concatenate(v) for t, v in tick_member.items()}

    by_cik = {}
    counts = {'reused_ticker': 0, 'no_sec_match': 0}
    for r in tc:
        if r['name_check'] in counts:
            counts[r['name_check']] += 1
    used = mapping.usable()
    counts['used_after_hand_review'] = len(used)
    for r in used:
        by_cik.setdefault(r['cik'], []).append(r['ticker'])
    stats['ticker_map'] = counts

    ff = ff12_map()
    ciks, series, tick_used, members, n_days_member = [], [], [], [], []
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
        for t in sorted(ticks, key=lambda t: (-int(np.isin(np.arange(T), tick_member.get(t, [])).sum()), t)):
            y = load_yahoo(t.replace('.', '-'))
            if y is not None and y[1] in ('EQUITY', ''):
                best = (t, y[0])
                break
        if best is None:
            no_price.append((cik, ticks, int(mem.sum())))
            continue
        t, df = best
        df = df.reindex(cal)
        # Data rule: a one-day move beyond 10x up or down ends the earlier part of the series.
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
    N = len(ciks)
    stats['companies_with_prices'] = N
    stats['companies_without_prices'] = len(no_price)
    stats['member_days_without_prices_share'] = round(sum(x[2] for x in no_price) /
                                                      (sum(x[2] for x in no_price) + sum(n_days_member)), 4)
    stats['stitch_cuts'] = stitch_cuts

    raw_adj = np.column_stack([s['adj'].values for s in series])
    close = np.column_stack([s['close'].values for s in series])
    vol = np.column_stack([s['volume'].values for s in series])
    has_raw = ~np.isnan(raw_adj)
    adj = pd.DataFrame(raw_adj).ffill(limit=FFILL).to_numpy(copy=True)
    # Do not carry a price past the series' last real close.
    last_raw = np.array([np.where(has_raw[:, j])[0].max() if has_raw[:, j].any() else -1 for j in range(N)])
    first_raw = np.array([np.where(has_raw[:, j])[0].min() if has_raw[:, j].any() else T for j in range(N)])
    for j in range(N):
        adj[last_raw[j] + 1:, j] = np.nan
    dvol = close * vol
    dvol[~has_raw] = np.nan
    med63 = pd.DataFrame(dvol).rolling(63, min_periods=40).median().shift(1).values  # 63 days before day t
    vdays = pd.DataFrame((vol > 0) & has_raw).astype(float).rolling(63, min_periods=1).sum().shift(1).values
    member = np.column_stack(members)
    ind = np.array([ff(comps.get(c, {}).get('sic')) for c in ciks])
    spy_adj = spy['adj'].reindex(cal).values
    irx = load_yahoo('^IRX')[0]['close'].reindex(cal).ffill().values

    os.makedirs(S + 'panel', exist_ok=True)
    np.savez_compressed(S + 'panel/panel.npz', dates=cal.values.astype('datetime64[D]'), ciks=np.array(ciks),
                        ticks=np.array(tick_used), adj=adj.astype(np.float64), raw_has=has_raw, close=close,
                        med63=med63, vdays=vdays, member=member, ind=ind, spy=spy_adj, irx=irx,
                        last_raw=last_raw, first_raw=first_raw)

    # Announcements.
    col = {c: j for j, c in enumerate(ciks)}
    fl = pd.read_csv(HERE + 'filings_8k.csv.gz', dtype=str)
    stats['filings_8k_item_202_or_12'] = len(fl)
    fl = fl[fl['cik'].isin(col)]
    acc = pd.to_datetime(fl['accepted_utc'], utc=True).dt.tz_convert('America/New_York')
    fl = fl.assign(acc_ny=acc.dt.tz_localize(None))
    fl = fl[(fl['acc_ny'] >= '2003-12-15') & (fl['acc_ny'] <= END + ' 23:59')]
    ny_date = fl['acc_ny'].dt.normalize()
    mins = fl['acc_ny'].dt.hour * 60 + fl['acc_ny'].dt.minute
    after = (mins >= 16 * 60).values
    # day 0: first calendar trading day >= date (strictly after the date if filed at/after 4 pm).
    i0 = cal.searchsorted(ny_date.values, side='left')
    on_day = (i0 < T) & (cal[np.minimum(i0, T - 1)] == ny_date.values)
    d0 = np.where(on_day & after, i0 + 1, i0)
    timing = np.where(~on_day, 'non_trading_day', np.where(after, 'after_close',
                      np.where(mins.values < 9 * 60 + 30, 'before_open', 'during_market')))
    fl = fl.assign(d0=d0, timing=timing, j=fl['cik'].map(col))
    fl = fl[fl['d0'] < T].sort_values(['j', 'd0'])
    stats['filing_timing'] = fl['timing'].value_counts().to_dict()

    ann = []
    for j, g in fl.groupby('j'):
        ds = g['d0'].values
        tm = g['timing'].values
        start = 0
        for k in range(1, len(ds) + 1):
            if k == len(ds) or ds[k] - ds[k - 1] > 5:
                ann.append((j, ds[start], ds[k - 1], k - start, tm[start]))
                start = k
    ann = pd.DataFrame(ann, columns=['j', 'F', 'L', 'n_filings', 'timing'])
    F, L, J = ann['F'].values, ann['L'].values, ann['j'].values
    ok = (F - 2 >= 0) & (L + 2 < T)
    Fm2 = np.clip(F - 2, 0, T - 1)
    Lp1 = np.clip(L + 1, 0, T - 1)
    Lp2 = np.clip(L + 2, 0, T - 1)
    stock_ear = adj[Lp1, J] / adj[Fm2, J] - 1
    spy_ear = spy_adj[Lp1] / spy_adj[Fm2] - 1
    ear = stock_ear - spy_ear
    is_member = member[np.clip(L, 0, T - 1), J]
    has_px = ok & ~np.isnan(adj[Fm2, J]) & ~np.isnan(adj[Lp2, J]) & ~np.isnan(ear)
    enough_vol = vdays[Lp2, J] >= 40
    size = med63[Lp2, J]
    eligible = is_member & has_px & enough_vol & ~np.isnan(size)
    ann = ann.assign(cik=[ciks[j] for j in J], ticker=[tick_used[j] for j in J],
                     F_date=cal[np.clip(F, 0, T - 1)].strftime('%Y-%m-%d'),
                     L_date=cal[np.clip(L, 0, T - 1)].strftime('%Y-%m-%d'),
                     ear=np.round(ear, 6), member=is_member.astype(int), has_prices=has_px.astype(int),
                     eligible=eligible.astype(int), size=np.round(size, 0), ind=ind[J])
    # Member announcements by companies without prices (survivorship gap), from the filings of unpriced CIKs.
    stats['announcements_priced_companies'] = int(len(ann))
    stats['eligible_announcements'] = int(eligible.sum())
    stats['member_announcements_no_price_on_days'] = int((is_member & ~has_px).sum())
    yrs = pd.Series(cal[np.clip(L, 0, T - 1)].year)
    per_cy = ann[eligible].groupby([ann['cik'][eligible], yrs[eligible].values]).size()
    stats['company_years_with_more_than_6'] = int((per_cy > 6).sum())
    stats['company_years'] = int(len(per_cy))
    ann.drop(columns=['j']).to_csv(HERE + 'announcements.csv.gz', index=False, compression='gzip')
    np.save(S + 'panel/ann_j.npy', J)
    json.dump(stats, open(HERE + 'prep_stats.json', 'w'), indent=1, default=str)
    print(json.dumps({k: v for k, v in stats.items() if k != 'stitch_cuts'}, indent=1, default=str))
    print('stitch cuts', len(stitch_cuts))


if __name__ == '__main__':
    sys.exit(main())
