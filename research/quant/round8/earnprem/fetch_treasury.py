"""The 13-week T-bill rate (bank discount, percent; the same rate as Yahoo's ^IRX) from the US Treasury's daily
T-bill rate files, one keyless request per year, 2003-2026 (Amendment 1). Raw CSVs go to scratch treasury/."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402

if __name__ == '__main__':
    d = common.S + 'treasury/'
    os.makedirs(d, exist_ok=True)
    for y in range(2003, 2027):
        url = (f'https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/'
               f'{y}/all?type=daily_treasury_bill_rates&field_tdr_date_value={y}&page&_format=csv')
        print(y, common.get(url, d + f'{y}.csv', min_gap=1.5), flush=True)
