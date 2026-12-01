"""Paths, gentle downloads and loaders for the Treasury auction-cycle study (PLAN.md)."""
import csv
import gzip
import json
import os
import subprocess
import time

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__)) + '/'
S = '/tmp/claude-0/-home-user-ClaudeBot/f62d2d9a-0cec-5214-adbc-86d9abf319f5/scratchpad/r8auctions/'
UA = 'research-script'
SEED = 20261201
FIT = ('2003-01-02', '2018-12-31')
SCORE = ('2019-01-02', '2026-11-30')
TERMS = {'2-Year': 2, '3-Year': 3, '5-Year': 5, '7-Year': 7, '10-Year': 10, '20-Year': 20, '30-Year': 30}
COST = 0.0002          # main: 2 bp a switch (PLAN.md section 4)
COST_STRESS = 0.0012   # 2 bp + $1 on each of two trades on $2,000
BILL_FEE = 0.0010      # T-bill fund fee a year
_last = [0.0]


def get(url, path, min_gap=2.0, tries=4, wait_429=300, gz=True):
    """Download url to path (gzipped) unless it exists, at least min_gap s after the last request.

    Returns the HTTP status (-1 = already there). On a 429 it waits 5 minutes and tries again; nothing else about the
    request changes."""
    if os.path.exists(path):
        return -1
    tmp = path + '.part'
    code = 0
    for k in range(tries):
        wait = _last[0] + min_gap - time.time()
        if wait > 0:
            time.sleep(wait)
        _last[0] = time.time()
        r = subprocess.run(['curl', '-g', '-s', '-L', '--compressed', '--max-time', '90', '-A', UA, '-o', tmp,
                            '-w', '%{http_code}', url], capture_output=True, text=True)
        try:
            code = int(r.stdout.strip() or 0)
        except ValueError:
            code = 0
        if code == 200:
            if gz:
                with open(tmp, 'rb') as fi, gzip.open(path + '.gzpart', 'wb') as fo:
                    fo.write(fi.read())
                os.replace(path + '.gzpart', path)
                os.remove(tmp)
            else:
                os.replace(tmp, path)
            return code
        if code in (400, 404):
            break
        if k < tries - 1:
            time.sleep(wait_429 if code == 429 else 5 * (k + 1))
    if os.path.exists(tmp):
        os.remove(tmp)
    return code


def read_gz_json(path):
    with gzip.open(path, 'rt') as f:
        return json.load(f)


# ---------------------------------------------------------------- auctions

def _round_term(t):
    """'9-Year 11-Month' -> '10-Year' (a reopening's remaining term rounds up to its original term)."""
    import re
    m = re.match(r'(\d+)-Year(?: (\d+)-Month)?', t or '')
    if not m:
        return t
    yrs = int(m.group(1)) + int(m.group(2) or 0) / 12
    for name, y in TERMS.items():
        if y >= yrs and y - yrs < 1:
            return name
    return t


def load_auctions():
    """Counted coupon auctions (PLAN.md section 4): nominal notes and bonds of 2-30 years, reopenings included.

    The term is the auction's own term rounded up to the standard one (Amendment 1): the API's original term names
    the older note a few auctions reopened (e.g. 2-year auctions of an old 5-year note in 2015-2017).

    Returns a DataFrame: auction_date, announce_date, term (years), amount ($), reopening, cusip, source."""
    rows = []
    d = S + 'fiscaldata/'
    for fn in sorted(os.listdir(d)):
        if fn.startswith('auctions_') and fn.endswith('.json.gz'):
            for r in read_gz_json(d + fn)['data']:
                rows.append(dict(auction_date=r['auction_date'], announce_date=r['announcemt_date'],
                                 stype=r['security_type'], orig=_round_term(r['security_term']),
                                 tips=r['inflation_index_security'], frn=r['floating_rate'],
                                 amount=r['offering_amt'], reopening=r['reopening'], cusip=r['cusip'], source='fd'))
    fd_last = max(r['auction_date'] for r in rows)
    td = S + 'treasurydirect/'
    if os.path.isdir(td):
        for fn in sorted(os.listdir(td)):
            if not fn.endswith('.json.gz'):
                continue
            for r in read_gz_json(td + fn):
                ad = (r.get('competitiveAuctionCloseDate') or r.get('auctionDate') or '')[:10]
                if not ad or ad <= fd_last:
                    continue
                rows.append(dict(auction_date=ad, announce_date=(r.get('announcementDate') or '')[:10],
                                 stype=r.get('securityType'), orig=_round_term(r.get('securityTerm')),
                                 tips='Yes' if r.get('inflationProtected') == 'Yes' else 'No',
                                 frn='Yes' if r.get('floatingRate') == 'Yes' else 'No',
                                 amount=r.get('offeringAmount') or None, reopening=r.get('reopening'),
                                 cusip=r.get('cusip'), source='td:' + fn.split('.')[0]))
    a = pd.DataFrame(rows)
    a = a[a.stype.isin(['Note', 'Bond']) & (a.tips == 'No') & (a.frn == 'No') & a.orig.isin(list(TERMS))].copy()
    a['term'] = a.orig.map(TERMS)
    a['amount'] = pd.to_numeric(a.amount, errors='coerce')
    # Amendment 2: two $25-million small-value auctions (2019-06-21, 2021-12-02) are not market supply.
    a = a[~(a.amount < 1e9)]
    a['auction_date'] = pd.to_datetime(a.auction_date)
    a['announce_date'] = pd.to_datetime(a.announce_date, errors='coerce')
    # TreasuryDirect files overlap each other: keep the row with an amount when there is one.
    a = a.sort_values(['auction_date', 'term', 'amount'], na_position='last')
    a = a.drop_duplicates(['cusip', 'auction_date']).sort_values(['auction_date', 'term']).reset_index(drop=True)
    return a[['auction_date', 'announce_date', 'term', 'amount', 'reopening', 'cusip', 'source']]


# ---------------------------------------------------------------- prices

def _num(x):
    if x is None:
        return np.nan
    x = str(x).replace('$', '').replace(',', '').strip()
    try:
        return float(x)
    except ValueError:
        return np.nan


def load_prices(t, source='chart'):
    """Nasdaq closes for ticker t, Series indexed by date. 'chart' reaches back to 2002; 'hist' (the historical
    endpoint) only to Nov 2016 and is used as a check."""
    j = read_gz_json(S + 'nasdaq/' + t + '_' + source + '.json.gz')
    if source == 'chart':
        rows = j['data']['chart']
        s = pd.Series({pd.Timestamp(pd.to_datetime(r['z']['dateTime'], format='%m/%d/%Y')): _num(r['z']['close'])
                       for r in rows})
    else:
        rows = j['data']['tradesTable']['rows']
        s = pd.Series({pd.Timestamp(pd.to_datetime(r['date'], format='%m/%d/%Y')): _num(r['close']) for r in rows})
    return s.sort_index()


def load_yahoo(t):
    """Yahoo's closes, adjusted closes and dividends for t (cross-check; SPY's dividends)."""
    j = read_gz_json(S + 'yahoo/' + t + '.json.gz')['chart']['result'][0]
    idx = pd.to_datetime(j['timestamp'], unit='s').normalize()
    q = j['indicators']
    df = pd.DataFrame({'close': q['quote'][0]['close'], 'adjclose': q['adjclose'][0]['adjclose']}, index=idx)
    divs = (j.get('events') or {}).get('dividends') or {}
    dv = pd.Series({pd.to_datetime(int(v['date']), unit='s').normalize(): v['amount'] for v in divs.values()},
                   dtype=float).sort_index()
    return df[~df.index.duplicated()], dv


def load_dividends(t):
    """Cash dividends by ex-date for ticker t (Amendment 4): Nasdaq's list misses most dividends before 2011-2013 and
    has none for SPY, so the list is Nasdaq's amounts where Nasdaq has the ex-date, plus Yahoo's other ex-dates."""
    nas = load_dividends_nasdaq(t)
    yah = load_yahoo(t)[1]
    extra = yah[~yah.index.isin(nas.index)]
    out = pd.concat([nas, extra]).sort_index()
    # Amendment 5: three Yahoo-only IEF amounts in 2003 disagree with the ex-date price drop (after the yield move)
    # and with Nasdaq's 2003 amounts; Jul 1 and Aug 1 take the median of the fund's amounts within 6 months, and the
    # Dec 16 "distribution" (no price drop) is dropped. Fit years only.
    if t == 'IEF':
        out = out.drop(pd.Timestamp('2003-12-16'), errors='ignore')
        for d in ['2003-07-01', '2003-08-01']:
            d = pd.Timestamp(d)
            if d in out.index and out[d] > 0.5:
                w = out[(out.index >= d - pd.Timedelta(days=183)) & (out.index <= d + pd.Timedelta(days=183))]
                out[d] = float(w[w < 0.5].median())
    return out


def load_dividends_nasdaq(t):
    """Cash dividends by ex-date for ticker t from Nasdaq, Series indexed by date."""
    j = read_gz_json(S + 'nasdaq/' + t + '_div.json.gz')
    rows = ((j.get('data') or {}).get('dividends') or {}).get('rows') or []
    out = {}
    for r in rows:
        ex = r.get('exOrEffDate')
        if not ex or ex == 'N/A':
            continue
        dt = pd.Timestamp(pd.to_datetime(ex, format='%m/%d/%Y'))
        out[dt] = out.get(dt, 0.0) + _num(r.get('amount'))
    return pd.Series(out, index=pd.DatetimeIndex(sorted(out)), dtype=float)


def total_returns(t):
    """Daily total return r_t = (P_t + D_t) / P_(t-1) - 1 (PLAN.md section 4). Dividends on a non-trading ex-date
    move to the next trading day."""
    p = load_prices(t)
    dv = load_dividends(t)
    d = pd.Series(0.0, index=p.index)
    for dt, amt in dv.items():
        nxt = p.index[p.index >= dt]
        if len(nxt):
            d[nxt[0]] += amt
    r = (p + d) / p.shift(1) - 1
    return r.iloc[1:]


# ---------------------------------------------------------------- yields and bills

def load_curve():
    """Treasury daily par yield curve, all years, DataFrame indexed by date (percent)."""
    d = S + 'treasury/'
    frames = []
    for fn in sorted(os.listdir(d)):
        if fn.startswith('curve_') and fn.endswith('.csv.gz'):
            with gzip.open(d + fn, 'rt') as f:
                rows = list(csv.DictReader(f))
            if not rows:
                continue
            df = pd.DataFrame(rows)
            df['Date'] = pd.to_datetime(df['Date'], format='%m/%d/%Y')
            frames.append(df.set_index('Date'))
    c = pd.concat(frames).sort_index()
    c = c[~c.index.duplicated()]
    return c.apply(pd.to_numeric, errors='coerce')


def bill_returns(days):
    """Idle-money return for each trading day in `days` (PLAN.md section 4): the 3-month yield of the previous trading
    day times calendar days / 365, less the fee."""
    c = load_curve()['3 Mo'].dropna()
    days = pd.DatetimeIndex(days)
    y = c.reindex(c.index.union(days)).ffill().reindex(days)
    prev_y = y.shift(1)
    gap = pd.Series(days, index=days).diff().dt.days
    r = (prev_y / 100 - BILL_FEE) * gap / 365
    return r.iloc[1:]

