"""Calibration: wild.hold_exit on the rule's own buys (their entry time and price from outcomes) against the rule's
`ret` as the paper system scored it. They should agree closely, or my labels don't measure what the bot does."""

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wild  # noqa: E402
from wild import qlab  # noqa: E402

cdf = wild.disc_coins()
b = cdf[cdf["bought"] & cdf["ret"].notna()]
days = sorted(b["day"].unique())
if len(sys.argv) > 1:
    days = days[:: max(1, len(days) // int(sys.argv[1]))]
diffs, rows = [], []
for d in days:
    bd = b[b["day"] == d]
    tapes = wild.coin_arrays(qlab.curve(d, bd["mint"].tolist()))
    grads = bd[bd["g"].notna()]["mint"].tolist()
    pools = wild.pool_arrays(qlab.pools(grads)) if grads else {}
    for coin in bd.to_dict("records"):
        tape = tapes.get(coin["mint"])
        if tape is None:
            continue
        r = wild.hold_exit(coin["entry_ts"], coin["entry_px"], coin, tape, pools.get(coin["mint"]),
                           coin["entry_ts"] + wild.STOP_S)
        if r is None:
            rows.append((coin["mint"], coin["ret"], None, coin["reason"]))
            continue
        diffs.append(r[1] - coin["ret"])
        rows.append((coin["mint"], coin["ret"], r[1], coin["reason"], r[2]))
d = np.array(diffs)
print(f"{len(d)} buys priced, {sum(1 for r in rows if r[2] is None)} not; ret mine - rule's: mean {d.mean():+.2f}, "
      f"median {np.median(d):+.2f}, |diff| < 1 pt {np.mean(np.abs(d) < 1):.0%}, < 5 pts {np.mean(np.abs(d) < 5):.0%}")
print("mean ret: rule", np.mean([r[1] for r in rows if r[2] is not None]), "mine", np.mean([r[2] for r in rows if r[2] is not None]))
bad = sorted([r for r in rows if r[2] is not None], key=lambda r: -abs(r[2] - r[1]))[:8]
for r in bad:
    print("  ", r)
