"""Context, no verdict (PLAN.md section 8, item 2): short-term reversal before and after its papers (Lehmann 1990,
Jegadeesh 1990) in Ken French's long US history: the reversal factor (low minus high prior-month return, all
stocks) and the long-only side a small investor could hold among big stocks (the biggest fifth's worst prior-month
fifth, value-weighted) minus the market. Monthly data, before costs. Writes context.json."""
import io
import json
import math
import os
import sys
import zipfile

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402

D = common.S + 'french/'


def first_block(name):
    """The first monthly table of a French CSV zip: {yyyymm: [values]}, plus its column names."""
    z = zipfile.ZipFile(D + name)
    txt = z.read(z.namelist()[0]).decode('latin-1')
    rows, cols, started = {}, None, False
    for line in io.StringIO(txt):
        parts = [p.strip() for p in line.strip().split(',')]
        if not started:
            if len(parts) > 1 and parts[0] == '' and any(parts[1:]):
                cols = parts[1:]
                started = True
            continue
        if len(parts[0]) == 6 and parts[0].isdigit():
            rows[int(parts[0])] = [float(x) for x in parts[1:]]
        elif rows:
            break
    return rows, cols


def stats(x):
    x = np.asarray(x) / 100
    return {'pct_a_year': round(float(x.mean() * 12 * 100), 2),
            't': round(float(x.mean() / (x.std(ddof=1) / math.sqrt(len(x)))), 2), 'months': len(x),
            'from': None, 'to': None}


def main():
    rev, _ = first_block('F-F_ST_Reversal_Factor_CSV.zip')
    p25, cols = first_block('25_Portfolios_ME_Prior_1_0_CSV.zip')
    ff, fcols = first_block('F-F_Research_Data_Factors_CSV.zip')
    big_lo = cols.index('BIG LoPRIOR') if 'BIG LoPRIOR' in cols else None
    mi, ri = fcols.index('Mkt-RF'), fcols.index('RF')
    out = {'columns_25': cols, 'big_loser_column': cols[big_lo] if big_lo is not None else None, 'eras': {}}
    common_m = sorted(set(rev) & set(p25) & set(ff))
    for name, a, b in [('before_1990', 0, 198912), ('after_1990', 199001, 999999),
                       ('since_2005', 200501, 999999), ('since_2017', 201701, 999999)]:
        ms = [m for m in common_m if a <= m <= b]
        e = {'reversal_factor': stats([rev[m][0] for m in ms])}
        if big_lo is not None:
            e['big_losers_minus_market'] = stats([p25[m][big_lo] - (ff[m][mi] + ff[m][ri]) for m in ms])
        for k in e:
            e[k]['from'], e[k]['to'] = ms[0], ms[-1]
        out['eras'][name] = e
    json.dump(out, open(common.HERE + 'context.json', 'w'), indent=1)
    print(json.dumps(out['eras'], indent=1), out['big_loser_column'])


if __name__ == '__main__':
    main()
