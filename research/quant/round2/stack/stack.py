"""r2-stack: the best combination of round 1's surviving filters, judged by filter round 2's rolling walk-forward
(FILTER_ROUND2.md, the AMENDED BAR: the LIFT, kept buys' mean minus all eligible buys' mean).

    python stack.py table          the buy table: every eligible buy of the 48 days with every survivor's features
    python stack.py wf             every variant through the walk-forward -> cache/wf_*.json, printed
    python stack.py null NAME N    the same-share random skip for one variant: outcomes shuffled within each day,
                                   the whole selection re-run N times -> cache/null_NAME.json

The six survivors, each as a skip flag (a missing feature never skips):
  QF  quiet/frenzy (filter-ml rule_quiet_frenzy): the last minute before the decision had < 30 curve trades or > 70%
      buys by count (fml_feats n_1m, bshare_1m)
  TQ  tape quiet (filter-tape tape_quiet_5s): no sell in the 5 s before the decision (tape_features nsell_5)
  KS  known share (copy-trade known_share_q25): the share of the coin's buyers with 10+ settled coins on record is
      under the 25th percentile of the previous 3 wallet-days' buys (ct.py's point-in-time record)
  SS  smart share (copy-trade smart_share_q50): the share of smart buyers (10+ settled coins, mean log P&L > 0.1)
      under the previous 3 wallet-days' median
  CF  farmer crowd (filter-crowd crowd-farmer): recent buyback farmers hold more than the 80th percentile of the
      training buys' farm share (features.py xf_farm_held)
  ML  graduation model (filter-ml ml_grad_skip10): LightGBM P(graduated) on fml_feats' 21 features, refitted on each
      fold's training weeks; skip under the training scores' 10th percentile

Walk-forward: folds = the ISO weeks Aug 17 .. Oct 5 (8). For a fold, everything (thresholds, subsets, weights,
models) is chosen on the eligible buys of the earlier weeks that had closed before the fold began (exit_ts <
the fold's start: purged); then the fold's buys are scored. Selection objective, wherever one is needed: the
training lift on ret clipped at +200% with at least 60% of the training buys kept.
"""
from __future__ import annotations

import json
import math
import sys
from itertools import combinations
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import slab  # noqa: E402

q = slab.qlab
Q = slab.QUANT
CACHE = HERE / "cache"
CLIP = 200.0
KEEP_MIN_TRAIN = 0.60
SURV = ["QF", "TQ", "KS", "SS", "CF", "ML"]
ML_FEATS = ["trig_1h", "grad_1h", "grad_6h", "rule_mean_6h", "rule_last10", "held_6h", "hour", "weekday", "flow_1h",
            "age_trig_min", "age85_min", "climb_s", "n_1m", "bshare_1m", "bshare_5m", "vol_5m", "under_high",
            "net_1m", "need_sol", "eta_1m", "eta_5m"]
LOGIT_FEATS = ["n_1m", "bshare_1m", "nsell_5", "since_sell_c", "kh", "sh", "xf_farm_held", "ml_score"]


def _mod(path: Path, key: str):
    import importlib.util
    spec = importlib.util.spec_from_file_location(key, path)
    m = importlib.util.module_from_spec(spec)
    sys.modules[key] = m
    spec.loader.exec_module(m)
    return m


M = _mod(Q / "filter-ml" / "fml_model.py", "r2_fml_model")


# ------------------------------------------------------------------ the table


def table() -> pd.DataFrame:
    p = CACHE / "table.parquet"
    if p.exists() and "table" not in sys.argv:
        return pd.read_parquet(p)
    c = slab.coins_all()
    e = c[c["eligible"]][["mint", "day", "ret", "ret_look", "grad", "entry_ts", "exit_ts", "decision_ts",
                          "look_ts"]].copy()
    e["grad"] = e["grad"].astype(float)
    e["week"] = [q.week_of(d) for d in e["day"]]
    t = pd.read_parquet(CACHE / "feat_tape.parquet")[["mint", "day", "nsell_5", "since_sell_s", "n_vis"]]
    e = e.merge(t, on=["mint", "day"], how="left")
    f = pd.read_parquet(CACHE / "feat_fml.parquet")
    e = e.merge(f[["mint", "day"] + ML_FEATS], on=["mint", "day"], how="left")
    partial = False
    for name, cols in (("crowd", ["xf_farm_held"]), ("ct", ["kh", "sh"])):
        fp = CACHE / f"feat_{name}.parquet"
        if fp.exists():
            x = pd.read_parquet(fp)
            e = e.merge(x[["mint", "day"] + cols], on=["mint", "day"], how="left")
        else:                                   # a test run before every build is done: never cached
            partial = True
            for col in cols:
                e[col] = np.nan
    e["since_sell_c"] = e["since_sell_s"].clip(upper=60.0)
    e = e.sort_values(["day", "decision_ts"]).reset_index(drop=True)
    assert len(e) == 2835, len(e)
    if not partial:
        e.to_parquet(p, index=False)
    return e


def rolling_ct_flags(e: pd.DataFrame) -> pd.DataFrame:
    """copy-trade's own causal cut: the q-quantile of the previous 3 wallet-days' buys (no outcome used)."""
    out = {"KS": np.zeros(len(e), bool), "SS": np.zeros(len(e), bool)}
    wdays = sorted(e.loc[e["kh"].notna(), "day"].unique())
    for col, qq, name in (("kh", 0.25, "KS"), ("sh", 0.50, "SS")):
        for d in wdays:
            ref = [x for x in wdays if x < d][-3:]
            if len(ref) < 3:
                continue
            cut = float(np.nanquantile(e.loc[e["day"].isin(ref), col].to_numpy(float), qq))
            i = (e["day"] == d).to_numpy()
            v = e.loc[i, col].to_numpy(float)
            out[name][i] = np.where(np.isfinite(v), v < cut, False)
    return pd.DataFrame(out, index=e.index)


# ------------------------------------------------------------------ scoring


def folds(e):
    ws = sorted(e["week"].unique())
    return ws[1:]


def train_mask(e, w):
    start = pd.Timestamp(w, tz="UTC").timestamp()
    return ((e["week"] < w) & (e["exit_ts"].fillna(np.inf) < start)).to_numpy()


def lift_of(ret, keep):
    keep = np.asarray(keep, bool)
    ok = np.isfinite(ret)
    if not keep[ok].any():
        return np.nan
    return float(np.mean(ret[ok & keep]) - np.mean(ret[ok]))


def tr_lift(e_ret_clip, keep, tm):
    k = keep[tm]
    if k.mean() < KEEP_MIN_TRAIN:
        return -np.inf
    r = e_ret_clip[tm]
    return float(r[k].mean() - r.mean())


def score(e, keep, name, choice=None, boot=2000, seed=7) -> dict:
    """Stitched over the 8 fold weeks: lift on ret and ret_look (kept mean minus all mean), its day-resampled 90%
    interval, the lift by fold, the kept share, the kept buys' own mean, and the old paired gain (footnote)."""
    fw = folds(e)
    oos = e["week"].isin(fw).to_numpy()
    keep = np.asarray(keep, bool)
    out = {"name": name, "n": int(oos.sum()), "kept": int((keep & oos).sum())}
    out["kept_share"] = out["kept"] / out["n"]
    days = e.loc[oos, "day"].to_numpy()
    ud = sorted(set(days))
    for col in ("ret", "ret_look"):
        r = e.loc[oos, col].to_numpy(float)
        k = keep[oos]
        ok = np.isfinite(r)
        r, k, dd = r[ok], k[ok], days[ok]
        lift = float(r[k].mean() - r.mean())
        # day bootstrap of the pooled lift
        idx = {d: np.nonzero(dd == d)[0] for d in ud}
        rng = np.random.default_rng(seed)
        bs = []
        for _ in range(boot):
            pick = np.concatenate([idx[ud[j]] for j in rng.integers(0, len(ud), len(ud))])
            rr, kk = r[pick], k[pick]
            bs.append(rr[kk].mean() - rr.mean() if kk.any() else 0.0)
        bs = np.sort(bs)
        wk = e.loc[oos, "week"].to_numpy()[ok]
        by = {w: (float(r[(wk == w) & k].mean() - r[wk == w].mean()) if ((wk == w) & k).any() else float("nan"))
              for w in fw}
        gain = float(np.where(k, r, 0.0).mean() - r.mean())
        out[col] = {"lift": lift, "lo90": float(bs[int(0.05 * boot)]), "hi90": float(bs[int(0.95 * boot)]),
                    "folds_pos": int(sum(v > 0 for v in by.values())), "by_fold": by,
                    "kept_mean": float(r[k].mean()), "all_mean": float(r.mean()),
                    "kept_wo_top1": float(np.sort(r[k])[:max(1, k.sum() - k.sum() // 100)].mean()),
                    "paired_gain": gain}
    kf = {w: float(keep[(e["week"] == w).to_numpy()].mean()) for w in fw}
    out["kept_by_fold"] = kf
    if choice is not None:
        out["choice"] = choice
    L, Lk = out["ret"], out["ret_look"]
    out["bar"] = {
        "lift>=2 both": L["lift"] >= 2 and Lk["lift"] >= 2,
        "lo90>0 both": L["lo90"] > 0 and Lk["lo90"] > 0,
        "6/8 folds both": L["folds_pos"] >= 6 and Lk["folds_pos"] >= 6,
        "kept>=50%": out["kept_share"] >= 0.5,
    }
    out["bar_ok_wo_null"] = all(out["bar"].values())
    return out


def line(s: dict) -> str:
    L, Lk = s["ret"], s["ret_look"]
    by = " ".join(f"{v:+.1f}" for v in L["by_fold"].values())
    return (f"{s['name']}: kept {s['kept']}/{s['n']} ({100 * s['kept_share']:.0f}%); lift ret {L['lift']:+.2f} "
            f"(90% {L['lo90']:+.2f} to {L['hi90']:+.2f}), folds+ {L['folds_pos']}/8 [{by}]; ret_look "
            f"{Lk['lift']:+.2f} ({Lk['lo90']:+.2f} to {Lk['hi90']:+.2f}), folds+ {Lk['folds_pos']}/8; kept mean "
            f"{L['kept_mean']:+.2f}% (look {Lk['kept_mean']:+.2f}%), w/o top1% {L['kept_wo_top1']:+.2f}%; "
            f"paired gain {L['paired_gain']:+.2f}; bar(w/o null) {'PASS' if s['bar_ok_wo_null'] else 'no'}")


# ------------------------------------------------------------------ the survivors' flags, fold by fold


class WF:
    """Everything the walk-forward needs for one outcome vector (real, or shuffled for the null)."""

    def __init__(self, e: pd.DataFrame, ret=None, grad=None, seeds=M.SEEDS, mode="tuned"):
        self.e = e
        self.mode = mode          # "tuned": every survivor's cut re-chosen on each fold's training weeks (headline);
        #                           "fixed": round 1's own cuts (QF 30 / 0.70 and TQ were fitted on Aug 10 - Sep 6)
        self._tuned: dict = {}
        self.ret = e["ret"].to_numpy(float) if ret is None else ret
        self.grad = e["grad"].to_numpy(float) if grad is None else grad
        self.rc = np.clip(self.ret, None, CLIP)
        self.fw = folds(e)
        self.wk = e["week"].to_numpy()
        self.seeds = seeds
        self._fixed_ = None
        self._ml = None

    @property
    def fixed(self):
        if self._fixed_ is None:
            self._fixed_ = self._fixed()
        return self._fixed_

    def _fixed(self):
        e = self.e
        f = {}
        n1, b1 = e["n_1m"].to_numpy(float), e["bshare_1m"].to_numpy(float)
        f["QF"] = np.where(np.isfinite(n1), n1 < 30, False) | np.where(np.isfinite(b1), b1 > 0.70, False)
        ns = e["nsell_5"].to_numpy(float)
        f["TQ"] = np.where(np.isfinite(ns), ns < 0.5, False)
        r = rolling_ct_flags(e)
        f["KS"], f["SS"] = r["KS"].to_numpy(), r["SS"].to_numpy()
        return f

    def cf_flag(self, w):
        """CF for fold w: the 80th percentile of xf_farm_held over the training buys (from Aug 17 on where the fold
        has any: the registry is 7 days deep), no outcome used."""
        e = self.e
        tm = train_mask(e, w)
        v = e["xf_farm_held"].to_numpy(float)
        full = tm & (self.wk >= "2026-08-17")
        ref = v[full] if np.isfinite(v[full]).sum() >= 50 else v[tm]
        cut = float(np.nanquantile(ref, 0.80))
        return np.where(np.isfinite(v), v > cut, False), cut

    def ml(self):
        """For each fold week w: the graduation model fitted on its training buys, its scores on week w and the
        training scores' 10th percentile. ml_score[j] for a week j is therefore always out of sample."""
        if self._ml is None:
            e = self.e
            X = e[ML_FEATS]
            score = np.full(len(e), np.nan)
            thr = {}
            tr_scores = {}
            for w in self.fw:
                tm = train_mask(e, w) & np.isfinite(self.grad)
                m = M.LgbModel(ML_FEATS, "binary")
                m.boosters = []
                import lightgbm as lgb
                p = dict(M.LGB, objective="binary", num_threads=2)
                for s in self.seeds:
                    ds = lgb.Dataset(X[tm].to_numpy(float), self.grad[tm], free_raw_data=True)
                    m.boosters.append(lgb.train(dict(p, seed=s, bagging_seed=s, feature_fraction_seed=s), ds,
                                                num_boost_round=M.ROUNDS))
                st = m.predict(X[tm])
                te = self.wk == w
                score[te] = m.predict(X[te])
                tr_scores[w] = st
                thr[w] = st
            self._ml = (score, tr_scores)
        return self._ml

    def ml_flag(self, w, qq=0.10):
        score, trs = self.ml()
        cut = float(np.quantile(trs[w], qq))
        f = np.zeros(len(self.e), bool)
        te = self.wk == w
        f[te] = score[te] < cut
        return f, cut

    def ml_flag_nested(self, w, qq=0.10):
        """The ML flag on the weeks before w, each from its own fold's model (out of sample); NaN-free: weeks without
        a model (Aug 10-16) never skip."""
        f = np.zeros(len(self.e), bool)
        score, trs = self.ml()
        for j in self.fw:
            if j >= w:
                break
            cut = float(np.quantile(trs[j], qq))
            te = self.wk == j
            f[te] = score[te] < cut
        return f

    def tuned(self, s, w):
        """The survivor's form with its cut chosen on fold w's training weeks (max clipped training lift, keep 60%+):
        (flag on every buy, label)."""
        key = (s, w)
        if key in self._tuned:
            return self._tuned[key]
        e = self.e
        tm = train_mask(e, w)
        cands = []
        if s == "QF":
            n1, b1 = e["n_1m"].to_numpy(float), e["bshare_1m"].to_numpy(float)
            for qa in (0.10, 0.20, 0.30):
                for qb in (0.10, 0.20, 0.30):
                    fa, ca = _quantile_flag(n1, tm, qa, "low")
                    fb, cb = _quantile_flag(b1, tm, qb, "high")
                    cands.append((f"n_1m<{ca:.0f} | bshare_1m>{cb:.3f}", fa | fb))
        elif s == "TQ":
            ns = e["nsell_5"].to_numpy(float)
            for k in (1, 2, 3):
                cands.append((f"nsell_5<{k}", np.where(np.isfinite(ns), ns < k - 0.5, False)))
        elif s in ("KS", "SS", "CF"):
            col, side = {"KS": ("kh", "low"), "SS": ("sh", "low"), "CF": ("xf_farm_held", "high")}[s]
            v = e[col].to_numpy(float)
            for qq in (0.10, 0.20, 0.30, 0.40):
                f, cut = _quantile_flag(v, tm, qq, side)
                cands.append((f"{col} {side} {qq:.0%} ({cut:.3f})", f))
        elif s == "ML":
            for qq in (0.10, 0.20, 0.30, 0.40):
                f = self.ml_flag_nested(w, qq) | self.ml_flag(w, qq)[0]
                cands.append((f"ml skip {qq:.0%}", f))
        # the training lift of each candidate (ML: on the weeks its nested flags exist)
        tmx = tm & (self.wk >= "2026-08-17") if s == "ML" else tm
        best = max(cands, key=lambda c: tr_lift(self.rc, ~c[1], tmx) if tmx.any() else 0.0)
        self._tuned[key] = (best[1], best[0])
        return self._tuned[key]

    def tuned_nested(self, s, w):
        """The tuned flag as fold w's selection sees it: each earlier fold week j from fold j's own choice (out of
        sample), week w from fold w's, the weeks before the first fold from the first fold's (ML: never)."""
        f = np.zeros(len(self.e), bool)
        for j in self.fw:
            if j > w:
                break
            fj = self.tuned(s, j)[0]
            te = self.wk == j
            f[te] = fj[te]
        pre = self.wk < self.fw[0]
        if s != "ML":
            f[pre] = self.tuned(s, self.fw[0])[0][pre]
        return f

    def flags_at(self, w, need=SURV):
        """Every survivor's flag on all buys as fold w sees them. tuned mode: each cut re-chosen per fold (nested:
        out of sample on every fold week). fixed mode: QF/TQ round 1's cuts, KS/SS copy-trade's rolling cut, CF fold
        w's 80th percentile, ML fold w's model at 10% (earlier weeks from their own folds' models)."""
        if self.mode == "tuned":
            return {s: self.tuned_nested(s, w) for s in need}
        fl = {s: self.fixed[s] for s in need if s in self.fixed}
        if "CF" in need:
            fl["CF"] = self.cf_flag(w)[0]
        if "ML" in need:
            fl["ML"] = self.ml_flag_nested(w) | self.ml_flag(w)[0]
        return fl


# ------------------------------------------------------------------ the procedures (each returns keep over all rows)


def proc_single(wf: WF, s: str):
    keep = np.ones(len(wf.e), bool)
    ch = {}
    for w in wf.fw:
        te = wf.wk == w
        if s == "ML":
            f, cut = wf.ml_flag(w)
            ch[w] = round(cut, 4)
        elif s == "CF":
            f, cut = wf.cf_flag(w)
            ch[w] = round(cut, 4)
        else:
            f = wf.fixed[s]
        keep[te] = ~f[te]
    return keep, ch


def _quantile_flag(v, tm, qq, side):
    ref = v[tm & np.isfinite(v)]
    if not len(ref):
        return np.zeros(len(v), bool), np.nan
    if side == "low":
        cut = float(np.quantile(ref, qq))
        return np.where(np.isfinite(v), v < cut, False), cut
    cut = float(np.quantile(ref, 1 - qq))
    return np.where(np.isfinite(v), v > cut, False), cut


def proc_tuned(wf: WF, s: str):
    """R2: the survivor's form with its cut chosen on the fold's training weeks (max clipped training lift, keep 60%+)."""
    keep = np.ones(len(wf.e), bool)
    ch = {}
    for w in wf.fw:
        te = wf.wk == w
        f, lab = wf.tuned(s, w)
        ch[w] = lab
        keep[te] = ~f[te]
    return keep, ch


def proc_or(wf: WF, subset):
    keep = np.ones(len(wf.e), bool)
    for w in wf.fw:
        te = wf.wk == w
        fl = wf.flags_at(w, subset)
        f = np.zeros(len(wf.e), bool)
        for s in subset:
            f |= fl[s]
        keep[te] = ~f[te]
    return keep, None


def proc_greedy(wf: WF, pool=SURV):
    """OR of survivors added one at a time while the training lift rises by 0.25+ (keep 60%+ on training)."""
    e = wf.e
    keep = np.ones(len(e), bool)
    ch = {}
    for w in wf.fw:
        tm = train_mask(e, w)
        te = wf.wk == w
        fl = wf.flags_at(w, pool)
        avail = [s for s in pool if not (s == "ML" and w == wf.fw[0])]   # no OOS ML flag before fold 2
        chosen, cur, cur_l = [], np.zeros(len(e), bool), 0.0
        while True:
            best = None
            for s in avail:
                if s in chosen:
                    continue
                f = cur | fl[s]
                lt = tr_lift(wf.rc, ~f, tm)
                if best is None or lt > best[1]:
                    best = (s, lt, f)
            if best is None or not best[1] > cur_l + 0.25:
                break
            chosen.append(best[0])
            cur, cur_l = best[2], best[1]
        ch[w] = "+".join(chosen) or "none"
        keep[te] = ~cur[te]
    return keep, ch


def proc_joint(wf: WF, pool=("QF", "TQ", "CF")):
    """The OR of QF, TQ and CF with their cuts chosen jointly on the fold's training weeks: QF one of its 9 grid
    cuts or off, TQ nsell_5 < 1 or off, CF a skip of 10/20/30% or off (80 combinations); the best clipped training
    lift with 60%+ of the training buys kept. Added after the overlap read (CF skips a set disjoint from QF's)."""
    e = wf.e
    keep = np.ones(len(e), bool)
    ch = {}
    n1, b1 = e["n_1m"].to_numpy(float), e["bshare_1m"].to_numpy(float)
    ns = e["nsell_5"].to_numpy(float)
    v = e["xf_farm_held"].to_numpy(float)
    none = np.zeros(len(e), bool)
    for w in wf.fw:
        tm = train_mask(e, w)
        te = wf.wk == w
        qf = [("QF off", none)]
        for qa in (0.10, 0.20, 0.30):
            for qb in (0.10, 0.20, 0.30):
                fa, ca = _quantile_flag(n1, tm, qa, "low")
                fb, cb = _quantile_flag(b1, tm, qb, "high")
                qf.append((f"n_1m<{ca:.0f}|bshare_1m>{cb:.3f}", fa | fb))
        tq = [("TQ off", none), ("nsell_5<1", np.where(np.isfinite(ns), ns < 0.5, False))]
        full = tm & (wf.wk >= "2026-08-17")
        ref = full if np.isfinite(v[full]).sum() >= 50 else tm
        cf = [("CF off", none)]
        for qq in (0.10, 0.20, 0.30):
            f, cut = _quantile_flag(v, ref, qq, "high")
            cf.append((f"farm>{cut:.3f}", f))
        best = None
        for la, fa in qf:
            for lb, fb in tq:
                for lc, fc in cf:
                    f = fa | fb | fc
                    lt = tr_lift(wf.rc, ~f, tm)
                    if best is None or lt > best[0]:
                        best = (lt, f"{la} + {lb} + {lc}", f)
        ch[w] = best[1]
        keep[te] = ~best[2][te]
    return keep, ch


def proc_vote(wf: WF, k=None, subset=SURV):
    """Skip when at least k of the survivors' flags fire; k fixed, or chosen on training (keep 60%+)."""
    e = wf.e
    keep = np.ones(len(e), bool)
    ch = {}
    for w in wf.fw:
        tm = train_mask(e, w)
        te = wf.wk == w
        fl = wf.flags_at(w, subset)
        votes = sum(fl[s].astype(int) for s in subset)
        if k is None:
            kk = max(range(1, len(subset) + 1), key=lambda j: tr_lift(wf.rc, ~(votes >= j), tm))
        else:
            kk = k
        ch[w] = kk
        keep[te] = ~(votes >= kk)[te]
    return keep, ch


POOL_FEATS = {"QF": ["n_1m", "bshare_1m"], "TQ": ["nsell_5", "since_sell_c"], "KS": ["kh"], "SS": ["sh"],
              "CF": ["xf_farm_held"], "ML": ["ml_score"]}


def _design(wf: WF, w, fl, pool=SURV):
    e = wf.e
    cols = [c for s in pool for c in POOL_FEATS[s] if c != "ml_score"]
    X = e[cols].copy()
    if "ML" not in pool:
        for s in pool:
            X["f_" + s] = fl[s].astype(float)
        return X
    score, _ = wf.ml()
    ms = np.full(len(e), np.nan)
    for j in wf.fw:
        if j > w:
            break
        ms[wf.wk == j] = score[wf.wk == j]
    X["ml_score"] = ms
    for s in pool:
        X["f_" + s] = fl[s].astype(float)
    return X


def proc_logit(wf: WF, target="grad", skip=0.3, pool=SURV, C=0.05):
    """A small L2 logistic (filter-ml's LogitModel: median-imputed, IQR-scaled, clipped at +-3) over the survivors'
    features and flags, fitted on the fold's training buys; skip the fold's buys scored under the training scores'
    `skip` quantile. target 'grad': P(graduated); 'ret': ridge on ret clipped to -60..150."""
    e = wf.e
    keep = np.ones(len(e), bool)
    ch = {}
    for w in wf.fw:
        tm = train_mask(e, w)
        te = wf.wk == w
        fl = wf.flags_at(w, pool)
        X = _design(wf, w, fl, pool)
        cols = list(X.columns)
        if target == "grad":
            ok = tm & np.isfinite(wf.grad)
            m = M.LogitModel(cols, C=C).fit(X[ok], wf.grad[ok])
            s_tr, s_te = m.predict(X[ok]), m.predict(X[te])
            coef = m.signed()
        else:
            from sklearn.linear_model import Ridge
            ok = tm & np.isfinite(wf.ret)
            lm = M.LogitModel(cols)
            a = X[ok][cols].to_numpy(float)
            lm.med = np.where(np.isfinite(np.nanmedian(a, axis=0)), np.nanmedian(a, axis=0), 0.0)
            iqr = np.nanpercentile(a, 75, axis=0) - np.nanpercentile(a, 25, axis=0)
            lm.iqr = np.where(np.isfinite(iqr) & (iqr > 0), iqr, 1.0)
            y = np.clip(wf.ret[ok], -60, 150)
            rg = Ridge(alpha=1.0 / C).fit(lm._z(X[ok]), y)
            s_tr, s_te = rg.predict(lm._z(X[ok])), rg.predict(lm._z(X[te]))
            coef = dict(zip(cols, map(float, rg.coef_)))
        cut = float(np.quantile(s_tr, skip))
        keep[te] = s_te >= cut
        ch[w] = {k: round(v, 3) for k, v in sorted(coef.items(), key=lambda kv: -abs(kv[1]))[:4]}
    return keep, ch


FP = ("QF", "TQ", "CF")    # the survivors whose direction agrees with F's live columns (r2-live; ML is not in F)


def _combos():
    v = {}
    for a, b in combinations(SURV, 2):
        v[f"{a}|{b}"] = ("or", (a, b))
    v["OR_all"] = ("or", tuple(SURV))
    v["OR_greedy"] = ("greedy", SURV)
    v["vote>=2"] = ("vote", (2, SURV))
    v["vote>=3"] = ("vote", (3, SURV))
    v["vote_k"] = ("vote", (None, SURV))
    for t in ("grad", "ret"):
        for sk in (0.2, 0.3, 0.4):
            v[f"logit_{t}_skip{int(sk * 100)}"] = ("logit", (t, sk, SURV))
    # added after r2-live's note (the copy-trade shares go the wrong way on F), before any combination was scored
    v["QF|TQ|CF"] = ("or", FP)
    v["OR3_joint"] = ("joint", FP)
    v["QF|TQ|CF|ML"] = ("or", FP + ("ML",))
    v["OR_greedy_F"] = ("greedy", FP + ("ML",))
    v["vote>=2_F"] = ("vote", (2, FP))
    v["vote_k_F"] = ("vote", (None, FP + ("ML",)))
    for sk in (0.2, 0.3, 0.4):
        v[f"logit_grad_F_skip{int(sk * 100)}"] = ("logit", ("grad", sk, FP))
    return v


def variants():
    """Every variant scored, in order (counted in RESULTS.md): name -> (kind, arg, mode). Combinations run in both
    modes: tuned (every survivor's cut re-chosen per fold: the headline) and @fixed (round 1's own cuts)."""
    v = {}
    for s_ in SURV:
        v[s_] = ("single", s_, "fixed")
    for s_ in SURV:
        v[f"{s_}_tuned"] = ("tuned", s_, "tuned")
    for name, (k, a) in _combos().items():
        v[name] = (k, a, "tuned")
    for name, (k, a) in _combos().items():
        v[name + "@fixed"] = (k, a, "fixed")
    return v


def run_variant(wf: WF, kind, arg):
    if kind == "single":
        return proc_single(wf, arg)
    if kind == "tuned":
        return proc_tuned(wf, arg)
    if kind == "or":
        return proc_or(wf, arg)
    if kind == "greedy":
        return proc_greedy(wf, arg)
    if kind == "vote":
        return proc_vote(wf, *arg)
    if kind == "joint":
        return proc_joint(wf, arg)
    if kind == "logit":
        return proc_logit(wf, *arg)
    if kind == "triple_or":
        return proc_or(wf, arg)
    raise ValueError(kind)


def _jsonable(x):
    if isinstance(x, dict):
        return {str(k): _jsonable(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_jsonable(v) for v in x]
    if isinstance(x, (np.floating, float)):
        return None if not math.isfinite(float(x)) else float(x)
    if isinstance(x, (np.integer,)):
        return int(x)
    if isinstance(x, np.bool_):
        return bool(x)
    return x


def wf_all(only=None):
    import warnings
    warnings.filterwarnings("ignore")
    e = table()
    wfs = {"tuned": WF(e, mode="tuned"), "fixed": WF(e, mode="fixed")}
    wfs["fixed"]._ml = wfs["tuned"].ml()                     # one model fit per fold, shared
    res, keeps = {}, {}
    vs = variants()
    for name, (kind, arg, mode) in vs.items():
        if only and name not in only:
            continue
        keep, ch = run_variant(wfs[mode], kind, arg)
        sc = score(e, keep, name, ch)
        res[name] = sc
        keeps[name] = keep
        print(line(sc), flush=True)
        if ch is not None:
            print("   choice by fold:", json.dumps(_jsonable(ch))[:600], flush=True)
    if not only:
        (CACHE / "wf_results.json").write_text(json.dumps(_jsonable(res), indent=1))
        pd.DataFrame(keeps).assign(mint=e["mint"], day=e["day"]).to_parquet(CACHE / "wf_keeps.parquet", index=False)
    print(f"variants scored: {len(res)}")
    return res


def null(name: str, n: int, seed: int = 11, n_seeds: int = 5):
    """The same-share random skip: outcomes (ret, ret_look, grad) shuffled among the same day's buys, the whole
    procedure re-run (every cut, subset, weight and model chosen again); the stitched lift of each shuffle.
    n_seeds: LightGBM seeds a fold in the shuffles (1 is ~5x faster; the real run always uses 5)."""
    import warnings
    warnings.filterwarnings("ignore")
    e = table()
    kind, arg, mode = variants()[name]
    rng = np.random.default_rng(seed)
    days = e["day"].to_numpy()
    groups = [np.nonzero(days == d)[0] for d in sorted(set(days))]
    real_keep, _ = run_variant(WF(e, mode=mode), kind, arg)
    real = score(e, real_keep, name, boot=10)
    lifts, lifts_look, shares = [], [], []
    for i in range(n):
        perm = np.arange(len(e))
        for g in groups:
            perm[g] = g[rng.permutation(len(g))]
        es = e.copy()
        for col in ("ret", "ret_look", "grad"):
            es[col] = e[col].to_numpy()[perm]
        wf = WF(es, seeds=M.SEEDS[:n_seeds], mode=mode)
        keep, _ = run_variant(wf, kind, arg)
        sc = score(es, keep, name, boot=10)
        lifts.append(sc["ret"]["lift"])
        lifts_look.append(sc["ret_look"]["lift"])
        shares.append(sc["kept_share"])
        if (i + 1) % 100 == 0:
            print(f"null {name}: {i + 1}/{n}", flush=True)
    la, lk = np.array(lifts), np.array(lifts_look)
    from scipy.stats import norm
    out = {"name": name, "n": n, "n_seeds": n_seeds, "real_lift": real["ret"]["lift"],
           "real_lift_look": real["ret_look"]["lift"], "real_kept_share": real["kept_share"],
           "null_mean": float(la.mean()), "null_sd": float(la.std()), "null_p95": float(np.quantile(la, 0.95)),
           "null_max": float(la.max()),
           "p_emp": float((1 + (la >= real["ret"]["lift"]).sum()) / (n + 1)),
           "p_normal": float(norm.sf((real["ret"]["lift"] - la.mean()) / la.std())),
           "null_mean_look": float(lk.mean()), "null_sd_look": float(lk.std()),
           "p_emp_look": float((1 + (lk >= real["ret_look"]["lift"]).sum()) / (n + 1)),
           "p_normal_look": float(norm.sf((real["ret_look"]["lift"] - lk.mean()) / lk.std())),
           "null_kept_share": float(np.mean(shares))}
    safe = name.replace("|", "_").replace(">=", "ge").replace("@", "_")
    out["seed"] = seed
    (CACHE / f"null_{safe}_s{seed}_n{n}.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1), flush=True)
    return out


def oos_flags(wf: WF) -> pd.DataFrame:
    """Each survivor's skip flag on the fold weeks' buys as the walk-forward sets it (CF and ML from their fold)."""
    e = wf.e
    out = {s: np.zeros(len(e), bool) for s in SURV}
    for w in wf.fw:
        te = wf.wk == w
        fl = wf.flags_at(w)
        for s in SURV:
            out[s][te] = fl[s][te]
    oos = np.isin(wf.wk, wf.fw)
    return pd.DataFrame(out)[oos].assign(ret=e["ret"].to_numpy()[oos], ret_look=e["ret_look"].to_numpy()[oos],
                                          grad=e["grad"].to_numpy()[oos], day=e["day"].to_numpy()[oos])


def overlap(mode="tuned"):
    e = table()
    wf = WF(e, mode=mode)
    print(f"mode: {mode}")
    F = oos_flags(wf)
    r = F["ret"].to_numpy(float)
    rl = F["ret_look"].to_numpy(float)
    n = len(F)
    print(f"OOS buys {n}, mean ret {r.mean():+.2f}, graduated {np.nanmean(F['grad']):.1%}")
    rows = []
    for s in SURV:
        f = F[s].to_numpy()
        others = np.zeros(n, bool)
        for t in SURV:
            if t != s:
                others |= F[t].to_numpy()
        uniq = f & ~others
        rows.append({"survivor": s, "skip_share": f.mean(), "skipped_mean": r[f].mean(),
                     "skipped_grad": np.nanmean(F["grad"].to_numpy()[f]), "lift": lift_of(r, ~f),
                     "lift_look": lift_of(rl, ~f), "only_it_share": uniq.mean(),
                     "only_it_mean": r[uniq].mean() if uniq.any() else np.nan})
    print(pd.DataFrame(rows).round(3).to_string(index=False))
    M_ = F[SURV].astype(float)
    print("\nphi correlation of the skip flags (OOS buys)")
    print(M_.corr().round(2).to_string())
    print("\nJaccard of the skip sets")
    J = pd.DataFrame(index=SURV, columns=SURV, dtype=float)
    for a in SURV:
        for b in SURV:
            fa, fb = F[a].to_numpy(), F[b].to_numpy()
            J.loc[a, b] = (fa & fb).sum() / max(1, (fa | fb).sum())
    print(J.round(2).to_string())
    print("\nlift of each pair's OR (ret), diagonal = alone; kept share in brackets")
    P = pd.DataFrame(index=SURV, columns=SURV, dtype=object)
    for a in SURV:
        for b in SURV:
            f = F[a].to_numpy() | F[b].to_numpy()
            P.loc[a, b] = f"{lift_of(r, ~f):+.2f} [{1 - f.mean():.0%}]"
    print(P.to_string())
    allf = np.zeros(n, bool)
    for s in SURV:
        allf |= F[s].to_numpy()
    base = lift_of(r, ~allf)
    print(f"\nOR of all six: lift {base:+.2f}, kept {1 - allf.mean():.0%}")
    for s in SURV:
        f = np.zeros(n, bool)
        for t in SURV:
            if t != s:
                f |= F[t].to_numpy()
        print(f"  without {s}: lift {lift_of(r, ~f):+.2f}, kept {1 - f.mean():.0%}  (its marginal {base - lift_of(r, ~f):+.2f})")
    votes = M_.sum(axis=1).to_numpy()
    print("\nby number of flags firing: share, mean ret, graduated")
    for k in range(0, 7):
        m = votes == k
        if m.any():
            print(f"  {k}: {m.mean():.1%}  {r[m].mean():+.2f}%  {np.nanmean(F['grad'].to_numpy()[m]):.1%}")
    F.to_parquet(CACHE / f"oos_flags_{mode}.parquet", index=False)


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "overlap":
        overlap(sys.argv[2] if len(sys.argv) > 2 else "tuned")
    if cmd == "table":
        t = table()
        print(t.shape)
        print(t.isna().sum().to_string())
    elif cmd == "wf":
        wf_all(sys.argv[2:] or None)
    elif cmd == "null":
        null(sys.argv[2], int(sys.argv[3]), n_seeds=int(sys.argv[4]) if len(sys.argv) > 4 else 5,
             seed=int(sys.argv[5]) if len(sys.argv) > 5 else 11)
