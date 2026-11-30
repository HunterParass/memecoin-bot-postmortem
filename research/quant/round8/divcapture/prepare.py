"""Step 3: build the panels (no returns): prices on SPY's calendar, split factors, membership, dividend events.

Reads scratch nasdaq_div/, nasdaq_px/, yahoo/SPY.json, treasury/. Writes scratch panel.npz (prices, factors,
membership, SPY, T-bills) and the repo's events.csv.gz (one row per company ex-date) and prep_stats.json.
Usage: python -I prepare.py
"""
import csv
import datetime as dt
import gzip
import itertools
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402

S = common.SCRATCH
FMAX = 50.0  # amendments 1 and 4


def candidates():
    """Plain split ratios and their products (amendment 4): no 5:4 or 4:3, which also fit spin-off-adjusted prices."""
    base = [1.5, 2, 3, 4, 5, 7, 10, 1 / 2, 1 / 3, 1 / 4, 1 / 5, 1 / 10]
    out = {1.0}
    for k in (1, 2, 3):
        for c in itertools.combinations_with_replacement(base, k):
            v = float(np.prod(c))
            if 0.01 - 1e-12 <= v <= FMAX + 1e-9:
                out.add(round(v, 9))
    return np.array(sorted(out))


CANDS = candidates()


def num(s):
    try:
        return float(str(s).replace('$', '').replace(',', ''))
    except ValueError:
        return np.nan


def mdy(s):
    try:
        m, d, y = (int(x) for x in s.split('/'))
        return dt.date(y, m, d).isoformat()
    except (ValueError, AttributeError):
        return ''


def load_px(path):
    rows = ((json.load(open(path)).get('data') or {}).get('tradesTable') or {}).get('rows') or []
    out = {}
    for r in rows:
        d = mdy(r['date'])
        if d:
            out[d] = (num(r.get('open')), num(r.get('close')), num(r.get('volume')))
    return out


def on_grid(x, f):
    """True where price x times factor f is a whole number of cents (within Nasdaq's 4-decimal rounding)."""
    v = x * f * 100.0
    return np.abs(v - np.round(v)) <= 0.005 * f + 0.001


def split_factor(opn, cls, half=20, need=0.8):
    """Per day: the smallest candidate that puts the close on whole cents on >= 80% of usable days within +-half.

    The close only (amendment 2): Nasdaq's open is sometimes a sub-penny trade, its close is the closing auction.
    opn is accepted for the record but not used. NaN where no candidate passes.
    """
    n = len(cls)
    usable = np.isfinite(cls) & (cls > 0)
    ok = np.zeros((n, len(CANDS)), dtype=bool)
    for j, f in enumerate(CANDS):
        ok[:, j] = np.where(usable, on_grid(np.nan_to_num(cls), f), False)
    cs = np.vstack([np.zeros((1, len(CANDS)), dtype=np.int32), np.cumsum(ok, axis=0, dtype=np.int32)])
    cu = np.concatenate([[0], np.cumsum(usable)])
    lo = np.clip(np.arange(n) - half, 0, n)
    hi = np.clip(np.arange(n) + half + 1, 0, n)
    passes = cs[hi] - cs[lo]
    denom = (cu[hi] - cu[lo])[:, None]
    good = (denom > 0) & (passes >= need * denom)
    first = np.where(good.any(axis=1), good.argmax(axis=1), -1)
    A = np.where(first >= 0, CANDS[np.maximum(first, 0)], np.nan)
    A[~usable] = np.nan
    return A


def tidy_factor(A, min_len=41):
    """Amendment 4: keep only factor stretches that can be real (forward splits, ending at 1), else NaN.

    A stretch shorter than min_len days is a transition between two splits' windows or a chance run of even-cent
    closes; a stretch lower than a later stretch would mean a reverse split (none expected in these stocks: a chance
    run again); the factor on the last days must be 1 (prices are adjusted to today).
    """
    A = A.copy()
    n = len(A)
    segs = []
    i = 0
    while i < n:
        j = i
        while j + 1 < n and ((np.isnan(A[j + 1]) and np.isnan(A[i])) or A[j + 1] == A[i]):
            j += 1
        segs.append([i, j, A[i]])
        i = j + 1
    for sg in segs:
        if sg[1] - sg[0] + 1 < min_len:
            sg[2] = np.nan
    later_max = -np.inf
    for sg in reversed(segs):
        if np.isfinite(sg[2]):
            if sg[2] < later_max:
                sg[2] = np.nan
            else:
                later_max = sg[2]
    last = [sg for sg in segs if np.isfinite(sg[2])]
    if last and last[-1][2] != 1.0:
        last[-1][2] = np.nan
    for a, b, v in segs:
        A[a:b + 1] = v
    return A


def div_events(path):
    """{ex-date: (amount summed, earliest declaration date or '', n rows)} for USD cash rows."""
    try:
        rows = ((json.load(open(path)).get('data') or {}).get('dividends') or {}).get('rows') or []
    except (OSError, ValueError):
        return {}
    ev = {}
    for r in rows:
        if r.get('type') != 'Cash' or (r.get('currency') or 'USD') != 'USD':
            continue
        e = mdy(r.get('exOrEffDate', ''))
        a = num(r.get('amount'))
        if not e or not np.isfinite(a) or a <= 0:
            continue
        dcl = mdy(r.get('declarationDate', ''))
        amt, d0, k = ev.get(e, (0.0, '', 0))
        ev[e] = (amt + a, min(x for x in (d0, dcl) if x) if (d0 or dcl) else '', k + 1)
    return ev


def treasury(days):
    rate = {}
    for y in range(2016, 2027):
        p = S + f'treasury/bills_{y}.csv'
        for r in csv.DictReader(open(p)):
            k = [c for c in r if c.strip().upper() == '13 WEEKS COUPON EQUIVALENT']
            v = num(r[k[0]]) if k else np.nan
            if np.isfinite(v):
                rate[mdy(r['Date'])] = v
    out = np.full(len(days), np.nan)
    last = np.nan
    for i, d in enumerate(days):
        last = rate.get(d, last)
        out[i] = last
    return (1 + out / 100.0) ** (1 / 252.0) - 1, out


def yahoo_divs(path):
    d = json.load(open(path))['chart']['result'][0]
    ev = (d.get('events') or {}).get('dividends') or {}
    out = {}
    for v in ev.values():
        day = dt.datetime.fromtimestamp(v['date'], dt.timezone.utc) - dt.timedelta(hours=5)
        out[day.date().isoformat()] = out.get(day.date().isoformat(), 0.0) + v['amount']
    return out


def main():
    stats = {}
    spy = load_px(S + 'nasdaq_px/SPY.json')
    days = sorted(d for d in spy if d >= common.START and d <= '2026-11-27')
    di = {d: i for i, d in enumerate(days)}
    n = len(days)
    spy_close = np.array([spy[d][1] for d in days])
    spy_open = np.array([spy[d][0] for d in days])
    spy_div = np.zeros(n)
    sd = yahoo_divs(S + 'yahoo/SPY.json') if os.path.exists(S + 'yahoo/SPY.json') else {}
    stats['spy_dividends_source'] = 'yahoo' if sd else 'MISSING'
    for d, a in sd.items():
        if d in di:
            spy_div[di[d]] += a
    spy_tr = np.full(n, np.nan)
    spy_tr[1:] = (spy_close[1:] + spy_div[1:]) / spy_close[:-1] - 1
    tb, tb_rate = treasury(days)
    stats['days'] = [days[0], days[-1], n]
    stats['spy_dividends'] = int((spy_div > 0).sum())

    comp, left, n_tick = common.companies()
    status = {r['symbol']: r for r in csv.DictReader(open(S + 'nasdaq_div/_status.csv'))}
    snaps = common.member_snapshots()
    # membership per day: index of the snapshot in force
    snap_idx = np.searchsorted([s[0] for s in snaps], days, side='right') - 1
    syms = []
    for s, r in status.items():
        if r['class'] == 'stocks' and int(r['cash_since_2016'] or 0) > 0 and os.path.exists(S + f'nasdaq_px/{s}.json'):
            syms.append(s)
    etfs = [s for s in common.ETFS_V5 if os.path.exists(S + f'nasdaq_px/{s}.json')]
    allsym = sorted(syms) + etfs
    m = len(allsym)
    O = np.full((m, n), np.nan)  # noqa: E741
    C = np.full((m, n), np.nan)
    V = np.full((m, n), np.nan)
    A = np.full((m, n), np.nan)
    MEM = np.zeros((m, n), dtype=bool)
    ev_rows = []
    for k, s in enumerate(allsym):
        px = load_px(S + f'nasdaq_px/{s}.json')
        for d, (o, c, v) in px.items():
            if d in di:
                O[k, di[d]], C[k, di[d]], V[k, di[d]] = o, c, v
        C[k][C[k] <= 0] = np.nan
        O[k][~(O[k] > 0)] = np.nan
        if s in etfs:
            # amendment 5: ETF closes are not on a cent grid; factors from the payout-yield series (SRET's 1:3
            # reverse split between its Dec 5 and Dec 29, 2022 payouts; no step in the other five)
            A[k] = 1.0
            if s == 'SRET':
                A[k, :di['2022-12-29']] = 1 / 3
                A[k, di['2022-12-06']:di['2022-12-29']] = np.nan
        else:
            A[k] = tidy_factor(split_factor(O[k], C[k]))
        if s in comp:
            info = comp[s]
            ts = set(info['tickers'])
            for i in range(n):
                MEM[k, i] = bool(ts & snaps[snap_idx[i]][1]) or (info['added'] != '' and days[i] >= info['added'])
        else:
            MEM[k] = True  # ETFs
        for e, (amt, dcl, nrows) in sorted(div_events(S + f'nasdaq_div/{s}.json').items()):
            if e < '2016-11-01':
                continue
            ev_rows.append([s, 'etf' if s in etfs else 'stock', e, round(amt, 6), dcl, nrows])
    np.savez_compressed(S + 'panel.npz', days=np.array(days), syms=np.array(allsym), O=O, C=C, V=V, A=A, MEM=MEM,
                        spy_close=spy_close, spy_open=spy_open, spy_div=spy_div, spy_tr=spy_tr, tb=tb,
                        tb_rate=tb_rate)
    with gzip.open(common.HERE + 'events.csv.gz', 'wt', newline='') as f:
        w = csv.writer(f)
        w.writerow(['symbol', 'kind', 'ex_date', 'amount', 'declared', 'rows'])
        w.writerows(ev_rows)
    stats.update({'member_tickers': n_tick, 'companies_kept': len(comp), 'left_out': len(left),
                  'left_out_reasons': {k: sum(1 for v in left.values() if v == k) for k in set(left.values())},
                  'nasdaq_non_nasdaq': sum(1 for r in status.values() if 'Non-Nasdaq' in r['message']),
                  'nasdaq_served_with_dividends_since_2016': len(syms), 'etfs': etfs,
                  'events_raw': len(ev_rows), 'candidate_factors': len(CANDS)})
    json.dump(stats, open(common.HERE + 'prep_stats.json', 'w'), indent=1)
    print(json.dumps(stats, indent=1))


if __name__ == '__main__':
    main()
