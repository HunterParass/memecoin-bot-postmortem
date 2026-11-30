"""Shared helpers: a gentle keyless HTTP getter (about one request a second, generic User-Agent) and paths."""
import os
import time
import urllib.error
import urllib.parse
import urllib.request

UA = 'research-script'
HERE = os.path.dirname(os.path.abspath(__file__)) + '/'
PEAD = HERE + '../pead/'
SCRATCH = os.environ.get('PAIRS_SCRATCH',
                         '/tmp/claude-0/-home-user-ClaudeBot/f62d2d9a-0cec-5214-adbc-86d9abf319f5/scratchpad/r8pairs/')
S3 = 'https://s3-ap-northeast-1.amazonaws.com/data.binance.vision'
VISION = 'https://data.binance.vision'
API = 'https://data-api.binance.vision/api/v3'
SEED = 20261130

_last = [0.0]


def raw_dir(name):
    """A source's own folder under the scratch folder (created on first use)."""
    d = os.path.join(SCRATCH, name)
    os.makedirs(d, exist_ok=True)
    return d + '/'


def curl(url, gap=6.0, tries=6):
    """GET through curl (Yahoo answers curl but refuses Python's urllib with 429). Returns (status, bytes)."""
    import subprocess
    code, body = 0, b''
    for i in range(tries):
        d = time.time() - _last[0]
        if d < gap:
            time.sleep(gap - d)
        _last[0] = time.time()
        r = subprocess.run(['curl', '-s', '--compressed', '--max-time', '60', '-A', UA, '-w', '\n%{http_code}', url],
                           capture_output=True)
        body, _, tail = r.stdout.rpartition(b'\n')
        try:
            code = int(tail.strip() or 0)
        except ValueError:
            code = 0
        if code in (200, 404, 400):
            return code, body
        print(time.strftime('%H:%M:%S'), 'http', code, flush=True)
        if code == 429:  # Yahoo's two hosts rate-limit separately
            url = url.replace('//query2.', '//query1.') if '//query2.' in url else url.replace('//query1.', '//query2.')
        time.sleep(5 * (i + 1) if code != 429 else 30 * (i + 1))
    return code, b''


def get(url, gap=1.05, tries=5, ok404=False):
    """GET with a pause between requests; returns bytes, or None on 404/400 when ok404."""
    for i in range(tries):
        d = time.time() - _last[0]
        if d < gap:
            time.sleep(gap - d)
        _last[0] = time.time()
        req = urllib.request.Request(urllib.parse.quote(url, safe=':/?&=%.-_~^,'), headers={'User-Agent': UA})
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code in (404, 400) and ok404:
                return None
            if e.code in (418, 429):
                time.sleep(60 * (i + 1))
                continue
            if e.code >= 500:
                time.sleep(10 * (i + 1))
                continue
            raise
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            time.sleep(10 * (i + 1))
    raise RuntimeError(f'failed after {tries} tries: {url}')
