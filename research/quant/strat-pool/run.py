"""Score strat-pool's variants on discovery: every variant on all days, the earlier half (choose) and the later half
(check), with qlab.report's line, the share of buys, the most positions open at once and the walk-forward split.

  python research/quant/strat-pool/run.py [--only PREFIX ...] [--days N] [--tried N]

Writes cache/<dataset>/trades_<variant>.pkl and scores.json; prints the lines. `tried` defaults to the cumulative count
in cache/<dataset>/tried.json (every variant ever scored here, R0 excluded).
"""

from __future__ import annotations

import argparse
import json
import pickle
import re
import statistics
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import poolsim as ps  # noqa: E402
import qlab  # noqa: E402

OUT = ps.CACHE / Path(str(qlab.DATA)).name     # per dataset: synthetic runs never mix with the real ones
TRIED = OUT / "tried.json"


def slug(s: str) -> str:
    return re.sub(r"[^A-Za-z0-9.+<>=_-]+", "_", s)[:120]


def tried_names() -> set:
    return set(json.loads(TRIED.read_text())) if TRIED.exists() else set()


def add_tried(names) -> int:
    s = tried_names() | {n for n in names if not n.startswith("R0")}
    OUT.mkdir(parents=True, exist_ok=True)
    TRIED.write_text(json.dumps(sorted(s), indent=0))
    return len(s)


def run(variants: dict, ds: list[str], log=print) -> dict:
    trades = {k: [] for k in variants}
    t0 = time.time()
    for i, d in enumerate(ds):
        coins = ps.load_day(d)
        for k, fn in variants.items():
            trades[k] += fn(coins)
        if log and (i % 5 == 4 or i == len(ds) - 1):
            log(f"  {i + 1}/{len(ds)} days, {time.time() - t0:.0f} s")
    return trades


def summarize(name: str, rows: list[dict], train: set, test: set, tried: int, n_base: int) -> dict:
    rows = [dict(r, ret=r["ret"] * r.get("size", 1.0)) for r in rows]   # as the exam scores them (stakes)
    a = [r for r in rows if r["day"] in train]
    b = [r for r in rows if r["day"] in test]
    e = qlab.evaluate(rows, boot=1000) if rows else {"n": 0}
    out = {"name": name, "line": qlab.report(name, rows, tried), "n": len(rows),
           "share_of_base": len(rows) / max(1, n_base), "max_open": ps.concurrency(rows) if rows else 0}
    for tag, part in (("train", a), ("test", b)):
        if part:
            ev = qlab.evaluate(part, boot=500)
            out[tag] = {k: round(ev[k], 3) for k in ("n", "mean", "median", "mean_wo_top1pct", "lo90", "hi90",
                                                       "p_mean_le_0")}
        else:
            out[tag] = {"n": 0}
    if rows:
        out["all"] = {k: round(e[k], 3) for k in ("n", "mean", "median", "mean_wo_top1pct", "lo90", "hi90",
                                                  "p_mean_le_0", "weeks_up", "weeks")}
        out["week_means"] = e["week_means"]
        out["grad_share"] = round(statistics.mean(r["grad"] for r in rows), 3)
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", nargs="*", default=None, help="variant name prefixes")
    ap.add_argument("--days", type=int, default=0, help="first N discovery days only (a smoke run)")
    ap.add_argument("--tried", type=int, default=0)
    ap.add_argument("--no-count", action="store_true", help="don't add these to the tried count (re-runs)")
    a = ap.parse_args(argv)
    import families

    V = families.registry()
    if a.only:
        V = {k: v for k, v in V.items() if any(k.startswith(p) for p in a.only)}
    ds = qlab.days("discovery")
    if a.days:
        ds = ds[:a.days]
    train, test = ps.split_days(ds)
    print(f"{len(ds)} days ({ds[0]}..{ds[-1]}); choose on {len(train)} ({train[0] if train else '-'}..), "
          f"check on {len(test)}; {len(V)} variants", flush=True)
    trades = run(V, ds)
    n_tried = a.tried or (len(tried_names() | set(V)) if a.no_count else add_tried(V))
    base = [r for r in qlab.baseline() if r["day"] in set(ds)]
    OUT.mkdir(parents=True, exist_ok=True)
    scores = json.loads((OUT / "scores.json").read_text()) if (OUT / "scores.json").exists() else {}
    print(qlab.report("BASELINE today's rule (eligible)", base, 1))
    for k, rows in trades.items():
        (OUT / f"trades_{slug(k)}.pkl").write_bytes(pickle.dumps(rows))
        s = summarize(k, rows, set(train), set(test), n_tried, len(base))
        scores[k] = s
        tr, te = s.get("train", {}), s.get("test", {})
        print(f"{s['line']}\n    share {s['share_of_base']:.2f} of baseline buys, max open {s['max_open']}, "
              f"graduated {s.get('grad_share', 0):.2f}; train mean {tr.get('mean', float('nan')):+.2f} "
              f"(n {tr.get('n', 0)}), test mean {te.get('mean', float('nan')):+.2f} (n {te.get('n', 0)})",
              flush=True)
        if k.startswith("R0") and rows:
            pair = [(r["ret"], r["ret_book"]) for r in rows if r.get("ret_book") is not None
                    and r["ret_book"] == r["ret_book"]]
            if pair:
                diffs = [x - y for x, y in pair]
                print(f"    R0 check vs outcomes ret: {len(pair)} paired, mean diff {statistics.mean(diffs):+.2f}, "
                      f"median {statistics.median(diffs):+.2f}, |diff|<1 on "
                      f"{sum(abs(d) < 1 for d in diffs) / len(diffs):.0%}")
    (OUT / "scores.json").write_text(json.dumps(scores, indent=1, default=float))
    print(f"tried so far: {n_tried}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
