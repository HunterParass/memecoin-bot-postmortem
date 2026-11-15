"""The quant round's final exam (Ideas #404): every agent's frozen finalists on the holdout days (2026-09-14 on), once,
by the lead session. Run with QLAB_FINAL_EXAM=1 and only after each finalists.py has been read for leaks.

  QLAB_FINAL_EXAM=1 python research/quant/exam.py filter-tape strat-pool ...    # the agents' folder names

Per finalist: its discovery score again (it must match what the agent reported), its holdout score, the baseline's
holdout score beside it, the most positions it held at once, and the verdict. The bar on the holdout is the day
bootstrap's P(mean <= 0) under 0.05 / (the number of finalists sat), with the mean without the top 1% above zero and
above the baseline's.
"""

from __future__ import annotations

import importlib.util
import json
import sys
import time
import traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import qlab  # noqa: E402


def load_finalists(name: str, what: str = "FINALISTS") -> dict:
    path = HERE / name / "finalists.py"
    spec = importlib.util.spec_from_file_location(f"finalists_{name.replace('-', '_')}", path)
    mod = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(path.parent))
    try:
        spec.loader.exec_module(mod)
    finally:
        sys.path.remove(str(path.parent))
    return dict(getattr(mod, what, {}))


def run(fn, days: list[str]) -> tuple[list[dict], list[str]]:
    rows, errors = [], []
    for d in days:
        try:
            for t in fn(qlab, d) or []:
                if not all(k in t for k in ("mint", "entry_ts", "ret")):
                    raise ValueError(f"a trade without mint/entry_ts/ret: {t}")
                size = float(t.get("size", 1.0))
                rows.append({**t, "day": t.get("day") or d, "ret": float(t["ret"]) * size, "size": size})
        except Exception as exc:                       # one bad day is reported, not fatal
            errors.append(f"{d}: {type(exc).__name__}: {exc}")
            traceback.print_exc(limit=3)
    return rows, errors


def paired(rows: list[dict], ref: list[dict], boot: int = 2000) -> dict:
    """The finalist against a reference on the same coins (mint and day): the mean difference a trade and a 90%
    interval resampling whole days. A finalist that drops coins (a filter) is compared on what it kept and on
    every reference trade (its skipped ones count 0)."""
    import random

    mine = {(r["mint"], r["day"]): r["ret"] for r in rows}
    by_day: dict[str, list[float]] = {}
    for r in ref:
        by_day.setdefault(r["day"], []).append(mine.get((r["mint"], r["day"]), 0.0) - r["ret"])
    if not by_day:
        return {}
    keys = sorted(by_day)
    flat = [x for k in keys for x in by_day[k]]
    rng = random.Random(7)
    means = sorted(sum(xs) / len(xs) for xs in (
        [x for _ in keys for x in by_day[keys[rng.randrange(len(keys))]]] for _ in range(boot)))
    return {"d": sum(flat) / len(flat), "lo": means[int(0.05 * boot)], "hi": means[int(0.95 * boot)]}


def most_open(rows: list[dict]) -> int:
    ev = []
    for r in rows:
        if r.get("exit_ts") is None:
            continue
        ev += [(float(r["entry_ts"]), 1), (float(r["exit_ts"]), -1)]
    n = top = 0
    for _, step in sorted(ev, key=lambda e: (e[0], e[1])):
        n += step
        top = max(top, n)
    return top


def main(names: list[str]) -> int:
    if not qlab.unlocked():
        raise SystemExit("the exam needs QLAB_FINAL_EXAM=1 (the lead session only, once)")
    if not (qlab.DATA / "outcomes_holdout.parquet").exists():
        print("building the outcomes on every day (the baseline's holdout)...", flush=True)
        print(qlab.build_outcomes(which="all"), flush=True)
    disc, hold = qlab.days("discovery"), qlab.days("holdout")
    base_h = [r for r in qlab.baseline("all") if qlab.split_of(r["day"]) == "holdout"]
    base_e = qlab.evaluate(base_h)
    finalists = {(n, k): f for n in names for k, f in load_finalists(n).items()}
    refs = {n: load_finalists(n, "REFERENCE") for n in names}
    ref_rows: dict = {}
    for n, rs in refs.items():
        for k, fn in rs.items():         # an agent's own yardstick (today's rule on its simulator), holdout
            ref_rows[n] = run(fn, hold)[0]
            print(qlab.report(f"{n} REFERENCE {k} holdout", ref_rows[n]), flush=True)
            break
    sat = max(1, len(finalists))
    bar = 0.05 / sat
    out = {"sat": sat, "bar": bar, "baseline_holdout": base_e, "finalists": {}}
    print(qlab.report("BASELINE holdout", base_h), flush=True)
    for (n, k), fn in finalists.items():
        t0 = time.time()
        rd, err_d = run(fn, disc)
        rh, err_h = run(fn, hold)
        ed, eh = qlab.evaluate(rd), qlab.evaluate(rh)
        passed = bool(eh.get("n") and eh["p_mean_le_0"] < bar and eh["mean_wo_top1pct"] > 0
                      and eh["mean_wo_top1pct"] > base_e.get("mean_wo_top1pct", 0))
        out["finalists"][f"{n}/{k}"] = {"discovery": ed, "holdout": eh, "most_open": most_open(rd + rh),
                                       "errors": err_d + err_h, "passed": passed}
        print(f"\n{n}/{k} ({time.time() - t0:.0f} s, at most {most_open(rd + rh)} open at once"
              f"{', ' + str(len(err_d + err_h)) + ' day(s) failed' if err_d or err_h else ''})", flush=True)
        print("  " + qlab.report("discovery", rd), flush=True)
        print("  " + qlab.report("HOLDOUT", rh, tried=sat), flush=True)
        pb = paired(rh, base_h)
        if pb:
            print(f"  against the baseline on the holdout (same coins, skipped = 0): {pb['d']:+.2f} a trade "
                  f"(90% {pb['lo']:+.2f} to {pb['hi']:+.2f})", flush=True)
        if n in ref_rows:
            pr = paired(rh, ref_rows[n])
            print(f"  against {n}'s own reference on the holdout: {pr['d']:+.2f} a trade (90% {pr['lo']:+.2f} to "
                  f"{pr['hi']:+.2f})", flush=True)
            out["finalists"][f"{n}/{k}"]["vs_reference"] = pr
        out["finalists"][f"{n}/{k}"]["vs_baseline"] = pb
        print(f"  -> {'PASSED' if passed else 'failed'} the exam (bar P < {bar:.4f}, beat the baseline's "
              f"{base_e.get('mean_wo_top1pct', 0):+.2f}% without its top 1%)", flush=True)
    (HERE / "EXAM_RESULTS.json").write_text(json.dumps(out, indent=1, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
