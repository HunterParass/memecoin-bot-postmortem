"""Step 4: the baskets of every test (PLAN sections 2-3), from holdings only (no prices are read here).

Writes baskets.csv.gz (one row per stock per formation), and adds a summary (counts, exits, checksums) to
frozen.json. Formation days come from a rule-based NYSE calendar (checked against SPY's dates later, in prepare.py).
"""
import bisect
import csv
import datetime as dt
import gzip
import hashlib
import json
import os
import sys
import zoneinfo

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402

NY = zoneinfo.ZoneInfo('America/New_York')
PEAD = common.HERE + '../pead/'
BRK = 1067983


# ---------- calendar ----------
def _easter(y):
    a, b, c = y % 19, y // 100, y % 100
    d, e = b // 4, b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    l_ = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l_) // 451
    month = (h + l_ - 7 * m + 114) // 31
    day = ((h + l_ - 7 * m + 114) % 31) + 1
    return dt.date(y, month, day)


def _nth_weekday(y, m, wd, n):
    d = dt.date(y, m, 1)
    d += dt.timedelta((wd - d.weekday()) % 7)
    return d + dt.timedelta(7 * (n - 1))


def _last_weekday(y, m, wd):
    d = dt.date(y + (m == 12), m % 12 + 1, 1) - dt.timedelta(1)
    return d - dt.timedelta((d.weekday() - wd) % 7)


def _observed(d):
    if d.weekday() == 5:
        return d - dt.timedelta(1)
    if d.weekday() == 6:
        return d + dt.timedelta(1)
    return d


def holidays(y):
    h = {_nth_weekday(y, 1, 0, 3), _nth_weekday(y, 2, 0, 3), _easter(y) - dt.timedelta(2),
         _last_weekday(y, 5, 0), _nth_weekday(y, 9, 0, 1), _nth_weekday(y, 11, 3, 4),
         _observed(dt.date(y, 7, 4)), _observed(dt.date(y, 12, 25))}
    nyd = dt.date(y, 1, 1)
    if nyd.weekday() != 5:  # NYSE does not observe New Year's on the Friday before
        h.add(_observed(nyd))
    if y >= 2022:
        h.add(_observed(dt.date(y, 6, 19)))
    h |= {dt.date(2012, 10, 29), dt.date(2012, 10, 30), dt.date(2018, 12, 5), dt.date(2025, 1, 9)}
    return h


_HOL = set()
for _y in range(2011, 2028):
    _HOL |= holidays(_y)


def trading(d):
    return d.weekday() < 5 and d not in _HOL


def next_trading(d, strict=True):
    d = d + dt.timedelta(1) if strict else d
    while not trading(d):
        d += dt.timedelta(1)
    return d


def prev_trading(d):
    while not trading(d):
        d -= dt.timedelta(1)
    return d


def deadline(period_end):
    d = period_end + dt.timedelta(45)
    while not trading(d):  # SEC deadlines move to the next business day
        d += dt.timedelta(1)
    return d


def fday(period_end):
    return next_trading(deadline(period_end))


def quarter_ends(first, last):
    out, y, q = [], first.year, (first.month - 1) // 3
    while True:
        m = 3 * (q + 1)
        d = dt.date(y, m, 31 if m in (3, 12) else 30)
        if d > last:
            return out
        if d >= first:
            out.append(d)
        q += 1
        if q == 4:
            q, y = 0, y + 1


def prev_qend(d):
    return quarter_ends(dt.date(d.year - 1, 1, 1), d - dt.timedelta(1))[-1]


def accepted_ny(f):
    return dt.datetime.fromisoformat(f['acceptanceDateTime'].replace('Z', '+00:00')).astimezone(NY)


def brk_formation(f):
    """The first close at least 30 minutes after acceptance (PLAN test 1)."""
    t = accepted_ny(f)
    d = t.date()
    if trading(d) and (t.hour, t.minute) <= (15, 30):
        return d
    return next_trading(d)


# ---------- S&P 500 members ----------
def load_members():
    dates, sets = [], []
    with gzip.open(PEAD + 'members.csv.gz', 'rt') as f:
        for r in csv.DictReader(f):
            dates.append(dt.date.fromisoformat(r['date']))
            sets.append(set(t.replace('.', '-') for t in r['tickers'].split(',')))
    return dates, sets


MEM_DATES, MEM_SETS = load_members()


def members(d):
    return MEM_SETS[bisect.bisect_right(MEM_DATES, d) - 1]


# ---------- holdings ----------
FILINGS = {}


def filings_of(cik):
    if cik not in FILINGS:
        FILINGS[cik] = common.originals(cik)
    return FILINGS[cik]


def latest_before(cik, t_ny, oldest_period):
    """The latest original 13F-HR accepted before t_ny, if its period is not older than oldest_period."""
    best = None
    for f in filings_of(cik):
        if accepted_ny(f) < t_ny and (best is None or f['reportDate'] > best['reportDate']):
            best = f
    if best and dt.date.fromisoformat(best['reportDate']) >= oldest_period:
        return best
    return None


def filing_for_period(cik, period):
    for f in filings_of(cik):
        if f['reportDate'] == period:
            return f
    return None


POS = {}


def pos(acc):
    if acc not in POS:
        POS[acc] = common.positions(acc)
    return POS[acc]


VANGUARD_RESTATED = {'2015-09-30': '0000950123-15-011453'}  # same-day full restatement of a partial original


def sp_weights(period):
    """S&P 500 weight of each issuer from Vanguard's 13F (PLAN section 1, Amendments 2 and 5): its latest filing
    for that period or before (Vanguard files only 13F-NT from 2026 Q1)."""
    fl = [f for f in filings_of(common.VANGUARD) if f['reportDate'] <= period]
    if not fl:
        return None, None
    f = fl[-1]
    acc = VANGUARD_RESTATED.get(f['reportDate'], f['accessionNumber'])
    vp = pos(acc)
    if vp is None:
        return None, None
    mem = members(dt.date.fromisoformat(f['reportDate']))
    den = sum(p['value'] for p in vp if p['ticker'] and p['ticker'].replace('.', '-') in mem)
    matched = sum(1 for p in vp if p['ticker'] and p['ticker'].replace('.', '-') in mem)
    return {p['issuer6']: p['value'] / den for p in vp}, {'members_matched': matched, 'members': len(mem),
                                                          'vanguard_period': f['reportDate']}


def cusip_tickers():
    """Every ticker 13f.info gives a CUSIP in any downloaded filing, most frequent first (Amendment 6)."""
    import collections
    out = collections.defaultdict(collections.Counter)
    for fn in os.listdir(common.S + '13finfo'):
        with gzip.open(common.S + '13finfo/' + fn, 'rt') as f:
            for r in json.load(f)['data']:
                if r[0] and r[3]:
                    out[r[3].upper()][r[0].replace('.', '-')] += 1
    return out


CT = None


def stock_row(test, fdate, p, f, managers, fw):
    return {'test': test, 'formed': fdate.isoformat(), 'period': f['reportDate'], 'issuer6': p['issuer6'],
            'cusip': p['cusip'], 'ticker': (p['ticker'] or '').replace('.', '-'), 'name': p['name'], 'cls': p['cls'],
            'implied_price': round(p['class_value'] * 1000 / p['shares'], 4) if p['shares'] else '',
            'filing_weight': fw, 'managers': '|'.join(managers),
            'alt_tickers': '|'.join(t for t, _ in CT[p['cusip']].most_common()
                                    if t != (p['ticker'] or '').replace('.', '-'))}


def pooled(test, fdate, picks):
    """picks: list of (manager, filing, position). Distinct issuers, equal weight; filing_weight = summed 13F weight."""
    by = {}
    for m, f, p in picks:
        e = by.setdefault(p['issuer6'], {'p': p, 'f': f, 'ms': [], 'w': 0.0})
        e['ms'].append(m)
        e['w'] += p['weight']
        if p['value'] > e['p']['value']:
            e['p'], e['f'] = p, f
    tot = sum(e['w'] for e in by.values())
    return [stock_row(test, fdate, e['p'], e['f'], e['ms'], round(e['w'] / tot, 6)) for e in by.values()]


def main():
    global CT
    CT = cusip_tickers()
    fz = json.load(open(common.HERE + 'frozen.json'))
    listed = fz['listed_managers']
    out, summary, exits = [], {}, {'pairs': 0, 'next_known': 0, 'gone': 0, 'cut_half': 0}
    spcheck = []
    # test 1: Berkshire top 10, formed after each original 13F-HR
    n1 = 0
    for f in filings_of(BRK):
        ps = pos(f['accessionNumber'])
        if ps is None:
            print('missing holdings', f['accessionNumber'])
            continue
        top = ps[:10]
        tw = sum(p['weight'] for p in top)
        fd = brk_formation(f)
        for p in top:
            out.append(stock_row('BRK10', fd, p, f, ['BRK'], round(p['weight'] / tw, 6)))
        n1 += 1
    summary['BRK10'] = {'formations': n1}
    # tests 2-4 at the common formation day F; TOP5_QEND is the no-delay sensitivity
    ends = quarter_ends(dt.date(2013, 12, 31), dt.date(2026, 9, 30))
    counts = {'TOP5': [], 'BEST': [], 'CONSENSUS': [], 'managers': []}
    for qe in ends:
        fd = fday(qe)
        t_cut = dt.datetime(fd.year, fd.month, fd.day, 15, 30, tzinfo=NY)
        used = []
        for m in listed:
            f = latest_before(m['cik'], t_cut, prev_qend(qe))
            if f is not None and pos(f['accessionNumber']):
                used.append((m, f))
        counts['managers'].append((fd.isoformat(), len(used)))
        top5, best, held = [], [], {}
        for m, f in used:
            ps = pos(f['accessionNumber'])
            name = m['filer']
            top5 += [(name, f, p) for p in ps[:5]]
            spw, info = sp_weights(f['reportDate'])
            if info:
                spcheck.append((info['vanguard_period'], info['members_matched'], info['members']))
            ow = sorted(ps, key=lambda p: -(p['weight'] - (spw.get(p['issuer6'], 0.0) if spw else 0.0)))
            best.append((name, f, ow[0]))
            for p in ps:
                held.setdefault(p['issuer6'], []).append((name, f, p))
            # exits: is each top-5 position still held at the manager's next quarter end?
            nq = quarter_ends(dt.date.fromisoformat(f['reportDate']) + dt.timedelta(1),
                              dt.date.fromisoformat(f['reportDate']) + dt.timedelta(95))[0]
            nf = filing_for_period(m['cik'], nq.isoformat()) or (
                filing_for_period(common.SUCCESSOR.get(m['cik'], [0])[0], nq.isoformat())
                if m['cik'] in common.SUCCESSOR else None)
            nps = pos(nf['accessionNumber']) if nf else None
            for p in ps[:5]:
                exits['pairs'] += 1
                if nps is None:
                    continue
                exits['next_known'] += 1
                nxt = {q['issuer6']: q for q in nps}
                if p['issuer6'] not in nxt:
                    exits['gone'] += 1
                elif nxt[p['issuer6']]['shares'] < 0.5 * p['shares'] and nxt[p['issuer6']]['cusip'] == p['cusip']:
                    exits['cut_half'] += 1
        r5 = pooled('TOP5', fd, top5)
        rb = pooled('BEST', fd, best)
        cons = sorted(held.items(), key=lambda kv: (-len(kv[1]), -sum(x[2]['weight'] for x in kv[1]), kv[0]))[:10]
        rc = pooled('CONSENSUS', fd, [x for _, lst in cons for x in lst])
        for r in rc:
            r['n_holders'] = len(r['managers'].split('|'))
        out += r5 + rb + rc
        counts['TOP5'].append(len(r5))
        counts['BEST'].append(len(rb))
        counts['CONSENSUS'].append(len(rc))
        # no-delay sensitivity: the same managers' holdings for period qe, bought at the quarter-end close
        q5 = []
        for m in listed:
            f = filing_for_period(m['cik'], qe.isoformat())
            if f is None and m['cik'] in common.SUCCESSOR:
                f = filing_for_period(common.SUCCESSOR[m['cik']][0], qe.isoformat())
            if f is not None and pos(f['accessionNumber']):
                q5 += [(m['filer'], f, p) for p in pos(f['accessionNumber'])[:5]]
        out += pooled('TOP5_QEND', prev_trading(qe), q5)
    for r in out:
        r.setdefault('n_holders', '')
    cols = ['test', 'formed', 'period', 'issuer6', 'cusip', 'ticker', 'alt_tickers', 'name', 'cls', 'implied_price',
            'filing_weight', 'managers', 'n_holders']
    path = common.HERE + 'baskets.csv.gz'
    with gzip.open(path, 'wt', newline='') as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(out)
    raw = gzip.open(path, 'rb').read()
    summary.update({k: {'formations': len(v), 'min': min(v), 'median': sorted(v)[len(v) // 2], 'max': max(v)}
                    for k, v in counts.items() if k != 'managers'})
    summary['managers_per_formation'] = counts['managers']
    summary['exits_top5'] = exits
    summary['vanguard_member_match_min'] = min(spcheck, key=lambda x: x[1] / x[2]) if spcheck else None
    summary['baskets_sha256'] = hashlib.sha256(raw).hexdigest()
    summary['rows'] = len(out)
    fz['baskets'] = summary
    fz['baskets_written_utc'] = dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%d %H:%M')
    json.dump(fz, open(common.HERE + 'frozen.json', 'w'), indent=1)
    print(json.dumps({k: v for k, v in summary.items() if k != 'managers_per_formation'}, indent=1))
    print('managers per formation', counts['managers'])


if __name__ == '__main__':
    main()
