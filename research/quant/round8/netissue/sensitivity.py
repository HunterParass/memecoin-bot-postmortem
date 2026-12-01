"""After scoring, context only (no verdict): the frozen rules with one data error corrected.

Amcor's cover count fell from 2.31 to 0.46 billion shares between Nov 2025 and Feb 2026 (a 1-for-5 reverse split, absent
from the forward-split list), so Method A read it as a -1.14 log change and put Amcor among the biggest shrinkers at
the June 2026 formation, instead of among the biggest issuers (the Berry Global merger: about +60% shares).
This reruns the four frozen rules (price only) with Amcor's values from Feb 2026 on adjusted by log(5).
Writes sensitivity.json. The scored results in results.json are not changed."""
import json
import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402
import core  # noqa: E402
import issuance  # noqa: E402
import score  # noqa: E402


def main():
    splits = issuance.split_list()
    P = core.prepare(core.load_panel(), splits)
    j = list(P['ticks']).index('AMCR')
    rows = [i for i in P['me'] if P['dates'][i] >= np.datetime64('2026-02-27')]
    for w in ('i12', 'i36'):
        for i in rows:
            if P[w][i, j] < -0.9:
                P[w][i, j] += math.log(5)
    fz = json.load(open(common.HERE + 'frozen.json'))
    d0 = core.start_row(P)
    out = {'note': __doc__.splitlines()[0], 'amcr_june_2026': {w: float(P[w][rows[4], j]) for w in ('i12', 'i36')},
           'rules': {}}
    for v, cfg in fz['frozen'].items():
        r = score.evaluate(P, v, cfg, d0, False)
        keep = {k: r[k] for k in ('vs_ew', 'vs_spy', 'spread', 'null_position', 'rule') if k in r}
        out['rules'][v] = keep
        print(v, json.dumps({k: (x if not isinstance(x, dict) else {a: round(b, 4) for a, b in x.items()
                                                                       if isinstance(b, float)})
                             for k, x in keep.items()}), flush=True)
    json.dump(out, open(common.HERE + 'sensitivity.json', 'w'), indent=1)


if __name__ == '__main__':
    main()
