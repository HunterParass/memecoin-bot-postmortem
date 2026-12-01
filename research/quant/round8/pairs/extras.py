"""Context for the write-up (no new test): what the borrow fee (stocks) and funding (crypto) did on the scored
years, the most-traded pairs, and the worst crypto trades. Uses the frozen code with one input changed.

  python -I extras.py     # writes extras.json (repo)
"""
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import run  # noqa: E402
import study  # noqa: E402
from common import HERE, raw_dir  # noqa: E402


def mean_monthly(mk, v, a, b):
    months = run.months_between(mk.months, a, b)
    res = study.run_variant(mk, v, run.formations_for(mk, a, b), draws=0, context=False, record=False)
    s = study.strategy_months(res['port'], months)
    return float(np.mean(list(s.values())))


def main():
    out = {}
    st = np.load(raw_dir('panel') + 'stocks.npz')
    cr = np.load(raw_dir('panel') + 'crypto.npz')
    v1 = run.VARIANTS[0]
    out['V1_score_no_borrow_fee'] = mean_monthly(study.Stocks(st, borrow=0.0), v1, '2015-01', '2026-11')
    mk = study.Crypto(cr)
    mk.fund = np.zeros_like(mk.fund)
    out['V3_score_no_funding'] = mean_monthly(mk, run.VARIANTS[2], '2023-01', '2026-10')
    mk = study.Crypto(cr, end='2022-12-31')
    mk.fund = np.zeros_like(mk.fund)
    out['V3_fit_no_funding'] = mean_monthly(mk, run.VARIANTS[2], '2020-01', '2022-12')
    pairs = pd.read_csv(HERE + 'pairs_score.csv.gz')
    for v in ('V1', 'V3'):
        x = pairs[(pairs.variant == v) & (pairs.formed >= ('2015-01' if v == 'V1' else '2023-01'))]
        out[f'{v}_top_pairs_score'] = (x.a + '/' + x.b).value_counts().head(10).to_dict()
    t = pd.read_csv(HERE + 'trades_score.csv.gz')
    t3 = t[(t.variant == 'V3') & (t.open >= '2023-01-01')].sort_values('ret')
    out['V3_worst_trades_score'] = t3.head(8)[['a', 'b', 'long', 'open', 'close', 'ret']].to_dict('records')
    out['V3_wiped_slots_score'] = int((t3.ret <= -0.999).sum())
    t1 = t[(t.variant == 'V1') & (t.open >= '2015-01-01')]
    out['V1_score_converged_mean_ret'] = float(t1[t1.converged].ret.mean())
    out['V1_score_not_converged_mean_ret'] = float(t1[~t1.converged].ret.mean())
    json.dump(out, open(HERE + 'extras.json', 'w'), indent=1, default=str)
    print(json.dumps(out, indent=1, default=str))


if __name__ == '__main__':
    main()
