"""Download the public, keyless inputs (PLAN.md section 2) into the scratch folder, one new folder per source.

Usage: python -I fetch.py nasdaq | sec | treasury | yahoo | binance
  nasdaq   one chart request per used ticker (~606) plus SPY and RSP, 2 s apart (~22 min)
  sec      one XBRL company-facts file per CIK (~602); only the kept tags are saved, the rest deleted at once
  treasury one Treasury bill-rate CSV a year, 2009-2026
  yahoo    after nasdaq: tickers Nasdaq does not serve (members since 2012) plus SPY and RSP, one request each
  binance  BTCUSDT and SOLUSDT monthly candles (context)
Writes nothing to the repo."""
import csv
import gzip
import json
import os
import sys
import urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402

S = common.S
KEEP = {('us-gaap', 'WeightedAverageNumberOfSharesOutstandingBasic'),
        ('us-gaap', 'WeightedAverageNumberOfShareOutstandingBasicAndDiluted'),
        ('dei', 'EntityCommonStockSharesOutstanding'),
        ('us-gaap', 'CommonStockSharesOutstanding'),
        ('us-gaap', 'PaymentsOfDividendsCommonStock'),
        ('us-gaap', 'PaymentsOfDividends')}


def nasdaq():
    d = S + 'nasdaq_chart/'
    os.makedirs(d, exist_ok=True)
    ticks = [('SPY', 'etf'), ('RSP', 'etf')] + [(r['ticker'].replace('.', '/'), 'stocks')
                                               for r in common.usable_tickers()]
    status = {}
    for n, (t, cls) in enumerate(dict.fromkeys(ticks)):
        url = (f'https://api.nasdaq.com/api/quote/{urllib.parse.quote(t, safe="")}/chart?assetclass={cls}'
               '&fromdate=2008-01-01&todate=2026-11-30')
        code = common.get_gz(url, d + t.replace('/', '.') + '.json.gz', min_gap=2.0, host='nasdaq')
        status[t] = code
        if code not in (200, -1):
            print('nasdaq', t, code, flush=True)
        if n % 50 == 0:
            print(n, t, flush=True)
    with open(d + '_status.csv', 'w', newline='') as f:
        w = csv.writer(f)
        w.writerow(['symbol', 'http'])
        w.writerows(sorted(status.items()))
    print('nasdaq done', sum(v in (200, -1) for v in status.values()), 'of', len(status), flush=True)


def sec():
    raw = S + 'sec_raw/'
    out = S + 'sec_facts/'
    os.makedirs(raw, exist_ok=True)
    os.makedirs(out, exist_ok=True)
    ciks = sorted({r['cik'] for r in common.usable_tickers()})
    bad = []
    for n, cik in enumerate(ciks):
        dest = out + f'{cik}.csv.gz'
        if os.path.exists(dest):
            continue
        p = raw + f'CIK{cik}.json'
        code = common.get(f'https://data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json', p, min_gap=0.5, host='sec',
                          wait_429=120)
        rows = []
        if code in (200, -1):
            try:
                j = json.load(open(p))
                for ns, tags in j.get('facts', {}).items():
                    for tag, body in tags.items():
                        if (ns, tag) not in KEEP:
                            continue
                        for unit, facts in body.get('units', {}).items():
                            for f in facts:
                                rows.append([cik, ns, tag, unit, f.get('start', ''), f.get('end', ''), f.get('val', ''),
                                             f.get('filed', ''), f.get('form', ''), f.get('accn', ''),
                                             f.get('fy', ''), f.get('fp', ''), f.get('frame', '')])
            except Exception as e:  # noqa: BLE001 - a broken file is counted, not fatal
                bad.append((cik, 'parse', str(e)[:80]))
            os.remove(p)
        else:
            bad.append((cik, 'http', code))
        with gzip.open(dest + '.part', 'wt', newline='') as f:
            w = csv.writer(f)
            w.writerow(['cik', 'ns', 'tag', 'unit', 'start', 'end', 'val', 'filed', 'form', 'accn', 'fy', 'fp',
                        'frame'])
            w.writerows(rows)
        os.replace(dest + '.part', dest)
        if n % 50 == 0:
            print(n, cik, len(rows), flush=True)
    with open(out + '_bad.json', 'w') as f:
        json.dump(bad, f)
    print('sec done', len(ciks), 'bad', len(bad), flush=True)


def treasury():
    d = S + 'treasury/'
    os.makedirs(d, exist_ok=True)
    for y in range(2009, 2027):
        url = ('https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/'
               f'{y}/all?type=daily_treasury_bill_rates&field_tdr_date_value={y}&page&_format=csv')
        print('treasury', y, common.get(url, d + f'{y}.csv', min_gap=1.5, host='treasury'), flush=True)


def nasdaq_has(sym):
    p = S + f'nasdaq_chart/{sym}.json.gz'
    if not os.path.exists(p):
        return False
    try:
        rows = json.load(gzip.open(p))['data']['chart']
    except Exception:  # noqa: BLE001
        return False
    return bool(rows) and len(rows) > 20


def yahoo():
    d = S + 'yahoo/'
    os.makedirs(d, exist_ok=True)
    want = ['SPY', 'RSP'] + sorted({r['ticker'] for r in common.usable_tickers()
                                    if not nasdaq_has(r['ticker'])})
    print('yahoo symbols', len(want), flush=True)
    status = {}
    for t in want:
        ys = t.replace('.', '-')
        url = (f'https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(ys)}?period1=1199145600'
               '&period2=1796083200&interval=1d&events=div,split')
        status[t] = common.get(url, d + f'{t}.json', min_gap=2.5, tries=3, wait_429=300, host='yahoo')
        print('yahoo', t, status[t], flush=True)
    with open(d + '_status.csv', 'w', newline='') as f:
        w = csv.writer(f)
        w.writerow(['symbol', 'http'])
        w.writerows(sorted(status.items()))


def binance():
    d = S + 'binance/'
    os.makedirs(d, exist_ok=True)
    for sym in ('BTCUSDT', 'SOLUSDT'):
        url = (f'https://data-api.binance.vision/api/v3/klines?symbol={sym}&interval=1M&startTime=1609459200000'
               '&limit=100')
        print('binance', sym, common.get(url, d + f'{sym}.json', min_gap=2, host='binance'), flush=True)


if __name__ == '__main__':
    for w in sys.argv[1:]:
        globals()[w]()
