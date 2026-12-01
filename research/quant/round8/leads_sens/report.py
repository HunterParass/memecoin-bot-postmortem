"""Tables from short/short_sens.json and cef/cef_sens.json -> TABLES.md (all POST-HOC). Usage: python -I report.py"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))


def pct(x, d=1):
    return "-" if x is None else f"{100 * x:+.{d}f}%"


def pv(x):
    return "-" if x is None else ("<0.0001" if x < 0.0001 else f"{x:.4f}")


def short_tables(s):
    out = ["## Short new listings (round8/shortnew test 1): POST-HOC sensitivities", ""]
    r = s["reproduction"]
    out += [f"Rebuilt from fresh downloads with shortnew's engine: {r['trades']} trades, largest difference from "
            f"shortnew's trades_score.csv {r['max_abs_diff_ret']:.2g} ({r['n_diff_over_1e-5']} trades differ by "
            "more than 0.00001).", ""]
    out += ["### ACT and PNUT", "",
            "| Coin | Perp first day | Entry (close of) | Perp/spot at entry | Highest / entry | Ended | Return | "
            "Funding |", "|---|---|---|---|---|---|---|---|"]
    for t in s["act_pnut_trades"]:
        i = s["act_pnut"][t["symbol"]]
        out.append(f"| {t['symbol']} | {i['perp_first_day']} | {t['entry_day']} | {i['perp_over_spot_at_entry']:.4f} | "
                   f"{t['max_x']:.2f}x | {t['reason']} ({t['exit_day']}) | {pct(t['ret'])} | {pct(t['funding'], 2)} |")
    out += ["", "### Every variant, without and with ACT and PNUT (P = month-block bootstrap of the mean minus "
            "T-bills, one-sided; shortnew's bar was 0.01)", "",
            "| Variant | ACT+PNUT | Trades | Mean | Median | Wiped out | P (study seed) | P, seeds 1-10 | "
            "P, 200-seed average | Seeds with P >= 0.01 | P, 2-month blocks (200-seed avg) |",
            "|---|---|---|---|---|---|---|---|---|---|---|"]
    for name, v in s["variants"].items():
        for lab in ("without_act_pnut", "with_act_pnut"):
            x = v[lab]
            sd = x["P_seeds_1_10"]
            out.append(f"| {name.replace('_', ' ')} | {'in' if lab == 'with_act_pnut' else 'out'} | {x['trades']} | "
                       f"{pct(x['mean'])} | {pct(x['median'])} | {x['wiped_out']} | {pv(x['P_study_seed'])} | "
                       f"{min(sd):.4f}-{max(sd):.4f} | {pv(x['P_200_seed_mean'])} | "
                       f"{100 * x['share_of_200_seeds_at_or_above_0.01']:.0f}% | "
                       f"{pv(x['P_2month_blocks_200_seed_mean'])} |")
    out += ["", "Entered a day later, no trade lands between the two wipe-out points (about 1.82x and 1.90x), so the "
            "10% margin changes nothing there and the last two rows equal the 'entry one day later' rows.", "",
            "### Against random old coins (shortnew's second bar line)", "",
            "| Case | Null value for ACT and PNUT | Mean minus null | P |", "|---|---|---|---|"]
    for k, v in s["vs_random_old_coins"].items():
        out.append(f"| {k.replace('_', ' ')} | {pct(v.get('null_value'), 2) if 'null_value' in v else '-'} | "
                   f"{pct(v['mean_minus_null'])} | {pv(v['P'])} |")
    out += ["", "### Paper-test size: chance of P < 0.05 (vs T-bills) at the observed edge and spread", ""]
    pw = s["power_p05"]
    ns = list(next(iter(pw.values()))["power_by_trades"])
    out += ["| Edge from | Edge a trade | " + " | ".join(f"{n} shorts" for n in ns) +
            " | 80% needs (normal approx., with month clumping) |", "|---|---|" + "---|" * (len(ns) + 1)]
    for k, v in pw.items():
        out.append(f"| {k.replace('_', ' ')} | {pct(v['edge_per_trade'])} | " +
                   " | ".join(f"{100 * v['power_by_trades'][n]:.0f}%" for n in ns) +
                   f" | {v['n_with_clumping']:.0f} (no clumping: {v['n_iid']:.0f}) |")
    out.append(f"\nScored years: {s['trades_a_month_scored']:.1f} shorts a month.")
    return out


def cef_tables(c):
    out = ["", "## Closed-end funds (round8/cef rule 3): POST-HOC sensitivities", "",
           f"Test months: {c['months']} (holding months from {c['first_decision']} to {c['last_hold_end']}).", ""]
    a, r = c["as_scored"], c["as_scored_reference"]
    out += [f"Rebuilt from fresh downloads with round8/cef's scripts (copied unchanged): rule 3 as scored "
            f"{pct(a['vs_basket_a_year'], 2)} a year over the basket (P {pv(a['p_basket'])}), "
            f"{pct(a['vs_nav_a_year'], 2)} over own NAV (P {pv(a['p_nav'])}); published "
            f"{pct(r['vs_basket_a_year'], 2)} (P {pv(r['p_basket'])}) and {pct(r['vs_nav_a_year'], 2)} "
            f"(P {pv(r['p_nav'])}).", ""]
    out += ["| Variant | a year | $2,000 became | vs basket a year | P | vs own NAV a year | P | vs SPY a year | P | "
            "worst fall | costs a year |", "|---|---|---|---|---|---|---|---|---|---|---|"]
    names = ["as_scored", "as_traded", "as_traded_no_energy", "as_traded_without_review_top5",
             "as_traded_without_own_top5", "as_traded_no_energy_without_its_top5", "as_traded_double_costs",
             "as_traded_no_energy_double_costs", "as_traded_trade_one_day_later",
             "as_traded_no_energy_trade_one_day_later"]
    for nm in names:
        if nm not in c:
            continue
        v = c[nm]
        out.append(f"| {nm.replace('_', ' ')} | {pct(v['a_year'])} | ${v['end_2000']:,.0f} | "
                   f"{pct(v['vs_basket_a_year'], 2)} | {pv(v['p_basket'])} | {pct(v['vs_nav_a_year'], 2)} | "
                   f"{pv(v['p_nav'])} | {pct(v.get('vs_spy_a_year'), 2)} | {pv(v.get('p_spy'))} | "
                   f"{pct(v['worst_fall'], 0)} | {pct(v['cost_a_year'], 2)} |")
    v = c["as_traded"]
    out += ["", f"As-traded rule 3 against 2,000 random portfolios of the same funds: random average "
            f"{pct(v['random_mean_a_year'])} a year, share as good {pv(v['p_random'])}.",
            f"Top 5 contributors as traded: {', '.join(c['as_traded_top5_names'])} "
            f"({100 * c['as_traded_contributions']['share_top5']:.0f}% of the gain over the basket); "
            f"without energy funds: {', '.join(c['as_traded_no_energy_top5_names'])} "
            f"({100 * c['as_traded_no_energy_contributions']['share_top5']:.0f}%).", ""]
    e = c["eligibility_changes"]
    out += [f"The as-traded screen changed eligibility in {e['fund_months']} fund-months ({len(e['funds'])} funds: "
            f"{', '.join(e['funds'])}) and rule 3's picks in {c['rule3_pick_changes']['months']} of "
            f"{c['months']} months:", ""]
    out += ["| Month end | Dropped | Taken instead |", "|---|---|---|"]
    for d, dropped, added in c["rule3_pick_changes"]["list"]:
        out.append(f"| {d} | {', '.join(dropped)} | {', '.join(added)} |")
    conf = c["split_events_confirmed_by_nav_jump"]
    out += ["", "Split events used (Yahoo's chart splits, 2016-06 on; ratio = new shares per old share): " +
            "; ".join(f"{t} {d} {x:g}" for t, d, x in c["split_events_used"]) + ". Matched by a jump in the NAV as "
            f"published: {sum(conf.values())} of {len(conf)} (not: "
            f"{', '.join(k for k, v in conf.items() if not v) or 'none'}). Dollar volume, median of the 20 days "
            "before over the 20 after each split: " +
            ", ".join(f"{k.split()[0]} {v:g}" for k, v in c["dollar_volume_before_over_after_split"].items()) +
            " (none near the split factor, so volume was adjusted along with the price).", ""]
    nv = c["nav_equals_price_days"]
    out += [f"Days where Nasdaq's NAV equals the price for 5% or more of funds (round8/cefjan's data fault): "
            f"{nv['days_with_5pct_or_more_of_funds']} ({nv['first_last'][0]} to {nv['first_last'][1]}); in the "
            f"test years: {', '.join(nv['in_test_years']) or 'none'}; signal days or month ends hit: "
            f"{', '.join(nv['test_signal_or_month_end_days_hit']) or 'none'}.", ""]
    out += ["### Paper-test length: chance of P < 0.05 at the observed edge (6-month block bootstrap)", ""]
    for k, v in c["power_p05"].items():
        ms = list(v["by_months"])
        out += [f"**{k.replace('_', ' ')}** (edge {pct(v['edge_vs_basket_a_year'], 2)} a year over the basket, "
                f"{pct(v['edge_vs_nav_a_year'], 2)} over own NAV)", "",
                "| Test | " + " | ".join(f"{m} months" for m in ms) + " |", "|---|" + "---|" * len(ms)]
        for t, lab in (("both", "beat both, each P < 0.05"), ("basket", "beat the basket"),
                       ("own_nav", "beat own NAV")):
            out.append(f"| {lab} | " + " | ".join(f"{100 * v['by_months'][m][t]:.0f}%" for m in ms) + " |")
        out.append("")
    return out


def main():
    s = json.load(open(os.path.join(HERE, "short", "short_sens.json")))
    c = json.load(open(os.path.join(HERE, "cef", "cef_sens.json")))
    lines = ["# Post-hoc sensitivities of the two leads: every table", "",
             "Generated by `report.py` from `short/short_sens.json` and `cef/cef_sens.json`. **All POST-HOC**: run "
             "after both studies were scored and reviewed; they do not change either frozen verdict.", ""]
    lines += short_tables(s) + cef_tables(c)
    open(os.path.join(HERE, "TABLES.md"), "w").write("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
