"""Round 9, score: the walk-forward test of the five frozen candidate scores (PLAN.md section 5).

Reads research/shadow_oct16.csv only (triggers Sept 25 - Oct 16 2026, already-read exploratory data) and refuses any
row on or after 2026-10-17 00:00 UTC. Fits each fitted candidate (scores.py) on the earlier weeks' rule buys, scores
the next week, and judges every candidate's skip of its bottom 20% / 30% against a random skip of the same size
within each day. Writes out/results.md and out/results.json. Deterministic (seed 9); about a minute on one core.

  python -I research/quant/round9/score/walkforward.py
"""

from __future__ import annotations

import csv
import json
import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from sklearn.metrics import roc_auc_score

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(HERE))

import scores as S  # noqa: E402

from memebot.strategy.boost import decision_class  # noqa: E402

EXPORT = ROOT / "research/shadow_oct16.csv"
BLIND = "2026-10-17"                      # nothing on or after this is ever read
WEEKS = (("W1", "2026-09-25", "2026-10-02"), ("W2", "2026-10-02", "2026-10-09"), ("W3", "2026-10-09", "2026-10-17"))
FOLDS = ((("W1",), "W2"), (("W1", "W2"), "W3"))
SEED, DRAWS, BOOT = 9, 20000, 2000
QS = (0.2, 0.3)
ALPHA = 0.05 / 5
JACKPOT = 100.0
POPS = {"B day": ("B", True), "A day": ("A", True), "B all hours": ("B", False)}
PRIMARY = "B day"
PIDX = {p: i for i, p in enumerate(POPS)}


@dataclass
class Buy:
    t: str
    week: str
    hour: int
    bot: bool          # population B: the bot's own look passed the rule
    res: float
    never: bool
    jack: bool
    f: dict

    @property
    def day(self) -> str:
        return self.t[:10]


def num(x) -> float | None:
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return None if np.isnan(v) else v


def load(path: Path = EXPORT) -> list[Buy]:
    """Every closed rule buy (population A) with its result, its week and its at-buy features."""
    out = []
    with path.open(encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            if r["time_utc"] >= BLIND:
                raise SystemExit(f"a trigger on or after {BLIND} in {path.name}: this study never reads it")
            res = num(r.get("policy_ret_pct"))
            res = res if res is not None else num(r.get("ret_pct"))
            if r.get("bought_by_rule") != "True" or r.get("closed") != "True" or res is None:
                continue
            week = next(n for n, a, z in WEEKS if a <= r["time_utc"][:10] < z)
            out.append(Buy(r["time_utc"], week, int(float(r["hour"])),
                           decision_class(r.get("decision")) in ("bought", "account"), res,
                           r.get("graduated") != "True", res >= JACKPOT, S.parse(r)))
    out.sort(key=lambda b: b.t)
    return out


def in_pop(b: Buy, pop: str) -> bool:
    who, day_only = POPS[pop]
    return (who == "A" or b.bot) and (b.hour >= 6 or not day_only)


def splits_for(train: list[Buy], weeks: tuple[str, ...]) -> list[np.ndarray]:
    """C1's training splits: the training weeks, or one week's two halves by trigger time."""
    if len(weeks) > 1:
        return [np.array([i for i, b in enumerate(train) if b.week == w]) for w in weeks]
    n = len(train)
    return [np.arange(n // 2), np.arange(n // 2, n)]


def skip_mask(score: np.ndarray, q: float, tie: np.ndarray) -> np.ndarray:
    """The bottom round(q x n) by score; ties broken by a fixed random order."""
    k = int(round(q * len(score)))
    order = np.lexsort((tie, score))
    m = np.zeros(len(score), dtype=bool)
    m[order[:k]] = True
    return m


def null_skipped(res: np.ndarray, days: np.ndarray, mask: np.ndarray, rng) -> np.ndarray:
    """DRAWS random skips with the score's count on each day: the summed results of the skipped buys."""
    tot = np.zeros(DRAWS)
    for d in np.unique(days):
        idx = np.flatnonzero(days == d)
        k = int(mask[idx].sum())
        if k == 0:
            continue
        if k == len(idx):
            tot += res[idx].sum()
            continue
        pick = np.argpartition(rng.random((DRAWS, len(idx))), k - 1, axis=1)[:, :k]
        tot += res[idx][pick].sum(axis=1)
    return tot


def auc(y: np.ndarray, s: np.ndarray) -> float:
    return float(roc_auc_score(y, s)) if 0 < y.sum() < len(y) else float("nan")


def aucs(res, never, jack, s) -> dict[str, float]:
    return {"never (low score)": auc(never, -s), "jackpot (high)": auc(jack, s), "result > 0 (high)": auc(res > 0, s)}


def run() -> dict:
    buys = load()
    rng_all = np.random.default_rng(SEED)
    # 1. walk-forward scores: every A row of the test week gets each candidate's 0-100 score
    score: dict[str, np.ndarray] = {c: np.full(len(buys), np.nan) for c in S.CANDIDATES}
    fits = {}
    for train_weeks, test_week in FOLDS:
        tr = [b for b in buys if b.week in train_weeks]
        te_idx = [i for i, b in enumerate(buys) if b.week == test_week]
        sc, info = S.fit_and_score([b.f for b in tr], np.array([b.res for b in tr]),
                                   np.array([b.never for b in tr]), np.array([b.jack for b in tr]),
                                   splits_for(tr, train_weeks), [buys[i].f for i in te_idx])
        for c in S.CANDIDATES:
            score[c][te_idx] = sc[c]
        fits[test_week] = info
    # the two unfitted scores need no fit: W1 is a third week for them (reported, never deciding)
    w1 = [i for i, b in enumerate(buys) if b.week == "W1"]
    for c, fn in ((S.CANDIDATES[3], S.c4_margin), (S.CANDIDATES[4], S.c5_harsh)):
        score[c][w1] = [fn(buys[i].f) for i in w1]

    out = {"base": {}, "skip": {}, "auc": {}, "deciles": {}, "fits": fits, "c5_levels": {}, "bar": {}}
    weeks_by_pop = {p: [w for w, _, _ in WEEKS if w != "W1"] for p in POPS}
    for pop in POPS:
        for w, _, _ in WEEKS:
            sel = [b for b in buys if b.week == w and in_pop(b, pop)]
            if sel:
                r = np.array([b.res for b in sel])
                out["base"][f"{pop}|{w}"] = {"n": len(sel), "mean": float(r.mean()),
                                             "never %": 100 * float(np.mean([b.never for b in sel])),
                                             "jackpot %": 100 * float(np.mean([b.jack for b in sel]))}
    # 2. the skip test against the same-size random skip within each day
    for pop in POPS:
        for ci, c in enumerate(S.CANDIDATES):
            weeks = weeks_by_pop[pop] + (["W1"] if pop == PRIMARY and ci >= 3 else [])
            for q in QS:
                per_week, pooled_obs, pooled_null, pooled_n = {}, 0.0, np.zeros(DRAWS), 0
                for wi, w in enumerate(weeks):
                    idx = np.array([i for i, b in enumerate(buys) if b.week == w and in_pop(b, pop)])
                    res = np.array([buys[i].res for i in idx])
                    days = np.array([buys[i].day for i in idx])
                    s = score[c][idx]
                    tie = np.random.default_rng([SEED, ci, wi, PIDX[pop]]).random(len(idx))
                    mask = skip_mask(s, q, tie)
                    obs_skipped = float(res[mask].sum())
                    null = null_skipped(res, days, mask,
                                        np.random.default_rng([SEED, ci, wi, int(q * 100), PIDX[pop]]))
                    n, total = len(idx), float(res.sum())
                    obs_pt = (total - obs_skipped) / n
                    null_pt = (total - null) / n
                    per_week[w] = {"n": n, "skipped": int(mask.sum()), "keep_all": total / n, "obs": obs_pt,
                                   "null_mean": float(null_pt.mean()), "excess": obs_pt - float(null_pt.mean()),
                                   "p": float((1 + np.sum(null_pt >= obs_pt - 1e-12)) / (1 + DRAWS)),
                                   "skipped_mean": float(res[mask].mean()) if mask.any() else float("nan"),
                                   "kept_mean": float(res[~mask].mean())}
                    if w != "W1":
                        pooled_obs += total - obs_skipped
                        pooled_null += total - null
                        pooled_n += n
                po, pn = pooled_obs / pooled_n, pooled_null / pooled_n
                pooled = {"n": pooled_n, "obs": po, "null_mean": float(pn.mean()), "excess": po - float(pn.mean()),
                          "p": float((1 + np.sum(pn >= po - 1e-12)) / (1 + DRAWS)),
                          "excess_needed_p01": float(np.percentile(pn, 99) - pn.mean()),
                          "halve_excess": (po - float(pn.mean())) / 2}
                out["skip"][f"{pop}|{c}|{int(q * 100)}"] = {"weeks": per_week, "pooled": pooled}
        # 3. AUCs, pooled over the out-of-sample weeks, with day-resampled 95% intervals
        idx = np.array([i for i, b in enumerate(buys) if b.week in ("W2", "W3") and in_pop(b, pop)])
        res = np.array([buys[i].res for i in idx])
        nev = np.array([buys[i].never for i in idx])
        jac = np.array([buys[i].jack for i in idx])
        wk = np.array([buys[i].week for i in idx])
        dy = np.array([buys[i].day for i in idx])
        groups = {w: [np.flatnonzero(dy == d) for d in np.unique(dy[wk == w])] for w in ("W2", "W3")}
        boots = []
        for _ in range(BOOT if pop == PRIMARY else 0):
            pick = np.concatenate([g[j] for w in ("W2", "W3")
                                   for j in rng_all.integers(0, len(groups[w]), len(groups[w]))
                                   for g in [groups[w]]])
            boots.append(pick)
        for c in S.CANDIDATES:
            s = score[c][idx]
            pt = aucs(res, nev, jac, s)
            entry = {}
            bd = [aucs(res[p], nev[p], jac[p], s[p]) for p in boots]
            for k, v in pt.items():
                bs = [x[k] for x in bd if np.isfinite(x[k])]
                entry[k] = [v, float(np.percentile(bs, 2.5)) if bs else None,
                            float(np.percentile(bs, 97.5)) if bs else None]
            for w in ("W2", "W3"):
                m = wk == w
                entry[f"never {w}"] = auc(nev[m], -s[m])
            out["auc"][f"{pop}|{c}"] = entry
            # 4. lift by decile (deciles within each week, pooled)
            dec = np.zeros(len(idx), dtype=int)
            for wi, w in enumerate(("W2", "W3")):
                m = np.flatnonzero(wk == w)
                tie = np.random.default_rng([SEED, S.CANDIDATES.index(c), wi + 1, PIDX[pop]]).random(len(m))
                order = np.lexsort((tie, s[m]))
                pos = np.empty(len(m), dtype=int)
                pos[order] = np.arange(len(m))
                dec[m] = pos * 10 // len(m)
            rows = []
            for d in range(10):
                m = dec == d
                rows.append({"decile": d + 1, "n": int(m.sum()), "mean": float(res[m].mean()),
                             "lift": float(res[m].mean() - res.mean()), "grad %": 100 * float(1 - nev[m].mean()),
                             "jackpot %": 100 * float(jac[m].mean())})
            out["deciles"][f"{pop}|{c}"] = rows
    c5 = S.CANDIDATES[4]
    for w in ("W1", "W2", "W3"):
        sel = [i for i, b in enumerate(buys) if b.week == w and in_pop(b, PRIMARY)]
        lv = {}
        for i in sel:
            lv[int(score[c5][i])] = lv.get(int(score[c5][i]), 0) + 1
        out["c5_levels"][w] = dict(sorted(lv.items()))
    reasons: dict[str, int] = {}
    for b in buys:
        if b.week in ("W2", "W3") and in_pop(b, PRIMARY):
            for name in S.c5_reasons(b.f):
                reasons[name] = reasons.get(name, 0) + 1
    out["c5_reasons"] = reasons
    # C5's parts one by one (descriptive, never deciding): flagged buys against the rest, by week
    parts = {}
    for name, hit in S.C5_RULES:
        for w in ("W1", "W2", "W3"):
            sel = [b for b in buys if b.week == w and in_pop(b, PRIMARY)]
            yes = [b for b in sel if hit(b.f)]
            no = [b.res for b in sel if not hit(b.f)]
            parts[f"{name}|{w}"] = {"n": len(yes), "share %": 100 * len(yes) / max(1, len(sel)),
                                    "flagged": float(np.mean([b.res for b in yes])) if yes else None,
                                    "rest": float(np.mean(no)) if no else None,
                                    "never % flagged": 100 * float(np.mean([b.never for b in yes])) if yes else None}
    out["c5_parts"] = parts
    # 5. the bar (PLAN.md section 5), on the primary population
    for c in S.CANDIDATES:
        ok, why = True, []
        for q in QS:
            sk = out["skip"][f"{PRIMARY}|{c}|{int(q * 100)}"]
            if not sk["pooled"]["p"] < ALPHA:
                ok = False
                why.append(f"{int(q * 100)}%: pooled P {sk['pooled']['p']:.3f}")
            for w in ("W2", "W3"):
                if not sk["weeks"][w]["excess"] > 0:
                    ok = False
                    why.append(f"{int(q * 100)}%: {w} excess {sk['weeks'][w]['excess']:+.2f}")
        out["bar"][c] = {"pass": ok, "fails": why}
    return out


def f2(x, nd=2, sign=True) -> str:
    if x is None or (isinstance(x, float) and not np.isfinite(x)):
        return "-"
    return f"{x:+.{nd}f}" if sign else f"{x:.{nd}f}"


def report(out: dict) -> str:
    L = ["# Round 9, score: walk-forward tables (generated by walkforward.py; do not edit)", ""]
    L += ["## Base: every buy kept (points a buy)", "",
          "| population | week | buys | mean | never-grad % | jackpot % |", "|---|---|---|---|---|---|"]
    for k, v in out["base"].items():
        pop, w = k.split("|")
        L.append(f"| {pop} | {w} | {v['n']} | {f2(v['mean'])} | {v['never %']:.1f} | {v['jackpot %']:.1f} |")
    L += ["", f"## The bar (primary population: {PRIMARY}; pooled P < {ALPHA:g} for 20% AND 30%, excess > 0 in W2 "
          "and W3 for both)", "", "| candidate | pass | why not |", "|---|---|---|"]
    for c, v in out["bar"].items():
        L.append(f"| {c} | {'PASS' if v['pass'] else 'no'} | {'; '.join(v['fails']) or '-'} |")
    for pop in POPS:
        L += ["", f"## Skip test, {pop}: per-trigger points against a same-size random skip within each day", "",
              "Excess = the score's skip minus the random skips' mean, points a trigger (halving: half of it). "
              "'needed' = the excess the null reaches 1% of the time.", "",
              "| candidate | skip | W2 excess (P) | W3 excess (P) | W1 excess (P) | pooled excess | pooled P | needed "
              "| skipped mean / kept mean (pooled weeks) |", "|---|---|---|---|---|---|---|---|---|"]
        for c in S.CANDIDATES:
            for q in QS:
                sk = out["skip"][f"{pop}|{c}|{int(q * 100)}"]
                wk = sk["weeks"]
                cell = {w: (f"{f2(wk[w]['excess'])} ({wk[w]['p']:.3f})" if w in wk else "-") for w in WEEKS_ORDER}
                po = sk["pooled"]
                sm = np.average([wk[w]["skipped_mean"] for w in ("W2", "W3")],
                                weights=[wk[w]["skipped"] for w in ("W2", "W3")])
                km = np.average([wk[w]["kept_mean"] for w in ("W2", "W3")],
                                weights=[wk[w]["n"] - wk[w]["skipped"] for w in ("W2", "W3")])
                L.append(f"| {c} | {int(q * 100)}% | {cell['W2']} | {cell['W3']} | {cell['W1']} | "
                         f"{f2(po['excess'])} | {po['p']:.3f} | {f2(po['excess_needed_p01'])} | "
                         f"{f2(float(sm), 1)} / {f2(float(km), 1)} |")
    L += ["", f"## AUCs, {PRIMARY}, pooled over W2 + W3 [95% interval, whole days resampled within each week]", "",
          "| candidate | never graduates (low score) | jackpot (high) | result > 0 (high) | never: W2 / W3 |",
          "|---|---|---|---|---|"]
    for c in S.CANDIDATES:
        a = out["auc"][f"{PRIMARY}|{c}"]
        cells = [f"{a[k][0]:.3f} [{a[k][1]:.3f}, {a[k][2]:.3f}]" for k in
                 ("never (low score)", "jackpot (high)", "result > 0 (high)")]
        L.append(f"| {c} | {' | '.join(cells)} | {a['never W2']:.3f} / {a['never W3']:.3f} |")
    for pop in ("A day", "B all hours"):
        L += ["", f"AUCs on {pop} (points only): " + "; ".join(
            f"{c.split()[0]} never {out['auc'][f'{pop}|{c}']['never (low score)'][0]:.3f}, jackpot "
            f"{out['auc'][f'{pop}|{c}']['jackpot (high)'][0]:.3f}" for c in S.CANDIDATES)]
    for c in S.CANDIDATES:
        L += ["", f"## Lift by score decile, {PRIMARY}, {c} (decile 1 = lowest score; deciles within each week)", "",
              "| decile | buys | mean | lift | graduated % | jackpot % |", "|---|---|---|---|---|---|"]
        for r in out["deciles"][f"{PRIMARY}|{c}"]:
            L.append(f"| {r['decile']} | {r['n']} | {f2(r['mean'], 1)} | {f2(r['lift'], 1)} | {r['grad %']:.0f} | "
                     f"{r['jackpot %']:.1f} |")
    L += ["", "## The fits", ""]
    for w, info in out["fits"].items():
        L.append(f"- scoring {w}: trained on {info['train_rows']} rule buys ({info['train_never']} never graduated, "
                 f"{info['train_jackpots']} jackpots). C1 kept: {info['c1_kept'] or 'nothing'}. C2's largest weights "
                 f"(+ = more graduates): {info['c2_top']}")
    L += ["", f"## C5's levels ({PRIMARY}): {out['c5_levels']}; its deductions on W2 + W3: {out['c5_reasons']}"]
    L += ["", f"## C5's parts one by one, {PRIMARY} (descriptive): flagged buys' mean vs the rest's, points a buy", "",
          "| part | W1: flagged (n) vs rest | W2 | W3 | never-grad % of flagged W2 / W3 |", "|---|---|---|---|---|"]
    for name, _ in S.C5_RULES:
        cells = []
        for w in ("W1", "W2", "W3"):
            v = out["c5_parts"][f"{name}|{w}"]
            cells.append(f"{f2(v['flagged'], 1)} ({v['n']}) vs {f2(v['rest'], 1)}")
        nv = [out["c5_parts"][f"{name}|{w}"]["never % flagged"] for w in ("W2", "W3")]
        L.append(f"| {name} | {' | '.join(cells)} | {f2(nv[0], 0, False)} / {f2(nv[1], 0, False)} |")
    return "\n".join(L) + "\n"


WEEKS_ORDER = ("W1", "W2", "W3")

if __name__ == "__main__":
    res = run()
    (HERE / "out").mkdir(exist_ok=True)
    (HERE / "out/results.json").write_text(json.dumps(res, indent=1, default=float))
    (HERE / "out/results.md").write_text(report(res))
    print(report(res))
