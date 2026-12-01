"""Events from filings only (PLAN.md section 3): exclusions, the activist list, one event per company per 365 days.

Usage: events.py [matches]   -> events.csv.gz (the events from 2005, with their flags) and event_stats.json;
       with "matches": act_matches.csv (the distinct filer names each activist pattern matches, with counts).
Reads filings.csv.gz, subjects.csv.gz, acceptance.csv.gz (if present) and activists.csv. No price is read.
"""
import csv
import datetime as dt
import gzip
import json
import os
import re
import sys
from zoneinfo import ZoneInfo

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script's folder
import common  # noqa: E402

FUND_SIC = {'6722', '6726', '6770', '6221'}
FUND_NAME = re.compile(r'\bFUND\b|\bETF\b|\bETN\b|INCOME SHARES|MUNICIPAL|ACQUISITION CORP|BLANK CHECK', re.I)
NY = ZoneInfo('America/New_York')


def activists():
    out = []
    for r in csv.DictReader(open(common.HERE + 'activists.csv')):
        out.append((r['group'], r['activist'], re.compile(r['filer_name_pattern'], re.I)))
    return out


def match(name, acts):
    for g, a, rx in acts:
        if rx.search(name or ''):
            return g, a
    return '', ''


def read_gz(name):
    p = name if name.startswith('/') else common.HERE + name
    if not os.path.exists(p):
        return []
    with gzip.open(p, 'rt') as f:
        return list(csv.DictReader(f))


def ny_time(accepted):
    """EDGAR's acceptanceDateTime ('...Z') is UTC (checked in PLAN.md 3d) -> naive New York time string."""
    if not accepted:
        return ''
    t = dt.datetime.fromisoformat(accepted.replace('Z', '+00:00')).astimezone(NY)
    return t.strftime('%Y-%m-%d %H:%M:%S')


def main(matches=False):
    acts = activists()
    filings = read_gz(common.raw('work', 'filings.csv.gz'))
    subj = {r['cik']: r for r in read_gz('subjects.csv.gz')}
    acc = {r['adsh']: r['accepted'] for r in read_gz('acceptance.csv.gz')}
    if matches:
        cnt = {}
        for r in filings:
            g, a = match(r['filer_name'], acts)
            if a:
                k = (g, a, r['filer_name'], r['filer_cik'])
                cnt[k] = cnt.get(k, 0) + 1
        with open(common.HERE + 'act_matches.csv', 'w', newline='') as f:
            w = csv.writer(f)
            w.writerow(['group', 'activist', 'filer_name', 'filer_cik', 'initial_13Ds_2004_2026'])
            for k in sorted(cnt):
                w.writerow(list(k) + [cnt[k]])
        print('activist filer names', len(cnt), 'filings', sum(cnt.values()))
        return
    rows = []
    for r in filings:
        s = subj.get(r['subject_cik'], {})
        sic = s.get('sic') or (r['sics'].split()[0] if r['sics'] else '')
        name = s.get('name') or r['subject_name']
        tickers = r['subject_tickers'] or s.get('tickers', '')
        why = ''
        if r['filer_cik'] and r['filer_cik'] == r['subject_cik']:
            why = 'filer_is_subject'
        elif sic in FUND_SIC or FUND_NAME.search(name or '') or FUND_NAME.search(r['subject_name'] or ''):
            why = 'fund_or_shell'
        g, a = match(r['filer_name'], acts)
        rows.append({'adsh': r['adsh'], 'file_date': r['file_date'], 'accepted_ny': ny_time(acc.get(r['adsh'], '')),
                     'subject_cik': r['subject_cik'], 'subject_name': name, 'tickers': tickers.replace(' ', ''),
                     'sic': sic, 'filer_cik': r['filer_cik'], 'filer_name': r['filer_name'], 'act_group': g,
                     'activist': a, 'excluded': why})
    rows.sort(key=lambda x: (x['accepted_ny'] or x['file_date'] + ' 23:59:59', x['adsh']))
    last = {'all': {}, 'act': {}}
    for x in rows:
        when = dt.date.fromisoformat(x['file_date'])
        for u in ('all', 'act'):
            x['ev_' + u] = 0
            if x['excluded'] or (u == 'act' and not x['activist']):
                continue
            prev = last[u].get(x['subject_cik'])
            if prev is None or (when - prev).days > 365:
                x['ev_' + u] = 1
                last[u][x['subject_cik']] = when
    keep = [x for x in rows if x['file_date'] >= '2005-01-01']
    with gzip.open(common.HERE + 'events.csv.gz', 'wt', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(keep[0].keys()))
        w.writeheader()
        w.writerows(x for x in keep if x['ev_all'] or x['ev_act'])
    st = {}
    for x in keep:
        y = x['file_date'][:4]
        d = st.setdefault(y, {'initial': 0, 'excluded_filer_is_subject': 0, 'excluded_fund_or_shell': 0,
                              'events_all': 0, 'events_all_with_ticker': 0, 'events_act': 0,
                              'events_act_with_ticker': 0, 'act_filings': 0})
        d['initial'] += 1
        if x['excluded']:
            d['excluded_' + x['excluded']] += 1
        d['act_filings'] += bool(x['activist'])
        for u in ('all', 'act'):
            d['events_' + u] += x['ev_' + u]
            d[f'events_{u}_with_ticker'] += x['ev_' + u] * bool(x['tickers'])
    json.dump(st, open(common.HERE + 'event_stats.json', 'w'), indent=1, sort_keys=True)
    tot = {k: sum(v[k] for v in st.values()) for k in next(iter(st.values()))}
    print(tot)


if __name__ == '__main__':
    main(len(sys.argv) > 1 and sys.argv[1] == 'matches')
