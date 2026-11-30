"""Data check (prices only, no strategy returns): print Yahoo's close and adjusted close around given dates.

Usage: inspect_prices.py TICKER:YYYY-MM-DD [...]
"""
import gzip
import json
import sys

import pandas as pd

S = '/tmp/claude-0/-home-user-ClaudeBot/f62d2d9a-0cec-5214-adbc-86d9abf319f5/scratchpad/r8pead/'

for arg in sys.argv[1:]:
    t, d = arg.split(':')
    r = json.load(gzip.open(S + f"yahoo/{t.replace('.', '-')}.json.gz"))['chart']['result'][0]
    idx = pd.to_datetime(r['timestamp'], unit='s', utc=True).tz_convert('America/New_York').normalize()
    df = pd.DataFrame({'close': r['indicators']['quote'][0]['close'],
                       'adj': r['indicators']['adjclose'][0]['adjclose']}, index=idx.tz_localize(None))
    df['r_close'] = df['close'].pct_change()
    df['r_adj'] = df['adj'].pct_change()
    k = df.index.searchsorted(pd.Timestamp(d))
    print(t, d)
    print(df.iloc[max(k - 3, 0):k + 3].round(4).to_string())
    ev = r.get('events', {})
    for kind in ('splits', 'dividends'):
        for v in ev.get(kind, {}).values():
            when = pd.Timestamp(v['date'], unit='s')
            if abs((when - pd.Timestamp(d)).days) < 10:
                print('  event', kind, when.date(), {x: v[x] for x in v if x != 'date'})
