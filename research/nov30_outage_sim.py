"""What the Nov 21-26 scoring outage does to certification test 3 and the warning, mechanically (Nov 26). F ONLY.

The playbook's own simulation (research/decision_playbook_nov15.py `cert`: tail_study's LOOK model fitted on F, each
day admitted as certify.cohorts admits it, at the book's costs), with the days the bot wrote while the shadow book
scored nothing replaced by what the ledger writes then: every look buy unscored, so the day admits buys at -reserve
each while its 8-stake budget lasts (7 buys, -7 x reserve stakes; the rest turned away), whatever the coins did.
No journal, report or result from Oct 17 on is read: the dark days' values follow from the code alone.

  python research/nov30_outage_sim.py            # ~1.5 min
  python research/nov30_outage_sim.py --quick    # smaller libraries, for a look

Scenarios: "as registered, no outage" (what the playbook assumed); "dark Nov 22-25" (4 days), "dark Nov 21-25" (5) and
"dark Nov 21-26" (6), as written; "void Nov 21-25/26" (the draft amendment in research/NOV30_READINESS.md: those days
count no buys and no result). Test 3's day 0 is Nov 2, so Nov 21 is day index 19.

RESULTS (Nov 26, seed 1126; noise ~1-3 points). A dark day is 7 buys at -7.033 stakes (reserve 1.0046). 61 buys a day,
GO by Jan 31, as registered / dark Nov 21-25 / dark Nov 21-26 / void Nov 21-26: +6% 21 / 5 / 3 / 18%, +8% 59 / 28 / 23
/ 54%, +10% 89 / 66 / 59 / 86%; at 0% and -2% never in any. GO by Nov 30 at +10%: 8.4 / 0.5 / 0.5 / 2.7%. Under the
October forecast GO by Jan 31 11.5 / 6.4 / 5.6 / 10.7% (44 a day: 7.2 / 3.1 / 2.5 / 6.6%); the warning by Jan 31 18.0 /
17.5 / 17.4 / 16.8%, its false alarm at +3% 1.5 / 1.6 / 1.6 / 1.4%.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "research"))

import decision_playbook_nov15 as pb  # noqa: E402

from memebot.strategy import certify  # noqa: E402

NOV21 = 19                       # day index of Nov 21 in test 3 (day 0 = Nov 2)
GO_DAYS = {"Nov 30": 28, "Dec 15": 43, "Jan 1": 60, "Jan 31": 90}
WARN_DAYS = {"Dec 31": 59, "Jan 31": 90}
SHOWN = (-2.0, 0.0, 3.0, 6.0, 8.0, 10.0, 12.0)   # the edges printed row by row (all of pb.EDGES go into the forecast)


def dark_cap(res: float, cap: float = certify.STAKE_CAP) -> int:
    """How many unscored buys a day admits before its loss budget turns the rest away (certify.cohorts)."""
    k = 0
    while 0.0 - (k + 1) * res >= -cap:
        k += 1
    return k


def scenario(S, N, RAW, days: range, res: float, mode: str):
    """(S, N, RAW for the warning) with `days` written dark ("dark") or left out ("void")."""
    S, N, W_S, W_RAW = S.copy(), N.copy(), S.copy(), RAW.copy()
    k = dark_cap(res)
    for d in days:
        if mode == "dark":
            n = np.minimum(RAW[:, d], k)
            S[:, d], N[:, d] = -n * res, n
            # the warning (W1): an unscored buy counts 0 and leaves the offered count; the buys the budget turned
            # away stay offered (n + capped - unresolved = RAW - n)
            W_S[:, d], W_RAW[:, d] = 0.0, RAW[:, d] - n
        else:   # void: no buys, no result, in the certification and in the warning
            S[:, d], N[:, d], W_S[:, d], W_RAW[:, d] = 0.0, 0, 0.0, 0
    return S, N, W_S, W_RAW


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--quick", action="store_true")
    a = ap.parse_args(argv)
    lib_days, tests = (6_000, 2_000) if a.quick else (60_000, 10_000)
    rng, model, c0, real, res = pb.world(1126)
    k = dark_cap(res)
    print(f"reserve {res:.4f} stakes: a dark day writes {k} buys at {-k * res:+.3f} stakes, the rest turned away")
    cases = [("as registered, no outage", None, None), ("dark Nov 22-25", range(NOV21 + 1, NOV21 + 5), "dark"),
             ("dark Nov 21-25", range(NOV21, NOV21 + 5), "dark"), ("dark Nov 21-26", range(NOV21, NOV21 + 6), "dark"),
             ("void Nov 21-25", range(NOV21, NOV21 + 5), "void"), ("void Nov 21-26", range(NOV21, NOV21 + 6), "void")]
    for per_day in (44.0, pb.CHAIN_RATE):
        print(f"\n=== {per_day:.0f} offered buys a day; {tests} tests, libraries of {lib_days} days")
        got: dict[str, dict[float, dict[str, float]]] = {name: {} for name, _, _ in cases}
        for e in pb.EDGES:
            lib = pb.library(model, e, rng, c0, real, res, per_day, lib_days)
            S0, N0, RAW0 = pb.draw_paths(lib, rng, tests)
            if e in SHOWN:
                print(f"  {e:+5.1f}% a buy audited:")
            for name, days, mode in cases:
                if days is None:
                    S, N, WS, WRAW = S0, N0, S0, RAW0
                else:
                    S, N, WS, WRAW = scenario(S0, N0, RAW0, days, res, mode)
                go3, wf = pb.go_first(S, N, 3), pb.warn_first(WS, WRAW)
                got[name][e] = {**{f"go {d}": float(np.mean(go3 <= i)) for d, i in GO_DAYS.items()},
                                **{f"warn {d}": float(np.mean(wf < i)) for d, i in WARN_DAYS.items()}}
                if e in SHOWN:
                    print(f"    {name:<26} GO by " + ", ".join(f"{d} {got[name][e]['go ' + d]:6.1%}" for d in GO_DAYS)
                          + "; warning by " + ", ".join(f"{d} {got[name][e]['warn ' + d]:5.1%}" for d in WARN_DAYS),
                          flush=True)
        # the playbook's October forecast (research/EDGE_TEST.md, set before any hidden day) over the same grid
        es = np.array(pb.EDGES)
        w = np.exp(-0.5 * ((es - pb.PRIOR_MU) / pb.PRIOR_SD) ** 2)
        w /= w.sum()
        print("  under the October forecast (+2.8% a buy, spread 4.9):")
        for name, _, _ in cases:
            print(f"    {name:<26} GO by " + ", ".join(
                f"{d} {np.dot(w, [got[name][e]['go ' + d] for e in pb.EDGES]):5.1%}" for d in GO_DAYS)
                + "; warning by " + ", ".join(
                f"{d} {np.dot(w, [got[name][e]['warn ' + d] for e in pb.EDGES]):5.1%}" for d in WARN_DAYS))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
