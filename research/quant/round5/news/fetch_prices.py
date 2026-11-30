"""Binance spot 1-second candles for the months the events and their nulls need -> a compact store.

For each (pair, month) needed: a new empty folder, one download from data.binance.vision (public, keyless), the
zip read here (nothing in it is run), one compressed .npz written to the store (the close and the trade count of
every second of the month), and the download deleted. Months already in the store are skipped. One request at a time,
at least 1.5 s apart.

    python -I fetch_prices.py --posts posts.csv --work <scratch>/dl --store <scratch>/store [--dry-run]
"""
import argparse
import os
import shutil
import subprocess
import sys
import time
import zipfile

import numpy as np
import pandas as pd

BASE = 'https://data.binance.vision/data/spot/monthly/klines/{pair}/1s/{pair}-1s-{ym}.zip'
NULL_SPAN = pd.Timedelta(days=28) + pd.Timedelta(hours=3)


def months_needed(posts):
    e = posts[(posts.event == 1) & (posts.priceable == 1)]
    need = set()
    for pair, ts in zip(e.pair, pd.to_datetime(e.ts_ms, unit='ms', utc=True)):
        for m in pd.period_range((ts - NULL_SPAN).tz_localize(None), (ts + NULL_SPAN).tz_localize(None), freq='M'):
            need.add((pair, str(m)))
    return sorted(need)


def month_bounds(ym):
    start = pd.Timestamp(ym + '-01', tz='UTC')
    end = start + pd.offsets.MonthBegin(1)
    return int(start.timestamp()), int(end.timestamp())


def read_zip(path, ym):
    s0, s1 = month_bounds(ym)
    n_sec = s1 - s0
    z = zipfile.ZipFile(path)
    name = z.namelist()[0]
    with z.open(name) as f:
        d = pd.read_csv(f, header=None, usecols=[0, 4, 8], dtype={0: 'int64', 4: 'float64', 8: 'int64'})
    ot = d[0].to_numpy()
    unit = 1_000_000 if ot[0] > 1e14 else 1000  # Binance spot files switched to microseconds in 2025
    sec = ot // unit - s0
    ok = (sec >= 0) & (sec < n_sec)
    close = np.full(n_sec, np.nan)
    cnt = np.zeros(n_sec, np.uint16)
    close[sec[ok]] = d[4].to_numpy()[ok]
    cnt[sec[ok]] = np.minimum(d[8].to_numpy()[ok], 65535)
    missing = int(n_sec - ok.sum())
    # carry the last close over missing rows (they count as seconds without trades)
    idx = np.where(~np.isnan(close), np.arange(n_sec), 0)
    np.maximum.accumulate(idx, out=idx)
    close = close[idx]
    return dict(s0=np.int64(s0), close=close.astype(np.float32), n=cnt), missing


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--posts', required=True)
    ap.add_argument('--work', required=True)
    ap.add_argument('--store', required=True)
    ap.add_argument('--dry-run', action='store_true')
    a = ap.parse_args()
    posts = pd.read_csv(a.posts)
    need = months_needed(posts)
    print(len(need), 'pair-months needed:', ', '.join(f'{p} {m}' for p, m in need))
    if a.dry_run:
        return
    os.makedirs(a.store, exist_ok=True)
    log = []
    for pair, ym in need:
        out = os.path.join(a.store, f'{pair}_{ym}.npz')
        if os.path.exists(out):
            continue
        folder = os.path.join(a.work, f'dl_{pair}_{ym}')
        if os.path.exists(folder):
            shutil.rmtree(folder)
        os.makedirs(folder)
        zpath = os.path.join(folder, 'k.zip')
        url = BASE.format(pair=pair, ym=ym)
        t0 = time.time()
        r = subprocess.run(['curl', '-s', '-f', '--max-time', '900', '-o', zpath, url])
        if r.returncode != 0 or not os.path.exists(zpath):
            print('  missing', pair, ym, 'curl', r.returncode, flush=True)
            log.append((pair, ym, 'missing', 0, 0))
            shutil.rmtree(folder)
            time.sleep(1.5)
            continue
        size = os.path.getsize(zpath)
        arr, missing = read_zip(zpath, ym)
        np.savez_compressed(out, **arr)
        shutil.rmtree(folder)
        log.append((pair, ym, 'ok', size, missing))
        print(f'  {pair} {ym}: {size / 1e6:.0f} MB in {time.time() - t0:.0f} s, missing rows {missing}', flush=True)
        time.sleep(1.5)
    pd.DataFrame(log, columns=['pair', 'month', 'status', 'zip_bytes', 'missing_rows']).to_csv(
        os.path.join(a.store, 'fetch_log.csv'), mode='a', index=False, header=not os.path.exists(
            os.path.join(a.store, 'fetch_log.csv')))


if __name__ == '__main__':
    sys.exit(main())
