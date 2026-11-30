"""Mechanism checks of the downloaded bars (coverage, gaps, ticks, OHLC sanity); no returns. -> data_check.json"""
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as cm  # noqa: E402

out = {}
for coin in sys.argv[1:] or cm.COINS:
    C = cm.Coin(coin)
    gaps = np.diff(C.ts)
    big = np.argsort(gaps)[-5:][::-1]
    tk_change = np.nonzero(np.diff(C.tk))[0]
    out[coin] = dict(
        first=str(cm.date_of(C.ts[0])), last=str(cm.date_of(C.end - 1)), bars=int(len(C.ts)),
        expected=int(C.ts[-1] - C.ts[0] + 1), missing=int(C.ts[-1] - C.ts[0] + 1 - len(C.ts)), duplicates=C.dup,
        largest_gaps=[dict(at=str(cm.date_of(C.ts[i])), minutes=int(gaps[i])) for i in big],
        tick_changes=[dict(at=str(cm.date_of(C.ts[i + 1])), tick=float(C.tk[i + 1])) for i in tk_change],
        first_tick=float(C.tk[0]),
        bad_ohlc=int(((C.h < C.l) | (C.o > C.h) | (C.o < C.l) | (C.c > C.h) | (C.c < C.l)).sum()),
        nonpositive=int((C.l <= 0).sum()),
        daily_first=str(cm.date_of(C.dd[0] * cm.DAY)), daily_days=int(len(C.dd)),
        daily_missing=int(C.dd[-1] - C.dd[0] + 1 - len(C.dd)),
        last_bar_minute=str(cm.date_of(C.ts[-1])) + f" {int(C.ts[-1] % cm.DAY) // 60:02d}:{int(C.ts[-1] % 60):02d}",
    )
    print(coin, json.dumps(out[coin]), flush=True)
path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data_check.json")
old = json.load(open(path)) if os.path.exists(path) else {}
old.update(out)
json.dump(old, open(path, "w"), indent=1)
