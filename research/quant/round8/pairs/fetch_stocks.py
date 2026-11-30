"""Stock downloads (public, keyless, gentle). Raw files go to the scratch folder, one folder per source.

  python -I fetch_stocks.py lists   # Wikipedia's S&P 500 pages (names, changes) and Ken French's SIC -> FF12 file
  python -I fetch_stocks.py yahoo   # Yahoo daily prices for every S&P 500 member ticker since Dec 1998 + SPY etc.
"""
import csv
import gzip
import os
import subprocess
import sys
import urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import PEAD, curl, get, raw_dir  # noqa: E402

P1, P2 = 915148800, 1796083200  # 1999-01-01 .. 2026-12-01 UTC
EXTRA = ['SPY', '^IRX', 'BTC-USD', 'SOL-USD', 'ETH-USD']
LISTS = {
    ('wiki', 'sp500_raw.wiki'): 'https://en.wikipedia.org/w/index.php?title=List_of_S%26P_500_companies&action=raw',
    ('wiki', 'hist_raw.wiki'):
        'https://en.wikipedia.org/w/index.php?title=Historical_components_of_the_S%26P_500&action=raw',
    ('french', 'Siccodes12.zip'): 'https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/Siccodes12.zip',
}


def member_tickers(since='1998-12-01'):
    """Every ticker in the point-in-time membership list on or after `since`."""
    out = set()
    for d, t in csv.reader(gzip.open(PEAD + 'members.csv.gz', 'rt')):
        if d != 'date' and d >= since:
            out |= set(t.split(','))
    return out


def cmd_lists():
    for (src, name), url in LISTS.items():
        p = raw_dir(src) + name
        if not os.path.exists(p):
            b = get(url)
            open(p, 'wb').write(b)
        print(src, name, os.path.getsize(p))
    subprocess.run(['unzip', '-o', '-q', raw_dir('french') + 'Siccodes12.zip', '-d', raw_dir('french')], check=True)


def cmd_yahoo():
    d = raw_dir('yahoo')
    sys.path.insert(0, PEAD)
    import mapping as pead_mapping
    used = sorted({r['ticker'] for r in pead_mapping.usable()})  # the PEAD study's reviewed tickers first
    # Then the tickers it doesn't cover, most likely to have Yahoo data first (Yahoo rate-limited this machine).
    # Left out: tickers the PEAD study found reused by another company (their Yahoo history is the wrong firm).
    grp = {r['ticker']: r['name_check'] for r in csv.DictReader(open(PEAD + 'ticker_cik.csv'))}
    order = {'pre2004': 0, 'not_listed': 1, 'no_sec_match': 2}
    rest = sorted((t for t in member_tickers() - set(used) if grp.get(t, 'pre2004') in order),
                  key=lambda t: (order[grp.get(t, 'pre2004')], t))
    ticks = list(dict.fromkeys(EXTRA + [t.replace('.', '-') for t in used + rest]))
    status = {}
    for n, t in enumerate(ticks):
        p = d + t + '.json.gz'
        if os.path.exists(p) or os.path.exists(p[:-8] + '.none'):
            status[t] = 'have'
            continue
        url = (f'https://query2.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(t)}?period1={P1}&period2={P2}'
               '&interval=1d&events=div%2Csplit&includeAdjustedClose=true')
        code, b = curl(url)
        if code != 200:
            status[t] = f'http{code}'
            if code in (404, 400):
                open(p[:-8] + '.none', 'w').close()
            continue
        with gzip.open(p + '.part', 'wb') as f:
            f.write(b)
        os.replace(p + '.part', p)
        status[t] = 'ok'
        if n % 100 == 0:
            print(n, len(ticks), t, flush=True)
    from collections import Counter
    print('done', Counter(status.values()))


if __name__ == '__main__':
    {'lists': cmd_lists, 'yahoo': cmd_yahoo}[sys.argv[1]]()
