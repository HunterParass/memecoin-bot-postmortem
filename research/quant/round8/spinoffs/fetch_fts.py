"""EDGAR full-text search: every Form 10-12B / 10-12G document (amendments included) filed Jul 2004 - Nov 2026 that
contains "spin-off", "spinoff", "spin off" or "spun off" (PLAN.md section 3, rule 1). One query per quarter, 100 hits a
page, about one request a second. Writes <scratch>/fts/hits.jsonl (one compact line per document hit).

With the argument "infostatement" it runs Amendment 1's second query instead (documents of the same forms containing
"information statement") and writes <scratch>/fts_info/hits.jsonl."""
import datetime as dt
import json
import os
import sys
import urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402

Q = '"spin-off" OR "spinoff" OR "spin off" OR "spun off"'
KEEP = ('ciks', 'display_names', 'file_date', 'form', 'file_type', 'root_forms', 'sics', 'inc_states', 'biz_states',
        'file_num', 'file_description', 'adsh')


def quarters():
    d = dt.date(2004, 7, 1)
    while d <= dt.date(2026, 11, 30):
        m = d.month + 3
        e = dt.date(d.year + (m - 1) // 12, (m - 1) % 12 + 1, 1) - dt.timedelta(days=1)
        yield d, min(e, dt.date(2026, 11, 30))
        d = e + dt.timedelta(days=1)


def main():
    q, folder = Q, 'fts'
    if len(sys.argv) > 1 and sys.argv[1] == 'infostatement':
        q, folder = '"information statement"', 'fts_info'
    out = common.raw(folder, 'hits.jsonl')
    done = {r['q'] for r in common.jl_read(common.raw(folder, 'done.jsonl'))}
    for a, b in quarters():
        key = f'{a}_{b}'
        if key in done:
            continue
        rows, frm, total = [], 0, None
        while True:
            url = ('https://efts.sec.gov/LATEST/search-index?q=' + urllib.parse.quote(q) +
                   f'&forms=10-12B,10-12G&dateRange=custom&startdt={a}&enddt={b}&from={frm}')
            code, body = common.get(url, gap=1.1, host='sec')
            if code != 200:
                print('FAIL', key, frm, code, flush=True)
                return 1
            d = json.loads(body)
            hits = d['hits']['hits']
            total = d['hits']['total']['value']
            for h in hits:
                s = h['_source']
                r = {k: s.get(k) for k in KEEP}
                r['id'] = h['_id']
                rows.append(r)
            frm += len(hits)
            if not hits or frm >= total or frm >= 9900:
                break
        with open(out, 'a') as f:
            for r in rows:
                f.write(json.dumps(r) + '\n')
        with open(common.raw(folder, 'done.jsonl'), 'a') as f:
            f.write(json.dumps({'q': key, 'total': total, 'got': len(rows)}) + '\n')
        print(key, total, len(rows), flush=True)
    return 0


if __name__ == '__main__':
    sys.exit(main())
