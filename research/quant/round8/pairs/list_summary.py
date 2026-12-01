"""Names and counts only (no prices): what the crypto listing found, and the download size of the spot step."""
import json
import os
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import raw_dir  # noqa: E402
from fetch_crypto import FIRST_MONTH, LAST_MONTH, usable  # noqa: E402

res = json.load(open(raw_dir('binance_listing') + 'candidates.json'))
print('exclusions:', Counter(r['excluded'] for r in res.values()))
for why in ('memecoin', 'pump.fun'):
    print(why, ':', ' '.join(sorted(r['base'] for r in res.values() if r['excluded'] == why)))
print('no perp (kept otherwise):', sum(1 for r in res.values() if not r['excluded'] and not r['perps']))
u = usable(res)
api = [s for s, r in u.items() if r['in_api']]
zips = [s for s, r in u.items() if not r['in_api']]
zm = sum(sum(FIRST_MONTH <= m <= LAST_MONTH for m in u[s]['spot_months']) for s in zips)
print('usable', len(u), 'via API', len(api), 'via zips', len(zips), 'zip months', zm)
print('statuses:', Counter(r['status'] for r in u.values()))
print('multi-perp:', {s: r['perps'] for s, r in u.items() if len(r['perps']) > 1})
