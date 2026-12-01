"""Context only (PLAN.md section 8.4): $2,000 held in BTC and SOL over the scored years (2015-01-02 to 2026-11-27;
SOL from its first Yahoo day), and SOL staked at an assumed ~5% a year. Writes context.json (repo)."""
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402
import prepare  # noqa: E402


def hold(sym, start, end, extra=0.0):
    df = prepare.load_yahoo(sym)[0]
    s = df['adj'].dropna()
    s = s[(s.index >= start) & (s.index <= end)]
    years = (s.index[-1] - s.index[0]).days / 365.25
    w = (s / s.iloc[0]).values * (1 + extra) ** (np.arange(len(s)) / 365.25)
    dd = w / np.maximum.accumulate(w) - 1
    return {'from': str(s.index[0].date()), 'to': str(s.index[-1].date()), 'end_2000': round(2000 * w[-1], 0),
            'cagr': round(w[-1] ** (1 / years) - 1, 4), 'max_dd': round(float(dd.min()), 4)}


def main():
    end = pd.Timestamp('2026-11-27')
    out = {'BTC-USD': hold('BTC-USD', pd.Timestamp('2015-01-02'), end),
           'SOL-USD': hold('SOL-USD', pd.Timestamp('2015-01-02'), end),
           'SOL staked (+5% a year, assumed)': hold('SOL-USD', pd.Timestamp('2015-01-02'), end, extra=0.05),
           'SPY': hold('SPY', pd.Timestamp('2015-01-02'), end)}
    json.dump(out, open(common.HERE + 'context.json', 'w'), indent=1)
    print(json.dumps(out, indent=1))


if __name__ == '__main__':
    main()
