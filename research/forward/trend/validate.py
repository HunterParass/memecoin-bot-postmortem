"""Validation of read.py on past windows only (all before 2026-12-01). Writes validation.json.

read.py's data path and code must reproduce round6/trend's results.json for both registered rules on the source's
own periods: the latest 3 years (Dec 1 2023 - Nov 27 2026) and after publication (the 200-day line on SPY from Nov 15
1993; volatility targeting on QQQ from Jan 3 2017): growth, worst fall, Sharpe, time in, and both tests' P values.

  python -I validate.py --raw <scratch folder>
"""
import argparse
import datetime as dt
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
from read import RULES, asset, evaluate, fetch  # noqa: E402

SRC = HERE.parents[1] / "quant" / "round6" / "trend" / "results.json"
LABEL = {"MA": "n=200", "VOL": "window=21,target=0.1"}
PERIODS = {"last3": {"SPY": "2023-12-01", "QQQ": "2023-12-01"}, "after": {"SPY": "1993-11-15", "QQQ": "2017-01-03"}}
END = dt.date(2026, 11, 27)
KEYS_RULE = ("cagr", "max_dd", "sharpe", "time_in", "end_value_2000")
KEYS_TEST = ("dd_minus_hold", "P_boot_dd", "P_rand_dd", "P_dd", "sharpe_minus_hold", "P_boot_sharpe", "P_rand_sharpe")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", required=True)
    a = ap.parse_args()
    raw = Path(a.raw)
    fetch(raw, END, True)
    ref = json.loads(SRC.read_text())["stocks"]
    out, worst = {}, 0.0
    for name, (fam, params, t) in RULES.items():
        for per, starts in PERIODS.items():
            s = dt.date.fromisoformat(starts[t])
            x = evaluate(fam, params, asset(raw, t, END), s, END)
            r = ref[t][fam][LABEL[fam]][per]
            mine = {**{k: x["rule"][k] for k in KEYS_RULE}, **{k: x["tests"][k] for k in KEYS_TEST}}
            src = {**{k: r["rule"][k] for k in KEYS_RULE}, **{k: r["tests"][k] for k in KEYS_TEST}}
            diff = {k: abs(mine[k] - src[k]) for k in src}
            worst = max(worst, max(diff.values()))
            out[f"{name} {per}"] = {"window": [str(s), str(END)], "read_py": mine, "source": src,
                                    "max_abs_diff": max(diff.values())}
            print(name, per, "max abs diff", max(diff.values()), flush=True)
    out["max_abs_diff_all"] = worst
    (HERE / "validation.json").write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
