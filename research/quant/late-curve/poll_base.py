"""The auditor's version: the same rule on the scanner's own 5-s clock (decide at the first look whose last
visible trade, ts <= look - 1, is at 0.99-1.01 G; fill 2 s after the look). Rebuilt here, with its halves."""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import data  # noqa: E402
import lc  # noqa: E402
import qlab  # noqa: E402

POLL = (5.0, 0.0, 1.0)
if __name__ == "__main__":
    coins = data.load()
    for lat in (2.0, 3.0, 5.0):
        rows = lc.run(coins, lc.params(poll=POLL, lat=lat))
        a, b = data.halves(rows)
        print(qlab.report(f"5-s look, 99%, lat {lat:g}", rows, 68))
        print(f"   Aug 10-30 {len(a)} {lc.mean(a):+.2f} (w/o top 1% {lc.wo_top(a):+.2f}); Aug 31 - Sep 13 {len(b)} {lc.mean(b):+.2f} "
              f"(w/o top 1% {lc.wo_top(b):+.2f})")
