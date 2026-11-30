"""Gentle, keyless HTTP for this study: a generic User-Agent with no name or contact, about one request a second.

SEC's document archive (www.sec.gov/Archives) refuses this generic User-Agent (403, Nov 30 2026), so it is never
used; SEC's full-text search (efts.sec.gov) and its JSON APIs (data.sec.gov) answer it and are used instead.
Usage as a probe: python -I net.py efts '<query string>'   (prints the hit count and the first few hits)
"""
import json
import os
import ssl
import sys
import time
import urllib.parse
import urllib.request

UA = "research-script/1.0"
CA = os.environ.get("SSL_CERT_FILE") or "/root/.ccr/ca-bundle.crt"
CTX = ssl.create_default_context(cafile=CA if os.path.exists(CA) else None)
_last = [0.0]


def get(url, tries=6, pause=1.1, ok404=False):
    """Bytes of url (None on 404 when ok404), waiting at least `pause` seconds since the previous request."""
    for i in range(tries):
        wait = _last[0] + pause - time.time()
        if wait > 0:
            time.sleep(wait)
        _last[0] = time.time()
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Encoding": "identity"})
            with urllib.request.urlopen(req, timeout=120, context=CTX) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code == 404 and ok404:
                return None
            print(f"retry {i + 1}: {url}: HTTP {e.code}", file=sys.stderr)
        except Exception as e:  # network hiccups: back off and retry
            print(f"retry {i + 1}: {url}: {e}", file=sys.stderr)
        time.sleep(8 * (i + 1))
    raise RuntimeError(f"failed: {url}")


def efts(params):
    """One page of SEC full-text search (100 hits a page) as parsed JSON."""
    return json.loads(get("https://efts.sec.gov/LATEST/search-index?" + urllib.parse.urlencode(params)))


if __name__ == "__main__" and len(sys.argv) > 2 and sys.argv[1] == "efts":
    j = efts(dict(urllib.parse.parse_qsl(sys.argv[2])))
    h = j["hits"]
    print(h["total"], len(h["hits"]))
    for x in h["hits"][:5]:
        s = x["_source"]
        print(" ", x["_id"], s["form"], s["file_date"], s["display_names"], s.get("sics"), s.get("items"))
