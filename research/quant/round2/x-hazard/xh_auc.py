"""x-hazard: how well never-graduates separate from graduates among the buys still on the curve at a given age
(a diagnostic, not a rule). Leave-one-week-out AUC of a ridge logistic and of boosted trees, by feature set.
Output: out_auc.txt."""

import numpy as np
from sklearn.metrics import roc_auc_score

import xh_panel as xp
import xh_rules as R
from xh_eval import Panel

P = Panel(xp.load_panel())
X = R.design(P)
age = P.df["age"].to_numpy(float)
ng = P.ng[P.coin_of_row]
wk = P.week[P.coin_of_row]
sets = {"price only": ["lage", "x", "dd", "xmin", "xmax", "lunder", "lflat"],
        "flow (post-buy)": R.FEATS_FLOW,
        "flow + holders' selling (post-buy)": R.FEATS_FLOW + R.FEATS_HOLD,
        "all (+ who held at the buy)": R.FEATS_FLOW + R.FEATS_HOLD + R.FEATS_STATIC}
weeks = sorted(set(P.week))
for A in (30, 60, 120, 300, 600):
    r = age == A
    print(f"age {A:>3} s: {r.sum()} buys on the curve, {ng[r].mean():.0%} never graduate")
    for nm, fs in sets.items():
        for kind in ("lin", "gbm"):
            pred = np.full(r.sum(), np.nan)
            idx = np.where(r)[0]
            for w in weeks:
                te = wk[idx] == w
                if te.sum() < 5 or (~te).sum() < 50:
                    continue
                rows = np.zeros(len(P.df), bool)
                rows[idx[~te]] = True
                model = R.fit_model(P, X, rows, "ng", fs, kind)
                pred[te] = R.predict(model, X, idx[te])
            ok = np.isfinite(pred)
            print(f"    {nm:<36} {kind}: AUC {roc_auc_score(ng[idx][ok], pred[ok]):.3f}")
