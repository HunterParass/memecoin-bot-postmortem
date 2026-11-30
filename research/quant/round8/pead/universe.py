"""Step 1: point-in-time S&P 500 membership from the public lists (no prices, no returns).

Reads (scratch): fja/hist.csv (daily member tickers, 1996 - 2026-08-18), wiki/sp500_raw.wiki (current members:
ticker, name, date added, CIK), wiki/hist_raw.wiki (Wikipedia's changes table, used after the fja list ends and
for the removed companies' names).
Writes (repo): members.csv.gz (date, ticker: one row per change date with the full member list) and
universe_tickers.csv (one row per ticker that was a member at some point since 2004).
"""
import csv
import datetime as dt
import gzip
import re
import sys

SCRATCH = '/tmp/claude-0/-home-user-ClaudeBot/f62d2d9a-0cec-5214-adbc-86d9abf319f5/scratchpad/r8pead/'
S = sys.argv[1] if len(sys.argv) > 1 else SCRATCH
OUT = __file__.rsplit('/', 1)[0] + '/'
START = '2004-01-01'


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
    body = text[i:j]
    rows = []
    for chunk in body.split('\n|-')[1:]:
        cells = []
        for line in chunk.split('\n'):
            if line.startswith('!') or not line.startswith('|'):
                continue
            line = line.lstrip('|')
            cells += [c for c in line.split('||')]
        rows.append([clean(c) for c in cells])
    return [r for r in rows if r]


def parse_date(s):
    s = s.strip()
    for fmt in ('%B %d, %Y', '%Y-%m-%d', '%d %B %Y'):
        try:
            return dt.datetime.strptime(s, fmt).date().isoformat()
        except ValueError:
            pass
    return None


def main():
    cur_rows = table_rows(open(S + 'wiki/sp500_raw.wiki').read(), 'id="constituents"')
    current = {}
    for r in cur_rows:
        if len(r) < 7:
            continue
        tick = r[0].replace(' ', '')
        current[tick] = {'name': r[1], 'gics': r[2], 'added': parse_date(r[5]) or '', 'cik': r[6].strip().zfill(10)}
    ch_rows = table_rows(open(S + 'wiki/hist_raw.wiki').read(), 'id="changes"')
    changes = []
    for r in ch_rows:
        if len(r) < 5:
            continue
        d = parse_date(r[0])
        if d is None:
            continue
        changes.append((d, r[1].strip(), r[2].strip(), r[3].strip(), r[4].strip()))
    removed_name = {}
    for d, at, an, rt, rn in sorted(changes):
        if rt and d >= START:
            removed_name.setdefault(rt, []).append((d, rn))

    fja = list(csv.reader(open(S + 'fja/hist.csv')))[1:]
    snaps = [(d, set(t.split(','))) for d, t in fja]
    last_d, last_set = snaps[-1]
    # Extend with Wikipedia changes after the fja list's last date.
    ext = sorted(c for c in changes if c[0] > last_d)
    members = set(last_set)
    for d, at, an, rt, rn in ext:
        if rt:
            members.discard(rt)
        if at:
            members.add(at)
        snaps.append((d, set(members)))
    final = snaps[-1][1]
    print('fja last', last_d, 'changes after', len(ext), 'final count', len(final))
    print('final vs wiki current: only final', sorted(final - set(current)), 'only wiki', sorted(set(current) - final))

    with gzip.open(OUT + 'members.csv.gz', 'wt') as f:
        w = csv.writer(f)
        w.writerow(['date', 'tickers'])
        for d, s in snaps:
            w.writerow([d, ','.join(sorted(s))])

    # Per ticker: first and last member date since START, member change-dates count.
    dates = [d for d, _ in snaps]
    first, last = {}, {}
    for k, (d, s) in enumerate(snaps):
        nxt = dates[k + 1] if k + 1 < len(dates) else '2026-11-30'
        if nxt <= START:
            continue
        for t in s:
            first.setdefault(t, max(d, START))
            last[t] = nxt
    for t, c in current.items():
        if t not in first:
            first[t] = max(c['added'] or START, START)
            last[t] = '2026-11-30'
    with open(OUT + 'universe_tickers.csv', 'w', newline='') as f:
        w = csv.writer(f)
        w.writerow(['ticker', 'first_member', 'last_member', 'is_current', 'wiki_cik', 'wiki_added', 'wiki_name',
                    'removed_names'])
        for t in sorted(first):
            c = current.get(t, {})
            rn = ';'.join(f'{d}:{n}' for d, n in removed_name.get(t, []))
            w.writerow([t, first[t], last[t], int(t in current), c.get('cik', ''), c.get('added', ''),
                        c.get('name', ''), rn])
    print('tickers since', START, len(first), 'current', sum(t in current for t in first))


if __name__ == '__main__':
    main()
