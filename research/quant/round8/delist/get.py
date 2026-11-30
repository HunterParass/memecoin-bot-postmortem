"""Download one public URL to a file, gently (generic User-Agent, one request at a time).

Usage: python -I get.py URL OUTFILE
"""
import sys
import time
import urllib.request

UA = "research-script"


def get(url, out=None, tries=3, timeout=120):
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                data = r.read()
            if out:
                with open(out, "wb") as f:
                    f.write(data)
            return data
        except Exception as e:  # network errors: retry slowly; a refusal or a missing file: give up
            last = e
            if getattr(e, "code", None) in (403, 404, 451):
                break
            time.sleep(2 + 3 * i)
    raise last


if __name__ == "__main__":
    d = get(sys.argv[1], sys.argv[2])
    print(len(d), "bytes")
