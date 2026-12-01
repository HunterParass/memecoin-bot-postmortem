"""Download the inputs of universe.py: today's listed securities (Nasdaq Trader) and Nasdaq's fund screener pages
that hold the five-letter "X...X" NAV symbols, gently.

Usage: python -I fetch_lists.py <scratch-root>
  <root>/nasdaqtrader/{nasdaqlisted,otherlisted}.txt
  <root>/screener/mf_<offset>.json   pages of 1,000 around the X symbols (the screener sorts by symbol, though not
                                     always stably, so a margin of pages is fetched on each side)
The study's run (Nov 30, 2026) fetched the same files by hand with curl; a rerun gives the lists as of its own day.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import net  # noqa: E402


def main(root):
    d = os.path.join(root, "nasdaqtrader")
    os.makedirs(d, exist_ok=True)
    for f in ("nasdaqlisted.txt", "otherlisted.txt"):
        body = net.curl(f"https://www.nasdaqtrader.com/dynamic/symdir/{f}", accept="text/plain")
        open(os.path.join(d, f), "wb").write(body)
    s = os.path.join(root, "screener")
    os.makedirs(s, exist_ok=True)
    first = json.loads(net.curl("https://api.nasdaq.com/api/screener/mutualfunds?tableonly=true&limit=1&offset=0"))
    total = first["data"]["records"]["totalrecords"]
    # find the first offset whose symbol is at or after "X" by bisection on single-row pages
    lo, hi = 0, total - 1
    while hi - lo > 500:
        mid = (lo + hi) // 2
        j = json.loads(net.curl(f"https://api.nasdaq.com/api/screener/mutualfunds?tableonly=true&limit=1&offset={mid}"))
        sym = j["data"]["records"]["data"]["rows"][0]["symbol"]
        lo, hi = (mid, hi) if sym < "X" else (lo, mid)
    for off in range(max(0, lo - 1000), min(total, hi + 2000), 1000):
        body = net.curl(f"https://api.nasdaq.com/api/screener/mutualfunds?tableonly=true&limit=1000&offset={off}")
        open(os.path.join(s, f"mf_{off}.json"), "wb").write(body)
        print("screener page", off, flush=True)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
