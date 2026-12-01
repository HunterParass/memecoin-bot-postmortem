"""Paths and shared helpers for the earnings-announcement-premium test (PLAN.md)."""
import csv
import os
import subprocess
import time

HERE = os.path.dirname(os.path.abspath(__file__)) + '/'
PEAD = os.path.normpath(HERE + '../pead') + '/'
S = '/tmp/claude-0/-home-user-ClaudeBot/f62d2d9a-0cec-5214-adbc-86d9abf319f5/scratchpad/r8earnprem/'
UA = 'research-script'
SEED = 20261130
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
    import gzip
    import shutil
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
