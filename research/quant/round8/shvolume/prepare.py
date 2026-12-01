"""Build the price and short-volume panel and run the data checks (PLAN.md section 2). No return of any portfolio or
signal is computed here.

Reads the PEAD study's committed lists, the scratch Nasdaq chart, Treasury and FINRA files. Writes:
  scratch panel/panel.npz   dates, ticks, ciks, px (split-adjusted close, filled <= 5 days, cleaned), real, member,
                            med63 (median dollar volume of the 63 days before), spy, tbill, sv and tv (FINRA short and
                            total volume of the company's ticker that day; NaN = no row)
  repo checks.json          coverage, FINRA coverage and levels, FINRA's share of volume, missing prices by fifth...
"""
import csv
import gzip
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402
import finra  # noqa: E402

S, HERE, PEAD = common.S, common.HERE, common.PEAD
START, END = '2009-01-02', '2026-11-30'
FINRA_START, SEAM = pd.Timestamp('2009-08-03'), pd.Timestamp('2018-08-01')
FFILL = 5
# The earnings-premium study's fixes to Nasdaq's closes (its Amendment 5), reused by the anomalies study.
ZERO_DAYS = {'JCI': ['2007-06-29'], 'WY': ['2010-07-20'], 'EXPE': ['2011-12-21'], 'ABT': ['2013-01-02'],
             'HON': ['2026-06-29']}
BAD_PRINTS = {'GIS': ['2010-06-08']}


def load_nasdaq(sym):
    """Nasdaq chart: split-adjusted close and volume (price only: no dividends)."""
    p = S + f'nasdaq_chart/{sym}.json.gz'
    if not os.path.exists(p):
        return None
    try:
        rows = json.load(gzip.open(p))['data']['chart']
    except Exception:
        return None
    if not rows:
        return None
    d, c, v = [], [], []
    for r in rows:
        z = r.get('z', {})
        try:
            c.append(float(str(z['close']).replace(',', '').replace('$', '')))
        except (KeyError, ValueError):
            continue
        try:
            v.append(float(str(z.get('volume', '')).replace(',', '')))
        except ValueError:
            v.append(np.nan)
        d.append(pd.Timestamp(z['dateTime']))
    df = pd.DataFrame({'close': c, 'volume': v}, index=pd.DatetimeIndex(d))
    df = df[~df.index.duplicated(keep='last')].sort_index()
    df.loc[df['close'] <= 0, 'close'] = np.nan
    return df.dropna(subset=['close'])


def clean(df, t, log):
    """Bad prints -> the close before; zero days -> earlier closes rescaled so that day's return is 0."""
    x = df['close'].to_numpy(copy=True)
    idx = df.index
    for d in BAD_PRINTS.get(t, []):
        k = idx.searchsorted(pd.Timestamp(d))
        if 0 < k < len(x) and idx[k] == pd.Timestamp(d):
            log.append(('bad_print', t, d, round(float(x[k] / x[k - 1] - 1), 3)))
            x[k] = x[k - 1]
    for d in ZERO_DAYS.get(t, []):
        k = idx.searchsorted(pd.Timestamp(d))
        if 0 < k < len(x) and idx[k] == pd.Timestamp(d):
            log.append(('zero', t, d, round(float(x[k] / x[k - 1] - 1), 3)))
            x[:k] *= x[k] / x[k - 1]
    df = df.copy()
    df['close'] = x
    return df


def treasury_13w():
    parts = []
    for y in range(2009, 2027):
        t = pd.read_csv(S + f'treasury/{y}.csv')
        col = [c for c in t.columns if c.strip().upper().startswith('13 WEEKS BANK DISCOUNT')][0]
        parts.append(pd.Series(pd.to_numeric(t[col], errors='coerce').values, index=pd.to_datetime(t['Date'])))
    s = pd.concat(parts).sort_index()
    return s[~s.index.duplicated(keep='last')].dropna()


def finra_day(day):
    """One day's {symbol: (short, total)}: the consolidated file from Aug 1, 2018, the facility sum before."""
    if day >= SEAM:
        return finra.consolidated(day)
    return finra.facility_sum(day, ('FNSQshvol', 'FNYXshvol', 'FNRAshvol'))


def main():
    checks = {}
    spy = load_nasdaq('SPY')
    cal = spy.index[(spy.index >= START) & (spy.index <= END)]
    T = len(cal)
    checks['calendar'] = [str(cal[0].date()), str(cal[-1].date()), T]

    uni = {r['ticker']: r for r in csv.DictReader(open(PEAD + 'universe_tickers.csv'))}
    snaps = [(pd.Timestamp(d), set(t.split(','))) for d, t in csv.reader(gzip.open(PEAD + 'members.csv.gz', 'rt'))
             if d != 'date']
    pos = pd.DatetimeIndex([d for d, _ in snaps]).searchsorted(cal, side='right') - 1
    tick_rows = {}
    for k, (d, s) in enumerate(snaps):
        rows = np.where(pos == k)[0]
        for t in s:
            tick_rows.setdefault(t, []).append(rows)
    tick_rows = {t: np.concatenate(v) for t, v in tick_rows.items()}

    usable = common.usable_tickers()
    tick2cik = {r['ticker']: r['cik'] for r in usable}
    by_cik = {}
    for r in usable:
        by_cik.setdefault(r['cik'], []).append(r['ticker'])

    ciks, ticks, pxs, reals, mems, meds, vols, fsyms = [], [], [], [], [], [], [], []
    no_price, cuts, fixes = [], [], []
    for cik, tl in sorted(by_cik.items()):
        mem = np.zeros(T, bool)
        for t in tl:
            if t in tick_rows:
                mem[tick_rows[t]] = True
            u = uni.get(t, {})
            if u.get('is_current') == '1' and u.get('wiki_added'):
                mem[cal >= pd.Timestamp(u['wiki_added'])] = True
        if not mem.any():
            continue
        best = None
        for t in sorted(tl, key=lambda t: (-len(tick_rows.get(t, [])), t)):
            nz = load_nasdaq(t.replace('/', '.'))
            if nz is not None and len(nz) > 20:
                best = (t, nz)
                break
        if best is None:
            no_price.append((cik, '/'.join(tl), int(mem.sum())))
            continue
        t, df = best
        df = clean(df, t, fixes)
        df = df[(df.index >= START) & (df.index <= END)]
        df = df[df.index.isin(cal)]
        c = df['close'].reindex(cal)
        a = c.values
        prev = pd.Series(a).ffill().shift(1).values
        ratio = a / prev
        bad = np.where((ratio > 10) | (ratio < 0.1))[0]
        if len(bad):  # data rule: a 10x one-day move ends the earlier part of the series
            cuts.append((t, str(cal[bad[-1]].date()), round(float(ratio[bad[-1]]), 3)))
            c.iloc[:bad[-1]] = np.nan
        real = c.notna().values
        px = c.ffill(limit=FFILL).values
        vol = df['volume'].reindex(cal).values
        dv = c.values * vol
        med = pd.Series(dv).rolling(63, min_periods=40).median().shift(1).values
        # FINRA symbol by day: the ticker in that day's member list (the priced one first); outside member days,
        # the ticker of the nearest member snapshot in time.
        sym = np.full(T, '', dtype=object)
        for u in sorted(tl, key=lambda x: x != t):  # the priced ticker wins where two classes are both members
            if u in tick_rows:
                rr = tick_rows[u]
                sym[rr[sym[rr] == '']] = u
        sym = pd.Series(sym).replace('', np.nan).ffill().bfill().fillna(t).values
        ciks.append(cik)
        ticks.append(t)
        pxs.append(px)
        reals.append(real)
        mems.append(mem)
        meds.append(med)
        vols.append(vol)
        fsyms.append(sym)
    N = len(ciks)
    px = np.array(pxs).T
    real = np.array(reals).T
    member = np.array(mems).T
    med63 = np.array(meds).T.astype(np.float32)
    nvol = np.array(vols).T
    checks['companies'] = {'usable_ciks_member_since_2009': N + len(no_price), 'priced': N,
                           'no_nasdaq_history': len(no_price)}
    checks['no_price'] = no_price
    checks['ten_x_cuts'] = cuts
    checks['fixes'] = fixes

    # FINRA volumes per company and day
    sv = np.full((T, N), np.nan, np.float32)
    tv = np.full((T, N), np.nan, np.float32)
    fsym = np.array(fsyms).T  # (T, N) object
    have_file = np.zeros(T, bool)
    priced_ticks = set()
    for j in range(N):
        priced_ticks.update(by_cik[ciks[j]])
    fifth_rows = []
    for i, day in enumerate(cal):
        if day < FINRA_START:
            continue
        d = finra_day(day)
        if d is None:
            continue
        have_file[i] = True
        for j in range(N):
            x = d.get(fsym[i, j])
            if x is not None:
                sv[i, j], tv[i, j] = x
        if i + 1 < T and cal[i + 1].month != day.month and pos[i] >= 0:
            # Missing prices by fifth (month-ends): members ranked by that day's FINRA ratio (any member ticker
            # listed), and the share of each fifth with no price in the panel. Volumes only, no return.
            x = sorted((d[u][0] / d[u][1], u in priced_ticks) for u in snaps[pos[i]][1] if u in d and d[u][1] > 0)
            if len(x) >= 100:
                q = np.array_split(np.array([0 if p else 1 for _, p in x]), 5)
                fifth_rows.append([day.year] + [float(a.mean()) for a in q])
        if i % 500 == 0:
            print('finra', day.date(), flush=True)

    # ---------------------------------------------------------------------------------------------- data checks
    yrs = cal.year
    priced_mem = member & ~np.isnan(px)
    tot = np.zeros(T)
    for k, (d, s) in enumerate(snaps):
        rows = np.where(pos == k)[0]
        if len(rows):
            tot[rows] = len({tick2cik.get(t, t) for t in s})
    cov, fcov, lev, share = [], [], [], []
    ratio = np.where(tv > 0, sv / np.where(tv > 0, tv, 1), np.nan)
    for y in range(2009, 2027):
        m = (yrs == y) & (tot > 0)
        cov.append([y, round(float(priced_mem[m].sum(1).mean()), 1), round(float(tot[m].mean()), 1),
                    round(float(priced_mem[m].sum() / tot[m].sum()), 3)])
        mf = (yrs == y) & have_file
        pm = priced_mem[mf]
        fcov.append([y, int(((yrs == y)).sum()), int(mf.sum()),
                     round(float((np.isfinite(tv[mf]) & (tv[mf] > 0) & pm).sum() / max(pm.sum(), 1)), 4)])
        rr = ratio[mf][pm & np.isfinite(ratio[mf])]
        lev.append([y, round(float(np.median(rr)), 4), round(float(np.mean(rr)), 4),
                    round(float(np.quantile(rr, 0.1)), 4), round(float(np.quantile(rr, 0.9)), 4)])
        f_over_n = tv[mf] / nvol[mf]
        f_over_n = f_over_n[pm & np.isfinite(f_over_n) & (nvol[mf] > 0)]
        share.append([y, round(float(np.median(f_over_n)), 3)])
    checks['coverage_by_year'] = {'cols': ['year', 'priced members a day', 'members a day', 'share'], 'rows': cov}
    checks['finra_coverage_by_year'] = {'cols': ['year', 'trading days', 'days with a FINRA file',
                                                 'priced member-days with a FINRA row'], 'rows': fcov}
    checks['finra_missing_days'] = [str(cal[i].date()) for i in range(T) if cal[i] >= FINRA_START and not have_file[i]]
    checks['ratio_by_year'] = {'cols': ['year', 'median daily ratio', 'mean', '10th pct', '90th pct'], 'rows': lev}
    checks['finra_share_of_volume'] = {'cols': ['year', 'median FINRA total / Nasdaq volume'], 'rows': share}
    # the seam: mean member ratio in the 20 days before and after Aug 1, 2018
    k = cal.searchsorted(SEAM)
    pre, post = ratio[k - 20:k][priced_mem[k - 20:k]], ratio[k:k + 20][priced_mem[k:k + 20]]
    checks['seam_ratio_20d_before_after'] = [round(float(np.nanmean(pre)), 4), round(float(np.nanmean(post)), 4)]
    # symbols FINRA did not list on member-days with a price (a ticker-format check)
    miss = {}
    for j in range(N):
        m = priced_mem[:, j] & have_file & ~np.isfinite(tv[:, j])
        if m.sum() > 20:
            miss[ticks[j]] = int(m.sum())
    checks['priced_members_missing_in_finra_over_20_days'] = dict(sorted(miss.items(), key=lambda x: -x[1])[:40])

    fr = np.array(fifth_rows, float)
    out = []
    for a, b in [(2009, 2014), (2015, 2020), (2021, 2026)]:
        m = (fr[:, 0] >= a) & (fr[:, 0] <= b)
        out.append([f'{a}-{b}'] + [round(float(v), 4) for v in fr[m, 1:].mean(0)])
    checks['missing_price_share_by_ratio_fifth'] = {
        'cols': ['years', 'fifth 1 (lowest ratio)', '2', '3', '4', 'fifth 5 (highest)'], 'rows': out,
        'note': 'month-end daily ratio of member tickers listed by FINRA; share of each fifth with no Nasdaq price'}

    # Member-day moves beyond +-50% (price only, for the planned look).
    r = px[1:] / px[:-1] - 1
    big = np.argwhere((np.abs(r) > 0.5) & member[1:] & real[1:])
    checks['moves_beyond_50pct'] = sorted([[ticks[j], str(cal[i + 1].date()), round(float(r[i, j]), 3)]
                                           for i, j in big], key=lambda x: x[1])

    tb = treasury_13w()
    tbill = tb.reindex(cal.union(tb.index)).ffill().reindex(cal).bfill().values
    spy_px = spy['close'].reindex(cal).ffill().values

    os.makedirs(S + 'panel', exist_ok=True)
    np.savez_compressed(S + 'panel/panel.npz', dates=cal.values.astype('datetime64[D]'), ticks=np.array(ticks),
                        ciks=np.array(ciks), px=px, real=real, member=member, med63=med63, spy=spy_px, tbill=tbill,
                        sv=sv, tv=tv)
    json.dump(checks, open(HERE + 'checks.json', 'w'), indent=1)
    short = {k: v for k, v in checks.items() if k not in ('moves_beyond_50pct', 'no_price', 'finra_missing_days')}
    print(json.dumps(short, indent=0)[:6000])
    print('moves beyond 50%:', len(checks['moves_beyond_50pct']), ' FINRA days missing:',
          len(checks['finra_missing_days']))


if __name__ == '__main__':
    main()
