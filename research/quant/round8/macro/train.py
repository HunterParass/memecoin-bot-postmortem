"""Fit period only (PLAN.md section 5): every series is cut at the end of decision month 1999-12 before anything is
computed. Writes train_results.json and frozen.json.

Usage: python -I train.py <scratch-root>
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C  # noqa: E402

HERE = Path(__file__).resolve().parent
CUT_DAY = pd.Timestamp("2000-01-03")  # the close that ends decision month 1999-12


def evaluate(out, dm, first):
    sel = (dm.index >= first) & (dm.index <= C.FIT_LAST)
    o = out[sel].astype(bool).to_numpy()
    mkt, rf = dm.mkt[sel].to_numpy(), dm.rf[sel].to_numpy()
    r, _ = C.run(o, mkt, rf)
    s = C.summarize(r, rf, o)
    s["first"] = str(first)
    return s


def main(root):
    daily, _ = C.market_daily(root, "french")
    daily = daily[daily.index <= CUT_DAY]
    h15 = C.load_h15(root)
    h15 = h15[h15.index <= C.FIT_LAST - 1]
    vint = C.load_philly(root)
    vint = vint.loc[:, vint.columns <= pd.Timestamp("1999-11-15")]
    vint = vint[vint.index <= C.FIT_LAST - 1]
    assert daily.index[-1] <= CUT_DAY and h15.index[-1] <= C.FIT_LAST - 1

    dm = C.decision_months(daily)
    dm = dm[dm.index <= C.FIT_LAST]
    sp = C.spreads(h15)
    macro = C.macro_inputs(vint, dm)

    res = {"cut": {"daily_last": str(daily.index[-1].date()), "h15_last": str(h15.index[-1]),
                   "vintage_last": str(vint.columns[-1].date())}, "families": {}}
    frozen = {}
    for fam, grid in C.GRIDS.items():
        outs = [C.rule_out(fam, s, dm, sp, macro) for s in grid]
        first = max(o.dropna().index[0] for o in outs)
        rows = []
        for s, o in zip(grid, outs):
            assert o[o.index >= first].notna().all()
            rows.append({"setting": s, **evaluate(o, dm, first)})
        sel = (dm.index >= first) & (dm.index <= C.FIT_LAST)
        hold = C.summarize(dm.mkt[sel].to_numpy(), dm.rf[sel].to_numpy())
        best = max(rows, key=lambda r: r["sharpe"])
        dflt = next(r for r in rows if r["setting"] == C.DEFAULTS[fam])
        pick = dflt if dflt["sharpe"] >= best["sharpe"] - 0.02 else best
        frozen[fam] = pick["setting"]
        res["families"][fam] = {"first": str(first), "hold": hold, "grid": rows, "best": best["setting"],
                                "default": C.DEFAULTS[fam], "frozen": pick["setting"],
                                "default_kept": pick is dflt}
    # shown, not selected: the combination with the frozen parts, and trend alone
    for name, setting in (("ANY2", {}), ("TREND", {"p": 10})):
        o = C.rule_out(name, setting, dm, sp, macro, frozen=frozen)
        first = o.dropna().index[0]
        sel = (dm.index >= first) & (dm.index <= C.FIT_LAST)
        res["families"][name] = {"first": str(first), "setting": setting, **evaluate(o, dm, first),
                                 "hold": C.summarize(dm.mkt[sel].to_numpy(), dm.rf[sel].to_numpy())}
    frozen["ANY2"] = {"parts": ["YC3M", "SAHM", "GT"]}
    (HERE / "train_results.json").write_text(json.dumps(res, indent=1, default=str) + "\n")
    (HERE / "frozen.json").write_text(json.dumps(frozen, indent=1) + "\n")
    for fam, v in res["families"].items():
        if "grid" in v:
            print(fam, "from", v["first"], "hold Sharpe %.3f CAGR %.4f" % (v["hold"]["sharpe"], v["hold"]["cagr"]))
            for r in v["grid"]:
                print("   ", r["setting"], "Sharpe %.3f CAGR %.4f maxDD %.3f out %.2f sw %d" % (
                    r["sharpe"], r["cagr"], r["maxdd"], r["share_out"], r["switches"]))
            print("   frozen:", v["frozen"], "(default kept)" if v["default_kept"] else "")
        else:
            print(fam, "from", v["first"], "Sharpe %.3f CAGR %.4f maxDD %.3f out %.2f sw %d | hold %.3f %.4f" % (
                v["sharpe"], v["cagr"], v["maxdd"], v["share_out"], v["switches"], v["hold"]["sharpe"],
                v["hold"]["cagr"]))
    print(json.dumps(frozen))


if __name__ == "__main__":
    main(sys.argv[1])
