"""Build the price panel and run the data checks (PLAN.md section 2). No portfolio or signal return is computed here.

Reads the PEAD study's committed lists (membership, ticker -> CIK, overrides) and the scratch Nasdaq chart and
Treasury files. Writes:
  scratch panel/panel.npz   dates, ticks, ciks, px (split-adjusted close, filled <= 5 days, cleaned), real (a real
                            close that day), member, med63 (median dollar volume of the 63 days before), spy, tbill
  repo checks.json          coverage, moves beyond +-50%, volume split check, ties at the 52-week high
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

S, HERE, PEAD = common.S, common.HERE, common.PEAD
START, END = '2003-01-02', '2026-11-30'
FFILL = 5
# The earnings-premium study's fixes to Nasdaq's closes (its Amendment 5), reused (PLAN.md section 2): unadjusted
# spin-offs or distributions get a return of 0 that day; a bad print is replaced by the close before.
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
    """The US Treasury's daily 13-week bill rate (bank discount, percent)."""
    parts = []
    for y in range(2004, 2027):
        t = pd.read_csv(S + f'treasury/{y}.csv')
        col = [c for c in t.columns if c.strip().upper().startswith('13 WEEKS BANK DISCOUNT')][0]
        parts.append(pd.Series(pd.to_numeric(t[col], errors='coerce').values, index=pd.to_datetime(t['Date'])))
    s = pd.concat(parts).sort_index()
    return s[~s.index.duplicated(keep='last')].dropna()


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

    ciks, ticks, pxs, reals, mems, meds, no_price, cuts, fixes = [], [], [], [], [], [], [], [], []
    for cik, tl in sorted(by_cik.items()):
        mem = np.zeros(T, bool)
        for t in tl:
            if t in tick_rows:
                mem[tick_rows[t]] = True
            u = uni.get(t, {})
            if u.get('is_current') == '1' and u.get('wiki_added'):
                mem[cal >= pd.Timestamp(u['wiki_added'])] = True
        best = None
        for t in sorted(tl, key=lambda t: (-len(tick_rows.get(t, [])), t)):
            nz = load_nasdaq(t)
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
        dv = (c * df['volume'].reindex(cal)).values
        med = pd.Series(dv).rolling(63, min_periods=40).median().shift(1).values
        ciks.append(cik)
        ticks.append(t)
        pxs.append(px)
        reals.append(real)
        mems.append(mem)
        meds.append(med)
    N = len(ciks)
    px = np.array(pxs).T
    real = np.array(reals).T
    member = np.array(mems).T
    med63 = np.array(meds).T.astype(np.float32)
    checks['companies'] = {'usable_ciks': len(by_cik), 'priced': N, 'no_nasdaq_history': len(no_price)}
    checks['no_price'] = no_price
    checks['ten_x_cuts'] = cuts
    checks['fixes'] = fixes

    # Coverage: priced member companies / all member companies (a CIK if the ticker is matched, else the ticker).
    cov = []
    priced_mem = (member & ~np.isnan(px)).sum(1)
    tot = np.zeros(T)
    for k, (d, s) in enumerate(snaps):
        rows = np.where(pos == k)[0]
        if len(rows):
            tot[rows] = len({tick2cik.get(t, t) for t in s})
    yrs = cal.year
    for y in range(2004, 2027):
        m = (yrs == y) & (tot > 0)
        cov.append([y, round(float(priced_mem[m].mean()), 1), round(float(tot[m].mean()), 1),
                    round(float(priced_mem[m].sum() / tot[m].sum()), 3)])
    checks['coverage_by_year'] = {'cols': ['year', 'priced members a day', 'members a day', 'share'], 'rows': cov}
    for a, b in [(2005, 2016), (2017, 2026)]:
        m = (yrs >= a) & (yrs <= b) & (tot > 0)
        checks[f'coverage_{a}_{b}'] = round(float(priced_mem[m].sum() / tot[m].sum()), 3)

    # Member-day moves beyond +-50% (price only, for the planned look).
    r = px[1:] / px[:-1] - 1
    big = np.argwhere((np.abs(r) > 0.5) & member[1:] & real[1:])
    checks['moves_beyond_50pct'] = sorted([[ticks[j], str(cal[i + 1].date()), round(float(r[i, j]), 3)]
                                           for i, j in big], key=lambda x: x[1])

    # Are volumes split-adjusted? Median dollar volume 20 days before and after a few known splits.
    vs = []
    for t, d in [('AAPL', '2014-06-09'), ('AAPL', '2020-08-31'), ('NVDA', '2024-06-10'), ('TSLA', '2020-08-31'),
                 ('GOOGL', '2022-07-18'), ('AMZN', '2022-06-06')]:
        if t not in ticks:
            continue
        nz = load_nasdaq(t)
        k = nz.index.searchsorted(pd.Timestamp(d))
        dv = nz['close'] * nz['volume']
        vs.append([t, d, round(float(dv.iloc[k - 20:k].median() / 1e6)), round(float(dv.iloc[k:k + 20].median() / 1e6)),
                   round(float(nz['volume'].iloc[k - 20:k].median() / 1e6), 1),
                   round(float(nz['volume'].iloc[k:k + 20].median() / 1e6), 1)])
    checks['split_volume_check'] = {'cols': ['ticker', 'split day', '$M a day before', '$M a day after',
                                             'shares M before', 'shares M after'], 'rows': vs}

    # T-bills
    tb = treasury_13w()
    tbill = tb.reindex(cal.union(tb.index)).ffill().reindex(cal).bfill().values
    spy_px = spy['close'].reindex(cal).ffill().values

    os.makedirs(S + 'panel', exist_ok=True)
    np.savez_compressed(S + 'panel/panel.npz', dates=cal.values.astype('datetime64[D]'), ticks=np.array(ticks),
                        ciks=np.array(ciks), px=px, real=real, member=member, med63=med63, spy=spy_px, tbill=tbill)
    json.dump(checks, open(HERE + 'checks.json', 'w'), indent=1)
    print(json.dumps({k: v for k, v in checks.items() if k not in ('moves_beyond_50pct', 'no_price')}, indent=0)[:3000])
    print('moves beyond 50%:', len(checks['moves_beyond_50pct']))


if __name__ == '__main__':
    main()
