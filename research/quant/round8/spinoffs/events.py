"""Build the spin-off event list from the EDGAR downloads, before any price (PLAN.md section 3, rules 1-6, 8 and 10),
and compute the time split (section 8).

Writes candidates.csv (every candidate filer, the rule that dropped it if any, its listing proxy and end state) and
split.json. Uses only filing metadata; no price is read."""
import csv
import datetime as dt
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402

F10 = {'10-12B', '10-12B/A', '10-12G', '10-12G/A'}
PERIODIC = {'10-K', '10-K405', '10-KSB', '10-KSB40', '10-KT', '10-Q', '10-QSB', '10-QT', '20-F', '40-F'}
AFTER = {'10-K', '10-K405', '10-KSB', '10-KT', '10-Q', '10-QSB', '10-QT'}
MERGER = {'DEFM14A', 'DEFM14C', 'PREM14A', 'PREM14C', 'SC 14D9', 'SC TO-T', 'SC 13E3'}
US_EX = {'NYSE', 'Nasdaq', 'NYSE MKT', 'NYSE American', 'AMEX', 'NYSE Arca', 'CBOE', 'BATS', 'Cboe BZX'}
START = '2004-07-01'


def base(form):
    return form[:-2] if form.endswith('/A') else form


def plus(d, n):
    return (dt.date.fromisoformat(d) + dt.timedelta(days=n)).isoformat()


def classify(rec, info_ok=True):
    """Apply rules 2-6 and 10 to one filer (and Amendment 1's information-statement rule through `info_ok`).
    Returns a dict of fields (drop = '' when kept)."""
    rows = rec['filings']
    name = rec.get('name') or ''
    out = {'cik': rec['cik'], 'name': name, 'tickers': ' '.join(rec.get('tickers') or []),
           'exchanges': ' '.join(e or '' for e in (rec.get('exchanges') or [])), 'sic': rec.get('sic') or '',
           'entity': rec.get('entityType') or '', 'inc': rec.get('stateOfIncorporation') or '',
           'older_failed': len(rec.get('older_failed') or [])}
    f10 = [r for r in rows if r[1] in F10]
    if not f10:
        out['drop'] = 'no Form 10 in filing list'
        return out
    first = f10[0][0]
    out['first_f10'] = first
    out['f10_type'] = '12B' if any(r[1].startswith('10-12B') for r in f10) else '12G'
    win = [r for r in f10 if r[0] <= plus(first, 400)]
    last = win[-1][0]
    out['last_f10'] = last
    prior = [r for r in rows if r[0] < first and base(r[1]) in PERIODIC]
    after = [r for r in rows if r[0] > first and base(r[1]) in AFTER]
    rw = [r for r in rows if r[0] >= first and r[1] == 'RW']
    certs = [r for r in rows if first <= r[0] <= plus(first, 400) and r[1].startswith('CERT')]
    eights = [r for r in rows if r[0] > last and base(r[1]) == '8-K']
    out['cert_date'] = certs[0][0] if certs else ''
    out['cert_form'] = certs[0][1] if certs else ''
    out['first_8k_after'] = eights[0][0] if eights else ''
    out['proxy'] = out['cert_date'] or out['first_8k_after'] or plus(last, 30)
    out['n_periodic_after'] = len(after)
    sic = str(rec.get('sic') or '')
    low = name.lower()
    ex = set(e for e in (rec.get('exchanges') or []) if e)
    if first < START:
        out['drop'] = '2 first Form 10 before Jul 2004'
    elif prior:
        out['drop'] = '2 already a reporting company'
    elif not info_ok:
        out['drop'] = '1b no information statement in a spin-off Form 10 filing'
    elif not after and rw:
        out['drop'] = '3 withdrawn'
    elif not after:
        out['drop'] = '3 never completed (no 10-Q/10-K after)'
    elif sic in ('6770', '6722', '6726') or 'tracking' in low or 'acquisition corp' in low or 'capital trust' in low \
            or (rec.get('entityType') or 'operating') != 'operating':
        out['drop'] = '4 fund, shell or tracking stock'
    elif not certs and not (ex & US_EX):
        out['drop'] = '5 not shown listed on a US exchange'
    else:
        out['drop'] = ''
    # rule 10: end state (from filings after the listing proxy)
    post = [r for r in rows if r[0] >= out['proxy']]
    ends = [r for r in post if base(r[1]) in ('25-NSE', '25') or r[1].startswith('15-') or r[1].startswith('15F')]
    bk = [r for r in post if base(r[1]) == '8-K' and '1.03' in (r[2] or '')]
    end_date = ends[0][0] if ends else ''
    mg = [r for r in post if r[1] in MERGER and (not end_date or r[0] <= end_date)]
    still = any(r[0] >= '2026-01-01' and base(r[1]) in AFTER for r in rows)
    if bk and (not end_date or bk[0][0] <= end_date):
        state = 'bankrupt'
    elif end_date and mg:
        state = 'acquired'
    elif end_date and not still:
        state = 'other delisting'
    elif still:
        state = 'still filing'
    else:
        state = 'stopped filing'
    out['end_state'] = state
    out['end_date'] = bk[0][0] if state == 'bankrupt' else end_date
    return out


def main():
    hits = common.jl_read(common.raw('fts', 'hits.jsonl'))
    ciks = sorted({c for r in hits for c in r['ciks']})
    # Amendment 1: a Form 10 filing (same accession) must also contain "information statement"
    info_adsh = {r['adsh'] for r in common.jl_read(common.raw('fts_info', 'hits.jsonl'))}
    info_ok = {c for r in hits if r['adsh'] in info_adsh for c in r['ciks']}
    rows = []
    for c in ciks:
        p = common.raw('subs', f'{c}.json')
        if not os.path.exists(p):
            rows.append({'cik': c, 'drop': 'no EDGAR record downloaded'})
            continue
        rows.append(classify(json.load(open(p)), c in info_ok))
    cols = ['cik', 'name', 'tickers', 'exchanges', 'sic', 'entity', 'inc', 'f10_type', 'first_f10', 'last_f10',
            'cert_date', 'cert_form', 'first_8k_after', 'proxy', 'n_periodic_after', 'end_state', 'end_date', 'drop',
            'older_failed']
    with open(common.HERE + 'candidates.csv', 'w', newline='') as f:
        w = csv.DictWriter(f, cols, extrasaction='ignore')
        w.writeheader()
        for r in sorted(rows, key=lambda r: (r.get('proxy') or '9', r['cik'])):
            w.writerow(r)
    kept = [r for r in rows if r.get('drop') == '' and r['proxy'] >= '2005-01-01' and r['proxy'] <= '2026-11-30']
    kept.sort(key=lambda r: r['proxy'])
    n = len(kept)
    at = kept[int(round(2 * n / 3)) - 1]['proxy']
    y = int(at[:4])
    cands = [f'{y}-01-01', f'{y + 1}-01-01']
    dist = [abs((dt.date.fromisoformat(c) - dt.date.fromisoformat(at)).days) for c in cands]
    split = cands[dist.index(min(dist))]
    nfit = sum(r['proxy'] < split for r in kept)
    res = {'events_2005_on': n, 'two_thirds_point_proxy': at, 'split_date': split, 'fit_events': nfit,
           'scored_events': n - nfit}
    from collections import Counter
    res['drops'] = dict(Counter(r.get('drop') or 'kept' for r in rows))
    res['kept_by_year'] = dict(sorted(Counter(r['proxy'][:4] for r in kept).items()))
    json.dump(res, open(common.HERE + 'split.json', 'w'), indent=1)
    print(json.dumps(res, indent=1))


if __name__ == '__main__':
    main()
