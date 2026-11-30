"""Which ticker -> CIK rows are used: the automatic name check (fetch_cik.py) plus the hand review in
ticker_overrides.csv (Amendment 1 in PLAN.md)."""
import csv
import os

HERE = os.path.dirname(os.path.abspath(__file__)) + '/'


def usable():
    """Rows of ticker_cik.csv that are used, each with a final 'decision' field ('keep')."""
    ov = {r['ticker']: r['decision'] for r in csv.DictReader(open(HERE + 'ticker_overrides.csv'))}
    out = []
    for r in csv.DictReader(open(HERE + 'ticker_cik.csv')):
        if not r['cik']:
            continue
        auto = 'drop' if r['name_check'] == 'reused_ticker' else 'keep'
        if ov.get(r['ticker'], auto) == 'keep':
            out.append(r)
    return out
