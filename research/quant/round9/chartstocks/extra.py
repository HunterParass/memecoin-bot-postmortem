"""After scoring, context only (no verdict): year by year, the frozen tests against holding and against the median of
200 random-entry copies (same stock, direction, holding; random day of the same year). Writes extra.json.

Added after the scored run to see where the gap to the random entries came from (one year or every year)."""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)) + '/'
sys.path.insert(0, HERE)
import common  # noqa: E402
import core  # noqa: E402
import fit  # noqa: E402


def main():
    P, det = fit.load()
    frozen = json.load(open(HERE + 'frozen.json'))['frozen']
    s0, end = P.idx('2019-01-02'), P.T - 1
    yrs = P.years[s0 + 1:end + 1]
    out = {}
    for t in ['T1', 'T2', 'T4']:
        H = frozen[t]['H']
        tr = core.signals(P, det, t, H, s0, end)
        r = core.portfolio(P, tr, s0, end)
        bench = core.bench_for(P, t)[s0 + 1:end + 1]
        # the null's daily series, 200 paths (same construction as core.null_same_stock)
        rng = np.random.default_rng(common.SEED + 7)
        j, e = tr['j'], tr['e']
        keys = list(zip(j.tolist(), P.years[e].tolist()))

        def rows(k):
            jj, y = k
            d = np.where(P.enterable[:, jj] & (P.years == y))[0]
            return d[(d >= s0) & (d <= end) & (np.minimum(d + H, np.minimum(end, P.last[jj])) > d)]
        st, ln, flat = core._pools(keys, rows)
        ok = ln > 0
        paths = []
        for _ in range(200):
            en = flat[st[ok] + (rng.random(ok.sum()) * ln[ok]).astype(int)]
            jj = j[ok]
            xx = np.minimum(en + H, np.minimum(end, P.last[jj]))
            paths.append(core.portfolio(P, {'j': jj, 'e': en, 'x': xx, 's': tr['s'][ok]}, s0, end))
        paths = np.log1p(np.array(paths))
        rows_out = []
        for y in np.unique(yrs):
            m = yrs == y
            sl = float(np.log1p(r[m]).sum())
            nl = np.log1p(np.zeros(1)) + paths[:, m].sum(1)
            rows_out.append({'year': int(y), 'strategy': float(np.expm1(sl)),
                             'null_median': float(np.expm1(np.median(nl))),
                             'share_null_at_least_as_good': float((nl >= sl).mean()),
                             'benchmark': float(np.expm1(np.log1p(bench[m]).sum()))})
        out[t] = {'H': H, 'by_year': rows_out}
        print(t, [(d['year'], round(d['strategy'], 3), round(d['null_median'], 3),
                   round(d['share_null_at_least_as_good'], 2)) for d in rows_out], flush=True)
    json.dump(out, open(HERE + 'extra.json', 'w'), indent=1)


if __name__ == '__main__':
    main()
