"""Smoke test: fit.py and score.py end to end on a made-up 2009-2026 panel (no real data). Output goes to a scratch
folder, never to the repo. Usage: python -I smoke.py"""
import json
import os
import sys

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402
import core  # noqa: E402
import selftest  # noqa: E402

OUT = common.S + 'smoke/'


def main():
    os.makedirs(OUT, exist_ok=True)
    common.HERE = OUT
    syn = selftest.synthetic(3, a=0.0002, T=4500, N=250)
    dates = pd.bdate_range('2009-06-01', periods=4500)

    def fake_load(end=None, path=None):
        k = len(dates) if end is None else int(dates.searchsorted(pd.Timestamp(end), side='right'))
        P = {'dates': dates[:k], 'ticks': syn['ticks'], 'ciks': syn['ciks']}
        for f in core.FIELDS:
            P[f] = syn[f][:k]
        return P

    core.load_panel = fake_load
    import fit
    import score
    fit.main()
    score.main()
    d = json.load(open(OUT + 'results.json'))
    print(d['span'], d['months'])
    for t, c in d['tests'].items():
        print(t, c['cfg'], round(c['gap_year'], 4), c['p_centred'], c['position'], c['passes'])


if __name__ == '__main__':
    main()
