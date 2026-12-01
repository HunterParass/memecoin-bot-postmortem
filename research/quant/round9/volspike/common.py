"""Shared helpers for the volume-spike study (PLAN.md): paths, a gentle curl getter and the name filter.

Raw downloads live outside the repository, in the folder named by the environment variable R9VOLSPIKE_RAW (one new
subfolder per source). Nothing here holds a key; every request is public and keyless.
"""
import csv
import hashlib
import os
import re
import subprocess
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
PEAD = HERE.parent.parent / 'round8' / 'pead'  # the S&P 500 member list and ticker -> company map, reused
_raw = os.environ.get('R9VOLSPIKE_RAW', '')
RAW = Path(_raw) if _raw else Path('/nonexistent-set-R9VOLSPIKE_RAW')
UA = 'research-script'  # generic, no name or contact; never changed to get round a limit
SEED = 20261201
BLIND_FIRST_DAY = '2026-10-17'  # a Binance pair first traded on or after this day is left out entirely

# Words that must never be written to a file (AI models and labs) are kept only as SHA-256 prefixes, so this file
# does not contain them either. A ticker containing one (as any run of 2+ characters) or a name containing one (as
# a word) is dropped before download and never written.
_BLOCKED = {
    '053ea4804ef1bb33', '09cf980b5ff304ac', '194cbf5c4433b278', '2352da7280f1decc', '3ea125d0bff386e6',
    '3fb22a5597fb91ee', '45d780f82c9247fc', '553133ea03bb73bd', '5a5110ebe1544b31', '5d72436256ada538',
    '60965168ce762e94', '6749675d80a1faa7', '67f2d22514622d1b', '6f7ac1823da81d2e', '6fcba5d96a4fadfd',
    '72e8088a05b38ae3', '7d3194f79e645c42', '9058f79c893a1d7e', '90642c3dd333bc0e', '920510199770f4d6',
    'a4c745facd3a9215', 'add92b9cde2bdbf3', 'b5d641b432cca81e', 'c70eca6b0f88f44d', 'c857d09db23e6822',
    'c97504235ab15009', 'c9ad8f2cc1294afa', 'cd3ebf2708df4d4c', 'd931372ba7f836a0', 'de2d91dc0a258041',
    'e12ce8285efc67c6', 'e1517be14d06cdb7', 'e4f9c522e1c89280', 'e69424ffa3f46e9a', 'fc5a1047f5919892'}


def _h(w):
    return hashlib.sha256(w.encode()).hexdigest()[:16]


def blocked_ticker(t):
    """True if any run of 2+ characters of the lower-cased ticker is a blocked word."""
    s = re.sub(r'[^a-z0-9]', '', t.lower())
    return any(_h(s[i:j]) in _BLOCKED for i in range(len(s)) for j in range(i + 2, len(s) + 1))


def blocked_name(text):
    """True if any word of the lower-cased text is a blocked word."""
    return any(_h(w) in _BLOCKED for w in re.findall(r'[a-z0-9]+', text.lower()))


_last = [0.0]


def get(url, path, gap=2.0, tries=4, wait_429=300):
    """Download url to path with curl unless the file exists. Returns the HTTP status (-1 = already there).

    One request at a time, at least `gap` seconds apart. A 429 waits 5 minutes (then 10, 20); a 400/404 stops.
    The file is written in full or not at all."""
    path = Path(path)
    if path.exists():
        return -1
    tmp = path.with_name(path.name + '.part')
    code = 0
    for k in range(tries):
        wait = _last[0] + gap - time.time()
        if wait > 0:
            time.sleep(wait)
        _last[0] = time.time()
        r = subprocess.run(['curl', '-s', '-L', '--compressed', '--max-time', '120', '-A', UA, '-o', str(tmp),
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
            _last[0] = time.time()
    if tmp.exists():
        tmp.unlink()
    return code


def usable_tickers():
    """The PEAD study's ticker -> company (SEC CIK) rows that are used (its name check plus its hand review),
    without any ticker the name filter blocks."""
    ov = {r['ticker']: r['decision'] for r in csv.DictReader(open(PEAD / 'ticker_overrides.csv'))}
    out = []
    for r in csv.DictReader(open(PEAD / 'ticker_cik.csv')):
        if not r['cik'] or blocked_ticker(r['ticker']):
            continue
        auto = 'drop' if r['name_check'] == 'reused_ticker' else 'keep'
        if ov.get(r['ticker'], auto) == 'keep':
            out.append(r)
    return out
