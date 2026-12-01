"""Data check before scoring (no return computed): discounts that look like share-basis errors, and counts.

Usage: python -I datacheck.py <scratch-root>
Prints every BDC-decision with a discount beyond -50% / +50%, or a change of more than 30 points from the previous
decision, and the number of eligible BDCs and discounts at each quarterly decision. Writes nothing.
"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import core  # noqa: E402


def main(root):
    p = core.Panel(root)
    decs = p.decision_days()
    sig = p.signals(decs)
    for k, d in enumerate(decs):
        x = sig["delta"][k]
        flag = []
        for i in np.nonzero(~np.isnan(x))[0]:
            prev = sig["delta"][k - 1, i] if k else np.nan
            if abs(x[i]) > 0.5 or (not np.isnan(prev) and abs(x[i] - prev) > 0.3):
                flag.append(f"{p.tickers[i]} {x[i]:+.2f} (prev {prev:+.2f})")
        print(p.days[d], "discounts", int((~np.isnan(x)).sum()), "eligible", int(sig["elig"][k].sum()),
              "| flags:", "; ".join(flag))


if __name__ == "__main__":
    main(sys.argv[1])
