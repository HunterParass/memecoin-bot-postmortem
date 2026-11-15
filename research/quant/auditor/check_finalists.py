"""auditor: its frozen finalist through the exam's own loader on the discovery days (exam.rows_of), against the
research rebuild (late_poll.py), and how many of its trades are on coins BOOST's scanner skips at its first look."""
import json
import sys
from pathlib import Path

import pandas as pd

QDIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(QDIR))
import exam  # noqa: E402
import qlab  # noqa: E402

out = exam.rows_of('auditor', qlab.days(), [])
for k, v in out['finalists'].items():
    print(qlab.report(f'{k} (discovery)', v['disc'], 68), '| errors:', v['errors'][:3], '| most open', exam.most_open(v['disc']))
for k, v in out['conservative'].items():
    print(qlab.report(f'{k} CONSERVATIVE (discovery)', v['disc'], 68), '| most open', exam.most_open(v['disc']))
cons = exam.load_finalists('auditor', 'CONSERVATIVE')
print('CONSERVATIVE names:', list(cons))
rows = pd.DataFrame(out['finalists']['late_poll99_tp17_day']['disc'])
c = qlab.coins()
c = c.set_index(['mint', 'day'])
j = rows.join(c[['seen_px', 'seen_high']], on=['mint', 'day'])
past97 = j.seen_px > 0.97 * qlab.G
under15 = (1 - j.seen_px / j.seen_high) > 0.15
skip = past97 | under15
print(f"trades on coins BOOST's scanner skips at its first look: {skip.sum()} of {len(j)} "
      f"(past 97%: {past97.sum()}, more than 15% under the high: {under15.sum()}); their mean {j[skip].ret.mean():+.2f}, "
      f"the others {j[~skip].ret.mean():+.2f}")
(Path(__file__).resolve().parent / 'cache' / 'finalist_rows.json').write_text(json.dumps(out, default=float))
