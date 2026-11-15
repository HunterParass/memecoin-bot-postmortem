"""strat-curve's runner: every variant on every discovery day, a day in memory at a time.

  python research/quant/strat-curve/scurve_run.py --set base|late|late2|organic|checks [--days N] [--only REGEX]

Writes cache/rows_<variant>.pkl (the trades) and prints the report lines: the whole of discovery, the tuning weeks
(to Aug 30) and the check weeks (Aug 31 on), the most positions open at once, and the result with the bot's 2 slots.
"""

from __future__ import annotations

import argparse
import collections
import math
import pickle
import re
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))

import qlab  # noqa: E402
import scurve_sim as sim  # noqa: E402
import scurve_entries as S  # noqa: E402
from scurve_sim import Exit  # noqa: E402

TUNE_TO = "2026-08-31"     # tuning weeks: discovery days before this; check weeks: this day on


def run_coin(fn, c) -> tuple[list[dict], collections.Counter]:
    rows, skips = [], collections.Counter()
    for pos in fn(c):
        if pos is None:
            continue
        if isinstance(pos, dict):
            t = pos
        else:
            dec, ex, tag, size = pos
            qlab.check_entry({"mint": c.mint, "seen_ts": c.seen}, dec)
            if sim.hour(dec) in sim.NIGHT:
                skips["night"] += 1
                continue
            if sim.race(c, dec):
                skips["race"] += 1
                continue
            t = sim.trade(c, dec, ex, tag, size)
        if t is None:
            continue
        if "skip" in t:
            skips[t["skip"]] += 1
            continue
        qlab.check_entry({"mint": c.mint, "seen_ts": c.seen}, t["entry_ts"] - sim.LAT)
        rows.append(t)
    return rows, skips


def max_open(rows: list[dict]) -> int:
    ev = sorted([(r["entry_ts"], 1) for r in rows] + [(r["exit_ts"], -1) for r in rows], key=lambda x: (x[0], x[1]))
    n = best = 0
    for _, d in ev:
        n += d
        best = max(best, n)
    return best


def slots(rows: list[dict], k: int = 2) -> list[dict]:
    """The trades a bot with `k` slots takes (in entry order; a slot frees at the exit)."""
    out, open_ = [], []
    for r in sorted(rows, key=lambda r: r["entry_ts"]):
        open_ = [x for x in open_ if x > r["entry_ts"]]
        if len(open_) < k:
            out.append(r)
            open_.append(r["exit_ts"])
    return out


def lines(name: str, rows: list[dict], tried: int, base_n: int | None = None) -> list[str]:
    out = [qlab.report(name, rows, tried)]
    if not rows:
        return out
    tune = [r for r in rows if r["day"] < TUNE_TO]
    chk = [r for r in rows if r["day"] >= TUNE_TO]
    e1, e2 = qlab.evaluate(tune), qlab.evaluate(chk)
    s2 = slots(rows)
    e3 = qlab.evaluate(s2)
    whys = collections.Counter(r.get("why") for r in rows)
    keep = f", {len(rows) / base_n:.0%} of the rule's buys" if base_n else ""
    out.append(f"    tune {e1.get('n', 0)} {e1.get('mean', math.nan):+.2f}% (wo top1% "
               f"{e1.get('mean_wo_top1pct', math.nan):+.2f}) | check {e2.get('n', 0)} {e2.get('mean', math.nan):+.2f}% "
               f"(wo top1% {e2.get('mean_wo_top1pct', math.nan):+.2f}) | max open {max_open(rows)}, 2 slots: "
               f"{e3['n']} {e3['mean']:+.2f}%{keep} | exits {dict(whys)}")
    return out


def variants() -> dict:
    """name -> (fn, counts toward tried). Grown by hand as the round goes; every entry here was run."""
    V = {}
    V["rule_bot"] = (S.rule_bot, False)
    V["rule_mine"] = (S.rule_mine, False)
    return V


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=0)
    ap.add_argument("--only", default="")
    ap.add_argument("--no-cache", action="store_true")
    ap.add_argument("--set", default="base")
    a = ap.parse_args(argv)
    ds = qlab.days()
    if a.days:
        ds = ds[:a.days]
    import scurve_variants as VV
    V = VV.get(a.set)
    if a.only:
        V = {k: v for k, v in V.items() if re.search(a.only, k)}
    rows = {k: [] for k in V}
    skips = {k: collections.Counter() for k in V}
    t0 = time.time()
    for d in ds:
        cs = sim.load_day(qlab, d, use_cache=not a.no_cache, wallets=a.set in VV.NEEDS_WALLETS)
        for k, (fn, _) in V.items():
            for c in cs:
                r, s = run_coin(fn, c)
                rows[k] += r
                skips[k] += s
        print(f"{d}: {len(cs)} coins ({time.time() - t0:.0f} s)", file=sys.stderr, flush=True)
    base = qlab.baseline()
    base = [r for r in base if r["day"] in set(ds)]
    tried = VV.TRIED
    print(qlab.report("baseline (today's rule, qlab)", base, 1))
    for k, (fn, counts) in V.items():
        for ln in lines(k, rows[k], tried, len(base)):
            print(ln)
        if skips[k]:
            print(f"    skipped: {dict(skips[k])}")
        (sim.CACHE / f"rows_{a.set}_{k}.pkl").write_bytes(pickle.dumps(rows[k]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
