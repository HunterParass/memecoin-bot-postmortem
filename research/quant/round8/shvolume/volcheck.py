"""Volume check (Amendment 2): is the FINRA row used for a company the same security as its Nasdaq price? Volumes
only, no price or return. For each company and calendar quarter with at least 40 days of both volumes: the correlation
of daily log FINRA total volume with daily log Nasdaq volume, and the standard deviation of their log ratio.
Prints the distribution and the worst company-quarters; prepare.py applies the rule."""
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402


def quarter_stats(dates, tv, nvol, member):
    """[(column, quarter label, days, corr, sd, median ratio, member days)] for each company-quarter."""
    q = pd.PeriodIndex(dates, freq='Q')
    out = []
    for lab in q.unique():
        rows = np.where(q == lab)[0]
        for j in range(tv.shape[1]):
            a, b = tv[rows, j].astype(float), nvol[rows, j].astype(float)
            ok = (a > 0) & (b > 0) & np.isfinite(a) & np.isfinite(b)
            if ok.sum() < 40:
                continue
            la, lb = np.log(a[ok]), np.log(b[ok])
            # Spearman correlation of day-to-day changes: one split day (Nasdaq's volumes are split-adjusted,
            # FINRA's are not) cannot move it much
            da, db = pd.Series(np.diff(la)).rank(), pd.Series(np.diff(lb)).rank()
            c = float(np.corrcoef(da, db)[0, 1])
            out.append((j, str(lab), int(ok.sum()), c, float(np.std(la - lb)),
                        float(np.median(np.exp(la - lb))), int(member[rows, j].sum())))
    return out


def main():
    z = np.load(common.S + 'panel/panel.npz')
    dates = pd.DatetimeIndex(z['dates'])
    st = quarter_stats(dates, z['tv'], z['nvol'], z['member'])
    a = np.array([(s[3], s[4], s[5]) for s in st])
    print('company-quarters', len(st))
    for name, col in (('corr of changes', 0), ('sd', 1), ('median ratio', 2)):
        print(name, 'quantiles 0.5/1/2/5/50%:', np.round(np.nanquantile(a[:, col], [.005, .01, .02, .05, .5]), 3))
    print('histogram of corr of changes:', np.histogram(a[:, 0], bins=np.arange(-0.4, 1.01, 0.1))[0])
    lo, hi = (float(x) for x in (sys.argv[1:3] if len(sys.argv) > 2 else (-1, 0.3)))
    bad = sorted((s for s in st if lo <= s[3] < hi), key=lambda s: s[3])
    for s in bad:
        print(z['ticks'][s[0]], s[1:])


if __name__ == '__main__':
    main()
