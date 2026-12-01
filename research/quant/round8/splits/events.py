"""Build the event list from filings (PLAN.md section 3). No return is computed here.

Reads split_candidates.csv, buyback_hits.csv.gz, acceptance.csv.gz, xbrl_facts.csv.gz (repo) and the scratch price
panel (trading calendar, membership, the close on the shares' date for market value). Writes events.csv (repo):
one row per event with its filing, timing, entry day, membership, eligibility and (buybacks) size.
"""
import csv
import gzip
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402
import core  # noqa: E402

CHAIN_GAP, CHAIN_MAX = 120, 365


def member_lookup():
    """For companies without prices too: is the CIK an S&P 500 member on a date (the PEAD study's rule)?"""
    uni = {r['ticker']: r for r in csv.DictReader(open(common.PEAD + 'universe_tickers.csv'))}
    snaps = [(d, set(t.split(','))) for d, t in csv.reader(gzip.open(common.PEAD + 'members.csv.gz', 'rt'))
             if d != 'date']
    sd = [d for d, _ in snaps]
    ticks = {}
    for r in common.usable_tickers():
        ticks.setdefault(r['cik'], []).append(r['ticker'])

    def f(cik, date):
        k = int(np.searchsorted(sd, date, side='right')) - 1
        if k < 0:
            return False
        for t in ticks.get(cik, []):
            if t in snaps[k][1]:
                return True
            u = uni.get(t, {})
            if u.get('is_current') == '1' and u.get('wiki_added') and date >= u['wiki_added']:
                return True
        return False
    return f


def timing(p, accepted, file_date):
    """Entry index (PLAN.md section 3, Timing), the index of the last close before the filing, and a label."""
    cal = p['dates']
    if accepted:
        a = pd.Timestamp(accepted).tz_convert('America/New_York').tz_localize(None)
        d = a.normalize()
        mins = a.hour * 60 + a.minute
        k = cal.searchsorted(d)
        trading = k < len(cal) and cal[k] == d
        if trading and mins < 15 * 60 + 30:
            entry, lab = k, 'same_day'
        else:
            entry = cal.searchsorted(d, side='right')
            lab = 'next_day' if trading else 'non_trading_day'
        pre = (k - 1) if (trading and mins < 16 * 60) or not trading else k
        if trading and mins < 9 * 60 + 30:
            lab = 'before_open'
        return entry, pre, lab, a.strftime('%Y-%m-%d %H:%M')
    d = pd.Timestamp(file_date)
    entry = cal.searchsorted(d, side='right')
    pre = cal.searchsorted(d) - 1
    return entry, pre, 'no_time', ''


def load_facts():
    if not os.path.exists(common.HERE + 'xbrl_facts.csv.gz'):
        return {}
    f = pd.read_csv(common.HERE + 'xbrl_facts.csv.gz', dtype={'cik': str})
    f = f[f['end'].notna() & f['val'].notna()]
    f['end'] = pd.to_datetime(f['end'], errors='coerce')
    f['filed'] = pd.to_datetime(f['filed'], errors='coerce')
    f = f[f['end'].notna()]
    out = {}
    for cik, g in f.groupby('cik'):
        usd = g[g['concept'].isin(['StockRepurchaseProgramAuthorizedAmount1', 'StockRepurchaseProgramAuthorizedAmount'])
                & (g['unit'] == 'USD')]
        sh = g[(g['concept'] == 'StockRepurchaseProgramNumberOfSharesAuthorizedToBeRepurchased') &
               (g['unit'] == 'shares')]
        so = g[(g['concept'] == 'EntityCommonStockSharesOutstanding') & (g['unit'] == 'shares')]
        if so.empty:
            so = g[(g['concept'] == 'CommonStockSharesOutstanding') & (g['unit'] == 'shares')]
        out[cik] = {'usd': usd[['end', 'val']].drop_duplicates().sort_values('end'),
                    'sh': sh[['end', 'val']].drop_duplicates().sort_values('end'),
                    'so': so[['end', 'val', 'filed', 'accn']]}
    return out


def auth_size(fa, D):
    """PLAN.md section 3, Size: (size, A_prev, A_new) from one authorisation tag's facts, or None."""
    if fa is None or fa.empty:
        return None
    prev = fa[(fa['end'] >= D - pd.Timedelta(days=450)) & (fa['end'] <= D - pd.Timedelta(days=11))]
    a_prev = None
    if not prev.empty:
        last = prev['end'].max()
        a_prev = float(prev.loc[prev['end'] == last, 'val'].max())
    win = fa[(fa['end'] >= D - pd.Timedelta(days=10)) & (fa['end'] <= D + pd.Timedelta(days=100))]
    if a_prev is not None:
        win = win[win['val'] != a_prev]
    if win.empty:
        return None
    first = win['end'].min()
    a_new = float(win.loc[win['end'] == first, 'val'].max())
    if a_new <= 0:
        return None
    size = a_new - a_prev if (a_prev is not None and a_new > a_prev) else a_new
    return size, a_prev, a_new


def shares_out(so, D):
    """Shares outstanding: the latest-ending fact 1-200 days before D; within its first filing, the sum of the
    distinct values (share classes). Returns (shares, end date) or None."""
    if so is None or so.empty:
        return None
    w = so[(so['end'] >= D - pd.Timedelta(days=200)) & (so['end'] <= D - pd.Timedelta(days=1))]
    if w.empty:
        return None
    last = w['end'].max()
    w = w[w['end'] == last]
    first_acc = w.sort_values('filed')['accn'].iloc[0]
    v = w.loc[w['accn'] == first_acc, 'val'].drop_duplicates().sum()
    return (float(v), last) if v > 0 else None


def main():
    p = core.load_panel(common.S + 'panel/panel.npz')
    cal = p['dates']
    col = {c: j for j, c in enumerate(p['ciks'])}
    is_member = member_lookup()
    acc = {}
    if os.path.exists(common.HERE + 'acceptance.csv.gz'):
        for r in csv.DictReader(gzip.open(common.HERE + 'acceptance.csv.gz', 'rt')):
            acc[(r['cik'], r['adsh'])] = r['accepted']
    rows = []

    # ---- splits ----
    sc = pd.read_csv(common.HERE + 'split_candidates.csv', dtype=str).fillna('') \
        if os.path.exists(common.HERE + 'split_candidates.csv') else pd.DataFrame(columns=['cik', 'ex_date', 'adsh'])
    seen = set()
    for r in sc.sort_values(['cik', 'ex_date']).itertuples():
        if not r.adsh or (r.cik, r.adsh) in seen:
            continue
        seen.add((r.cik, r.adsh))
        rows.append({'type': 'S', 'cik': r.cik, 'adsh': r.adsh, 'file_date': r.file_date, 'items': r.items,
                     'file_type': r.file_type, 'desc': r.file_description, 'ex_date': r.ex_date,
                     'ratio': round(float(r.num) / float(r.den), 4), 'ratio_found': r.ratio_found})

    # ---- buybacks ----
    h = pd.read_csv(common.HERE + 'buyback_hits.csv.gz', dtype=str).fillna('')
    h = h[[common.doc_ok(a, b, c) for a, b, c in zip(h['form'], h['file_type'], h['file_description'])]]
    fil = h.sort_values(['cik', 'file_date', 'adsh']).groupby(['cik', 'adsh'], as_index=False).first()
    fil = fil.sort_values(['cik', 'file_date', 'adsh'])
    facts = load_facts()
    n_filings, n_repeats = len(fil), 0
    for cik, g in fil.groupby('cik'):
        start = prev = None
        for r in g.itertuples():
            d = pd.Timestamp(r.file_date)
            if start is not None and (d - prev).days <= CHAIN_GAP and (d - start).days <= CHAIN_MAX:
                prev = d
                n_repeats += 1
                continue
            start = prev = d
            row = {'type': 'B', 'cik': cik, 'adsh': r.adsh, 'file_date': r.file_date, 'items': r.items,
                   'file_type': r.file_type, 'desc': r.file_description}
            fc = facts.get(cik)
            sz = auth_size(fc['usd'], d) if fc else None
            src = 'usd'
            if sz is None and fc:
                sz, src = auth_size(fc['sh'], d), 'shares'
            if sz is not None:
                row.update({'auth_size': sz[0], 'auth_prev': sz[1], 'auth_new': sz[2], 'size_source': src})
                so = shares_out(fc['so'], d)
                if so is not None:
                    row['shares_out'] = so[0]
                    if src == 'usd':
                        j = col.get(cik)
                        t = cal.searchsorted(so[1], side='right') - 1
                        if j is not None and t >= 0:
                            px = p['close'][t, j] * p['unsplit'][t, j]
                            if np.isfinite(px) and px > 0:
                                row['mkt_value'] = so[0] * px
                                row['size_pct'] = 100 * sz[0] / row['mkt_value']
                    else:
                        row['size_pct'] = 100 * sz[0] / so[0]
            rows.append(row)

    # ---- timing, membership, eligibility ----
    T = p['T']
    for row in rows:
        e, pre, lab, a = timing(p, acc.get((row['cik'], row['adsh']), ''), row['file_date'])
        row['timing'] = lab
        row['accepted_ny'] = a
        row['earnings'] = int('2.02' in row['items'].split(',') or row['items'].split(',') == ['12'])
        j = col.get(row['cik'])
        row['priced'] = int(j is not None)
        row['ticker'] = p['ticks'][j] if j is not None else ''
        if e >= T:
            row['entry_date'] = ''
            row['member'] = int(is_member(row['cik'], row['file_date']))
            row['eligible'] = 0
            continue
        row['entry_date'] = str(cal[e].date())
        row['pre_date'] = str(cal[pre].date()) if pre >= 0 else ''
        if j is None:
            row['member'] = int(is_member(row['cik'], row['entry_date']))
            row['eligible'] = 0
            continue
        row['member'] = int(p['member'][e, j])
        row['eligible'] = int(bool(core.eligible_on(p, e)[j]))
        row['size_dvol'] = p['med63'][e, j]
        row['ind'] = p['ind'][j]
    cols = ['type', 'cik', 'ticker', 'adsh', 'file_date', 'accepted_ny', 'timing', 'entry_date', 'pre_date', 'items',
            'earnings', 'file_type', 'desc', 'ex_date', 'ratio', 'ratio_found', 'auth_size', 'auth_prev', 'auth_new',
            'size_source', 'shares_out', 'mkt_value', 'size_pct', 'priced', 'member', 'eligible', 'size_dvol', 'ind']
    ev = pd.DataFrame(rows).reindex(columns=cols).sort_values(['entry_date', 'type', 'cik'])
    for c in ('auth_size', 'auth_prev', 'auth_new', 'shares_out', 'mkt_value', 'size_dvol'):
        ev[c] = ev[c].round(0)
    # Amendment 3: a size above 50% of market value is a tagging error (dollars filed under the share-count tag,
    # a share count of 1 ...), so it counts as no size.
    ev['size_error'] = (ev['size_pct'] > 50).astype(int)
    ev.loc[ev['size_pct'] > 50, 'size_pct'] = np.nan
    ev['size_pct'] = ev['size_pct'].round(4)
    ev.to_csv(common.HERE + 'events.csv', index=False)
    print('buyback filings', n_filings, 'repeats dropped', n_repeats)
    print(ev.groupby('type')[['priced', 'member', 'eligible']].sum())
    print(ev[ev['type'] == 'B']['size_pct'].describe())


if __name__ == '__main__':
    main()
