"""Shared helpers: paths, the filer list, 13F filings and positions (PLAN.md sections 1-3)."""
import csv
import gzip
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__)) + '/'
S = '/tmp/claude-0/-home-user-ClaudeBot/f62d2d9a-0cec-5214-adbc-86d9abf319f5/scratchpad/r8clone13f/'
sys.path.insert(0, HERE)
import fetch_sub  # noqa: E402

FIRST_PERIOD = '2013-12-31'  # 13f.info's first quarter
SUCCESSOR = {728014: [1720792]}  # Ruane Cunniff & Goldfarb Inc -> L.P. (same manager)
VANGUARD = 102909
# Amendment 7: companies renamed after the filing whose history Yahoo keeps under the new ticker (general knowledge;
# every use still has to pass the 20% price check against the 13F's own implied price).
RENAME = {'VRX': 'BHC', 'FCAU': 'STLA', 'UTX': 'RTX', 'CHK': 'EXE', 'NYCB': 'FLG', 'HHC': 'HHH', 'DISCK': 'WBD',
          'PAH': 'ESI', 'THRX': 'INVA', 'CEIX': 'CNR', 'CLNS': 'DBRG'}
DEBT = re.compile(r'NOTE|DBCV|SDCV|BOND|DEBT|\bNT\b')
WARR = re.compile(r'\bWT\b|\*W|WARRANT|RIGHT|\bRT\b')


def candidates():
    rows = csv.DictReader(open(HERE + 'managers.csv'))
    return [r for r in rows if r['status_before_concentration_test'] == 'candidate']


def originals(cik):
    """Original 13F-HR filings (no amendments) of a filer and its successor, period >= FIRST_PERIOD, oldest first."""
    out = []
    for c in [int(cik)] + SUCCESSOR.get(int(cik), []):
        _, fl = fetch_sub.filings(c)
        for f in fl:
            if f['form'] == '13F-HR' and f['reportDate'] >= FIRST_PERIOD:
                out.append(dict(f, cik=c))
    out.sort(key=lambda f: (f['reportDate'], f['acceptanceDateTime']))
    # one original per period: the first accepted (a second 13F-HR for the same period is rare; keep the first)
    seen, res = set(), []
    for f in out:
        if f['reportDate'] not in seen:
            seen.add(f['reportDate'])
            res.append(f)
    return res


def acc_path(acc):
    return S + '13finfo/' + acc.replace('-', '') + '.json.gz'


def rows(acc):
    """13f.info rows: [ticker, issuer, class, cusip, value_000, pct, shares, put_call, other]."""
    p = acc_path(acc)
    if not os.path.exists(p):
        return None
    with gzip.open(p, 'rt') as f:
        return json.load(f)['data']


def positions(acc):
    """Positions of one filing (PLAN section 3), summed by issuer (6-char CUSIP), largest first.

    Returns a list of dicts: issuer6, cusip (largest class), ticker, name, cls, value (USD 000), shares, weight."""
    data = rows(acc)
    if data is None:
        return None
    by = {}
    for r in data:
        ticker, name, cls, cusip, value, _pct, shares, putcall = r[:8]
        cls_u = (cls or '').upper()
        if putcall or DEBT.search(cls_u) or WARR.search(cls_u) or not cusip or value is None or value <= 0:
            continue
        key = cusip[:6].upper()
        e = by.setdefault(key, {'issuer6': key, 'value': 0.0, 'classes': {}})
        e['value'] += value
        c = e['classes'].setdefault(cusip.upper(), {'cusip': cusip.upper(), 'ticker': ticker, 'name': name,
                                                     'cls': cls, 'value': 0.0, 'shares': 0.0})
        c['value'] += value
        c['shares'] += shares or 0
    tot = sum(e['value'] for e in by.values())
    out = []
    for e in by.values():
        top = max(e['classes'].values(), key=lambda c: c['value'])
        out.append({'issuer6': e['issuer6'], 'cusip': top['cusip'], 'ticker': top['ticker'], 'name': top['name'],
                    'cls': top['cls'], 'value': e['value'], 'class_value': top['value'], 'shares': top['shares'],
                    'weight': e['value'] / tot if tot else 0.0})
    out.sort(key=lambda p: -p['value'])
    return out
