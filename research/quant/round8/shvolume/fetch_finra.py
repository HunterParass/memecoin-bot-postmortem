"""Download FINRA's Reg SHO daily short-sale volume files (PLAN.md section 2), one file at a time, >= 1.1 s apart.

Usage: python -I fetch_finra.py <part> [<part> ...]
  seam      the 24 check days (first trading day of each quarter, Q4 2018 - Q3 2024): CNMS, FNSQ, FNYX, FNQC, FNRA;
            plus FNRA (the ADF) on the first trading day of each month, Aug 2009 - Jul 2018
  cnms      the consolidated file for every trading day, Aug 1, 2018 - Nov 30, 2026
  fac       FNSQ + FNYX for every trading day, Aug 3, 2009 - Jul 31, 2018
  fnra      FNRA for every trading day before Aug 2018 (only if a monthly ADF sample had rows)
  fac_late  FNSQ, FNYX, FNQC, FNRA for every day from Aug 2018 (only if the seam check fails)
Trading days come from SPY's Nasdaq dates (dates only). Files are kept gzipped; a missing file (403) is logged."""
import csv
import gzip
import json
import os
import sys

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402

S = common.S
BASE = 'https://cdn.finra.org/equity/regsho/daily/'
SEAM = pd.Timestamp('2018-08-01')


def calendar():
    rows = json.load(gzip.open(S + 'nasdaq_chart/SPY.json.gz'))['data']['chart']
    d = pd.DatetimeIndex(sorted({pd.Timestamp(r['z']['dateTime']) for r in rows}))
    return d[(d >= '2009-08-03') & (d <= '2026-11-30')]


def firsts(cal, freq):
    s = pd.Series(cal, index=cal)
    g = s.groupby([cal.year, cal.month]).first() if freq == 'M' else \
        s.groupby([cal.year, (cal.month - 1) // 3]).first()
    return pd.DatetimeIndex(g.values)


def fetch(items, tag):
    log = S + f'finra_log_{tag}.csv'
    done = 0
    with open(log, 'a', newline='') as f:
        w = csv.writer(f)
        for n, (folder, prefix, day) in enumerate(items):
            os.makedirs(S + folder, exist_ok=True)
            name = f'{prefix}{day:%Y%m%d}.txt'
            code = common.get_gz(BASE + name, S + folder + name + '.gz', min_gap=1.1)
            if code != -1:
                w.writerow([name, code])
                f.flush()
            done += code in (200, -1)
            if n % 100 == 0:
                print(tag, n, 'of', len(items), name, code, flush=True)
    print(tag, 'done', done, 'of', len(items), flush=True)


def main():
    cal = calendar()
    for part in sys.argv[1:]:
        if part == 'seam':
            q = firsts(cal, 'Q')
            q = q[(q >= '2018-10-01') & (q <= '2024-09-30')]
            items = [('finra_cnms/', 'CNMSshvol', d) for d in q]
            items += [('finra_fac/', p, d) for d in q for p in ('FNSQshvol', 'FNYXshvol', 'FNQCshvol', 'FNRAshvol')]
            m = firsts(cal, 'M')
            items += [('finra_fac/', 'FNRAshvol', d) for d in m[m < SEAM]]
        elif part == 'cnms':
            items = [('finra_cnms/', 'CNMSshvol', d) for d in cal[cal >= SEAM]]
        elif part == 'fac':
            items = [('finra_fac/', p, d) for d in cal[cal < SEAM] for p in ('FNSQshvol', 'FNYXshvol')]
        elif part == 'fnra':
            items = [('finra_fac/', 'FNRAshvol', d) for d in cal[cal < SEAM]]
        elif part == 'fac_late':
            items = [('finra_fac/', p, d) for d in cal[cal >= SEAM]
                     for p in ('FNSQshvol', 'FNYXshvol', 'FNQCshvol', 'FNRAshvol')]
        else:
            raise SystemExit('unknown part ' + part)
        fetch(items, part)


if __name__ == '__main__':
    main()
