"""The fit period (PLAN.md section 6): events with entry 2005-2016, exits cut at 2016-12-30. Chooses the entry-discount
filter X by R4's mean net excess over the basket and writes it to frozen.json, with every rule's fit results in
fit_results.json. No test-period event return is computed.

Usage: python -I -B fit.py <scratch-root>
"""
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import study  # noqa: E402

TIE = 0.0025


def main(root):
    dd = study.Days(root)
    events = study.load_events()
    excl = study.exclusion(dd, events)
    res = {"period": study.FIT, "by_X": {}, "run_at": study.now()}
    for X in study.X_CHOICES:
        key = "none" if X is None else str(X)
        res["by_X"][key] = {}
        for nm, types in study.RULES.items():
            trades, drop, jcut = study.build_trades(dd, events, types, study.FIT, X)
            stats, rows = study.score(dd, trades, excl, study.FIT, X, jcut)
            res["by_X"][key][nm] = {"stats": stats, "dropped": drop}
            print(key, nm, {k: (round(v, 4) if isinstance(v, float) else v) for k, v in stats.items()}, flush=True)
    score = {k: v["R4_pooled"]["stats"].get("mean_e", float("-inf")) for k, v in res["by_X"].items()}
    best = max(score.values())
    chosen = next(k for k in ("none", "-0.03", "-0.06") if score[k] >= best - TIE)
    res["chosen_X"] = chosen
    res["score_R4_mean_e"] = score
    study.dump(res, "fit_results.json")
    fz = {"X": None if chosen == "none" else float(chosen), "chosen_at": study.now(),
          "note": "Entry-discount filter chosen on fit-period events (entries 2005-2016) by R4's mean net excess over "
                  "the basket; a value within 0.25 points of the best loses to a looser one. Frozen before any "
                  "test-period event return was computed."}
    study.dump(fz, "frozen.json")
    print("chosen X:", chosen, score)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
