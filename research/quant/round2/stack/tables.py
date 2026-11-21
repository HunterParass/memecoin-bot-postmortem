"""r2-stack: RESULTS.md's tables from cache/wf_results.json (every variant scored), cache/late.csv (late.py) and
r2-live's direction check on F.

    python tables.py > cache/tables.md
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import stack as S  # noqa: E402

# r2-live's direction check on F's own buys (Sep 25 - Oct 6, the survivors at r2-stack's decision features):
# QF, KS, SS go the wrong way; TQ agrees on graduation only (its return lift is negative); CF agrees; ML neutral
F_DIR = {"QF": "wrong", "KS": "wrong", "SS": "wrong", "TQ": "grad only", "CF": "agrees", "ML": "neutral"}
LATE: dict = {}


def used_of(name: str) -> set:
    kind, arg, mode = S.variants()[name]
    if kind in ("single", "tuned"):
        return {arg}
    if kind in ("or", "greedy", "joint"):
        return set(arg)
    if kind == "vote":
        return set(arg[1])
    return set(arg[2])


def f_status(name: str) -> str:
    u = used_of(name)
    bad = sorted(x for x in u if F_DIR[x] == "wrong")
    if bad:
        return "fails (" + ",".join(bad) + ")"
    part = sorted(x for x in u if F_DIR[x] in ("grad only", "neutral"))
    return "partial (" + ",".join(part) + ")" if part else "agrees"


def row(s: dict) -> str:
    L, Lk = s["ret"], s["ret_look"]
    by = " ".join(f"{v:+.1f}" for v in L["by_fold"].values())
    bar = "yes" if s["bar_ok_wo_null"] else "no"
    late = LATE.get(s["name"], float("nan"))
    return (f"| {s['name']} | {100 * s['kept_share']:.0f}% | {L['lift']:+.2f} ({L['lo90']:+.2f} to {L['hi90']:+.2f}) | "
            f"{Lk['lift']:+.2f} ({Lk['lo90']:+.2f} to {Lk['hi90']:+.2f}) | {L['folds_pos']}/{Lk['folds_pos']} | "
            f"{L['kept_mean']:+.2f} / {Lk['kept_mean']:+.2f} | {by} | {late:+.2f} | {bar} | {f_status(s['name'])} |")


def main():
    res = json.loads((S.CACHE / "wf_results.json").read_text())
    lt = pd.read_csv(S.CACHE / "late.csv")
    LATE.update(dict(zip(lt["variant"], lt["lift Sep25-Oct6"])))
    head = ("| variant | kept | lift ret (90%) | lift ret_look (90%) | folds + (ret/look) | kept mean ret / look | "
            "lift by fold (ret), Aug 17 .. Oct 5 | lift Sep 25 - Oct 6 | numbers w/o null | F direction |\n"
            "|---|---|---|---|---|---|---|---|---|---|")
    V = S.variants()
    groups = [("Singles, round 1's own cuts", [n for n in res if V[n][0] == "single"]),
              ("Singles, cuts re-chosen each fold", [n for n in res if n.endswith("_tuned")]),
              ("Combinations, cuts re-chosen each fold (headline)",
               [n for n in res if V[n][0] not in ("single", "tuned") and not n.endswith("@fixed")]),
              ("Combinations on round 1's own cuts (@fixed)", [n for n in res if n.endswith("@fixed")])]
    for title, names in groups:
        print(f"\n### {title}\n")
        print(head)
        for n in names:
            print(row(res[n]))
    print("\n### Paired gain (the first bar's measure; footnote only)\n")
    print("| variant | paired gain ret | paired gain ret_look |\n|---|---|---|")
    for n in ("QF", "QF_tuned", "TQ_tuned", "CF", "QF|TQ", "TQ|CF@fixed", "vote_k_F", "OR_greedy_F", "QF|TQ@fixed"):
        s = res[n]
        print(f"| {n} | {s['ret']['paired_gain']:+.2f} | {s['ret_look']['paired_gain']:+.2f} |")
    print(f"\nvariants scored: {len(res)}")
    print("\n### Stability: each fold's choice\n")
    for n in ("QF_tuned", "TQ_tuned", "CF_tuned", "ML_tuned", "OR_greedy_F", "vote_k_F", "OR3_joint",
              "logit_grad_F_skip30"):
        ch = res[n].get("choice")
        if ch:
            parts = []
            for w, v in ch.items():
                if isinstance(v, dict):
                    v = ", ".join(f"{k} {x:+.2f}" for k, x in v.items())
                parts.append(f"{w[5:]}: {v}")
            print(f"- **{n}**: " + "; ".join(parts))


if __name__ == "__main__":
    main()
