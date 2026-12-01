"""Downloads (PLAN.md section 2). Raw files go to the scratch folder (R8FX_SCRATCH), one new folder per source.
Gentle: one request at a time, a pause between requests, a generic User-Agent, no keys.

Usage: python -I fetch.py <source> [...]   sources: ecb h10 h15 oecd bis treasury vix nasdaq coinbase yahoo
"""
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request

S = os.environ.get('R8FX_SCRATCH',
                   '/tmp/claude-0/-home-user-ClaudeBot/f62d2d9a-0cec-5214-adbc-86d9abf319f5/scratchpad/r8fxcarry')
UA = 'research-script/1.0'
CURS = ['USD', 'JPY', 'GBP', 'CHF', 'CAD', 'AUD', 'NZD', 'SEK', 'NOK', 'MXN', 'ZAR', 'PLN', 'HUF', 'CZK']
OECD_AREAS = ['AUS', 'CAN', 'CHE', 'EA20', 'GBR', 'JPN', 'NOR', 'NZL', 'SWE', 'USA', 'MEX', 'ZAF', 'POL', 'HUN', 'CZE']
BIS_AREAS = ['AU', 'CA', 'CH', 'XM', 'GB', 'JP', 'NO', 'NZ', 'SE', 'US', 'MX', 'ZA', 'PL', 'HU', 'CZ']
ETFS = ['FXA', 'FXB', 'FXC', 'FXE', 'FXF', 'FXY', 'FXS', 'FXSG', 'FXCH']


def folder(name):
    d = os.path.join(S, name)
    os.makedirs(d, exist_ok=True)
    return d


def get(url, path, gap=2.0, tries=4, headers=None):
    """Download url to path; returns the HTTP status (or -1 on a network error). Pauses gap seconds after."""
    h = {'User-Agent': UA, 'Accept': '*/*'}
    h.update(headers or {})
    for k in range(tries):
        try:
            req = urllib.request.Request(url, headers=h)
            with urllib.request.urlopen(req, timeout=180) as r:
                data = r.read()
            with open(path, 'wb') as f:
                f.write(data)
            time.sleep(gap)
            return 200
        except urllib.error.HTTPError as e:
            code = e.code
            time.sleep(gap * (k + 2))
            if code in (400, 403, 404):
                return code
        except Exception as e:  # network trouble: retry gently
            code = -1
            print('  retry', k, type(e).__name__, flush=True)
            time.sleep(gap * (k + 2) * 2)
    return code


def ecb():
    d = folder('ecb')
    for c in CURS:
        url = (f'https://data-api.ecb.europa.eu/service/data/EXR/D.{c}.EUR.SP00.A'
               '?format=csvdata&startPeriod=1999-01-01&endPeriod=2026-11-30')
        print('ecb', c, get(url, f'{d}/{c}.csv'), flush=True)


def h10():
    d = folder('h10')
    print('h10', get('https://www.federalreserve.gov/datadownload/Output.aspx?rel=H10&filetype=zip',
                     f'{d}/H10.zip'), flush=True)


def h15():
    d = folder('h15')
    print('h15', get('https://www.federalreserve.gov/datadownload/Output.aspx?rel=H15&filetype=zip',
                     f'{d}/H15.zip'), flush=True)


def oecd():
    d = folder('oecd')
    for meas in ['IR3TIB', 'IRSTCI']:
        key = '+'.join(OECD_AREAS) + f'.M.{meas}.PA.....'
        url = (f'https://sdmx.oecd.org/public/rest/data/OECD.SDD.STES,DSD_STES@DF_FINMARK,4.0/{key}'
               '?startPeriod=1998-01&dimensionAtObservation=AllDimensions&format=csvfilewithlabels')
        print('oecd', meas, get(url, f'{d}/{meas}.csv', gap=6.0), flush=True)


def bis():
    d = folder('bis')
    key = 'D.' + '+'.join(BIS_AREAS)
    url = f'https://stats.bis.org/api/v1/data/WS_CBPOL/{key}/all?startPeriod=1998-01-01&format=csv'
    print('bis', get(url, f'{d}/cbpol_daily.csv'), flush=True)


def treasury():
    d = folder('treasury')
    for y in range(2002, 2027):
        url = ('https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/'
               f'{y}/all?type=daily_treasury_bill_rates&field_tdr_date_value={y}&page&_format=csv')
        print('treasury', y, get(url, f'{d}/bills_{y}.csv'), flush=True)


def vix():
    d = folder('vix')
    print('vix', get('https://cdn.cboe.com/api/global/us_indices/daily_prices/VIX_History.csv',
                     f'{d}/VIX_History.csv'), flush=True)


def nasdaq():
    d = folder('nasdaq')
    jobs = []
    for t in ETFS + ['SPY']:
        jobs.append((f'{t}_hist.json', f'https://api.nasdaq.com/api/quote/{t}/historical?assetclass=etf'
                     '&fromdate=2005-01-01&todate=2026-11-30&limit=9999'))
        jobs.append((f'{t}_div.json', f'https://api.nasdaq.com/api/quote/{t}/dividends?assetclass=etf'))
        if t != 'SPY':
            jobs.append((f'{t}_summary.json', f'https://api.nasdaq.com/api/quote/{t}/summary?assetclass=etf'))
            jobs.append((f'{t}_info.json', f'https://api.nasdaq.com/api/quote/{t}/info?assetclass=etf'))
    for name, url in jobs:
        print('nasdaq', name, curl_get(url, f'{d}/{name}', gap=2.5), flush=True)


def curl_get(url, path, gap=2.5, tries=3):
    """Nasdaq answers curl (as the brief asks), not Python's urllib. Same generic User-Agent; >= 2 s apart."""
    code = 0
    for k in range(tries):
        r = subprocess.run(['curl', '-s', '--compressed', '--max-time', '90', '-A', UA, '-H',
                            'Accept: application/json, text/plain, */*', '-o', path + '.part', '-w', '%{http_code}',
                            url], capture_output=True, text=True)
        try:
            code = int(r.stdout.strip() or 0)
        except ValueError:
            code = 0
        time.sleep(gap)
        if code == 200:
            os.replace(path + '.part', path)
            return code
        if code in (400, 403, 404):
            break
        time.sleep(10 * (k + 1))
    if os.path.exists(path + '.part'):
        os.remove(path + '.part')
    return code


def yahoo():
    """Amendment 3: Nasdaq's dividends endpoint returns no rows (even for SPY), so the ETFs' cash distributions
    (and a long price history for a cross-check) come from Yahoo's chart API: one request per fund, 3 s apart."""
    d = folder('yahoo')
    p1 = int(time.mktime(time.strptime('2005-01-01', '%Y-%m-%d')))
    p2 = int(time.mktime(time.strptime('2026-12-01', '%Y-%m-%d')))
    for t in ['FXA', 'FXB', 'FXC', 'FXE', 'FXF', 'FXY', 'SPY']:
        url = (f'https://query2.finance.yahoo.com/v8/finance/chart/{t}?period1={p1}&period2={p2}&interval=1d'
               '&events=div%2Csplit&includeAdjustedClose=true')
        print('yahoo', t, curl_get(url, f'{d}/{t}.json', gap=3.0), flush=True)


def coinbase():
    d = folder('coinbase')
    # 300 daily candles a request; Dec 2016 - Nov 2026
    t0 = int(time.mktime(time.strptime('2016-12-01', '%Y-%m-%d')))
    end = int(time.mktime(time.strptime('2026-12-01', '%Y-%m-%d')))
    k = 0
    while t0 < end:
        t1 = min(t0 + 299 * 86400, end)
        s = time.strftime('%Y-%m-%dT00:00:00Z', time.gmtime(t0))
        e = time.strftime('%Y-%m-%dT00:00:00Z', time.gmtime(t1))
        url = f'https://api.exchange.coinbase.com/products/BTC-USD/candles?granularity=86400&start={s}&end={e}'
        print('coinbase', k, get(url, f'{d}/btc_{k:02d}.json'), flush=True)
        t0 = t1 + 86400
        k += 1


if __name__ == '__main__':
    fns = {'ecb': ecb, 'h10': h10, 'h15': h15, 'oecd': oecd, 'bis': bis, 'treasury': treasury, 'vix': vix,
           'nasdaq': nasdaq, 'coinbase': coinbase, 'yahoo': yahoo}
    for a in sys.argv[1:]:
        fns[a]()
