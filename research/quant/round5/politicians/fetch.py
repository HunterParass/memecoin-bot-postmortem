"""Polite downloader for public, keyless files (no logins, no keys).

Usage: python -I fetch.py --out DIR --sleep 1.5 URL [URL ...]
       python -I fetch.py --out DIR --sleep 1.5 --list urls.tsv   (lines: url<TAB>filename)

Each file is saved under DIR (a new, empty folder for each source). Files already there are skipped, so a run can
be resumed. One request at a time, with a pause between requests.
"""
import argparse
import gzip
import os
import ssl
import sys
import time
import urllib.error
import urllib.request

UA = "Mozilla/5.0 (research script; public files only)"


def get(url, timeout=90, tries=3):
    ctx = ssl.create_default_context(cafile=os.environ.get("SSL_CERT_FILE"))
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=timeout, context=ctx) as r:
                return r.status, r.read()
        except urllib.error.HTTPError as e:
            if e.code in (404, 403, 410):
                return e.code, b""
            last = e
        except Exception as e:  # network hiccup: back off and retry
            last = e
        time.sleep(5 * (i + 1))
    print(f"FAIL {url}: {last}", file=sys.stderr)
    return None, b""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--sleep", type=float, default=1.5)
    ap.add_argument("--list")
    ap.add_argument("--gzip", action="store_true", help="save each file gzipped (NAME.gz)")
    ap.add_argument("urls", nargs="*")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    jobs = []
    if a.list:
        for line in open(a.list):
            line = line.rstrip("\n")
            if line:
                u, name = line.split("\t")
                jobs.append((u, name))
    for u in a.urls:
        jobs.append((u, u.rstrip("/").split("/")[-1].split("?")[0] or "index"))
    n_ok = n_skip = n_miss = 0
    for k, (u, name) in enumerate(jobs):
        path = os.path.join(a.out, name + (".gz" if a.gzip else ""))
        if os.path.exists(path) or os.path.exists(path + ".missing"):
            n_skip += 1
            continue
        status, body = get(u)
        if status == 200:
            with (gzip.open if a.gzip else open)(path + ".part", "wb") as f:
                f.write(body)
            os.replace(path + ".part", path)
            n_ok += 1
        else:
            open(path + ".missing", "w").write(f"{status}\n")
            n_miss += 1
        if k % 200 == 0:
            print(f"{k}/{len(jobs)} ok {n_ok} skip {n_skip} missing {n_miss}", flush=True)
        time.sleep(a.sleep)
    print(f"done ok {n_ok} skip {n_skip} missing {n_miss}", flush=True)


if __name__ == "__main__":
    main()
