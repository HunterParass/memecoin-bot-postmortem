"""E120's parity check (research/PAPER_TESTS_NOV15.md, "Parity first"): the bot's own feature, model and exit code
(memebot/strategy/early_model.py, memebot/strategy/gbm_text.py: plain Python, no numpy, no lightgbm) fed the old
history, against strat-wild's frozen finalist `wild_early_gbm` (research/quant/strat-wild) on the same days.

For every coin of the research's early universe, at first sight + 120 s:
- the features from the coin's trades up to that second (`tape_features`), the market's state (`Market`) and BOOST's
  own closed trades (`Regime`), each compared with the research's feature row as a 32-bit float;
- the forecast from the text dump (`TextGBM`), compared with LightGBM's own;
- the buy (forecast above 0, price at most 97%, 2 slots) and the exits (`Held`: the hybrid, the 59-min curve stop).
As in the research: a discovery day uses the walk-forward's model for that day, each day's slots start empty, and a
buy whose exit can't be priced is left out without taking a slot.

  QLAB_DATA=/path/to/ClaudeBot-data python research/e120_parity.py            # every discovery day (~10 min)
  QLAB_DATA=... python research/e120_parity.py 2026-08-21                    # some days

tests/test_e120_rule_nov15.py runs it (when QLAB_DATA is set) and holds it to the tolerances below.
"""

from __future__ import annotations

import importlib.util
import json
import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from memebot.strategy import early_model as em  # noqa: E402
from memebot.strategy import paper_tests as pt  # noqa: E402
from memebot.strategy.gbm_text import TextGBM, f32  # noqa: E402

TOL_TS, TOL_RET, TOL_PRED = 1e-6, 1e-9, 1e-9
WILD = ROOT / "research" / "quant" / "strat-wild"


def labs():
    """(qlab, strat-wild's finalists module): loaded by path, as the exam loads them."""
    qdir = ROOT / "research" / "quant"
    if str(qdir) not in sys.path:
        sys.path.insert(0, str(qdir))
    import qlab

    name = "strat_wild_finalists"
    if name not in sys.modules:
        spec = importlib.util.spec_from_file_location(name, WILD / "finalists.py")
        mod = importlib.util.module_from_spec(spec)
        sys.modules[name] = mod
        spec.loader.exec_module(mod)
    return qlab, sys.modules[name]


def price_at(ts, px, t: float):
    i = int(np.searchsorted(ts, t, side="right")) - 1
    return None if i < 0 else float(px[i])


def _num(x):
    return None if x is None or x != x else float(x)


def exit_of(rec: dict, t60: float, g: float | None, tape, pool) -> dict:
    """One paper position through the live exits, on the old history."""
    h = em.Held(rec, t60)
    lat = pt.LATENCY_S
    if g is not None and rec["fill_at"] < g <= h.stop_at + lat:
        h.graduated(g)
        if pool is None or not len(pool[0]):
            rec["status"] = pt.UNPRICED
            return rec
        pts, ppx = pool

        def px_at(t):
            v = price_at(pts, ppx, t)
            return v if v is not None else (float(ppx[0]) if pts[0] <= t + 15 else None)

        sale = h.hybrid(px_at(g + em.HYB_AT_S - 1e-6))
        if sale is None:
            sale = h.clock(g + em.SALE_S)
        at = sale[1] + lat
        h.pool_fill(sale, px_at(at), at)
    else:
        sale = h.clock(h.stop_at)
        at = sale[1] + lat
        h.curve_fill(sale, price_at(tape[0], tape[1], at), False, at)
    return rec


def day_rows(lab, wild, day: str, model: TextGBM) -> tuple[list[dict], dict]:
    """(the day's trades through the live code, {mint: (q, features, forecast)})."""
    cdf = wild.lab_coins(lab, day)
    if cdf.empty:
        return [], {}
    known = cdf[cdf["day"] <= day]
    uni = wild.universe(known)
    u = known[uni]
    market = em.Market([(float(a), _num(b), _num(c)) for a, b, c in zip(u["t60"], u["t85"], u["g"])])
    o = cdf[cdf["bought"] & cdf["ret"].notna() & cdf["exit_ts"].notna()] if "ret" in cdf else cdf.iloc[:0]
    o = o.sort_values("exit_ts")           # wild.Market's own order (it decides between trades closed together)
    regime = em.Regime([(float(a), float(b)) for a, b in zip(o["exit_ts"], o["ret"])])
    earlier = set(known.loc[(known["day"] < day) & uni, "mint"])
    today = known[(known["day"] == day) & uni].sort_values("t60").drop_duplicates("mint")
    today = today[~today["mint"].isin(earlier)]
    c = lab.con()
    w = lab.wallets(day, c=c)
    if w.empty:
        return [], {}
    wt, cv = wild.coin_arrays(w), wild.coin_arrays(lab.curve(day, c=c))
    grads = today[today["g"].notna()]["mint"].tolist()
    pools = wild.pool_arrays(lab.pools(grads, c=c)) if grads else {}
    c.close()
    cands, looks = [], {}
    for coin in today.to_dict("records"):
        mint = coin["mint"]
        tape = wild.merge_trades(wt.get(mint), cv.get(mint))
        g = _num(coin["g"])
        live = {"t60": float(coin["t60"]), "seen_ts": float(coin["seen_ts"]), "seen_px": float(coin["seen_px"]),
                "seen_high": float(coin["seen_high"]), "created": _num(coin["created"]), "t85": _num(coin["t85"]),
                "tape_vol": float(coin["tape_vol"]), "tape_n": int(coin["tape_n"])}
        if tape is None or not len(tape[0]) or not em.decides(live, g):
            continue
        q = em.decision_time(live["seen_ts"])
        n = int(np.searchsorted(tape[0], q + 1.0, side="right"))
        trades = list(zip(tape[0][:n].tolist(), tape[1][:n].tolist(), tape[2][:n].tolist(), tape[3][:n].tolist()))
        f = em.tape_features(live, trades, q)
        f.update(market.features(q))
        f.update(regime.features(q))
        pred, buy = em.decide(model, f)
        looks[mint] = (q, f, pred)
        px = price_at(tape[0], tape[1], q + pt.LATENCY_S)
        if buy and px is not None:
            cands.append((q, mint, px, live["t60"], g, tape, pools.get(mint)))
    rows, opened = [], []
    for q, mint, px, t60, g, tape, pool in sorted(cands, key=lambda x: x[0]):
        rec = {"mint": mint, "ts": q, "look_at": q, "status": pt.OPEN, "fill_at": q + pt.LATENCY_S, "fill_px": px}
        exit_of(rec, t60, g, tape, pool)
        if rec["status"] != pt.CLOSED:
            continue
        opened = [x for x in opened if x > q]
        if len(opened) >= em.CAP:
            continue
        opened.append(rec["exit_at"])
        rows.append({"mint": mint, "day": day, "entry_ts": rec["fill_at"], "exit_ts": rec["exit_at"],
                     "ret": rec["ret"], "why": rec["exit_reason"], "size": 1.0})
    return rows, looks


def compare(days: list[str] | None = None) -> dict:
    lab, fin = labs()
    import lightgbm as lgb

    wild = fin.wild
    meta = json.loads((fin.MODELS / "early_look_gbm.json").read_text())
    out = {"ref": 0, "live": 0, "matched": 0, "max_ts_gap": 0.0, "max_ret_gap": 0.0, "missing": [], "extra": [],
           "looks": 0, "looks_ref": 0, "cells": 0, "cells_differ": 0, "max_pred_gap": 0.0, "worst_features": {},
           "max_pred_gap_final": 0.0}
    final_text, final_lgb = TextGBM.load(em.MODEL), lgb.Booster(model_file=str(em.MODEL))   # the model that runs live
    for day in days or lab.days():
        if day < meta["start"] or not (fin.MODELS / f"early_look_gbm_{day}.txt").exists():
            continue
        path = fin.MODELS / f"early_look_gbm_{day}.txt"
        live, looks = day_rows(lab, wild, day, TextGBM.load(path))
        S = fin._samples(lab, day, early=True)
        E = wild.events(S, at_s=meta["at_s"]).reset_index(drop=True) if not S.empty else S
        if len(E):
            X = E[meta["feats"]].to_numpy(np.float32)
            preds = lgb.Booster(model_file=str(path)).predict(X)
            for row, want in zip(X, final_lgb.predict(X)):
                gap = abs(final_text.predict([float(v) for v in row]) - float(want))
                out["max_pred_gap_final"] = max(out["max_pred_gap_final"], gap)
            enter = (preds > meta["enter"]) & (E["x"] <= meta["top"]).to_numpy()
            ref = {r["mint"]: r for r in fin._out(lab, day, wild.simulate(E, enter, cap=meta.get("cap")))}
            out["looks_ref"] += len(E)
            for k, mint in enumerate(E["mint"]):
                if mint not in looks:
                    continue
                q, f, pred = looks[mint]
                out["looks"] += 1
                out["max_pred_gap"] = max(out["max_pred_gap"], abs(pred - float(preds[k])))
                for j, name in enumerate(meta["feats"]):
                    a, b = f32(float(f[name])), float(X[k, j])
                    out["cells"] += 1
                    if not (a == b or (a != a and b != b)):
                        out["cells_differ"] += 1
                        gap = abs(a - b) if a == a and b == b else math.inf
                        out["worst_features"][name] = max(out["worst_features"].get(name, 0.0), gap)
        else:
            ref = {}
        out["ref"] += len(ref)
        out["live"] += len(live)
        for r in live:
            x = ref.pop(r["mint"], None)
            if x is None:
                out["extra"].append((day, r["mint"]))
                continue
            gap_t = max(abs(r["entry_ts"] - x["entry_ts"]), abs(r["exit_ts"] - x["exit_ts"]))
            gap_r = abs(r["ret"] - x["ret"])
            out["max_ts_gap"], out["max_ret_gap"] = max(out["max_ts_gap"], gap_t), max(out["max_ret_gap"], gap_r)
            out["matched"] += gap_t <= TOL_TS and gap_r <= TOL_RET
        out["missing"] += [(day, m) for m in ref]
    return out


def main(argv: list[str] | None = None) -> int:
    r = compare(list(argv if argv is not None else sys.argv[1:]) or None)
    worst = sorted(r["worst_features"].items(), key=lambda x: -x[1])[:5]
    print(f"E120 parity: the live code reproduces {r['matched']} of strat-wild's {r['ref']} trades (entries and exits "
          f"within {TOL_TS:g} s, returns within {TOL_RET:g} points); live made {r['live']}; largest gaps "
          f"{r['max_ts_gap']:.3g} s and {r['max_ret_gap']:.3g} points; missing {len(r['missing'])}, extra "
          f"{len(r['extra'])}")
    print(f"  looks compared {r['looks']} of the research's {r['looks_ref']}; feature cells that differ as 32-bit "
          f"floats {r['cells_differ']} of {r['cells']}; the forecast's largest gap to LightGBM's "
          f"{r['max_pred_gap']:.3g}"
          f" (the model that runs live, on the same rows: {r['max_pred_gap_final']:.3g})"
          + (f"; the widest feature gaps: {worst}" if worst else ""))
    return 0 if r["matched"] == r["ref"] == r["live"] else 1


if __name__ == "__main__":
    sys.exit(main())
