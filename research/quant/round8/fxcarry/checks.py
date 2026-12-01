"""Data checks before any rule's return is computed (PLAN.md section 11) -> checks.json."""
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402

ALL = C.G10 + C.EM


def main():
    out = {}
    daily = C.usd_per_unit_daily(ALL)
    first = {c: str(daily[c].first_valid_index().date()) for c in ALL}
    last = {c: str(daily[c].last_valid_index().date()) for c in ALL}
    spot, me, fills = C.month_end_spot(daily)
    out['ecb'] = {'first_day': first, 'last_day': last, 'month_ends': len(me),
                  'first_month_end': str(me.iloc[0].date()), 'last_month_end': str(me.iloc[-1].date()),
                  'month_end_fills': fills}

    # ECB vs H.10 at the same month-ends (H.10: the last noon rate on or before the ECB month-end day)
    h10 = C.load_h10()
    cmp = {}
    for c in [x for x in ALL if x in h10.columns]:
        hs = h10[c].dropna()
        vals = {}
        for m, day in me.items():
            s = hs.loc[:day]
            if len(s) and (day - s.index[-1]).days <= 4:
                vals[m] = s.iloc[-1]
        h = pd.Series(vals)
        e = spot[c].reindex(h.index)
        rh, re_ = h.pct_change(), e.pct_change()
        ok = rh.notna() & re_.notna()
        gap = (rh[ok] - re_[ok]).abs() * 100
        cmp[c] = {'months': int(ok.sum()), 'corr': round(float(np.corrcoef(rh[ok], re_[ok])[0, 1]), 4),
                  'median_abs_gap_pts': round(float(gap.median()), 3), 'max_abs_gap_pts': round(float(gap.max()), 2),
                  'months_gap_over_1.5': int((gap > 1.5).sum()),
                  'pass': bool(np.corrcoef(rh[ok], re_[ok])[0, 1] >= 0.98 and gap.median() <= 0.5)}
    out['ecb_vs_h10'] = cmp

    # OECD rates: coverage, fills, gaps; against BIS policy rates
    a, b = C.load_oecd('IR3TIB'), C.load_oecd('IRSTCI')
    cov = {}
    for c in ALL:
        s = a[c].dropna() if c in a else pd.Series(dtype=float)
        rng = pd.period_range('1998-12', '2026-10', freq='M')
        cov[c] = {'ir3tib_first': str(s.index[0]) if len(s) else None, 'ir3tib_last': str(s.index[-1]) if len(s)
                  else None, 'missing_Dec1998_Oct2026': int(sum(1 for m in rng if m not in s.index)),
                  'irstci_first': str(b[c].dropna().index[0]) if c in b and b[c].notna().any() else None,
                  'irstci_last': str(b[c].dropna().index[-1]) if c in b and b[c].notna().any() else None}
    panel, rfills, gaps = C.rates_panel(ALL)
    out['oecd'] = {'coverage': cov, 'fills': rfills, 'gaps_after_fills': gaps}
    pol = C.load_bis_daily(ALL)
    pol_m = pol.ffill().groupby(pol.index.to_period('M')).mean()
    corr = {}
    for c in ALL:
        x = panel[c].dropna()
        y = pol_m[c].reindex(x.index) if c in pol_m else None
        if y is None:
            continue
        ok = y.notna()
        corr[c] = {'months': int(ok.sum()), 'level_corr': round(float(np.corrcoef(x[ok], y[ok])[0, 1]), 3),
                   'mean_gap_pts': round(float((x[ok] - y[ok]).mean()), 2)}
    out['oecd_vs_bis_policy'] = corr
    # rank agreement, G10: OECD month m-2 against the policy rate at the end of m-1
    pol_end = pol.ffill().groupby(pol.index.to_period('M')).last()
    rhos = []
    for m in pd.period_range('1999-02', '2026-11', freq='M'):
        if m - 2 in panel.index and m - 1 in pol_end.index:
            x = panel.loc[m - 2, C.G10]
            y = pol_end.loc[m - 1, C.G10]
            if x.notna().all() and y.notna().all():
                rhos.append(x.rank().corr(y.rank()))
    out['carry_rank_agreement_oecd_vs_policy'] = {'months': len(rhos), 'mean_spearman': round(float(np.mean(rhos)), 3),
                                                  'share_months_rho_ge_0.8':
                                                      round(float(np.mean(np.array(rhos) >= 0.8)), 3)}

    # T-bills
    rf, h15, tm = C.tbill_monthly()
    ov = pd.period_range('2002-01', '2006-12', freq='M')
    g = (h15.reindex(ov) - tm.reindex(ov)).abs()
    out['tbill'] = {'first': str(rf.index[0]), 'last': str(rf.index[-1]), 'h15_vs_treasury_2002_2006_mean_abs_gap':
                    round(float(g.mean()), 3), 'max_abs_gap': round(float(g.max()), 3),
                    'missing_1998_12_2026_10': [str(m) for m in pd.period_range('1998-12', '2026-10', freq='M')
                                                if m not in rf.index]}
    vix = C.vix_month_end()
    out['vix'] = {'first': str(vix.index[0]), 'last': str(vix.index[-1]),
                  'missing_month_ends_1998_12_2026_11': [str(m) for m in pd.period_range('1998-12', '2026-11', freq='M')
                                                         if m not in vix.index]}
    # ETFs and comparisons: coverage only
    etf = {}
    for t in ['FXA', 'FXB', 'FXC', 'FXE', 'FXF', 'FXY', 'FXS', 'FXSG', 'FXCH', 'SPY']:
        try:
            px, dv = C.load_nasdaq_prices(t)
        except (OSError, ValueError, KeyError) as e:
            etf[t] = {'error': type(e).__name__}
            continue
        etf[t] = {'rows': int(len(px)), 'first': str(px.index[0].date()) if len(px) else None,
                  'last': str(px.index[-1].date()) if len(px) else None, 'distributions': int(len(dv)),
                  'first_distribution': str(dv.index[0].date()) if len(dv) else None}
    out['nasdaq'] = etf
    # amendment 3: Yahoo's distributions; its closes against Nasdaq's
    yh = {}
    for t in ['FXA', 'FXB', 'FXC', 'FXE', 'FXF', 'FXY', 'SPY']:
        close, adj, div = C.load_yahoo(t)
        px, _ = C.load_nasdaq_prices(t)
        j = pd.concat([px, close], axis=1, keys=['n', 'y'], sort=True).dropna()
        rel = (j.y / j.n - 1).abs()
        yh[t] = {'rows': int(len(close)), 'first': str(close.index[0].date()), 'last': str(close.index[-1].date()),
                 'distributions': int(len(div)),
                 'distributions_2017_2026': int((div.index >= pd.Timestamp('2017-01-01')).sum()),
                 'days_compared_with_nasdaq': int(len(j)), 'share_days_close_differs_over_0.1pct':
                 round(float((rel > 0.001).mean()), 4), 'max_rel_diff': round(float(rel.max()), 4)}
    out['yahoo'] = yh

    # stop-rule investigation (amendment 2): same-day ECB vs H.10 levels and a date-shift test
    inv = {}
    for c in [x for x in C.G10 if x != 'USD']:
        e = np.log(daily[c].dropna())
        x = np.log(h10[c].dropna())
        j = pd.concat([e, x], axis=1, keys=['e', 'h'], sort=True).dropna()
        gap = (j.h - j.e) * 100
        de, dh = j.e.diff(), j.h.diff()
        inv[c] = {'days': int(len(j)), 'level_gap_mean_pct': round(float(gap.mean()), 3),
                  'level_gap_sd_pct': round(float(gap.std()), 3), 'daily_corr_same_day': round(float(de.corr(dh)), 3),
                  'daily_corr_h10_next_day': round(float(de.corr(dh.shift(-1))), 3),
                  'daily_corr_h10_previous_day': round(float(de.corr(dh.shift(1))), 3)}
    out['ecb_vs_h10_investigation'] = inv

    btc = C.load_btc_daily()
    out['btc'] = {'rows': int(len(btc)), 'first': str(btc.index[0].date()), 'last': str(btc.index[-1].date())}
    with open(C.HERE + 'checks.json', 'w') as f:
        json.dump(out, f, indent=1, default=str)
    print(json.dumps({k: out[k] for k in ['ecb_vs_h10', 'oecd_vs_bis_policy', 'carry_rank_agreement_oecd_vs_policy',
                                          'tbill', 'vix', 'nasdaq', 'yahoo', 'btc']}, indent=0, default=str))
    print('ecb first days', first)
    print('ecb last days', last)
    print('month-end fills', len(fills), fills[:10])
    print('oecd coverage', json.dumps(cov))
    print('oecd fills', len(rfills), rfills[:40])
    print('gaps', gaps[:40])


if __name__ == '__main__':
    main()
