"""Gentle keyless HTTP for the Polymarket whale study: one request at a time, ~1 a second, generic User-Agent."""
import gzip
import json
import time
import urllib.error
import urllib.parse
import urllib.request

UA = "research-script"
GAP = 1.0  # seconds between requests (the brief: about one a second)
_last = [0.0]


def get(url, params=None, tries=6):
    """GET a JSON document; waits GAP between calls, honours Retry-After on 429, retries 5xx and timeouts."""
    if params:
        items = params.items() if isinstance(params, dict) else params  # a list of pairs repeats a key
        url = url + "?" + urllib.parse.urlencode([(k, v) for k, v in items if v is not None])
    for i in range(tries):
        wait = _last[0] + GAP - time.time()
        if wait > 0:
            time.sleep(wait)
        _last[0] = time.time()
        req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json",
                                                   "Accept-Encoding": "gzip"})
        try:
            with urllib.request.urlopen(req, timeout=90) as r:
                body = r.read()
                if r.headers.get("Content-Encoding") == "gzip":
                    body = gzip.decompress(body)
                return json.loads(body)
        except urllib.error.HTTPError as e:
            if e.code == 429:
                time.sleep(float(e.headers.get("Retry-After") or 10) + 1)
                continue
            if e.code >= 500:
                time.sleep(5 * (i + 1))
                continue
            body = e.read()[:300]
            raise RuntimeError(f"HTTP {e.code} for {url[:160]}: {body!r}")
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            time.sleep(5 * (i + 1))
            last = e
            continue
    raise RuntimeError(f"gave up on {url[:160]}: {locals().get('last')}")
