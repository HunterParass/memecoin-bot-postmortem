"""Names only (no prices, no returns): the tickers the PEAD study's map doesn't cover, for the hand review of
PLAN.md section 3. For each such S&P 500 member ticker (Dec 1998 - Nov 2026) that Yahoo has data for on its
member days: the index company's name (Wikipedia's changes table, PEAD's lists) and Yahoo's company name.

Writes review_candidates.csv (repo). The decisions go in ticker_review.csv by hand.
"""
import csv
import gzip
import json
import os
import re
import sys

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import HERE, PEAD, raw_dir  # noqa: E402

sys.path.insert(0, PEAD)
import mapping as pead_mapping  # noqa: E402


def clean(cell):
    cell = re.sub(r'<!--.*?-->', '', cell)
    cell = re.sub(r'<ref[^>]*/>', '', cell)
    cell = re.sub(r'<ref.*?</ref>', '', cell)
    cell = re.sub(r'\[\[(?:[^|\]]*\|)?([^\]]*)\]\]', r'\1', cell)
    cell = re.sub(r'\{\{[A-Za-z ]*\|([^}|]*)\}\}', r'\1', cell)
    return cell.strip()


def table_rows(text, start_marker):
    i = text.index(start_marker)
    j = text.index('\n|}', i)
    rows = []
    for chunk in text[i:j].split('\n|-')[1:]:
        cells = []
        for line in chunk.split('\n'):
            if line.startswith('!') or not line.startswith('|'):
                continue
            cells += line.lstrip('|').split('||')
        rows.append([clean(c) for c in cells])
    return [r for r in rows if r]


def wiki_names():
    """ticker -> set of company names from Wikipedia's changes table (added or removed) and current list."""
    names = {}
    hist = open(raw_dir('wiki') + 'hist_raw.wiki').read()
    for r in table_rows(hist, 'id="changes"'):
        if len(r) >= 5:
            for t, n in ((r[1], r[2]), (r[3], r[4])):
                t = t.strip()
                if t and n:
                    names.setdefault(t, set()).add(n)
    cur = open(raw_dir('wiki') + 'sp500_raw.wiki').read()
    for r in table_rows(cur, 'id="constituents"'):
        if len(r) >= 2:
            names.setdefault(r[0].replace(' ', ''), set()).add(r[1])
    return names


def member_spans():
    """ticker -> (first, last) member date since Dec 1998."""
    snaps = [(d, t) for d, t in csv.reader(gzip.open(PEAD + 'members.csv.gz', 'rt')) if d != 'date']
    span = {}
    for k, (d, t) in enumerate(snaps):
        nxt = snaps[k + 1][0] if k + 1 < len(snaps) else '2026-11-30'
        if nxt < '1998-12-01':
            continue
        for x in t.split(','):
            a, _ = span.get(x, (max(d, '1998-12-01'), None))
            span[x] = (a, nxt)
    return span


def main():
    used = {r['ticker'] for r in pead_mapping.usable()}
    tc = {r['ticker']: r for r in csv.DictReader(open(PEAD + 'ticker_cik.csv'))}
    uni = {r['ticker']: r for r in csv.DictReader(open(PEAD + 'universe_tickers.csv'))}
    wn = wiki_names()
    span = member_spans()
    out = []
    for t, (a, b) in sorted(span.items()):
        if t in used:
            continue
        p = raw_dir('yahoo') + t.replace('.', '-') + '.json.gz'
        if not os.path.exists(p):
            continue
        try:
            r = json.load(gzip.open(p))['chart']['result'][0]
        except Exception:
            continue
        ts = r.get('timestamp') or []
        if not ts:
            continue
        first = pd.Timestamp(ts[0], unit='s').strftime('%Y-%m-%d')
        last = pd.Timestamp(ts[-1], unit='s').strftime('%Y-%m-%d')
        if last < a or first > b:  # no Yahoo data on any member day
            continue
        m = r['meta']
        names = set(wn.get(t, set()))
        u = uni.get(t, {})
        if u.get('wiki_name'):
            names.add(u['wiki_name'])
        for x in (u.get('removed_names') or '').split(';'):
            if ':' in x:
                names.add(x.split(':', 1)[1])
        out.append({'ticker': t, 'member_from': a, 'member_to': b, 'yahoo_first': first, 'yahoo_last': last,
                    'yahoo_name': m.get('longName') or m.get('shortName') or '', 'yahoo_type': m.get('instrumentType'),
                    'index_names': ' | '.join(sorted(names)), 'pead_status': tc.get(t, {}).get('name_check', 'pre2004'),
                    'pead_sec_name': tc.get(t, {}).get('sec_name', '')})
    with open(HERE + 'review_candidates.csv', 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(out[0]))
        w.writeheader()
        w.writerows(out)
    print(len(out), 'tickers to review')


if __name__ == '__main__':
    main()
