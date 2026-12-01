"""Shared helpers for the spin-off study (PLAN.md): paths, gentle keyless downloads through curl, small parsers."""
import json
import os
import subprocess
import time

HERE = os.path.dirname(os.path.abspath(__file__)) + '/'
S = '/tmp/claude-0/-home-user-ClaudeBot/f62d2d9a-0cec-5214-adbc-86d9abf319f5/scratchpad/r8spinoffs/'
UA = 'research-script'
SEED = 20261201
_last = {}


def raw(*parts):
    """A path under the scratch folder (raw downloads only); creates the folder."""
    p = os.path.join(S, *parts)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    return p


def get(url, path=None, gap=1.0, host='x', tries=4, timeout=60, accept='application/json'):
    """curl (Nasdaq refuses Python's HTTP client), at most one request per `gap` seconds per host.

    Returns (status, body bytes). With `path`, the body is saved there on 200 and an existing file is reused
    (status -1). 400/404/410 are answers; 429 waits 5, 10, 20 minutes and retries the same request unchanged."""
    if path and os.path.exists(path):
        return -1, open(path, 'rb').read()
    code, body = 0, b''
    for k in range(tries):
        wait = _last.get(host, 0) + gap - time.time()
        if wait > 0:
            time.sleep(wait)
        _last[host] = time.time()
        p = subprocess.run(['curl', '-sS', '--compressed', '-m', str(timeout), '-A', UA, '-H', f'Accept: {accept}',
                            '-w', '\n%{http_code}', url], capture_output=True)
        if p.returncode == 0:
            body, _, c = p.stdout.rpartition(b'\n')
            try:
                code = int(c or 0)
            except ValueError:
                code = 0
            if code == 200:
                if path:
                    with open(path + '.part', 'wb') as f:
                        f.write(body)
                    os.replace(path + '.part', path)
                return code, body
            if code in (400, 404, 410):
                return code, body
            if code == 429:
                time.sleep(300 * 2 ** k)
                continue
        time.sleep(15 * (k + 1))
    return code, b''


def jl_read(path):
    """Read a JSON-lines file (empty list if missing)."""
    if not os.path.exists(path):
        return []
    return [json.loads(x) for x in open(path) if x.strip()]
