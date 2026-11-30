"""Elon Musk's posts about coins -> an event list (ids and times only, never the post text).

Reads the public dataset fdaudens/musk-tweets (Hugging Face, one CSV) from its own download folder and writes
posts.csv: one row a (post, coin) with the post id, its exact time from the id (X's ids carry the creation time to
the millisecond), the coin, the post type, and whether it opens an event (the first post about that coin after 60
minutes without one). The rules are PLAN.md's; nothing here looks at a price.

    python -I events.py <download>/musk.csv <out>/posts.csv
"""
import re
import sys

import numpy as np
import pandas as pd

TWITTER_EPOCH_MS = 1288834974657
GOV_DOGE_FROM = pd.Timestamp('2024-08-19', tz='UTC')  # "DOGE" = the government department from here on
CLUSTER_S = 3600
FRESH_DAYS = 7

COINS = {
    # coin: (pattern, Binance spot pair or None, first day the pair's 1-s file exists)
    'DOGE': (r'doge', 'DOGEUSDT', '2019-07-05'),
    'BTC': (r'\bbitcoins?\b|\bbtc\b', 'BTCUSDT', '2017-08-17'),
    'ETH': (r'\bethereum\b|\beth\b', 'ETHUSDT', '2017-08-17'),
    'SHIB': (r'\bshib\b|\bshiba\b', 'SHIBUSDT', '2021-05-10'),
    'FLOKI': (r'\bfloki\b', 'FLOKIUSDT', '2023-05-01'),
    'KEKIUS': (r'kekius', None, None),
}
DOGE_COIN_AFTER_GOV = r'dogecoin|\$doge\b|doge\s?coin'


def clean(text):
    text = re.sub(r'https?://\S+|pic\.twitter\.com/\S+|\b\w+\.(com|org|net|io)/\S*', ' ', text)
    return re.sub(r'@\w+', ' ', text)  # handles such as @cb_doge are not about the coin


def load(path):
    d = pd.read_csv(path, low_memory=False, dtype=str)
    d = d[(d.SenderScreenName == 'elonmusk') & d.SocialNetwork.eq('TWITTER')]
    d = d[d.MessageType.isin(['X Update', 'X Reply', 'X Mention'])]  # his own posts; reposts left out
    pid = d.Permalink.str.extract(r'/elonmusk/status/(\d+)')[0]
    d = d[pid.notna()].copy()
    d['post_id'] = [int(v) for v in pid[pid.notna()]]
    d = d.drop_duplicates('post_id')
    d['ts_ms'] = [(i >> 22) + TWITTER_EPOCH_MS for i in d.post_id]
    d['ptype'] = np.where(d.MessageType == 'X Reply', 'reply', 'post')
    d['text'] = d.Message.fillna('').map(clean)
    return d


def tag(d):
    rows = []
    for coin, (pat, pair, first_day) in COINS.items():
        hit = d.text.str.contains(pat, case=False, regex=True)
        for r in d[hit].itertuples():
            ts = pd.Timestamp(r.ts_ms, unit='ms', tz='UTC')
            kind = coin
            if coin == 'DOGE' and ts >= GOV_DOGE_FROM and not re.search(DOGE_COIN_AFTER_GOV, r.text, re.I):
                kind = 'GOVDOGE'
            rows.append(dict(post_id=r.post_id, ts_ms=r.ts_ms, coin=kind, pair=pair if kind != 'KEKIUS' else None,
                             ptype=r.ptype, media=1 if isinstance(r.MediaTypeList, str) else 0))
    p = pd.DataFrame(rows).sort_values(['coin', 'ts_ms']).reset_index(drop=True)
    out = []
    for coin, g in p.groupby('coin', sort=False):
        g = g.copy()
        gap = g.ts_ms.diff() / 1000
        g['secs_since_prev'] = gap
        g['event'] = (gap.isna() | (gap > CLUSTER_S)).astype(int)
        g['event_no'] = g.event.cumsum()
        g['posts_in_event'] = g.groupby('event_no').post_id.transform('size')
        # days since the previous post about the coin (any post, folded or not)
        g['fresh7'] = (gap.isna() | (gap > FRESH_DAYS * 86400)).astype(int)
        out.append(g)
    p = pd.concat(out).sort_values('ts_ms').reset_index(drop=True)
    p['ts_utc'] = pd.to_datetime(p.ts_ms, unit='ms', utc=True).dt.strftime('%Y-%m-%d %H:%M:%S.%f').str[:-3]
    ny = pd.to_datetime(p.ts_ms, unit='ms', utc=True).dt.tz_convert('America/New_York')
    p['us_day'] = ((ny.dt.hour >= 8) & (ny.dt.hour < 20)).astype(int)
    first = {c: v[2] for c, v in COINS.items()}
    first['GOVDOGE'] = COINS['DOGE'][2]
    p['priceable'] = [int(pair is not None and isinstance(first.get(c), str) and t >= pd.Timestamp(first[c], tz='UTC')
                          + pd.Timedelta(hours=2))
                      for c, pair, t in zip(p.coin, p.pair, pd.to_datetime(p.ts_ms, unit='ms', utc=True))]
    p.loc[p.coin == 'GOVDOGE', 'pair'] = 'DOGEUSDT'
    return p[['post_id', 'ts_ms', 'ts_utc', 'coin', 'pair', 'ptype', 'media', 'event', 'event_no',
              'posts_in_event', 'secs_since_prev', 'fresh7', 'us_day', 'priceable']]


def main():
    src, out = sys.argv[1], sys.argv[2]
    d = load(src)
    print('own posts (no reposts):', len(d), 'from', pd.Timestamp(min(d.ts_ms), unit='ms'), 'to',
          pd.Timestamp(max(d.ts_ms), unit='ms'))
    p = tag(d)
    p.to_csv(out, index=False)
    p['year'] = p.ts_utc.str[:4]
    print('posts by coin and year:')
    print(p.pivot_table(index='coin', columns='year', values='post_id', aggfunc='size', fill_value=0).to_string())
    e = p[p.event == 1]
    print('events (first post after 60 min) by coin and year, priceable only:')
    print(e[e.priceable == 1].pivot_table(index='coin', columns='year', values='post_id', aggfunc='size',
                                          fill_value=0).to_string())


if __name__ == '__main__':
    main()
