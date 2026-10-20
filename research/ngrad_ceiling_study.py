"""How well can ANY mix of what the bot records at the buy tell the never-graduates apart? (Oct 20, the owner's
question: spot them before buying)

EXPLORATORY: a ceiling, not a rule. Every single feature has been screened before (research/nevergrad_entry_study.py:
the strongest alone, AUC ~0.59 on F; T's two leads are frozen and read from Oct 24). This asks the next question: if
we combined all of them, how much could a filter be worth on coins it was not fitted on? A low ceiling means a better
filter needs NEW information at the buy (E's wallet clusters, timing of the buys), not more combinations of the old.

DATA: research/shadow_oct16.csv (the home PC's shadow book Sep 25 - Oct 16, already read for F and explored for T: no
held-out data is opened). The rule's closed buys; label = never graduated while held.
FEATURES: only what is known at or before the buy (the trigger's holders and tape, the climb, the creator's record,
the crowd at the buy, age, the high, socials, the hour, minutes from trigger to buy); never the outcome, the paper
bot's fill, anything after the buy, or the bot's own model score. Missing values stay missing (the tree model takes
them as such; the linear model gets the median plus a "missing" flag).
METHOD: time order. Fit on the earliest 2/3 of buys, score the latest 1/3 (a second split: fit on the first half,
score the second). AUC with a bootstrap 90% interval; then the money: skip the riskiest 10 / 20 / 30% of the test
buys by score and compare the test set's mean result over ALL its buys (a skipped buy counts 0), fixed sale (ret_pct)
and the bot's exits (policy_ret_pct). Permutation importance on the test set says which features carry it.

  python research/ngrad_ceiling_study.py
  python research/ngrad_ceiling_study.py --freeze    # writes test M's model (research/ngrad_model_oct20.json), once

RESULTS (Oct 20; 1,340 buys, 208 never graduated (15.5%, -83.9% each); a perfect filter: +13.0 points a buy)
  Spotting them is possible, weakly. Out of time (fit earlier, score later): trees AUC 0.589 [0.532, 0.645] (2/3 ->
  1/3) and 0.572 [0.522, 0.620] (1/2 -> 1/2); linear 0.574 and 0.524 (0.5 = a coin flip). The riskiest 10-20% hold
  21-33% never-graduates against 15-17% in the rest: about a quarter of the never-graduates go with a fifth of the buys.
  Worth money even so: skipping the riskiest 20% adds +4.4 [+2.1, +6.7] and +4.0 [+2.2, +5.9] points a buy (trees),
  against +1.3 and +0.3 for skipping a random 20% (the test periods lost money, so any skip helps a little). The kept
  buys average -2.3% vs -6.3% (2/3 split) and +2.9% vs -1.7% (1/2 split). Under the bot's exits about the same.
  Robust to the model's settings: depth 2-4 x leaf 20-80, both splits, all 18 runs +2.4 to +4.9 points over random.
  What carries it: the trigger's tape (top-10 wallets' share, distinct buyers, trade count, the biggest buy in the last
  5 minutes, buy-count share) and the BOOST-farmer share; the same story as T (a few wallets pushing the coin).
  The bot's own weekly model (grad_p, logistic, fitted from Oct 1, early fits on the old rule's trades) scored these
  buys at AUC 0.492 [0.455, 0.530]: no better than chance, so its "graduation model's top third" variant is no guide.
  FROZEN for test M (research/nevergrad_entry_study.py, pre-registered Oct 20): the trees refitted on all 1,340 buys,
  cut at the riskiest fifth; read on T's window with the next export.
RERUN (Oct 20, after the fourth review: the discovery chose each cut from the TEST period's scores, while M uses a cut
  fixed on its training scores; the random baseline skipped q rather than the share actually flagged; and training
  buys right before the test could still have been open then). Now: cuts from the training scores, the random
  baseline at the flagged share, and the training buys within 8 h of the first test buy left out. Trees, riskiest
  20% by the training cut: split A flags 17% of the test, +4.3 [+2.0, +6.4] points a buy vs a random 17% +1.1; split
  B 19%, +5.1 [+3.1, +7.0] vs +0.3. Never graduated 25% of the flagged vs 17% and 14% kept. The same as before (the
  frozen model M is unchanged). The bot's own model's lines now use a cut too (they had been passed the share).
"""

from __future__ import annotations

import csv
import math
import random
import sys
from pathlib import Path

import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parents[1]
EXPORT = ROOT / "research/shadow_oct16.csv"
# known at or before the buy, filled on enough buys to matter
KNOWN = ["frac", "minutes_to_buy", "age_min", "ath_usd", "below_peak_pct", "creator_graduated_seen",
         "creator_launches_seen", "creator_rugged_seen", "holders_creator_pct", "holders_program_pct",
         "holders_top10_pct", "holders_top1_pct", "hour", "nsfw", "replies", "telegram", "twitter", "website",
         "tape_avg_buy_sol", "tape_big_buy_5m_sol", "tape_buy_count_share_5m", "tape_buyers", "tape_buyers_5m",
         "tape_churn_per_wallet", "tape_flipper_share", "tape_n_trades", "tape_net_5m_sol", "tape_sell_share",
         "tape_top10_share", "tape_top1_share", "tape_vol_1m_sol", "tape_vol_5m_sol", "climb_avg_buy", "climb_bundle",
         "climb_buyers", "climb_s", "climb_sell_pct", "climb_start_sol", "climb_top1_pct", "crowd_buyers",
         "crowd_known", "farm_share", "held_buy_level_s"]
DRAWS, SEED = 2000, 5


def num(x):
    if x in ("True", "False"):
        return float(x == "True")
    try:
        v = float(x)
    except (TypeError, ValueError):
        return math.nan
    return v if math.isfinite(v) else math.nan


def load():
    rows = [r for r in csv.DictReader(open(EXPORT, encoding="utf-8-sig"))
            if r["bought_by_rule"] == "True" and r["closed"] == "True" and r["ret_pct"] not in ("", None)]
    rows.sort(key=lambda r: r.get("buy_time_utc") or r["time_utc"])
    X = np.array([[num(r.get(k)) for k in KNOWN] for r in rows])
    y = np.array([r["graduated"] != "True" for r in rows], dtype=int)
    ret = np.array([num(r["ret_pct"]) for r in rows])
    pol = np.array([num(r["policy_ret_pct"]) if r.get("policy_ret_pct") not in ("", None) else num(r["ret_pct"])
                    for r in rows])
    return rows, X, y, ret, pol


def linear_inputs(Xtr, Xte):
    med = np.nanmedian(Xtr, axis=0)
    med = np.where(np.isnan(med), 0.0, med)

    def fill(X):
        miss = np.isnan(X).astype(float)
        return np.hstack([np.where(np.isnan(X), med, X), miss])
    return fill(Xtr), fill(Xte)


def boot_auc(y, s):
    rng = random.Random(SEED)
    n, out = len(y), []
    for _ in range(DRAWS):
        idx = [rng.randrange(n) for _ in range(n)]
        yy = y[idx]
        if 0 < yy.sum() < n:
            out.append(roc_auc_score(yy, s[idx]))
    out.sort()
    return out[int(0.05 * len(out))], out[int(0.95 * len(out)) - 1]


def skip_value(s, ret, cut):
    """Points a trade over ALL test buys from skipping the buys scored at `cut` or more (skipped = 0), and its
    bootstrap 90% interval. The cut comes from the training scores (fourth review, Oct 20: it was the test period's
    own quantile, which M can't know)."""
    skip = s >= cut
    diff = np.where(skip, -ret, 0.0)            # the change per buy: a skipped buy gives up its result
    rng = random.Random(SEED)
    n = len(diff)
    ms = sorted(float(np.mean(diff[[rng.randrange(n) for _ in range(n)]])) for _ in range(DRAWS))
    return float(np.mean(diff)), ms[int(0.05 * DRAWS)], ms[int(0.95 * DRAWS) - 1], int(skip.sum())


PURGE_S = 8 * 3600.0   # training buys this close to the first test buy may not have settled then: left out


def buy_time(r) -> float:
    from datetime import datetime, timezone
    return datetime.strptime(r.get("buy_time_utc") or r["time_utc"], "%Y-%m-%d %H:%M:%S").replace(
        tzinfo=timezone.utc).timestamp()


def run_split(name, X, y, ret, pol, rows, a):
    # fourth review, Oct 20: training buys whose outcome could still be open when the test period starts are purged
    t0 = buy_time(rows[a])
    keep = np.array([buy_time(r) <= t0 - PURGE_S for r in rows[:a]])
    Xtr, Xte, ytr, yte = X[:a][keep], X[a:], y[:a][keep], y[a:]
    print(f"\n== {name}: fit on {keep.sum()} buys (the last {a - keep.sum()} before the test, within "
          f"{PURGE_S / 3600:g} h of it, purged; {ytr.sum()} never graduated, {rows[0]['time_utc'][:10]} to "
          f"{rows[a - 1]['time_utc'][:10]}), score {len(yte)} ({yte.sum()} never graduated, to "
          f"{rows[-1]['time_utc'][:10]}); test mean {np.mean(ret[a:]):+.1f}% a buy (bot's exits {np.mean(pol[a:]):+.1f}%)")
    models = {
        "trees": HistGradientBoostingClassifier(max_depth=3, learning_rate=0.05, max_iter=200, l2_regularization=1.0,
                                                min_samples_leaf=40, random_state=SEED),
        "linear": make_pipeline(StandardScaler(), LogisticRegression(C=0.1, max_iter=2000)),
    }
    out = {}
    for mname, m in models.items():
        if mname == "linear":
            a_tr, a_te = linear_inputs(Xtr, Xte)
        else:
            a_tr, a_te = Xtr, Xte
        m.fit(a_tr, ytr)
        s = m.predict_proba(a_te)[:, 1]
        s_tr = m.predict_proba(a_tr)[:, 1]
        auc = roc_auc_score(yte, s)
        lo, hi = boot_auc(yte, s)
        print(f"  {mname:6s} AUC {auc:.3f} [{lo:.3f}, {hi:.3f}]  (0.5 = a coin flip)")
        for q in (0.1, 0.2, 0.3):
            cut = np.quantile(s_tr, 1 - q)            # as M: the training scores' quantile, fixed before the test
            sk = s >= cut
            r_te, p_te = ret[a:], pol[a:]
            v, vlo, vhi, k = skip_value(s, r_te, cut)
            pv, plo, phi, _ = skip_value(s, p_te, cut)
            rnd = -sk.mean() * float(np.mean(r_te))   # skipping a random share as large as the flagged one
            print(f"    skip the riskiest {q:.0%} by the training cut ({k}, {sk.mean():.0%} of the test): never "
                  f"graduated {yte[sk].mean():.0%} of them vs "
                  f"{yte[~sk].mean():.0%} kept; kept buys average {np.mean(r_te[~sk]):+.1f}% vs {np.mean(r_te):+.1f}%; "
                  f"{v:+.1f} points a buy [{vlo:+.1f}, {vhi:+.1f}], a random {sk.mean():.0%} {rnd:+.1f} (bot's exits "
                  f"{pv:+.1f} [{plo:+.1f}, {phi:+.1f}])")
        out[mname] = (m, a_te, s)
    m, a_te, s = out["trees"]
    imp = permutation_importance(m, a_te, yte, scoring="roc_auc", n_repeats=20, random_state=SEED)
    top = sorted(zip(KNOWN, imp.importances_mean), key=lambda x: -x[1])[:8]
    print("  what the trees lean on (AUC lost when shuffled): "
          + ", ".join(f"{k} {v:+.3f}" for k, v in top))
    return out


def bots_own_model(rows, y, ret, pol):
    """The bot's weekly graduation model (Ideas #153) scored every trigger after each fit with a model that hadn't
    seen it: its recorded grad_p is out of sample by construction. How did it do?"""
    idx = [i for i, r in enumerate(rows) if r.get("grad_p") not in ("", None)]
    gp = np.array([num(rows[i]["grad_p"]) for i in idx])
    yy, rr = y[idx], ret[idx]
    risk = 1 - gp
    auc = roc_auc_score(yy, risk)
    lo, hi = boot_auc(yy, risk)
    print(f"\n== the bot's own model (grad_p, recorded live, each from a fit that hadn't seen the coin): {len(idx)} buys "
          f"from {rows[idx[0]]['time_utc'][:10]}, {yy.sum()} never graduated; AUC {auc:.3f} [{lo:.3f}, {hi:.3f}]")
    for q in (0.1, 0.2, 0.3):   # its scores are out of sample already; the cut is this period's (a diagnostic)
        cut = np.quantile(risk, 1 - q)
        sk = risk >= cut
        v, vlo, vhi, k = skip_value(risk, rr, cut)
        print(f"    skip its riskiest {q:.0%} ({k}): never graduated {yy[sk].mean():.0%} vs {yy[~sk].mean():.0%} kept; "
              f"{v:+.1f} points a buy [{vlo:+.1f}, {vhi:+.1f}], a random {sk.mean():.0%} "
              f"{-sk.mean() * float(np.mean(rr)):+.1f}")


FROZEN = dict(max_depth=3, learning_rate=0.05, max_iter=200, l2_regularization=1.0, min_samples_leaf=40,
              random_state=SEED)   # the settings of the runs above, chosen before them; not tuned
M_SKIP_SHARE = 0.20               # test M flags the riskiest fifth: the cut is the training scores' 80th percentile


def plain_model(clf, features: list[str]) -> dict:
    """A fitted HistGradientBoostingClassifier as plain numbers (research/ngrad_model.py's format)."""
    trees = [[[float(n["value"]), int(n["feature_idx"]), float(n["num_threshold"]), bool(n["missing_go_to_left"]),
               int(n["left"]), int(n["right"]), bool(n["is_leaf"])] for n in it[0].nodes] for it in clf._predictors]
    return {"features": features, "baseline": float(np.ravel(clf._baseline_prediction)[0]), "trees": trees}


def freeze() -> None:
    """Fit test M's model on every F buy and write it as plain numbers (research/ngrad_model.py scores it)."""
    import hashlib
    import json

    import sklearn

    sys.path.insert(0, str(ROOT / "research"))
    import ngrad_model

    rows, X, y, _, _ = load()
    clf = HistGradientBoostingClassifier(**FROZEN).fit(X, y)
    model = {**plain_model(clf, KNOWN), "trained_on": str(EXPORT.relative_to(ROOT)), "trained_sha256": hashlib.sha256(EXPORT.read_bytes()).hexdigest(),
             "trained_buys": len(rows), "trained_never_graduated": int(y.sum()), "settings": FROZEN,
             "sklearn": sklearn.__version__, "frozen_utc": "2026-10-20"}
    sk = clf.predict_proba(X)[:, 1]
    mine = np.array([ngrad_model.risk(model, [None if np.isnan(v) else float(v) for v in row]) for row in X])
    assert np.max(np.abs(sk - mine)) < 1e-9, "the plain-number model doesn't match scikit-learn"
    model["cut"] = float(np.quantile(mine, 1 - M_SKIP_SHARE))
    ngrad_model.MODEL_FILE.write_text(json.dumps(model), encoding="utf-8")
    print(f"wrote {ngrad_model.MODEL_FILE.name}: {len(model['trees'])} trees, cut {model['cut']:.4f} (flags "
          f"{np.mean(mine >= model['cut']):.0%} of F), matches scikit-learn to {np.max(np.abs(sk - mine)):.1e}")


def main() -> None:
    if "--freeze" in sys.argv:
        freeze()
        return
    rows, X, y, ret, pol = load()
    print(f"{len(rows)} closed rule buys, {y.sum()} never graduated ({y.mean():.1%}); never-graduates averaged "
          f"{np.mean(ret[y == 1]):+.1f}%, graduates {np.mean(ret[y == 0]):+.1f}%; {len(KNOWN)} features known at the buy")
    print(f"  a perfect filter would add {-np.sum(ret[y == 1]) / len(ret):+.1f} points a buy")
    run_split("split A (2/3 then 1/3)", X, y, ret, pol, rows, int(len(rows) * 2 / 3))
    run_split("split B (half then half)", X, y, ret, pol, rows, len(rows) // 2)
    bots_own_model(rows, y, ret, pol)


if __name__ == "__main__":
    main()
