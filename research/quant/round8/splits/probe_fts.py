"""Look at EDGAR full-text search hits (filing dates, forms, items only; no prices) while choosing the phrase lists.

Usage: probe_fts.py <phrases file> <cik,cik,...> [start] [end] [forms]
Raw pages go to scratch probe/ (deleted at the end)."""
import hashlib
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402


def main():
    q = common.query_from_file(sys.argv[1])
    ciks = [c.zfill(10) for c in sys.argv[2].split(',')]
    start = sys.argv[3] if len(sys.argv) > 3 else '2001-01-01'
    end = sys.argv[4] if len(sys.argv) > 4 else '2026-11-30'
    forms = sys.argv[5] if len(sys.argv) > 5 else '8-K'
    os.makedirs(common.S + 'probe', exist_ok=True)
    stub = common.S + 'probe/' + hashlib.md5((q + str(ciks) + start + end + forms).encode()).hexdigest()[:12]
    hits, total, ok = common.fts_all(q, ciks, start, end, stub, forms=forms)
    print('total', total, 'complete', ok)
    rows = sorted({(h['_source']['ciks'][0], h['_source']['file_date'], h['_source']['form'],
                    ','.join(h['_source'].get('items') or []), h['_source']['adsh'],
                    h['_source'].get('file_description') or '') for h in hits})
    for r in rows:
        print(*r)


if __name__ == '__main__':
    main()
