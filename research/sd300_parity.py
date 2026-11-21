"""SD300's parity and density checks on the old history (Aug 10 - Oct 6; research/PAPER_TEST_SD300_NOV21.md, "Build
requirements"). Old data only: nothing after Oct 6 is read.

PARITY: the bot's own record, feature and score code (memebot/strategy/sd300.py) fed the old history's wallets table
the research way (round2/audit/fix_tape.py): every (mint, day) look that said "bought" adds its last 300 curve trades
at or before look_ts - 1 to the record, R from that day's trigger (its g, or its t60 + 4 h); every decision of
r2-nevergrad's population takes its own last 300 trades at or before D - 1 and is looked up at D - 1. Its x_ features
are compared with the audit's (cache/x_e_fixed.parquet, the table the frozen model was fitted on) column by column,
and the frozen model's scores with numpy's (ng_models._tx @ coef) on the research's own features.

  "Equal": both missing, or within 1e-6 of each other (relative above 1). The research holds pnl, its log and the
  sold share in 32-bit floats and takes numpy's float32 log (its SIMD code, within one float32 step of the
  correctly rounded log the bot takes): values can differ by ~1e-7 there. Scores: the bot's scorer on the research's
  features must match numpy's to 1e-9; end to end (the bot's features through the bot's scorer) the gap is reported.

DENSITY: live, the bot looks at ~58 coins a day; the research record held ~145. The frozen model (not refitted)
applied to features from a record built from a random 40% of the looks (3 seeds), the skip the live rule's (above the
70th percentile of the previous 7 days' eligible buys' scores), scored on the 8 walk-forward weeks' eligible buys
(Aug 17 - Oct 5): lift (kept mean minus all), skip share, weeks with a positive lift. Reported only: it changes
nothing in the rule.

  QLAB_HOLDOUT_FROM=2099-12-31 python research/sd300_parity.py parity [--days N]     (~2 min)
  QLAB_HOLDOUT_FROM=2099-12-31 python research/sd300_parity.py density [--share 0.4] [--seeds 1 2 3]   (~10 min)

Inputs: the old history (QLAB_DATA, ClaudeBot-data) and research/quant/round2/sd300_inputs/: byte copies of the
audit's x_e_fixed.parquet and r2-nevergrad's feats_all.parquet and labels.parquet, whose SHA-256s are in the model
file. The frozen fit reruns from them byte for byte:
  python research/quant/round2/sd300_fit.py --ng-cache research/quant/round2/sd300_inputs \
      --audit-cache research/quant/round2/sd300_inputs --out /tmp/check.json
"""

from __future__ import annotations

import argparse
import json
import os
import random
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "research" / "quant"))
sys.path.insert(0, str(ROOT / "research" / "quant" / "round2"))
sys.path.insert(0, str(ROOT / "research" / "quant" / "round2" / "nevergrad"))

from memebot.strategy import sd300 as S  # noqa: E402

N = S.N_TRADES
NOGRAD_S = 4 * 3600.0
FOLDS = ["2026-08-17", "2026-08-24", "2026-08-31", "2026-09-07", "2026-09-14", "2026-09-21", "2026-09-28",
         "2026-10-05"]
TOL = 1e-6
TIE_COLUMN = "x_overlap_top5_dead"
INPUTS = ROOT / "research" / "quant" / "round2" / "sd300_inputs"


def _qlab():
    import qlab

    assert qlab.HOLDOUT_FROM > "2026-10-08", "set QLAB_HOLDOUT_FROM=2099-12-31"
    return qlab


def day_looks(qlab):
    """fix_tape.day_looks: the looks that said "bought", keyed by (mint, day) from each day file."""
    import gzip

    import pandas as pd

    rows = []
    for d in qlab.days("discovery"):
        for r in json.loads(gzip.decompress((qlab.DATA / "days" / f"day_{d}.json.gz").read_bytes())):
            if r["kind"] == "c" and r.get("look") and r["look"][0] == "bought" and r["look"][1] is not None:
                rows.append({"mint": r["mint"], "day": d, "look_ts": float(r["look"][1])})
    return pd.DataFrame(rows).drop_duplicates(["mint", "day"])


def _last(w, until: float):
    """The last N trades at or before `until` of one coin's wallets rows (ordered by ord), as the bot's rows."""
    w = w[w["ts"] <= until].iloc[-N:]
    return list(zip(w["ts"].tolist(), w["wallet"].tolist(), w["is_buy"].tolist(), w["sol"].tolist(),
                    w["tok"].tolist()))


def build(qlab, pop, keep=None, days=None, log=print):
    """The bot's Record from the old history's looks (all, or those in `keep`, a set of (mint, day)), and every
    population decision's own list sums: (record, {(mint, day): sums})."""
    lk = day_looks(qlab)
    co = qlab.coins("discovery").sort_values("t60").drop_duplicates(["mint", "day"])[["mint", "day", "t60", "g"]]
    trig = {(m, d): (float(t), None if g != g else float(g)) for m, d, t, g in zip(co["mint"], co["day"], co["t60"],
                                                                                 co["g"])}
    rec = S.Record()
    own: dict = {}
    c = qlab.con(threads=2, memory_gb=2.0)
    all_days = qlab.days("discovery")
    for d in all_days:
        ld = lk[lk["day"] == d]
        if keep is not None:
            ld = ld[[(m, d) in keep for m in ld["mint"]]]
        pd_ = pop[pop["day"] == d] if (days is None or d in days) else pop.iloc[:0]
        mints = sorted(set(ld["mint"]) | set(pd_["mint"]))
        if not mints:
            continue
        wal = qlab.wallets(d, mints, c=c)
        wby = {m: g for m, g in wal.groupby("mint", sort=False)}
        for m, t in sorted(zip(ld["mint"], ld["look_ts"]), key=lambda x: x[1]):
            w = wby.get(m)
            tr = _last(w, t - 1) if w is not None else []
            if not tr:
                continue
            tg = trig.get((m, d))
            key = f"{m}@{d}"
            if tg is None:   # no trigger row that day: fix_tape's inner merge drops its rows (they still shadow)
                rec.add(key, m, t, t, S.wallet_sums(tr))
                continue
            t60, g = tg
            rec.add(key, m, t, t60, S.wallet_sums(tr), g if g is not None else t60 + NOGRAD_S, g is not None)
        for q in pd_.itertuples():
            w = wby.get(q.mint)
            own[(q.mint, d)] = S.wallet_sums(_last(w, float(q.D) - 1)) if w is not None else {}
        log(f"  {d}: record {rec.size()['looks']} looks, {rec.size()['rows']:,} rows", flush=True)
    return rec, own


def bot_features(rec, own, pop):
    out = []
    for q in pop.itertuples():
        sums = own.get((q.mint, q.day))
        x = S.lookup(rec, sums, q.mint, float(q.D) - 1) if sums is not None else {}
        out.append({"mint": q.mint, "day": q.day, **x})
    return out


def population(ng_cache: Path):
    import pandas as pd

    p = pd.read_parquet(ng_cache / "feats_all.parquet", columns=["mint", "day", "D", "eligible", "standard", "ret",
                                                                    "ret_look", "dead"])
    return p.sort_values(["day", "D"]).reset_index(drop=True)


def equal(a, b) -> bool:
    an, bn = a is None or a != a, b is None or b != b
    if an or bn:
        return an and bn
    return abs(float(a) - float(b)) <= TOL * max(1.0, abs(float(b)))


def parity(args) -> dict:
    import numpy as np
    import pandas as pd
    import sd300_fit as F

    qlab = _qlab()
    pop = population(args.ng_cache)
    days = None
    if args.days:
        ds = sorted(pop["day"].unique())
        days = set(ds[-args.days:])
    t0 = time.time()
    rec, own = build(qlab, pop, days=days)
    sel = pop if days is None else pop[pop["day"].isin(days)]
    mine = pd.DataFrame(bot_features(rec, own, sel))
    ref = pd.read_parquet(args.audit_cache / "x_e_fixed.parquet")
    model = S.Model()
    cols = model.names
    both = sel[["mint", "day"]].merge(ref, on=["mint", "day"], how="left").merge(
        mine, on=["mint", "day"], how="left", suffixes=("_r", "_b"))
    res = {"rows": len(both), "seconds": round(time.time() - t0), "columns": {}}
    for c in cols:
        a, b = both.get(c + "_b"), both.get(c + "_r")
        eq = [equal(x, y) for x, y in zip(a, b)]
        diffs = [abs(float(x) - float(y)) for x, y in zip(a, b) if x == x and y == y and x is not None
                 and y is not None]
        res["columns"][c] = {"equal": float(np.mean(eq)), "max_diff": max(diffs) if diffs else 0.0}
    # the scores: numpy's on the research's own features, the bot's on the same, and the bot's end to end
    m = json.loads(S.MODEL_FILE.read_text())
    med = np.array([f["median"] for f in m["features"]])
    iqr = np.array([f["iqr"] for f in m["features"]])
    coef = np.array([f["coef"] for f in m["features"]])
    rx = both[[c + "_r" for c in cols]].to_numpy(float)
    research = np.clip((np.where(np.isnan(rx), med, rx) - med) / iqr, -3, 3) @ coef
    rows_r = [{c: (None if v != v else v) for c, v in zip(cols, r)} for r in rx]
    bx = both[[c + "_b" for c in cols]].to_numpy(float)
    rows_b = [{c: (None if v != v else v) for c, v in zip(cols, r)} for r in bx]
    bot_on_research = np.array([model.score(x) for x in rows_r])
    bot_end_to_end = np.array([model.score(x) for x in rows_b])
    thr = m["threshold_in_sample"]
    res["score_gap_scorer"] = float(np.abs(bot_on_research - research).max())
    res["score_gap_end_to_end"] = float(np.abs(bot_end_to_end - research).max())
    res["score_gap_end_to_end_p99"] = float(np.quantile(np.abs(bot_end_to_end - research), 0.99))
    res["flags_agree"] = float(np.mean((bot_end_to_end > thr) == (research > thr)))
    # without the tie-sensitive column (both sides at the research's value of it)
    j = cols.index(TIE_COLUMN)
    rb2 = bx.copy()
    rb2[:, j] = rx[:, j]
    rows_b2 = [{c: (None if v != v else v) for c, v in zip(cols, r)} for r in rb2]
    bot_wo_tie = np.array([model.score(x) for x in rows_b2])
    res["score_gap_end_to_end_tie_column_as_research"] = float(np.abs(bot_wo_tie - research).max())
    res["flags_agree_tie_column_as_research"] = float(np.mean((bot_wo_tie > thr) == (research > thr)))
    res["record"] = rec.size()
    res["model_sha256"] = model.sha256
    res["fit_check"] = F.sha(S.MODEL_FILE) == S.MODEL_SHA256
    return res


def rolling_skip(df, score_col: str):
    """The live rule on the old history: skip an eligible buy whose score is above the 70th percentile of the
    eligible buys' scores in the 7 days before its D."""
    import numpy as np

    e = df[df["eligible"]].sort_values("D")
    ds, sc = e["D"].to_numpy(float), e[score_col].to_numpy(float)
    skip = np.zeros(len(e), bool)
    for i in range(len(e)):
        lo = np.searchsorted(ds, ds[i] - S.CUT_S, "left")
        prev = sc[lo:i]
        skip[i] = len(prev) > 0 and sc[i] > np.quantile(prev, S.Q)
    return e.assign(skip=skip)


def fold_line(r, col: str) -> dict:
    import numpy as np
    import qlab as _q

    r = r[r["day"].map(_q.week_of).isin(FOLDS)].copy()
    r["week"] = r["day"].map(_q.week_of)
    x, s = r[col].to_numpy(float), r["skip"].to_numpy(bool)
    ok = ~np.isnan(x)
    lift = float(x[ok & ~s].mean() - x[ok].mean())
    wk = [float(g.loc[~g["skip"], col].mean() - g[col].mean()) for _, g in r.groupby("week")]
    days = sorted(r["day"].unique())
    by = {d: g for d, g in r.groupby("day")}
    dd = np.array([[np.nansum(np.where(by[d]["skip"], 0, by[d][col])), (~by[d]["skip"] & by[d][col].notna()).sum(),
                    np.nansum(by[d][col]), by[d][col].notna().sum()] for d in days], float)
    pick = np.random.default_rng(7).integers(0, len(days), (2000, len(days)))
    t = dd[pick].sum(axis=1)
    lf = t[:, 0] / np.maximum(t[:, 1], 1) - t[:, 2] / np.maximum(t[:, 3], 1)
    return {"lift": lift, "lo": float(np.quantile(lf, 0.05)), "hi": float(np.quantile(lf, 0.95)),
            "skip": float(s.mean()), "weeks_up": int(sum(v > 0 for v in wk)), "weeks": [round(v, 1) for v in wk],
            "kept_mean": float(x[ok & ~s].mean()), "n": int(len(r))}


def density(args) -> dict:
    import pandas as pd

    qlab = _qlab()
    pop = population(args.ng_cache)
    model = S.Model()
    lk = day_looks(qlab)
    out = {}
    runs = [("all looks", None)] + [(f"40% of looks, seed {sd}", sd) for sd in args.seeds]
    for name, sd in runs:
        keep = None
        if sd is not None:
            rng = random.Random(sd)
            keys = sorted(zip(lk["mint"], lk["day"]))
            keep = set(rng.sample(keys, int(round(args.share * len(keys)))))
        rec, own = build(qlab, pop, keep=keep, log=lambda *a, **k: None)
        feats = bot_features(rec, own, pop)
        sc = pd.DataFrame({"mint": [f["mint"] for f in feats], "day": [f["day"] for f in feats],
                           "score": [model.score(f) for f in feats]})
        df = pop.merge(sc, on=["mint", "day"], how="left")
        r = rolling_skip(df, "score")
        out[name] = {"looks": rec.size()["looks"], "ret": fold_line(r, "ret"), "ret_look": fold_line(r, "ret_look")}
        o = out[name]
        print(f"{name}: {o['looks']} looks in the record; lift ret {o['ret']['lift']:+.2f} (90% {o['ret']['lo']:+.2f} "
              f"to {o['ret']['hi']:+.2f}), weeks up {o['ret']['weeks_up']}/8 {o['ret']['weeks']}; lift ret_look "
              f"{o['ret_look']['lift']:+.2f}, weeks up {o['ret_look']['weeks_up']}/8; skip share "
              f"{o['ret']['skip']:.1%}; kept mean {o['ret']['kept_mean']:+.2f}% ({o['ret']['n']} buys)", flush=True)
    return out


def main(argv=None) -> int:
    os.environ.setdefault("QLAB_HOLDOUT_FROM", "2099-12-31")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("what", choices=["parity", "density"])
    ap.add_argument("--days", type=int, default=0, help="parity on the last N days' decisions only (quick)")
    ap.add_argument("--share", type=float, default=0.4)
    ap.add_argument("--seeds", type=int, nargs="+", default=[1, 2, 3])
    ap.add_argument("--ng-cache", type=Path, default=INPUTS)
    ap.add_argument("--audit-cache", type=Path, default=INPUTS)
    ap.add_argument("--out", type=Path, help="write the numbers as JSON here")
    a = ap.parse_args(argv)
    res = parity(a) if a.what == "parity" else density(a)
    if a.what == "parity":
        for c, v in res["columns"].items():
            print(f"  {c:22s} equal {v['equal']:.4f}  largest gap {v['max_diff']:.2e}")
        print(f"rows {res['rows']}; scores: the bot's scorer on the research's features, largest gap "
              f"{res['score_gap_scorer']:.2e}; end to end {res['score_gap_end_to_end']:.2e} (99th percentile "
              f"{res['score_gap_end_to_end_p99']:.2e}), flags at the in-sample cut agree {res['flags_agree']:.4f}; "
              f"with {TIE_COLUMN} as the research's: gap {res['score_gap_end_to_end_tie_column_as_research']:.2e}, "
              f"flags agree {res['flags_agree_tie_column_as_research']:.4f}; {res['seconds']} s")
    if a.out:
        a.out.write_text(json.dumps(res, indent=1, default=float))
    return 0


if __name__ == "__main__":
    sys.exit(main())
