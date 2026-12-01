"""Issuance data checks before any portfolio return (PLAN.md section 3). Writes checks.json. No return is computed.

Uses the panel only for membership, price availability and (for the dividend allowance) closes on cover dates."""
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402
import core  # noqa: E402
import issuance  # noqa: E402


def spearman(a, b):
    ra, rb = pd.Series(a).rank().values, pd.Series(b).rank().values
    return float(np.corrcoef(ra, rb)[0, 1])


def main():
    splits = issuance.split_list()
    P = core.prepare(core.load_panel(), splits)
    ch = {}
    d0 = core.start_row(P)
    d12 = core.start_row(P, need='i12')
    ch['D0'] = str(P['dates'][d0].date()) if d0 is not None else None
    ch['D0_i12_only'] = str(P['dates'][d12].date()) if d12 is not None else None

    # 1. Sources among priced members at each month-end, by year.
    rows = []
    for y in range(2009, 2027):
        ii = [i for i in P['me'] if P['dates'][i].year == y]
        tot = b12 = a12 = n12 = b36 = a36 = n36 = pl = 0
        for i in ii:
            pm = core.priced_members(P, i)
            tot += len(pm)
            b12 += int(np.isfinite(P['b12'][i, pm]).sum())
            a12 += int((~np.isfinite(P['b12'][i, pm]) & np.isfinite(P['a12'][i, pm])).sum())
            n12 += int((~np.isfinite(P['i12'][i, pm])).sum())
            b36 += int(np.isfinite(P['b36'][i, pm]).sum())
            a36 += int((~np.isfinite(P['b36'][i, pm]) & np.isfinite(P['a36'][i, pm])).sum())
            n36 += int((~np.isfinite(P['i36'][i, pm])).sum())
            pl += len(core.pool(P, i))
        if tot:
            rows.append([y, round(tot / len(ii)), round(b12 / tot, 3), round(a12 / tot, 3), round(n12 / tot, 3),
                         round(b36 / tot, 3), round(a36 / tot, 3), round(n36 / tot, 3), round(pl / tot, 3)])
    ch['sources_by_year'] = {'cols': ['year', 'priced members', 'i12 B', 'i12 A', 'i12 none', 'i36 B', 'i36 A',
                                      'i36 none', 'pool share'], 'rows': rows}

    # 2. Quantiles at June-ends (pool stocks).
    q = []
    for i in P['me']:
        if P['dates'][i].month != 6:
            continue
        e = core.pool(P, i)
        if len(e) < 25:
            continue
        for w in ('i12', 'i36'):
            x = P[w][i, e]
            q.append([P['dates'][i].year, w, len(e)] + [round(float(v), 4) for v in
                                                        np.percentile(x, [1, 10, 20, 50, 80, 90, 99])])
    ch['quantiles_june'] = {'cols': ['year', 'window', 'n', 'p1', 'p10', 'p20', 'p50', 'p80', 'p90', 'p99'],
                            'rows': q}

    # 3. Extremes in the fit years (each company once, its most extreme month-end value among pool months).
    fit = [i for i in P['me'] if P['dates'][i] <= core.FIT_END and d0 is not None and i >= d0]
    best = {}
    for i in fit:
        for j in core.pool(P, i):
            v = P['i12'][i, j]
            t = P['ticks'][j]
            if t not in best or abs(v) > abs(best[t][0]):
                best[t] = (float(v), str(P['dates'][i].date()), P['s12'][i, j])
    s = sorted(best.items(), key=lambda kv: kv[1][0])
    ch['extremes_fit_i12'] = {'smallest': [[t, round(v[0], 3), v[1], v[2]] for t, v in s[:20]],
                              'largest': [[t, round(v[0], 3), v[1], v[2]] for t, v in s[-20:][::-1]]}

    # 4. Splits of member companies (2010-2026): B change of the first filing whose comparative spans the split.
    fc = pd.read_csv(common.S + 'issuance/filing_changes.csv.gz', dtype={'cik': str},
                     parse_dates=['filed', 'cur_end', 'comp_end'])
    sp = []
    col = {c: j for j, c in enumerate(P['ciks'])}
    for cik, lst in splits.items():
        if cik not in col:
            continue
        j = col[cik]
        for ex, r in lst:
            if ex < pd.Timestamp('2010-01-01'):
                continue
            k = P['dates'].searchsorted(ex)
            if k >= len(P['dates']) or not P['member'][min(k, len(P['dates']) - 1), j]:
                continue
            f = fc[(fc['cik'] == cik) & (fc['comp_end'] < ex) & (fc['filed'] >= ex)].sort_values('filed')
            g = f.iloc[0] if len(f) else None
            sp.append([P['ticks'][j], str(ex.date()), round(r, 3),
                       None if g is None else round(float(np.exp(g['g'])), 3),
                       None if g is None else int(g['fixed'])])
    ch['split_check'] = {'cols': ['ticker', 'ex_date', 'ratio', 'B share ratio after (exp g)', 'fixed by rule'],
                         'rows': sorted(sp, key=lambda x: x[1])}
    ch['split_fixes_total'] = int(fc['fixed'].sum())
    ch['split_fixes'] = fc[fc['fixed'] == 1][['cik', 'filed', 'g']].astype(str).values.tolist()

    # 5. Method A vs B at June-ends (stocks with both).
    ag = []
    for i in P['me']:
        if P['dates'][i].month != 6:
            continue
        pm = core.priced_members(P, i)
        for w in ('12', '36'):
            a, b = P['a' + w][i, pm], P['b' + w][i, pm]
            ok = np.isfinite(a) & np.isfinite(b)
            if ok.sum() < 50:
                continue
            fa = pd.Series(a[ok]).rank(pct=True).values
            fb = pd.Series(b[ok]).rank(pct=True).values
            same = float((np.ceil(fa * 5) == np.ceil(fb * 5)).mean())
            ag.append([P['dates'][i].year, 'i' + w, int(ok.sum()), round(spearman(a[ok], b[ok]), 3), round(same, 3),
                       round(float(np.median(np.abs(a[ok] - b[ok]))), 4)])
    ch['method_agreement_june'] = {'cols': ['year', 'window', 'n both', 'spearman', 'same fifth', 'median |A-B|'],
                                   'rows': ag}

    # 6. Dividend allowance inputs.
    ys = []
    for y in range(2010, 2027):
        ii = [i for i in P['me'] if P['dates'][i].year == y and P['dates'][i].month == 6]
        for i in ii:
            e = core.pool(P, i)
            if len(e) < 25:
                continue
            x = P['yld'][i, e]
            ys.append([y, len(e), round(float((x > 0).mean()), 3), round(float(np.median(x)), 4),
                       round(float(x.mean()), 4), round(float(np.percentile(x, 99)), 4)])
    ch['div_yield_june'] = {'cols': ['year', 'pool', 'share paying', 'median', 'mean', 'p99'], 'rows': ys}
    ch['div_yield_stats'] = P['yld_stats']
    json.dump(ch, open(common.HERE + 'checks.json', 'w'), indent=1)
    print(json.dumps({k: ch[k] for k in ('D0', 'D0_i12_only', 'sources_by_year', 'split_fixes_total',
                                         'div_yield_stats')}, indent=0))


if __name__ == '__main__':
    main()
