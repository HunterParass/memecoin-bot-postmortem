"""Build the crypto panel (no strategy returns are computed here).

  python -I prepare_crypto.py spot   # spot panel + the list of perpetual months to download (perp_needed.json)
  python -I prepare_crypto.py full   # adds perpetual closes and daily funding; writes crypto_prep_stats.json

Scratch output: panel/crypto.npz. Days are UTC days 2019-01-01 .. 2026-10-31.
"""
import csv
import io
import json
import os
import sys
import zipfile

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import HERE, raw_dir  # noqa: E402
from fetch_crypto import usable  # noqa: E402

DAYS = pd.date_range('2019-01-01', '2026-10-31', freq='D')
TOP = 30
MIN_DAYS_MISSING = 3   # at most 3 missing spot days in a formation
VOL_DAYS = 90


def to_day(ms):
    ms = float(ms)
    if ms > 1e14:  # microseconds (spot archive files from 2025)
        ms /= 1000.0
    return pd.Timestamp(int(ms), unit='ms').normalize()


def rows_from_zip(path):
    try:
        z = zipfile.ZipFile(path)
    except zipfile.BadZipFile:
        return []
    out = []
    for name in z.namelist():
        for r in csv.reader(io.TextIOWrapper(z.open(name))):
            if r and r[0].replace('.', '').isdigit():
                out.append(r)
    return out


def kline_frame(rows):
    """Daily klines -> DataFrame(close, qvol) indexed by UTC day."""
    if not rows:
        return pd.DataFrame(columns=['close', 'qvol'], dtype=float)
    idx = [to_day(r[0]) for r in rows]
    df = pd.DataFrame({'close': [float(r[4]) for r in rows], 'qvol': [float(r[7]) for r in rows]}, index=idx)
    return df[~df.index.duplicated(keep='last')].sort_index()


def spot_frame(sym, r):
    if r['in_api']:
        p = raw_dir('binance_spot_api') + sym + '.json'
        rows = json.load(open(p)) if os.path.exists(p) else []
    else:
        d = raw_dir('binance_spot_zip') + sym + '/'
        rows = []
        if os.path.isdir(d):
            for f in sorted(os.listdir(d)):
                rows += rows_from_zip(d + f)
    return kline_frame(rows)


def redenomination_cuts(close):
    """PLAN.md: a 5x-plus jump after a trading gap of 3 days or more ends the earlier part of the series. The
    earlier part is kept as its own asset that stops at the gap (Amendment 1), e.g. old LUNA before May 2022."""
    s = close.dropna()
    if len(s) < 2:
        return []
    gap = s.index.to_series().diff().dt.days.values
    ratio = (s / s.shift(1)).values
    bad = np.where((gap >= 4) & ((ratio > 5) | (ratio < 0.2)))[0]  # 3+ missing days between two closes
    return [s.index[k] for k in bad]


def month_ends(days):
    """Index of the last day of each month in `days`, keyed 'YYYY-MM'."""
    s = pd.Series(np.arange(len(days)), index=days)
    return {str(k): int(v) for k, v in s.groupby(days.to_period('M')).max().items()}


def crypto_universe(spot, qvol, perp_first, f_start, f_end):
    """Eligible coins at a formation [f_start, f_end] (day indices), ranked by mean spot quote volume over the
    last 90 days; the top 30. spot: days x coins (NaN = no close); perp_first: first perp day index per coin."""
    win = spot[f_start:f_end + 1]
    ok = (np.isnan(win).sum(0) <= MIN_DAYS_MISSING) & ~np.isnan(win[0]) & ~np.isnan(win[-1])
    ok &= perp_first <= f_end
    vol = np.nanmean(qvol[max(f_start, f_end - VOL_DAYS + 1):f_end + 1], axis=0)
    cand = np.where(ok)[0]
    cand = cand[np.argsort(-vol[cand], kind='stable')]
    return cand[:TOP]


def build_spot():
    """Spot assets: one per symbol, or one per part when a redenomination cut splits it. Returns names, closes,
    volumes, (perp symbol, perp months) per asset, the cuts, and each asset's [first, last] day range."""
    res = usable(json.load(open(raw_dir('binance_listing') + 'candidates.json')))
    syms, closes, vols, perps, cuts, ranges = [], [], [], [], [], []
    for s, r in sorted(res.items()):
        df = spot_frame(s, r)
        if df.empty:
            continue
        cs = redenomination_cuts(df['close'])
        cuts += [[s, str(c.date())] for c in cs]
        bounds = [df.index[0]] + cs + [df.index[-1] + pd.Timedelta(days=1)]
        # the perpetual with the most monthly files, and its months
        pm = max(r['perp_months'].items(), key=lambda kv: (len(kv[1]), kv[0]))
        for q in range(len(bounds) - 1):
            part = df[(df.index >= bounds[q]) & (df.index < bounds[q + 1])].reindex(DAYS)
            if part['close'].notna().sum() < 360:
                continue
            syms.append(s if q == len(bounds) - 2 else f'{s}@to{(bounds[q + 1] - pd.Timedelta(days=1)).date()}')
            closes.append(part['close'].values)
            vols.append(part['qvol'].values)
            perps.append((pm[0], pm[1]))
            ranges.append((bounds[q], bounds[q + 1]))
    return syms, np.column_stack(closes), np.column_stack(vols), perps, cuts, ranges


def cmd_spot():
    syms, spot, qvol, perps, cuts, _ = build_spot()
    me = month_ends(DAYS)
    months = sorted(me)
    perp_first_month = [p[1][0] if p[1] else '9999-99' for p in perps]
    # Approximate perp availability by month (exact days are checked after the download).
    need = {}
    for k in range(12, len(months)):
        f_end = me[months[k - 1]]
        f_start = me[months[k - 13]] + 1 if k >= 13 else 0
        avail = np.array([0 if pf <= months[k - 1] else 10 ** 9 for pf in perp_first_month])
        top = crypto_universe(spot, qvol, avail, f_start, f_end)
        span = months[k - 1:k + 6]
        for j in top:
            p, pm = perps[j]
            need.setdefault(p, set()).update(m for m in span if m in pm)
    need = {p: sorted(v) for p, v in need.items()}
    json.dump(need, open(raw_dir('binance_listing') + 'perp_needed.json', 'w'))
    print('coins', len(syms), 'redenomination cuts', cuts)
    print('perps needed', len(need), 'files', 2 * sum(len(v) for v in need.values()))


def perp_frames(p):
    rows = []
    d = raw_dir('binance_perp') + p + '/'
    if os.path.isdir(d):
        for f in sorted(os.listdir(d)):
            rows += rows_from_zip(d + f)
    k = kline_frame(rows).reindex(DAYS)
    fr = []
    d = raw_dir('binance_funding') + p + '/'
    if os.path.isdir(d):
        for f in sorted(os.listdir(d)):
            fr += rows_from_zip(d + f)
    fund = pd.Series(0.0, index=DAYS)
    n = pd.Series(0, index=DAYS)
    for r in fr:
        day = to_day(r[0])
        if day in fund.index:
            fund[day] += float(r[2])
            n[day] += 1
    return k['close'].values, fund.values, n.values


def cmd_full():
    syms, spot, qvol, perps, cuts, ranges = build_spot()
    need = json.load(open(raw_dir('binance_listing') + 'perp_needed.json'))
    N = len(syms)
    perp = np.full_like(spot, np.nan)
    fund = np.zeros_like(spot)
    nfund = np.zeros(spot.shape, int)
    perp_first = np.full(N, 10 ** 9)
    for j, (p, _) in enumerate(perps):
        if p not in need:
            continue
        c, f, n = perp_frames(p)
        inside = (DAYS >= ranges[j][0]) & (DAYS < ranges[j][1])  # the perp only within the spot asset's range
        perp[:, j] = np.where(inside, c, np.nan)
        fund[:, j], nfund[:, j] = np.where(inside, f, 0.0), np.where(inside, n, 0)
        nz = np.where(~np.isnan(c))[0]
        if len(nz):
            perp_first[j] = nz[0]
    me = month_ends(DAYS)
    months = sorted(me)
    missing = {}
    for k in range(12, len(months)):
        f_end = me[months[k - 1]]
        f_start = me[months[k - 13]] + 1 if k >= 13 else 0
        avail = np.array([0 if (pm[1] and pm[1][0] <= months[k - 1]) else 10 ** 9 for pm in perps])
        top = crypto_universe(spot, qvol, avail, f_start, f_end)
        for j in top:
            if perps[j][0] not in need:
                missing.setdefault(perps[j][0], []).append(months[k])
    stats = {'coins_with_spot': N, 'redenomination_cuts': cuts, 'perps_downloaded': len(need),
             'perps_needed_but_missing': missing,
             'funding_days_with_events': int((nfund > 0).sum()),
             'perp_days': int((~np.isnan(perp)).sum())}
    np.savez_compressed(raw_dir('panel') + 'crypto.npz', days=DAYS.values.astype('datetime64[D]'),
                        syms=np.array(syms), perp_syms=np.array([p for p, _ in perps]), spot=spot, qvol=qvol,
                        perp=perp, fund=fund, perp_first=perp_first)
    json.dump(stats, open(HERE + 'crypto_prep_stats.json', 'w'), indent=1)
    print(json.dumps(stats)[:2000])


if __name__ == '__main__':
    {'spot': cmd_spot, 'full': cmd_full}[sys.argv[1]]()
