"""Build the daily panel with round8/cef's prepare.py (copied here unchanged), ending on Nov 25, 2026 as round8/cef's
did (its Amendment 4). Nasdaq has since added the half day of Nov 27, 2026 to its price histories (prices for most
funds, NAVs for about two thirds), which would move the last decision date to Nov 27; the code is not changed, only
its END constant is set before it runs.

Usage: python -I -B panel.py <scratch-root>     -> <root>/panel/panel.npz and checks.json here
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import prepare  # noqa: E402

if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    prepare.END = "2026-11-25"
    prepare.main(sys.argv[1])
