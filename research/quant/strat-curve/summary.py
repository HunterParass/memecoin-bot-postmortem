"""Every variant's report line again from its saved trades (cache/rows_<set>_<name>.pkl), at the final count of tries.

  python research/quant/strat-curve/summary.py
"""

from __future__ import annotations

import pickle
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))

import qlab  # noqa: E402
import scurve_variants as VV  # noqa: E402
from scurve_run import lines  # noqa: E402
from scurve_sim import CACHE  # noqa: E402


def main() -> int:
    base_n = len(qlab.baseline())
    print(qlab.report("baseline (today's rule, qlab)", qlab.baseline(), 1))
    seen = set()
    for st in ("base", "late", "late2", "organic", "checks", "early"):
        for name in VV.SETS[st]():
            p = CACHE / f"rows_{st}_{name}.pkl"
            if name in seen or not p.exists():
                continue
            seen.add(name)
            for ln in lines(name, pickle.loads(p.read_bytes()), VV.TRIED, base_n):
                print(ln)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
