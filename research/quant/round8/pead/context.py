"""Context numbers (no bar): holding BTC and SOL over the scored years, from Yahoo's daily closes.

Writes context.json."""
import gzip
import json
import os

import numpy as np
import pandas as pd

S = '/tmp/claude-0/-home-user-ClaudeBot/f62d2d9a-0cec-5214-adbc-86d9abf319f5/scratchpad/r8pead/'
HERE = os.path.dirname(os.path.abspath(__file__)) + '/'
START, END = '2017-01-03', '2026-11-27'


def series(sym):
    r = json.load(gzip.open(S + f'yahoo/{sym}.json.gz'))['chart']['result'][0]
    idx = pd.to_datetime(r['timestamp'], unit='s', utc=True).tz_localize(None).normalize()
    return pd.Series(r['indicators']['adjclose'][0]['adjclose'], index=idx, dtype=float).dropna()


def perf(s):
    s = s[(s.index >= START) & (s.index <= END)]
    years = (s.index[-1] - s.index[0]).days / 365.25
    dd = s / s.cummax() - 1
    return {'from': str(s.index[0].date()), 'end_2000': round(2000 * s.iloc[-1] / s.iloc[0], 0),
            'cagr': round((s.iloc[-1] / s.iloc[0]) ** (1 / years) - 1, 4), 'max_dd': round(float(dd.min()), 4)}


def main():
    out = {'holding': {}}
    for sym in ('BTC-USD', 'SOL-USD'):
        x = perf(series(sym))
        x['note'] = f"from {x['from']}" + (' (first Yahoo day; not the same span)' if x['from'] > START else '')
        out['holding'][sym] = x
    sol = series('SOL-USD')
    sol = sol[(sol.index >= START) & (sol.index <= END)]
    years = (sol.index[-1] - sol.index[0]).days / 365.25
    staked = sol * np.exp(np.log(1.05) * (sol.index - sol.index[0]).days / 365.25)
    x = perf(staked)
    x['note'] = f"from {x['from']}, plus ~5% a year staking (assumed)"
    out['holding']['SOL staked'] = x
    out['sol_years'] = round(years, 2)
    json.dump(out, open(HERE + 'context.json', 'w'), indent=1)
    print(json.dumps(out, indent=1))


if __name__ == '__main__':
    main()
