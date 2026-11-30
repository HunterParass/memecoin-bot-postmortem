"""Print RESULTS.md's tables from the JSON files in this folder.

  python -I report.py DIR > tables.md
"""
import json
import sys
from pathlib import Path

D = Path(sys.argv[1])


def j(name):
    p = D / name
    return json.loads(p.read_text()) if p.exists() else None


def f(x, nd=1, sign=True):
    if x is None or (isinstance(x, float) and x != x):
        return "-"
    return f"{x:+.{nd}f}" if sign else f"{x:.{nd}f}"


def pv(p):
    if p is None or p != p:
        return "-"
    return f"{p:.5f}" if p < 0.001 else f"{p:.3f}"


R = j("results.json")
T = j("results_train.json")
FZ = j("filters_frozen.json")
CX = j("crosscheck.json")
CAL = j("calendar.json")
ST = j("stocks_results.json")
INSTS = ["SPY", "QQQ", "BTC", "SOL"]
RULES = {"P1": "P1 (paper A: stop at the candle, 10R target)", "P2": "P2 (stop at the candle, close only)",
         "P3": "P3 (stop 5% of ATR, close only)"}
out = []
w = out.append

if CAL:
    w("### Data kept\n")
    w("| Instrument | Days kept | First | Last | Dropped (gaps) | Bad-tick fixes | By source |")
    w("|---|---|---|---|---|---|---|")
    for i in INSTS:
        c = CAL["instruments"][i]
        w(f"| {i} | {c['days']} | {c.get('first', '')} | {c.get('last', '')} | {c['dropped']} | {c['spike_fixes']} | "
          f"{c.get('by_source', {'binance': c['days']})} |")
    w(f"\nHalf days dropped: {len(CAL['half_days'])}. NYSE sessions found: {CAL['sessions']}.\n")

if CX:
    w("### Source cross-checks (prices only)\n")
    m = CX["finnhub_vs_maxim37_QQQ"]
    w(f"Finnhub QQQ vs Maxim37 QQQ: {m['days']} days; first-candle sign agrees on {m['first_candle_sign_agree']:.1%} "
      f"({m['days_sign_disagree']} days differ).\n")
    w("| Move from the 9:30 open to | median diff (bps) | 95th pct | max |")
    w("|---|---|---|---|")
    for k in ("h5", "l5", "c5", "E", "close"):
        q = m[k + "_move_diff_bps"]
        w(f"| {k} | {q['median']:.2f} | {q['p95']:.2f} | {q['max']:.1f} |")
    for i in ("SPY", "QQQ"):
        m = CX["finnhub_vs_dukascopy_" + i]
        w(f"\nDukascopy (bid) vs Finnhub, {i}: {m['days']} days ({m['first']} to {m['last']}); first-candle sign "
          f"agrees {m['first_candle_sign_agree']:.1%}; tail accepted: {m['accept_tail']}.\n")
        w("| Level | median diff (bps) | 95th pct | max |")
        w("|---|---|---|---|")
        for k in ("o", "h5", "l5", "c5", "E", "close"):
            q = m[k + "_level_diff_bps"]
            w(f"| {k} | {q['median']:.2f} | {q['p95']:.2f} | {q['max']:.1f} |")
    w("")

if R:
    w("### 1. Does the first candle predict the rest of the day?\n")
    w("| Instrument | Reading | Days | Agrees | Chance | Edge (points) | P (shuffled days) | Rest of day after an up "
      "candle (bps) | after a down candle | Following it, gross (bps) | Rank correlation |")
    w("|---|---|---|---|---|---|---|---|---|---|---|")
    for i in INSTS:
        for rd in ("holdout", "all"):
            p = R[i]["plain"][rd]
            w(f"| {i} | {rd} | {p['n']} | {p['agree']:.1%} | {p['chance']:.1%} | {f(p['edge_pp'])} | {pv(p['p_perm'])} | "
              f"{f(p['rest_after_up_bps'])} | {f(p['rest_after_down_bps'])} | {f(p['follow_gross_bps'])} | "
              f"{f(p['spearman'], 3)} |")
    w("")
    w("### 2. The published rules, after costs, at 1x\n")
    w("| Instrument | Rule | Reading | Trades | Mean (bps) | 95% interval | Median | Mean w/o top 1% | Win rate | "
      "Avg win | Avg loss | Mean R | Worst drawdown (% of account) | P(mean<=0) | P vs random direction | Passes |")
    w("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for i in INSTS:
        for rule in RULES:
            for rd in ("holdout", "second"):
                s = R[i][rule][rd]
                ci = s.get("ci95_bps", [None, None])
                w(f"| {i} | {rule} | {rd} | {s['n']} | {f(s['mean_bps'])} | {f(ci[0])} to {f(ci[1])} | "
                  f"{f(s['median_bps'])} | {f(s['mean_wo_top1_bps'])} | {s['win_rate']:.0%} | {f(s['avg_win_bps'])} | "
                  f"{f(s['avg_loss_bps'])} | {f(s.get('mean_R'), 3)} | {f(s['max_dd_pct'], 1, False)} | "
                  f"{pv(s['p_mean_le0'])} | {pv(s['p_null_random_dir'])} | {'YES' if s['passes'] else 'no'} |")
    w("")
    w("#### Costs: the same trades at other cost levels (mean bps a trade)\n")
    w("| Instrument | Rule | Holdout: no costs / paper's | ours | double | Second reading: no costs / paper's | ours | "
      "double | Gross (holdout / second) |")
    w("|---|---|---|---|---|---|---|---|---|")
    for i in INSTS:
        lv = "paper" if i in ("SPY", "QQQ") else "gross"
        for rule in RULES:
            s = R[i][rule]
            w(f"| {i} | {rule} | {f(s['holdout_' + lv]['mean_bps'])} | {f(s['holdout']['mean_bps'])} | "
              f"{f(s['holdout_double']['mean_bps'])} | {f(s['second_' + lv]['mean_bps'])} | {f(s['second']['mean_bps'])} | "
              f"{f(s['second_double']['mean_bps'])} | {f(s['holdout']['gross_mean_bps'])} / "
              f"{f(s['second']['gross_mean_bps'])} |")
    w("")
    w("#### Long and short apart (holdout, mean bps a trade, trades)\n")
    w("| Instrument | Rule | Long | Short |")
    w("|---|---|---|---|")
    for i in INSTS:
        for rule in RULES:
            s = R[i][rule]["holdout"]
            w(f"| {i} | {rule} | {f(s['long']['mean_bps'])} ({s['long']['n']}) | {f(s['short']['mean_bps'])} "
              f"({s['short']['n']}) |")
    w("")
    w("#### Buy-and-hold for the same hours (long 9:35 to the close every day, after costs)\n")
    w("| Instrument | Holdout: days | mean (bps) | sum (%) | Second reading: days | mean (bps) | sum (%) |")
    w("|---|---|---|---|---|---|---|")
    for i in INSTS:
        h = R[i]["hold_same_hours"]
        w(f"| {i} | {h['holdout']['n']} | {f(h['holdout']['mean_bps'])} | {f(h['holdout']['sum_pct'])} | "
          f"{h['second']['n']} | {f(h['second']['mean_bps'])} | {f(h['second']['sum_pct'])} |")
    w("")
    w("#### P1 year by year (all days; mean bps a trade, and the year's sum in % at 1x)\n")
    years = sorted({int(y) for i in INSTS for y in list(R[i]["P1"]["second"]["yearly"]) +
                    list(R[i]["P1"]["holdout"]["yearly"])})
    tr = T or {}
    w("| Year | " + " | ".join(INSTS) + " |")
    w("|---|" + "---|" * len(INSTS))
    for y in range(min(years), max(years) + 1):
        cells = []
        for i in INSTS:
            parts = []      # training (to Nov 30 2024) and holdout (from Dec 1 2024) pieces of the year
            for src in (tr.get(i, {}).get("P1_yearly", {}), R[i]["P1"]["holdout"]["yearly"]):
                for k, v in src.items():
                    if int(k) == y:
                        parts.append(v)
            if parts:
                n = sum(p["n"] for p in parts)
                mean = sum(p["n"] * p["mean_bps"] for p in parts) / n
                tot = sum(p["sum_pct"] for p in parts)
                cells.append(f"{f(mean)} ({f(tot)}%)")
            else:
                cells.append("-")
        w(f"| {y} | " + " | ".join(cells) + " |")
    w("\n(Training run to Nov 30 2024, holdout from Dec 1 2024; 2024 combines both. 2026 ends Nov 25.)\n")
    w("### 3. Did the edge shrink after the paper? (P1, mean bps a trade, 95% interval, mean R)\n")
    w("| Instrument | Before the sample (2007-2015) | The paper's sample (2016 - Feb 17 2023) | After publication "
      "(Apr 10 2023 on) |")
    w("|---|---|---|---|")
    for i in ("SPY", "QQQ"):
        cells = []
        for rd in ("pre_paper", "paper_sample", "post_pub"):
            s = R[i]["P1"][rd]
            cells.append(f"{f(s['mean_bps'])} ({f(s['ci95_bps'][0])} to {f(s['ci95_bps'][1])}), {f(s['mean_R'], 3)}R, "
                         f"n {s['n']}")
        w(f"| {i} | " + " | ".join(cells) + " |")
    w("")
    w("### 4. Our filters on P1 (fitted on training, scored once on the holdout)\n")
    w("| Instrument | Filter | Frozen rule | Training: all / kept (bps) | Holdout kept | Holdout mean (bps) | "
      "Unfiltered holdout | P(mean<=0) | P vs random direction | P helps (vs random subsets) | Passes | Helps |")
    w("|---|---|---|---|---|---|---|---|---|---|---|---|")
    names = {"F1": "candle size / ATR", "F2": "gap in trade direction", "F3": "weekday", "F4": "VIX",
             "F5": "relative volume"}
    for i in INSTS:
        for fn, s in R[i]["filters"].items():
            rl = FZ[i][fn]
            if fn == "F3":
                rule = "weekdays " + ",".join("MTWTF"[k] for k in rl["keep_weekdays"])
                tr_kept = "-"
                tr_all = "-"
            else:
                rule = f"{rl['option']} (q {rl['q1']:.3g}/{rl['q2']:.3g})"
                tr_all = f(rl["train_all_bps"])
                tr_kept = f(rl["train_means_bps"][rl["option"]])
            w(f"| {i} | {fn} {names[fn]} | {rule} | {tr_all} / {tr_kept} | {s['kept_share']:.0%} ({s['n']}) | "
              f"{f(s['mean_bps'])} | {f(R[i]['P1']['holdout']['mean_bps'])} | {pv(s['p_mean_le0'])} | "
              f"{pv(s['p_null_random_dir'])} | {pv(s['p_helps'])} | {'YES' if s['passes'] else 'no'} | "
              f"{'YES' if s['helps'] else 'no'} |")
    w("")
    w("### 5. The papers' sizing (1% risk a trade, at most 4x), compounded from $25,000\n")
    for i in ("QQQ", "SPY"):
        sz = R["sizing"][i]
        a, u, l3 = sz["replication_paper_costs"], sz["replication_uncapped"], sz["replication_3x_leg"]
        w(f"**{i}, paper A's own window and costs (Jan 1 2016 - Feb 17 2023, $0.0005 a share, no slippage):** "
          f"{sz['replication_trades']} trades, win rate {sz['replication_win_rate']:.0%}, mean "
          f"{f(sz['replication_mean_R'], 3)}R, long {sz['replication_share_long']:.0%}; capped at 4x "
          f"{f(a['total_pct'], 0)}% (max drawdown {a['max_dd_pct']:.0f}%); uncapped {f(u['total_pct'], 0)}%; "
          f"3x leg (TQQQ-like) {f(l3['total_pct'], 0)}% (max drawdown {l3['max_dd_pct']:.0f}%).\n")
    w("| Instrument | Period (our costs) | 4x cap: total | a year | worst drawdown | worst trade | 3x leg: total | "
      "a year | worst drawdown | worst trade |")
    w("|---|---|---|---|---|---|---|---|---|---|")
    for i in ("QQQ", "SPY"):
        sz = R["sizing"][i]
        for per in ("pre_paper", "paper_sample", "post_pub", "holdout"):
            a, b = sz[per + "_4x_base"], sz[per + "_3x_leg_base"]
            w(f"| {i} | {per} | {f(a['total_pct'], 0)}% | {f(a['cagr_pct'], 1)}% | {a['max_dd_pct']:.0f}% | "
              f"{f(a['worst_trade_pct'], 1)}% | {f(b['total_pct'], 0)}% | {f(b['cagr_pct'], 1)}% | {b['max_dd_pct']:.0f}% | "
              f"{f(b['worst_trade_pct'], 1)}% |")
    w("")

if ST:
    w("### 6. Stage 2: paper B on every stock (after its sample), our costs\n")
    w("| Set | Days | Trades | A day | Mean (bps) | Median | w/o top 1% | Win | Mean R (gross R) | Stop size (bps) | "
      "P(mean<=0) | P vs random direction | Passes | 1x portfolio a year | Paper sizing total (max drawdown) |")
    w("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for k in ("S1", "S0", "S1_sanity", "S0_sanity"):
        if k not in ST:
            continue
        s = ST[k]
        ps = s.get("paper_sizing", {})
        w(f"| {s['label']} | {s['days']} | {s['n']} | {s['trades_a_day']:.1f} | {f(s['mean_bps'])} | "
          f"{f(s['median_bps'])} | {f(s['mean_wo_top1_bps'])} | {s['win_rate']:.0%} | {f(s['mean_R'], 3)} "
          f"({f(s.get('gross_mean_R'), 3)}) | {f(s.get('median_rfrac_bps'), 0, False)} | {pv(s['p_mean_le0'])} | "
          f"{pv(s['p_null_random_dir'])} | {'YES' if s['passes'] else 'no'} | {f(s['port_1x_year_pct'])}% | "
          f"{(f(ps.get('total_pct'), 0) + '% (' + f(ps.get('max_dd_pct'), 0, False) + '%)') if ps else '-'} |")
    w("")
    w("Costs (mean bps a trade): gross / the paper's (commission only) / half our slippage / ours / double\n")
    w("| Set | Gross | Paper's | Half ours | Ours | Double |")
    w("|---|---|---|---|---|---|")
    for k in ("S1", "S0", "S1_sanity", "S0_sanity"):
        if k in ST:
            s = ST[k]
            w(f"| {s['label']} | {f(s['gross_mean_bps'])} | {f(s.get('mean_bps_paper_costs'))} | "
              f"{f(s.get('mean_bps_half_ours'))} | {f(s['mean_bps'])} | {f(s.get('mean_bps_double'))} |")
    w("")

print("\n".join(out))
