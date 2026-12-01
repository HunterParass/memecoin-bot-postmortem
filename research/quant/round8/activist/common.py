"""Paths and shared helpers for the activist 13D study (PLAN.md): gentle keyless downloads with curl."""
import gzip
import json
import os
import shutil
import subprocess
import threading
import time
import urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__)) + '/'
S = '/tmp/claude-0/-home-user-ClaudeBot/f62d2d9a-0cec-5214-adbc-86d9abf319f5/scratchpad/r8activist/'
UA = 'research-script'
SEED = 20261201
_lock = threading.Lock()
_next = {}


def raw(*parts):
    """A path under the scratch folder (raw downloads only); creates the folder."""
    p = os.path.join(S, *parts)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    return p


def pace(host, gap):
    """Start requests to one host at most once per `gap` seconds, across threads."""
    with _lock:
        now = time.time()
        t = max(now, _next.get(host, 0.0))
        _next[host] = t + gap
    time.sleep(max(0.0, t - now))


def curl(url, timeout=90, accept=None):
    """One request with curl (Nasdaq answers Python's own HTTP client with 403). Returns (status, body bytes)."""
    cmd = ['curl', '-sS', '--compressed', '-m', str(timeout), '-A', UA, '-w', '\n%{http_code}']
    if accept:
        cmd += ['-H', f'Accept: {accept}']
    p = subprocess.run(cmd + [url], capture_output=True)
    if p.returncode != 0:
        return 0, p.stderr
    body, _, code = p.stdout.rpartition(b'\n')
    try:
        return int(code or 0), body
    except ValueError:
        return 0, body


def get(url, host, gap, tries=4, wait_429=300, accept=None, timeout=90):
    """Gentle GET: paced per host; on 429 waits `wait_429` s (then doubles); other failures retry after 20-60 s.
    Nothing about the request changes between tries. Returns (status, body); status None = gave up."""
    last = None
    for k in range(tries):
        pace(host, gap)
        code, body = curl(url, timeout=timeout, accept=accept)
        if code == 200 or code in (400, 404, 410):
            return code, body
        last = code
        if k < tries - 1:
            time.sleep(wait_429 * 2 ** k if code == 429 else 20 * (k + 1))
    return last if last else None, b''


def save_gz(path, body):
    tmp = path + '.part'
    with gzip.open(tmp, 'wb') as f:
        f.write(body)
    os.replace(tmp, path)


def load_gz_json(path):
    with gzip.open(path) as f:
        return json.load(f)


def fts_url(start, end, forms='SC 13D,SCHEDULE 13D', frm=0, q=None, ciks=None):
    """EDGAR full-text search (efts.sec.gov) URL."""
    p = {'dateRange': 'custom', 'startdt': start, 'enddt': end, 'forms': forms}
    if q:
        p['q'] = q
    if ciks:
        p['ciks'] = ','.join(ciks)
    if frm:
        p['from'] = str(frm)
    return 'https://efts.sec.gov/LATEST/search-index?' + urllib.parse.urlencode(p)


def copyfile(src, dst):
    shutil.copyfile(src, dst)
