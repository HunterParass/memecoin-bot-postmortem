"""Shared paths, the polite downloader and the universe rules (see PLAN.md, section 2)."""
import csv
import gzip
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__)) + '/'
PEAD = os.path.normpath(HERE + '../pead') + '/'
SCRATCH = '/tmp/claude-0/-home-user-ClaudeBot/f62d2d9a-0cec-5214-adbc-86d9abf319f5/scratchpad/r8divcapture/'
UA = 'research-script'
START = '2016-11-28'  # Nasdaq's first price day
ETFS_V5 = ['QYLD', 'KBWD', 'KBWY', 'PEY', 'SRET', 'PFF']
YAHOO_NASDAQ = ['AAPL', 'MSFT', 'CSCO', 'PEP', 'COST', 'NVDA']
YAHOO_ETFS = ['SDIV', 'SPHD', 'XYLD', 'DIV', 'JEPI']
SEED = 20261130

_last = [0.0]


def get(url, dest, min_gap=1.0, timeout=90, tries=3, wait_429=60):
    """Download url to dest with curl (Nasdaq's edge refuses Python's client); returns the HTTP code or None.

    Skips files already there. One request at a time, at least min_gap seconds apart, generic User-Agent.
    """
    if os.path.exists(dest) and os.path.getsize(dest) > 0:
        return -1
    last = None
    for i in range(tries):
        wait = min_gap - (time.time() - _last[0])
        if wait > 0:
            time.sleep(wait)
        _last[0] = time.time()
        p = subprocess.run(['curl', '-sS', '-m', str(timeout), '-A', UA, '-H', 'Accept: application/json',
                            '-w', '\n%{http_code}', url], capture_output=True)
        if p.returncode == 0:
            body, _, code = p.stdout.rpartition(b'\n')
            code = int(code or 0)
            if code == 200:
                tmp = dest + '.part'
                with open(tmp, 'wb') as f:
                    f.write(body)
                os.replace(tmp, dest)
                return 200
            if code in (400, 404, 410):
                return code
            last = f'HTTP {code}'
            if code == 429:
                time.sleep(wait_429 * (i + 1))
                continue
        else:
            last = p.stderr.decode(errors='replace').strip()[:200]
        time.sleep(20 * (i + 1))
    print(f'FAIL {url}: {last}', file=sys.stderr, flush=True)
    return None


def member_snapshots():
    """[(date, set of tickers)] from PEAD's point-in-time list; each row holds until the next."""
    out = []
    with gzip.open(PEAD + 'members.csv.gz', 'rt') as f:
        for r in csv.DictReader(f):
            out.append((r['date'], set(r['tickers'].split(','))))
    return out


def companies():
    """The test's companies: {query symbol: {'tickers': [...], 'cik', 'added', 'current'}} plus counts left out.

    Kept: PEAD's name check 'current' or 'same_name', or its hand review 'keep'. Left out: reused tickers, hand
    review 'drop', and tickers with no SEC company today ('no_sec_match', 'not_listed'). Same CIK = one company;
    query symbol = the ticker current today, else the share class with the most member days.
    """
    snaps = member_snapshots()
    tick = set()
    days = {}
    for k, (d, s) in enumerate(snaps):
        nxt = snaps[k + 1][0] if k + 1 < len(snaps) else '2026-11-30'
        if nxt <= START:
            continue
        lo = max(d, START)
        n = (int(nxt[:4]) - int(lo[:4])) * 366 + (int(nxt[5:7]) - int(lo[5:7])) * 31 + int(nxt[8:]) - int(lo[8:])
        for t in s:
            tick.add(t)
            days[t] = days.get(t, 0) + n
    tc = {r['ticker']: r for r in csv.DictReader(open(PEAD + 'ticker_cik.csv'))}
    ov = {r['ticker']: r['decision'] for r in csv.DictReader(open(PEAD + 'ticker_overrides.csv'))}
    ut = {r['ticker']: r for r in csv.DictReader(open(PEAD + 'universe_tickers.csv'))}
    left = {}
    groups = {}
    for t in sorted(tick):
        r = tc.get(t, {})
        nc = r.get('name_check', 'missing')
        ok = ov.get(t) == 'keep' or (nc in ('current', 'same_name') and ov.get(t) != 'drop')
        if not ok or not r.get('cik'):
            left[t] = ov.get(t) or nc
            continue
        groups.setdefault(r['cik'], []).append(t)
    out = {}
    for cik, ts in groups.items():
        cur = [t for t in ts if ut.get(t, {}).get('is_current') == '1']
        pool = cur or ts
        sym = max(pool, key=lambda t: (days.get(t, 0), t))
        added = max((ut[t]['wiki_added'] for t in cur if ut[t].get('wiki_added')), default='')
        out[sym] = {'tickers': ts, 'cik': cik, 'added': added, 'current': bool(cur)}
    return out, left, len(tick)


def nyse_sample(nasdaq_served):
    """The 30 longest-standing current members that Nasdaq does not serve (PLAN.md section 2)."""
    rows = [r for r in csv.DictReader(open(PEAD + 'universe_tickers.csv'))
            if r['is_current'] == '1' and r['ticker'] not in nasdaq_served and r['wiki_added']]
    rows.sort(key=lambda r: (r['wiki_added'], r['ticker']))
    return [r['ticker'] for r in rows[:30]]
