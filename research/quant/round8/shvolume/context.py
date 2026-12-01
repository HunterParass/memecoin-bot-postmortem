"""Context numbers (no bar) over the scored span (Jan 4, 2021 - Nov 30, 2026): SPY with dividends and SOL from
Yahoo, BTC from Coinbase's public daily candles, SOL staked (+5% a year, assumed). Writes context.json."""
import glob
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402

START, END = '2021-01-04', '2026-11-30'


def yahoo(sym):
    r = json.load(open(common.S + f'yahoo/{sym}.json'))['chart']['result'][0]
    idx = pd.to_datetime(r['timestamp'], unit='s', utc=True).tz_localize(None).normalize()
    s = pd.Series(r['indicators']['adjclose'][0]['adjclose'], index=idx, dtype=float).dropna()
    return s[~s.index.duplicated(keep='last')]


def coinbase(sym):
    rows = []
    for f in sorted(glob.glob(common.S + f'coinbase/{sym}_*.json')):
        rows += json.load(open(f))
    df = pd.DataFrame(rows, columns=['time', 'low', 'high', 'open', 'close', 'volume'])
    s = pd.Series(df['close'].values, index=pd.to_datetime(df['time'], unit='s')).sort_index()
    return s[~s.index.duplicated(keep='last')]


def perf(s, extra=0.0):
    s = s[(s.index >= START) & (s.index <= END)]
    days = (s.index - s.index[0]).days.values
    s = s * np.exp(np.log1p(extra) * days / 365.25)
    years = days[-1] / 365.25
    return {'from': str(s.index[0].date()), 'to': str(s.index[-1].date()),
            'end_2000': round(float(2000 * s.iloc[-1] / s.iloc[0]), 0),
            'cagr': round(float((s.iloc[-1] / s.iloc[0]) ** (1 / years) - 1), 4),
            'max_dd': round(float((s / s.cummax() - 1).min()), 4)}


def main():
    out = {'SPY with dividends (Yahoo)': perf(yahoo('SPY')), 'BTC (Coinbase)': perf(coinbase('BTC-USD')),
           'SOL (Yahoo)': perf(yahoo('SOL-USD')), 'SOL staked, +5% a year (assumed)': perf(yahoo('SOL-USD'), 0.05)}
    json.dump(out, open(common.HERE + 'context.json', 'w'), indent=1)
    print(json.dumps(out, indent=1))


if __name__ == '__main__':
    main()
