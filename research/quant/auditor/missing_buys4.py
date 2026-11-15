"""Auditor: are the 592 "look bought, no outcome row" coins coins with trigger rows on several days? qlab._coins keys
the day files' looks by mint (qlab.py:254-260): a coin on two days gets the LAST day's look on every row. And how
does the replay judge them (history_backtest.Replay.judge: once a mint, its first day)?"""
import gzip
import json
import sys
sys.path.insert(0, '/home/user/ClaudeBot/.claude/worktrees/agent-a7e5d21bc4b8c38b4/research/quant')
import pandas as pd
import qlab

rest = pd.read_parquet('/home/user/ClaudeBot/.claude/worktrees/agent-a7e5d21bc4b8c38b4/research/quant/auditor/cache/missing_rest.parquet')
rest = rest[rest.cat.str.startswith('no outcome')]
df = qlab.coins()
nrows = df.groupby('mint').size()
rest['rows'] = rest.mint.map(nrows)
print(f"missing {len(rest)}: on several trigger rows {(rest.rows > 1).mean():.0%}; all coins: {(nrows > 1).mean():.0%}")
# the looks as each day file has them
looks = {}
for d in qlab.days():
    for r in json.loads(gzip.decompress((qlab.DATA / 'days' / f'day_{d}.json.gz').read_bytes())):
        if r['kind'] == 'c':
            looks.setdefault(r['mint'], []).append((d, (r.get('look') or [None, None])[0], r.get('t60')))
rest['files'] = rest.mint.map(lambda m: looks.get(m, []))
rest['n_files'] = rest.files.map(len)
rest['first_look'] = rest.files.map(lambda v: v[0][1] if v else None)
print(rest.n_files.value_counts().to_dict())
print('first day file look:', rest.first_look.value_counts().to_dict())
print(rest[['mint', 'day', 'files']].head(8).to_string())
one = rest[rest.n_files == 1]
print(f"single-file coins among the missing: {len(one)}, mean {one.ret_mine.mean():+.2f}")
