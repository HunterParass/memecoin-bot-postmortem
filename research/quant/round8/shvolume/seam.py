"""The seam check (PLAN.md section 2): on 24 days after Aug 2018, does the sum of the facility files equal the
consolidated file for S&P 500 members? Volumes only (no price, no return). Writes seam.json."""
import csv
import gzip
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402
import finra  # noqa: E402


def members_on(day, snaps):
    k = max(i for i, (d, _) in enumerate(snaps) if d <= day)
    return snaps[k][1]


def main():
    snaps = [(pd.Timestamp(d), set(t.split(','))) for d, t in
             csv.reader(gzip.open(common.PEAD + 'members.csv.gz', 'rt')) if d != 'date']
    days = sorted(pd.Timestamp(f[9:17]) for f in os.listdir(common.S + 'finra_cnms') if f.startswith('CNMS'))
    rows, dsv, dtv = [], [], []
    for day in days:
        c = finra.consolidated(day)
        f = finra.facility_sum(day)
        if c is None or f is None:
            continue
        mem = members_on(day, snaps)
        both = [t for t in mem if t in c and t in f]
        a = np.array([[c[t][0], c[t][1], f[t][0], f[t][1]] for t in both])
        rs = np.abs(a[:, 2] / a[:, 0] - 1)
        rt = np.abs(a[:, 3] / a[:, 1] - 1)
        dsv.append(rs)
        dtv.append(rt)
        rows.append([str(day.date()), len(mem), len(both), sum(t in c for t in mem), sum(t in f for t in mem),
                     round(float(np.median(rs)), 5), round(float(np.quantile(rs, 0.95)), 5),
                     round(float(np.median(rt)), 5), round(float(np.quantile(rt, 0.95)), 5)])
        print(rows[-1], flush=True)
    rs, rt = np.concatenate(dsv), np.concatenate(dtv)
    ok = bool(np.median(rs) < 0.01 and np.median(rt) < 0.01 and (rs <= 0.02).mean() >= 0.95
              and (rt <= 0.02).mean() >= 0.95)
    out = {'cols': ['day', 'members', 'in both', 'in consolidated', 'in facility sum', 'short: median abs diff',
                    'short: 95th pct', 'total: median abs diff', 'total: 95th pct'], 'rows': rows,
           'overall': {'median_short': float(np.median(rs)), 'median_total': float(np.median(rt)),
                       'share_short_within_2pct': float((rs <= 0.02).mean()),
                       'share_total_within_2pct': float((rt <= 0.02).mean())},
           'passes': ok}
    json.dump(out, open(common.HERE + 'seam.json', 'w'), indent=1)
    print('passes:', ok, out['overall'])


if __name__ == '__main__':
    main()
