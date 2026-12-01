"""Build the price panel and the announcement list (PLAN.md sections 2-3, Amendment 4). No strategy return is computed
here.

Reads the PEAD study's committed lists (membership, ticker -> CIK, companies, 8-K filings) and the scratch Nasdaq chart,
Nasdaq dividend and Treasury files. Returns are price returns from Nasdaq's split-adjusted closes (Amendment 4).
Writes:
  scratch panel/panel.npz   dates, ciks, ticks, src, adj (price-only close), raw_has, dvol, med63, vdays, member,
                            exdiv (Nasdaq ex-dividend days, Nasdaq-listed stocks), divsrc, spy (price), irx (13-week %)
  scratch panel/chains.npz  one row per announcement: column j, first day 0 F, last day 0 L
  repo prep_stats.json      counts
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
START, END = '2003-01-02', '2026-11-27'
FFILL = 5
# Amendment 5: moves beyond +-50% that the data check found and public knowledge identifies as unadjusted
# spin-offs or distributions (the day's return is set to 0, as the value went to the holders).
ZERO_DAYS = {'JCI': ['2007-06-29'],   # Tyco International's split-up (Covidien, TE Connectivity)
             'WY': ['2010-07-20'],    # Weyerhaeuser's special distribution (REIT conversion, mostly in stock)
             'EXPE': ['2011-12-21'],  # TripAdvisor spin-off
             'ABT': ['2013-01-02'],   # AbbVie spin-off
             'HON': ['2026-06-29']}   # Honeywell's separation


BAD_PRINTS = {'GIS': ['2010-06-08']}  # a one-day close at half price around its 2:1 split, reversed the next day


def clean_series(df, t, log):
    """Amendment 5: (a) BAD_PRINTS are replaced by the previous close; (b) ZERO_DAYS get a return of 0."""
    a = df['adj']
    v = a.dropna()
    x = v.to_numpy(copy=True)
    for d in BAD_PRINTS.get(t, []):
        k = v.index.searchsorted(pd.Timestamp(d))
        if 0 < k < len(x) and v.index[k] == pd.Timestamp(d):
            log.append(('bad_print', t, d, round(float(x[k] / x[k - 1] - 1), 3)))
            x[k] = x[k - 1]
    a = pd.Series(x, index=v.index)
    for d in ZERO_DAYS.get(t, []):
        k = a.index.searchsorted(pd.Timestamp(d))
        if 0 < k < len(a) and a.index[k] == pd.Timestamp(d):
            log.append(('zero', t, d, round(float(a.iloc[k] / a.iloc[k - 1] - 1), 3)))
            a.iloc[:k] *= a.iloc[k] / a.iloc[k - 1]
    df['adj'] = a.reindex(df.index)
    return df


def load_yahoo(sym):
    """Yahoo daily close, volume, adjusted close (cross-checks and SPY's total return for context only)."""
    p = S + f'yahoo/{sym}.json.gz'
    if not os.path.exists(p):
        return None
    try:
        r = json.load(gzip.open(p))['chart']['result'][0]
    except Exception:
        return None
    q = r['indicators']['quote'][0]
    idx = pd.to_datetime(r['timestamp'], unit='s', utc=True).tz_convert('America/New_York').normalize()
    idx = idx.tz_localize(None)
    df = pd.DataFrame({'close': q.get('close'), 'volume': q.get('volume'),
                       'adj': r['indicators']['adjclose'][0]['adjclose']}, index=idx, dtype=float)
    return df[~df.index.duplicated(keep='last')]


def load_nasdaq(sym):
    """Nasdaq chart: split-adjusted close and volume (price only: no dividends, no spin-off adjustment)."""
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
    df['adj'] = df['close']
    return df


def nasdaq_exdates(sym):
    """Ex-dividend dates from Nasdaq's dividend history (None if Nasdaq has none for this symbol)."""
    p = S + f'nasdaq_div/{sym}.json.gz'
    if not os.path.exists(p):
        return None
    try:
        rows = json.load(gzip.open(p))['data']['dividends']['rows']
    except Exception:
        return None
    if not rows:
        return None
    out = []
    for r in rows:
        try:
            out.append(pd.Timestamp(r['exOrEffDate']))
        except (KeyError, ValueError):
            pass
    return pd.DatetimeIndex(out)


def treasury_13w():
    """The US Treasury's daily 13-week bill rate (bank discount, percent), 2003-2026."""
    parts = []
    for y in range(2003, 2027):
        t = pd.read_csv(S + f'treasury/{y}.csv')
        col = [c for c in t.columns if c.strip().upper().startswith('13 WEEKS BANK DISCOUNT')][0]
        parts.append(pd.Series(pd.to_numeric(t[col], errors='coerce').values, index=pd.to_datetime(t['Date'])))
    s = pd.concat(parts).sort_index()
    return s[~s.index.duplicated(keep='last')].dropna()


def main():
    stats = {}
    spy = load_nasdaq('SPY')
    cal = spy.index[(spy.index >= START) & (spy.index <= END)]
    cal = cal[spy.loc[cal, 'adj'].notna().values]
    T = len(cal)
    stats['calendar'] = [str(cal[0].date()), str(cal[-1].date()), T]

    uni = {r['ticker']: r for r in csv.DictReader(open(PEAD + 'universe_tickers.csv'))}
    snaps = [(pd.Timestamp(d), set(t.split(','))) for d, t in csv.reader(gzip.open(PEAD + 'members.csv.gz', 'rt'))
             if d != 'date']
    pos = pd.DatetimeIndex([d for d, _ in snaps]).searchsorted(cal, side='right') - 1
    tick_member = {}
    for k, (d, s) in enumerate(snaps):
        rows = np.where(pos == k)[0]
        for t in s:
            tick_member.setdefault(t, []).append(rows)
    tick_member = {t: np.concatenate(v) for t, v in tick_member.items()}

    by_cik = {}
    for r in common.usable_tickers():
        by_cik.setdefault(r['cik'], []).append(r['ticker'])
    ciks, series, tick_used, members, n_mem, exd, divsrc = [], [], [], [], [], [], []
    no_price, cuts, fixes = [], [], []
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
            nz = load_nasdaq(t)
            if nz is not None and nz['close'].notna().sum() > 20:
                best = (t, nz)
                break
        if best is None:
            no_price.append((cik, ticks, int(mem.sum())))
            continue
        t, df = best
        df = clean_series(df, t, fixes)
        df = df.reindex(cal)
        a = df['adj'].values
        prev = pd.Series(a).ffill().shift(1).values
        ratio = a / prev
        bad = np.where((ratio > 10) | (ratio < 0.1))[0]
        if len(bad):  # data rule: a 10x one-day move ends the earlier part of the series
            cuts.append((t, str(cal[bad[-1]].date())))
            df.iloc[:bad[-1]] = np.nan
        ex = nasdaq_exdates(t)
        e = np.zeros(T, bool)
        if ex is not None:
            k = cal.searchsorted(ex)
            e[k[(k < T) & (cal[np.minimum(k, T - 1)] == ex)]] = True
        ciks.append(cik)
        tick_used.append(t)
        series.append(df)
        members.append(mem)
        n_mem.append(int(mem.sum()))
        exd.append(e)
        divsrc.append(ex is not None)
    N = len(ciks)
    stats['companies_with_prices'] = N
    stats['companies_without_prices'] = len(no_price)
    stats['companies_without_prices_list'] = [(c, ' '.join(t), m) for c, t, m in no_price]
    stats['member_days_without_prices_share'] = round(sum(x[2] for x in no_price) /
                                                      max(1, sum(x[2] for x in no_price) + sum(n_mem)), 4)
    stats['companies_with_nasdaq_dividend_history'] = int(sum(divsrc))
    stats['stitch_cuts'] = cuts
    stats['amendment5_fixes'] = fixes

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
    spy_px = spy['adj'].reindex(cal).values
    tb = treasury_13w()
    irx = tb.reindex(tb.index.union(cal)).ffill().reindex(cal).values
    stats['tbill_days_filled'] = int((~cal.isin(tb.index)).sum())
    os.makedirs(S + 'panel', exist_ok=True)
    np.savez_compressed(S + 'panel/panel.npz', dates=cal.values.astype('datetime64[D]'), ciks=np.array(ciks),
                        ticks=np.array(tick_used), src=np.array(['nasdaq'] * N), divsrc=np.array(divsrc), adj=adj,
                        raw_has=has_raw, dvol=dvol.astype(np.float32), med63=med63, vdays=vdays.astype(np.float32),
                        member=member, exdiv=np.column_stack(exd), spy=spy_px, irx=irx, last_raw=last_raw,
                        first_raw=first_raw)

    # Announcements (as in the PEAD study): day 0 from the acceptance time, chains within 5 trading days.
    col = {c: j for j, c in enumerate(ciks)}
    fl = pd.read_csv(PEAD + 'filings_8k.csv.gz', dtype=str)
    stats['filings_8k_item_202_or_12'] = len(fl)
    fl = fl[fl['cik'].isin(col)]
    acc = pd.to_datetime(fl['accepted_utc'], utc=True).dt.tz_convert('America/New_York').dt.tz_localize(None)
    fl = fl.assign(acc_ny=acc)
    fl = fl[(fl['acc_ny'] >= '2003-01-02') & (fl['acc_ny'] <= END + ' 23:59')]
    ny_date = fl['acc_ny'].dt.normalize().values
    mins = (fl['acc_ny'].dt.hour * 60 + fl['acc_ny'].dt.minute).values
    i0 = cal.searchsorted(ny_date, side='left')
    on_day = (i0 < T) & (cal[np.minimum(i0, T - 1)] == ny_date)
    d0 = np.where(on_day & (mins >= 16 * 60), i0 + 1, i0)
    fl = fl.assign(d0=d0, j=fl['cik'].map(col))
    fl = fl[fl['d0'] < T].sort_values(['j', 'd0'])
    rows = []
    for j, g in fl.groupby('j'):
        ds = g['d0'].values
        start = 0
        for k in range(1, len(ds) + 1):
            if k == len(ds) or ds[k] - ds[k - 1] > 5:
                rows.append((j, ds[start], ds[k - 1]))
                start = k
    ch = np.array(rows, dtype=np.int64)
    np.savez_compressed(S + 'panel/chains.npz', j=ch[:, 0], F=ch[:, 1], L=ch[:, 2])
    stats['filings_used'] = int(len(fl))
    stats['announcements'] = int(len(ch))
    stats['companies_with_announcements'] = int(len(np.unique(ch[:, 0])))
    json.dump(stats, open(HERE + 'prep_stats.json', 'w'), indent=1, default=str)
    print(json.dumps({k: v for k, v in stats.items() if k not in ('stitch_cuts', 'companies_without_prices_list')},
                     indent=1, default=str))


if __name__ == '__main__':
    sys.exit(main())
