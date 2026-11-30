"""Step 3: the concentration rule (PLAN section 1) -> frozen.json's listed_managers. Reads holdings only, no prices."""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402


def main():
    out, table = [], []
    for m in common.candidates():
        fl = common.originals(m['cik'])
        f = ([f for f in fl if f['reportDate'] == '2015-09-30'] or fl[:1])[0]
        pos = common.positions(f['accessionNumber'])
        top10 = sum(p['weight'] for p in pos[:10])
        ok = top10 >= 0.5
        table.append({'filer': m['filer'], 'cik': int(m['cik']), 'period': f['reportDate'],
                      'accession': f['accessionNumber'], 'positions': len(pos), 'top10_share': round(top10, 4),
                      'listed': ok})
        if ok:
            out.append({'filer': m['filer'], 'cik': int(m['cik']), 'named': m['named_in_wikipedia']})
    for t in table:
        print(f"{t['filer'][:42]:42} {t['period']} positions {t['positions']:5d} top10 {t['top10_share']:.1%} "
              f"{'LISTED' if t['listed'] else '-'}")
    fz = {'written_utc': None, 'rule': 'top 10 positions >= 50% of 13F value, 13F-HR for 2015-09-30 (or the first)',
          'concentration_test': table, 'listed_managers': out}
    json.dump(fz, open(common.HERE + 'frozen.json', 'w'), indent=1)
    print(len(out), 'listed')


if __name__ == '__main__':
    main()
