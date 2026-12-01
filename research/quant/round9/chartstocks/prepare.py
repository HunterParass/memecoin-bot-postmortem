"""Build the price panel, run the data checks and scan every series for the ten patterns (PLAN.md sections 2-3).

No pattern or portfolio return is computed here. Reads the PEAD study's committed member lists and the scratch
Nasdaq, Treasury files. Writes:
  scratch panel/panel.npz       dates, ticks, px (split-adjusted close, filled <= 5 days, cleaned), real, member,
                                med63 (median dollar volume of the 63 days before), is_etf, tbill (daily rate)
  scratch panel/detections.npz  every pattern found: column, detection day index, pattern, upper, lower
  repo checks.json              coverage by year, moves beyond +-50%, 10x cuts, fixes, pattern counts per 1,000 windows
"""
import csv
import gzip
import json
import os
import sys
import time

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402
import patterns as PT  # noqa: E402

HERE, PEAD = common.HERE, common.PEAD
START, END = '2003-01-02', '2026-11-30'
FFILL = 5
ZERO_DAYS = {'JCI': ['2007-06-29'], 'WY': ['2010-07-20'], 'EXPE': ['2011-12-21'], 'ABT': ['2013-01-02'],
             'HON': ['2026-06-29']}
BAD_PRINTS = {'GIS': ['2010-06-08']}


def load_nasdaq(sym):
    """Nasdaq chart: split-adjusted close and volume (price only: no dividends)."""
    p = common.S + f'nasdaq_chart/{sym}.json.gz'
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
    for y in range(2003, 2027):
        p = common.S + f'treasury/{y}.csv'
        if not os.path.exists(p):
            continue
        t = pd.read_csv(p)
        cols = [c for c in t.columns if c.strip().upper().startswith('13 WEEKS BANK DISCOUNT')]
        if not cols:
            continue
        parts.append(pd.Series(pd.to_numeric(t[cols[0]], errors='coerce').values, index=pd.to_datetime(t['Date'])))
    s = pd.concat(parts).sort_index()
    return s[~s.index.duplicated(keep='last')].dropna()


def series(df, cal, t, cuts):
    df = df[(df.index >= START) & (df.index <= END)]
    df = df[df.index.isin(cal)]
    c = df['close'].reindex(cal)
    a = c.values
    prev = pd.Series(a).ffill().shift(1).values
    ratio = a / prev
    bad = np.where((ratio > 10) | (ratio < 0.1))[0]
    if len(bad):  # data rule: a 10x one-day move ends the earlier part of the series
        cuts.append((common.clean_label(t), str(cal[bad[-1]].date()), round(float(ratio[bad[-1]]), 3)))
        c.iloc[:bad[-1]] = np.nan
    real = c.notna().values
    px = c.ffill(limit=FFILL).values
    dv = (c * df['volume'].reindex(cal)).values
    med = pd.Series(dv).rolling(63, min_periods=40).median().shift(1).values
    return px, real, med


def main():
    common.need_scratch()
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

    ticks, pxs, reals, mems, meds, no_price, cuts, fixes = [], [], [], [], [], [], [], []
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
            nz = load_nasdaq(t.replace('/', '.'))
            if nz is not None and len(nz) > 20:
                best = (t, nz)
                break
        if best is None:
            no_price.append((common.clean_label('/'.join(tl)), int(mem.sum())))
            continue
        t, df = best
        px, real, med = series(clean(df, t, fixes), cal, t, cuts)
        ticks.append(t)
        pxs.append(px)
        reals.append(real)
        mems.append(mem)
        meds.append(med)
    n_st = len(ticks)
    for e in common.ETFS:
        px, real, med = series(load_nasdaq(e), cal, e, cuts)
        ticks.append(e)
        pxs.append(px)
        reals.append(real)
        mems.append(np.ones(T, bool))
        meds.append(med)
    px = np.array(pxs).T
    real = np.array(reals).T
    member = np.array(mems).T
    med63 = np.array(meds).T.astype(np.float32)
    is_etf = np.arange(len(ticks)) >= n_st
    checks['companies'] = {'usable_ciks': len(by_cik), 'priced': n_st, 'no_nasdaq_history': len(no_price)}
    checks['no_price'] = no_price
    checks['ten_x_cuts'] = cuts
    checks['fixes'] = fixes

    # Coverage: priced member companies / all member companies (a CIK if the ticker is matched, else the ticker).
    priced_mem = (member[:, :n_st] & ~np.isnan(px[:, :n_st])).sum(1)
    tot = np.zeros(T)
    for k, (d, s) in enumerate(snaps):
        rows = np.where(pos == k)[0]
        if len(rows):
            tot[rows] = len({tick2cik.get(t, t) for t in s})
    yrs = cal.year
    cov = []
    for y in range(2004, 2027):
        m = (yrs == y) & (tot > 0)
        cov.append([y, round(float(priced_mem[m].mean()), 1), round(float(tot[m].mean()), 1),
                    round(float(priced_mem[m].sum() / tot[m].sum()), 3)])
    checks['coverage_by_year'] = {'cols': ['year', 'priced members a day', 'members a day', 'share'], 'rows': cov}
    for a, b in [(2004, 2018), (2019, 2026)]:
        m = (yrs >= a) & (yrs <= b) & (tot > 0)
        checks[f'coverage_{a}_{b}'] = round(float(priced_mem[m].sum() / tot[m].sum()), 3)

    # Member-day moves beyond +-50% (price only, for the planned look).
    r = px[1:] / px[:-1] - 1
    big = np.argwhere((np.abs(r) > 0.5) & member[1:] & real[1:])
    checks['moves_beyond_50pct'] = sorted([[common.clean_label(ticks[j]), str(cal[i + 1].date()),
                                            round(float(r[i, j]), 3)] for i, j in big], key=lambda x: x[1])

    tb = treasury_13w()
    tb_rate = tb.reindex(cal.union(tb.index)).ffill().reindex(cal).bfill().values
    tbill = tb_rate / 100.0 / 252.0
    checks['tbill_days_covered'] = int(np.isfinite(tb_rate).sum())

    # Pattern scan: windows of 38 real closes; keep detections on or after Jan 2, 2004 on member days.
    t0 = time.time()
    d0 = int(np.searchsorted(cal.values, np.datetime64('2004-01-02')))
    cols, dets, names, ups, los = [], [], [], [], []
    windows = np.zeros(len(PT.NAMES) + 1)
    nwin_member = 0
    nwin_etf = 0
    for j in range(len(ticks)):
        pr = np.where(real[:, j], px[:, j], np.nan)
        out = PT.detect(pr)
        ok_win = np.isfinite(np.lib.stride_tricks.sliding_window_view(pr, PT.W)).all(1)
        dd = np.arange(PT.W - 1, T)
        use = ok_win & (dd >= d0) & member[dd, j]
        if is_etf[j]:
            nwin_etf += int(use.sum())
        else:
            nwin_member += int(use.sum())
        for (D, name, up, lo) in out:
            if D >= d0 and member[D, j]:
                cols.append(j)
                dets.append(D)
                names.append(PT.NAMES.index(name))
                ups.append(up)
                los.append(lo)
    cols, dets, names = np.array(cols), np.array(dets), np.array(names)
    checks['scan_seconds'] = round(time.time() - t0, 1)
    checks['windows'] = {'member_stock_windows': nwin_member, 'etf_windows': nwin_etf}
    st = ~is_etf[cols]
    checks['pattern_counts'] = {
        'stocks': {n: int(((names == k) & st).sum()) for k, n in enumerate(PT.NAMES)},
        'etfs': {n: int(((names == k) & ~st).sum()) for k, n in enumerate(PT.NAMES)}}

    os.makedirs(common.S + 'panel', exist_ok=True)
    np.savez_compressed(common.S + 'panel/panel.npz', dates=cal.values.astype('datetime64[D]'), ticks=np.array(ticks),
                        px=px, real=real, member=member, med63=med63, is_etf=is_etf, tbill=tbill)
    np.savez_compressed(common.S + 'panel/detections.npz', col=cols, D=dets, pat=names, up=np.array(ups),
                        lo=np.array(los))
    json.dump(checks, open(HERE + 'checks.json', 'w'), indent=1)
    print(json.dumps({k: v for k, v in checks.items() if k not in ('moves_beyond_50pct', 'no_price')}, indent=0)[:4000])
    print('moves beyond 50%:', len(checks['moves_beyond_50pct']))


if __name__ == '__main__':
    main()
