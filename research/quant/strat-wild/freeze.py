"""Freeze strat-wild's finalists: fit each model once on every discovery day and save it under models/.

  python freeze.py

finalists.py only loads what this writes; nothing is fitted at exam time.
"""

import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wf  # noqa: E402
import wild  # noqa: E402

MODELS = Path(__file__).resolve().parent / "models" if wild.REAL else wild.CACHE / "models"
CONFIG = json.loads((Path(__file__).resolve().parent / "finalist_config.json").read_text())


def want(name: str) -> bool:
    """`python freeze.py [component ...]`: only those (none named: every one in finalist_config.json)."""
    return not sys.argv[1:] or name in sys.argv[1:]


def freeze_look(E, prefix: str, cfg: dict) -> None:
    """wf.look_walk's own models, one a walk-forward day (each fitted on the events of the days before it), and the
    final one on every discovery day's events, for the holdout."""
    import lightgbm as lgb

    lf = wf.gbm_feats(E)
    y = np.clip(E["ret"].to_numpy(float), *wf.CLIP)
    ok = ~np.isnan(y)
    X, day = E[lf].to_numpy(np.float32), E["day"].to_numpy()
    p = {**wf.GBM_PARAMS, "min_data_in_leaf": 50, "num_leaves": 15}
    for d in wf.oos_days() + ["final"]:
        tr = ((day < d) if d != "final" else np.ones(len(E), bool)) & ok
        m = lgb.train(p, lgb.Dataset(X[tr], label=y[tr], feature_name=lf), num_boost_round=200)
        m.save_model(str(MODELS / (f"{prefix}_{d}.txt" if d != "final" else f"{prefix}.txt")))
    (MODELS / f"{prefix}.json").write_text(json.dumps({"feats": lf, "start": wf.oos_days()[0],
                                                        "last_discovery_day": wf.days()[-1], **cfg}, indent=1))
    print(prefix, "frozen:", len(wf.oos_days()) + 1, "models on", int(ok.sum()), "events")


def main():
    MODELS.mkdir(exist_ok=True)
    S = wf.load("s85") if any(want(k) for k in ("gbm", "look_gbm", "knn")) else None
    feats = wf.gbm_feats(S) if S is not None else None
    if "gbm" in CONFIG and want("gbm"):
        # the walk-forward's own models (each fitted on the days before its first day, refitted every 2nd day), so
        # the exam's discovery run reproduces the walk-forward; and the final one, on every discovery day, for the
        # holdout
        starts = []
        for i, d in enumerate(wf.oos_days()):
            if i % 2 == 0:
                m = wf.fit_gbm(S[S["day"] < d], feats)
                m.save_model(str(MODELS / f"gbm_s85_{d}.txt"))
                starts.append(d)
                print("  gbm walk-forward model from", d, flush=True)
        m = wf.fit_gbm(S, feats)
        m.save_model(str(MODELS / "gbm_s85.txt"))
        (MODELS / "gbm_s85.json").write_text(json.dumps({"feats": feats, "starts": starts,
                                                          "last_discovery_day": wf.days()[-1], **CONFIG["gbm"]},
                                                         indent=1))
        print("gbm frozen:", len(S), "rows,", len(feats), "features")
    if "look_gbm" in CONFIG and want("look_gbm"):
        freeze_look(wf.events(S).reset_index(drop=True), "look_gbm", CONFIG["look_gbm"])
    if "knn" in CONFIG and want("knn"):
        E = wf.events(S)
        E = E[E["ret"].notna()]
        keep = ["mint", "day", "ret"] + [c for c in E.columns if c[0] in "pfs" and c[1:].isdigit()] + [
            "x", "since_seen", "climb_s"]
        E[keep].to_parquet(MODELS / "knn_lib.parquet", index=False)
        (MODELS / "knn.json").write_text(json.dumps({**CONFIG["knn"], "start": wf.oos_days()[0]}, indent=1))
        print("knn library frozen:", len(E), "events")
    if "early_look_gbm" in CONFIG and want("early_look_gbm"):
        cfg = CONFIG["early_look_gbm"]
        SE = wf.load("early")
        E = wf.events(SE, at_s=cfg["at_s"]).reset_index(drop=True)
        del SE
        freeze_look(E, "early_look_gbm", cfg)
    np.save(MODELS / "frozen_days.npy", np.array(wf.days()))


if __name__ == "__main__":
    main()
