"""Run the five variants on the fitting years or, once frozen, the scored years (PLAN.md section 8).

  nice -n 10 python -I run.py fit [V3 ...]    # stocks 2000-2014, crypto 2020-2022 (later data not loaded)
  nice -n 10 python -I run.py score [V3 ...]  # stocks 2015 - Nov 2026, crypto 2023 - Oct 2026 (once, frozen)
Naming variants runs only those and merges them into the phase's files.

Writes results_<phase>.json (monthly series, statistics) and trades_<phase>.csv.gz, pairs_<phase>.csv.gz (repo).
"""
import csv
import gzip
import json
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import engine  # noqa: E402
import study  # noqa: E402
from common import HERE, raw_dir  # noqa: E402

VARIANTS = [
    {'name': 'V1', 'market': 'stocks', 'method': 'distance', 'top': 20},
    {'name': 'V2', 'market': 'stocks', 'method': 'distance', 'top': 20, 'industry': True},
    {'name': 'V3', 'market': 'crypto', 'method': 'distance', 'top': 10},
    {'name': 'V4', 'market': 'stocks', 'method': 'coint', 'top': 20},
    {'name': 'V5', 'market': 'stocks', 'method': 'distance', 'top': 20, 'long_only': True},
]
PHASES = {
    'fit': {'stocks': ('2000-01', '2014-12', '2014-12-31'), 'crypto': ('2020-01', '2022-12', '2022-12-31')},
    'score': {'stocks': ('2015-01', '2026-11', None), 'crypto': ('2023-01', '2026-10', None)},
}
K = 5
ALPHA = 0.05 / K


def months_between(all_months, a, b):
    return [m for m in all_months if a <= m <= b]


def formations_for(mk, a, b):
    """Trading-start months whose 6-month window touches [a, b]."""
    out = []
    for k, m in enumerate(mk.months):
        if k < 12:
            continue
        win = mk.months[k:k + 6]
        if win and win[-1] >= a and m <= b:
            out.append(m)
    return out


def read_rows(path, drop):
    """Rows already written for other variants (a run of some variants merges into the phase's files)."""
    if not os.path.exists(path):
        return []
    return [r for r in csv.DictReader(gzip.open(path, 'rt')) if r['variant'] not in drop]


def main(phase, only=None):
    t_start = time.time()
    todo = [v for v in VARIANTS if not only or v['name'] in only]
    names = {v['name'] for v in todo}
    panels = {m: np.load(raw_dir('panel') + f'{m}.npz') for m in {v['market'] for v in todo}}
    res_path = HERE + f'results_{phase}.json'
    out = json.load(open(res_path)) if os.path.exists(res_path) else {'phase': phase, 'variants': {}}
    trade_rows = read_rows(HERE + f'trades_{phase}.csv.gz', names)
    pair_rows = read_rows(HERE + f'pairs_{phase}.csv.gz', names)
    for v in todo:
        a, b, end = PHASES[phase][v['market']]
        mk = study.Stocks(panels['stocks'], end) if v['market'] == 'stocks' else study.Crypto(panels['crypto'], end)
        months = months_between(mk.months, a, b)
        forms = formations_for(mk, a, b)
        res = study.run_variant(mk, v, forms)
        strat = study.strategy_months(res['port'], months)
        ms = [m for m in months if m in strat]
        x = np.array([strat[m] for m in ms])
        p_time, _ = engine.block_bootstrap_p(x)
        null = study.null_months(res['null'], ms, study.DRAWS)
        null_means = np.nanmean(null, axis=1)
        p_null = float((1 + (null_means >= x.mean()).sum()) / (1 + len(null_means)))
        r = {'months': ms, 'monthly': x.tolist(),
             'employed': [study.strategy_months(res['emp'], ms).get(m) for m in ms],
             'nowait': [study.strategy_months(res['nowait'], ms).get(m) for m in ms],
             'gross': [study.strategy_months(res['gross'], ms).get(m) for m in ms],
             'stress': [study.strategy_months(res['stress'], ms).get(m) for m in ms],
             'plain': [study.strategy_months(res['plain'], ms).get(m) for m in ms] if 'plain' in res else None,
             'null_month_mean': np.nanmean(null, axis=0).tolist(),
             'null_means_quantiles': np.nanquantile(null_means, [0.01, 0.05, 0.5, 0.95, 0.99]).tolist(),
             'mean': float(x.mean()), 'p_time': p_time, 'p_null': p_null,
             'passes': bool(x.mean() > 0 and p_time < ALPHA and p_null < ALPHA),
             'n_eligible': res['n_eligible'], 'never_opened': res.get('never_opened', {}),
             'n_coint_tested': res['n_coint_tested']}
        out['variants'][v['name']] = r
        for tr in res['trades']:
            trade_rows.append({'variant': v['name'], **tr})
        for m, ps in res['pairs'].items():
            for pa, pb in ps:
                pair_rows.append({'variant': v['name'], 'formed': m, 'a': pa, 'b': pb})
        print(v['name'], phase, f"months {len(ms)} mean {x.mean() * 100:.3f}%/mo p_time {p_time:.4f} "
              f"p_null {p_null:.4f} pass {r['passes']} ({time.time() - t_start:.0f}s)", flush=True)
    out['variants'] = {k: out['variants'][k] for k in sorted(out['variants'])}
    json.dump(out, open(res_path, 'w'))
    for name, rows in (('trades', trade_rows), ('pairs', pair_rows)):
        with gzip.open(HERE + f'{name}_{phase}.csv.gz', 'wt', newline='') as f:
            w = csv.DictWriter(f, fieldnames=list(dict.fromkeys(k for r in rows for k in r)))
            w.writeheader()
            for row in rows:
                w.writerow({k: (round(v, 6) if isinstance(v, float) else v) for k, v in row.items()})


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2:])
