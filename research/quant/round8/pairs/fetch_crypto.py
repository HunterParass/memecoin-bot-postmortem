"""Crypto downloads from Binance's public archive and spot data API (keyless, about one request a second).

  python -I fetch_crypto.py list    # file names only: spot USDT pairs, USD-M perpetuals, their months (no prices)
  python -I fetch_crypto.py spot    # spot daily candles 2019-01 .. 2026-10 for every candidate coin
  python -I fetch_crypto.py perp    # perpetual daily candles + funding, for the coins in perp_needed.json only

Each source has its own scratch folder: binance_listing/, binance_spot_api/, binance_spot_zip/, binance_perp/,
binance_funding/. Re-running skips files already on disk.
"""
import json
import os
import re
import sys
import xml.etree.ElementTree as ET
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import API, S3, VISION, get, raw_dir  # noqa: E402
from crypto_rules import BLIND_FIRST_DAY, exclusion, perp_symbols  # noqa: E402

NS = '{http://s3.amazonaws.com/doc/2006-03-01/}'
FIRST_MONTH, LAST_MONTH = '2019-01', '2026-10'
START_MS = int(datetime(2019, 1, 1, tzinfo=timezone.utc).timestamp() * 1000)
END_MS = int(datetime(2026, 11, 1, tzinfo=timezone.utc).timestamp() * 1000)  # candles opening before Nov 1
DAY_MS = 86_400_000


def s3_list(prefix):
    keys, prefixes, marker = [], [], ''
    while True:
        root = ET.fromstring(get(f'{S3}?delimiter=/&prefix={prefix}&marker={marker}'))
        prefixes += [c.find(f'{NS}Prefix').text for c in root.findall(f'{NS}CommonPrefixes')]
        keys += [c.find(f'{NS}Key').text for c in root.findall(f'{NS}Contents')]
        if root.find(f'{NS}IsTruncated').text != 'true':
            return keys, prefixes
        nm = root.find(f'{NS}NextMarker')
        marker = nm.text if nm is not None else (keys[-1] if keys else prefixes[-1])


def months_of(prefix):
    keys, _ = s3_list(prefix)
    return sorted(re.search(r'(\d{4}-\d{2})\.zip$', k).group(1) for k in keys if k.endswith('.zip'))


def cmd_list():
    d = raw_dir('binance_listing')
    if not os.path.exists(d + 'exchangeinfo.json'):
        open(d + 'exchangeinfo.json', 'wb').write(get(f'{API}/exchangeInfo'))
    ei = {x['symbol']: x for x in json.load(open(d + 'exchangeinfo.json'))['symbols']}
    if not os.path.exists(d + 'prefixes.json'):
        _, sp = s3_list('data/spot/monthly/klines/')
        _, pp = s3_list('data/futures/um/monthly/klines/')
        json.dump({'spot': [p.split('/')[-2] for p in sp], 'perp': [p.split('/')[-2] for p in pp]},
                  open(d + 'prefixes.json', 'w'))
    pre = json.load(open(d + 'prefixes.json'))
    perps = set(pre['perp'])
    spot_usdt = sorted({s for s in pre['spot'] if s.endswith('USDT')}
                       | {s for s, x in ei.items() if x['quoteAsset'] == 'USDT'})

    def base(s):
        return ei[s]['baseAsset'] if s in ei else s[:-4]
    bases = {base(s) for s in spot_usdt}
    out = d + 'candidates.json'
    res = json.load(open(out)) if os.path.exists(out) else {}
    for i, s in enumerate(spot_usdt):
        b = base(s)
        if s in res:
            continue
        why = exclusion(b, bases)
        ps = [p for p in perp_symbols(b) if p in perps]
        r = {'base': b, 'in_api': s in ei, 'status': ei.get(s, {}).get('status'), 'excluded': why, 'perps': ps}
        if why is None and ps:
            r['spot_months'] = months_of(f'data/spot/monthly/klines/{s}/1d/')
            r['perp_months'] = {p: months_of(f'data/futures/um/monthly/klines/{p}/1d/') for p in ps}
        res[s] = r
        if i % 50 == 0:
            json.dump(res, open(out, 'w'))
            print(i, len(spot_usdt), s, flush=True)
    json.dump(res, open(out, 'w'))
    keep = usable(res)
    print('USDT spot pairs', len(spot_usdt), 'with a perp and not excluded', len(keep))


def usable(res):
    """Candidates with a perpetual, not excluded, with spot months reaching into 2019-01 .. 2026-10 and a first
    month before the blinding cutoff (a coin first listed on/after 2026-10-17 could never have 12 months anyway)."""
    out = {}
    for s, r in res.items():
        if r['excluded'] or not r['perps'] or not r.get('spot_months'):
            continue
        sm = r['spot_months']
        if sm[-1] < FIRST_MONTH or sm[0] > LAST_MONTH or sm[0] >= BLIND_FIRST_DAY[:7]:
            continue
        if not any(r['perp_months'].values()):
            continue
        out[s] = r
    return out


def cmd_spot():
    res = usable(json.load(open(raw_dir('binance_listing') + 'candidates.json')))
    da, dz = raw_dir('binance_spot_api'), raw_dir('binance_spot_zip')
    for i, (s, r) in enumerate(sorted(res.items())):
        if r['in_api']:
            p = da + s + '.json'
            if os.path.exists(p):
                continue
            rows, start = [], START_MS
            while True:
                b = get(f'{API}/klines?symbol={s}&interval=1d&startTime={start}&limit=1000', ok404=True)
                got = json.loads(b) if b else []
                got = [x for x in got if x[0] < END_MS]
                rows += got
                if len(got) < 1000:
                    break
                start = got[-1][0] + DAY_MS
            json.dump(rows, open(p, 'w'))
        else:
            os.makedirs(dz + s, exist_ok=True)
            for m in r['spot_months']:
                if not (FIRST_MONTH <= m <= LAST_MONTH):
                    continue
                p = f'{dz}{s}/{m}.zip'
                if os.path.exists(p):
                    continue
                b = get(f'{VISION}/data/spot/monthly/klines/{s}/1d/{s}-1d-{m}.zip', ok404=True)
                open(p, 'wb').write(b or b'')
        if i % 25 == 0:
            print(i, len(res), s, flush=True)
    print('done')


def cmd_perp():
    need = json.load(open(raw_dir('binance_listing') + 'perp_needed.json'))  # {perp symbol: [months]}
    dk, df = raw_dir('binance_perp'), raw_dir('binance_funding')
    n = 0
    for p, months in sorted(need.items()):
        os.makedirs(dk + p, exist_ok=True)
        os.makedirs(df + p, exist_ok=True)
        for m in months:
            for url, path in ((f'{VISION}/data/futures/um/monthly/klines/{p}/1d/{p}-1d-{m}.zip', f'{dk}{p}/{m}.zip'),
                              (f'{VISION}/data/futures/um/monthly/fundingRate/{p}/{p}-fundingRate-{m}.zip',
                               f'{df}{p}/{m}.zip')):
                if os.path.exists(path):
                    continue
                b = get(url, ok404=True)
                open(path, 'wb').write(b or b'')
                n += 1
                if n % 200 == 0:
                    print(n, p, m, flush=True)
    print('done', n)


if __name__ == '__main__':
    {'list': cmd_list, 'spot': cmd_spot, 'perp': cmd_perp}[sys.argv[1]]()
