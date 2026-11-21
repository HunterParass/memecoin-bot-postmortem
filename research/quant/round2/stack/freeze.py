"""r2-stack: freeze the candidate (QF|TQ, cuts re-chosen by the walk-forward's own recipe) on all 48 days, and write
candidate.json. Also gives candidate.skip(): the rule as a function of one coin's curve trades at the decision.

    python freeze.py        refit the cuts on all 2,835 eligible buys -> candidate.json, and print its in-sample line

The recipe is the walk-forward's (stack.WF.tuned): QF = (n_1m < the q_a quantile) OR (bshare_1m > the 1-q_b quantile)
over q_a, q_b in {10, 20, 30%}; TQ = nsell_5 < k over k in {1, 2, 3}; each the best clipped lift with 60%+ kept.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

LAG_S = 1.0     # a look at D sees the trades of the seconds that are over: ts <= D - 1


def features(ts, is_buy, D: float) -> dict:
    """The candidate's three numbers from one coin's curve trades (ts, is_buy in order) at the decision time D:
    n_1m = trades with D - 61 < ts <= D - 1; bshare_1m = the buys' share of them by count (NaN if none);
    nsell_5 = sells with D - 6 < ts <= D - 1 (filter-ml fml_feats.coin_features and filter-tape tape_features)."""
    ts = np.asarray(ts, float)
    b = np.asarray(is_buy, bool)
    now = D - LAG_S
    vis = ts <= now
    m60 = vis & (ts > now - 60.0)
    m5 = vis & (ts > now - 5.0)
    n = int(m60.sum())
    return {"n_1m": n, "bshare_1m": float(b[m60].mean()) if n else float("nan"),
            "nsell_5": int((m5 & ~b).sum()), "n_visible": int(vis.sum())}


def skip(f: dict, cand: dict | None = None) -> bool:
    """True if the frozen candidate skips a buy with these features (a coin with no visible trade is never skipped,
    nor is a missing value)."""
    c = cand or json.loads((HERE / "candidate.json").read_text())
    r = c["rule"]
    if not f.get("n_visible", 1):
        return False
    quiet = f["n_1m"] < r["n_1m_below"]
    bs = f["bshare_1m"]
    frenzy = bs == bs and bs > r["bshare_1m_above"]
    nosell = f["nsell_5"] < r["nsell_5_below"]
    return bool(quiet or frenzy or nosell)


def main():
    import warnings
    warnings.filterwarnings("ignore")
    import stack as S
    e = S.table()
    q = S.q
    allw = np.ones(len(e), bool)
    rc = np.clip(e["ret"].to_numpy(float), None, S.CLIP)
    n1, b1 = e["n_1m"].to_numpy(float), e["bshare_1m"].to_numpy(float)
    ns = e["nsell_5"].to_numpy(float)
    best = None
    for qa in (0.10, 0.20, 0.30):
        for qb in (0.10, 0.20, 0.30):
            fa, ca = S._quantile_flag(n1, allw, qa, "low")
            fb, cb = S._quantile_flag(b1, allw, qb, "high")
            lt = S.tr_lift(rc, ~(fa | fb), allw)
            if best is None or lt > best[0]:
                best = (lt, ca, cb, qa, qb, fa | fb)
    _, ca, cb, qa, qb, fqf = best
    bt = None
    for k in (1, 2, 3):
        f = np.where(np.isfinite(ns), ns < k - 0.5, False)
        lt = S.tr_lift(rc, ~f, allw)
        if bt is None or lt > bt[0]:
            bt = (lt, k, f)
    _, k, ftq = bt
    skip_ = fqf | ftq
    kept = e[~skip_]
    cand = {
        "name": "QF|TQ (r2-stack, filter round 2)",
        "status": "a proposal for a registered forward paper test; NOT feature-level out of sample (round 1's survivors "
                  "were picked on Sep 14 - Oct 6); not a proven edge",
        "rule": {"skip_if_any": ["n_1m < n_1m_below", "bshare_1m > bshare_1m_above", "nsell_5 < nsell_5_below"],
                 "n_1m_below": float(ca), "bshare_1m_above": float(cb), "nsell_5_below": int(k),
                 "never_skip": "a coin with no curve trade visible at the decision; a missing value never skips"},
        "fitted_on": {"days": "2026-08-10 .. 2026-10-06 (48 days)", "buys": int(len(e)),
                      "recipe": "the walk-forward's own: QF quantile grid q_a, q_b in {10,20,30%} "
                                f"(chose n_1m q{int(qa * 100)}, bshare_1m top {int(qb * 100)}%), TQ k in {{1,2,3}} "
                                f"(chose {k}); best clipped (+200%) lift with 60%+ kept"},
        "features_at_decision": {
            "decision": "the bot's look: 15 s after it first sees the coin at 85%, then every 60 s while it waits "
                        "(qlab decision_ts: the look, or 2 s before the shadow book's priced entry if earlier)",
            "visible": "curve trades of the coin with ts <= decision - 1 s (the seconds that are over)",
            "n_1m": "curve trades (buys and sells) with decision - 61 s < ts <= decision - 1 s",
            "bshare_1m": "buys among those, by count",
            "nsell_5": "sell trades with decision - 6 s < ts <= decision - 1 s",
        },
        "in_sample_48_days": {
            "kept_share": float((~skip_).mean()),
            "all_mean": float(e["ret"].mean()), "kept_mean": float(kept["ret"].mean()),
            "lift": float(kept["ret"].mean() - e["ret"].mean()),
            "kept_mean_look": float(kept["ret_look"].mean()),
            "lift_look": float(kept["ret_look"].mean() - e["ret_look"].mean()),
        },
        "live": "the coin's last ~100 curve trades at the look (one getTransactionsForAddress page, ~10 credits a look; "
                "r2-live: the newest 100 trades give the same frenzy decision on 96% of buys, and n_1m >= 100 "
                "never skips); ~556 looks a day -> ~0.17M credits a month",
    }
    (HERE / "candidate.json").write_text(json.dumps(cand, indent=1))
    print(json.dumps(cand["rule"], indent=1))
    print(json.dumps(cand["in_sample_48_days"], indent=1))
    rows = [{"day": d, "ret": r} for d, r in zip(kept["day"], kept["ret"])]
    print(q.report("QF|TQ frozen, in-sample 48 days", rows, 81))
    kl = kept[kept["ret_look"].notna()]
    print(q.report("QF|TQ frozen, in-sample 48 days [ret_look]",
                   [{"day": d, "ret": r} for d, r in zip(kl["day"], kl["ret_look"])], 81))
    b = e
    print(q.report("baseline 48 days", [{"day": d, "ret": r} for d, r in zip(b["day"], b["ret"])], 1))
    # the function agrees with the table's features on every buy
    import pandas as pd  # noqa: F401
    sk2 = np.array([skip({"n_1m": a, "bshare_1m": bb, "nsell_5": c, "n_visible": 0 if not (a == a) else 1}, cand)
                    if a == a else False for a, bb, c in zip(n1, b1, ns)])
    print("skip() agrees with the table on", int((sk2 == skip_).sum()), "of", len(e))


if __name__ == "__main__":
    main()
