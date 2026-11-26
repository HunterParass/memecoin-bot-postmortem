"""The weakest-link study: the one lead of the grid (buy at 87.5%, today's 15 s look) taken apart, beside 90%.

- by period (the old 48 days, where the rule lost; the fresh 10, where it made money) and by week: the lift a buy
  and its same-share random-skip p, the coins it skips and what they made, the price paid on the coins both buy;
- the plain g+300 sale instead of the agent-timed one (BAR.md's stress);
- the registered level test's false-WIN rate (wk_grid.volume) with today's buys shifted to -5.0% a buy, test T's
  logged base line since Oct 17 (EXPOSURE_LOG, Nov 15): the only post-blind number used, and it was already known.

  python research/quant/round3/weakest/wk_lead.py   (env: see wk_data.py; runs after wk_grid.py)
"""

from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import wk_data  # noqa: E402,I001
import wk_grid  # noqa: E402
import wk_sim  # noqa: E402
import exitsim as xs  # noqa: E402

OUT = HERE / "out"
LEADS = ("L87.5_C15", "L90_C15")
T_BASE_SINCE_OCT17 = -5.0     # test T's logged base line (Oct 17 - Nov 15), points a buy


def _plain_day(day: str):
    grid = [(0.85, 15.0), (0.875, 15.0), (0.9, 15.0)]
    df = wk_sim.run(wk_grid._day_coins(day), grid, lat=2.0, exit_p=xs.P())
    return df.drop(columns=["entry_px", "why"])


def plain_frame(days):
    from multiprocessing import Pool

    import pandas as pd

    f = wk_data.CACHE / f"plain300_v{wk_data.V}.parquet"
    if f.exists():
        return pd.read_parquet(f)
    with Pool(3) as pool:
        df = pd.concat(pool.map(_plain_day, days), ignore_index=True)
    df["variant"] = [wk_grid.key(a, b) for a, b in zip(df["level"], df["check"])]
    df.to_parquet(f, index=False)
    return df


def main():
    import pandas as pd

    u = wk_data.universe()
    days = wk_data.check_days(u["day"].unique())
    n_trig_day = u.groupby("day").size().to_dict()
    df2 = wk_grid.grid_frame(days, 2.0)
    df4 = wk_grid.grid_frame(days, 4.0)
    bad = set(df2.loc[df2["value"].isna(), "mint"]) | set(df4.loc[df4["value"].isna(), "mint"])
    v, filled, gh, meta, failed_w = wk_grid.wide(df2[~df2["mint"].isin(bad)])
    book = wk_grid.Book(v, filled, meta, n_trig_day)
    T = book.T
    L = ["# The lead taken apart: buy at 87.5% (and 90%) with today's 15 s look (wk_lead.py)\n"]

    L.append("## By period\n")
    L.append("| variant | period | today's buys, mean | its buys, mean | gain a buy (90%) | lift a buy, random-skip "
             "p | skipped: n, mean, never-grad share | both buy: n, price paid (change) |")
    L.append("|---|---|---|---|---|---|---|---|")
    for col in LEADS:
        for per in ("old", "fresh", None):
            m = (meta["period"] == per) if per else pd.Series(True, index=meta.index)
            fT, fV = filled[T] & m, filled[col] & m
            est, lo, hi, _, _ = book.gain(v[col], m)
            lift, p, _ = book.lift_null(v[col], filled[col], m)
            sk = fT & ~fV
            both = fT & fV
            ng = (gh.loc[sk, T] == False).mean()  # noqa: E712
            L.append(f"| {col} | {per or 'all 58 days'} | {int(fT.sum())}, {v.loc[fT, T].mean():+.2f} | "
                     f"{int(fV.sum())}, {v.loc[fV, col].mean():+.2f} | {est:+.2f} ({lo:+.2f} to {hi:+.2f}) | "
                     f"{lift:+.2f}, {p:.4f} | {int(sk.sum())}, {v.loc[sk, T].mean():+.2f}, {ng:.0%} | "
                     f"{int(both.sum())}, {(v.loc[both, col] - v.loc[both, T]).mean():+.2f} |")

    L.append("\n## By week (gain a buy over today's, and the lift a buy)\n")
    L.append("| week | today's buys | today's mean | " + " | ".join(f"{c}: gain / lift" for c in LEADS) + " |")
    L.append("|---|---|---|" + "---|" * len(LEADS))
    for w in sorted(meta["week"].unique()):
        m = meta["week"] == w
        fT = filled[T] & m
        cells = []
        for col in LEADS:
            est = book.gain(v[col], m)[0]
            fV = filled[col] & m
            cells.append(f"{est:+.2f} / {v.loc[fV, col].mean() - v.loc[fT, T].mean():+.2f}")
        L.append(f"| {w} | {int(fT.sum())} | {v.loc[fT, T].mean():+.2f} | " + " | ".join(cells) + " |")

    pl = plain_frame(days)
    pl = pl[~pl["mint"].isin(bad | set(pl.loc[pl["value"].isna(), "mint"]))]
    pv, pf, _, pmeta, _ = wk_grid.wide(pl)
    pbook = wk_grid.Book(pv, pf, pmeta, n_trig_day)
    L.append("\n## With the plain g+300 sale (the hybrid's clock sale, not the agent-timed one)\n")
    L.append(f"Today: {int(pf[T].sum())} buys at {pv.loc[pf[T], T].mean():+.2f}.\n")
    L.append("| variant | gain a buy (90%) | old 48 / fresh 10 | lift a buy, random-skip p |")
    L.append("|---|---|---|---|")
    for col in LEADS:
        est, lo, hi, wu, wn = pbook.gain(pv[col])
        old = pbook.gain(pv[col], pmeta["period"] == "old")[0]
        fr = pbook.gain(pv[col], pmeta["period"] == "fresh")[0]
        lift, p, _ = pbook.lift_null(pv[col], pf[col])
        L.append(f"| {col} | {est:+.2f} ({lo:+.2f} to {hi:+.2f}), {wu}/{wn} weeks | {old:+.2f} / {fr:+.2f} | "
                 f"{lift:+.2f}, {p:.4f} |")

    L.append(f"\n## The registered level test's measure, with today's buys at {T_BASE_SINCE_OCT17:+.1f}% a buy\n")
    shift = T_BASE_SINCE_OCT17 - v.loc[filled[T] & (meta["period"] == "old"), T].mean()
    vs = v.copy()
    vs.loc[filled[T], T] = vs.loc[filled[T], T] + shift
    book_s = wk_grid.Book(vs, filled, meta, n_trig_day)
    sub = []
    wk_grid.volume(book_s, vs, filled, meta, sub, shares=(0.8, 0.75, 0.7, 0.5))
    L += [x.replace("On the old 48 days", f"Shifted by {shift:+.2f} points, on the old 48 days") for x in sub]
    (OUT / "lead.md").write_text("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
