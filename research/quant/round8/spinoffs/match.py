"""Match each listed spin-off to a ticker and its first trading day (PLAN.md section 3, rules 7-8).

  python -I match.py symbols   -> <scratch>/screener/event_symbols.txt (the tickers to download)
  python -I match.py           -> matched.csv (every kept event: ticker tried, series start, day 1, why unmatched)

A ticker matches if its Nasdaq series (after the planned data fixes) starts between 10 days before the listing proxy
and 120 days after it, and not before the filer's first Form 10. Day 1 then follows Amendment 3 (the first
regular-way day, skipping when-issued trading). Only dates and volumes are read here."""
import csv
import datetime as dt
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402

SPLIT = json.load(open(common.HERE + 'split.json'))['split_date'] if os.path.exists(common.HERE + 'split.json') else ''


def kept_events():
    out = []
    for r in csv.DictReader(open(common.HERE + 'candidates.csv')):
        if r['drop'] == '' and '2005-01-01' <= r['proxy'] <= '2026-11-30':
            out.append(r)
    return out


def ticker_choices(r):
    """Current EDGAR tickers that look like common stock, in EDGAR's order (exchange-listed first)."""
    rec = json.load(open(common.raw('subs', r['cik'] + '.json')))
    t = rec.get('tickers') or []
    e = rec.get('exchanges') or []
    pairs = [(a, (e[i] if i < len(e) else '') or '') for i, a in enumerate(t)]
    good = [(a, x) for a, x in pairs if a and '-' not in a and '.' not in a]
    good.sort(key=lambda p: p[1] == 'OTC')
    return [a for a, _ in good]


def plus(d, n):
    return (dt.date.fromisoformat(d) + dt.timedelta(days=n)).isoformat()


_cal = []


def series_start(sym):
    """First date of the series after the planned fixes (stitch / bad print), or ''."""
    import core
    if not _cal:
        _cal.append(core.Calendar())
    cal = _cal[0]
    s = core.on_calendar(cal, sym)
    if s is None:
        return '', None
    c, fixes = core.fix_series(s['close'], s['vol'])
    ok = np.nonzero(~np.isnan(c))[0]
    if not len(ok):
        return '', fixes
    return str(cal.dates[ok[0]]), fixes


def regular_way_day1(cik, sym, st):
    """Amendment 3: Nasdaq's series include when-issued trading, so day 1 (the first regular-way day) is
    (a) the first series day after the event date of the separation 8-K (the first 8-K filed within 120 days of the
        series start with item 5.02 and item 1.01 or 5.03), if that date is 5 days before to 45 days after the
        series start; else
    (b) the first of the series' first 25 trading days whose volume is at least half the largest of those 25.
    Returns (day1, rule). Uses filing dates and volumes only."""
    import core
    cal = _cal[0]
    rec = json.load(open(common.raw('subs', cik + '.json')))
    hi = plus(st, 120)
    sep = [x for x in rec['filings'] if x[1].startswith('8-K') and st <= x[0] <= hi and '5.02' in (x[2] or '')
           and ('1.01' in x[2] or '5.03' in x[2])]
    s = core.on_calendar(cal, sym)
    c, _ = core.fix_series(s['close'], s['vol'])
    ok = np.nonzero(~np.isnan(c))[0]
    if sep:
        R = sep[0][4] or sep[0][0]
        if plus(st, -5) <= R <= plus(st, 45):
            after = [i for i in ok if cal.dates[i] > R]
            if after:
                return str(cal.dates[after[0]]), '8-K'
    first25 = ok[:25]
    v = s['vol'][first25]
    i = int(np.nonzero(v >= 0.5 * v.max())[0][0])
    return str(cal.dates[first25[i]]), 'volume'


def main():
    ev = kept_events()
    if len(sys.argv) > 1 and sys.argv[1] == 'symbols':
        syms = []
        for r in ev:
            syms += ticker_choices(r)
        syms = list(dict.fromkeys(syms))
        with open(common.raw('screener', 'event_symbols.txt'), 'w') as f:
            for s in syms:
                f.write(f'{s},stocks\n')
        print('events', len(ev), 'symbols', len(syms))
        return
    meta = {}
    for m in common.jl_read(common.raw('nasdaq', '_meta.jsonl')):
        meta[m['symbol']] = m
    rows, used = [], {}
    for r in ev:
        tried = ticker_choices(r)
        res = {'cik': r['cik'], 'name': r['name'], 'proxy': r['proxy'], 'first_f10': r['first_f10'],
               'period': 'fit' if r['proxy'] < SPLIT else 'scored', 'tickers_tried': ' '.join(tried),
               'ticker': '', 'series_start': '', 'day1': '', 'why': '', 'end_state': r['end_state'],
               'end_date': r['end_date']}
        if not tried:
            res['why'] = 'no current ticker (delisted or merged)'
        for t in tried:
            st, fixes = series_start(t)
            if not st:
                res['why'] = res['why'] or f'no Nasdaq series for {t}'
                continue
            lo, hi = max(plus(r['proxy'], -10), r['first_f10']), plus(r['proxy'], 120)
            if lo <= st <= hi:
                d1, how = regular_way_day1(r['cik'], t, st)
                res.update({'ticker': t, 'series_start': st, 'day1': d1, 'day1_rule': how, 'why': '',
                            'fixes': len(fixes or [])})
                break
            res['series_start'] = res['series_start'] or st
            res['why'] = f'series of {t} starts {st}, outside {lo}..{hi}'
        if res['ticker']:
            key = (res['ticker'], res['day1'])
            if key in used:
                res['why'] = 'duplicate of ' + used[key]
                res['ticker'] = ''
            else:
                used[key] = r['cik']
        rows.append(res)
    cols = ['cik', 'name', 'period', 'proxy', 'first_f10', 'tickers_tried', 'ticker', 'series_start', 'day1',
            'day1_rule', 'why', 'end_state', 'end_date', 'fixes']
    with open(common.HERE + 'matched.csv', 'w', newline='') as f:
        w = csv.DictWriter(f, cols, extrasaction='ignore')
        w.writeheader()
        w.writerows(rows)
    n = len(rows)
    k = sum(1 for x in rows if x['ticker'])
    print('events', n, 'matched', k, 'meta', len(meta))


if __name__ == '__main__':
    main()
