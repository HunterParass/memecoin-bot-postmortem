"""The weakest-link study, part 2: the entry rule (buy level x the look's check delay) on every daytime trigger of
the 58 pre-blind days, scored as BAR.md fixed before any variant ran.

  python research/quant/round3/weakest/wk_grid.py            (env: see wk_data.py; ~2 threads)
  python research/quant/round3/weakest/wk_grid.py --validate (only today's rule against the data's own look column)

Writes out/grid.md (every variant), out/walkforward.md (the bar), out/decomp.md (where each difference comes from),
out/volume.md (how much a level change gains from buying less of a losing rule).
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import wk_data  # noqa: E402,I001
import wk_sim  # noqa: E402

OUT = HERE / "out"
CACHE = wk_data.CACHE
DRAWS = 2000
N_VARIANTS = 42      # 40 settings + 2 walk-forward procedures (BAR.md)


def key(lv, ck) -> str:
    return f"L{lv * 100:g}_C{ck:g}"


def _day_coins(day: str) -> list[dict]:
    import pickle

    return pickle.loads((CACHE / f"wday_{day}_v{wk_data.V}.pkl").read_bytes())


def _validate_day(day: str) -> tuple:
    """(same decision as the data's look, same scan too, the data bought, coins; the fast look equal to
    history_backtest.look on every setting of the grid: settings x coins compared, unequal)."""
    coins = _day_coins(day)
    same = ts_same = bought = 0
    for c in coins:
        d, p = wk_sim.decide(c, *wk_sim.TODAY)
        bought += c["look"] == "bought"
        if d == c["look"]:
            same += 1
            ts_same += d == "bought" and c["look_ts"] is not None and abs(p - c["look_ts"]) < 1e-6
    cmp = bad = 0
    if day.endswith(("-12", "-28")):    # the full equality check on a few days (the reference is slow)
        for c in coins:
            for lv, ck in wk_sim.full_grid():
                cmp += 1
                bad += wk_sim.decide(c, lv, ck) != wk_sim.decide_ref(c, lv, ck)
    return same, ts_same, bought, len(coins), cmp, bad


def validate(days) -> str:
    from multiprocessing import Pool

    with Pool(3) as pool:
        r = pool.map(_validate_day, days)
    same, ts_same, bought, n, cmp, bad = (sum(x[i] for x in r) for i in range(6))
    return (f"today's rule (85%, 15 s) against the data's own look column: {same} of {n} decisions the same; of the "
            f"{bought} the data's look bought, {ts_same} at the same scan. The fast look against "
            f"history_backtest.look: {bad} of {cmp} (coin, setting) pairs differ")


def _grid_day(args) -> "object":
    day, lat = args
    df = wk_sim.run(_day_coins(day), wk_sim.full_grid(), lat=lat)
    return df.drop(columns=["entry_px", "why"])


def grid_frame(days, lat: float):
    from multiprocessing import Pool

    import pandas as pd

    f = CACHE / f"grid_lat{lat:g}_v{wk_data.V}.parquet"
    if f.exists():
        return pd.read_parquet(f)
    with Pool(3) as pool:
        df = pd.concat(pool.map(_grid_day, [(d, lat) for d in days]), ignore_index=True)
    df["variant"] = [key(a, b) for a, b in zip(df["level"], df["check"])]
    df.to_parquet(f, index=False)
    return df


def wide(df):
    """coins x variants: value, filled (bought and not failed), grad_held."""
    v = df.pivot(index="mint", columns="variant", values="value")
    filled = df.assign(f=df["bought"] & ~df["failed"]).pivot(index="mint", columns="variant", values="f")
    failed = df.pivot(index="mint", columns="variant", values="failed")
    gh = df.pivot(index="mint", columns="variant", values="grad_held")
    meta = df.drop_duplicates("mint").set_index("mint")[["day", "week", "period", "grad"]]
    return v, filled.astype(bool), gh, meta, failed.astype(bool)


class Book:
    """The paired numbers of any per-coin value vector against today's, on a set of coins."""

    def __init__(self, v, filled, meta, n_trig_day: dict):
        self.v, self.filled, self.meta = v, filled, meta
        self.days = sorted(n_trig_day)
        self.n_trig_day = n_trig_day
        self.T = key(*wk_sim.TODAY)

    def gain(self, vals, mask=None, boot: int = DRAWS, seed: int = 11):
        """The per-trigger difference over today's filled buys (points a buy), its 90% interval by days, weeks up."""
        t = self.v[self.T]
        d = vals - t
        fT = self.filled[self.T]
        if mask is not None:
            d, fT = d[mask], fT[mask]
        day = self.meta.loc[d.index, "day"]
        S = d.groupby(day).sum()
        B = fT.groupby(day).sum()
        S = S.reindex(self.days, fill_value=0.0)
        B = B.reindex(self.days, fill_value=0)
        est = S.sum() / max(1, B.sum())
        rng = np.random.default_rng(seed)
        idx = rng.integers(0, len(self.days), size=(boot, len(self.days)))
        Sa, Ba = S.to_numpy(), B.to_numpy()
        bs = np.sort(Sa[idx].sum(1) / np.maximum(1, Ba[idx].sum(1)))
        wk = self.meta.loc[d.index, "week"]
        ws = d.groupby(wk).sum()
        return est, bs[int(0.05 * boot)], bs[int(0.95 * boot)], int((ws > 0).sum()), len(ws)

    def per_trigger(self, vals, mask=None):
        x = vals if mask is None else vals[mask]
        n = sum(self.n_trig_day[d] for d in set(self.meta.loc[x.index, "day"]))
        return x.sum() / n

    def lift_null(self, vname_or_vals, filled_v, mask=None, draws: int = DRAWS, seed: int = 5):
        """(lift a buy, p, buys kept share): the variant's mean a filled buy minus today's, against same-share
        random skips of today's filled buys within each day."""
        vals = vname_or_vals
        fT = self.filled[self.T]
        tv = self.v[self.T]
        if mask is not None:
            vals, filled_v, fT, tv = vals[mask], filled_v[mask], fT[mask], tv[mask]
        day = self.meta.loc[vals.index, "day"]
        mv = vals[filled_v].mean()
        mt = tv[fT].mean()
        lift = mv - mt
        nv = filled_v.groupby(day).sum()
        tvals = {d: x.to_numpy() for d, x in tv[fT].groupby(day[fT])}
        kept = filled_v.sum() / max(1, fT.sum())
        if kept > 1:      # a rule that buys more: no skip to compare with (BAR.md line 3)
            return lift, float("nan"), kept
        rng = np.random.default_rng(seed)
        null = np.empty(draws)
        for i in range(draws):
            tot = cnt = 0.0
            for d, arr in tvals.items():
                k = int(nv.get(d, 0))
                if k:     # a day the variant buys more than today: drawn with replacement (rare)
                    tot += rng.choice(arr, size=k, replace=k > len(arr)).sum()
                    cnt += k
            null[i] = tot / cnt - mt if cnt else 0.0
        p = (1 + (null >= lift).sum()) / (1 + draws)
        return lift, p, kept


def wo_top(book: Book, vals, q: float = 0.99):
    t = book.v[book.T]
    hi = max(np.nanquantile(t, q), np.nanquantile(vals, q))
    keep = (t < hi) & (vals < hi)
    return book.gain(vals, keep)[0]


def table(book: Book, v, filled, gh, meta, v4, failed_w, lines):
    import pandas as pd

    T = book.T
    lines.append("| variant (level, check) | buys | failed | mean a filled buy | never-grad share | grads / "
                 "never-grads mean | points a trigger | gain a buy vs today (90%) | weeks up | w/o top 1% | "
                 "4 s fill | old 48 / fresh 10 | lift a buy, random-skip p | kept |")
    lines.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    rows = []
    for col in v.columns:
        f = filled[col]
        x = v.loc[f, col]
        g = gh.loc[f, col].astype(bool)
        est, lo, hi, wu, wn = book.gain(v[col])
        old = book.gain(v[col], meta["period"] == "old")[0]
        fresh = book.gain(v[col], meta["period"] == "fresh")[0]
        g4 = book.gain(v4[col])[0] if v4 is not None else float("nan")
        lift, p, kept = book.lift_null(v[col], f) if col != T else (0.0, float("nan"), 1.0)
        failed = int(failed_w[col].sum())
        rows.append({"variant": col, "est": est, "lo": lo, "hi": hi, "wu": wu, "lift": lift, "p": p, "kept": kept,
                     "old": old, "fresh": fresh, "g4": g4})
        lines.append(f"| {col}{' (today)' if col == T else ''} | {int(f.sum())} | {failed} | {x.mean():+.2f} | "
                     f"{(~g).mean():.1%} | {x[g].mean():+.1f} / {x[~g].mean():+.1f} | "
                     f"{book.per_trigger(v[col]):+.3f} | {est:+.2f} ({lo:+.2f} to {hi:+.2f}) | {wu}/{wn} | "
                     f"{wo_top(book, v[col]):+.2f} | {g4:+.2f} | {old:+.2f} / {fresh:+.2f} | "
                     f"{lift:+.2f}, {'' if p != p else f'{p:.4f}'} | {kept:.0%} |")
    return pd.DataFrame(rows)


def decomposition(book: Book, v, filled, failed_w, cols, lines):
    T = book.T
    nT = int(filled[T].sum())
    lines.append("| variant | both buy: n, mean change | only today buys: n, today's mean | only the variant buys: n, "
                 "its mean | failed-fee change | sum: gain a buy |")
    lines.append("|---|---|---|---|---|---|")
    for col in cols:
        a, b = filled[col], filled[T]
        both = a & b
        ob, oa = b & ~a, a & ~b
        d_both = (v.loc[both, col] - v.loc[both, T])
        fee = int(failed_w[col].sum() - failed_w[T].sum())
        tot = (d_both.sum() - v.loc[ob, T].sum() + v.loc[oa, col].sum() - fee * wk_sim.FAIL_FEE) / nT
        lines.append(f"| {col} | {int(both.sum())}, {d_both.mean():+.2f} | {int(ob.sum())}, {v.loc[ob, T].mean():+.2f} "
                     f"| {int(oa.sum())}, {v.loc[oa, col].mean():+.2f} | {int(fee):+d} | {tot:+.2f} |")


def walk_forward(book: Book, v, filled, meta, v4, lines):
    import pandas as pd

    T = book.T
    weeks = sorted(meta["week"].unique())
    mean_T = {}
    picks = {"by points a trigger": {}, "by the excess over a random skip": {}}
    for k in range(1, len(weeks)):
        tr = meta["week"].isin(weeks[:k])
        tot = v[tr].sum()
        nF = filled[tr].sum()
        mT = v.loc[tr & filled[T], T].mean()
        mean_T[weeks[k]] = mT
        excess = (tot - tot[T]) - (nF - nF[T]) * mT
        picks["by points a trigger"][weeks[k]] = tot.idxmax()
        picks["by the excess over a random skip"][weeks[k]] = excess.idxmax()
    oos = meta["week"].isin(weeks[1:])
    res = {}
    for name, pk in picks.items():
        col = meta["week"].map(pk)
        vals = pd.Series([v.at[m, c] if isinstance(c, str) else np.nan for m, c in zip(v.index, col)], index=v.index)
        fl = pd.Series([bool(filled.at[m, c]) if isinstance(c, str) else False for m, c in zip(v.index, col)],
                       index=v.index)
        v4s = pd.Series([v4.at[m, c] if isinstance(c, str) else np.nan for m, c in zip(v4.index, col)],
                        index=v4.index) if v4 is not None else None
        est, lo, hi, wu, wn = book.gain(vals, oos)
        old = book.gain(vals, oos & (meta["period"] == "old"))[0]
        fresh = book.gain(vals, oos & (meta["period"] == "fresh"))[0]
        g4 = book.gain(v4s, oos)[0] if v4s is not None else float("nan")
        lift, p, kept = book.lift_null(vals, fl, oos)
        t = book.v[T]
        hi99 = max(np.nanquantile(t[oos], 0.99), np.nanquantile(vals[oos], 0.99))
        wot = book.gain(vals, oos & (t < hi99) & (vals < hi99))[0]
        res[name] = (est, lo, hi, wu, wn, old, fresh, g4, lift, p, kept, wot)
        lines.append(f"### {name}\n")
        lines.append("Picks, week by week: " + ", ".join(f"{w[5:]} {c}" for w, c in sorted(pk.items())) + "\n")
        ok = [est >= 1 and lo > 0, wu >= 6, (p == p and p < 0.05 / N_VARIANTS) or (kept >= 1 and lo > 0),
              wot > 0 and g4 > 0, kept >= 0.5, (old > 0) == (fresh > 0) and old > 0]
        lines.append("| line of the bar | read | holds |")
        lines.append("|---|---|---|")
        lines.append(f"| 1. gain a buy >= +1, 90% above 0 | {est:+.2f} ({lo:+.2f} to {hi:+.2f}) | {ok[0]} |")
        lines.append(f"| 2. weeks up, 6 of 9 | {wu} of {wn} | {ok[1]} |")
        lines.append(f"| 3. lift a buy vs a same-share random skip, p < {0.05 / N_VARIANTS:.4f} | {lift:+.2f}, p "
                     f"{p:.4f} | {ok[2]} |")
        lines.append(f"| 4. without the top 1% / with a 4 s fill | {wot:+.2f} / {g4:+.2f} | {ok[3]} |")
        lines.append(f"| 5. keeps half of today's buys | {kept:.0%} | {ok[4]} |")
        lines.append(f"| 6. same sign, old 48 days and fresh 10 | {old:+.2f} / {fresh:+.2f} | {ok[5]} |")
        lines.append(f"\n**{'CLEARS' if all(ok) else 'does not clear'}**\n")
    return res


def volume(book: Book, v, filled, meta, lines, shares=(0.9, 0.8, 0.7, 0.6, 0.5)):
    """How much a rule that only buys fewer of today's coins (at random) shows on the registered test's measure
    (points a trigger, no buy 0), on days like the old ones, where the rule lost."""
    import pandas as pd

    T = book.T
    rng = np.random.default_rng(347)
    old = meta["period"] == "old"
    tv, fT = v.loc[old, T], filled.loc[old, T]
    day = meta.loc[old, "day"]
    days = sorted(day.unique())
    n_trig = np.array([book.n_trig_day[d] for d in days], float)
    lines.append(f"On the old 48 days today's rule made {tv[fT].mean():+.2f}% a buy, {fT.sum() / n_trig.sum():.3f} "
                 "buys a trigger. A rule that keeps a share of those buys at random, read on the registered level "
                 "test's measure (its minus today's, points a trigger, 28-day windows, the 95% day-resampled interval "
                 "with Bonferroni for two levels):\n")
    lines.append("| share kept at random | mean difference a trigger | share of 28-day windows whose lower end is "
                 "above 0 (a false WIN) |")
    lines.append("|---|---|---|")
    for s in shares:
        diffs, wins = [], 0
        trials = 0
        for _ in range(200):
            keep = rng.random(len(tv)) < s
            d = (np.where(keep, tv.to_numpy(), 0.0) - tv.to_numpy())
            S = pd.Series(d, index=tv.index).groupby(day.to_numpy()).sum().reindex(days)
            S = S.fillna(0.0).to_numpy()
            diffs.append(S.sum() / n_trig.sum())
            for st in range(0, len(days) - 27, 5):
                Sw, Nw = S[st:st + 28], n_trig[st:st + 28]
                idx = rng.integers(0, 28, size=(400, 28))
                bs = np.sort(Sw[idx].sum(1) / Nw[idx].sum(1))
                wins += bs[int(0.0125 * 400)] > 0
                trials += 1
        lines.append(f"| {s:.0%} | {np.mean(diffs):+.3f} | {wins / trials:.0%} |")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--validate", action="store_true")
    a = ap.parse_args()
    u = wk_data.universe()
    days = wk_data.check_days(u["day"].unique())
    val = validate(days)
    print(val, flush=True)
    if a.validate:
        return
    OUT.mkdir(exist_ok=True)
    n_trig_day = u.groupby("day").size().to_dict()
    df2 = grid_frame(days, 2.0)
    df4 = grid_frame(days, 4.0)
    bad = set(df2.loc[df2["value"].isna(), "mint"]) | set(df4.loc[df4["value"].isna(), "mint"])
    df2, df4 = df2[~df2["mint"].isin(bad)], df4[~df4["mint"].isin(bad)]
    v, filled, gh, meta, failed_w = wide(df2)
    v4 = wide(df4)[0]
    book = Book(v, filled, meta, n_trig_day)
    head = [f"# The entry-rule grid (58 days, {len(u)} daytime triggers, {len(v)} reached 85% and could be priced; "
            f"{len(bad)} left out: a sale the pool data can't price under some setting)\n", val + "\n"]
    g = list(head)
    tab = table(book, v, filled, gh, meta, v4, failed_w, g)
    (OUT / "grid.md").write_text("\n".join(g) + "\n")
    w = list(head)
    walk_forward(book, v, filled, meta, v4, w)
    (OUT / "walkforward.md").write_text("\n".join(w) + "\n")
    d = list(head)
    best = tab.sort_values("est", ascending=False)["variant"].head(4).tolist()
    cols = list(dict.fromkeys(["L87.5_C15", "L90_C15", "L85_C0", "L85_C5", "L85_C30"] + best))
    decomposition(book, v, filled, failed_w, cols, d)
    (OUT / "decomp.md").write_text("\n".join(d) + "\n")
    vo = list(head)
    volume(book, v, filled, meta, vo)
    (OUT / "volume.md").write_text("\n".join(vo) + "\n")
    for f in ("grid.md", "walkforward.md", "decomp.md", "volume.md"):
        print((OUT / f).read_text())


if __name__ == "__main__":
    main()
