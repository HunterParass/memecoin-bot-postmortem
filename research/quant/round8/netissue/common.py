"""Paths and shared helpers for the S&P 500 net share issuance test (PLAN.md)."""
import csv
import gzip
import os
import shutil
import subprocess
import time

HERE = os.path.dirname(os.path.abspath(__file__)) + '/'
PEAD = os.path.normpath(HERE + '../pead') + '/'
SPLITS = os.path.normpath(HERE + '../splits') + '/'
S = '/tmp/claude-0/-home-user-ClaudeBot/f62d2d9a-0cec-5214-adbc-86d9abf319f5/scratchpad/r8netissue/'
UA = 'research-script'
SEED = 20261201
FIRST_MEMBER_DAY = '2012-01-01'  # tickers that left the index before this are not needed
_last = {}


def usable_tickers():
    """The PEAD study's ticker -> CIK rows that are used (its name check plus its hand review), members since 2012."""
    ov = {r['ticker']: r['decision'] for r in csv.DictReader(open(PEAD + 'ticker_overrides.csv'))}
    uni = {r['ticker']: r for r in csv.DictReader(open(PEAD + 'universe_tickers.csv'))}
    out = []
    for r in csv.DictReader(open(PEAD + 'ticker_cik.csv')):
        if not r['cik']:
            continue
        auto = 'drop' if r['name_check'] == 'reused_ticker' else 'keep'
        if ov.get(r['ticker'], auto) == 'keep' and uni[r['ticker']]['last_member'] >= FIRST_MEMBER_DAY:
            out.append(r)
    return out


def get(url, path, min_gap=2.0, tries=4, wait_429=300, host='x'):
    """Download url to path with curl unless it exists, gently. Returns the HTTP status (-1 = already there).

    A 429 waits 5 minutes (then 10, 20) before the same request again; nothing about the request changes."""
    if os.path.exists(path):
        return -1
    tmp = path + '.part'
    code = 0
    for k in range(tries):
        wait = _last.get(host, 0.0) + min_gap - time.time()
        if wait > 0:
            time.sleep(wait)
        _last[host] = time.time()
        r = subprocess.run(['curl', '-s', '-L', '--compressed', '--max-time', '120', '-A', UA, '-o', tmp,
                            '-w', '%{http_code}', url], capture_output=True, text=True)
        try:
            code = int(r.stdout.strip() or 0)
        except ValueError:
            code = 0
        if code == 200:
            os.replace(tmp, path)
            return code
        if code in (400, 403, 404):
            break
        if k < tries - 1:
            if code == 429:
                print('429 from', host, '- waiting', wait_429 * 2 ** k, 's', flush=True)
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
