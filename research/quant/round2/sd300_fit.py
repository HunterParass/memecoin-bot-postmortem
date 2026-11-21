"""SD300's frozen model (research/PAPER_TEST_SD300_NOV21.md, "The score"): r2-nevergrad's free-plan filter (e) fitted
once on all 48 old-history days (Aug 10 - Oct 6) and written to sd300_model.json. Fitted once, never refitted.

Exactly as the spec says:
- features: (e)'s x_ set only, from the registry built the audit's fixed way (round2/audit/fix_tape.py: looks keyed by
  (mint, day), each row's R from its own trigger day); its table is the audit's cache/x_e_fixed.parquet;
- population: the standard-curve looks that said "bought" (ng_models.pop(a, "looks") on r2-nevergrad's
  feats_all.parquet, the table the audit's (e) re-run trained on);
- target: "fast" (ng_wf.load: never graduated and the curve price 5 min after D under half the price at D;
  labels.parquet from ng_labels.py);
- scaling and fit: ng_candidate.py's frozen fit: x = clip((feature - median) / IQR, -3, 3), a missing feature takes
  its median (ng_models._prep / _tx), ridge logistic C = 0.05 by Newton steps (ng_null.fit);
- the score is sum(coef * x), without the intercept (as ng_candidate.py scores and cuts); the in-sample 70th
  percentile of the eligible buys' scores is written for reference only (live, the cut is the rolling 7-day one).

Inputs are read, never written: by default the r2-nevergrad and r2-audit agents' caches in their worktrees.

  QLAB_HOLDOUT_FROM=2099-12-31 python research/quant/round2/sd300_fit.py [--ng-cache DIR] [--audit-cache DIR]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
WT = Path("/home/user/ClaudeBot/.claude/worktrees")
NG_CACHE = WT / "agent-ad820b8dbe7cc7ab9/research/quant/round2/nevergrad/cache"
AUDIT_CACHE = WT / "agent-ae489b5cbf0006acb/research/quant/round2/audit/cache"
OUT = HERE / "sd300_model.json"
Q = 0.30
C = 0.05
CODE = ["research/quant/round2/sd300_fit.py", "research/quant/round2/audit/fix_tape.py",
        "research/quant/round2/nevergrad/ng_x2.py", "research/quant/round2/nevergrad/ng_models.py",
        "research/quant/round2/nevergrad/ng_null.py", "research/quant/round2/nevergrad/ng_candidate.py",
        "research/quant/round2/nevergrad/ng_labels.py", "research/quant/round2/nevergrad/ng_feats.py"]


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _research():
    """r2-nevergrad's modules, imported only when fitting (they set QLAB_HOLDOUT_FROM and import qlab)."""
    os.environ.setdefault("QLAB_HOLDOUT_FROM", "2099-12-31")
    for p in (HERE / "nevergrad", HERE.parent):
        if str(p) not in sys.path:
            sys.path.insert(0, str(p))
    import ng_models
    import ng_null

    return ng_models, ng_null


def week_of(day: str) -> str:
    import pandas as pd

    d = pd.Timestamp(day)
    return (d - pd.Timedelta(days=d.weekday())).strftime("%Y-%m-%d")


def frame(ng_cache: Path, audit_cache: Path) -> tuple:
    """ng_wf.load() (feats_all + labels, `fast`) with the x_/w_/t_ columns swapped for the fixed (e) table's x_ set,
    as ng_cuts.frame does for a registry cut."""
    import pandas as pd

    a = pd.read_parquet(ng_cache / "feats_all.parquet")
    a["week"] = a["day"].map(week_of)
    a = a.merge(pd.read_parquet(ng_cache / "labels.parquet"), on=["mint", "day"], how="left")
    a["fast"] = ((a["dead"] == 1) & (a["px_300"] < 0.5)).astype(int)
    a = a.sort_values(["day", "D"]).reset_index(drop=True)
    a = a[[c for c in a.columns if not c.startswith(("x_", "w_", "t_"))]]
    x = pd.read_parquet(audit_cache / "x_e_fixed.parquet")
    a = a.merge(x, on=["mint", "day"], how="left").reset_index(drop=True)
    return a, [c for c in a.columns if c.startswith("x_")]


def fit(a, cols: list[str]) -> dict:
    import numpy as np

    M, N = _research()
    p = M.pop(a, "looks")
    med, iqr = M._prep(p, cols)
    w = N.fit(M._tx(p, cols, med, iqr), p["fast"].to_numpy(float), C=C)
    sc = M._tx(a[a["eligible"]], cols, med, iqr) @ w[:-1]
    thr = float(np.quantile(sc, 1 - Q))
    return {"med": med, "iqr": iqr, "w": w, "thr": thr, "rows": len(p), "fast": int(p["fast"].sum()),
            "eligible": int(a["eligible"].sum()), "skip_in_sample": float((sc > thr).mean())}


def main(argv=None) -> int:
    for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):   # one BLAS thread: the same file
        os.environ.setdefault(k, "1")                                          # byte for byte (more differ ~1e-16)
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--ng-cache", type=Path, default=NG_CACHE)
    ap.add_argument("--audit-cache", type=Path, default=AUDIT_CACHE)
    ap.add_argument("--out", type=Path, default=OUT)
    a_ = ap.parse_args(argv)
    import numpy as np

    a, cols = frame(a_.ng_cache, a_.audit_cache)
    f = fit(a, cols)
    model = {
        "name": "SD300: the free-plan sudden-death score (r2-nevergrad's (e), the audit's fixed registry)",
        "spec": "research/PAPER_TEST_SD300_NOV21.md",
        "rule": "x = clip((feature - median) / iqr, -3, 3), a missing feature (None or NaN) takes its median (x = 0); "
                "score = sum(coef * x) (no intercept); SKIP when the score is above the 70th percentile of the "
                "previous 7 days' rule buys' scores",
        "features": [{"name": c, "median": float(m), "iqr": float(s), "coef": float(v)}
                     for c, m, s, v in zip(cols, f["med"], f["iqr"], f["w"][:-1])],
        "intercept": float(f["w"][-1]),
        "ridge_C": C,
        "skip_share": Q,
        "threshold_in_sample": f["thr"],
        "threshold_note": "the 70th percentile of the 2,835 eligible buys' in-sample scores, for reference only: the "
                          "live cut is the rolling 7-day one",
        "skip_share_in_sample": f["skip_in_sample"],
        "trained_on": {"days": "all 48 old-history days, 2026-08-10 to 2026-10-06",
                       "rows": f["rows"], "target_fast": f["fast"], "eligible_buys": f["eligible"],
                       "population": "feats_all.parquet's standard-curve looks that said bought (ng_models.pop "
                                     "'looks'), r2-nevergrad's population (qlab looks said bought, or eligible)",
                       "target": "fast: never graduated and the curve price 5 min after D under half the price at D "
                                 "(ng_wf.load, labels.parquet)"},
        "data": {"x_e_fixed.parquet": sha(a_.audit_cache / "x_e_fixed.parquet"),
                 "feats_all.parquet": sha(a_.ng_cache / "feats_all.parquet"),
                 "labels.parquet": sha(a_.ng_cache / "labels.parquet"),
                 "source": "the r2-audit cache (fix_tape.py's output) and the r2-nevergrad cache, read only; the old "
                           "history in ClaudeBot-data (Aug 10 - Oct 6)"},
        "code": {p: sha(ROOT / p) for p in CODE},
    }
    a_.out.write_text(json.dumps(model, indent=1) + "\n")
    print(f"{len(cols)} x_ features; {f['rows']} standard looks ({f['fast']} sudden deaths); in-sample threshold "
          f"{f['thr']:.6f}, skip share {f['skip_in_sample']:.3f}; intercept {f['w'][-1]:+.4f}")
    order = np.argsort(-np.abs(f["w"][:-1]))
    for i in order[:8]:
        print(f"  {cols[i]:22s} {f['w'][i]:+.4f}")
    print(f"written {a_.out}; sha256 {sha(a_.out)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
