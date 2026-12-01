"""Gentle, keyless HTTP (copied from round8/cef): a generic User-Agent with no name or contact, ~1 request a second.

SEC's document archive (www.sec.gov) refuses a generic User-Agent, so only efts.sec.gov (full-text search) and
data.sec.gov are used. Nasdaq's public API (api.nasdaq.com) wants an Accept header and answers slowly at times.
"""
import json
import os
import ssl
import subprocess
import sys
import time
import urllib.parse
import urllib.request

UA = "research-script/1.0"
CA = os.environ.get("SSL_CERT_FILE") or "/root/.ccr/ca-bundle.crt"
CTX = ssl.create_default_context(cafile=CA if os.path.exists(CA) else None)
_last = [0.0]


def get(url, tries=5, pause=1.1, ok404=False, timeout=120, accept=None):
    """Bytes of url (None on 404 when ok404), waiting at least `pause` seconds since the previous request."""
    for i in range(tries):
        wait = _last[0] + pause - time.time()
        if wait > 0:
            time.sleep(wait)
        _last[0] = time.time()
        try:
            h = {"User-Agent": UA, "Accept-Encoding": "identity"}
            if accept:
                h["Accept"] = accept
            req = urllib.request.Request(url, headers=h)
            with urllib.request.urlopen(req, timeout=timeout, context=CTX) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code == 404 and ok404:
                return None
            print(f"retry {i + 1}: {url}: HTTP {e.code}", file=sys.stderr)
        except Exception as e:  # network hiccups: back off and retry
            print(f"retry {i + 1}: {url}: {e}", file=sys.stderr)
        time.sleep(8 * (i + 1))
    raise RuntimeError(f"failed: {url}")


def curl(url, tries=4, pause=1.1, timeout=150, accept="application/json"):
    """Bytes of url fetched with curl (Nasdaq's API answers curl but 403s Python's own client; same User-Agent)."""
    for i in range(tries):
        wait = _last[0] + pause - time.time()
        if wait > 0:
            time.sleep(wait)
        _last[0] = time.time()
        r = subprocess.run(["curl", "-s", "-m", str(timeout), "-A", UA, "-H", f"Accept: {accept}",
                            "-w", "\n%{http_code}", url], capture_output=True)
        body, _, code = r.stdout.rpartition(b"\n")
        if r.returncode == 0 and code == b"200":
            return body
        print(f"retry {i + 1}: {url}: curl {r.returncode} HTTP {code.decode(errors='replace')}", file=sys.stderr)
        time.sleep(10 * (i + 1))
    raise RuntimeError(f"failed: {url}")


def nasdaq(path, **params):
    """Parsed JSON from api.nasdaq.com (path like 'quote/XADEX/historical')."""
    return json.loads(curl(f"https://api.nasdaq.com/api/{path}?" + urllib.parse.urlencode(params)))


def efts(params):
    """One page of SEC full-text search (up to 100 hits a page) as parsed JSON."""
    return json.loads(get("https://efts.sec.gov/LATEST/search-index?" + urllib.parse.urlencode(params)))
