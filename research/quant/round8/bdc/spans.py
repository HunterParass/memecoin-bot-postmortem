"""Data check (no return computed): which source has each ticker, the date span, and Yahoo's company name.

Usage: python -I spans.py <scratch-root>
"""
import csv
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import prepare  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))


def main(root):
    for r in csv.DictReader(open(os.path.join(HERE, "universe.csv"))):
        for t in [r["ticker"]] + r["old_tickers"].split():
            n = prepare.load_nasdaq(root, t)
            y = prepare.load_yahoo(root, t)
            ns = f"{min(n)}..{max(n)} ({len(n)})" if n else "-"
            ys = f"{min(y['px'])}..{max(y['px'])} ({len(y['px'])}) div {len(y['div'])} split {len(y['split'])}" \
                if y and y["px"] else "-"
            print(f"{t:5s} bdc_from {r['bdc_from']} end {r['n54c'] or '-':10s} | nasdaq {ns:32s} | yahoo {ys} |"
                  f" {(y or {}).get('name', '')[:40]}")


if __name__ == "__main__":
    main(sys.argv[1])
