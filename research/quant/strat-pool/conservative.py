"""The finalists' conservative lines (Nov 15 audit): the same trades, plus
- UNPRICED: every filled buy whose exit can't be priced (a graduate with no pool data, or a pool data gap at the sale)
  counted at -100% (the finalist itself leaves them out, as the baseline leaves out its no-pool coins);
- FAILED BUYS: every buy sent that doesn't fill because the curve completed in the 2 s first (the decision saw the
  curve still open) charged 0.000105 SOL = 0.15% of the stake (memebot/risk/costs.py:71 with boost.py:204's priority
  fee), spread over that day's trades (the day's total is exact; a day with failures and no trade gets one row).

  python research/quant/strat-pool/conservative.py
"""

from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import families as fam  # noqa: E402
import poolsim as ps  # noqa: E402
import qlab  # noqa: E402
import eoc_table as et  # noqa: E402

FAILED_PCT = 0.15
G = ps.G


def day_parts(coins, tp: float, night: bool):
    spec = {"kind": "tp", "x": tp, "then": fam.AGENT}
    trades, unpriced, failed, completing = [], [], 0, 0
    for c in coins:
        i = et.entry_index(c, 0.99)
        if i is None:
            continue
        dec = float(c["cts"][i])
        if not night and ps.night(dec + ps.LAT):
            continue
        if c["g"] is not None and c["g"] <= dec:
            completing += 1            # the trade that reached 99% completed the curve (charged in the strict line)
            continue
        qlab.check_entry(c["row"], dec)
        f = ps.curve_fill(c, dec)
        if f is None:
            failed += 1                # sent, but the curve completed in the 2 s
            continue
        ets, epx = f
        ex = ps.position_exit(c, spec, ets, epx, dec, curve_drop=0.20)
        if ex is None:
            unpriced.append({"mint": c["mint"], "day": c["day"], "entry_ts": ets, "exit_ts": ets, "ret": -100.0,
                             "size": 1.0})
            continue
        trades.append(ps.trade(c, ets, epx, ex))
    return trades, unpriced, failed, completing


def conservative_day(coins, day: str, tp: float, night: bool, strict: bool = True) -> list[dict]:
    """The day's trades the conservative way: unpriced buys at -100%, and each failed buy charged FAILED_PCT of a
    stake, spread over the day's trades. strict (the exam's CONSERVATIVE, the auditor's count): every 99% decision
    that didn't fill is a failed buy, the completing trade's own included; else only those that saw the curve open."""
    t, u, f, comp = day_parts(coins, tp, night)
    n_fail = f + comp if strict else f
    rows = t + u
    if rows:
        cut = FAILED_PCT * n_fail / len(rows)
        return [dict(r, ret=r["ret"] - cut) for r in rows]
    if n_fail:
        return [{"mint": "failed-buys", "day": day, "entry_ts": 0.0, "exit_ts": 0.0, "ret": -FAILED_PCT * n_fail,
                 "size": 1.0}]
    return []


def main() -> int:
    ds = qlab.days("discovery")
    for name, tp, night in (("late-curve-99 stop20 tp1.7 day", 1.7, False),
                            ("late-curve-99 stop20 tp1.5 all-hours", 1.5, True)):
        base, with_unp, loose, strict = [], [], [], []
        n_unp = n_fail = n_comp = 0
        for d in ds:
            coins = ps.load_day(d)
            t, u, f, comp = day_parts(coins, tp, night)
            n_unp += len(u)
            n_fail += f
            n_comp += comp
            base += t
            with_unp += t + u
            loose += conservative_day(coins, d, tp, night, strict=False)
            strict += conservative_day(coins, d, tp, night, strict=True)
        print(f"{name}: {len(base)} priced, {n_unp} unpriced, {n_fail} failed buys with the curve open at the "
              f"decision, {n_comp} more where the 99% trade completed the curve")
        print("  " + qlab.report(name, base, 67))
        print("  " + qlab.report(name + " | unpriced at -100%", with_unp, 67))
        print("  " + qlab.report(name + " | unpriced -100%, failed buys (curve open) 0.15%", loose, 67))
        print("  " + qlab.report(name + " | CONSERVATIVE: unpriced -100%, every unfilled 99% decision 0.15%", strict,
                                 67))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
