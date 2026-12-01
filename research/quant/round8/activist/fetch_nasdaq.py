"""Nasdaq daily price series (split-adjusted open/close and volume, no dividends) from 2004 for a list of symbols.

Usage: fetch_nasdaq.py SYMBOLS_FILE [--etf SPY]  (PLAN.md section 2)
Each symbol -> <scratch>/nasdaq/<SYM>.npz (date YYYYMMDD, open, close, volume) and a line in <scratch>/nasdaq/meta.jsonl.
Symbols already in meta.jsonl are skipped. Request starts are at least 2 s apart (two run at once because a reply
takes a few seconds to build). Also: fetch_nasdaq.py --dividends SPY -> <scratch>/nasdaq/SPY_div.json.
"""
import argparse
import datetime as dt
import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script's folder
import common  # noqa: E402

URL = 'https://api.nasdaq.com/api/quote/{s}/chart?assetclass={cls}&fromdate=2004-01-01&todate=2026-11-30'
GAP = 2.0


def num(s):
    try:
        return float(str(s).replace('$', '').replace(',', '').strip())
    except (TypeError, ValueError):
        return np.nan


def ymd(s):
    try:
        m, d, y = (int(x) for x in str(s).strip().split('/'))
        return y * 10000 + m * 100 + d
    except ValueError:
        return None


def one(sym, cls):
    code, body = common.get(URL.format(s=sym.replace('/', '%2F'), cls=cls), 'nasdaq', GAP, tries=3, wait_429=300,
                            accept='application/json', timeout=120)
    rec = {'symbol': sym, 'cls': cls, 'code': code, 'n': 0}
    if code != 200:
        return rec, None
    try:
        d = json.loads(body).get('data') or {}
    except ValueError:
        rec['code'] = 'badjson'
        return rec, None
    rec['company'] = d.get('company')
    rec['exchange'] = d.get('exchange')
    rows = []
    for p in d.get('chart') or []:
        z = p.get('z') or {}
        day = ymd(z.get('dateTime'))
        c = num(z.get('close'))
        if day is None or not np.isfinite(c):
            continue
        rows.append((day, num(z.get('open')), c, num(z.get('volume'))))
    if not rows:
        return rec, None
    rows.sort()
    a = np.array(rows, dtype=np.float64)
    arr = {'date': a[:, 0].astype(np.int32), 'open': a[:, 1], 'close': a[:, 2], 'volume': a[:, 3]}
    rec.update(n=len(rows), first=int(arr['date'][0]), last=int(arr['date'][-1]))
    return rec, arr


def dividends(sym):
    url = f'https://api.nasdaq.com/api/quote/{sym}/dividends?assetclass=etf'
    code, body = common.get(url, 'nasdaq', GAP, accept='application/json')
    print(sym, 'dividends', code)
    if code == 200:
        open(common.raw('nasdaq', f'{sym}_div.json'), 'wb').write(body)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('symbols', nargs='?')
    ap.add_argument('--etf', default='')
    ap.add_argument('--dividends', default='')
    a = ap.parse_args()
    if a.dividends:
        dividends(a.dividends)
        return
    etf = set(x for x in a.etf.split(',') if x)
    mpath = common.raw('nasdaq', 'meta.jsonl')
    done = set()
    if os.path.exists(mpath):
        done = {json.loads(x)['symbol'] for x in open(mpath)}
    syms = []
    for s in open(a.symbols):
        s = s.strip().upper()
        if s and s not in done and s not in syms:
            syms.append(s)
    print(dt.datetime.utcnow().isoformat(), 'to fetch', len(syms), flush=True)
    n = [0, 0]
    with open(mpath, 'a') as mf, ThreadPoolExecutor(2) as ex:
        for k, (rec, arr) in enumerate(ex.map(lambda s: one(s, 'etf' if s in etf else 'stocks'), syms)):
            if arr is not None:
                np.savez_compressed(common.raw('nasdaq', rec['symbol'].replace('/', '_') + '.npz'), **arr)
                n[0] += 1
            else:
                n[1] += 1
            mf.write(json.dumps(rec) + '\n')
            mf.flush()
            if k % 200 == 0:
                print(dt.datetime.utcnow().isoformat(), k, len(syms), 'ok', n[0], 'none', n[1], flush=True)
    print('done ok', n[0], 'none', n[1], flush=True)


if __name__ == '__main__':
    main()
