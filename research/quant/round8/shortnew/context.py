"""Context for the one test that passed (test 1: short 7 days at 1x). Written AFTER the scored run: none of this is
part of the bar or can change a verdict. Writes context.json.

  - by calendar year, and without the best 1% / 5% of trades
  - entry one day later (the day-3 close), and a harsher liquidation (maintenance margin 10%: ~1.82x at 1x)
  - $2,000 with position sizing: each short's margin is a fixed share of the account when it opens (shorts may
    overlap; margin is taken only from free cash), at 1x

Usage: python -I context.py
"""
import json
import sys
from datetime import date, timedelta

import numpy as np

sys.path.insert(0, __import__("os").path.dirname(__file__))
import engine  # noqa: E402
from common import HERE  # noqa: E402
from study import FUNDING_LAST_DAY, load_all, month_boot_p, tbill_daily, trade_table  # noqa: E402


def sized(recs, f, start=2000.0):
    """Realised equity with each short's margin = f x equity at its entry (capped by free cash)."""
    ev = []
    for i, t in enumerate(recs):
        e = date.fromisoformat(t["entry_day"]) + timedelta(days=1)
        x = t["exit_day"] + timedelta(days=1)
        ev.append((x, 0, i))  # exits first on the same day
        ev.append((e, 1, i))
    ev.sort()
    E, locked, margin, peak, mdd, taken, skipped = start, 0.0, {}, start, 0.0, 0, 0
    for _, kind, i in ev:
        if kind == 1:
            m = min(f * E, E - locked)
            if m <= 1.0:
                skipped += 1
                continue
            margin[i] = m
            locked += m
            taken += 1
        elif i in margin:
            m = margin.pop(i)
            locked -= m
            E += m * recs[i]["ret"]
            peak = max(peak, E)
            mdd = min(mdd, E / peak - 1)
    return {"share_per_short": f, "end": E, "worst_drop": mdd, "taken": taken, "skipped": skipped}


def stats(recs, tb_unused=None):
    r = np.array([t["ret"] for t in recs])
    tbr = np.array([t["tbill"] for t in recs])
    return {"trades": len(r), "mean": float(r.mean()), "median": float(np.median(r)),
            "P_net_vs_tbill": month_boot_p(r - tbr, [t["month"] for t in recs]),
            "liquidations": int(sum(t["liquidated"] for t in recs))}


def main():
    rows, nobj = load_all()
    tb = tbill_daily()
    out = {}
    for period in ("fit", "score"):
        recs, _ = trade_table(rows, nobj, tb, period, 7, with_null=False)
        r = np.array([t["ret"] for t in recs])
        years = {}
        for y in sorted({t["day"][:4] for t in recs}):
            sub = np.array([t["ret"] for t in recs if t["day"][:4] == y])
            years[y] = {"trades": len(sub), "mean": float(sub.mean()), "median": float(np.median(sub)),
                        "liquidations": int(sum(t["liquidated"] for t in recs if t["day"][:4] == y))}
        s = np.sort(r)
        res = {"by_year": years,
               "mean_without_best_1pct": float(s[:-max(1, round(0.01 * len(s)))].mean()),
               "mean_without_best_5pct": float(s[:-max(1, round(0.05 * len(s)))].mean()),
               "sizing_2000": [sized(recs, f) for f in (0.05, 0.10, 0.20, 0.33, 0.5, 1.0)]}
        late = [dict(x, e=x["e"] + timedelta(days=1)) for x in rows if x["period"] == period]
        late = [x for x in late if x["e"] + timedelta(days=7) <= FUNDING_LAST_DAY]
        rl, _ = trade_table(late, nobj, tb, period, 7, with_null=False)
        res["entry_day3_close"] = stats(rl)
        engine.MMR = 0.10
        rm, _ = trade_table(rows, nobj, tb, period, 7, with_null=False)
        engine.MMR = 0.05
        res["maintenance_margin_10pct"] = stats(rm)
        out[period] = res
    (HERE / "context.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
