"""r2-stack: each survivor rebuilt from its own agent's code must give its agent's discovery numbers (Aug 10 - Sep 13)
with the agent's frozen rule. Prints the qlab.report lines next to the numbers in each agent's RESULTS.md.

    python repro.py tape | fml | crowd | ct18
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import slab  # noqa: E402

q = slab.qlab
Q = slab.QUANT
DISC_END = "2026-09-14"


def elig():
    c = slab.coins_all()
    return c[c["eligible"]].copy()


def lines(name, kept, tried):
    k = kept
    print(q.report(name, [{"day": d, "ret": r} for d, r in zip(k["day"], k["ret"])], tried))
    kl = k[k["ret_look"].notna()]
    print(q.report(name + " [ret_look]", [{"day": d, "ret": r} for d, r in zip(kl["day"], kl["ret_look"])], tried))


def feat(name):
    return pd.read_parquet(HERE / "cache" / f"feat_{name}.parquet")


def tape():
    t = feat("tape")
    m = elig().merge(t[["mint", "day", "nsell_5", "nsell_10"]], on=["mint", "day"], how="left")
    d = m[m["day"] < DISC_END]
    print("expected: tape_quiet_5s 1123 trades, mean +0.79%; ret_look 1106, +0.52%")
    lines("tape_quiet_5s", d[~(d["nsell_5"] < 0.5)], 1030)
    print("expected: tape_quiet_10s 1266 trades, mean +0.05%")
    lines("tape_quiet_10s", d[~(d["nsell_10"] < 0.5)], 1030)


def fml():
    f = feat("fml")
    sys.path.insert(0, str(Q / "filter-ml"))
    import importlib.util
    spec = importlib.util.spec_from_file_location("r2_fml_model", Q / "filter-ml" / "fml_model.py")
    M = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(M)
    m = M.load(Q / "filter-ml" / "model" / "lgb_grad_eta")
    meta = json.loads((Q / "filter-ml" / "model" / "lgb_grad_eta" / "meta.json").read_text())
    d = f[f["day"] < DISC_END].copy()
    print(f"fml rows on discovery {len(d)} (expected 1547)")
    d["score"] = m.predict(d)
    print("expected: ml_grad_skip10 1392 trades, mean +1.41%; ret_look 1373, +1.24%")
    lines("ml_grad_skip10", d[d["score"] >= meta["threshold"]], 82)
    conds = json.loads((Q / "filter-ml" / "model" / "rule_quiet_frenzy.json").read_text())["conds"]
    skip = np.zeros(len(d), bool)
    for c, op, cut in conds:
        v = d[c].to_numpy(float)
        skip |= (v < cut) if op == "<" else (v > cut)
    print("expected: rule_quiet_frenzy 949 trades, mean +2.07%; ret_look 933, +1.60%")
    lines("rule_quiet_frenzy", d[~skip], 82)


def crowd():
    f = feat("crowd")
    fr = json.loads((Q / "filter-crowd" / "frozen.json").read_text())["crowd-farmer"]["any"][0]
    m = elig().merge(f[["mint", "day", "xf_farm_held"]], on=["mint", "day"], how="left")
    d = m[m["day"] < DISC_END]
    print("expected: crowd-farmer 1289 trades, mean -0.45%; ret_look 1270, -0.77%")
    lines("crowd-farmer", d[~(d["xf_farm_held"] > fr["thr"])], 429)


def ct18():
    f = feat("ct18")
    m = elig().merge(f[["mint", "day", "kh", "sh"]], on=["mint", "day"], how="left")
    d = m[m["day"] < DISC_END].copy()
    wdays = sorted(f["day"].unique())
    for col, qq, name, exp in (("kh", 0.25, "known_share_q25", "1398 trades -0.27%; wallet days 722, +0.54%"),
                               ("sh", 0.50, "smart_share_q50", "1209 trades -0.82%; wallet days 533, -0.43%")):
        keep = np.ones(len(d), bool)
        for day in wdays:
            ref = [x for x in wdays if x < day][-3:]
            if len(ref) < 3:
                continue
            cut = float(np.quantile(f.loc[f["day"].isin(ref), col].to_numpy(float), qq))
            i = (d["day"] == day).to_numpy()
            v = d.loc[i, col].to_numpy(float)
            keep[i] = v >= cut
        print("expected:", name, exp)
        lines(name, d[keep], 86)
        w = d[keep & d["day"].isin(wdays).to_numpy()]
        lines(name + " (wallet days only)", w, 86)


if __name__ == "__main__":
    {"tape": tape, "fml": fml, "crowd": crowd, "ct18": ct18}[sys.argv[1]]()
