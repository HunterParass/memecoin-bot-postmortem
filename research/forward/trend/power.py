"""Power of the TREND bar from history (no new download: the folder validate.py filled): for each rule and each
window length L (3, 4, 5, 7, 10, 15 years), every window starting on a quarter's first trading day inside the
rule's history (SPY from Nov 1993; QQQ from 1999, which for volatility targeting includes years before its 2016
publication: optimistic), run through read.py's evaluate() with fewer resamples. The share of windows that pass
the registered bar (P_dd < 0.025) is the power "if the next years look like a random stretch of the past"; windows
overlap, so it is a guide. Writes power.json.

  python -I power.py --raw <the folder validate.py downloaded into> [--b 300]
"""
import argparse
import datetime as dt
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
from read import RULES, asset, evaluate  # noqa: E402

END = dt.date(2026, 11, 27)
FIRST = {"SPY": dt.date(1994, 1, 1), "QQQ": dt.date(1999, 7, 1)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", required=True)
    ap.add_argument("--b", type=int, default=300)
    a = ap.parse_args()
    raw = Path(a.raw)
    out = {"note": "share of past windows (quarterly starts) passing P_dd < 0.025 with fewer resamples", "b": a.b}
    for name, (fam, params, t) in RULES.items():
        ast = asset(raw, t, END)
        out[name] = {}
        for L in (3, 4, 5, 7, 10, 15):
            rows = []
            s = FIRST[t]
            while dt.date(s.year + L, s.month, s.day) <= END:
                e = dt.date(s.year + L, s.month, s.day) - dt.timedelta(days=1)
                x = evaluate(fam, params, ast, s, e, b=a.b)
                rows.append({"start": str(s), "passes": x["passes"], "P_dd": round(x["tests"]["P_dd"], 4),
                             "dd_rule": round(x["rule"]["max_dd"], 4), "dd_hold": round(x["hold"]["max_dd"], 4)})
                s = dt.date(s.year + (s.month + 2) // 12, (s.month + 2) % 12 + 1, 1)
            share = sum(r["passes"] for r in rows) / len(rows)
            deep = [r for r in rows if r["dd_hold"] <= -0.25]
            out[name][f"{L}y"] = {"windows": len(rows), "pass_share": round(share, 3),
                                  "windows_with_a_25pct_fall_in_holding": len(deep),
                                  "pass_share_given_such_a_fall": round(sum(r["passes"] for r in deep) / len(deep), 3)
                                  if deep else None, "rows": rows}
            print(name, L, "years:", len(rows), "windows, pass share", round(share, 3), "| with a 25% fall:",
                  len(deep), flush=True)
    (HERE / "power.json").write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
