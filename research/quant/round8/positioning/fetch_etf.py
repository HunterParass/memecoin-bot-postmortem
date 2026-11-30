"""Download Farside Investors' public US spot-ETF daily flow tables (two page loads; no login; attributed)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script dir
from common import get, raw_dir

PAGES = {
    "BTC": "https://farside.co.uk/bitcoin-etf-flow-all-data/",
    "ETH": "https://farside.co.uk/ethereum-etf-flow-all-data/",
}

if __name__ == "__main__":
    d = raw_dir("farside")
    for coin, url in PAGES.items():
        b = get(url)
        (d / f"{coin}.html").write_bytes(b)
        print(coin, len(b), "bytes")
