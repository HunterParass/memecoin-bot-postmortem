"""Crypto data checks (no strategy returns): the universe per formation (names and counts only), coins that
should have been eligible but whose perpetual files were not downloaded, memecoin leaks, and big daily moves.
Writes crypto_checks.json (repo)."""
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import study  # noqa: E402
from common import HERE, raw_dir  # noqa: E402
from crypto_rules import exclusion  # noqa: E402
from fetch_crypto import usable  # noqa: E402

p = np.load(raw_dir('panel') + 'crypto.npz')
mk = study.Crypto(p)
res = usable(json.load(open(raw_dir('binance_listing') + 'candidates.json')))
need = json.load(open(raw_dir('binance_listing') + 'perp_needed.json'))
names = [str(s) for s in p['syms']]
perp_syms = [str(s) for s in p['perp_syms']]
out = {'universe': {}, 'missed_perp_files': {}, 'size': {}}
for k, m in enumerate(mk.months):
    w = mk.windows(m)
    if w is None:
        continue
    f, t = w
    el = mk.eligible(f)
    out['universe'][m] = [names[j] for j in el]
    out['size'][m] = len(el)
    # coins ranked above the 30th that have spot data, a perp whose first archive month is before the formation's
    # last month (so it surely traded that day), but no downloaded perp data for that day
    win = mk.spot_raw[f[0]:f[-1] + 1]
    ok = (np.isnan(win).sum(0) <= 3) & ~np.isnan(win[0]) & ~np.isnan(win[-1])
    vol = np.nanmean(mk.qvol[max(f[0], f[-1] - 89):f[-1] + 1], axis=0)
    fm = mk.months[k - 1]
    for j in np.where(ok)[0]:
        sym = names[j].split('@')[0]
        months = res[sym]['perp_months'].get(perp_syms[j], [])
        if fm in months and np.isnan(mk.perp[f[-1], j]) and len(el) and vol[j] > np.nanmin(
                vol[el]):
            out['missed_perp_files'].setdefault(m, []).append(names[j])
bases = {r['base'] for r in res.values()}
leak = sorted({n for u in out['universe'].values() for n in u if exclusion(n.split('@')[0][:-4], bases)})
out['excluded_coin_in_universe'] = leak
r = mk.spot[1:] / mk.spot[:-1] - 1
big = np.argwhere(np.abs(np.nan_to_num(r)) > 0.6)
out['spot_moves_over_60pct'] = [[names[j], str(mk.days[i + 1].date()), round(float(r[i, j]), 3)] for i, j in big]
out['all_coins_ever_in_universe'] = sorted({n for u in out['universe'].values() for n in u})
json.dump(out, open(HERE + 'crypto_checks.json', 'w'), indent=0)
print('sizes', min(out['size'].values()), max(out['size'].values()), 'first', list(out['size'].items())[:3])
print('missed perp files', out['missed_perp_files'])
print('excluded coin leaks', leak)
print('coins ever', len(out['all_coins_ever_in_universe']), 'big moves', len(out['spot_moves_over_60pct']))
