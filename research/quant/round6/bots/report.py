"""Summaries and tables from the result files. Run: python -I report.py  -> results.json, TABLES.md"""
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as cm  # noqa: E402
from study import add_excess  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
K = 18
BAR = 0.05 / K
BOTS = ["grid_arith", "grid_geo", "infinity", "dca_bot", "recurring", "dip"]
NAMES = {"grid_arith": "Grid, arithmetic", "grid_geo": "Grid, geometric", "infinity": "Infinity grid",
         "dca_bot": "DCA bot (safety orders)", "recurring": "Recurring buy (weekly)", "dip": "Buy the dip",
         "hold": "Hold the coin", "mix5050": "50/50 rebalanced daily", "cash": "Cash"}


def pct(x, d=1):
    return f"{100 * x:+.{d}f}%"


def summarize(d, with_p=True):
    """d: rows of one bot x coin (with ex_hold, ex_5050)."""
    d = d.sort_values("start")
    s = dict(n=int(len(d)), complete=int(d.complete.sum()),
             mean=float(d.r.mean()), median=float(d.r.median()), p10=float(d.r.quantile(0.1)),
             p90=float(d.r.quantile(0.9)), worst=float(d.r.min()), best=float(d.r.max()),
             mean_coin=float(d.r_coin.mean()), median_coin=float(d.r_coin.median()),
             lost=float((d.r < 0).mean()), beat_hold=float((d.ex_hold > 0).mean()),
             beat_5050=float((d.ex_5050 > 0).mean()), ex_hold=float(d.ex_hold.mean()),
             ex_5050=float(d.ex_5050.mean()), fees=float(d.fees.mean()), fills=float(d.fills.mean()))
    if with_p:
        s["p_hold"] = cm.block_boot_p(d.ex_hold.values)
        s["p_5050"] = cm.block_boot_p(d.ex_5050.values)
        s["passes"] = bool(s["ex_hold"] > 0 and s["ex_5050"] > 0 and s["p_hold"] < BAR and s["p_5050"] < BAR)
    for col in ("out_of_range", "mdd", "grids", "rounds", "full_load", "longest_round_days", "days_in"):
        if col in d and d[col].notna().any():
            s[col] = float(d[col].mean())
    if "worst_bag" in d and d.worst_bag.notna().any():
        s["worst_bag_worst"] = float(d.worst_bag.min())
        s["worst_bag_median"] = float(d.worst_bag.median())
        s["ever_full"] = float((d.full_load > 0).mean())
        s["end_bag_over_100"] = float((d.open_bag_end < -100).mean())
    return s


def table(rows, cols):
    out = ["| " + " | ".join(c for c, _ in cols) + " |", "|" + "---|" * len(cols)]
    for r in rows:
        out.append("| " + " | ".join(f(r) for _, f in cols) + " |")
    return "\n".join(out)


def main():
    md = []
    res = {}
    frozen = json.load(open(os.path.join(HERE, "frozen_choices.json")))
    # ------------------------------------------------ training: every candidate
    tr = add_excess(pd.read_csv(os.path.join(HERE, "results_train.csv.gz")))
    md.append("## Training starts (2020-01-06 to 2024-11-25, SOL from 2021-02-08): every candidate, 13 weeks, "
              "0.1% fees\n")
    md.append("Mean result a bot and its mean gap to holding and to 50/50 (percentage points), per coin. "
              "Score = mean over coins of the smaller gap. The chosen one is marked *.\n")
    rows = []
    for bot in BOTS:
        sc = frozen["training_scores"][bot]["scores"]
        for combo, v in sc.items():
            r = dict(bot=bot, combo=combo, score=v["score"], chosen=combo == frozen["frozen"][bot])
            for coin in cm.COINS:
                x = tr[(tr.bot == bot) & (tr.combo == combo) & (tr.coin == coin)]
                r[coin] = (x.r.mean(), x.ex_hold.mean(), x.ex_5050.mean())
            rows.append(r)
    bench = []
    for b in ("hold", "mix5050"):
        r = dict(bot=b, combo="-", score=float("nan"), chosen=False)
        for coin in cm.COINS:
            x = tr[(tr.bot == b) & (tr.coin == coin)]
            r[coin] = (x.r.mean(), x.ex_hold.mean(), x.ex_5050.mean())
        bench.append(r)
    cols = [("Bot", lambda r: NAMES[r["bot"]]), ("Setting", lambda r: r["combo"] + (" *" if r["chosen"] else ""))]
    for coin in cm.COINS:
        cols.append((f"{coin} mean / vs hold / vs 50-50",
                     lambda r, c=coin: f"{pct(r[c][0])} / {100 * r[c][1]:+.1f} / {100 * r[c][2]:+.1f}"))
    cols.append(("Score", lambda r: "" if np.isnan(r["score"]) else f"{100 * r['score']:+.2f}"))
    md.append(table(bench + rows, cols) + "\n")
    res["train_candidates"] = [dict(bot=r["bot"], combo=r["combo"], score=r["score"], chosen=r["chosen"],
                                    **{c: list(map(float, r[c])) for c in cm.COINS}) for r in rows]
    trf = tr[(tr.bot.isin(BOTS + ["hold", "mix5050", "cash"]))]
    chosen_mask = trf.bot.isin(["hold", "mix5050", "cash"]) | trf.apply(
        lambda x: frozen["frozen"].get(x.bot) == x.combo, axis=1)
    res["train_chosen"] = {f"{b}|{c}": summarize(trf[chosen_mask & (trf.bot == b) & (trf.coin == c)], False)
                           for b in BOTS + ["hold", "mix5050", "cash"] for c in cm.COINS}
    md.append("Training starts, the chosen settings (13 weeks, 0.1% fees; runs started Sep-Nov 2024 are cut at "
              "Dec 2, 2024):\n")
    rows = [dict(b=b, c=c, **res["train_chosen"][f"{b}|{c}"]) for b in BOTS + ["hold", "mix5050"] for c in cm.COINS]
    cols = [("Bot", lambda r: NAMES[r["b"]]), ("Coin", lambda r: r["c"]), ("Mean", lambda r: pct(r["mean"])),
            ("Median", lambda r: pct(r["median"])), ("Bad start (10th)", lambda r: pct(r["p10"])),
            ("Good start (90th)", lambda r: pct(r["p90"])), ("Lost money", lambda r: f"{100 * r['lost']:.0f}%"),
            ("vs hold", lambda r: f"{100 * r['ex_hold']:+.1f}"), ("vs 50/50", lambda r: f"{100 * r['ex_5050']:+.1f}"),
            ("Beat hold", lambda r: f"{100 * r['beat_hold']:.0f}%")]
    md.append(table(rows, cols) + "\n")
    th_path = os.path.join(HERE, "results_train_horizons.csv.gz")
    if os.path.exists(th_path):
        th = add_excess(pd.read_csv(th_path))
        res["train_horizons"] = {}
        rows = []
        for w in (4, 52):
            for b in BOTS + ["hold", "mix5050"]:
                for c in cm.COINS:
                    y = th[(th.weeks == w) & (th.bot == b) & (th.coin == c)]
                    s = dict(w=w, b=b, c=c, mean=float(y.r.mean()), ex_hold=float(y.ex_hold.mean()),
                             ex_5050=float(y.ex_5050.mean()), lost=float((y.r < 0).mean()))
                    res["train_horizons"][f"{w}|{b}|{c}"] = s
                    rows.append(s)
        md.append("Training starts, chosen settings, 4 and 52 weeks (52-week runs are cut at Dec 2, 2024):\n")
        cols = [("Weeks", lambda r: str(r["w"])), ("Bot", lambda r: NAMES[r["b"]]), ("Coin", lambda r: r["c"]),
                ("Mean", lambda r: pct(r["mean"])), ("vs hold", lambda r: f"{100 * r['ex_hold']:+.1f}"),
                ("vs 50/50", lambda r: f"{100 * r['ex_5050']:+.1f}"),
                ("Lost money", lambda r: f"{100 * r['lost']:.0f}%")]
        md.append(table(rows, cols) + "\n")

    # ------------------------------------------------ test: the frozen choices
    te = add_excess(pd.read_csv(os.path.join(HERE, "results_test.csv.gz")))
    prim = te[(te.weeks == 13) & (te.fee == cm.FEE)]
    res["test"] = {}
    for b in BOTS + ["hold", "mix5050", "cash"]:
        for c in cm.COINS:
            res["test"][f"{b}|{c}"] = summarize(prim[(prim.bot == b) & (prim.coin == c)], b in BOTS)
            x = prim[(prim.bot == b) & (prim.coin == c) & (prim.complete == 1)]
            res["test"][f"{b}|{c}|complete"] = summarize(x, b in BOTS)
    md.append("## Test starts (2024-12-02 to 2026-11-23, 104 a coin): frozen choices, 13 weeks, 0.1% fees\n")
    md.append(f"The bar: beat holding AND 50/50 on the mean, each P < 0.05/{K} = {BAR:.4f}.\n")
    rows = []
    for b in BOTS + ["hold", "mix5050", "cash"]:
        for c in cm.COINS:
            s = res["test"][f"{b}|{c}"]
            rows.append(dict(b=b, c=c, **s))
    cols = [("Bot", lambda r: NAMES[r["b"]]), ("Coin", lambda r: r["c"]),
            ("Mean", lambda r: pct(r["mean"])), ("Median", lambda r: pct(r["median"])),
            ("Bad start (10th pct)", lambda r: pct(r["p10"])), ("Good start (90th)", lambda r: pct(r["p90"])),
            ("Lost money", lambda r: f"{100 * r['lost']:.0f}%"),
            ("vs hold (pts, P)", lambda r: f"{100 * r['ex_hold']:+.1f}" + (f", {r['p_hold']:.3f}" if "p_hold" in r
                                                                         else "")),
            ("vs 50/50 (pts, P)", lambda r: f"{100 * r['ex_5050']:+.1f}" + (f", {r['p_5050']:.3f}" if "p_5050" in r
                                                                           else "")),
            ("Beat hold", lambda r: f"{100 * r['beat_hold']:.0f}%"),
            ("Beat 50/50", lambda r: f"{100 * r['beat_5050']:.0f}%"),
            ("Pass", lambda r: ("yes" if r["passes"] else "no") if "passes" in r else "")]
    md.append(table(rows, cols) + "\n")
    md.append("In coin terms (coins at the end vs coins $1,000 bought at the start), and costs:\n")
    cols = [("Bot", lambda r: NAMES[r["b"]]), ("Coin", lambda r: r["c"]),
            ("Mean, coin terms", lambda r: pct(r["mean_coin"])),
            ("Median, coin terms", lambda r: pct(r["median_coin"])),
            ("Trades a bot", lambda r: f"{r['fills']:.0f}"), ("Fees a bot", lambda r: f"${r['fees']:.2f}"),
            ("Out of range", lambda r: f"{100 * r['out_of_range']:.0f}%" if "out_of_range" in r else ""),
            ("Worst drop inside a run (mean)", lambda r: f"{100 * r['mdd']:.0f}%" if "mdd" in r else "")]
    md.append(table(rows, cols) + "\n")
    md.append("Complete 13-week runs only (starts to 2026-08-24):\n")
    rows2 = [dict(b=b, c=c, **res["test"][f"{b}|{c}|complete"]) for b in BOTS for c in cm.COINS]
    cols2 = [("Bot", lambda r: NAMES[r["b"]]), ("Coin", lambda r: r["c"]), ("n", lambda r: str(r["n"])),
             ("Mean", lambda r: pct(r["mean"])),
             ("vs hold (pts, P)", lambda r: f"{100 * r['ex_hold']:+.1f}, {r['p_hold']:.3f}"),
             ("vs 50/50 (pts, P)", lambda r: f"{100 * r['ex_5050']:+.1f}, {r['p_5050']:.3f}")]
    md.append(table(rows2, cols2) + "\n")
    # DCA bag
    md.append("DCA bot's bag (test, 13 weeks):\n")
    rows3 = [dict(c=c, **res["test"][f"dca_bot|{c}"]) for c in cm.COINS]
    cols3 = [("Coin", lambda r: r["c"]), ("Rounds closed a bot", lambda r: f"{r['rounds']:.1f}"),
             ("Worst bag (any run)", lambda r: f"${r['worst_bag_worst']:.0f}"),
             ("Median run's worst bag", lambda r: f"${r['worst_bag_median']:.0f}"),
             ("Runs that filled all 6 safety orders", lambda r: f"{100 * r['ever_full']:.0f}%"),
             ("Time fully loaded", lambda r: f"{100 * r['full_load']:.0f}%"),
             ("Longest round (mean, days)", lambda r: f"{r['longest_round_days']:.0f}"),
             ("Ended holding a bag down > $100", lambda r: f"{100 * r['end_bag_over_100']:.0f}%")]
    md.append(table(rows3, cols3) + "\n")

    # ------------------------------------------------ horizons and fee tiers
    res["horizons"], res["fees"] = {}, {}
    md.append("## Other horizons (test starts, 0.1% fees; no bar)\n")
    rows = []
    for w in (4, 13, 52):
        x = te[(te.weeks == w) & (te.fee == cm.FEE)]
        for b in BOTS + ["hold", "mix5050"]:
            for c in cm.COINS:
                y = x[(x.bot == b) & (x.coin == c)]
                s = dict(w=w, b=b, c=c, mean=y.r.mean(), median=y.r.median(), ex_hold=y.ex_hold.mean(),
                         ex_5050=y.ex_5050.mean(), lost=(y.r < 0).mean(), complete=int(y.complete.sum()))
                res["horizons"][f"{w}|{b}|{c}"] = {k: (float(v) if not isinstance(v, str) else v) for k, v in s.items()}
                rows.append(s)
    cols = [("Weeks", lambda r: str(r["w"])), ("Bot", lambda r: NAMES[r["b"]]), ("Coin", lambda r: r["c"]),
            ("Mean", lambda r: pct(r["mean"])), ("Median", lambda r: pct(r["median"])),
            ("vs hold", lambda r: f"{100 * r['ex_hold']:+.1f}"), ("vs 50/50", lambda r: f"{100 * r['ex_5050']:+.1f}"),
            ("Lost money", lambda r: f"{100 * r['lost']:.0f}%"), ("Complete runs", lambda r: str(r["complete"]))]
    md.append(table([r for r in rows if r["w"] != 13], cols) + "\n")
    md.append("## Fee tiers (test starts, 13 weeks; no bar): mean gap to hold / to 50-50, points\n")
    rows = []
    for b in BOTS:
        r = dict(b=b)
        for c in cm.COINS:
            for fee in (0.001, 0.00075, 0.0005, 0.0):
                y = te[(te.weeks == 13) & (te.fee == fee) & (te.bot == b) & (te.coin == c)]
                r[(c, fee)] = (y.ex_hold.mean(), y.ex_5050.mean(), y.r.mean())
                res["fees"][f"{b}|{c}|{fee}"] = [float(v) for v in r[(c, fee)]]
        rows.append(r)
    cols = [("Bot", lambda r: NAMES[r["b"]])]
    for c in cm.COINS:
        for fee in (0.001, 0.0005, 0.0):
            cols.append((f"{c} {100 * fee:g}%",
                         lambda r, c=c, f=fee: f"{100 * r[(c, f)][0]:+.1f} / {100 * r[(c, f)][1]:+.1f}"))
    md.append(table(rows, cols) + "\n")

    # ------------------------------------------------ post hoc: every candidate on the test
    ph_path = os.path.join(HERE, "results_posthoc.csv.gz")
    if os.path.exists(ph_path):
        ph = add_excess(pd.read_csv(ph_path))
        md.append("## After scoring (context, not a test): every candidate on the test starts, 13 weeks, 0.1%\n")
        rows = []
        for (b, combo), g in ph[ph.bot.isin(BOTS)].groupby(["bot", "combo"], sort=False):
            r = dict(b=b, combo=combo, chosen=frozen["frozen"].get(b) == combo or b == "recurring")
            for c in cm.COINS:
                y = g[g.coin == c]
                r[c] = (y.r.mean(), y.ex_hold.mean(), y.ex_5050.mean())
            rows.append(r)
        res["posthoc"] = [dict(bot=r["b"], combo=r["combo"], **{c: list(map(float, r[c])) for c in cm.COINS})
                          for r in rows]
        cols = [("Bot", lambda r: NAMES[r["b"]]), ("Setting", lambda r: r["combo"] + (" *" if r["chosen"] else ""))]
        for c in cm.COINS:
            cols.append((f"{c} mean / vs hold / vs 50-50",
                         lambda r, c=c: f"{pct(r[c][0])} / {100 * r[c][1]:+.1f} / {100 * r[c][2]:+.1f}"))
        md.append(table(rows, cols) + "\n")
        n_beat = sum(1 for r in rows for c in cm.COINS if r[c][1] > 0 and r[c][2] > 0)
        md.append(f"Candidate x coin cells beating both on the mean (no P): {n_beat} of {3 * len(rows)}.\n")
        res["posthoc_cells_beating_both"] = n_beat

    # ------------------------------------------------ lump sum vs DCA
    ls = pd.read_csv(os.path.join(HERE, "results_lumpsum.csv.gz"))
    ls = ls[ls.complete == 1].copy()
    ls["win"] = np.where(ls.start < "2020-01-01", "2018-19", np.where(ls.start < "2024-12-01", "2020 - Nov 2024",
                                                                       "Dec 2024 on"))
    md.append("## Lump sum vs spreading it out (weekly), complete periods only, 0.1% fees\n")
    rows = []
    res["lumpsum"] = {}
    for w in (13, 52):
        for c in cm.COINS:
            for win in ("2018-19", "2020 - Nov 2024", "Dec 2024 on", "all"):
                y = ls[(ls.weeks == w) & (ls.coin == c)]
                if win != "all":
                    y = y[y.win == win]
                if len(y) == 0:
                    continue
                s = dict(w=w, c=c, win=win, n=len(y), ls_wins=float((y.gap > 0).mean()),
                         median_gap=float(y.gap.median()), mean_gap=float(y.gap.mean()),
                         ls_median=float(y.lump.median()), dca_median=float(y.dca.median()),
                         ls_p10=float(y.lump.quantile(0.1)), dca_p10=float(y.dca.quantile(0.1)))
                res["lumpsum"][f"{w}|{c}|{win}"] = s
                rows.append(s)
    cols = [("Spread over", lambda r: f"{r['w']} weeks"), ("Coin", lambda r: r["c"]), ("Starts", lambda r: r["win"]),
            ("n", lambda r: str(r["n"])), ("Lump sum ended higher", lambda r: f"{100 * r['ls_wins']:.0f}%"),
            ("Median gap (LS - DCA) on $1,000", lambda r: f"${r['median_gap']:+.0f}"),
            ("Mean gap", lambda r: f"${r['mean_gap']:+.0f}"),
            ("Median end: LS / DCA", lambda r: f"${r['ls_median']:.0f} / ${r['dca_median']:.0f}"),
            ("Bad start (10th pct): LS / DCA", lambda r: f"${r['ls_p10']:.0f} / ${r['dca_p10']:.0f}")]
    md.append(table(rows, cols) + "\n")

    with open(os.path.join(HERE, "results.json"), "w") as f:
        json.dump(res, f, indent=1, default=float)
    with open(os.path.join(HERE, "TABLES.md"), "w") as f:
        f.write("# Tables (generated by report.py; see RESULTS.md)\n\n" + "\n".join(md))
    print("\n".join(md))


if __name__ == "__main__":
    main()
