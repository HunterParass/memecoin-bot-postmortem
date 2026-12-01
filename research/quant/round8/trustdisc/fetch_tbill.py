"""Download the US Treasury's daily bill rates (one CSV a year, 2017 - 2026) into <root>/treasury/, gently.

Usage: python -I -B fetch_tbill.py <scratch-root>
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from net import get  # noqa: E402

URL = ("https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/"
       "{y}/all?type=daily_treasury_bill_rates&field_tdr_date_value={y}&page&_format=csv")


def main(root):
    d = os.path.join(root, "treasury")
    os.makedirs(d, exist_ok=True)
    for y in range(2017, 2027):
        p = os.path.join(d, f"{y}.csv")
        if not os.path.exists(p):
            st, body = get(URL.format(y=y), min_gap=1.2)
            if st != 200:
                print(y, "status", st)
                continue
            with open(p, "wb") as f:
                f.write(body)
        print(y, os.path.getsize(p), flush=True)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
