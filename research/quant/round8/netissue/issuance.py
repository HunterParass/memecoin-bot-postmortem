"""Net share issuance known at each month-end (PLAN.md section 3), from the XBRL facts in the scratch folder.

Method B (primary): the yearly change in weighted-average basic shares inside one filing (both columns on the same
split basis). Method A (fallback and check): the cover-page count, adjusted with the split list. No price is read.

Writes scratch issuance/issuance.csv.gz: one row per (month-end, CIK) with ISSUE12, ISSUE36 (B, else A), their
sources, the Method A values, and the inputs of the dividend allowance (latest 10-K's dividends paid, cover count
and cover date). Also returns per-filing tables for the checks."""
import csv
import glob
import gzip
import json
import math
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402

S = common.S
FORMS = {'10-Q', '10-K', '10-QT', '10-KT'}
WA = ['WeightedAverageNumberOfSharesOutstandingBasic', 'WeightedAverageNumberOfShareOutstandingBasicAndDiluted']
DIVS = ['PaymentsOfDividendsCommonStock', 'PaymentsOfDividends']


def load_facts():
    parts = []
    for p in sorted(glob.glob(S + 'sec_facts/*.csv.gz')):
        d = pd.read_csv(p, dtype=str)
        if len(d):
            parts.append(d)
    f = pd.concat(parts, ignore_index=True)
    f = f[f['form'].isin(FORMS)].copy()
    f['val'] = pd.to_numeric(f['val'], errors='coerce')
    for c in ('start', 'end', 'filed'):
        f[c] = pd.to_datetime(f[c], errors='coerce')
    f['dur'] = (f['end'] - f['start']).dt.days
    return f


def split_list():
    """{cik: [(ex_date, ratio)]}: the splits study's Yahoo forward splits with whole-number terms (denominator <= 10),
    plus the split events in this study's Yahoo files (forward and reverse, same rule)."""
    out = {}
    for r in csv.DictReader(open(common.SPLITS + 'split_candidates.csv')):
        num, den = float(r['num']), float(r['den'])
        if num == int(num) and den == int(den) and 0 < den <= 10 and num / den >= 1.25:
            out.setdefault(r['cik'], set()).add((pd.Timestamp(r['ex_date']), num / den))
    t2c = {r['ticker']: r['cik'] for r in common.usable_tickers()}
    for p in glob.glob(S + 'yahoo/*.json'):
        t = os.path.basename(p)[:-5]
        if t not in t2c:
            continue
        try:
            ev = json.load(open(p))['chart']['result'][0].get('events', {}).get('splits', {})
        except Exception:  # noqa: BLE001
            continue
        for e in ev.values():
            num, den = float(e['numerator']), float(e['denominator'])
            if num == int(num) and den == int(den) and 0 < den <= 10 and 0 < num <= 100 and num != den:
                out.setdefault(t2c[t], set()).add((pd.Timestamp(e['date'], unit='s').normalize(), num / den))
    return {k: sorted(v) for k, v in out.items()}


def filing_changes(f, splits):
    """Method B per filing: (cik, accn, filed, form, cur_end, comp_end, g, tag, kind, fixed)."""
    rows = []
    w = f[f['tag'].isin(WA) & (f['unit'] == 'shares') & (f['val'] > 0) & f['dur'].notna()]
    for (cik, accn), grp in w.groupby(['cik', 'accn'], sort=False):
        filed = grp['filed'].iloc[0]
        form = grp['form'].iloc[0]
        res = None
        for tag in WA:
            g = grp[grp['tag'] == tag]
            if not len(g):
                continue
            for kind, lo, hi in (('q', 80, 100), ('y', 350, 380)):
                h = g[(g['dur'] >= lo) & (g['dur'] <= hi)]
                if not len(h):
                    continue
                ce = h['end'].max()
                if not (0 <= (filed - ce).days <= 120):
                    continue
                cur = h[h['end'] == ce]['val'].iloc[0]
                lag = (ce - h['end']).dt.days
                cm = h[(lag >= 350) & (lag <= 380)]
                if not len(cm):
                    continue
                cm = cm.iloc[(lag[cm.index] - 365).abs().argsort()]
                res = (ce, cm['end'].iloc[0], math.log(cur / cm['val'].iloc[0]), tag, kind)
                break
            if res:
                break
        if not res:
            continue
        ce, cme, g, tag, kind = res
        if abs(g) > math.log(100):  # a units slip (thousands vs units), PLAN.md Amendment 1: no Method B value
            continue
        fixed = 0
        if abs(g) > math.log(1.25):
            for ex, r in splits.get(cik, []):
                if cme < ex <= filed and abs(math.exp(g) / r - 1) < 0.10:
                    g -= math.log(r)
                    fixed = 1
                    break
        rows.append((cik, accn, filed, form, ce, cme, g, tag, kind, fixed))
    return pd.DataFrame(rows, columns=['cik', 'accn', 'filed', 'form', 'cur_end', 'comp_end', 'g', 'tag', 'kind',
                                       'fixed'])


def cover_counts(f):
    """Method A per filing: the cover count (distinct values at the latest cover date summed), else the balance
    sheet's CommonStockSharesOutstanding at the latest date in that filing."""
    rows = []
    c = f[(f['tag'] == 'EntityCommonStockSharesOutstanding') & (f['val'] > 0)]
    seen = set()
    for (cik, accn), g in c.groupby(['cik', 'accn'], sort=False):
        e = g['end'].max()
        v = g[g['end'] == e]['val'].drop_duplicates().sum()
        rows.append((cik, accn, g['filed'].iloc[0], g['form'].iloc[0], e, float(v), 'cover'))
        seen.add((cik, accn))
    b = f[(f['tag'] == 'CommonStockSharesOutstanding') & (f['val'] > 0)]
    for (cik, accn), g in b.groupby(['cik', 'accn'], sort=False):
        if (cik, accn) in seen:
            continue
        e = g['end'].max()
        rows.append((cik, accn, g['filed'].iloc[0], g['form'].iloc[0], e, float(g[g['end'] == e]['val'].iloc[0]),
                     'balance'))
    return pd.DataFrame(rows, columns=['cik', 'accn', 'filed', 'form', 'cover_end', 'shares', 'src'])


def dividends_10k(f):
    """Per 10-K: cash dividends to common over the fiscal year (350-380 day fact ending latest in that filing)."""
    rows = []
    d = f[f['tag'].isin(DIVS) & (f['unit'] == 'USD') & f['form'].isin({'10-K', '10-KT'}) & f['dur'].between(350, 380)]
    for (cik, accn), g in d.groupby(['cik', 'accn'], sort=False):
        for tag in DIVS:
            h = g[g['tag'] == tag]
            if len(h):
                e = h['end'].max()
                rows.append((cik, accn, h['filed'].iloc[0], e, float(h[h['end'] == e]['val'].iloc[0]), tag))
                break
    return pd.DataFrame(rows, columns=['cik', 'accn', 'filed', 'fy_end', 'div_usd', 'tag'])


def split_factor(splits, cik, a, b):
    """Product of split ratios with ex-date in (a, b]."""
    x = 1.0
    for ex, r in splits.get(cik, []):
        if a < ex <= b:
            x *= r
    return x


def _latest(idx_ok):
    """The last True index, or -1."""
    w = np.flatnonzero(idx_ok)
    return int(w[-1]) if len(w) else -1


def build(month_ends):
    f = load_facts()
    splits = split_list()
    fc = filing_changes(f, splits).sort_values(['cik', 'filed', 'accn']).reset_index(drop=True)
    cc = cover_counts(f).sort_values(['cik', 'filed', 'accn']).reset_index(drop=True)
    dv = dividends_10k(f).sort_values(['cik', 'filed', 'accn']).reset_index(drop=True)
    tenk = cc[cc['form'].isin({'10-K', '10-KT'})].set_index(['cik', 'accn'])
    ciks = sorted(set(f['cik']))
    me = pd.DatetimeIndex(month_ends).values.astype('datetime64[D]')
    day = np.timedelta64(1, 'D')
    out = []
    gb, ga, gd = dict(list(fc.groupby('cik'))), dict(list(cc.groupby('cik'))), dict(list(dv.groupby('cik')))
    for cik in ciks:
        B, A, D = gb.get(cik), ga.get(cik), gd.get(cik)
        if B is not None:
            bf = B['filed'].values.astype('datetime64[D]')
            be = B['cur_end'].values.astype('datetime64[D]')
            bg = B['g'].values
        if A is not None:
            af = A['filed'].values.astype('datetime64[D]')
            ae = A['cover_end'].values.astype('datetime64[D]')
            ash = A['shares'].values
        if D is not None:
            df_ = D['filed'].values.astype('datetime64[D]')
        for d in me:
            b12 = b36 = a12 = a36 = np.nan
            if B is not None:
                k = int(np.searchsorted(bf, d, 'left')) - 1
                if k >= 0 and (d - bf[k]) / day <= 200:
                    b12 = bg[k]
                    chain, cur = [bg[k]], k
                    for _ in range(2):
                        lag = (be[cur] - be[:k + 1]) / day
                        nx = _latest((lag >= 320) & (lag <= 410))
                        if nx < 0:
                            chain = None
                            break
                        cur = nx
                        chain.append(bg[nx])
                    if chain:
                        b36 = float(sum(chain))
            if A is not None:
                k = int(np.searchsorted(af, d, 'left')) - 1
                if k >= 0 and (d - af[k]) / day <= 200:
                    lag = (ae[k] - ae[:k + 1]) / day
                    for lo, hi, key in ((320, 410, 12), (1050, 1140, 36)):
                        nx = _latest((lag >= lo) & (lag <= hi))
                        if nx >= 0:
                            sf = split_factor(splits, cik, pd.Timestamp(ae[nx]), pd.Timestamp(ae[k]))
                            v = math.log(ash[k] / (ash[nx] * sf))
                            if abs(v) > math.log(100):  # a units slip (Amendment 1)
                                continue
                            if key == 12:
                                a12 = v
                            else:
                                a36 = v
            row = {'date': pd.Timestamp(d), 'cik': cik, 'b12': b12, 'b36': b36, 'a12': a12, 'a36': a36}
            row['i12'] = b12 if np.isfinite(b12) else a12
            row['i36'] = b36 if np.isfinite(b36) else a36
            row['s12'] = 'B' if np.isfinite(b12) else ('A' if np.isfinite(a12) else '')
            row['s36'] = 'B' if np.isfinite(b36) else ('A' if np.isfinite(a36) else '')
            # Dividend allowance inputs: the latest 10-K's dividends and that 10-K's cover count.
            if D is not None:
                k = int(np.searchsorted(df_, d, 'left')) - 1
                if k >= 0:
                    x = D.iloc[k]
                    row['div_usd'] = x['div_usd']
                    row['div_filed'] = x['filed']
                    if (cik, x['accn']) in tenk.index:
                        kk = tenk.loc[(cik, x['accn'])]
                        row['cov_shares'] = kk['shares']
                        row['cov_end'] = kk['cover_end']
            out.append(row)
    res = pd.DataFrame(out)
    return res, fc, cc, dv, splits


def main(month_ends):
    res, fc, cc, dv, splits = build(month_ends)
    os.makedirs(S + 'issuance', exist_ok=True)
    res.to_csv(S + 'issuance/issuance.csv.gz', index=False)
    fc.to_csv(S + 'issuance/filing_changes.csv.gz', index=False)
    cc.to_csv(S + 'issuance/cover_counts.csv.gz', index=False)
    return res, fc, cc, dv, splits


def trading_month_ends():
    """The last trading day of each month (SPY's Nasdaq days; only the dates are read)."""
    rows = json.load(gzip.open(S + 'nasdaq_chart/SPY.json.gz'))['data']['chart']
    d = pd.DatetimeIndex(sorted({pd.Timestamp(r['z']['dateTime']) for r in rows}))
    d = d[(d >= '2009-06-01') & (d <= '2026-11-30')]
    s = pd.Series(d, index=d)
    return pd.DatetimeIndex(s.groupby([d.year, d.month]).max().values)


if __name__ == '__main__':
    r, fc, cc, dv, sp = main(trading_month_ends())
    print(len(r), len(fc), len(cc), len(dv), int(np.isfinite(r['i12'].astype(float)).sum()))
