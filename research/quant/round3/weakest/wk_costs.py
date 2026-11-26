"""The weakest-link study, part 1: the pieces the repo hadn't measured on all 58 days.

1. latency: today's rule (85%, 15 s look) with the buy filled 1-6 s after the look: how many buys fail (the curve
   completes first) and what the slower fill costs a trigger and a buy. Live, look to landed is ~2.5-4 s (speed's
   FEASIBILITY.md, an estimate); every study here assumed 2 s.
2. sale: the cost of each second of sale latency into the buyback agent's buy, on the pool's chain clock: for the
   graduates the hybrid holds (at 1.1x+ at g+30), the net % sold at the agent's first buy from g+294 s plus k
   seconds. The cost audit (#268) said ~1.2 points a second; SALE_LANDING_NOV08 ~0.1 (6 pools).
3. oracle: today's buys, the best curve fill within 2 min after the look (hindsight; never a rule).
4. split: today's buys by graduation, the never-graduates' share and loss, by period (the scoreboard's rows).

  python research/quant/round3/weakest/wk_costs.py  (env: see wk_data.py)
"""

from __future__ import annotations

import math
import random
import statistics
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import wk_data  # noqa: E402,I001
import wk_sim  # noqa: E402
import exitsim as xs  # noqa: E402
import qlab  # noqa: E402

OUT = HERE / "out"


def boot_mean(by_day: dict, boot: int = 2000, seed: int = 7):
    keys = sorted(by_day)
    flat = [x for k in keys for x in by_day[k]]
    if not flat:
        return float("nan"), float("nan"), float("nan")
    rng = random.Random(seed)
    ms = []
    for _ in range(boot):
        f = [x for _ in keys for x in by_day[keys[rng.randrange(len(keys))]]]
        ms.append(sum(f) / len(f))
    ms.sort()
    return statistics.mean(flat), ms[int(0.05 * boot)], ms[int(0.95 * boot)]


def by_day(df, col="value"):
    out: dict = {}
    for d, v in zip(df["day"], df[col]):
        out.setdefault(d, []).append(v)
    return out


def coins_iter():
    """The cached universe coins, a day at a time (all of them at once don't fit beside the grid's workers)."""
    import pickle

    for d in wk_data.check_days(wk_data.universe()["day"].unique()):
        yield from pickle.loads((wk_data.CACHE / f"wday_{d}_v{wk_data.V}.pkl").read_bytes())


def latency(lines):
    import pandas as pd

    cost = qlab.costs()
    rows = []
    for c in coins_iter():
        for lat in (1.0, 2.0, 3.0, 4.0, 5.0, 6.0):
            r = wk_sim.one(c, *wk_sim.TODAY, cost, lat)
            r.update({"lat": lat, "period": c["period"], "week": c["week"]})
            rows.append(r)
    df = pd.DataFrame(rows)
    bad = set(df.loc[df["value"].isna(), "mint"])
    df = df[~df["mint"].isin(bad)]
    n_trig = df["mint"].nunique()
    lines.append(f"## 1. Buy latency: today's rule (85%, 15 s), {n_trig} triggers that reached 85% "
                 f"({len(bad)} left out: a sale the pool data can't price)\n")
    lines.append("| fill after the look | look buys | failed (curve completed) | failed % | mean a filled buy "
                 "(90%) | points a trigger | vs 2 s, a trigger (90%) |")
    lines.append("|---|---|---|---|---|---|---|")
    base = df[df["lat"] == 2.0].set_index("mint")["value"]
    for lat, x in df.groupby("lat"):
        b = x[x["bought"]]
        f = b[~b["failed"]]
        m, lo, hi = boot_mean(by_day(f))
        d = x.set_index("mint")["value"] - base
        dd = pd.DataFrame({"day": x.set_index("mint")["day"], "value": d})
        dm, dlo, dhi = boot_mean(by_day(dd))
        lines.append(f"| {lat:g} s | {len(b)} | {int(b['failed'].sum())} | {100 * b['failed'].mean():.1f}% | "
                     f"{m:+.2f} ({lo:+.2f} to {hi:+.2f}) | {x['value'].mean():+.3f} | "
                     f"{dm:+.3f} ({dlo:+.3f} to {dhi:+.3f}) |")
    b2 = df[(df["lat"] == 2.0) & df["bought"] & ~df["failed"]]
    b4 = df[(df["lat"] == 4.0) & df["bought"]]
    lost = set(b4.loc[b4["failed"], "mint"]) - set(df[(df["lat"] == 2.0) & df["failed"]]["mint"])
    v = b2[b2["mint"].isin(lost)]["value"]
    lines.append(f"\nThe buys a 4 s fill loses against a 2 s fill: {len(lost)}, worth {v.mean():+.2f}% each at 2 s "
                 f"(graduated {100 * b2[b2['mint'].isin(lost)]['grad_held'].mean():.0f}% in the pool).\n")
    return df


def sale_latency(lines):
    """Held graduates (pool at 1.1x G or more at g+30): the agent-timed sale's net % at +k s."""
    cost = qlab.costs()
    ks = (0.0, 0.5, 1.0, 1.5, 2.0, 3.0, 4.0, 5.0, 6.0, 8.0, 10.0, 15.0, 20.0, 30.0)
    rows = []
    G = qlab.G
    for c in coins_iter():
        g = c["g"]
        if g is None or not len(c["pts"]):
            continue
        d, p = wk_sim.decide(c, *wk_sim.TODAY)
        if d != "bought":
            continue
        ent = wk_sim.fill(c, p)
        if ent is None or g - (p + 2.0) > wk_sim.EXIT["time_stop_s"]:
            continue
        pts, ppx = c["pts"], c["ppx"]
        j = xs.px_at(pts, ppx, g + 30.0)
        if j is None:
            k = int(np.searchsorted(pts, g + 30.0, side="right"))
            j = float(ppx[k]) if k < len(pts) and pts[k] <= g + 60.0 else None
        if j is None or j < 1.1 * G:
            continue
        idx = np.where(c["pagent"] & (pts >= g + 294.0) & (pts <= g + 306.0))[0]
        a = float(pts[idx[0]]) if len(idx) else g + 306.0
        row = {"mint": c["mint"], "day": c["day"], "period": c["period"], "agent": bool(len(idx)), "a": a - g}
        for k in ks:
            px = qlab.price_at(pts, ppx, min(a + k, g + xs.POOL_END))
            row[k] = qlab.net(ent, px, "amm", 0, cost) if px is not None else math.nan
        rows.append(row)
    import pandas as pd

    df = pd.DataFrame(rows)
    df = df[df["agent"]].dropna(subset=list(ks))
    lines.append(f"## 2. Sale latency: the {len(df)} held graduates sold on the agent's buy at g+294-306 s (chain "
                 "clock), net % of the sale k seconds after the agent's buy\n")
    lines.append("| k | mean net % | k minus 0 (90%) | old 48 days | fresh 10 days |")
    lines.append("|---|---|---|---|---|")
    for k in ks:
        dd = pd.DataFrame({"day": df["day"], "value": df[k] - df[0.0]})
        m, lo, hi = boot_mean(by_day(dd))
        o = (df.loc[df["period"] == "old", k] - df.loc[df["period"] == "old", 0.0]).mean()
        f = (df.loc[df["period"] == "fresh", k] - df.loc[df["period"] == "fresh", 0.0]).mean()
        lines.append(f"| {k:g} s | {df[k].mean():+.2f} | {m:+.2f} ({lo:+.2f} to {hi:+.2f}) | {o:+.2f} | {f:+.2f} |")
    return df


def oracle_timing(lines):
    cost = qlab.costs()
    gains = {}
    for c in coins_iter():
        d, p = wk_sim.decide(c, *wk_sim.TODAY)
        if d != "bought":
            continue
        ent = wk_sim.fill(c, p)
        if ent is None:
            continue
        end = p + 2.0 + 120.0
        if c["g"] is not None:
            end = min(end, c["g"])
        cts, cpx = c["cts"], c["cpx"]
        lo_i, hi_i = np.searchsorted(cts, p + 2.0, "right"), np.searchsorted(cts, end, "left")
        best = float(np.min(cpx[lo_i:hi_i])) if hi_i > lo_i else ent
        best = min(best, ent)
        r = wk_sim.sell(c, p + 2.0, ent, cost)
        if r is None:
            continue
        xr = r["ret"]
        # the same sale bought at the best price: the net scales with entry/best (first order in the costs)
        alt = ((1 + xr / 100) * ent / best - 1) * 100
        gains.setdefault(c["day"], []).append(alt - xr)
    m, lo, hi = boot_mean(gains)
    lines.append(f"## 3. Entry timing, hindsight: today's buys bought at the lowest curve price of the 2 min after the "
                 f"look (or until graduation) instead of the look's fill: {m:+.2f} points a buy ({lo:+.2f} to "
                 f"{hi:+.2f}). A ceiling, never a rule.\n")


def split(df_lat, lines):
    b = df_lat[(df_lat["lat"] == 2.0) & df_lat["bought"] & ~df_lat["failed"]]
    lines.append("## 4. Today's buys (85%, 15 s look, 2 s fill), graduates and never-graduates\n")
    lines.append("| period | buys | mean a buy | graduates: share, mean | never-graduates: share, mean | "
                 "never-graduates' points a buy |")
    lines.append("|---|---|---|---|---|---|")
    for name, x in (("old 48 days", b[b["period"] == "old"]), ("fresh 10 days", b[b["period"] == "fresh"]),
                    ("all 58 days", b)):
        gh = x[x["grad_held"] == True]  # noqa: E712
        ng = x[x["grad_held"] == False]  # noqa: E712
        lines.append(f"| {name} | {len(x)} | {x['value'].mean():+.2f} | {len(gh) / len(x):.1%}, "
                     f"{gh['value'].mean():+.2f} | {len(ng) / len(x):.1%}, {ng['value'].mean():+.2f} | "
                     f"{ng['value'].sum() / len(x):+.2f} |")
    lines.append("\n(\"never-graduates\" here: sold on the curve, i.e. not graduated within 2 h of the buy.)\n")


def main():
    OUT.mkdir(exist_ok=True)
    lines = ["# Part 1 numbers the repo hadn't measured (58 days, Aug 10 - Oct 16; wk_costs.py)\n"]
    df = latency(lines)
    split(df, lines)
    sale_latency(lines)
    oracle_timing(lines)
    (OUT / "costs.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
