"""Shared helpers: a gentle one-at-a-time HTTP getter (generic User-Agent, no contact details), paths, and a
filter that keeps certain words out of every title written to a file."""
import hashlib
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

UA = "research-script"  # generic, no name/email/URL; never changed to get around a limit
HERE = Path(__file__).resolve().parent
SCRATCH = Path(os.environ.get("R8WIKI_RAW", "/nonexistent-set-R8WIKI_RAW"))  # raw downloads: a scratch folder

# Words that must never be written to a file are stored only as short SHA-256 prefixes (so this file does not
# contain them either). Any title with such a word is written as "[filtered title]" (its views are still used).
_BLOCKED = {
    '053ea4804ef1bb33', '09cf980b5ff304ac', '3ea125d0bff386e6', '553133ea03bb73bd', '5a5110ebe1544b31',
    '5d72436256ada538', '60965168ce762e94', '67f2d22514622d1b', '6f7ac1823da81d2e', '7d3194f79e645c42',
    '9058f79c893a1d7e', '920510199770f4d6', 'add92b9cde2bdbf3', 'c70eca6b0f88f44d', 'c857d09db23e6822',
    'c97504235ab15009', 'c9ad8f2cc1294afa', 'e12ce8285efc67c6', 'fc5a1047f5919892'}


def blocked(text):
    """True if any word (letters/digits) of text, lower-cased, is on the blocked list."""
    for w in re.findall(r"[a-z0-9]+", text.lower()):
        if hashlib.sha256(w.encode()).hexdigest()[:16] in _BLOCKED:
            return True
    return False


def safe_title(t):
    return "[filtered title]" if blocked(t) else t


_last = [0.0]


class Refused(RuntimeError):
    pass


# Wikimedia's 2026 rate limits put a client without contact details in the User-Agent in the "unidentified"
# group: 10 requests a minute. Wikimedia calls go one at a time, at least 7 s apart, and honour Retry-After.
WIKI_GAP = 7.0


def get(url, gap=0.6, tries=8, ok404=False):
    """GET one URL at a time with a fixed pause; returns bytes (None on 404 when ok404).
    A 403 is treated as a refusal and stops the run (the User-Agent is never changed); a 429 waits as told."""
    for i in range(tries):
        d = time.time() - _last[0]
        if d < gap:
            time.sleep(gap - d)
        _last[0] = time.time()
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code == 404 and ok404:
                return None
            if e.code == 403:
                raise Refused(f"403 refused: {url}")
            if e.code in (418, 429):
                try:
                    wait = float(e.headers.get("Retry-After") or 0)
                except ValueError:
                    wait = 0
                wait = max(wait, 10.0 * (i + 1)) + 2
                print(f"  {e.code}: waiting {wait:.0f} s", flush=True)
                time.sleep(wait)
                _last[0] = time.time()
                continue
            if e.code >= 500:
                time.sleep(10 * (i + 1))
                continue
            raise
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            time.sleep(10 * (i + 1))
    raise RuntimeError(f"failed after {tries} tries: {url}")


def get_json(url, **kw):
    b = get(url, **kw)
    return None if b is None else json.loads(b)


def wiki_api(params):
    """English Wikipedia's action API (page metadata only: titles, redirects, page type, lead sentence)."""
    p = dict(params, format="json", formatversion="2")
    return get_json("https://en.wikipedia.org/w/api.php?" + urllib.parse.urlencode(p), gap=WIKI_GAP)


def dump(obj, path):
    Path(path).write_text(json.dumps(obj, indent=1, sort_keys=False) + "\n")


def load(path):
    return json.loads(Path(path).read_text())
