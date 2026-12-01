"""Price cross-check (PLAN.md section 2): Nasdaq's public chart API for 150 randomly drawn event tickers that still
trade (current S&P 500 members), Nov 2016 - Nov 2026, against Yahoo's split-adjusted closes: the share of
stock-days whose close-to-close moves differ by more than 0.5 and 2 points, and the moves of both on split ex-days.
Usage: nasdaq_check.py fetch | compare. Raw gzipped JSON in scratch nasdaq/. Writes nasdaq_check.json (repo)."""
import csv
import gzip
import json
import os
import sys
import urllib.parse

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402
import core  # noqa: E402


def tickers():
    ev = pd.read_csv(common.HERE + 'events.csv', dtype={'cik': str})
    cur = {r['ticker'] for r in csv.DictReader(open(common.PEAD + 'universe_tickers.csv')) if r['is_current'] == '1'}
    t = sorted(set(ev.loc[ev['eligible'] == 1, 'ticker']) & cur)
    rng = np.random.default_rng(core.SEED)
    return sorted(rng.choice(t, size=min(150, len(t)), replace=False))


def fetch():
    d = common.S + 'nasdaq/'
    os.makedirs(d, exist_ok=True)
    for n, t in enumerate(tickers()):
        sym = t.replace('.', '/')
        url = (f'https://api.nasdaq.com/api/quote/{urllib.parse.quote(sym, safe="")}/chart?assetclass=stocks'
               '&fromdate=2016-11-28&todate=2026-11-30')
        code = common.get_gz(url, d + t + '.json.gz', min_gap=1.2)
        if code not in (200, -1):
            print('nasdaq', t, code, flush=True)
        if n % 25 == 0:
            print(n, t, flush=True)


def compare():
    p = core.load_panel(common.S + 'panel/panel.npz')
    cal = p['dates']
    col = {t: j for j, t in enumerate(p['ticks'])}
    sc = pd.read_csv(common.HERE + 'split_candidates.csv', dtype=str)
    diffs05 = diffs2 = total = 0
    used, exd = [], []
    for t in tickers():
        f = common.S + f'nasdaq/{t}.json.gz'
        if not os.path.exists(f) or t not in col:
            continue
        try:
            rows = json.load(gzip.open(f))['data']['chart']
        except Exception:  # noqa: BLE001
            continue
        if not rows:
            continue
        nq = pd.Series({pd.Timestamp(r['z']['dateTime']): float(r['z']['close'].replace(',', '')) for r in rows})
        nq = nq[~nq.index.duplicated()].sort_index()
        j = col[t]
        y = pd.Series(p['close'][:, j], index=cal).dropna()
        both = pd.concat([y, nq], axis=1, join='inner').dropna()
        if len(both) < 100:
            continue
        r = both.pct_change().dropna()
        dlt = (r.iloc[:, 0] - r.iloc[:, 1]).abs()
        diffs05 += int((dlt > 0.005).sum())
        diffs2 += int((dlt > 0.02).sum())
        total += len(dlt)
        used.append(t)
        for ex in sc.loc[sc['ticker'] == t, 'ex_date']:
            d = pd.Timestamp(ex)
            if d in r.index:
                exd.append([t, ex, round(float(r.loc[d].iloc[0]), 4), round(float(r.loc[d].iloc[1]), 4)])
    out = {'tickers_compared': len(used), 'stock_days': total,
           'share_moves_differ_over_0.5pt': round(diffs05 / max(total, 1), 5),
           'share_moves_differ_over_2pt': round(diffs2 / max(total, 1), 5),
           'split_exdays_yahoo_vs_nasdaq_move': exd}
    json.dump(out, open(common.HERE + 'nasdaq_check.json', 'w'), indent=1)
    print(json.dumps(out, indent=1))


if __name__ == '__main__':
    {'fetch': fetch, 'compare': compare}[sys.argv[1]]()
