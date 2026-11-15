"""filter-tape's study (the quant round, Ideas #404): which of the rule's eligible buys to skip, from the coin's own
trading before the buy. Discovery days only (qlab refuses the rest).

  python study.py screen        each feature: deciles against ret, by week; rank and sign consistency
  python study.py deciles F     one feature's decile table, with its weeks
  python study.py wf            walk-forward single-feature skips (thresholds chosen on earlier weeks only)
  python study.py combos        a few 2-3 feature rules, walk-forward
  python study.py final         the finalists' report lines beside the baseline's

Every threshold is a quantile of the TRAINING weeks' buys, so a rule chosen on weeks 1..k is applied to week k+1
with numbers fixed before that week. The training objective is the skipped buys' summed return clipped at +200%
(one 10x coin in a group otherwise decides it), and a skip is taken only when it gains on the training weeks.
"""

from __future__ import annotations

import itertools
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))

import tape_features as F  # noqa: E402
import qlab  # noqa: E402

CLIP = 200.0
SKIP_SHARES = (0.05, 0.10, 0.20, 0.30)       # the shares a single-feature skip may drop (either tail)
NON_FEATURES = {"mint", "day", "eligible", "bought", "ret", "grad", "entry_ts", "exit_ts", "look_ts", "decision_ts", "t60",
                "reason",
                "D", "week", "y_clip", "jackpot"}
OUT = HERE / "out"


def load(which: str = "eligible") -> pd.DataFrame:
    df = F.build(which="bought")
    df = df[df["ret"].notna()].copy()
    if which == "eligible":
        df = df[df["eligible"]].copy()
    df["week"] = [qlab.week_of(d) for d in df["day"]]
    df["y_clip"] = df["ret"].clip(upper=CLIP)
    df["jackpot"] = df["ret"] >= qlab.JACKPOT
    df["grad"] = df["grad"].astype(float) if "grad" in df else np.nan
    return df.sort_values("D").reset_index(drop=True)


def feature_cols(df) -> list[str]:
    return [c for c in df.columns if c not in NON_FEATURES and pd.api.types.is_numeric_dtype(df[c])
            and df[c].notna().mean() > 0.5 and df[c].nunique() > 2]


def rows_of(df) -> list[dict]:
    return [{"day": d, "ret": r, "mint": m} for d, r, m in zip(df["day"], df["ret"], df["mint"])]


# ------------------------------------------------------------------ screening


def _auc(score, y):
    m = ~(np.isnan(score) | np.isnan(y))
    s, yy = score[m], y[m]
    if yy.min() == yy.max():
        return np.nan
    return stats.mannwhitneyu(s[yy == 1], s[yy == 0]).statistic / ((yy == 1).sum() * (yy == 0).sum())


def screen(df) -> pd.DataFrame:
    """A line a feature: Spearman with ret and clipped ret, AUC for graduating, the weeks agreeing in sign, and the
    bottom and top deciles' mean return against the rest's (weeks where that tail was worse than the rest)."""
    out = []
    weeks = sorted(df["week"].unique())
    for f in feature_cols(df):
        v = df[f].to_numpy(float)
        m = ~np.isnan(v)
        rho = stats.spearmanr(v[m], df["ret"].to_numpy()[m]).statistic
        rho_c = stats.spearmanr(v[m], df["y_clip"].to_numpy()[m]).statistic
        auc = _auc(v, df["grad"].to_numpy(float))
        wk = []
        for w in weeks:
            s = df[(df["week"] == w) & df[f].notna()]
            if len(s) >= 15:
                wk.append(stats.spearmanr(s[f], s["y_clip"]).statistic)
        wk = np.array(wk)
        agree = int(np.sum(np.sign(wk) == np.sign(rho_c))) if len(wk) else 0
        lo, hi = np.nanquantile(v, 0.1), np.nanquantile(v, 0.9)
        rec = {"feature": f, "n": int(m.sum()), "rho_ret": rho, "rho_clip": rho_c, "auc_grad": auc,
               "weeks_agree": f"{agree}/{len(wk)}"}
        for tail, sel in (("lo10", df[f] <= lo), ("hi10", df[f] >= hi)):
            a, b = df[sel], df[~sel & df[f].notna()]
            rec[f"{tail}_mean"] = a["ret"].mean()
            rec[f"{tail}_vs_rest"] = a["ret"].mean() - b["ret"].mean()
            rec[f"{tail}_grad"] = a["grad"].mean()
            worse = 0
            for w in weeks:
                aw, bw = a[a["week"] == w], b[b["week"] == w]
                if len(aw) >= 3 and len(bw) >= 3:
                    worse += int(aw["y_clip"].mean() < bw["y_clip"].mean())
            rec[f"{tail}_weeks_worse"] = worse
        out.append(rec)
    return pd.DataFrame(out).sort_values("rho_clip", key=lambda s: -s.abs()).reset_index(drop=True)


def deciles(df, f, q: int = 10) -> pd.DataFrame:
    d = df[df[f].notna()].copy()
    d["bin"] = pd.qcut(d[f].rank(method="first"), q, labels=False)
    g = d.groupby("bin")
    t = pd.DataFrame({"lo": g[f].min(), "hi": g[f].max(), "n": g.size(), "mean": g["ret"].mean(),
                      "median": g["ret"].median(), "mean_clip": g["y_clip"].mean(), "grad": g["grad"].mean(),
                      "jackpots": g["jackpot"].sum()})
    for w, s in d.groupby("week"):
        t[w[5:]] = s.groupby("bin")["y_clip"].mean()
    return t


# ------------------------------------------------------------------ rules


class Rule:
    """Skip a buy when every condition holds: (feature, '>' or '<', training quantile). Thresholds become numbers
    from the training buys' quantiles; NaN features never skip."""

    def __init__(self, conds):
        self.conds = list(conds)

    def name(self):
        return " & ".join(f"{f}{op}q{qq:.2f}" for f, op, qq in self.conds)

    def fit(self, train):
        self.cuts = [(f, op, float(np.nanquantile(train[f].to_numpy(float), qq))) for f, op, qq in self.conds]
        return self

    def skip(self, df) -> np.ndarray:
        m = np.ones(len(df), bool)
        for f, op, x in self.cuts:
            v = df[f].to_numpy(float)
            m &= (v > x) if op == ">" else (v < x)
        return m

    def describe(self):
        return " & ".join(f"{f} {op} {x:.4g}" for f, op, x in self.cuts)


class AnyRule:
    """Skip a buy when any of its rules would (a union of skips)."""

    def __init__(self, rules):
        self.rules = list(rules)

    def name(self):
        return " | ".join(f"({r.name()})" for r in self.rules)

    def fit(self, train):
        for r in self.rules:
            r.fit(train)
        return self

    def skip(self, df):
        m = np.zeros(len(df), bool)
        for r in self.rules:
            m |= r.skip(df)
        return m

    def describe(self):
        return " | ".join(f"({r.describe()})" for r in self.rules)


def objective(df, skip) -> float:
    """What skipping gains on these buys: minus the skipped buys' summed clipped return, in stakes."""
    return -df.loc[skip, "y_clip"].sum() / 100.0


def single_candidates(f):
    return [Rule([(f, ">", 1 - s)]) for s in SKIP_SHARES] + [Rule([(f, "<", s)]) for s in SKIP_SHARES]


def walk_forward(df, candidates, min_train_weeks: int = 2, min_gain: float = 0.0):
    """Expanding walk-forward by week: on each test week, the candidate that gained most on all earlier weeks (if
    it gained at all), fitted there, applied to the test week. Returns (kept rows of the test weeks, base rows of the
    test weeks, the choices)."""
    weeks = sorted(df["week"].unique())
    kept, base, picks = [], [], []
    for i in range(min_train_weeks, len(weeks)):
        tr, te = df[df["week"] < weeks[i]], df[df["week"] == weeks[i]]
        best, best_gain = None, min_gain
        for r in candidates:
            r.fit(tr)
            g = objective(tr, r.skip(tr))
            if g > best_gain:
                best, best_gain = r, g
        if best is not None:
            best.fit(tr)
            sk = best.skip(te)
            picks.append((weeks[i], best.name(), best.describe(), round(best_gain, 2), float(sk.mean())))
        else:
            sk = np.zeros(len(te), bool)
            picks.append((weeks[i], "keep all", "", 0.0, 0.0))
        kept.append(te[~sk])
        base.append(te)
    return pd.concat(kept), pd.concat(base), picks


def summary(kept, base) -> dict:
    sk = base[~base["mint"].isin(kept["mint"])]
    return {"keep": len(kept) / max(1, len(base)), "n": len(kept), "mean": kept["ret"].mean(),
            "base_mean": base["ret"].mean(), "gain": kept["ret"].mean() - base["ret"].mean(),
            "skipped_mean": sk["ret"].mean() if len(sk) else np.nan, "skipped_n": len(sk),
            "skipped_grad": sk["grad"].mean() if len(sk) else np.nan, "skipped_jackpots": int(sk["jackpot"].sum()),
            "sum_gain": (kept["ret"].sum() - base["ret"].sum()) / 100}


def gain_ci(base_rows, kept_rows, boot: int = 2000, seed: int = 7) -> dict:
    """A filter against the rule it filters, paired by day: the kept buys' mean less every buy's mean, with a 90%
    interval from resampling whole days (the same days for both)."""
    import random

    keep = {(r["mint"], r["day"]) for r in kept_rows}
    by_day: dict = {}
    for r in base_rows:
        by_day.setdefault(r["day"], []).append((r["ret"], (r["mint"], r["day"]) in keep))
    keys = sorted(by_day)

    def g(days_):
        allr = [x for d in days_ for x, _ in by_day[d]]
        kr = [x for d in days_ for x, k in by_day[d] if k]
        return (sum(kr) / len(kr) - sum(allr) / len(allr)) if kr else 0.0

    rng = random.Random(seed)
    gs = sorted(g([keys[rng.randrange(len(keys))] for _ in keys]) for _ in range(boot))
    sk = [x for d in keys for x, k in by_day[d] if not k]
    weeks: dict = {}
    for d in keys:
        weeks.setdefault(qlab.week_of(d), []).append(d)
    return {"gain": g(keys), "lo": gs[int(0.05 * boot)], "hi": gs[int(0.95 * boot)],
            "p": sum(x <= 0 for x in gs) / boot, "skipped": len(sk),
            "skipped_mean": sum(sk) / len(sk) if sk else float("nan"),
            "weeks_up": sum(g(v) > 0 for v in weeks.values()), "weeks": len(weeks)}


def wf_singles(df):
    out = []
    for f in feature_cols(df):
        kept, base, picks = walk_forward(df, single_candidates(f))
        s = summary(kept, base)
        s["feature"] = f
        s["picks"] = "; ".join(f"{w[5:]}:{p[1]}" for w, *p in picks)
        out.append(s)
    return pd.DataFrame(out).sort_values("sum_gain", ascending=False).reset_index(drop=True)


SPLIT = "2026-08-24"        # screen on the weeks before (Aug 10-23), check on the weeks from (Aug 24 - Sep 13)


def split_screen(df, cut: str = SPLIT, feats=None) -> pd.DataFrame:
    """Each feature's best single skip chosen on the weeks before `cut` (thresholds frozen there as numbers), then
    applied unchanged to the weeks from `cut`."""
    tr, te = df[df["week"] < cut], df[df["week"] >= cut]
    recs = []
    for f in feats or feature_cols(df):
        best, bg = None, 0.0
        for r in single_candidates(f):
            r.fit(tr)
            g = objective(tr, r.skip(tr))
            if g > bg:
                best, bg = r, g
        if best is None:
            continue
        best.fit(tr)
        sk, sktr = best.skip(te), best.skip(tr)
        recs.append({"feature": f, "rule": best.describe(), "train_gain": bg, "train_keep": 1 - sktr.mean(),
                     "train_skipped_mean": tr["ret"][sktr].mean(), "test_keep": 1 - sk.mean(),
                     "test_skipped_mean": te["ret"][sk].mean(), "test_gain": te["ret"][~sk].mean() - te["ret"].mean(),
                     "test_skipped_grad": te["grad"][sk].mean()})
    return pd.DataFrame(recs).sort_values("train_gain", ascending=False).reset_index(drop=True)


def pair_candidates(f1, d1, f2, d2):
    """Two features' tails (d: '>' the high tail is bad, '<' the low one): AND at wide tails, OR at narrow ones."""
    def tail(f, d, share):
        return (f, d, 1 - share if d == ">" else share)
    out = [Rule([tail(f1, d1, a), tail(f2, d2, b)]) for a in (0.3, 0.5) for b in (0.3, 0.5)]
    out += [AnyRule([Rule([tail(f1, d1, a)]), Rule([tail(f2, d2, b)])]) for a in (0.05, 0.1) for b in (0.05, 0.1)]
    return out


def wf_pairs(df, shortlist):
    """shortlist: [(feature, direction)]; every pair's candidates in one walk-forward (the pair's form chosen on the
    training weeks too)."""
    out = []
    for (f1, d1), (f2, d2) in itertools.combinations(shortlist, 2):
        kept, base, picks = walk_forward(df, pair_candidates(f1, d1, f2, d2))
        s = summary(kept, base)
        s["pair"] = f"{f1}{d1} {f2}{d2}"
        s["picks"] = "; ".join(f"{w[5:]}:{p[0]}" for w, *p in picks)
        out.append(s)
    return pd.DataFrame(out).sort_values("sum_gain", ascending=False).reset_index(drop=True)


def main():
    pd.set_option("display.width", 250)
    pd.set_option("display.max_columns", 40)
    pd.set_option("display.max_rows", 200)
    pd.set_option("display.float_format", lambda v: f"{v:.3f}")
    OUT.mkdir(exist_ok=True)
    cmd = sys.argv[1] if len(sys.argv) > 1 else "screen"
    df = load()
    print(f"eligible buys with features: {len(df)} on {df['day'].nunique()} days, weeks {sorted(df['week'].unique())}")
    print(qlab.report("baseline (eligible, as loaded)", rows_of(df)))
    if cmd == "screen":
        s = screen(df)
        s.to_csv(OUT / "screen.csv", index=False)
        print(s.to_string())
    elif cmd == "deciles":
        print(deciles(df, sys.argv[2]).to_string())
    elif cmd == "wf":
        s = wf_singles(df)
        s.to_csv(OUT / "wf_singles.csv", index=False)
        print(s.drop(columns=["picks"]).to_string())
    elif cmd == "pairs":                   # pairs f1:> f2:< ...  (the bad tail of each)
        short = [tuple(a.split(":")) for a in sys.argv[2:]]
        s = wf_pairs(df, short)
        s.to_csv(OUT / "wf_pairs.csv", index=False)
        print(s.drop(columns=["picks"]).to_string())
    elif cmd == "final":                   # the frozen finalists on every discovery day, through finalists.py
        import finalists as FI
        tried = int(sys.argv[2]) if len(sys.argv) > 2 else 1
        base = qlab.baseline()
        print(qlab.report("baseline", base, 1))
        cs = qlab.coins()
        look = {(m, d): (None if x != x else float(x)) for m, d, x in zip(cs["mint"], cs["day"], cs["ret_look"])}
        base_look = [look.get((r["mint"], r["day"])) for r in base]
        print(qlab.report("baseline, ret_look", [{**r, "ret": x} for r, x in zip(base, base_look) if x is not None], 1))
        late = [r for r in base if r["day"] >= SPLIT]
        print(qlab.report(f"baseline, check weeks ({SPLIT} on)", late, 1))
        for name, fn in FI.FINALISTS.items():
            rows = [t for d in qlab.days() for t in fn(qlab, d)]
            print(f"{name} keeps {len(rows) / max(1, len(base)):.1%} of the buys")
            print(qlab.report(name, rows, tried))
            print(qlab.report(f"{name}, check weeks ({SPLIT} on)", [r for r in rows if r["day"] >= SPLIT], tried))
            g = gain_ci(base, rows)
            print(f"  {name} against the baseline, by day resampled: gain {g['gain']:+.2f} points a buy (90% "
                  f"{g['lo']:+.2f} to {g['hi']:+.2f}, P(gain<=0) {g['p']:.3f}); skipped {g['skipped']} buys at "
                  f"{g['skipped_mean']:+.2f}% a buy; weeks the filter gained {g['weeks_up']}/{g['weeks']}")
            # the same, priced at the bot's own look (ret_look: bought 2 s after look_ts), on the buys that have it
            bl = [{**r, "ret": x} for r, x in zip(base, base_look) if x is not None]
            keys = {(t["mint"], t["day"]) for t in rows}
            kl = [r for r in bl if (r["mint"], r["day"]) in keys]
            print(qlab.report(f"{name}, ret_look", kl, tried))
            g = gain_ci(bl, kl)
            print(f"  {name} against the baseline on ret_look: gain {g['gain']:+.2f} points a buy (90% {g['lo']:+.2f} "
                  f"to {g['hi']:+.2f}, P(gain<=0) {g['p']:.3f}); skipped {g['skipped']} buys at "
                  f"{g['skipped_mean']:+.2f}% a buy; weeks the filter gained {g['weeks_up']}/{g['weeks']}")
            for half, sel in (("Aug 10-23", lambda d: d < SPLIT), ("Aug 24 - Sep 13", lambda d: d >= SPLIT)):
                parts = []
                for lab_, b_ in (("ret", base), ("ret_look", bl)):
                    bb = [r for r in b_ if sel(r["day"])]
                    kk = [r for r in bb if (r["mint"], r["day"]) in keys]
                    parts.append(f"{lab_} {gain_ci(bb, kk)['gain']:+.2f}")
                print(f"  {name}, {half}: gain " + ", ".join(parts))
    else:
        raise SystemExit(f"unknown command {cmd}")


if __name__ == "__main__":
    main()
