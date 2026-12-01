"""Paths, the gentle downloader, the member list and the label filter for the chart-pattern study (PLAN.md)."""
import csv
import gzip
import hashlib
import os
import re
import shutil
import subprocess
import time

for _v in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ.setdefault(_v, '1')      # one core: the machine is shared

HERE = os.path.dirname(os.path.abspath(__file__)) + '/'
PEAD = os.path.normpath(HERE + '../../round8/pead') + '/'
# The scratch folder for raw downloads comes from the environment (never written into committed files).
S = os.environ.get('R9CS_SCRATCH', '').rstrip('/') + '/'
UA = 'research-script'
SEED = 20261201
ETFS = ['SPY', 'QQQ', 'IWM']
_last = [0.0]

# Words that must never be saved (names of software labs and models): kept only as hashes so this file does not
# contain them. clean_label() replaces any matching word in a ticker or label before it is written.
_BANNED = {'053ea4804ef1bb33', '09cf980b5ff304ac', '3ea125d0bff386e6', '45d780f82c9247fc', '553133ea03bb73bd',
           '5a5110ebe1544b31', '5d72436256ada538', '60965168ce762e94', '67f2d22514622d1b', '6f7ac1823da81d2e',
           '6fcba5d96a4fadfd', '72e8088a05b38ae3', '7d3194f79e645c42', '9058f79c893a1d7e', '90642c3dd333bc0e',
           '920510199770f4d6', 'add92b9cde2bdbf3', 'bbdefa2950f49882', 'c70eca6b0f88f44d', 'c857d09db23e6822',
           'c9ad8f2cc1294afa', 'd3bae26f7e5b0496', 'e12ce8285efc67c6', 'ea3bd73e2b506e00', 'fc5a1047f5919892'}


def clean_label(s):
    """Replace any banned word (case-insensitive, also as part of a ticker) by '[filtered]'."""
    def bad(w):
        w = w.lower()
        if hashlib.sha256(w.encode()).hexdigest()[:16] in _BANNED:
            return True
        return any(hashlib.sha256(w[i:j].encode()).hexdigest()[:16] in _BANNED
                   for i in range(len(w)) for j in range(i + 3, len(w) + 1))
    return re.sub(r'[A-Za-z]+', lambda m: '[filtered]' if bad(m.group(0)) else m.group(0), str(s))


def need_scratch():
    if S == '/':
        raise SystemExit('set R9CS_SCRATCH to the scratch folder for raw downloads')
    return S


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


def get(url, path, min_gap=2.1, tries=4, wait_429=300):
    """Download url to path with curl unless it exists, gently. Returns the HTTP status (-1 = already there).

    On a refusal (429) it waits 5 minutes (then 10, 20) and tries again; nothing about the request changes."""
    if os.path.exists(path):
        return -1
    tmp = path + '.part'
    code = 0
    for k in range(tries):
        wait = _last[0] + min_gap - time.time()
        if wait > 0:
            time.sleep(wait)
        _last[0] = time.time()
        r = subprocess.run(['curl', '-s', '-L', '--compressed', '--max-time', '90', '-A', UA, '-o', tmp,
                            '-w', '%{http_code}', url], capture_output=True, text=True)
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
            time.sleep(wait_429 * 2 ** k if code == 429 else 10 * (k + 1))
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
