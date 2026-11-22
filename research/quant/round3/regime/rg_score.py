"""The regime study's scorer (HYPOTHESES.md here, committed b9e3971 before this ran): does a market state measured
before a day, or at the decision, tell the rule's good stretches from its bad ones? Aug 10 - Oct 16 2026 only.

1. The buys: today's rule, the certification's eligible buys on the 58 days (qlab coins, the look keyed by (mint, day)
   as score_fresh.py does), `ret` and `ret_look`, the decision time D.
2. The states: rg_events.py's mechanism events plus the rule's own closed buys (`own`), each counted from the time it is
   known, on a 15-minute grid over the calendar (Aug 10 - Oct 16) for a 24 h and a 6 h window. A day's state is the
   grid's 24 h value at its midnight (the previous day); a buy's is the grid point at or before its D.
3. The walk-forward: 9 scored ISO weeks (Aug 17 .. Oct 12); each cut from the weeks before it only.
4. The nulls, each re-running the whole selection: N1 the day shuffle (every day's states from a random other day,
   2,000 draws, all variables together), N2 the circular shift (the states k calendar days off, k = 7 .. L - 7).
5. The primary hypotheses (k = 10), the counted search (79 variants) with a family-wise null, the diagnostics.

  QLAB_FINAL_EXAM=1 .venv/bin/python research/quant/round3/regime/rg_score.py [--draws 2000] [--procs 3]
"""

from __future__ import annotations

import argparse
import json
import math
import os
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

os.environ.setdefault("QLAB_DATA", "/home/user/claudebot-combined")
os.environ.setdefault("QLAB_HOLDOUT_FROM", "2099-12-31")
for _k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_k, "1")
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
for _p in (ROOT, ROOT / "research", ROOT / "research" / "quant", ROOT / "research" / "quant" / "round3" / "fresh-data"):
    sys.path.insert(0, str(_p))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

CACHE, OUT = HERE / "cache", HERE / "out"
BLIND = "2026-10-17"
FIRST, LAST = "2026-08-10", "2026-10-16"
STEP = 900.0                                   # the grid: 15 minutes
PER_DAY = int(86400 / STEP)
WIN = {"24h": 86400.0, "6h": 21600.0}
FOLDS = ["2026-08-17", "2026-08-24", "2026-08-31", "2026-09-07", "2026-09-14", "2026-09-21", "2026-09-28",
         "2026-10-05", "2026-10-12"]
QS = (0.25, 1 / 3, 0.5)
REL_DAYS = 14
GS_WAIT_S = 7200.0
SEED = 7

# name: (aggregate, good direction (+1 high is good, -1 low is good) for the primary set or None)
VARS = {"trig": ("rate", +1), "gs": ("mean", +1), "hold": ("median", +1), "own": ("mean", +1),
        "crowd": ("median", -1), "alast": ("median", +1), "farm": ("mean", -1), "pbuy": ("median", +1),
        "grads": ("rate", None), "speed": ("median", None), "crowd_sol": ("median", None),
        "openx": ("median", None), "insta": ("mean", None)}
PRIMARY = ["gs", "hold", "own", "trig", "crowd", "alast", "farm", "pbuy"]      # H1 .. H8; H9 wkend; H10 composite
H_NAMES = {"gs": "H1", "hold": "H2", "own": "H3", "trig": "H4", "crowd": "H5", "alast": "H6", "farm": "H7",
           "pbuy": "H8", "wkend": "H9", "composite": "H10"}
K_PRIMARY = 10


def ts_of(day: str) -> float:
    return datetime.strptime(day, "%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp()


T0 = ts_of(FIRST)
L = int((ts_of(LAST) - T0) / 86400) + 1          # calendar days on the timeline
CAL = [(datetime(2026, 8, 10, tzinfo=timezone.utc) + timedelta(days=i)).strftime("%Y-%m-%d") for i in range(L)]


# ------------------------------------------------------------------------------------------- the buys and the events


def load_buys():
    import qlab
    import score_fresh as sf

    ds = qlab.days("all")
    if any(d >= BLIND for d in ds):
        raise RuntimeError("a day on or after the blind")
    looks, _ = sf.day_file_looks(qlab, ds)
    df, moved = sf.decisions(qlab, ds, looks)
    b = df[df["eligible"].astype(bool)].copy()
    b = b[b["D"].notna() & b["ret"].notna()]
    b["dix"] = [CAL.index(d) for d in b["day"]]
    b["slot"] = np.clip(((b["D"] - (T0 + b["dix"] * 86400.0)) // STEP).astype(int), 0, PER_DAY - 1)
    b["week"] = [qlab.week_of(d) for d in b["day"]]
    b["fold"] = [FOLDS.index(w) if w in FOLDS else -1 for w in b["week"]]
    b["exit_known"] = pd.to_numeric(b["exit_ts"], errors="coerce").fillna(b["D"] + 7200.0)
    return b.sort_values("D").reset_index(drop=True), ds, moved


def events(buys) -> dict:
    """{variable: (known-time array, value array)}: every event a state counts, at the time the bot could know it."""
    co = pd.read_parquet(CACHE / "coins.parquet")
    gr = pd.read_parquet(CACHE / "grads.parquet")
    if (co["day"] >= BLIND).any():
        raise RuntimeError("a coin on or after the blind")
    std = co[co["std"]]
    org = std[~(std["g"].notna() & (std["g"] - std["t60"] <= 1.0))]
    ev = {"trig": (org["t60"].to_numpy(float) + 1.0, np.ones(len(org)))}
    sg = std[std["g"].notna()].drop_duplicates("mint")
    ev["grads"] = (sg["g"].to_numpy(float), np.ones(len(sg)))
    ev["farm"] = (sg["g"].to_numpy(float), ((sg["g"] - sg["created"]) <= 60.0).to_numpy(float))
    ev["insta"] = (sg["g"].to_numpy(float), ((sg["g"] - sg["t60"]) <= 1.0).to_numpy(float))
    rl = co[co["rl"]].drop_duplicates(["mint", "t85"])
    won = rl["g"].notna() & ((rl["g"] - rl["t85"]) <= GS_WAIT_S)
    known = np.where(won, rl["g"], rl["t85"] + GS_WAIT_S)
    ev["gs"] = (known.astype(float), won.to_numpy(float))
    g = gr["g"].to_numpy(float)
    ev["speed"] = (g, (gr["g"] - gr["t85"]).to_numpy(float))
    ev["hold"] = (g + 300.0, gr["hold300"].to_numpy(float))
    ev["openx"] = (g + 5.0, gr["open_x"].to_numpy(float))
    ev["crowd"] = (g + 294.0, gr["crowd"].to_numpy(float))
    ev["crowd_sol"] = (g + 294.0, gr["crowd_sol"].to_numpy(float))
    ev["pbuy"] = (g + 294.0, gr["pbuy"].to_numpy(float))
    boosted = gr["a_n"].to_numpy(float) >= 10
    ev["alast"] = (g[boosted] + 600.0, gr["alast"].to_numpy(float)[boosted])
    ev["own"] = (buys["exit_known"].to_numpy(float), buys["ret"].to_numpy(float))
    return {k: (t[np.isfinite(v)], v[np.isfinite(v)]) for k, (t, v) in ev.items()}


def grids(ev: dict, loaded: set) -> dict:
    """{(variable, window): array (L, PER_DAY)}: the window's aggregate at each grid point, NaN where under half the
    window's hours are on loaded days (a rate is scaled up to the whole window by its loaded share)."""
    tg = T0 + np.arange(L * PER_DAY) * STEP
    load = np.array([CAL[i] in loaded for i in range(L)], float).repeat(PER_DAY)
    cl = np.concatenate([[0.0], np.cumsum(load)])
    out = {}
    for w, span in WIN.items():
        nb = int(span / STEP)
        lo_b = np.maximum(np.arange(L * PER_DAY) - nb, 0)
        cover = (cl[np.arange(L * PER_DAY)] - cl[lo_b]) / nb
        for v, (agg, _) in VARS.items():
            t, x = ev[v]
            o = np.argsort(t)
            t, x = t[o], x[o]
            hi = np.searchsorted(t, tg, "left")
            lo = np.searchsorted(t, tg - span, "left")
            if agg == "rate":
                val = (hi - lo) / np.maximum(cover, 1e-9)
            elif agg == "mean":
                cs = np.concatenate([[0.0], np.cumsum(x)])
                n = hi - lo
                val = np.where(n > 0, (cs[hi] - cs[lo]) / np.maximum(n, 1), np.nan)
            else:
                val = np.array([np.median(x[a:b]) if b > a else np.nan for a, b in zip(lo, hi)])
            val = np.where(cover >= 0.5, val, np.nan)
            out[(v, w)] = val.reshape(L, PER_DAY)
    return out


# ------------------------------------------------------------------------------------------- the walk-forward


class Lab:
    """Everything a walk-forward needs, as arrays; `run(mapping)` scores every variant under one day mapping."""

    def __init__(self, buys, grid: dict, loaded: set):
        self.ret = buys["ret"].to_numpy(float)
        self.look = buys["ret_look"].to_numpy(float)
        self.dix = buys["dix"].to_numpy(int)
        self.slot = buys["slot"].to_numpy(int)
        self.fold = buys["fold"].to_numpy(int)
        self.day = buys["day"].to_numpy()
        self.grid = grid
        self.loaded = np.array([CAL[i] in loaded for i in range(L)])
        self.fold_start = np.array([CAL.index(f) for f in FOLDS])
        self.wkend = np.array([datetime.strptime(d, "%Y-%m-%d").weekday() >= 5 for d in CAL])
        self.oos = self.fold >= 0
        self.variants = [(v, w, s) for v in VARS for w in ("day", "24h", "6h") for s in ("abs", "rel")]

    # -- the states under a mapping m: calendar day -> source calendar day (-1: none)
    def mapped(self, m):
        ok = m >= 0
        out = {}
        for k, a in self.grid.items():
            b = np.full_like(a, np.nan)
            b[ok] = a[m[ok]]
            out[k] = b
        wk = np.zeros(L, bool)
        wk[ok] = self.wkend[m[ok]]
        return out, wk

    def unit_values(self, gm, v, w):
        """(per-buy values, per-calendar-day values or None, the cut's source: (L, n) array)."""
        if w == "day":
            d = gm[(v, "24h")][:, 0]
            return d[self.dix], d, d[:, None]
        a = gm[(v, w)]
        return a[self.dix, self.slot], None, a

    def cuts(self, src, style):
        """Quantiles (0.25, 1/3, 0.5, 2/3, 0.75): abs -> one row a fold (the loaded days before it), rel -> one row a
        calendar day (the REL_DAYS before it)."""
        qq = [0.25, 1 / 3, 0.5, 2 / 3, 0.75]
        if style == "abs":
            out = np.full((len(FOLDS), 5), np.nan)
            for f, s in enumerate(self.fold_start):
                x = src[:s][self.loaded[:s]].ravel()
                x = x[np.isfinite(x)]
                if len(x) >= 3:
                    out[f] = np.quantile(x, qq)
            return out
        out = np.full((L, 5), np.nan)
        for d in range(L):
            a = max(0, d - REL_DAYS)
            x = src[a:d][self.loaded[a:d]].ravel()
            x = x[np.isfinite(x)]
            if len(x) >= 3:
                out[d] = np.quantile(x, qq)
        return out

    @staticmethod
    def _skip(x, lo, hi, direction):
        """Skip on the bad side: direction +1 skips under lo, -1 skips over hi; a missing value or cut keeps."""
        with np.errstate(invalid="ignore"):
            return (x < lo) if direction > 0 else (x > hi)

    def candidate_skip(self, x, cut_rows, direction, qi):
        lo = cut_rows[:, [0, 1, 2][qi]]
        hi = cut_rows[:, [4, 3, 2][qi]]
        s = self._skip(x, lo, hi, direction)
        return np.where(np.isfinite(x) & np.isfinite(lo) & np.isfinite(hi), s, False)

    def walk(self, x, cuts, style, fixed=None):
        """One variant's out-of-sample skip flags. fixed = (direction, qi): no choice; else the direction and the
        skip share chosen on each fold's earlier buys by their in-sample lift."""
        skip = np.zeros(len(x), bool)
        chosen = []
        for f in range(len(FOLDS)):
            te = self.fold == f
            if style == "abs":
                rows_te = np.repeat(cuts[f][None, :], te.sum(), 0)
            else:
                rows_te = cuts[self.dix[te]]
            if fixed is not None:
                d, qi = fixed
            else:
                tr = self.fold < f
                rows_tr = np.repeat(cuts[f][None, :], tr.sum(), 0) if style == "abs" else cuts[self.dix[tr]]
                r_tr, x_tr = self.ret[tr], x[tr]
                base, best = r_tr.mean(), (-np.inf, +1, 1)
                for d in (+1, -1):
                    for qi in range(3):
                        s = self.candidate_skip(x_tr, rows_tr, d, qi)
                        if (~s).sum() == 0 or s.sum() == 0:
                            continue
                        lift = r_tr[~s].mean() - base
                        if lift > best[0] + 1e-12:
                            best = (lift, d, qi)
                d, qi = best[1], best[2]
            chosen.append((d, qi))
            skip[te] = self.candidate_skip(x[te], rows_te, d, qi)
        return skip, chosen

    def composite_skip(self, gm):
        """H10: per fold, each primary day state z-scored on the training days in its good direction, averaged; skip
        the bad third (the training days' composite)."""
        days = {v: gm[(v, "24h")][:, 0] for v in PRIMARY}
        skip = np.zeros(len(self.ret), bool)
        for f, s in enumerate(self.fold_start):
            tr = np.arange(L) < s
            tr &= self.loaded
            z = []
            for v in PRIMARY:
                a = days[v]
                mu, sd = np.nanmean(a[tr]), np.nanstd(a[tr])
                if not np.isfinite(sd) or sd <= 0:
                    continue
                z.append(VARS[v][1] * (a - mu) / sd)
            with np.errstate(all="ignore"):
                comp = np.nanmean(np.vstack(z), 0) if z else np.full(L, np.nan)
            x = comp[tr]
            x = x[np.isfinite(x)]
            if len(x) < 3:
                continue
            cut = np.quantile(x, 1 / 3)
            te = self.fold == f
            cv = comp[self.dix[te]]
            skip[te] = np.isfinite(cv) & (cv < cut)
        return skip

    def primary(self, gm, wk):
        out = {}
        for v in PRIMARY:
            x, _, src = self.unit_values(gm, v, "day")
            sk, _ = self.walk(x, self.cuts(src, "abs"), "abs", fixed=(VARS[v][1], 1))
            out[H_NAMES[v]] = sk
        out["H9"] = np.where(self.oos, wk[self.dix], False)
        out["H10"] = self.composite_skip(gm)
        return out

    def search(self, gm, wk):
        out = {}
        cache = {}
        for v, w, s in self.variants:
            x, _, src = self.unit_values(gm, v, w)
            key = (v, w, s)
            if (v, w, s) not in cache:
                cache[key] = self.cuts(src, s)
            sk, ch = self.walk(x, cache[key], s)
            out[f"{v}|{w}|{s}"] = (sk, ch)
        out["wkend|day|fixed"] = (np.where(self.oos, wk[self.dix], False), None)
        return out

    def lift(self, skip, col="ret"):
        r = (self.ret if col == "ret" else self.look)
        m = self.oos & np.isfinite(r)
        k = m & ~skip
        if k.sum() == 0:
            return np.nan
        return r[k].mean() - r[m].mean()

    def run(self, m, with_search=True):
        gm, wk = self.mapped(m)
        res = {k: self.lift(s) for k, s in self.primary(gm, wk).items()}
        if with_search:
            res.update({k: self.lift(s) for k, (s, _) in self.search(gm, wk).items()})
        return res

    # -- the full read of one skip set
    def read(self, skip, boot: int = 2000):
        m = self.oos
        r, lk = self.ret[m], self.look[m]
        s = skip[m]
        days = self.day[m]
        folds = self.fold[m]
        out = {"n": int(m.sum()), "kept_share": float((~s).mean()), "lift": float(r[~s].mean() - r.mean()),
               "kept_mean": float(r[~s].mean()), "all_mean": float(r.mean())}
        ok = np.isfinite(lk)
        out["lift_look"] = float(lk[ok & ~s].mean() - lk[ok].mean())
        order = np.argsort(r)
        keep = np.ones(len(r), bool)
        keep[order[len(r) - len(r) // 100:]] = False
        out["lift_wo_top1pct"] = float(r[keep & ~s].mean() - r[keep].mean())
        fl = []
        for f in range(len(FOLDS)):
            q = folds == f
            fl.append(float(r[q & ~s].mean() - r[q].mean()) if (q & ~s).any() else 0.0)
        out["fold_lift"] = [round(x, 2) for x in fl]
        out["fold_kept"] = [round(float((~s[folds == f]).mean()), 2) for f in range(len(FOLDS))]
        out["folds_up"] = int(sum(x > 0 for x in fl))
        # reported beside (added after the registration): each fold's share of the stitched lift, the buys centred
        # on the out-of-sample mean, so a wholly skipped bad week counts for the rule (the registered per-fold lift
        # scores it 0)
        kk = (~s).astype(float)
        w_ = kk / max(kk.sum(), 1.0) - 1.0 / len(r)
        cf = [float(((r[folds == f] - r.mean()) * w_[folds == f]).sum()) for f in range(len(FOLDS))]
        out["fold_contrib"] = [round(x, 2) for x in cf]
        out["folds_contrib_up"] = int(sum(x > 0 for x in cf))
        keys = sorted(set(days))
        di = {d: i for i, d in enumerate(keys)}
        ix = np.array([di[d] for d in days])
        ks = np.bincount(ix, r * ~s, len(keys))
        kn = np.bincount(ix, (~s).astype(float), len(keys))
        als, aln = np.bincount(ix, r, len(keys)), np.bincount(ix, None, len(keys)).astype(float)
        pick = np.random.default_rng(SEED).integers(0, len(keys), (boot, len(keys)))
        bl = ks[pick].sum(1) / np.maximum(kn[pick].sum(1), 1) - als[pick].sum(1) / aln[pick].sum(1)
        bl.sort()
        out["lo90"], out["hi90"] = float(bl[int(0.05 * boot)]), float(bl[int(0.95 * boot)])
        return out


def mapping_shuffle(rng, loaded_ix):
    m = np.full(L, -1)
    m[loaded_ix] = rng.permutation(loaded_ix)
    return m


def mapping_shift(k):
    return (np.arange(L) - k) % L


def mapping_blocks(rng, mean_block: float = 7.0):
    """N3 (added after the registration, reported beside, no verdict): a stationary block bootstrap of the calendar
    (blocks of whole days, geometric lengths with mean `mean_block`, random starts, wrapping): the states keep their
    persistence within a block and lose their alignment with the outcomes."""
    m = np.empty(L, int)
    d = 0
    while d < L:
        n = int(rng.geometric(1.0 / mean_block))
        start = int(rng.integers(0, L))
        for j in range(min(n, L - d)):
            m[d + j] = (start + j) % L
        d += n
    return m


def _null_chunk(args):
    lab, seeds, kind = args
    out = []
    loaded_ix = np.flatnonzero(lab.loaded)
    for s in seeds:
        rng = np.random.default_rng(s)
        m = mapping_shuffle(rng, loaded_ix) if kind == "N1" else mapping_blocks(rng)
        out.append(lab.run(m))
    return out


# ------------------------------------------------------------------------------------------- diagnostics


def diagnostics(lab: Lab, buys) -> dict:
    out = {}
    dm = buys.groupby("dix")["ret"].mean()
    s = pd.Series(np.nan, index=range(L))
    s.loc[dm.index] = dm.values
    pairs = [(s[i - 1], s[i]) for i in range(1, L) if np.isfinite(s[i - 1]) and np.isfinite(s[i])]
    a = np.array(pairs)
    out["day_lag1_corr"] = float(np.corrcoef(a[:, 0], a[:, 1])[0, 1])
    out["day_lag1_pairs"] = len(pairs)
    wm = buys.groupby("week")["ret"].mean()
    out["week_means"] = {k: round(float(v), 2) for k, v in wm.items()}
    w = wm.to_numpy()
    out["week_lag1_corr"] = float(np.corrcoef(w[:-1], w[1:])[0, 1])
    # the noise in a day's mean: the bootstrap SD of a day's mean, against the spread of the days' means
    sd_noise = []
    for d, x in buys.groupby("dix")["ret"]:
        sd_noise.append(x.std(ddof=1) / math.sqrt(len(x)))
    out["day_mean_sd"] = float(dm.std(ddof=1))
    out["day_mean_noise_sd"] = float(np.sqrt(np.mean(np.square(sd_noise))))
    wsd = [x.std(ddof=1) / math.sqrt(len(x)) for _, x in buys.groupby("week")["ret"]]
    out["week_mean_sd"] = float(wm.std(ddof=1))
    out["week_mean_noise_sd"] = float(np.sqrt(np.mean(np.square(wsd))))
    # the ceilings: skip the worst third of each fold's days known in advance; skip by the week's own mean (the
    # regime known exactly, leave-one-day-out)
    sk = np.zeros(len(lab.ret), bool)
    for f in range(len(FOLDS)):
        q = lab.fold == f
        ddm = pd.Series(lab.ret[q]).groupby(lab.dix[q]).mean()
        bad = set(ddm.sort_values().index[: max(1, round(len(ddm) / 3))])
        sk[q] = np.isin(lab.dix[q], list(bad))
    out["oracle_worst_third_days"] = lab.read(sk)
    wk_sum = buys.groupby("week")["ret"].agg(["sum", "count"])
    d_sum = buys.groupby("dix")["ret"].agg(["sum", "count"])
    loo = np.array([(wk_sum.loc[w, "sum"] - d_sum.loc[d, "sum"])
                    / max(1, wk_sum.loc[w, "count"] - d_sum.loc[d, "count"])
                    for w, d in zip(buys["week"], buys["dix"])])
    sk = np.zeros(len(lab.ret), bool)
    for f in range(len(FOLDS)):
        q = lab.fold == f
        tr = lab.fold < f
        cut = np.quantile(loo[tr], 1 / 3) if tr.any() else -np.inf
        sk[q] = loo[q] < cut
    out["oracle_week_regime"] = lab.read(sk)
    # each day state against the day's and the week's mean (Spearman; 58 days, 10 weeks: a week-level |rho| needs
    # ~0.65 for p < 0.05 on its own)
    from scipy.stats import spearmanr

    cor = {}
    wk_of = {i: buys.loc[buys["dix"] == i, "week"].iloc[0] for i in dm.index}
    for v in VARS:
        st = lab.grid[(v, "24h")][:, 0]
        ok = [i for i in dm.index if np.isfinite(st[i])]
        rd = spearmanr([st[i] for i in ok], [dm[i] for i in ok])
        wv = pd.DataFrame({"w": [wk_of[i] for i in ok], "s": [st[i] for i in ok]}).groupby("w")["s"].mean()
        rw = spearmanr(wv.to_numpy(), wm.loc[wv.index].to_numpy())
        cor[v] = {"days": len(ok), "rho_day": round(float(rd.statistic), 3), "p_day": round(float(rd.pvalue), 4),
                  "weeks": len(wv), "rho_week": round(float(rw.statistic), 3), "p_week": round(float(rw.pvalue), 4),
                  "week_state": {k: round(float(x), 4) for k, x in wv.items()}}
    out["state_vs_result"] = cor
    return out


# ------------------------------------------------------------------------------------------- main


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--draws", type=int, default=2000)
    ap.add_argument("--procs", type=int, default=3)
    args = ap.parse_args(argv)
    if os.environ.get("QLAB_FINAL_EXAM") != "1":
        print("set QLAB_FINAL_EXAM=1 (only to unlock Oct 7 - 16; the fresh test is spent)")
        return 2
    t0 = time.time()
    OUT.mkdir(exist_ok=True)
    buys, ds, moved = load_buys()
    loaded = set(ds)
    print(f"{len(buys)} eligible buys on {buys['day'].nunique()} days; D moved by the day-keyed look: {moved}")
    old = buys[buys["day"] < "2026-10-07"]
    fresh = buys[buys["day"] >= "2026-10-07"]
    print(f"old {len(old)} buys {old['ret'].mean():+.2f}%, fresh {len(fresh)} buys {fresh['ret'].mean():+.2f}%")
    ev = events(buys)
    grid = grids(ev, loaded)
    lab = Lab(buys, grid, loaded)
    ident = np.arange(L)
    gm, wk = lab.mapped(ident)
    prim = lab.primary(gm, wk)
    srch = lab.search(gm, wk)
    res = {"what": "the regime study (HYPOTHESES.md, b9e3971)", "n_buys": len(buys), "days": len(ds),
           "oos_buys": int(lab.oos.sum()), "base_oos_mean": float(lab.ret[lab.oos].mean()),
           "primary": {k: lab.read(s) for k, s in prim.items()},
           "search": {k: {**lab.read(s), "chosen": ch} for k, (s, ch) in srch.items()}}
    res["diagnostics"] = diagnostics(lab, buys)
    real = lab.run(ident)
    print(f"real run in {time.time() - t0:.0f} s; N2 (circular shift)...")
    shifts = list(range(7, L - 6))
    n2 = [lab.run(mapping_shift(k)) for k in shifts]
    print(f"N2 done ({len(shifts)} shifts, {time.time() - t0:.0f} s); N1 ({args.draws} draws, {args.procs} procs)...")
    from multiprocessing import Pool

    seeds = list(range(1000, 1000 + args.draws))
    with Pool(args.procs) as p:
        n1 = [x for part in p.map(_null_chunk, [(lab, seeds[i::args.procs], "N1") for i in range(args.procs)])
              for x in part]
        print(f"N1 done ({time.time() - t0:.0f} s); N3 (block bootstrap, {args.draws} draws)...")
        n3 = [x for part in p.map(_null_chunk, [(lab, seeds[i::args.procs], "N3") for i in range(args.procs)])
              for x in part]
    print(f"N3 done ({time.time() - t0:.0f} s)")
    keys = list(real)
    prim_keys = list(prim)
    for name, null in (("N1", n1), ("N2", n2), ("N3", n3)):
        arr = np.array([[d[k] for k in keys] for d in null], float)
        rv = np.array([real[k] for k in keys], float)
        p = (1 + (np.nan_to_num(arr, nan=-np.inf) >= rv - 1e-12).sum(0)) / (1 + len(null))
        p = np.where(np.isfinite(rv), p, 1.0)
        for k, pv in zip(keys, p):
            blk = res["primary"] if k in prim_keys else res["search"]
            blk[k][f"p_{name}"] = float(pv)
        mx = np.nanmax(arr, 1)
        best = keys[int(np.nanargmax(rv))]
        res[f"familywise_{name}"] = {"best": best, "best_lift": float(np.nanmax(rv)),
                                     "p": float((1 + (mx >= np.nanmax(rv) - 1e-12).sum()) / (1 + len(null))),
                                     "null_max_q95": float(np.quantile(mx, 0.95)),
                                     "null_max_q99": float(np.quantile(mx, 0.99))}
        pa = arr[:, [keys.index(k) for k in prim_keys]]
        res[f"null_{name}_primary_q"] = {k: {"q95": float(np.nanquantile(pa[:, i], 0.95)),
                                             "q995": float(np.nanquantile(pa[:, i], 0.995))}
                                         for i, k in enumerate(prim_keys)}
    for k, r in res["primary"].items():
        r["holds"] = bool(r["lift"] >= 2 and r["lo90"] > 0 and r.get("p_N1", 1) < 0.05 / K_PRIMARY
                          and r.get("p_N2", 1) <= 1 / (1 + len(shifts)) + 1e-12 and r["folds_up"] >= 6
                          and r["kept_share"] >= 0.5 and r["lift_look"] > 0 and r["lift_wo_top1pct"] > 0)
    res["variants"] = {"primary": len(prim), "search": len(srch), "total": len(prim) + len(srch)}
    res["n2_shifts"] = len(shifts)
    res["n1_draws"] = len(n1)
    res["n3_draws"] = len(n3)
    res["seconds"] = round(time.time() - t0)
    # day states for the record (mechanism and own), and the per-day means for the table
    dayst = {v: [None if not np.isfinite(x) else round(float(x), 4) for x in grid[(v, "24h")][:, 0]] for v in VARS}
    res["day_states"] = {"days": CAL, **dayst}
    (OUT / "score.json").write_text(json.dumps(res, indent=1, default=float))
    print(report(res))
    return 0


def report(res: dict) -> str:
    lines = [f"base: {res['oos_buys']} out-of-sample buys, mean {res['base_oos_mean']:+.2f}%"]
    for k, r in res["primary"].items():
        lines.append(f"{k}: lift {r['lift']:+.2f} (90% {r['lo90']:+.2f} to {r['hi90']:+.2f}), "
                     f"look {r['lift_look']:+.2f}, w/o top1% {r['lift_wo_top1pct']:+.2f}, "
                     f"kept {r['kept_share']:.0%} at {r['kept_mean']:+.2f}%, "
                     f"folds up {r['folds_up']}/9 (contrib {r['folds_contrib_up']}/9), p N1 "
                     f"{r.get('p_N1', float('nan')):.4f} N2 {r.get('p_N2', float('nan')):.3f} N3 "
                     f"{r.get('p_N3', float('nan')):.4f} -> {'HOLDS' if r['holds'] else 'no'}")
    top = sorted(res["search"].items(), key=lambda kv: -kv[1]["lift"])[:8]
    lines.append("search, the best 8 by lift:")
    for k, r in top:
        lines.append(f"  {k}: lift {r['lift']:+.2f} (90% {r['lo90']:+.2f} to {r['hi90']:+.2f}), look "
                     f"{r['lift_look']:+.2f}, kept {r['kept_share']:.0%}, folds up {r['folds_up']}/9, p N1 "
                     f"{r.get('p_N1', float('nan')):.4f} N2 {r.get('p_N2', float('nan')):.3f} N3 "
                     f"{r.get('p_N3', float('nan')):.4f}")
    for n in ("N1", "N2", "N3"):
        f = res[f"familywise_{n}"]
        lines.append(f"family-wise {n}: best {f['best']} {f['best_lift']:+.2f}, p {f['p']:.3f} (null max q95 "
                     f"{f['null_max_q95']:+.2f}, q99 {f['null_max_q99']:+.2f})")
    d = res["diagnostics"]
    lines.append(f"persistence: day lag-1 corr {d['day_lag1_corr']:+.2f} ({d['day_lag1_pairs']} pairs), week lag-1 "
                 f"{d['week_lag1_corr']:+.2f}; day-mean SD {d['day_mean_sd']:.1f} vs noise "
                 f"{d['day_mean_noise_sd']:.1f}; "
                 f"week-mean SD {d['week_mean_sd']:.1f} vs noise {d['week_mean_noise_sd']:.1f}")
    for k in ("oracle_worst_third_days", "oracle_week_regime"):
        r = d[k]
        lines.append(f"{k}: lift {r['lift']:+.2f} (90% {r['lo90']:+.2f} to {r['hi90']:+.2f}), "
                     f"kept {r['kept_share']:.0%} at {r['kept_mean']:+.2f}%")
    return "\n".join(lines)


if __name__ == "__main__":
    raise SystemExit(main())
