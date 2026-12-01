"""Write TABLES.md from the result files here (events_summary.json, census.json, fit_results.json, results.json,
paths_all.json, rule3.json, panel_checks.json). No data is downloaded or computed.

Usage: python -I -B report.py
"""
import csv
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
NAMES = {"T": "tender offer (common shares)", "T_pref": "tender offer for preferred shares", "S": "settlement / "
         "standstill", "A": "activist campaign start (first 13D)", "R_announce": "rights offering (announcement)",
         "R_exdate": "rights offering (ex-date)", "R": "rights offering"}
RULES = {"R1_tender": "R1 tender offers", "R2_settlement": "R2 settlements", "R3_activist_13d": "R3 activist 13D",
         "R4_pooled": "R4 all three pooled"}


def j(name):
    p = os.path.join(HERE, name)
    return json.load(open(p)) if os.path.exists(p) else None


def pc(x, d=1):
    return "" if x is None else f"{x * 100:+.{d}f}%"


def pp(x):
    return "" if x is None else ("<0.0001" if x < 0.0001 else f"{x:.4f}")


def main():
    L = ["# Closed-end fund events: tables", ""]
    ev = j("events_summary.json")
    rows = list(csv.DictReader(open(os.path.join(HERE, "events.csv"))))
    L += ["## 1. Events of the 322 listed funds (with prices), by year of announcement", ""]
    types = ["T", "T_pref", "S", "A", "R"]
    L += ["| Year | " + " | ".join(NAMES[t] for t in types) + " |", "|---|" + "---|" * len(types)]
    for y in sorted(ev["by_year_type"]):
        c = ev["by_year_type"][y]
        L.append(f"| {y} | " + " | ".join(str(c.get(t, 0)) for t in types) + " |")
    L.append("| all | " + " | ".join(str(ev["by_type"].get(t, 0)) for t in types) + " |")
    L += ["", f"Rights offerings with no announcement found in the 120 days before the ex-date: "
          f"{ev['rights_without_announcement']}. Distinct funds with a common-share tender: "
          f"{len({r['ticker'] for r in rows if r['type'] == 'T'})}.", ""]
    ce = j("census.json")
    if ce:
        L += ["## 2. The census: listed CEFs alive at the end of 2016 and how they ended (no prices)", ""]
        L += [f"Candidates checked: {ce['candidates']} ({dict(ce['by_kind'])}). CEFs: {ce['cef']} "
              f"(listed {ce['cef_listed']}, unlisted {ce['cef_unlisted']}). Listed and alive at the end of 2016: "
              f"{ce['listed_alive_end_2016']}, of which in round8/cef's list {ce['of_which_in_round8_cef']}. "
              f"Status on Nov 30, 2026: {dict(ce['status_of_listed_alive_end_2016'])}. Alive but not in round8/cef's "
              f"list: {ce['alive_not_in_round8_cef']}.", ""]
        modes = ["M", "L", "C", "O", "?"]
        mn = {"M": "merged into another fund", "L": "liquidated", "C": "converted (open-end, ETF, interval)",
              "O": "other / unknown", "?": "not searched"}
        L += ["| Year gone | " + " | ".join(mn[m] for m in modes) + " | all |", "|---|" + "---|" * (len(modes) + 1)]
        for y, c in ce["gone_by_year_mode"].items():
            L.append(f"| {y} | " + " | ".join(str(c.get(m, 0)) for m in modes) + f" | {sum(c.values())} |")
        g = ce["gone_by_mode"]
        L.append("| all | " + " | ".join(str(g.get(m, 0)) for m in modes) + f" | {sum(g.values())} |")
        L += ["", "Announcements (first matching filing) by year: " + "; ".join(
            f"{y}: " + ", ".join(f"{k} {v}" for k, v in c.items()) for y, c in ce["announced_by_year_mode"].items()),
              f"Median days from the first matching filing to the end: {ce['announce_to_death_days_median']}.", "",
              "Which way-out queries matched (C is decided first, then M, then L): " + "; ".join(
                  f"{k} {v}" for k, v in ce["way_out_query_overlap"].items()) + ".", ""]
    pa = j("paths_all.json")
    if pa:
        L += ["## 3. Discount paths (price / NAV - 1), days around the announcement (day 0)", ""]
        show = ["-60", "-20", "-5", "-1", "0", "1", "5", "20", "63", "120"]
        L += ["| Type | events | " + " | ".join(f"day {s}" for s in show) + " |", "|---|---|" + "---|" * len(show)]
        for t, r in pa["types"].items():
            L.append(f"| {NAMES.get(t, t)} (mean) | {r['events']} | " +
                     " | ".join(pc(r["mean_path"].get(s)) for s in show) + " |")
            L.append("| ... median | | " + " | ".join(pc(r["median_path"].get(s)) for s in show) + " |")
        L += ["", "| Type | change day -1 to +1 | to +5 | to +20 | to +63 | to +120 | share narrower at +20 | "
              "+20 minus basket |", "|---|---|---|---|---|---|---|---|"]
        for t, r in pa["types"].items():
            c = r["change_from_day_minus1"]
            L.append(f"| {NAMES.get(t, t)} | " + " | ".join(pc(c[k]["mean"]) for k in ("1", "5", "20", "63", "120"))
                     + f" | {c['20']['share_narrower'] * 100:.0f}% | {pc(r['change_vs_basket']['20']['mean'])} |"
                     if c["20"]["share_narrower"] is not None else f"| {NAMES.get(t, t)} | n/a |")
        L.append("")
    fr = j("fit_results.json")
    if fr:
        L += ["## 4. The fit period (entries 2005 - 2016): mean net excess per event over the basket", "",
              f"Chosen entry-discount filter X: **{fr['chosen_X']}** (R4's mean e by X: " +
              ", ".join(f"{k} {pc(v, 2)}" for k, v in fr["score_R4_mean_e"].items()) + ").", "",
              "| X | Rule | events | mean e | P | mean d | P | uncentred |", "|---|---|---|---|---|---|---|---|"]
        for x, rr in fr["by_X"].items():
            for nm, v in rr.items():
                s = v["stats"]
                L.append(f"| {x} | {RULES[nm]} | {s['n']} | {pc(s.get('mean_e'), 2)} | {pp(s.get('p_basket'))} | "
                         f"{pc(s.get('mean_d'), 2)} | {pp(s.get('p_random'))} | {pp(s.get('uncentred_share'))} |")
        L.append("")
    rs = j("results.json")
    if rs:
        L += [f"## 5. The test (entries {rs['period'][0]} - {rs['period'][1]}), scored once; X = {rs['X']}; "
              f"bar P < {rs['alpha']:.4f}", "",
              "| Rule | events | hold (days) | discount at entry | net per event | basket | e (net - basket) | P | "
              "e > 0 | random days (same fund) | d | P | uncentred | SPY same windows | pass? |",
              "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
        for nm, s in rs["rules"].items():
            if not s.get("n"):
                L.append(f"| {RULES[nm]} | 0 | | | | | | | | | | | | | no |")
                continue
            L.append(f"| {RULES[nm]} | {s['n']} | {s['mean_hold_days']:.0f} | {pc(s['mean_disc_entry'])} | "
                     f"{pc(s['mean_net'], 2)} | {pc(s['mean_basket'], 2)} | {pc(s['mean_e'], 2)} | "
                     f"{pp(s['p_basket'])} | {s['share_e_pos'] * 100:.0f}% | {pc(s.get('mean_null2'), 2)} | "
                     f"{pc(s.get('mean_d'), 2)} | {pp(s.get('p_random'))} | {pp(s.get('uncentred_share'))} | "
                     f"{pc(s['mean_spy'], 2)} | {'yes' if s['pass'] else 'no'} |")
        L += ["", "Events dropped (not in the panel, not eligible at entry, the X filter, fund already held, no days "
              "left): " + "; ".join(f"{RULES[nm]} {s.get('dropped')}" for nm, s in rs["rules"].items()), ""]
        L += ["| Rule | $2,000 in 10 slots became | same windows in the CEF basket | trades | skipped (no free slot) |",
              "|---|---|---|---|---|"]
        for nm, s in rs["rules"].items():
            if s.get("dollars"):
                d = s["dollars"]
                L.append(f"| {RULES[nm]} | ${d['rule']['end_value']:,.0f} | "
                         f"${d['same_windows_in_basket']['end_value']:,.0f} | {d['rule']['trades']} | "
                         f"{d['rule']['skipped_no_free_slot']} |")
        L += ["", f"Same span ({rs['span'][0]} - {rs['span'][1]}): SPY ${rs['spy_2000']:,.0f}; T-bills "
              f"${rs['tbills_2000']:,.0f}.", ""]
        for nm, s in rs["rules"].items():
            if s.get("by_year"):
                L.append(f"- {RULES[nm]} by year (events, mean e): " + "; ".join(
                    f"{y} {v['n']} {pc(v['mean_e'], 1)}" for y, v in s["by_year"].items()))
        L.append("")
    r3 = j("rule3.json")
    if r3:
        b, p = r3["rebuilt"], r3["published"]
        L += ["## 6. Round8/cef's rule 3 and the events (test months Jan 2017 - Nov 2026)", "",
              f"Rebuilt from this study's fresh downloads with round8/cef's code: {pc(b['rule3_a_year'])} a year, "
              f"{pc(b['excess_vs_basket_a_year'], 2)} a year over the basket (P {pp(b['p_basket'])}); published: "
              f"{pc(p['rule3_a_year'])}, {pc(p['excess_vs_basket_a_year'], 2)} (P {pp(p['p_basket'])}). "
              f"{r3['fund_months']} fund-months, {r3['funds']} funds.", "",
              "| Events | fund-months touched | share | share of the gross excess over the basket | funds touched or "
              "with an event within 12 months of a pick | rule 3 with touched fund-months swapped: vs basket a year "
              "| P |",
              "|---|---|---|---|---|---|---|"]
        for g, v in r3["groups"].items():
            L.append(f"| {g} | {v['fund_months_touched']} | {v['share_of_fund_months'] * 100:.1f}% | "
                     f"{v['share_of_gross_excess'] * 100:+.1f}% | {v['funds_touched_or_event_within_12m']} | "
                     f"{pc(v['swapped']['excess_vs_basket_a_year'], 2)} | {pp(v['swapped']['p_basket'])} |")
        L += ["", "Touched funds (closing events): " + ", ".join(r3["groups"]["closing (T or S)"]["touched_funds"]),
              ""]
    ck = j("panel_checks.json")
    if ck:
        L += ["## 7. Data checks (round8/cef's prepare.py on this study's downloads)", "",
              f"Funds {ck['funds']}; days {ck['days']}; price splice {ck['splice']}; distribution source "
              f"{ck.get('distribution_source')}; funds with a price before 2014 "
              f"{ck['funds_with_price_before_2014']}.", ""]
    open(os.path.join(HERE, "TABLES.md"), "w").write("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
