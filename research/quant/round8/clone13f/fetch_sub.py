"""Step 1: EDGAR filing lists (data.sec.gov submissions JSON, metadata only) for the candidate 13F filers.

Raw files go to scratch secsub/. Usage: fetch_sub.py CIK [CIK ...]
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import net  # noqa: E402

S = '/tmp/claude-0/-home-user-ClaudeBot/f62d2d9a-0cec-5214-adbc-86d9abf319f5/scratchpad/r8clone13f/secsub/'


def fetch(cik):
    os.makedirs(S, exist_ok=True)
    cik = int(cik)
    path = S + f'CIK{cik:010d}.json'
    code = net.get(f'https://data.sec.gov/submissions/CIK{cik:010d}.json', path)
    if code not in (200, -1):
        print('submissions', cik, code, flush=True)
        return
    d = json.load(open(path))
    for f in d['filings'].get('files', []):  # older pages of the filing list
        p = S + f['name']
        c = net.get('https://data.sec.gov/submissions/' + f['name'], p)
        if c not in (200, -1):
            print('page', f['name'], c, flush=True)


def filings(cik):
    """All filings of one CIK as dicts (recent page plus older pages)."""
    cik = int(cik)
    d = json.load(open(S + f'CIK{cik:010d}.json'))
    pages = [d['filings']['recent']] + [json.load(open(S + f['name'])) for f in d['filings'].get('files', [])]
    out = []
    for r in pages:
        for i in range(len(r['accessionNumber'])):
            out.append({k: r[k][i] for k in ('accessionNumber', 'filingDate', 'reportDate', 'acceptanceDateTime',
                                              'form', 'primaryDocument')})
    return d['name'], out


if __name__ == '__main__':
    for c in sys.argv[1:]:
        fetch(c)
