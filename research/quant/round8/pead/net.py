"""Gentle keyless downloads through curl: one request about every 1.1 s, generic User-Agent, no contact details."""
import os
import subprocess
import time

UA = 'research-script'
_last = [0.0]


def get(url, path, min_gap=1.1, tries=3):
    """Download url to path unless it exists. Returns the HTTP status (0 = network error, -1 = already there)."""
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
        if code in (404, 400):
            break
        time.sleep(5 * (k + 1))
    if os.path.exists(tmp):
        os.remove(tmp)
    return code


def get_gz(url, path_gz, **kw):
    """Like get, but keeps the file gzip-compressed at path_gz (saves scratch disk)."""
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
