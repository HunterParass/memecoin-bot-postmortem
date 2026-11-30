"""Run the bots. Stages (in this order, see PLAN.md):
  python -I study.py train    -> results_train.csv.gz (training starts, every candidate), frozen_choices.json
  python -I study.py test     -> results_test.csv.gz (test starts, frozen choices, horizons and fee tiers)
  python -I study.py posthoc  -> results_posthoc.csv.gz (every candidate on the test starts; after scoring, context)
  python -I study.py lumpsum  -> results_lumpsum.csv.gz (lump sum vs 13- and 52-week DCA, all history)
"""
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as cm  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
H13 = 13 * cm.WEEK

GRID_RANGES = (7, 30, 180)
GRID_STEPS = (0.005, 0.01, 0.02)
INF = [(g, fl) for g in (0.005, 0.01, 0.02) for fl in (0.9, 0.5)]
DCA = [(d, v, tp) for d in (0.01, 0.02, 0.03) for v in (1.5, 2.0) for tp in (0.015, 0.03)]
DIP = [(x, n) for x in (0.05, 0.10) for n in (7, 30)]


def candidates():
    out = []
    for kind in ("arith", "geo"):
        for n in GRID_RANGES:
            for s in GRID_STEPS:
                out.append(("grid_" + kind, f"ai{n}_s{s}", dict(kind=kind, n=n, step=s)))
    for g, fl in INF:
        out.append(("infinity", f"g{g}_floor{fl}", dict(g=g, floor=fl)))
    for d, v, tp in DCA:
        out.append(("dca_bot", f"d{d}_v{v}_tp{tp}", dict(d=d, v=v, tp=tp)))
    out.append(("recurring", "weekly", {}))
    for x, n in DIP:
        out.append(("dip", f"x{x}_n{n}", dict(x=x, n=n)))
    return out


def run_bot(C, bot, par, smin, emin, fee, weeks):
    """One bot from minute smin to emin. Returns a dict of results."""
    i0, i1 = C.idx(smin), C.idx(emin)
    d0, d1 = C.didx(smin // cm.DAY), C.didx(emin // cm.DAY)
    row = {}
    if bot.startswith("grid_"):
        rng = cm.ai_range(C, smin, par["n"])
        lv = cm.grid_levels(rng[0], rng[1], par["step"], par["kind"])
        out = cm.run_grid(C, i0, i1, lv, fee, fee)
        row.update(grids=len(lv) - 1, lower=rng[0], upper=rng[1], out_of_range=out[3] / max(i1 - i0, 1),
                   mdd=out[4], sells=out[7])
    elif bot == "infinity":
        out = cm.run_inf(C, i0, i1, par["g"], par["floor"], fee, fee)
        row.update(out_of_range=out[3] / max(i1 - i0, 1), mdd=out[4], in_coin_start=out[5])
    elif bot == "dca_bot":
        out = cm.run_dca(C, i0, i1, par["d"], par["v"], par["tp"], 6, fee, fee)
        row.update(rounds=out[3], mdd=out[4], worst_bag=out[5], full_load=out[6] / max(i1 - i0, 1),
                   longest_round_days=out[7] / cm.DAY, open_bag_end=out[8], safety_fills=out[9])
    elif bot == "recurring":
        v, f = cm.recurring(C, d0, d1, 7, weeks, fee)
        out = [v, f, min(weeks, (d1 - d0 + 6) // 7)]
    elif bot == "dip":
        v, f, t, din = cm.dip(C, d0, d1, par["x"], par["n"], fee)
        out = [v, f, t]
        row.update(days_in=din)
    elif bot == "hold":
        out = [cm.hold(C, d0, d1, fee), cm.INVEST * fee / (1 + fee), 1]
    elif bot == "mix5050":
        v, f, t = cm.mix5050(C, d0, d1, fee)
        out = [v, f, t]
    elif bot == "cash":
        out = [cm.INVEST, 0.0, 0]
    p0, p1 = C.o[i0], C.c[i1 - 1]
    row.update(value=out[0], fees=out[1], fills=out[2], r=out[0] / cm.INVEST - 1,
               r_coin=(out[0] / p1) / (cm.INVEST / p0) - 1, p0=p0, p1=p1,
               days=(emin - smin) / cm.DAY, complete=int(emin - smin == weeks * cm.WEEK))
    return row


BENCH = [("hold", "-", {}), ("mix5050", "-", {}), ("cash", "-", {})]


def run_set(window, cands, horizons=(13,), fees=(cm.FEE,), cutoff=None, coins=cm.COINS):
    rows = []
    for coin in coins:
        C = cm.Coin(coin)
        if window == "train":
            starts = cm.mondays(cm.TRAIN_FIRST[coin], cm.TRAIN_LAST)
            end_cap = cm.TRAIN_CUTOFF
        else:
            starts = cm.mondays(cm.TEST_FIRST, cm.TEST_LAST)
            end_cap = C.end
        if cutoff is not None:
            end_cap = min(end_cap, cutoff)
        print(coin, window, len(starts), "starts; data", cm.date_of(C.ts[0]), "-", cm.date_of(C.end - 1),
              "dup minutes", C.dup, flush=True)
        for s in starts:
            smin = cm.minute_of(s)
            for weeks in horizons:
                emin = min(smin + weeks * cm.WEEK, end_cap)
                for fee in fees:
                    for bot, combo, par in BENCH + cands:
                        row = run_bot(C, bot, par, smin, emin, fee, weeks)
                        row.update(coin=coin, window=window, start=s.isoformat(), bot=bot, combo=combo,
                                   weeks=weeks, fee=fee)
                        rows.append(row)
    df = pd.DataFrame(rows)
    return df


def add_excess(df):
    key = ["coin", "window", "start", "weeks", "fee"]
    b = df[df.bot.isin(["hold", "mix5050"])].pivot_table(index=key, columns="bot", values="r").reset_index()
    df = df.merge(b, on=key, how="left")
    df["ex_hold"] = df.r - df["hold"]
    df["ex_5050"] = df.r - df["mix5050"]
    return df


def choose(df):
    df = add_excess(df[(df.weeks == 13) & (df.fee == cm.FEE)])
    out = {}
    for bot in [b for b in df.bot.unique() if b not in ("hold", "mix5050", "cash")]:
        d = df[df.bot == bot]
        order = list(dict.fromkeys(d.combo))  # candidate order as listed in the plan
        scores = {}
        for combo in order:
            x = d[d.combo == combo]
            per = []
            for coin in cm.COINS:
                y = x[x.coin == coin]
                per.append(min(y.ex_hold.mean(), y.ex_5050.mean()))
            scores[combo] = dict(score=float(np.mean(per)), per_coin=[float(v) for v in per])
        best = max(order, key=lambda c: (scores[c]["score"], -order.index(c)))
        out[bot] = dict(choice=best, scores=scores)
    return out


def main():
    stage = sys.argv[1]
    cands = candidates()
    if stage == "train":
        df = run_set("train", cands)
        df.to_csv(os.path.join(HERE, "results_train.csv.gz"), index=False, float_format="%.5g")
        ch = choose(df)
        frozen = {bot: v["choice"] for bot, v in ch.items()}
        with open(os.path.join(HERE, "frozen_choices.json"), "w") as f:
            json.dump(dict(frozen=frozen, training_scores=ch,
                           rule="score = mean over coins of min(mean(r - r_hold), mean(r - r_5050)), 13 weeks, "
                                "0.1% fees, training starts 2020-01-06 (SOL 2021-02-08) to 2024-11-25, valued "
                                "no later than 2024-12-02 00:00 UTC"), f, indent=1)
        print(json.dumps(frozen, indent=1))
    elif stage == "test":
        with open(os.path.join(HERE, "frozen_choices.json")) as f:
            frozen = json.load(f)["frozen"]
        chosen = [c for c in cands if c[0] == "recurring" or frozen.get(c[0]) == c[1]]
        assert len(chosen) == 6, chosen
        parts = [run_set("test", chosen, horizons=(13, 4, 52)),
                 run_set("test", chosen, fees=(0.00075, 0.0005, 0.0))]
        df = pd.concat(parts, ignore_index=True)
        df.to_csv(os.path.join(HERE, "results_test.csv.gz"), index=False, float_format="%.5g")
    elif stage == "posthoc":
        df = run_set("test", cands)
        df.to_csv(os.path.join(HERE, "results_posthoc.csv.gz"), index=False, float_format="%.5g")
        with open(os.path.join(HERE, "frozen_choices.json")) as f:
            frozen = json.load(f)["frozen"]
        chosen = [c for c in cands if c[0] == "recurring" or frozen.get(c[0]) == c[1]]
        tr = run_set("train", chosen, horizons=(4, 52))  # training-window context at the other horizons
        tr.to_csv(os.path.join(HERE, "results_train_horizons.csv.gz"), index=False, float_format="%.5g")
    elif stage == "lumpsum":
        rows = []
        import datetime as dt
        for coin in cm.COINS:
            C = cm.Coin(coin)
            first = dt.date(2018, 1, 1) if coin != "SOL" else dt.date(2020, 8, 17)
            for s in cm.mondays(first, cm.TEST_LAST):
                d0 = C.didx(cm.minute_of(s) // cm.DAY)
                for weeks in (13, 52):
                    d1 = min(d0 + weeks * 7, len(C.dd))
                    ls = cm.hold(C, d0, d1)
                    dca, _ = cm.recurring(C, d0, d1, 7, weeks)
                    rows.append(dict(coin=coin, start=s.isoformat(), weeks=weeks, complete=int(d1 - d0 == weeks * 7),
                                     lump=ls, dca=dca, gap=ls - dca))
        pd.DataFrame(rows).to_csv(os.path.join(HERE, "results_lumpsum.csv.gz"), index=False, float_format="%.5g")


if __name__ == "__main__":
    main()
