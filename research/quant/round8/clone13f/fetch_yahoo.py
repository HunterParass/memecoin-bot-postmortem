"""Step 5: daily prices from Yahoo's public chart API (gzipped JSON in scratch yahoo/).

Tickers: every basket stock (baskets.csv.gz), the S&P 500 members since 2012 with a reviewed ticker (round 8's
earnings-drift list), and the benchmarks. Writes nothing to the repo.
"""
import csv
import datetime as dt
import gzip
import os
import sys
import urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402
import net  # noqa: E402

sys.path.insert(0, common.HERE + '../pead/')
import mapping  # noqa: E402

P1, P2 = 1322697600, 1796083200  # 2011-12-01 .. 2026-12-01 UTC
BENCH = ['SPY', '^IRX', 'GURU', 'GVIP', 'RSP', 'BRK-B', 'BTC-USD', 'SOL-USD']


def sp_tickers():
    """Usable S&P 500 tickers that were members on some day since 2012 (or are current members)."""
    seen = set()
    with gzip.open(common.HERE + '../pead/members.csv.gz', 'rt') as f:
        for r in csv.DictReader(f):
            if r['date'] >= '2011-06-01':
                seen |= set(r['tickers'].split(','))
    uni = {r['ticker']: r for r in csv.DictReader(open(common.HERE + '../pead/universe_tickers.csv'))}
    out = []
    for r in mapping.usable():
        t = r['ticker']
        if t in seen or uni.get(t, {}).get('is_current') == '1':
            out.append(t.replace('.', '-'))
    return out


def basket_tickers():
    if not os.path.exists(common.HERE + 'baskets.csv.gz'):  # first pass: benchmarks and S&P 500 only
        return []
    with gzip.open(common.HERE + 'baskets.csv.gz', 'rt') as f:
        rows = list(csv.DictReader(f))
    ticks = {t for r in rows for t in [r['ticker']] + r['alt_tickers'].split('|') if t}
    return sorted(ticks | {common.RENAME[t] for t in ticks if t in common.RENAME})


def main():
    os.makedirs(common.S + 'yahoo', exist_ok=True)
    ticks = list(dict.fromkeys(BENCH + basket_tickers() + sp_tickers()))
    print(len(ticks), 'tickers', flush=True)
    status = {}
    for n, t in enumerate(ticks):
        url = (f'https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(t)}?period1={P1}&period2={P2}'
               '&interval=1d&events=div%2Csplit&includeAdjustedClose=true')
        code = net.get_gz(url, common.S + f'yahoo/{t}.json.gz', min_gap=1.5)
        status[t] = code
        if code not in (200, -1):
            print('yahoo', t, code, flush=True)
        if n % 100 == 0:
            print(n, t, dt.datetime.now(dt.timezone.utc).strftime('%H:%M'), flush=True)
    with open(common.S + 'yahoo/_status.csv', 'w', newline='') as f:
        w = csv.writer(f)
        w.writerow(['symbol', 'http'])
        w.writerows(sorted(status.items()))
    print('done', sum(v in (200, -1) for v in status.values()), 'of', len(status))


if __name__ == '__main__':
    main()
