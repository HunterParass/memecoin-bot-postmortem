"""Yahoo daily prices for 13D targets that Nasdaq does not serve (PLAN.md section 2).

Usage: fetch_yahoo.py SYMBOLS_FILE [--until HH:MM]  (UTC cut-off; symbols in a seeded random order)
Each symbol -> <scratch>/yahoo/<SYM>.npz (date YYYYMMDD, open, close, volume: Yahoo's split-adjusted close, no
dividends, like Nasdaq's) and a line in <scratch>/yahoo/meta.jsonl (status, currency, exchange, instrument type).
One request per symbol, at least 4 s apart; after a 429 it waits 5 minutes (then 10), changing nothing else.
"""
import argparse
import datetime as dt
import json
import os
import random
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script's folder
import common  # noqa: E402

URL = 'https://query1.finance.yahoo.com/v8/finance/chart/{s}?period1=1072915200&period2=1796083200&interval=1d'


def one(sym):
    code, body = common.get(URL.format(s=sym), 'yahoo', 4.0, tries=3, wait_429=300)
    rec = {'symbol': sym, 'code': code, 'n': 0}
    if code != 200:
        return rec, None
    try:
        res = (json.loads(body).get('chart') or {}).get('result') or []
    except ValueError:
        rec['code'] = 'badjson'
        return rec, None
    if not res:
        return rec, None
    r = res[0]
    m = r.get('meta') or {}
    rec.update(currency=m.get('currency'), exchange=m.get('exchangeName'), itype=m.get('instrumentType'),
               name=m.get('longName') or m.get('shortName'))
    ts = r.get('timestamp') or []
    q = ((r.get('indicators') or {}).get('quote') or [{}])[0]
    rows = []
    for i, t in enumerate(ts):
        c = (q.get('close') or [None] * len(ts))[i]
        if c is None:
            continue
        d = dt.datetime.utcfromtimestamp(t + (m.get('gmtoffset') or 0))
        o = (q.get('open') or [None] * len(ts))[i]
        v = (q.get('volume') or [None] * len(ts))[i]
        rows.append((d.year * 10000 + d.month * 100 + d.day, np.nan if o is None else o, c,
                     np.nan if v is None else v))
    if not rows:
        return rec, None
    rows.sort()
    a = np.array(rows, dtype=np.float64)
    arr = {'date': a[:, 0].astype(np.int32), 'open': a[:, 1], 'close': a[:, 2], 'volume': a[:, 3]}
    rec.update(n=len(rows), first=int(arr['date'][0]), last=int(arr['date'][-1]))
    return rec, arr


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('symbols')
    ap.add_argument('--until', default='')
    a = ap.parse_args()
    mpath = common.raw('yahoo', 'meta.jsonl')
    done = set()
    if os.path.exists(mpath):
        done = {json.loads(x)['symbol'] for x in open(mpath)}
    syms = sorted({s.strip().upper() for s in open(a.symbols) if s.strip()} - done)
    random.Random(common.SEED).shuffle(syms)
    print('to fetch', len(syms), flush=True)
    fails = 0
    with open(mpath, 'a') as mf:
        for k, s in enumerate(syms):
            if a.until and dt.datetime.utcnow().strftime('%H:%M') >= a.until:
                print('cut-off reached', flush=True)
                break
            rec, arr = one(s)
            if rec['code'] is None or rec['code'] == 429:
                fails += 1
                if fails >= 3:
                    print('stopping: 3 symbols refused in a row', flush=True)
                    break
                continue
            fails = 0
            if arr is not None:
                np.savez_compressed(common.raw('yahoo', s + '.npz'), **arr)
            mf.write(json.dumps(rec) + '\n')
            mf.flush()
            if k % 100 == 0:
                print(dt.datetime.utcnow().isoformat(), k, len(syms), flush=True)
    print('done', flush=True)


if __name__ == '__main__':
    main()
