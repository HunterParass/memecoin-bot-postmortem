"""Build the price-and-volume panels and run the data checks (PLAN.md section 2). No return of any rule is computed.

  python -I prepare.py stocks   -> RAW/panel/stocks.npz, RAW/nasdaq_missing.txt, checks.json["stocks"]
  python -I prepare.py coins    -> RAW/panel/coins.npz, checks.json["coins"]
  python -I prepare.py tbill    -> RAW/panel/tbill.npz

stocks.npz: dates, ticks, px (split-adjusted close, filled <= 5 days, cleaned), real (a real close that day),
vol (share volume on real days, else NaN), member, spy. coins.npz: dates, syms (one per history segment), px (filled
<= 7 days inside a segment), real, vol (base volume), qvol (quote volume), first/last day of each segment.
"""
import csv
import gzip
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common  # noqa: E402

RAW, HERE, PEAD = common.RAW, common.HERE, common.PEAD
START, END = '2003-01-02', '2026-11-30'
FFILL = 5
ZERO_DAYS = {'JCI': ['2007-06-29'], 'WY': ['2010-07-20'], 'EXPE': ['2011-12-21'], 'ABT': ['2013-01-02'],
             'HON': ['2026-06-29']}
BAD_PRINTS = {'GIS': ['2010-06-08']}


def num(x):
    try:
        return float(str(x).replace(',', '').replace('$', ''))
    except (TypeError, ValueError):
        return np.nan


def load_nasdaq(sym):
    p = RAW / 'nasdaq_chart' / f'{sym}.json'
    if not p.exists():
        return None
    try:
        rows = json.loads(p.read_text())['data']['chart']
    except Exception:
        return None
    if not rows:
        return None
    d = [pd.Timestamp(r['z']['dateTime']) for r in rows]
    df = pd.DataFrame({'close': [num(r['z'].get('close')) for r in rows],
                       'volume': [num(r['z'].get('volume')) for r in rows]}, index=pd.DatetimeIndex(d))
    df = df[~df.index.duplicated(keep='last')].sort_index()
    df.loc[~(df['close'] > 0), 'close'] = np.nan
    return df.dropna(subset=['close'])


def load_yahoo(sym):
    p = RAW / 'yahoo_chart' / f'{sym}.json'
    if not p.exists():
        return None
    try:
        r = json.loads(p.read_text())['chart']['result'][0]
        q = r['indicators']['quote'][0]
        idx = pd.to_datetime(r['timestamp'], unit='s').normalize()
        df = pd.DataFrame({'close': q['close'], 'volume': q['volume']}, index=idx, dtype=float)
    except Exception:
        return None
    df = df[~df.index.duplicated(keep='last')].sort_index()
    df.loc[~(df['close'] > 0), 'close'] = np.nan
    return df.dropna(subset=['close'])


def clean(df, t, log):
    x = df['close'].to_numpy(copy=True)
    idx = df.index
    for d in BAD_PRINTS.get(t, []):
        k = idx.searchsorted(pd.Timestamp(d))
        if 0 < k < len(x) and idx[k] == pd.Timestamp(d):
            log.append(['bad_print', t, d])
            x[k] = x[k - 1]
    for d in ZERO_DAYS.get(t, []):
        k = idx.searchsorted(pd.Timestamp(d))
        if 0 < k < len(x) and idx[k] == pd.Timestamp(d):
            log.append(['zero', t, d])
            x[:k] *= x[k] / x[k - 1]
    df = df.copy()
    df['close'] = x
    return df


def load_checks():
    p = HERE / 'checks.json'
    return json.loads(p.read_text()) if p.exists() else {}


def stocks():
    checks = {}
    spy = load_nasdaq('SPY')
    cal = spy.index[(spy.index >= START) & (spy.index <= END)]
    T = len(cal)
    checks['calendar'] = [str(cal[0].date()), str(cal[-1].date()), T]
    uni = {r['ticker']: r for r in csv.DictReader(open(PEAD / 'universe_tickers.csv'))}
    snaps = [(pd.Timestamp(d), set(t.split(','))) for d, t in csv.reader(gzip.open(PEAD / 'members.csv.gz', 'rt'))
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

    out = {k: [] for k in ('cik', 'tick', 'px', 'real', 'vol', 'mem', 'src')}
    no_price, cuts, fixes, missing = [], [], [], []
    for cik, tl in sorted(by_cik.items()):
        mem = np.zeros(T, bool)
        for t in tl:
            if t in tick_rows:
                mem[tick_rows[t]] = True
            u = uni.get(t, {})
            if u.get('is_current') == '1' and u.get('wiki_added'):
                mem[cal >= pd.Timestamp(u['wiki_added'])] = True
        best, src = None, ''
        order = sorted(tl, key=lambda t: (-len(tick_rows.get(t, [])), t))
        for t in order:
            nz = load_nasdaq(t)
            if nz is not None and len(nz) > 20:
                best, src = (t, nz), 'nasdaq'
                break
        if best is None:
            for t in order:
                yz = load_yahoo(t)
                if yz is not None and len(yz) > 20:
                    best, src = (t, yz), 'yahoo'
                    break
        if best is None:
            if mem.any():
                missing.append(order[0])
            no_price.append([cik, '/'.join(tl), int(mem.sum())])
            continue
        t, df = best
        df = clean(df, t, fixes)
        df = df[df.index.isin(cal)]
        c = df['close'].reindex(cal)
        a = c.values
        prev = pd.Series(a).ffill().shift(1).values
        ratio = a / prev
        bad = np.where((ratio > 10) | (ratio < 0.1))[0]
        if len(bad):
            cuts.append([t, str(cal[bad[-1]].date()), round(float(ratio[bad[-1]]), 3)])
            c.iloc[:bad[-1]] = np.nan
        real = c.notna().values
        v = df['volume'].reindex(cal).values.astype(float)
        v[~real] = np.nan
        out['cik'].append(cik)
        out['tick'].append(t)
        out['px'].append(c.ffill(limit=FFILL).values)
        out['real'].append(real)
        out['vol'].append(v)
        out['mem'].append(mem)
        out['src'].append(src)
    (RAW / 'nasdaq_missing.txt').write_text('\n'.join(missing) + '\n')
    px = np.array(out['px']).T
    real = np.array(out['real']).T
    vol = np.array(out['vol']).T.astype(np.float64)
    member = np.array(out['mem']).T
    checks['companies'] = {'usable_ciks': len(by_cik), 'priced': len(out['cik']), 'from_yahoo':
                           sum(s == 'yahoo' for s in out['src']), 'no_price_history': len(no_price)}
    checks['no_price'] = no_price
    checks['ten_x_cuts'] = cuts
    checks['fixes'] = fixes

    # Coverage: priced member companies / all member companies (by CIK where matched, else ticker).
    tot = np.zeros(T)
    for k, (d, s) in enumerate(snaps):
        rows = np.where(pos == k)[0]
        if len(rows):
            tot[rows] = len({tick2cik.get(t, t) for t in s})
    priced = (member & ~np.isnan(px)).sum(1)
    yrs = cal.year
    cov = []
    for y in range(2004, 2027):
        m = (yrs == y) & (tot > 0)
        cov.append([y, round(float(priced[m].mean()), 1), round(float(tot[m].mean()), 1),
                    round(float(priced[m].sum() / tot[m].sum()), 3)])
    checks['coverage_by_year'] = {'cols': ['year', 'priced members a day', 'members a day', 'share'], 'rows': cov}
    for a_, b_ in [(2004, 2018), (2019, 2026)]:
        m = (yrs >= a_) & (yrs <= b_) & (tot > 0)
        checks[f'coverage_{a_}_{b_}'] = round(float(priced[m].sum() / tot[m].sum()), 3)

    r = px[1:] / px[:-1] - 1
    big = np.argwhere((np.abs(r) > 0.5) & member[1:] & real[1:])
    checks['moves_beyond_50pct'] = sorted([[out['tick'][j], str(cal[i + 1].date()), round(float(r[i, j]), 3)]
                                           for i, j in big], key=lambda x: x[1])
    mr = member & real
    checks['member_days_real'] = int(mr.sum())
    checks['member_days_zero_or_missing_volume'] = int((mr & ~(vol > 0)).sum())
    vs = []
    for t, d in [('AAPL', '2014-06-09'), ('AAPL', '2020-08-31'), ('NVDA', '2024-06-10'), ('TSLA', '2020-08-31'),
                 ('GOOGL', '2022-07-18'), ('AMZN', '2022-06-06')]:
        if t not in out['tick']:
            continue
        j = out['tick'].index(t)
        k = cal.searchsorted(pd.Timestamp(d))
        vs.append([t, d, round(float(np.nanmedian(vol[k - 20:k, j]) / 1e6), 1),
                   round(float(np.nanmedian(vol[k:k + 20, j]) / 1e6), 1)])
    checks['split_volume_check'] = {'cols': ['ticker', 'split day', 'shares M a day before', 'after'], 'rows': vs}
    (RAW / 'panel').mkdir(parents=True, exist_ok=True)
    np.savez_compressed(RAW / 'panel' / 'stocks.npz', dates=cal.values.astype('datetime64[D]'),
                        ticks=np.array(out['tick']), px=px, real=real, vol=vol, member=member,
                        spy=spy['close'].reindex(cal).ffill().values, spy_vol=spy['volume'].reindex(cal).values)
    allc = load_checks()
    allc['stocks'] = checks
    (HERE / 'checks.json').write_text(json.dumps(allc, indent=1) + '\n')
    print(json.dumps({k: v for k, v in checks.items() if k not in ('moves_beyond_50pct', 'no_price')})[:2500])
    print('moves beyond 50%:', len(checks['moves_beyond_50pct']), 'missing for yahoo:', len(missing))


def day(ms):
    ms = ms // 1000 if ms > 10 ** 14 else ms  # 2025+ archive files are in microseconds
    return datetime.fromtimestamp(ms / 1000, tz=timezone.utc).strftime('%Y-%m-%d')


def coins():
    import universe
    checks = {}
    cal = pd.date_range('2017-07-01', '2026-11-29', freq='D')
    kept = universe.kept_pairs()
    cols = {k: [] for k in ('sym', 'px', 'real', 'vol', 'qvol', 'status')}
    splits, empty, n_rows, big_moves = [], [], 0, []
    for sym in sorted(kept):
        f = RAW / 'binance_klines' / f'{sym}.json'
        if not f.exists():
            empty.append([sym, 'no file'])
            continue
        rows = json.loads(f.read_text())
        if not rows:
            empty.append([sym, 'no candle before the cutoff'])
            continue
        n_rows += len(rows)
        df = pd.DataFrame({'close': [float(r[4]) for r in rows], 'vol': [float(r[5]) for r in rows],
                           'qvol': [float(r[7]) for r in rows]},
                          index=pd.DatetimeIndex([pd.Timestamp(day(r[0])) for r in rows]))
        df = df[~df.index.duplicated(keep='last')].sort_index()
        df = df[(df.index >= cal[0]) & (df.index <= cal[-1]) & (df['close'] > 0)]
        if df.empty:
            continue
        # Split the history at gaps of more than 7 days and at same-symbol moves above 20x or below 1/20.
        gaps = np.diff(df.index.values).astype('timedelta64[D]').astype(int)
        jump = df['close'].values[1:] / df['close'].values[:-1]
        # A fall below 1/20 splits only right after a halt (a gap of 2+ days): a real crash must stay a loss.
        cut = np.where((gaps > 7) | (jump > 20) | ((jump < 0.05) & (gaps >= 2)))[0] + 1
        for c in np.where((jump > 20) | (jump < 0.05))[0] + 1:
            big_moves.append([sym, str(df.index[c - 1].date()), str(df.index[c].date()), int(gaps[c - 1]),
                              round(float(jump[c - 1]), 6), bool(c in set(cut))])
        for c in cut:
            splits.append([sym, str(df.index[c - 1].date()), str(df.index[c].date()), int(gaps[c - 1]),
                           round(float(jump[c - 1]), 4)])
        bounds = [0, *cut, len(df)]
        for s_i in range(len(bounds) - 1):
            seg = df.iloc[bounds[s_i]:bounds[s_i + 1]]
            c = seg['close'].reindex(cal)
            first, last = cal.searchsorted(seg.index[0]), cal.searchsorted(seg.index[-1])
            real = c.notna().values
            pxv = c.ffill(limit=7).to_numpy(copy=True)
            pxv[:first] = np.nan
            pxv[last + 1:] = np.nan
            cols['sym'].append(sym if s_i == 0 else f'{sym}#{s_i + 1}')
            cols['px'].append(pxv)
            cols['real'].append(real)
            cols['vol'].append(seg['vol'].reindex(cal).values)
            cols['qvol'].append(seg['qvol'].reindex(cal).values)
            cols['status'].append(kept[sym][1])
    checks['pairs_kept'] = len(kept)
    checks['pairs_without_candles'] = empty
    checks['series'] = len(cols['sym'])
    checks['candles'] = n_rows
    checks['history_splits'] = splits
    checks['moves_beyond_20x'] = big_moves
    st = {}
    for s in cols['status']:
        st[s] = st.get(s, 0) + 1
    checks['series_by_status'] = st
    px = np.array(cols['px']).T
    (RAW / 'panel').mkdir(parents=True, exist_ok=True)
    np.savez_compressed(RAW / 'panel' / 'coins.npz', dates=cal.values.astype('datetime64[D]'),
                        syms=np.array(cols['sym']), px=px, real=np.array(cols['real']).T,
                        vol=np.array(cols['vol']).T, qvol=np.array(cols['qvol']).T,
                        status=np.array(cols['status']))
    # Cross-check: the archive's monthly zips against the API candles (open time, close, volumes).
    cc = []
    from fetch import read_zip_rows
    for z in sorted((RAW / 'vision_crosscheck').glob('*.zip')):
        sym = z.name.split('-1d-')[0]
        api = {day(r[0]): r for r in json.loads((RAW / 'binance_klines' / f'{sym}.json').read_text())}
        zr = read_zip_rows(z)
        same = sum(1 for r in zr if day(int(r[0])) in api and all(
            abs(float(r[i]) - float(api[day(int(r[0]))][i])) <= 1e-9 * max(1.0, abs(float(r[i])))
            for i in (1, 2, 3, 4, 5, 7)))
        cc.append([sym, z.name.split('-1d-')[1][:7], len(zr), same])
    checks['vision_crosscheck'] = {'cols': ['pair', 'month', 'archive candles', 'identical in the API'],
                                   'rows': cc}
    allc = load_checks()
    allc['coins'] = checks
    (HERE / 'checks.json').write_text(json.dumps(allc, indent=1) + '\n')
    print(json.dumps({k: v for k, v in checks.items() if k not in ('history_splits', 'moves_beyond_20x')})[:3000])
    print('history splits:', len(splits))


def tbill():
    parts = []
    for y in range(2003, 2027):
        t = pd.read_csv(RAW / 'treasury' / f'{y}.csv')
        col = [c for c in t.columns if c.strip().upper() == '13 WEEKS COUPON EQUIVALENT']
        if not col:
            col = [c for c in t.columns if c.strip().upper().startswith('13 WEEKS BANK DISCOUNT')]
        parts.append(pd.Series(pd.to_numeric(t[col[0]], errors='coerce').values, index=pd.to_datetime(t['Date'])))
    s = pd.concat(parts).sort_index()
    s = s[~s.index.duplicated(keep='last')].dropna()
    (RAW / 'panel').mkdir(parents=True, exist_ok=True)
    np.savez_compressed(RAW / 'panel' / 'tbill.npz', dates=s.index.values.astype('datetime64[D]'), rate=s.values)
    print('tbill days', len(s), str(s.index[0].date()), str(s.index[-1].date()))


if __name__ == '__main__':
    for w in sys.argv[1:]:
        globals()[w]()
