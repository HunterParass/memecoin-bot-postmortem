"""Download the US Treasury's daily bill rates (one CSV a year, 2000 - 2026) into <root>/treasury/, gently.

The bill-rate table starts in 2002; for 2000-2001 the par yield curve's "3 Mo" column is saved instead (yc_<y>.csv).

Usage: python -I fetch_tbill.py <scratch-root>
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import net  # noqa: E402

URL = ("https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/"
       "{y}/all?type={t}&field_tdr_date_value={y}&page&_format=csv")


def main(root):
    d = os.path.join(root, "treasury")
    os.makedirs(d, exist_ok=True)
    for y in range(2000, 2027):
        p = os.path.join(d, f"{y}.csv")
        if not os.path.exists(p):
            body = net.get(URL.format(y=y, t="daily_treasury_bill_rates"), pause=1.2)
            with open(p, "wb") as f:
                f.write(body)
        if os.path.getsize(p) == 0:
            q = os.path.join(d, f"yc_{y}.csv")
            if not os.path.exists(q):
                with open(q, "wb") as f:
                    f.write(net.get(URL.format(y=y, t="daily_treasury_yield_curve"), pause=1.2))
            print(y, "yield curve", os.path.getsize(q), flush=True)
        print(y, os.path.getsize(p), flush=True)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
