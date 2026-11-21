"""The round's bar (EXITS_ROUND2.md), x-audit's own code: a candidate's rows against a reference's on the same buys.

- Folds: the 8 ISO weeks Aug 17 - Oct 5 (Monday starts). Only those weeks count (Aug 10-16 is training only).
- Paired gain: candidate ret x size minus reference ret x size (stakes a buy) on every buy both price; a buy only one
  side prices is reported, never dropped silently.
- 90% interval: whole days resampled (2,000 draws).
- Without the top 1%: the gain with the 1% of buys with the best candidate result removed (both sides), and with the
  1% of the best paired differences removed.
"""

from __future__ import annotations

import random
import statistics
from datetime import datetime, timedelta

FOLDS = ["2026-08-17", "2026-08-24", "2026-08-31", "2026-09-07", "2026-09-14", "2026-09-21", "2026-09-28",
         "2026-10-05"]


def week_of(day: str) -> str:
    d = datetime.strptime(day, "%Y-%m-%d")
    return (d - timedelta(days=d.weekday())).strftime("%Y-%m-%d")


def stake(r):
    return r["ret"] * r.get("size", 1.0)


def paired(cand, ref, boot=2000, seed=5, oos_only=True):
    a = {r["mint"]: r for r in cand}
    b = {r["mint"]: r for r in ref}
    if oos_only:
        a = {m: r for m, r in a.items() if week_of(r["day"]) in FOLDS}
        b = {m: r for m, r in b.items() if week_of(r["day"]) in FOLDS}
    both = sorted(set(a) & set(b))
    only_a, only_b = sorted(set(a) - set(b)), sorted(set(b) - set(a))
    diffs = [(a[m]["day"], stake(a[m]) - stake(b[m]), stake(a[m]), m) for m in both]
    if not diffs:
        return {"n": 0}
    by: dict = {}
    for d, x, _, _ in diffs:
        by.setdefault(d, []).append(x)
    keys = sorted(by)
    rng = random.Random(seed)
    means = []
    for _ in range(boot):
        f = [x for _ in keys for x in by[keys[rng.randrange(len(keys))]]]
        means.append(sum(f) / len(f))
    means.sort()
    wk: dict = {}
    for d, x, _, _ in diffs:
        wk.setdefault(week_of(d), []).append(x)
    k = max(1, len(diffs) // 100)
    top_c = {m for _, _, _, m in sorted(diffs, key=lambda z: -z[2])[:k]}
    wo_c = [x for _, x, _, m in diffs if m not in top_c]
    wo_d = sorted(x for _, x, _, _ in diffs)[:-k]
    return {"n": len(diffs), "only_cand": len(only_a), "only_ref": len(only_b),
            "gain": statistics.mean(x for _, x, _, _ in diffs), "lo": means[int(0.05 * boot)],
            "hi": means[int(0.95 * boot)], "p_le0": sum(m <= 0 for m in means) / boot,
            "folds": {w: round(statistics.mean(v), 2) for w, v in sorted(wk.items())},
            "folds_up": sum(statistics.mean(v) > 0 for v in wk.values()),
            "wo_top1_cand": statistics.mean(wo_c), "wo_top1_diff": statistics.mean(wo_d),
            "cand_mean": statistics.mean(stake(a[m]) for m in both),
            "ref_mean": statistics.mean(stake(b[m]) for m in both),
            "share_changed": sum(abs(x) > 1e-9 for _, x, _, _ in diffs) / len(diffs)}


def line(name, p, tried=1):
    if not p.get("n"):
        return f"{name}: nothing paired"
    ok = (p["gain"] >= 1.0 and p["lo"] > 0 and p["folds_up"] >= 6 and p["wo_top1_cand"] > 0
          and p["wo_top1_diff"] > 0)
    return (f"{name}: n {p['n']} (only cand {p['only_cand']}, only ref {p['only_ref']}), gain {p['gain']:+.2f} "
            f"(90% {p['lo']:+.2f} to {p['hi']:+.2f}, P<=0 {p['p_le0']:.3f} vs {0.05 / max(1, tried):.4f} at "
            f"{tried} tries), folds up {p['folds_up']}/{len(p['folds'])}, w/o top 1% cand {p['wo_top1_cand']:+.2f} "
            f"/ diff {p['wo_top1_diff']:+.2f}, cand {p['cand_mean']:+.2f} vs ref {p['ref_mean']:+.2f}, changed "
            f"{p['share_changed']:.0%} -> {'CLEARS' if ok else 'fails'}\n   folds {p['folds']}")
