"""Gentle keyless HTTP with a generic User-Agent (no name, email or contact).

SEC: only data.sec.gov and efts.sec.gov (www.sec.gov refuses a generic User-Agent). Nasdaq's public API answers curl
but refuses Python's own client, so it goes through curl with the same User-Agent and at least 2 s between requests.
"""
import subprocess
import sys
import time
import urllib.error
import urllib.request

UA = "research-script/1.0"
_last = {}


def _pace(host, min_gap):
    wait = _last.get(host, 0) + min_gap - time.time()
    if wait > 0:
        time.sleep(wait)
    _last[host] = time.time()


def get(url, min_gap=1.0, tries=3, headers=None):
    """(status, bytes) of url, waiting at least min_gap seconds since the last request to the same host."""
    host = url.split("/")[2]
    for attempt in range(tries):
        _pace(host, min_gap)
        req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "*/*", **(headers or {})})
        try:
            with urllib.request.urlopen(req, timeout=90) as r:
                return r.status, r.read()
        except urllib.error.HTTPError as e:
            if e.code in (400, 403, 404, 429):
                return e.code, b""
            print(f"retry {attempt + 1}: {url}: HTTP {e.code}", file=sys.stderr)
        except Exception as e:  # network hiccup: back off and retry
            print(f"retry {attempt + 1}: {url}: {e}", file=sys.stderr)
        time.sleep(5 * (attempt + 1))
    return None, b""


def curl(url, min_gap=2.2, tries=3, timeout=150, accept="application/json"):
    """(status, bytes) of url fetched with curl, at least min_gap seconds after the last request to the host."""
    host = url.split("/")[2]
    code = b""
    for attempt in range(tries):
        _pace(host, min_gap)
        r = subprocess.run(["curl", "-s", "-m", str(timeout), "-A", UA, "-H", f"Accept: {accept}",
                            "-w", "\n%{http_code}", url], capture_output=True)
        body, _, code = r.stdout.rpartition(b"\n")
        if r.returncode == 0 and code == b"200":
            return 200, body
        if code in (b"404", b"429", b"403"):
            return int(code), b""
        print(f"retry {attempt + 1}: {url}: curl {r.returncode} HTTP {code.decode(errors='replace')}",
              file=sys.stderr)
        time.sleep(10 * (attempt + 1))
    return (int(code) if code.isdigit() else None), b""
