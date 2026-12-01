"""Descriptive add-on written AFTER the scored run (no verdict): the same relation report as the fit period, on the
scored weeks, to show whether the fit-period pattern held.

  python -I extra.py      -> results_extra.json
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I leaves the script's folder off the path
import study  # noqa: E402
from common import HERE, dump  # noqa: E402


def main():
    P = study.load_panel()
    ts = P["decs"].index(study.SCORE_START)
    sl = slice(ts, len(P["decs"]))
    dump({"note": "Written after the scored run; descriptive only.", "scored_weeks": [P["decs"][ts], P["decs"][-1]],
          "relation": study.relation(P, sl)}, HERE / "results_extra.json")
    print("results_extra.json written")


if __name__ == "__main__":
    main()
