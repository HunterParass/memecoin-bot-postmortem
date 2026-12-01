"""Fit stage (PLAN.md sections 4 and 8): the fit years only, Sept 1997 - Nov 2016, on the proxies (Ken French market,
GSW 10-year note, French RF). The scored years are cut away before anything is computed. Writes fit_results.json:
the cutoffs, V2's pick, the descriptive tables (fit years; Sept 1971 - Aug 1997 as context) and the five rules'
in-sample numbers. Usage: nice -n 10 python -I fit.py"""
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script's folder
import common as C  # noqa: E402

CONTEXT = ("1971-09-01", "1997-08-31")
GRID_P = (50, 60, 67, 75, 80, 90)


def main():
    px = C.proxies()
    fit = C.cut(px, C.FIT)
    ctx = C.cut(px, CONTEXT)
    del px
    out = {"fit_period": [str(fit.index[0].date()), str(fit.index[-1].date())],
           "context_period": [str(ctx.index[0].date()), str(ctx.index[-1].date())],
           "fit_months": int(len(C.month_ends(fit)))}

    # Cutoffs (fixed thirds) on D at the decision close.
    da = C.decision_values(fit, "W_a")
    dq = C.decision_values(fit, "W_a", quarter=True)
    cuts = {"W_a_p33": float(np.percentile(da, 33)), "W_a_p67": float(np.percentile(da, 67)),
            "quarter_W_a_p33": float(np.percentile(dq, 33)), "quarter_W_a_p67": float(np.percentile(dq, 67)),
            "n_months": int(len(da)), "n_quarters": int(len(dq))}
    out["cutoffs"] = cuts

    # Descriptive tables: last 5 (W_b), first 5 (W_e), the paper's week (W_a); thirds by the fit years' cutoffs.
    tables = {}
    for w in ("W_b", "W_e", "W_a"):
        dv = C.decision_values(fit, w)
        tc = (float(np.percentile(dv, 33)), float(np.percentile(dv, 67)))
        tables[w] = {"cuts": tc, "fit": C.window_table(fit, w, tc), "context": C.window_table(ctx, w, tc)}
    tc = (cuts["quarter_W_a_p33"], cuts["quarter_W_a_p67"])
    tables["W_a_quarter"] = {"cuts": tc, "fit": C.window_table(fit, "W_a", tc, quarter=True),
                             "context": C.window_table(ctx, "W_a", tc, quarter=True)}
    out["tables"] = tables

    # V2: threshold and window fitted on the fit years (T-bills), best mean monthly log gain over holding.
    grid = []
    ls = np.log1p(fit["s"].to_numpy())
    for w in C.WINDOWS:
        dv = C.decision_values(fit, w)
        for p in GRID_P:
            cut = float(np.percentile(dv, p))
            spec = {"window": w, "kind": "tbills", "cut": cut}
            ev = C.spec_events(fit, spec)
            ld, lw, cx, ce = C.legs(fit, "tbills")
            rule = C.path_lr(C.mask_of(len(fit), ev), ld, lw, cx, ce)
            d = C.monthly(fit, rule) - C.monthly(fit, ls)
            grid.append({"window": w, "pct": p, "cut": cut, "events": len(ev),
                         "mean_monthly_gain_bp": float(d.mean() * 1e4),
                         "diff_end_2000": float(2000 * np.exp(rule.sum()) - 2000 * np.exp(ls.sum()))})
    ok = [g for g in grid if g["events"] >= 20]
    best = max(ok, key=lambda g: g["mean_monthly_gain_bp"])
    out["v2_grid"] = grid
    out["v2_pick"] = best

    specs = {
        "V1": {"name": "Month-end, top third, T-bills", "window": "W_a", "kind": "tbills", "cut": cuts["W_a_p67"]},
        "V2": {"name": "Month-end, fitted, T-bills", "window": best["window"], "kind": "tbills", "cut": best["cut"],
               "pct": best["pct"]},
        "V3": {"name": "Quarter-end only, top third, T-bills", "window": "W_a", "kind": "tbills",
               "cut": cuts["quarter_W_a_p67"], "quarter": True},
        "V4": {"name": "Month-end, top third, switch into IEF", "window": "W_a", "kind": "bonds",
               "cut": cuts["W_a_p67"]},
        "V5": {"name": "Reverse: bonds beat stocks, hold SPY only then", "window": "W_a", "kind": "reverse",
               "below": cuts["W_a_p33"]},
    }
    out["specs"] = specs
    out["in_sample"] = {}
    for k, spec in specs.items():
        r = C.evaluate(fit, spec)
        r.pop("event_dates")
        out["in_sample"][k] = r
        print(k, spec["name"], {x: r[x] for x in ("events", "diff_end_2000", "p_boot", "p_rand_days")
                                if x in r}, flush=True)
    with open(os.path.join(C.HERE, "fit_results.json"), "w") as fh:
        json.dump(out, fh, indent=1)
    print("cutoffs", cuts)
    print("V2 pick", best)


if __name__ == "__main__":
    main()
