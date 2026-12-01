"""Data checks (PLAN.md section 10) -> checks.json. Prints no return levels: only counts, gaps and differences."""
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402
import engine  # noqa: E402


def main():
    out = {}
    au = common.load_auctions()
    r, cal = engine.panel()
    a = engine.auction_positions(cal, au)
    cnt = au.groupby([au.auction_date.dt.year, 'term']).size().unstack(fill_value=0)
    out['auctions_per_year'] = {int(y): {int(k): int(v) for k, v in row.items()} for y, row in cnt.iterrows()}
    out['auctions_total'] = int(len(au))
    out['auctions_by_source'] = {k: int(v) for k, v in au.source.value_counts().items()}
    out['auction_dates_not_trading_days'] = [str(d.date()) for d in a[a.moved & (a.auction_date <= r.index[-1])]
                                             .auction_date]
    out['missing_amounts'] = [str(d.date()) for d in au[au.amount.isna()].auction_date]
    ann_gap = (au.auction_date - au.announce_date).dt.days
    out['announce_days_before_auction'] = dict(min=int(ann_gap.min()), median=float(ann_gap.median()),
                                               max=int(ann_gap.max()), missing=int(ann_gap.isna().sum()))

    out['panel'] = dict(first=str(r.index[0].date()), last=str(r.index[-1].date()), days=int(len(r)),
                        nan=int(r[['IEF', 'TLT', 'BILL']].isna().sum().sum()), spy_nan=int(r.SPY.isna().sum()))
    gaps = pd.Series(r.index[1:] - r.index[:-1], index=r.index[1:]).dt.days
    out['calendar_gaps_over_4_days'] = [str(d.date()) for d in gaps[gaps > 4].index]
    p = {t: common.load_prices(t) for t in ['IEF', 'TLT', 'SPY']}
    out['same_dates_IEF_TLT'] = bool(p['IEF'].index.equals(p['TLT'].index))
    out['SPY_dates_not_in_IEF_after_2002_07_26'] = [str(d.date()) for d in
                                                    p['SPY'].index[p['SPY'].index >= '2002-07-26']
                                                    .difference(p['IEF'].index)]
    big = {}
    for t in ['IEF', 'TLT']:
        x = r[t]
        big[t] = [str(d.date()) for d in x[x.abs() > 0.05].index]
    out['daily_moves_over_5pct'] = big

    for t in ['IEF', 'TLT', 'SPY']:
        dv = common.load_dividends(t)
        out[f'dividends_per_year_{t}'] = {int(k): int(v) for k, v in dv.groupby(dv.index.year).size().items()}
        nas = common.load_dividends_nasdaq(t)
        out[f'dividends_per_year_nasdaq_only_{t}'] = {int(k): int(v) for k, v in
                                                       nas.groupby(nas.index.year).size().items()}
        yah = common.load_yahoo(t)[1]
        both = nas.index.intersection(yah.index)
        out[f'dividend_amount_max_abs_diff_nasdaq_vs_yahoo_{t}'] = float((nas[both] - yah[both]).abs().max()) \
            if len(both) else None
        # Ex-date check: the price change on ex-dates minus on the day before, against the dividend (as % of price).
        pr = p[t]
        ex = [d for d in dv.index if d in pr.index and d >= pd.Timestamp('2003-01-01')]
        drop = np.array([(pr.shift(1)[d] - pr[d]) / pr.shift(1)[d] for d in ex])
        divp = np.array([dv[d] / pr.shift(1)[d] for d in ex])
        slope = float(np.polyfit(divp, drop, 1)[0]) if len(ex) > 10 else None
        out[f'exdate_drop_vs_dividend_slope_{t}'] = slope

    # Cross-check against Yahoo's dividend-adjusted closes: differences only.
    for t in ['IEF', 'TLT', 'SPY']:
        try:
            y, _ = common.load_yahoo(t)
        except (OSError, KeyError, ValueError) as e:
            out[f'yahoo_{t}'] = 'unavailable: ' + type(e).__name__
            continue
        ya = y.adjclose.pct_change().dropna()
        mine = r[t].dropna()
        j = mine.index.intersection(ya.index)
        diff = (mine[j] - ya[j])
        yd = (np.log1p(mine[j]).groupby(j.year).sum() - np.log1p(ya[j]).groupby(j.year).sum())
        out[f'yahoo_{t}'] = dict(common_days=int(len(j)), corr=float(np.corrcoef(mine[j], ya[j])[0, 1]),
                                 max_abs_daily_diff=float(diff.abs().max()),
                                 days_diff_over_0_1pct=int((diff.abs() > 0.001).sum()),
                                 yearly_log_diff_max_abs=float(yd.abs().max()),
                                 yearly_log_diff={int(k): round(float(v), 5) for k, v in yd.items()})

    c = common.load_curve()
    for col in ['3 Mo', '10 Yr', '20 Yr', '30 Yr']:
        s = c[col]
        out[f'curve_{col}'] = dict(first=str(s.dropna().index[0].date()), last=str(s.dropna().index[-1].date()),
                                   missing_after_first=int(s[s.index >= s.dropna().index[0]].isna().sum()))
    bill_days_ffill = int((~r.index.isin(c['3 Mo'].dropna().index)).sum())
    out['trading_days_without_a_3mo_yield'] = bill_days_ffill
    with open(common.HERE + 'checks.json', 'w') as f:
        json.dump(out, f, indent=1)
    for k, v in out.items():
        if k not in ('auctions_per_year',) and not k.startswith('dividends_per_year'):
            print(k, json.dumps(v)[:400])


if __name__ == '__main__':
    main()
