"""The finalists' discovery score the way the exam takes it (research/quant/exam.py's loader and runner: fn(qlab, day)
on every discovery day, nothing cached), so the number in RESULTS.md is the one the exam will check.

  python research/quant/strat-curve/score_finalists.py
"""

from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

sys.path.insert(0, str(HERE))

import exam  # noqa: E402
import qlab  # noqa: E402
from scurve_variants import TRIED  # noqa: E402


def main() -> int:
    fins = exam.load_finalists(HERE.name)
    ds = qlab.days("discovery")
    print(qlab.report("baseline (today's rule, qlab)", qlab.baseline(), 1))
    for k, fn in fins.items():
        rows, errors = exam.run(fn, ds)
        print(qlab.report(k, rows, TRIED) + f"; at most {exam.most_open(rows)} open at once"
              + (f"; {len(errors)} day(s) failed: {errors[:2]}" if errors else ""))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
