"""EDGAR full-text search for buyback-authorisation phrases (phrases_buyback.txt) in the 8-Ks of every usable CIK,
2003-07-01 to 2026-11-30, 25 CIKs per search. Raw pages go to scratch fts_buyback/. Writes (repo)
buyback_hits.csv.gz: one row per (CIK, matched document) with the filing metadata (no text, no price)."""
import csv
import gzip
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402

START, END = '2003-07-01', '2026-11-30'


def run(q, ciks, start, end, d, tag, rows, log):
    hits, total, ok = common.fts_all(q, ciks, start, end, d + tag)
    if not ok and total is not None and total >= 10000 and start < end:
        # Too many hits for one search: split the dates in two.
        import datetime as dt
        a, b = dt.date.fromisoformat(start), dt.date.fromisoformat(end)
        mid = a + (b - a) / 2
        run(q, ciks, start, mid.isoformat(), d, tag + 'a', rows, log)
        run(q, ciks, (mid + dt.timedelta(days=1)).isoformat(), end, d, tag + 'b', rows, log)
        return
    log.append([tag, start, end, total, int(ok)])
    want = set(ciks)
    for h in hits:
        s = h['_source']
        for c in s.get('ciks') or []:
            if c in want:
                rows.add((c, s['adsh'], s['file_date'], s['form'], ','.join(s.get('items') or []),
                          s.get('file_type') or '', (s.get('file_description') or '').strip(), h['_id']))


def main():
    d = common.S + 'fts_buyback/'
    os.makedirs(d, exist_ok=True)
    q = common.query_from_file(common.HERE + 'phrases_buyback.txt')
    ciks = sorted({r['cik'] for r in common.usable_tickers()})
    rows, log = set(), []
    for b in range(0, len(ciks), 25):
        run(q, ciks[b:b + 25], START, END, d, f'b{b:04d}', rows, log)
        print(b, len(rows), log[-1], flush=True)
    with gzip.open(common.HERE + 'buyback_hits.csv.gz', 'wt', newline='') as f:
        w = csv.writer(f)
        w.writerow(['cik', 'adsh', 'file_date', 'form', 'items', 'file_type', 'file_description', 'doc_id'])
        w.writerows(sorted(rows))
    with open(d + '_log.csv', 'w', newline='') as f:
        csv.writer(f).writerows(log)
    print('done', len(rows), 'rows;', sum(1 for x in log if not x[4]), 'incomplete searches', flush=True)


if __name__ == '__main__':
    main()
