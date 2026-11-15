"""Run filter-crowd's frozen finalists through finalists.py on every discovery day, as the exam will (qlab only, day
by day, nothing cached on disk), and print their report lines on ret and ret_look beside the baseline's."""

from __future__ import annotations

import resource
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))

import finalists as FN  # noqa: E402
import qlab  # noqa: E402
import study as S  # noqa: E402

TRIED = int(sys.argv[1]) if len(sys.argv) > 1 else 1

NAMES = sys.argv[2:] or list(FN.FINALISTS)
FN.FINALISTS = {k: v for k, v in FN.FINALISTS.items() if k in NAMES}
rows = {k: [] for k in FN.FINALISTS}
t0 = time.time()
for d in qlab.days("discovery"):
    for k, fn in FN.FINALISTS.items():
        rows[k] += fn(qlab, d)
    print(f"{d} {time.time() - t0:.0f} s, max RSS {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss // 1024} MB",
          flush=True)
base = [r for r in qlab.baseline("discovery")]
co = qlab.coins("discovery")
bl = co[co["eligible"] & co["ret_look"].notna()]
print(qlab.report("baseline", base, 1))
print(qlab.report("baseline [ret_look]", [{"day": d, "ret": r} for d, r in zip(bl["day"], bl["ret_look"])], 1))
for k, rs in rows.items():
    print(qlab.report(k, rs, TRIED))
    rl = [{"day": r["day"], "ret": r["ret_look"]} for r in rs if r.get("ret_look") is not None]
    print(qlab.report(k + " [ret_look]", rl, TRIED))
    print(f"  kept {len(rs) / len(base):.0%} of buys; kept minus all {np.mean([r['ret'] for r in rs]) - np.mean([b['ret'] for b in base]):+.2f} "
          f"points; on ret_look {np.mean([r['ret'] for r in rl]) - bl['ret_look'].mean():+.2f}")
    S.OUT.mkdir(parents=True, exist_ok=True)
    import pandas as pd
    pd.DataFrame(rs).to_parquet(S.OUT / f"final_{k}.parquet", index=False)
