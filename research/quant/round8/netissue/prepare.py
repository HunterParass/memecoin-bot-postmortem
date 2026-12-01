"""Build the price panel and the price-side data checks (PLAN.md sections 2-4). No portfolio return is computed here.

Reads the PEAD study's committed lists (membership, ticker -> CIK, overrides) and the scratch Nasdaq, Yahoo and
Treasury files. Writes:
  scratch panel/panel.npz  dates, ticks, ciks, px (split-adjusted close, filled <= 5 days, cleaned), real, member,
                           med63 (median dollar volume of the 63 days before), ydiv (Yahoo dividends, Yahoo-priced
                           stocks only), spy, spy_tr, rsp, rsp_tr, tbill, src (N = Nasdaq, Y = Yahoo)
  repo checks_prices.json  coverage by year, moves beyond +-40%, 10x cuts, fixes, Yahoo use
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
START, END = '2008-01-02', '2026-11-30'
FFILL = 5
# The earnings-premium / anomalies studies' fixes to Nasdaq's closes, reused (PLAN.md section 3).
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
    except Exception:  # noqa: BLE001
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


def load_yahoo(sym):
    """Yahoo chart: split-adjusted close (no dividends), volume, adjusted close, dividends (split-adjusted)."""
    p = S + f'yahoo/{sym}.json'
    if not os.path.exists(p):
        return None
    try:
        r = json.load(open(p))['chart']['result'][0]
        ts = np.array(r['timestamp'], dtype='int64') + int(r['meta'].get('gmtoffset', 0))
        q = r['indicators']['quote'][0]
        adj = r['indicators'].get('adjclose', [{}])[0].get('adjclose')
    except Exception:  # noqa: BLE001
        return None
    idx = pd.to_datetime(ts, unit='s').normalize()
    df = pd.DataFrame({'close': pd.to_numeric(pd.Series(q['close']), errors='coerce').values,
                       'volume': pd.to_numeric(pd.Series(q['volume']), errors='coerce').values,
                       'adjclose': pd.to_numeric(pd.Series(adj), errors='coerce').values if adj else np.nan},
                      index=idx)
    df = df[~df.index.duplicated(keep='last')].sort_index()
    df.loc[df['close'] <= 0, 'close'] = np.nan
    df = df.dropna(subset=['close'])
    div = pd.Series(0.0, index=df.index)
    for e in r.get('events', {}).get('dividends', {}).values():
        dd = pd.to_datetime(int(e['date']) + int(r['meta'].get('gmtoffset', 0)), unit='s').normalize()
        k = df.index.searchsorted(dd)
        if k < len(df):
            div.iloc[k] += float(e['amount'])
    df['div'] = div
    return df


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
    for y in range(2009, 2027):
        t = pd.read_csv(S + f'treasury/{y}.csv')
        col = [c for c in t.columns if c.strip().upper().startswith('13 WEEKS BANK DISCOUNT')][0]
        parts.append(pd.Series(pd.to_numeric(t[col], errors='coerce').values, index=pd.to_datetime(t['Date'])))
    s = pd.concat(parts).sort_index()
    return s[~s.index.duplicated(keep='last')].dropna()


def membership(cal):
    """{ticker: row indices of cal where the ticker is in the index}, and the snapshot list."""
    snaps = [(pd.Timestamp(d), set(t.split(','))) for d, t in csv.reader(gzip.open(PEAD + 'members.csv.gz', 'rt'))
             if d != 'date']
    pos = pd.DatetimeIndex([d for d, _ in snaps]).searchsorted(cal, side='right') - 1
    tick_rows = {}
    for k, (d, s) in enumerate(snaps):
        rows = np.where(pos == k)[0]
        for t in s:
            tick_rows.setdefault(t, []).append(rows)
    return {t: np.concatenate(v) for t, v in tick_rows.items()}, snaps, pos


def main():
    checks = {}
    spy = load_nasdaq('SPY')
    cal = spy.index[(spy.index >= START) & (spy.index <= END)]
    T = len(cal)
    checks['calendar'] = [str(cal[0].date()), str(cal[-1].date()), T]
    uni = {r['ticker']: r for r in csv.DictReader(open(PEAD + 'universe_tickers.csv'))}
    tick_rows, snaps, pos = membership(cal)

    usable = common.usable_tickers()
    tick2cik = {r['ticker']: r['cik'] for r in usable}
    by_cik = {}
    for r in usable:
        by_cik.setdefault(r['cik'], []).append(r['ticker'])

    ciks, ticks, pxs, reals, mems, meds, ydivs, srcs = [], [], [], [], [], [], [], []
    no_price, cuts, fixes, yahoo_used, yahoo_rejected = [], [], [], [], []
    for cik, tl in sorted(by_cik.items()):
        mem = np.zeros(T, bool)
        for t in tl:
            if t in tick_rows:
                mem[tick_rows[t]] = True
            u = uni.get(t, {})
            if u.get('is_current') == '1' and u.get('wiki_added'):
                mem[cal >= pd.Timestamp(u['wiki_added'])] = True
        best, src = None, 'N'
        order = sorted(tl, key=lambda t: (-len(tick_rows.get(t, [])), t))
        for t in order:
            nz = load_nasdaq(t)
            if nz is not None and len(nz) > 20:
                best = (t, nz)
                break
        if best is None:
            for t in order:
                yz = load_yahoo(t)
                if yz is None or len(yz) <= 20:
                    continue
                # A reused ticker would bring another company's prices: Yahoo's series must cover at least half
                # of the company's member days since 2012 (PLAN.md Amendment 2).
                md = cal[mem & (cal >= common.FIRST_MEMBER_DAY)]
                cover = float(np.isin(md, yz.index).mean()) if len(md) else 0.0
                if cover >= 0.5:
                    best, src = (t, yz), 'Y'
                    yahoo_used.append((t, cik, round(cover, 2), str(yz.index[0].date()), str(yz.index[-1].date())))
                    break
                yahoo_rejected.append((t, cik, round(cover, 2)))
        if best is None:
            no_price.append((cik, '/'.join(tl), int(mem.sum()), int((mem & (cal >= '2012-01-01')).sum())))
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
        yd = df['div'].reindex(cal).fillna(0.0).values if src == 'Y' else np.zeros(T)
        ciks.append(cik)
        ticks.append(t)
        pxs.append(px)
        reals.append(real)
        mems.append(mem)
        meds.append(med)
        ydivs.append(yd)
        srcs.append(src)
    N = len(ciks)
    px = np.array(pxs).T
    real = np.array(reals).T
    member = np.array(mems).T
    med63 = np.array(meds).T.astype(np.float32)
    ydiv = np.array(ydivs).T.astype(np.float32)
    checks['companies'] = {'usable_ciks': len(by_cik), 'priced': N, 'nasdaq': srcs.count('N'),
                           'yahoo': srcs.count('Y'), 'no_price': len(no_price)}
    checks['no_price'] = no_price
    checks['yahoo_used'] = yahoo_used
    checks['yahoo_rejected'] = yahoo_rejected
    checks['ten_x_cuts'] = cuts
    checks['fixes'] = fixes

    # Coverage: priced member companies / all member companies (a CIK if the ticker is matched, else the ticker).
    priced_mem = (member & ~np.isnan(px)).sum(1)
    tot = np.zeros(T)
    for k, (d, s) in enumerate(snaps):
        rows = np.where(pos == k)[0]
        if len(rows):
            tot[rows] = len({tick2cik.get(t, t) for t in s})
    yrs = cal.year
    cov = []
    for y in range(2009, 2027):
        m = (yrs == y) & (tot > 0)
        cov.append([y, round(float(priced_mem[m].mean()), 1), round(float(tot[m].mean()), 1),
                    round(float(priced_mem[m].sum() / tot[m].sum()), 3)])
    checks['coverage_by_year'] = {'cols': ['year', 'priced members a day', 'members a day', 'share'], 'rows': cov}

    r = px[1:] / px[:-1] - 1
    big = np.argwhere((np.abs(r) > 0.4) & member[1:] & real[1:] & (cal[1:] >= '2009-06-01')[:, None])
    checks['moves_beyond_40pct'] = sorted([[ticks[j], str(cal[i + 1].date()), round(float(r[i, j]), 3)]
                                           for i, j in big], key=lambda x: x[1])

    tb = treasury_13w()
    tbill = tb.reindex(cal.union(tb.index)).ffill().reindex(cal).bfill().values
    spy_px = spy['close'].reindex(cal).ffill().values
    rsp = load_nasdaq('RSP')
    rsp_px = rsp['close'].reindex(cal).ffill().values if rsp is not None else np.full(T, np.nan)
    out = {}
    for sym in ('SPY', 'RSP'):
        y = load_yahoo(sym)
        out[sym] = y['adjclose'].reindex(cal).ffill().values if y is not None else np.full(T, np.nan)
    os.makedirs(S + 'panel', exist_ok=True)
    np.savez_compressed(S + 'panel/panel.npz', dates=cal.values.astype('datetime64[D]'), ticks=np.array(ticks),
                        ciks=np.array(ciks), px=px, real=real, member=member, med63=med63, ydiv=ydiv,
                        spy=spy_px, spy_tr=out['SPY'], rsp=rsp_px, rsp_tr=out['RSP'], tbill=tbill,
                        src=np.array(srcs))
    json.dump(checks, open(HERE + 'checks_prices.json', 'w'), indent=1)
    print(json.dumps({k: v for k, v in checks.items() if k in ('calendar', 'companies', 'coverage_by_year',
                                                                'ten_x_cuts', 'fixes')}, indent=0)[:3000])
    print('moves beyond 40%:', len(checks['moves_beyond_40pct']), 'no price:', len(no_price))


if __name__ == '__main__':
    main()
