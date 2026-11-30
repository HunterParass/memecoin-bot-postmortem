"""Ex-dividend dates from Nasdaq's public dividend history (Nasdaq-listed stocks only; other symbols get an empty
reply), for the dividend-timing check (PLAN.md Amendment 4). One request per ticker, 2 s apart (the chart download runs
at the same time, so Nasdaq sees under 1 request a second in all). Raw gzipped JSON goes to scratch nasdaq_div/."""
import os
import sys
import urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402


def main():
    d = common.S + 'nasdaq_div/'
    os.makedirs(d, exist_ok=True)
    ticks = [r['ticker'].replace('.', '/') for r in common.usable_tickers()]
    ok = 0
    for n, t in enumerate(dict.fromkeys(ticks)):
        url = f'https://api.nasdaq.com/api/quote/{urllib.parse.quote(t, safe="")}/dividends?assetclass=stocks'
        code = common.get_gz(url, d + t.replace('/', '.') + '.json.gz', min_gap=2.0)
        ok += code in (200, -1)
        if n % 100 == 0:
            print(n, t, flush=True)
    print('done', ok, flush=True)


if __name__ == '__main__':
    main()
