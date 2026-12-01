"""Downloads for the auction-cycle study (PLAN.md section 3), gently (at least 2 s apart), to the scratch folder.

Usage: python -I fetch.py [fiscaldata] [treasurydirect] [nasdaq] [treasury] [yahoo]   (no argument: all but yahoo)
Each source gets its own folder under common.S. Files already there are not downloaded again."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402

FD = 'https://api.fiscaldata.treasury.gov/services/api/fiscal_service/v1/accounting/od/auctions_query'
# Only non-outcome fields (PLAN.md section 3): no yields, bids or tails are downloaded from this source.
FIELDS = ('record_date,cusip,security_type,security_term,original_security_term,auction_date,announcemt_date,'
          'issue_date,maturity_date,offering_amt,reopening,inflation_index_security,floating_rate,closing_time_comp')


def newdir(name):
    d = common.S + name + '/'
    os.makedirs(d, exist_ok=True)
    return d


def fiscaldata():
    d = newdir('fiscaldata')
    for page in range(1, 4):
        url = (f'{FD}?fields={FIELDS}&filter=security_type:in:(Note,Bond),auction_date:gte:2002-01-01'
               f'&sort=auction_date&page[size]=10000&page[number]={page}')
        code = common.get(url, d + f'auctions_p{page}.json.gz')
        print('fiscaldata page', page, code, flush=True)
        j = common.read_gz_json(d + f'auctions_p{page}.json.gz')
        print('  rows', len(j['data']), 'of', j['meta']['total-count'], 'pages', j['meta']['total-pages'], flush=True)
        if page >= j['meta']['total-pages']:
            break


def treasurydirect():
    """Auctions after Fiscal Data's last record, and announced upcoming ones (PLAN.md section 3)."""
    d = newdir('treasurydirect')
    base = 'https://www.treasurydirect.gov/TA_WS/securities/'
    # Its date-range search answered HTTP 500 on Dec 1, 2026; these four endpoints answer.
    for name, url in [('auctioned_note', base + 'auctioned?format=json&type=Note&days=75'),
                      ('auctioned_bond', base + 'auctioned?format=json&type=Bond&days=75'),
                      ('announced', base + 'announced?format=json&days=40'),
                      ('upcoming', base + 'upcoming?format=json')]:
        print('treasurydirect', name, common.get(url, d + name + '.json.gz'), flush=True)


def nasdaq():
    d = newdir('nasdaq')
    for t in ['IEF', 'TLT', 'SPY']:
        url = (f'https://api.nasdaq.com/api/quote/{t}/historical?assetclass=etf&fromdate=2002-07-01&limit=9999'
               '&todate=2026-11-30')
        print('nasdaq hist', t, common.get(url, d + t + '_hist.json.gz'), flush=True)
        url = f'https://api.nasdaq.com/api/quote/{t}/dividends?assetclass=etf'
        print('nasdaq div', t, common.get(url, d + t + '_div.json.gz'), flush=True)
        # The historical endpoint only reaches back 10 years; the chart endpoint has 2002 on (PLAN.md section 3).
        url = f'https://api.nasdaq.com/api/quote/{t}/chart?assetclass=etf&fromdate=2002-07-01&todate=2026-11-30'
        print('nasdaq chart', t, common.get(url, d + t + '_chart.json.gz'), flush=True)


def treasury():
    d = newdir('treasury')
    t = 'https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv'
    for y in range(2002, 2027):
        url = f'{t}/{y}/all?type=daily_treasury_yield_curve&field_tdr_date_value={y}&page&_format=csv'
        print('treasury curve', y, common.get(url, d + f'curve_{y}.csv.gz'), flush=True)


def yahoo():
    """Optional cross-check: dividend-adjusted closes, one request per fund (PLAN.md section 3); SPY's dividends too,
    which Nasdaq doesn't serve (Amendment 4)."""
    d = newdir('yahoo')
    for t in ['IEF', 'TLT', 'SPY']:
        url = (f'https://query2.finance.yahoo.com/v8/finance/chart/{t}?period1=1041379200&period2=1796083200'
               '&interval=1d&events=div&includeAdjustedClose=true')
        code = common.get(url, d + t + '.json.gz', tries=2)
        print('yahoo', t, code, flush=True)
        if code == 429:
            break


if __name__ == '__main__':
    want = sys.argv[1:] or ['fiscaldata', 'treasurydirect', 'nasdaq', 'treasury']
    for w in want:
        globals()[w]()
