"""Split announcements (PLAN.md section 3, Splits).

  fetch_fts_split.py search  EDGAR full-text search for the phrases of phrases_split.txt in the 8-Ks of every usable
                             CIK, 2003-07-01 to 2026-11-30, 25 CIKs per search -> repo split_hits.csv.gz (acceptable
                             documents only, common.doc_ok)
  fetch_fts_split.py match   for every forward split (whole-number ratio >= 1.25, denominator <= 10, ex-date from 2004)
                             in Yahoo's split events of a usable ticker, the earliest acceptable hit of the company
                             filed 200 days before to 1 day before the ex-date that also contains the ratio's words
                             (a second search over the same window) is the announcement (PLAN.md Amendment 2)
                             -> repo split_candidates.csv (one row per Yahoo split)
The batch search plus the date filter gives the same filings as one search per split over its own window.
Raw pages go to scratch fts_split/. Reads no price (only Yahoo's split events: dates and ratios)."""
import csv
import datetime as dt
import gzip
import json
import os
import sys

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402
import fetch_fts_buyback as fb  # noqa: E402

WORDS = {1: 'one', 2: 'two', 3: 'three', 4: 'four', 5: 'five', 6: 'six', 7: 'seven', 8: 'eight', 9: 'nine', 10: 'ten',
         12: 'twelve', 15: 'fifteen', 20: 'twenty', 25: 'twenty five', 30: 'thirty', 40: 'forty', 50: 'fifty'}


def search():
    d = common.S + 'fts_split/'
    os.makedirs(d, exist_ok=True)
    q = common.query_from_file(common.HERE + 'phrases_split.txt')
    ciks = sorted({r['cik'] for r in common.usable_tickers()})
    rows, log = set(), []
    for b in range(0, len(ciks), 25):
        fb.run(q, ciks[b:b + 25], fb.START, fb.END, d, f's{b:04d}', rows, log)
        print(b, len(rows), log[-1], flush=True)
    ok = [r for r in sorted(rows) if common.doc_ok(r[3], r[5], r[6])]
    with gzip.open(common.HERE + 'split_hits.csv.gz', 'wt', newline='') as f:
        w = csv.writer(f)
        w.writerow(['cik', 'adsh', 'file_date', 'form', 'items', 'file_type', 'file_description', 'doc_id'])
        w.writerows(ok)
    with open(d + '_log.csv', 'w', newline='') as f:
        csv.writer(f).writerows(log)
    print('done', len(rows), 'hit rows,', len(ok), 'acceptable;', sum(1 for x in log if not x[4]), 'incomplete',
          flush=True)


def yahoo_splits(sym):
    p = common.S + f'yahoo/{sym}.json.gz'
    if not os.path.exists(p):
        return []
    try:
        r = json.load(gzip.open(p))['chart']['result'][0]
    except Exception:  # noqa: BLE001
        return []
    out = []
    for v in (r.get('events') or {}).get('splits', {}).values():
        d = pd.Timestamp(v['date'], unit='s', tz='UTC').tz_convert('America/New_York').date()
        out.append((d, float(v['numerator']), float(v['denominator'])))
    return out


def match():
    d = common.S + 'fts_split/'
    hits = pd.read_csv(common.HERE + 'split_hits.csv.gz', dtype=str).fillna('')
    by_cik = {}
    for r in common.usable_tickers():
        for ex, num, den in yahoo_splits(r['ticker'].replace('.', '-')):
            # Amendment 2: a real split has small whole-number terms (Yahoo also lists spin-off price
            # adjustments as 'splits', e.g. 10000:4798); den <= 10.
            whole = num == int(num) and den == int(den) and 0 < den <= 10
            if whole and num / den >= 1.25 and ex >= dt.date(2004, 1, 1):
                by_cik.setdefault(r['cik'], {}).setdefault(ex, (num, den, r['ticker']))
    rows = []
    for cik in sorted(by_cik):
        h = hits[hits['cik'] == cik]
        for ex, (num, den, tick) in sorted(by_cik[cik].items()):
            lo = (ex - dt.timedelta(days=200)).isoformat()
            hi = (ex - dt.timedelta(days=1)).isoformat()
            g = h[(h['file_date'] >= lo) & (h['file_date'] <= hi)].sort_values(['file_date', 'adsh', 'doc_id'])
            row = {'cik': cik, 'ticker': tick, 'ex_date': ex.isoformat(), 'num': num, 'den': den,
                   'n_ok_docs': len(g), 'search_ok': 1}
            # Amendment 2: the announcement must also contain the ratio's words ("2 for 1" or "two for one"):
            # one more search over the same window; the earliest split hit that is also a ratio hit is the
            # announcement. Without one, the split has no announcement (counted).
            a, b = int(round(num)), int(round(den))
            alts = [f'"{a} for {b}"']
            if a in WORDS and b in WORDS:  # Amendment 2b: mixed forms too ("20-for-one")
                alts += [f'"{WORDS[a]} for {WORDS[b]}"', f'"{a} for {WORDS[b]}"', f'"{WORDS[a]} for {b}"']
            rh, _, rok = common.fts_all(' OR '.join(alts), [cik], lo, hi, d + f'{cik}_{ex}_ratiowin2')
            radsh = {z['_source']['adsh'] for z in rh}
            row['search_ok'] = int(rok)
            row['earliest_split_hit'] = g['file_date'].iloc[0] if len(g) else ''
            g2 = g[g['adsh'].isin(radsh)]
            if len(g2):
                x = g2.iloc[0]
                row.update({'file_date': x['file_date'], 'adsh': x['adsh'], 'file_type': x['file_type'],
                            'file_description': x['file_description'], 'items': x['items'], 'ratio_found': 1})
            elif len(g):
                row['ratio_found'] = 0
            rows.append(row)
    cols = ['cik', 'ticker', 'ex_date', 'num', 'den', 'n_ok_docs', 'search_ok', 'earliest_split_hit', 'file_date',
            'adsh', 'file_type', 'file_description', 'items', 'ratio_found']
    with open(common.HERE + 'split_candidates.csv', 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(rows)
    print('done', len(rows), 'splits;', sum(1 for r in rows if r.get('adsh')), 'with an announcement', flush=True)


if __name__ == '__main__':
    {'search': search, 'match': match}[sys.argv[1]]()
