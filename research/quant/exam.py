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


def rows_of(name: str, disc: list[str], hold: list[str]) -> dict:
    """One agent's finalists and reference on the discovery and the holdout days (run in a process of its own:
    two agents' helper modules can share a name, e.g. features.py)."""
    out: dict = {"finalists": {}, "reference": {}}
    for k, fn in load_finalists(name).items():
        rd, ed = run(fn, disc)
        rh, eh = run(fn, hold)
        out["finalists"][k] = {"disc": rd, "hold": rh, "errors": ed + eh}
    for k, fn in load_finalists(name, "REFERENCE").items():
        out["reference"][k] = run(fn, hold)[0]
        break
    # an agent's worst-case pricing of its own finalists (same rule, conservative costs): scored, not counted
    out["conservative"] = {k: {"disc": run(fn, disc)[0], "hold": run(fn, hold)[0]}
                           for k, fn in load_finalists(name, "CONSERVATIVE").items()}
    return out


def look_view(rows: list[dict], book: dict, look: dict) -> list[dict]:
    """A filter's kept buys repriced at the bot's own look (ret_look): the rows whose ret is the book's own."""
    out = []
    for r in rows:
        key = (r["mint"], r["day"])
        if key in book and key in look and abs(r["ret"] - book[key]) < 1e-6:
            out.append({**r, "ret": look[key]})
    return out


N_TOTAL = 30   # EXAM_PLAN.md: the bar is 0.05 / 30 for every finalist of every round, fixed before round 1


def main(names: list[str]) -> int:
    import subprocess
    import tempfile
    from concurrent.futures import ThreadPoolExecutor

    picks = {}
    for x in names:                       # "agent" (all its finalists) or "agent:finalist"
        n, _, k = x.partition(":")
        picks.setdefault(n, set()).update({k} if k else set())
    names = list(picks)

    if not qlab.unlocked():
        raise SystemExit("the exam needs QLAB_FINAL_EXAM=1 (the lead session only, once)")
    if not (qlab.DATA / "outcomes_holdout.parquet").exists():
        print("building the outcomes on every day (the baseline's holdout)...", flush=True)
        print(qlab.build_outcomes(which="all"), flush=True)
    if not (qlab.DATA / "look_prices_holdout.parquet").exists():
        print("look prices on every day:", qlab.build_look_prices("all"), flush=True)
    qlab.days("holdout")               # the lock, before any agent runs
    allc = qlab.coins("all")
    el = allc[allc["eligible"]]
    book = {(m, d): r for m, d, r in zip(el["mint"], el["day"], el["ret"])}
    look = {(m, d): r for m, d, r in zip(el["mint"], el["day"], el["ret_look"]) if r == r}
    base_h = [{"day": d, "ret": r, "mint": m} for (m, d), r in book.items() if qlab.split_of(d) == "holdout"]
    base_look_h = look_view(base_h, book, look)
    base_e = qlab.evaluate(base_h)
    got = {}
    with tempfile.TemporaryDirectory() as tmp:
        def one(n):
            dst = Path(tmp) / f"{n}.json"
            r = subprocess.run([sys.executable, __file__, "--rows", n, str(dst)], cwd=HERE)
            if r.returncode or not dst.exists():
                print(f"{n}: its finalists didn't run (exit {r.returncode})", flush=True)
                return n, None
            return n, json.loads(dst.read_text())
        with ThreadPoolExecutor(3) as ex:
            for n, g in ex.map(one, names):
                if g is None:
                    continue
                if picks[n]:
                    g["finalists"] = {k: v for k, v in g["finalists"].items() if k in picks[n]}
                    g["conservative"] = {k: v for k, v in g.get("conservative", {}).items() if k in picks[n]}
                got[n] = g
    sat = N_TOTAL
    bar = 0.05 / sat
    out = {"sat": sat, "bar": bar, "baseline_holdout": base_e, "finalists": {}}
    print(qlab.report("BASELINE holdout", base_h), flush=True)
    print(qlab.report("BASELINE holdout at the look's fill", base_look_h), flush=True)
    for n, g in got.items():
        ref = next(iter(g["reference"].values()), None)
        if ref is not None:
            print(qlab.report(f"{n} REFERENCE holdout", ref), flush=True)
        for k, f in g["finalists"].items():
            rd, rh, errs = f["disc"], f["hold"], f["errors"]
            ed, eh = qlab.evaluate(rd), qlab.evaluate(rh)
            passed = bool(eh.get("n") and eh["p_mean_le_0"] < bar and eh["mean_wo_top1pct"] > 0
                          and eh["mean_wo_top1pct"] > base_e.get("mean_wo_top1pct", 0))
            rec = {"discovery": ed, "holdout": eh, "most_open": most_open(rd + rh), "errors": errs}
            print(f"\n{n}/{k} (at most {rec['most_open']} open at once"
                  f"{', ' + str(len(errs)) + ' day(s) failed' if errs else ''})", flush=True)
            print("  " + qlab.report("discovery", rd), flush=True)
            print("  " + qlab.report("HOLDOUT", rh, tried=sat), flush=True)
            lv = look_view(rh, book, look)
            if len(lv) >= 0.9 * len(rh) and rh:          # a filter: its buys are the book's own
                el_ = qlab.evaluate(lv)
                rec["holdout_look"] = el_
                passed = passed and el_["p_mean_le_0"] < bar and el_["mean_wo_top1pct"] > 0
                print("  " + qlab.report("HOLDOUT at the look's fill", lv, tried=sat), flush=True)
                pl = paired(lv, base_look_h)
                print(f"  against the baseline at the look's fill: {pl['d']:+.2f} a trade (90% {pl['lo']:+.2f} to "
                      f"{pl['hi']:+.2f})", flush=True)
                rec["vs_baseline_look"] = pl
            pb = paired(rh, base_h)
            if pb:
                print(f"  against the baseline on the holdout (same coins, skipped = 0): {pb['d']:+.2f} a trade "
                      f"(90% {pb['lo']:+.2f} to {pb['hi']:+.2f})", flush=True)
            rec["vs_baseline"] = pb
            if ref is not None:
                pr = paired(rh, ref)
                print(f"  against {n}'s own reference on the holdout: {pr['d']:+.2f} a trade (90% {pr['lo']:+.2f} "
                      f"to {pr['hi']:+.2f})", flush=True)
                rec["vs_reference"] = pr
            cons = g.get("conservative", {}).get(k)
            if cons:
                print("  " + qlab.report("discovery, conservative", cons["disc"]), flush=True)
                print("  " + qlab.report("HOLDOUT, conservative", cons["hold"], tried=sat), flush=True)
                rec["holdout_conservative"] = qlab.evaluate(cons["hold"])
            rec["passed"] = passed
            out["finalists"][f"{n}/{k}"] = rec
            print(f"  -> {'PASSED' if passed else 'failed'} the exam (bar P < {bar:.4f}, beat the baseline's "
                  f"{base_e.get('mean_wo_top1pct', 0):+.2f}% without its top 1%)", flush=True)
    stamp = time.strftime("%Y%m%d_%H%M", time.gmtime())
    (HERE / f"EXAM_RESULTS_{stamp}.json").write_text(json.dumps(out, indent=1, default=str))
    return 0


if __name__ == "__main__":
    if sys.argv[1:2] == ["--rows"]:
        name, dst = sys.argv[2], sys.argv[3]
        Path(dst).write_text(json.dumps(rows_of(name, qlab.days("discovery"), qlab.days("holdout")), default=str))
        sys.exit(0)
    sys.exit(main(sys.argv[1:]))
