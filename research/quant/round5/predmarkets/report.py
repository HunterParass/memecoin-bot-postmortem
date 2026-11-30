"""Markdown tables for RESULTS.md from results_fit.json, results_test.json, results_kalshi.json, universe.json.

    python -I report.py research/quant/round5/predmarkets > tables.md
"""
import json
import os
import sys

D = sys.argv[1]


def load(name):
    p = os.path.join(D, name)
    return json.load(open(p)) if os.path.exists(p) else None


def pct(x, nd=1, sign=True):
    if x is None:
        return "-"
    return f"{x * 100:+.{nd}f}" if sign else f"{x * 100:.{nd}f}"


def ci(lo, hi, nd=1):
    return f"{pct(lo, nd)} to {pct(hi, nd)}"


def yr(x):
    """Return a year, simple (not compounded); below -100% the money is gone within the year."""
    return "below -100" if x is not None and x < -1 else pct(x, 0)


def pval(p):
    return "<0.0001" if p == 0 else f"{p:.4f}" if p < 0.01 else f"{p:.3f}"


def cal_table(res, h, title):
    c = res["calibration"][h]
    print(f"\n#### {title}: {c['markets']} markets, Brier {c.get('brier', float('nan')):.3f}\n")
    print("| YES price | Markets | Avg price | Resolved YES | Gap, points (90%) |")
    print("|---|---|---|---|---|")
    for r in c.get("table", []):
        lo, hi = r["bucket"]
        if not r["n"]:
            print(f"| {lo * 100:.0f}-{hi * 100:.0f} | 0 | - | - | - |")
            continue
        print(f"| {lo * 100:.0f}-{hi * 100:.0f} | {r['n']} | {r['price'] * 100:.1f} | {r['share_yes'] * 100:.1f} | "
              f"{pct(r['gap'])} ({ci(r['gap_lo'], r['gap_hi'])}) |")


def cal_by_cat(res, title):
    cats = ["politics", "sports", "crypto", "other"]
    cc = res["calibration_by_category_7d"]
    print(f"\n#### {title}\n")
    print("| YES price | " + " | ".join(f"{c} (n, gap)" for c in cats) + " |")
    print("|---|" + "---|" * len(cats))
    rows = cc[cats[0]].get("table", [])
    for i, r in enumerate(rows):
        lo, hi = r["bucket"]
        cells = []
        for c in cats:
            t = cc[c].get("table", [])
            x = t[i] if i < len(t) else {"n": 0}
            cells.append(f"{x['n']}, {pct(x['gap'])}" if x["n"] else "0")
        print(f"| {lo * 100:.0f}-{hi * 100:.0f} | " + " | ".join(cells) + " |")
    print("| Brier | " + " | ".join(f"{cc[c].get('brier', float('nan')):.3f} (n {cc[c]['markets']})"
                                    for c in cats) + " |")


def rules_table(res, title, chosen=()):
    print(f"\n#### {title}\n")
    print("| Variant | Bets | Net a bet (90%) | Median | P | Won | Return a year (90%) | Days locked | "
          "Gross | No fee | Null a bet | Rule - null (90%) |")
    print("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for v in res["variants"]:
        mark = " **(chosen)**" if v["name"] in chosen else ""
        if not v["bets"]:
            print(f"| {v['family']}. {v['name']}{mark} | 0 | - | - | - | - | - | - | - | - | - | - |")
            continue
        print(f"| {v['family']}. {v['name']}{mark} | {v['bets']} | {pct(v['mean'])} ({ci(v['lo'], v['hi'])}) | "
              f"{pct(v['median'])} | {pval(v['P'])} | {pct(v['win_rate'], 0, False)}% | "
              f"{yr(v['per_year'])}% ({yr(v['per_year_lo'])} to {yr(v['per_year_hi'])}) | {v['days_mean']:.1f} | "
              f"{pct(v['gross_mean'])} | {pct(v.get('nofee_mean'))} | {pct(v.get('null_mean'))} | "
              f"{pct(v.get('minus_null'))} ({ci(v.get('minus_null_lo'), v.get('minus_null_hi'))}) |")


def risk_table(res, title, chosen=()):
    print(f"\n#### {title}\n")
    print("| Variant | Worst losing streak | Worst bet | Avg winning bet | Wins one worst loss erases | "
          "Avg entry price | Such bets a month (whole listing) | Bets lost (95% upper) | Break-even loss rate |")
    print("|---|---|---|---|---|---|---|---|---|")
    for v in res["variants"]:
        if not v["bets"] or (chosen and v["name"] not in chosen):
            continue
        w = v.get("wins_erased_by_worst")
        print(f"| {v['family']}. {v['name']} | {v['worst_streak']} | {pct(v['worst_loss'], 0)}% | "
              f"{pct(v.get('avg_win'))}% | {w:.0f} |" if w is not None else
              f"| {v['family']}. {v['name']} | {v['worst_streak']} | {pct(v['worst_loss'], 0)}% | "
              f"{pct(v.get('avg_win'))}% | - |", end="")
        held = v["family"] != 4 and v.get("lost") is not None
        loss = (f"{v['lost']} = {v['lost'] / v['bets'] * 100:.1f}% ({v['lost_upper95'] * 100:.1f}%) | "
                f"{v['breakeven_loss_rate'] * 100:.1f}%") if held else "- | -"
        print(f" {v['entry_price_mean'] * 100:.1f} | {v.get('universe_bets_per_month', 0):.0f} | {loss} |")


def split_table(res, key, title, names):
    print(f"\n#### {title}\n")
    print("| Variant | Group | Bets | Net a bet (90%) | P | Won | Return a year |")
    print("|---|---|---|---|---|---|---|")
    for v in res["variants"]:
        if v["name"] not in names:
            continue
        for g, s in v.get(key, {}).items():
            if not s.get("bets"):
                continue
            print(f"| {v['family']}. {v['name']} | {g} | {s['bets']} | {pct(s['mean'])} ({ci(s['lo'], s['hi'])}) | "
                  f"{pval(s['P'])} | {pct(s['win_rate'], 0, False)}% | {yr(s['per_year'])}% |")


def sens_table(reg, alt, title):
    print(f"\n#### {title}\n")
    print("| Variant | Bets | Net a bet (90%) | P | Bets, no 0.500 | Net a bet, no 0.500 (90%) | P, no 0.500 |")
    print("|---|---|---|---|---|---|---|")

    def cell(v):
        if not v["bets"]:
            return "0 | - | -"
        return f"{v['bets']} | {pct(v['mean'])} ({ci(v['lo'], v['hi'])}) | {pval(v['P'])}"

    for x, y in zip(reg["variants"], alt["variants"]):
        print(f"| {x['family']}. {x['name']} | {cell(x)} | {cell(y)} |")


def main():
    fit, test, kal, uni = load("results_fit.json"), load("results_test.json"), load("results_kalshi.json"), \
        load("universe.json")
    if uni:
        print("\n#### The listing and the sample\n")
        print(f"Kept {uni['kept']} markets; after the 10-an-event cap {uni['after_event_cap']}; sampled "
              f"{uni['sample']}.\n")
        print("| Dropped because | Markets |\n|---|---|")
        for k, v in sorted(uni["dropped"].items(), key=lambda x: -x[1]):
            print(f"| {k} | {v} |")
        print("\n| Period, category | Kept (universe) | Sampled |\n|---|---|---|")
        for k in sorted(uni["by_period_category"]):
            print(f"| {k} | {uni['by_period_category'][k]} | {uni['sample_by_period_category'].get(k, 0)} |")
    for res, name in ((fit, "fit"), (test, "test")):
        if not res:
            continue
        print(f"\n### {name.upper()} period: {res['months'][0]} to {res['months'][1]} "
              f"({res['markets_with_history']} of {res['markets_in_sample']} sampled markets had prices; "
              f"by category {res['by_category']})")
        for h in ("30d", "7d", "1d"):
            cal_table(res, h, f"Calibration {h} before the scheduled end ({name})")
        cal_by_cat(res, f"Calibration by category, 7 days before ({name}; markets, gap in points)")
        chosen = list(res.get("choice", {}).values())
        rules_table(res, f"All 18 variants ({name}), after costs", chosen)
        risk_table(res, f"Risk, the chosen variants ({name})", chosen)
        split_table(res, "by_category", f"By category, the chosen variants ({name})", chosen)
        split_table(res, "by_year", f"By year, the chosen variants ({name})", chosen)
        fav = [v["name"] for v in res["variants"] if v["family"] in (1, 2)]
        split_table(res, "by_entry_price", f"By entry price, families 1-2 ({name}; descriptive)", fav)
        if "verdict" in res:
            print("\n#### Verdict (test period, the fit-chosen variants, bar P < "
                  f"{res['bar']:.4f})\n")
            print("| Family | Variant | Bets | Net a bet | P | Holds? |\n|---|---|---|---|---|---|")
            for fam, x in sorted(res["verdict"].items()):
                print(f"| {fam} | {x['name']} | {x['bets']} | {pct(x['mean'])} | {pval(x['P'])} | "
                      f"{'YES' if x['holds'] else 'no'} |")
    for name in ("fit", "test"):
        reg, alt = load(f"results_{name}.json"), load(f"results_{name}_nohalf.json")
        if reg and alt:
            sens_table(reg, alt, f"Sensitivity ({name}; added after the fit run, not tested): mids of exactly "
                                 "0.500 (an empty book) treated as missing")
    if fit:
        print("\n#### Half-spread used (today's snapshot; median, cents; [value, live markets in the cell])\n")
        print("| Distance from 0 or 1 | $10k-100k | $100k-1M | over $1M |\n|---|---|---|---|")
        t = fit["half_spread_table"]
        for pb in sorted({k.split(" ")[0] for k in t}):
            cells = [t[f"{pb} vol{vb}"] for vb in range(3)]
            print(f"| {pb} | " + " | ".join(f"{c[0] * 100:.2f} ({c[1]})" for c in cells) + " |")
    if kal:
        print(f"\n### KALSHI cross-check (candle gaps: median {kal['candle_gap_hours_median']:.1f} h, 90th "
              f"percentile {kal['candle_gap_hours_p90']:.1f} h; a quote counts for {kal['fresh_hours']:.0f} h)")
        for per in ("fit", "test"):
            r = kal["periods"].get(per)
            if not r or not r["markets"]:
                continue
            print(f"\n{per}: {r['markets']} markets, by group {r['by_category']}, years {r['years']}")
            for h in ("7d", "1d"):
                cal_table(r, h, f"Kalshi calibration {h} before close ({per})")
            print("\nKalshi half-spread at 7 days, by distance from 0 or 1 (median cents, markets): " +
                  ", ".join(f"{k}: {v[0] * 100:.1f} ({v[1]})" if v[0] is not None else f"{k}: - (0)"
                            for k, v in r["half_spread_7d"].items()))
            rules_table(r, f"Kalshi, the 5 fit-chosen variants ({per}), real bid/ask and fee")


if __name__ == "__main__":
    main()
