"""List the Binance archive (data.binance.vision) without downloading any price: every spot symbol, and for chosen
symbols the monthly kline files that exist. Metadata only (names, file names, sizes).

Usage:
  python -I listing.py symbols <out.json>                  every spot symbol with monthly klines
  python -I listing.py months <symbols.json> <interval> <out.json> [SYM ...]   monthly files per symbol

Gentle: one request at a time with a pause, User-Agent "research-script/1.0".
"""
import json
import re
import sys
import time
import urllib.parse
import urllib.request

BUCKET = "https://s3-ap-northeast-1.amazonaws.com/data.binance.vision"
UA = "research-script/1.0"
PAUSE = 0.35


def _get(url, tries=5):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.read().decode()
        except Exception as e:  # network hiccup: wait longer each time
            print(f"retry {i + 1}: {url}: {e}", file=sys.stderr)
            time.sleep(5 * (i + 1))
    raise RuntimeError(f"failed: {url}")


def list_prefix(prefix, delimiter=True):
    """All common prefixes (delimiter) or keys under prefix, following S3's marker pagination."""
    out, marker = [], ""
    while True:
        q = {"prefix": prefix, "marker": marker}
        if delimiter:
            q["delimiter"] = "/"
        xml = _get(BUCKET + "?" + urllib.parse.urlencode(q))
        if delimiter:
            items = re.findall(r"<Prefix>([^<]+)</Prefix></CommonPrefixes>", xml)
        else:
            items = re.findall(r"<Key>([^<]+)</Key>", xml)    # newer entries carry extra checksum fields
        out += items
        trunc = "<IsTruncated>true</IsTruncated>" in xml
        time.sleep(PAUSE)
        if not trunc:
            return out
        nm = re.search(r"<NextMarker>([^<]+)</NextMarker>", xml)
        marker = nm.group(1) if nm else items[-1]


def main():
    mode = sys.argv[1]
    if mode == "symbols":
        pref = list_prefix("data/spot/monthly/klines/")
        syms = sorted(p.rstrip("/").split("/")[-1] for p in pref)
        json.dump(syms, open(sys.argv[2], "w"))
        print(len(syms), "symbols")
    elif mode == "months":
        syms = json.load(open(sys.argv[2]))
        interval = sys.argv[3]
        out_path = sys.argv[4]
        try:
            res = json.load(open(out_path))
        except FileNotFoundError:
            res = {}
        for s in syms:
            if s in res:
                continue
            keys = list_prefix(f"data/spot/monthly/klines/{s}/{interval}/", delimiter=False)
            res[s] = sorted(k.split("-")[-2] + "-" + k.split("-")[-1][:2] for k in keys if k.endswith(".zip"))
            if len(res) % 25 == 0:
                json.dump(res, open(out_path, "w"))
                print(len(res), "listed", file=sys.stderr)
        json.dump(res, open(out_path, "w"))
        print(len(res), "symbols listed")


if __name__ == "__main__":
    main()
