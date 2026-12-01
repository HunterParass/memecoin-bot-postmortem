"""Daily prices from Nasdaq's public chart API (split-adjusted open/close and volume, Jan 2004 - Nov 30, 2026), one
request per symbol, at least 2 s apart (PLAN.md section 2). Each reply is cut to date, open, close, volume and saved
gzipped as <scratch>/nasdaq/<SYM>.csv.gz; <scratch>/nasdaq/_meta.jsonl keeps the status, company and exchange.

Usage: python -I fetch_prices.py <symbols file: one "SYMBOL,assetclass" per line>"""
import gzip
import json
import os
import sys
import urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402


def mdy(s):
    m, d, y = s.split('/')
    return f'{int(y):04d}-{int(m):02d}-{int(d):02d}'


def num(s):
    try:
        return float(str(s).replace(',', '').replace('$', ''))
    except ValueError:
        return None


def fetch(sym, cls):
    fn = sym.replace('/', '.')
    out = common.raw('nasdaq', fn + '.csv.gz')
    if os.path.exists(out):
        return 'have'
    url = (f'https://api.nasdaq.com/api/quote/{urllib.parse.quote(sym, safe="")}/chart?assetclass={cls}'
           '&fromdate=2004-01-01&todate=2026-11-30')
    code, body = common.get(url, gap=2.0, host='nasdaq', timeout=90)
    meta = {'symbol': sym, 'class': cls, 'http': code}
    rows = []
    if code == 200:
        try:
            d = json.loads(body)
            dd = d.get('data') or {}
            meta.update({'company': dd.get('company'), 'exchange': dd.get('exchange')})
            for p in dd.get('chart') or []:
                z = p.get('z') or {}
                c = num(z.get('close'))
                if c is None or c <= 0:
                    continue
                rows.append((mdy(z['dateTime']), num(z.get('open')), c, num(z.get('volume'))))
        except (ValueError, KeyError) as e:
            meta['error'] = str(e)[:100]
    meta['n'] = len(rows)
    meta['first'] = rows[0][0] if rows else ''
    meta['last'] = rows[-1][0] if rows else ''
    if rows:
        with gzip.open(out + '.part', 'wt') as f:
            f.write('date,open,close,volume\n')
            for r in rows:
                f.write(','.join('' if v is None else str(v) for v in r) + '\n')
        os.replace(out + '.part', out)
    with open(common.raw('nasdaq', '_meta.jsonl'), 'a') as f:
        f.write(json.dumps(meta) + '\n')
    return code


def main():
    todo = [ln.strip().split(',') for ln in open(sys.argv[1]) if ln.strip()]
    for k, (sym, cls) in enumerate(todo):
        st = fetch(sym, cls)
        if k % 50 == 0 or st not in (200, 'have'):
            print(k, len(todo), sym, st, flush=True)
    print('done', flush=True)


if __name__ == '__main__':
    main()
