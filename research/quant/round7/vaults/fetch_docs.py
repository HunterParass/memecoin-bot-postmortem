"""Download the Hyperliquid documentation pages this study cites (fees, vault rules, API) as plain Markdown.

Usage: python -I fetch_docs.py --out <empty scratch folder>
Public pages only, one request every 1.2 s, generic User-Agent.
"""
import argparse
import os
import time
import urllib.request

BASE = "https://hyperliquid.gitbook.io/hyperliquid-docs/"
PAGES = [
    "hypercore/vaults",
    "hypercore/vaults/protocol-vaults",
    "hypercore/vaults/hypercore-vaults-legacy",
    "hypercore/vaults/for-vault-leaders-legacy",
    "hypercore/vaults/for-vault-depositors-legacy",
    "for-developers/api/info-endpoint",
    "for-developers/api/info-endpoint/perpetuals",
    "for-developers/api/rate-limits-and-user-limits",
    "trading/fees",
    "historical-data",
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)
    for p in PAGES:
        url = BASE + p + ".md"
        req = urllib.request.Request(url, headers={"User-Agent": "research-script/1.0"})
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                body = r.read()
        except Exception as e:  # keep going: a missing page is reported, not fatal
            print("FAIL", url, e)
            body = b""
        fn = os.path.join(args.out, p.replace("/", "_") + ".md")
        with open(fn, "wb") as f:
            f.write(body)
        print(len(body), fn)
        time.sleep(1.2)


if __name__ == "__main__":
    main()
