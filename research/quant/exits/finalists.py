"""exits' finalists (the quant round, Ideas #404): today's eligible buys, unchanged, with other sales.

Each finalist is `fn(lab, day)` -> the day's trades ({mint, day, entry_ts, exit_ts, ret, size}). The entries are the
rule's own (lab.day_coins(day)'s eligible rows at entry_ts / entry_px); only the sale differs. Nothing is fitted:
the rules are the frozen params below (chosen on discovery, RESULTS.md), and every decision reads trades up to its
own time and fills 2 s later (exitsim.py), through qlab alone. One stake a buy; positions as the buys come.

- dead_coin: today's exit (the g+30 hybrid, the g+300 sale, the 2 h curve time stop) plus a dead-coin sale on the
  curve: once the curve has stayed 70%+ under our entry for 180 s, sell (filled 2 s later).
- dead_coin_pop_sale: dead_coin, and at g+30 a coin already at 1.2x+ the graduation price is sold too (the early
  pops slide back during the buyback on discovery); 1.1-1.2x is held to g+300 as today, under 1.1x sold as today.
- dead_coin_sale_g30: dead_coin, and every graduate sold at g+30 (no call, no thresholds).

REFERENCE holds today's hybrid on the same simulator: the apples-to-apples yardstick for the finalists (the same
fills), next to `ret` (the paper system's replay; RESULTS.md has the calibration).
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import exitsim as xs  # noqa: E402

DEAD = dict(stop_pct=70.0, stop_hold_s=180.0)
FINAL = {
    "dead_coin": xs.P(**DEAD),
    "dead_coin_pop_sale": xs.P(**DEAD, sell_above_x=1.2),
    "dead_coin_sale_g30": xs.P(**DEAD, judge_s=None, sale_s=30.0),
}
REF = {"today_hybrid_sim": xs.P()}

_DAYS: dict = {}   # each day's buys and their trades, loaded once for every finalist


def _coins(lab, day):
    key = (str(lab.DATA), day)
    if key not in _DAYS:
        _DAYS[key] = xs.load_day(lab, day, lab.day_coins(day), refresh=True, save=False)
    return _DAYS[key]


def _make(legs):
    def fn(lab, day):
        out = []
        for c in _coins(lab, day):
            lab.check_entry({"mint": c["mint"], "seen_ts": c["seen_ts"]}, c["entry_ts"])
            r = xs.simulate(lab, c, legs)
            if r is not None:
                out.append({k: r[k] for k in ("mint", "day", "entry_ts", "exit_ts", "ret", "size")})
        return out
    return fn


FINALISTS = {name: _make(legs) for name, legs in FINAL.items()}
REFERENCE = {name: _make(legs) for name, legs in REF.items()}


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    import qlab as lab

    tried = int(sys.argv[1]) if len(sys.argv) > 1 else 1
    print(lab.report("baseline (ret)", lab.baseline(), 1))
    ref_rows = None
    for name, fn in {**REFERENCE, **FINALISTS}.items():
        rows = [r for d in lab.days() for r in fn(lab, d)]
        if ref_rows is None:
            ref_rows = rows
        pr = xs.paired(rows, ref_rows)
        print(lab.report(name, rows, 1 if name in REFERENCE else tried))
        print(f"   against today_hybrid_sim: {pr.get('d', 0):+.2f} a trade (90% {pr.get('lo', 0):+.2f} to "
              f"{pr.get('hi', 0):+.2f}); most positions open at once {xs.max_open(rows)}", flush=True)
