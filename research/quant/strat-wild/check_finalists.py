"""The finalists as exam.py runs them (fn(qlab, day) on every discovery day), beside the walk-forward rows they must
reproduce."""

import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))
import qlab  # noqa: E402

import finalists  # noqa: E402
import wild  # noqa: E402

WF = {"wild_knn_look": ("knn", "knn25>0_cap2"), "wild_look_gbm": ("look_gbm", "look_gbm_huber>0_cap2")}
out = {}
for name, fn in finalists.FINALISTS.items():
    t = time.time()
    rows = []
    for d in qlab.days("discovery"):
        rows += fn(qlab, d)
    fam, var = WF[name]
    ref = json.loads((HERE / "results" / f"{fam}.json").read_text())[var]["rows"]
    a = {r["mint"]: r["ret"] for r in rows}
    b = {r["mint"]: r["ret"] for r in ref}
    same = set(a) & set(b)
    print(qlab.report(f"{name} (exam-style run on discovery)", rows, 1), f"; max open {wild.max_open(rows)}")
    print(qlab.report(f"{name} (walk-forward {fam}/{var})", ref, 1))
    print(f"  trades {len(a)} vs {len(b)}, the same coins {len(same)}, max |ret diff| on them "
          f"{max([abs(a[m] - b[m]) for m in same] or [0]):.4f}, {time.time() - t:.0f}s", flush=True)
    out[name] = rows
(HERE / "cache" / "real" / "finalists_discovery.json").write_text(json.dumps(out))
