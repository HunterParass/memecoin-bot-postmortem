"""Paths and shared helpers for the split and buyback drift test (PLAN.md)."""
import csv
import gzip
import json
import os
import re
import shutil
import subprocess
import time
import urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__)) + '/'
PEAD = os.path.normpath(HERE + '../pead') + '/'
S = '/tmp/claude-0/-home-user-ClaudeBot/f62d2d9a-0cec-5214-adbc-86d9abf319f5/scratchpad/r8splits/'
UA = 'research-script'
SEED = 20261201
_last = [0.0]


def usable_tickers():
    """The PEAD study's ticker -> CIK rows that are used (its automatic name check plus its hand review)."""
    ov = {r['ticker']: r['decision'] for r in csv.DictReader(open(PEAD + 'ticker_overrides.csv'))}
    out = []
    for r in csv.DictReader(open(PEAD + 'ticker_cik.csv')):
        if not r['cik']:
            continue
        auto = 'drop' if r['name_check'] == 'reused_ticker' else 'keep'
        if ov.get(r['ticker'], auto) == 'keep':
            out.append(r)
    return out


def get(url, path, min_gap=1.1, tries=4, wait_429=60):
    """Download url to path unless it exists, gently. Returns the HTTP status (-1 = already there).

    On a refusal (429) it waits 60, 120, 240 s and tries again; nothing else about the request changes."""
    if os.path.exists(path):
        return -1
    tmp = path + '.part'
    code = 0
    for k in range(tries):
        wait = _last[0] + min_gap - time.time()
        if wait > 0:
            time.sleep(wait)
        _last[0] = time.time()
        r = subprocess.run(['curl', '-s', '--compressed', '--max-time', '60', '-A', UA, '-o', tmp, '-w', '%{http_code}',
                            url], capture_output=True, text=True)
        try:
            code = int(r.stdout.strip() or 0)
        except ValueError:
            code = 0
        if code == 200:
            os.replace(tmp, path)
            return code
        if code in (400, 404):
            break
        if k < tries - 1:
            time.sleep(wait_429 * 2 ** k if code == 429 else 5 * (k + 1))
    if os.path.exists(tmp):
        os.remove(tmp)
    return code


def get_gz(url, path_gz, **kw):
    """Like get, but keeps the file gzip-compressed (saves scratch disk)."""
    if os.path.exists(path_gz):
        return -1
    raw = path_gz[:-3]
    code = get(url, raw, **kw)
    if code == 200:
        with open(raw, 'rb') as fi, gzip.open(path_gz + '.part', 'wb') as fo:
            shutil.copyfileobj(fi, fo)
        os.replace(path_gz + '.part', path_gz)
        os.remove(raw)
    return code


BAD_DESC = re.compile(r'DISCUSSION AND ANALYSIS|DISCUSSION & ANALYSIS|MD&A|MD&AMP;A|FINANCIAL STATEMENTS|ANNUAL REPORT|'
                      r'\bARS\b|SUPPLEMENT|PRESENTATION|SLIDES|TRANSCRIPT|SELECTED FINANCIAL', re.I)


def doc_ok(form, file_type, desc):
    """PLAN.md section 3: a form 8-K whose matched document is the 8-K itself or an exhibit 99, and not a restated
    MD&A, financial statements, annual report, supplement, presentation, slides or transcript."""
    ft = (file_type or '').upper().strip()
    if form != '8-K' or not (ft == '8-K' or ft.startswith('EX-99')):
        return False
    return not BAD_DESC.search(desc or '')


def query_from_file(path):
    """A phrase file -> one search text: unquoted lines are required terms, quoted lines are OR-ed alternatives."""
    lines = [x.strip() for x in open(path) if x.strip() and not x.startswith('#')]
    must = [x for x in lines if not x.startswith('"')]
    alts = [x for x in lines if x.startswith('"')]
    return ' '.join(must + [' OR '.join(alts)]).strip()


def fts_url(q, ciks, start, end, forms='8-K', frm=0):
    """EDGAR full-text search (efts.sec.gov) URL: q is the query text (phrases in quotes, OR between them)."""
    p = {'q': q, 'dateRange': 'custom', 'startdt': start, 'enddt': end}
    if forms:
        p['forms'] = forms
    if ciks:
        p['ciks'] = ','.join(ciks)
    if frm:
        p['from'] = str(frm)
    return 'https://efts.sec.gov/LATEST/search-index?' + urllib.parse.urlencode(p)


def fts_all(q, ciks, start, end, path_stub, forms='8-K', min_gap=1.1):
    """All hits of one search (pages of 100), each page saved gzipped as path_stub_<from>.json.gz.

    Returns (hits, total, complete): complete is False when the total reached the 10,000 cap or a page failed."""
    hits, frm, total = [], 0, None
    while True:
        p = f'{path_stub}_{frm}.json.gz'
        code = get_gz(fts_url(q, ciks, start, end, forms, frm), p, min_gap=min_gap)
        if code not in (200, -1):
            return hits, total, False
        d = json.load(gzip.open(p))
        total = d['hits']['total']['value']
        page = d['hits']['hits']
        hits += page
        frm += 100
        if not page or frm >= total or frm >= 10000:
            break
    return hits, total, total is not None and total < 10000
