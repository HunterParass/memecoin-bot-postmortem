"""x-hazard: every walk-forward procedure, scored paired against today's rule on the same buys.

  python xh_run.py simple        the insider alarm, CUSUM and BOCPD grids (each fold picks its parameters, or "off",
                                 on the weeks before it)
  python xh_run.py hazard        the hazard models (12 procedures)
  python xh_run.py look <name>   one saved procedure again on ret_look's entries

Every variant goes to out_variants.csv; the stitched gains of each procedure to cache/wf_<name>.npz.
"""

from __future__ import annotations

import csv
import json
import sys
import time
from pathlib import Path

import numpy as np

import xh_panel as xp
import xh_rules as R
from xh_eval import FOLDS, Panel, fmt, summary, _null

HERE = Path(__file__).resolve().parent
CACHE = HERE / "cache"
VAR = HERE / "out_variants.csv"
OUT = HERE / "out_run.txt"


def log(line: str) -> None:
    print(line, flush=True)
    with OUT.open("a") as f:
        f.write(line + "\n")


def record(name: str, family: str, combos: int, s: dict, extra: dict | None = None) -> None:
    new = not VAR.exists()
    with VAR.open("a", newline="") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["name", "family", "combos", "gain", "lo90", "hi90", "folds_pos", "wo_top1", "fired",
                        "ng_caught", "ng", "grad_sold", "grads", "folds", "extra"])
        w.writerow([name, family, combos, round(s["gain"], 3), round(s["lo90"], 3), round(s["hi90"], 3),
                    s["folds_pos"], round(s["gain_wo_top1"], 3), s["fired"], s["ng_caught"], s["ng"],
                    s["grad_sold"], s["grads"], json.dumps({k: round(v, 2) for k, v in s["folds"].items()}),
                    json.dumps(extra or {})])


def gain_of(P: Panel, alarm: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    fa = P.first_alarm(alarm)
    return np.where(fa >= 0, P.sell[np.maximum(fa, 0)] - P.base, 0.0), fa


def wf_grid(P: Panel, gen) -> tuple:
    """gen yields (param name, alarm). Each fold takes the param (or 'off') with the best mean gain on the weeks
    before it."""
    G, FA = {"off": np.zeros(len(P.mints))}, {"off": np.full(len(P.mints), -1)}
    for nm, a in gen:
        G[nm], FA[nm] = gain_of(P, a)
    gain = np.zeros(len(P.mints))
    fa = np.full(len(P.mints), -1)
    chosen = {}
    for w in FOLDS:
        tr, te = P.week < w, P.week == w
        best = max(G, key=lambda k: G[k][tr].mean())
        gain[te], fa[te] = G[best][te], FA[best][te]
        chosen[w] = best
    return gain, fa >= 0, chosen, fa, G


def report(P: Panel, name: str, family: str, combos: int, gain, fired, fa, chosen, null: bool = True) -> dict:
    m = np.isin(P.week, FOLDS)
    s = summary(P, gain, fired, mask=m)
    extra = {"chosen": chosen}
    line = fmt(name, s, combos)
    if s["fired"]:
        age = np.where(fa >= 0, P.df["age"].to_numpy(float)[np.maximum(fa, 0)], np.nan)
        early = (fa >= 0) & (age <= 30) & m
        extra.update({"early_n": int(early.sum()), "early_gain": round(float(gain[early].sum() / m.sum()), 3),
                      "age_med": float(np.nanmedian(age[m & (fa >= 0)]))})
        line += (f"; sales by 30 s after the buy {early.sum()} ({gain[early].sum() / m.sum():+.2f} of the gain), "
                 f"median sale age {extra['age_med']:.0f} s")
    if null and s["fired"]:
        obs, nm, p, q95 = _null(P, fa, P.df["age"].to_numpy(float), np.random.default_rng(5), 300)
        extra.update({"null_mean": round(nm, 3), "null_p": p, "null_q95": round(q95, 3)})
        line += f"; same-share random sale {nm:+.2f} (95th {q95:+.2f}), p {p:.3f}"
    log(line)
    log(f"    chosen by fold: {chosen}")
    record(name, family, combos, s, extra)
    np.savez(CACHE / f"wf_{name}.npz", gain=gain, fired=fired, fa=fa, mints=P.mints)
    return s


# ------------------------------------------------------------------ simple families


def insider_gen(P: Panel):
    for K in ("1", "3", "10"):
        for sh in (0.1, 0.2, 0.3, 0.5, 0.8):
            for age in (0, 60, 120):
                for xc in (None, 1.0):
                    yield f"top{K}>={sh} age>={age} x<{xc}", R.insider_alarm(P, K, sh, age, xc)


def cusum_gen(P: Panel, kaps=(0.0, 0.5, 1.0, 2.0)):
    y = R.step_net(P)
    rs = R.seq_restart(P)
    for kap in kaps:
        S = R.cusum(-y - kap, rs)
        for h in (5, 10, 15, 20, 30, 40):
            yield f"cusum k={kap} h={h}", S >= h


def bocpd_gen(P: Panel, mus=(0.5, 1.0, 2.0, 4.0)):
    y = np.clip(R.step_net(P), -15, 15)
    rs = R.seq_restart(P)
    for lam in (30, 120):
        f = CACHE / f"bocpd_{lam}.npz"
        if f.exists():
            z = np.load(f)
            pr, mu = z["pr"], z["mu"]
        else:
            pr, mu = R.bocpd(y, rs, lam, sigma=3.0, sigma0=5.0)
            np.savez(f, pr=pr, mu=mu)
        for p in (0.5, 0.8):
            for m0 in mus:
                yield f"bocpd lam={lam} p>={p} mu<=-{m0}", (pr >= p) & (mu <= -m0)


def landmark_gen(P: Panel):
    """The time-on-curve hazard in its simplest form (survival table, out_survival.txt): a buy still on the curve
    at age A has a raised chance of never graduating; sell it while its price still holds (x >= X). 'once': checked
    at A only; 'after': the first decision from A on with x >= X."""
    age = P.df["age"].to_numpy(float)
    x = P.df["x"].to_numpy(float)
    for mode in ("once", "after"):
        for A in (30, 60, 90, 120, 180, 300):
            for X in (0.95, 1.0, 1.05, 1.1):
                at = (age == A) if mode == "once" else (age >= A)
                yield f"landmark {mode} A={A} x>={X}", at & (x >= X)


def dead_alarm(P: Panel) -> np.ndarray:
    rl = R.runlen(P.df["x"].to_numpy(float) <= 0.30, R.seq_restart(P))
    return rl * 5 >= 180


def simple(P: Panel, tag: str = "") -> None:
    rs = R.seq_restart(P)
    # fixed references (no fitting)
    for nm, a in (("dead_coin", dead_alarm(P)),
                  ("insider179_asbuilt", R.insider_alarm(P, "10", 0.10, 0, None)),
                  ("insider179_wait120", R.insider_alarm(P, "10", 0.10, 120, None))):
        g, fa = gain_of(P, a)
        m = np.isin(P.week, FOLDS)
        g, fa = np.where(m, g, 0.0), np.where(m, fa, -1)
        report(P, nm + tag, "fixed", 1, g, fa >= 0, fa, {})
    for fam, gen, n in (("insider", insider_gen, 90), ("cusum", cusum_gen, 24), ("bocpd", bocpd_gen, 16)):
        t = time.time()
        gain, fired, chosen, fa, G = wf_grid(P, gen(P))
        report(P, f"wf_{fam}{tag}", fam, n, gain, fired, fa, chosen)
        # the best single combo over the 8 folds in hindsight (for reading only: not out of sample)
        m = np.isin(P.week, FOLDS)
        best = max(G, key=lambda k: G[k][m].mean())
        log(f"    hindsight best {fam} combo: {best} {G[best][m].mean():+.2f} ({time.time() - t:.0f}s)")


# ------------------------------------------------------------------ hazard models

KINDS = [k for k in ("lin", "gbm") if f"--{k}" in sys.argv] or ["lin", "gbm"]
MARGINS = (0.0, -2.0, -5.0, -10.0, -20.0)      # value: sell when holding is predicted worth less than this
DELTAS = (-0.1, 0.0, 0.1, 0.2, 0.3)            # ng: sell when P(never graduates) passes the break-even by this
TAUS = (0.01, 0.02, 0.03, 0.05, 0.1)           # crash: sell when P(halves within 60 s) passes this
RISES = (0.05, 0.1, 0.2, 0.3)                  # rise: ...and P(never graduates) has risen this much since the buy
NGRID = {"ng": len(DELTAS), "crash": len(TAUS), "value": len(MARGINS), "rise": len(RISES)}


def sale_value(x: np.ndarray) -> np.ndarray:
    """A curve sale's net % at x times the entry (the audited costs: buy 1.37%, curve sale 1.37%, fixed 0.31%)."""
    return (x * (1 - 0.0137) * (1 - 0.0137) - 0.0031 - 1) * 100


def wf_hazard(P: Panel, X, target: str, feats: list[str], kind: str) -> tuple:
    gain = np.zeros(len(P.mints))
    fa_st = np.full(len(P.mints), -1)
    chosen = {}
    fixed_fa: dict = {}     # each threshold held fixed over the 8 folds (the models still refitted by fold)
    S = sale_value(P.df["x"].to_numpy(float))

    def alarms_for(model, train_c, rows_apply):
        s = np.full(len(P.df), np.nan)
        s[rows_apply] = R.predict(model, X, rows_apply)
        if target == "value":
            return {f"m{m:g}": (s < m) for m in MARGINS}
        if target == "crash":
            return {f"tau{t:g}": (s >= t) for t in TAUS}
        # the break-even P(never graduates) at this price, from the training weeks' outcomes
        rg, rn = P.base[train_c & ~P.ng].mean(), P.base[train_c & P.ng].mean()
        pstar = np.clip((rg - S) / (rg - rn), 0.0, 1.0)
        if target == "rise":
            # only what happened after the buy: the model's P must have risen since the first decision (5 s)
            s0 = s[P.start][P.coin_of_row]
            return {f"r{r:g}": (s > pstar) & (s - s0 > r) for r in RISES}
        return {f"d{d:+g}": (s - pstar > d) for d in DELTAS}

    for w in FOLDS:
        tr, te = P.week < w, P.week == w
        days = np.unique(P.day[tr])
        cut = days[int(0.7 * len(days))]
        fit_c, val_c = tr & (P.day < cut), tr & (P.day >= cut)
        rf = R.train_rows(P, fit_c)
        m1 = R.fit_model(P, X, rf, target, feats, kind)
        al = alarms_for(m1, fit_c, val_c[P.coin_of_row])
        best, bv = "off", 0.0
        for k, a in al.items():
            g, _ = gain_of(P, a)
            v = g[val_c].mean()
            if v > bv:
                best, bv = k, v
        rf2 = R.train_rows(P, tr)
        m2 = R.fit_model(P, X, rf2, target, feats, kind)
        al2 = alarms_for(m2, tr, te[P.coin_of_row])
        for k, a in al2.items():
            _, fa = gain_of(P, a)
            fixed_fa.setdefault(k, np.full(len(P.mints), -1))[te] = fa[te]
        if best == "off":
            chosen[w] = "off"
            continue
        g, fa = gain_of(P, al2[best])
        gain[te], fa_st[te] = g[te], fa[te]
        chosen[w] = f"{best} (val {bv:+.2f})"
    return gain, fa_st >= 0, chosen, fa_st, fixed_fa


TARGETS = [t for t in ("ng", "crash", "value", "rise") if f"--{t}" in sys.argv] or ["ng", "value", "crash"]


def hazard(P: Panel, tag: str = "", only: str | None = None) -> None:
    X = R.design(P)
    for target in TARGETS:
        for fs_name, feats in (("flow", R.FEATS_FLOW), ("flow+hold", R.FEATS_FLOW + R.FEATS_HOLD),
                               ("all", R.FEATS_FLOW + R.FEATS_HOLD + R.FEATS_STATIC)):
            for kind in KINDS:
                name = f"hz_{target}_{fs_name}_{kind}{tag}"
                if only and name != only + tag:
                    continue
                t = time.time()
                gain, fired, fa, chosen = None, None, None, None
                gain, fired, chosen, fa, fixed_fa = wf_hazard(P, X, target, feats, kind)
                report(P, name, "hazard", NGRID[target], gain, fired, fa, chosen)
                m = np.isin(P.week, FOLDS)
                for k, f in fixed_fa.items():
                    g = np.where(f >= 0, P.sell[np.maximum(f, 0)] - P.base, 0.0)
                    s = summary(P, g, f >= 0, mask=m)
                    log("    fixed " + fmt(f"{name} {k}", s))
                    record(f"{name}@{k}", "hazard-fixed", 1, s)
                    np.savez(CACHE / f"wf_{name}@{k}.npz", gain=g, fired=f >= 0, fa=f, mints=P.mints)
                log(f"    ({time.time() - t:.0f}s)")


if __name__ == "__main__":
    what = sys.argv[1]
    look = "--look" in sys.argv
    df = xp.load_panel()
    P = Panel(df, look=look)
    del df
    tag = "_look" if look else ""
    log(f"=== {what}{tag} {time.strftime('%H:%M:%S')}: {len(P.mints)} buys, today on the folds "
        f"{P.base[np.isin(P.week, FOLDS)].mean():+.2f}")
    if what == "simple":
        simple(P, tag)
    elif what == "landmark":
        # added after reading the survival table (counted: 48 combinations)
        gain, fired, chosen, fa, G = wf_grid(P, landmark_gen(P))
        report(P, f"wf_landmark{tag}", "landmark", 48, gain, fired, fa, chosen)
        m = np.isin(P.week, FOLDS)
        for k in sorted(G, key=lambda k: -G[k][m].mean())[:5]:
            log(f"    hindsight {k}: {G[k][m].mean():+.2f}, folds " +
                " ".join(f"{G[k][P.week == w].mean():+.2f}" for w in FOLDS))
    elif what == "simple2":
        # the first grids' choices sat at their edges (CUSUM's largest drift, BOCPD's largest selling mean):
        # the grids widened, every combination counted (the union is walked forward again)
        def cus():
            yield from cusum_gen(P)
            yield from cusum_gen(P, (3.0, 4.0, 6.0))

        def boc():
            yield from bocpd_gen(P)
            yield from bocpd_gen(P, (6.0, 8.0, 12.0))

        for fam, gen, n in (("cusum2", cus, 42), ("bocpd2", boc, 28)):
            gain, fired, chosen, fa, G = wf_grid(P, gen())
            report(P, f"wf_{fam}{tag}", fam, n, gain, fired, fa, chosen)
            m = np.isin(P.week, FOLDS)
            best = max(G, key=lambda k: G[k][m].mean())
            log(f"    hindsight best {fam} combo: {best} {G[best][m].mean():+.2f}")
    elif what == "hazard":
        hazard(P, tag, sys.argv[2] if len(sys.argv) > 2 and not sys.argv[2].startswith("--") else None)
