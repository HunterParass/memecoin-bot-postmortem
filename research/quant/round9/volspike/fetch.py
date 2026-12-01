"""Download the public, keyless inputs (PLAN.md section 2) into R9VOLSPIKE_RAW, one new folder per source.

  python -I fetch.py meta        Binance exchangeInfo + data.binance.vision symbol listing (names only, no prices)
  python -I fetch.py klines      Binance daily spot candles for every kept USDT pair (data-api.binance.vision)
  python -I fetch.py crosscheck  one random month of data.binance.vision monthly zips for 20 random kept pairs
  python -I fetch.py treasury    US Treasury daily bill rates, one file a year 2003-2026
  python -I fetch.py nasdaq      Nasdaq chart endpoint, one request per used S&P 500 ticker plus SPY (>= 2 s apart)
  python -I fetch.py yahoo       Yahoo chart API, only for names Nasdaq lacks (one request each; 429 -> wait 5 min)

Resumable: files already on disk are skipped. Writes nothing to the repository.
"""
import csv
import io
import json
import random
import re
import sys
import urllib.parse
import zipfile
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # -I leaves the script's folder off the path
import common  # noqa: E402
import universe  # noqa: E402

RAW = common.RAW
API = 'https://data-api.binance.vision/api/v3'
S3 = 'https://s3-ap-northeast-1.amazonaws.com/data.binance.vision'
VISION = 'https://data.binance.vision'
T0 = int(datetime(2017, 7, 1, tzinfo=timezone.utc).timestamp() * 1000)
T_BLIND = int(datetime(2026, 10, 17, tzinfo=timezone.utc).timestamp() * 1000)
T1 = int(datetime(2026, 11, 30, tzinfo=timezone.utc).timestamp() * 1000)  # last candle used: Nov 29, 2026


def meta():
    d = RAW / 'binance_meta'
    d.mkdir(parents=True, exist_ok=True)
    print('exchangeInfo', common.get(f'{API}/exchangeInfo', d / 'exchangeinfo.json', gap=1.0))
    marker, n = '', 0
    while True:
        url = f'{S3}?delimiter=/&prefix=data/spot/monthly/klines/' + (f'&marker={marker}' if marker else '')
        p = d / f's3_list_{n:02d}.xml'
        print('s3 listing', n, common.get(url, p, gap=1.0))
        x = p.read_text()
        prefixes = re.findall(r'<Prefix>(data/spot/monthly/klines/[^<]+/)</Prefix>', x)
        if '<IsTruncated>true</IsTruncated>' not in x or not prefixes:
            break
        marker = prefixes[-1]
        n += 1


def klines():
    """Daily candles from Jul 2017 (or the pair's start) to Nov 29, 2026. The first request ends on Oct 16, 2026:
    a pair with no candle by then started on or after the blinding cutoff and is never fetched further."""
    d = RAW / 'binance_klines'
    d.mkdir(parents=True, exist_ok=True)
    kept = universe.kept_pairs()
    for i, sym in enumerate(sorted(kept)):
        f = d / f'{sym}.json'
        if f.exists():
            continue
        rows, t, first = [], T0, True
        while t < T1:
            end = T_BLIND - 1 if first else T1 - 1
            p = d / f'{sym}.part.json'
            url = (f'{API}/klines?symbol={urllib.parse.quote(sym)}&interval=1d&startTime={t}&endTime={end}'
                   '&limit=1000')
            code = common.get(url, p, gap=0.7)
            if code != 200:
                print('klines', sym, code, flush=True)
                break
            k = json.loads(p.read_text())
            p.unlink()
            if not k:
                if first:
                    break  # started on/after the cutoff (or never traded): left out
                if t < T_BLIND:  # no candle between t and the cutoff: continue from the cutoff
                    t, first = T_BLIND, False
                    continue
                break
            rows += k
            t = k[-1][0] + 86_400_000
            if first and len(k) < 1000:
                t, first = max(t, T_BLIND), False
        f.write_text(json.dumps(rows))
        if i % 50 == 0:
            print(i, sym, len(rows), flush=True)


def crosscheck(n=20, seed=common.SEED):
    """One random month of data.binance.vision's monthly 1d zip for n random downloaded pairs."""
    d = RAW / 'vision_crosscheck'
    d.mkdir(parents=True, exist_ok=True)
    rng = random.Random(seed)
    have = sorted(p.stem for p in (RAW / 'binance_klines').glob('*.json') if not p.stem.endswith('.part'))
    for sym in rng.sample(have, n):
        rows = json.loads((RAW / 'binance_klines' / f'{sym}.json').read_text())
        months = sorted({datetime.fromtimestamp(r[0] / 1000, tz=timezone.utc).strftime('%Y-%m') for r in rows}
                        - {'2026-11'})
        if not months:
            continue
        m = rng.choice(months)
        code = common.get(f'{VISION}/data/spot/monthly/klines/{sym}/1d/{sym}-1d-{m}.zip', d / f'{sym}-1d-{m}.zip',
                          gap=1.0)
        print('crosscheck', sym, m, code, flush=True)


def read_zip_rows(path):
    z = zipfile.ZipFile(path)
    return [r for r in csv.reader(io.StringIO(z.read(z.namelist()[0]).decode())) if r and r[0].isdigit()]


def treasury():
    d = RAW / 'treasury'
    d.mkdir(parents=True, exist_ok=True)
    for y in range(2003, 2027):
        url = ('https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/'
               f'{y}/all?type=daily_treasury_bill_rates&field_tdr_date_value={y}&page&_format=csv')
        print('treasury', y, common.get(url, d / f'{y}.csv', gap=2.0), flush=True)


def nasdaq_symbols():
    return [('SPY', 'etf')] + [(r['ticker'].replace('.', '/'), 'stocks') for r in common.usable_tickers()]


def nasdaq():
    d = RAW / 'nasdaq_chart'
    d.mkdir(parents=True, exist_ok=True)
    status = {}
    for n, (t, cls) in enumerate(dict.fromkeys(nasdaq_symbols())):
        url = (f'https://api.nasdaq.com/api/quote/{urllib.parse.quote(t, safe="")}/chart?assetclass={cls}'
               '&fromdate=2003-01-01&todate=2026-11-30')
        code = common.get(url, d / (t.replace('/', '.') + '.json'), gap=2.0)
        status[t] = code
        if code not in (200, -1):
            print('nasdaq', t, code, flush=True)
        if n % 50 == 0:
            print(n, t, flush=True)
    with open(d / '_status.csv', 'a', newline='') as f:
        csv.writer(f).writerows(sorted(status.items()))


def yahoo():
    """Only for used tickers whose Nasdaq file is missing or empty (list written by prepare.py stocks)."""
    d = RAW / 'yahoo_chart'
    d.mkdir(parents=True, exist_ok=True)
    need = RAW / 'nasdaq_missing.txt'
    if not need.exists():
        print('run prepare.py stocks first')
        return
    import time
    for t in need.read_text().split():
        url = (f'https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(t.replace(".", "-"))}'
               '?period1=1041379200&period2=1796083200&interval=1d&events=split')
        code = common.get(url, d / f'{t}.json', gap=3.0, tries=1)  # one request per symbol
        print('yahoo', t, code, flush=True)
        if code == 429:  # the brief: wait 5 minutes after any 429
            time.sleep(300)


if __name__ == '__main__':
    for w in sys.argv[1:]:
        globals()[w]()
