"""Step 2: map each former member's ticker to an SEC CIK with EDGAR's public entity search (exact ticker only).

Writes ticker_cik.csv (repo): ticker, cik, sec_name, source, name_check.
"""
import csv
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import net  # noqa: E402

S = '/tmp/claude-0/-home-user-ClaudeBot/f62d2d9a-0cec-5214-adbc-86d9abf319f5/scratchpad/r8pead/'
HERE = os.path.dirname(os.path.abspath(__file__)) + '/'
GENERIC = {'inc', 'corp', 'corporation', 'company', 'co', 'the', 'group', 'holdings', 'holding', 'ltd', 'plc',
           'international', 'and', 'of', 'class', 'a', 'b', 'c', 'llc', 'lp', 'nv', 'sa', 'ag', 'de', 'new', 'trust',
           'incorporated', 'limited', 'cos', 'companies', 'technologies', 'systems', 'industries', 'services',
           'financial', 'energy', 'resources', 'communications', 'enterprises', 'brands', 'partners', 'global',
           'america', 'american',
           'us', 'usa', 'na', 'com'}


def words(name):
    name = re.sub(r'\(.*?\)', ' ', name.lower())
    return {w for w in re.findall(r'[a-z0-9]+', name.replace('&', ' ')) if w not in GENERIC and len(w) > 1}


def main():
    os.makedirs(S + 'efts', exist_ok=True)
    rows = list(csv.DictReader(open(HERE + 'universe_tickers.csv')))
    out = []
    for r in rows:
        t = r['ticker']
        if r['is_current'] == '1':
            out.append([t, r['wiki_cik'], r['wiki_name'], 'wikipedia', 'current'])
            continue
        cands = []
        for q in sorted({t, t.replace('.', '-'), t.replace('.', '')}):
            path = S + f'efts/{q}.json'
            code = net.get(f'https://efts.sec.gov/LATEST/search-index?keysTyped={q}', path)
            if code not in (200, -1):
                print('efts', q, code, flush=True)
                continue
            try:
                hits = json.load(open(path))['hits']['hits']
            except Exception:
                continue
            for h in hits:
                tk = re.split(r'[,\s]+', h['_source'].get('tickers', '') or '')
                if q in tk:
                    cands.append((h['_id'], h['_source']['entity']))
        if not cands:
            out.append([t, '', '', 'none', 'no_sec_match'])
            continue
        cik, name = cands[0]
        removed = [x.split(':', 1)[1] for x in r['removed_names'].split(';') if ':' in x]
        if removed:
            ok = any(words(name) & words(rn) for rn in removed)
            check = 'same_name' if ok else 'reused_ticker'
        else:
            check = 'not_listed'
        out.append([t, cik.zfill(10), name, 'efts', check])
    with open(HERE + 'ticker_cik.csv', 'w', newline='') as f:
        w = csv.writer(f)
        w.writerow(['ticker', 'cik', 'sec_name', 'source', 'name_check'])
        w.writerows(out)
    from collections import Counter
    print(Counter(x[4] for x in out))


if __name__ == '__main__':
    main()
