"""Write TABLES.md from the scorer's results (PLAN.md section 10).

    python -I report.py --fit results_fit.json --test results_test.json [--kalshi results_kalshi.json] --out TABLES.md
"""
import argparse
import json

VARS = ["V1", "V2", "V3", "V4", "V5", "FULL1", "FULL7"]
NAMES = {"V1": "V1 95-97c, 1 day", "V2": "V2 97-99c, 1 day", "V3": "V3 95-97c, 7 days", "V4": "V4 97-99c, 7 days",
         "V5": "V5 headline, best fit category", "FULL1": "95-99c, 1 day (descriptive)",
         "FULL7": "95-99c, 7 days (descriptive)"}


def pct(x, d=1):
    return "-" if x is None else f"{100 * x:+.{d}f}%"


def money(x):
    return "-" if x is None else f"${x:,.0f}"


def pl(x, d=1):
    return "-" if x is None else f"{100 * x:.{d}f}%"


def num(x, d=3):
    return "-" if x is None else f"{x:.{d}f}"


def variant_rows(res, label):
    out = [f"### {label}: the rules", "",
           "| Rule | Entries | Won | Upsets | Mean price | Mean net a $1 | Days locked (median) | R a locked $-year "
           "| T-bill | E = R - T (90%) | P trade | P portfolio | Fair-price null | E weighted to frame |",
           "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for v in VARS:
        s = res["variants"].get(v, {}).get("all")
        if not s or not s.get("n"):
            continue
        out.append(f"| {NAMES[v]} | {s['n']} | {pl(s['win_rate'], 2)} | {s['upsets']} ({s['lost']} lost, "
                   f"{s['half']} 50-50) | {100 * s['mean_price']:.2f}c | {pct(s['mean_r'], 2)} | "
                   f"{s['median_days']:.2f} | {pct(s['R'])} | {pl(s['T'], 2)} | {pct(s['E'])} "
                   f"({pct(s.get('E_lo90'))} to {pct(s.get('E_hi90'))}) | {num(s.get('P_trade'), 4)} | "
                   f"{num(s.get('P_portfolio'), 4)} | {num(s.get('P_fair_null'), 4)} | "
                   f"{pct(s.get('frame_weighted_E'))} |")
    out += ["", f"### {label}: by category", "",
            "| Rule | Category | Entries | Won | Upsets | Mean price | Mean net a $1 | Days (median) | R | E |",
            "|---|---|---|---|---|---|---|---|---|---|"]
    for v in VARS:
        if v not in res["variants"]:
            continue
        for c in ("sports", "politics", "other"):
            s = res["variants"][v].get(c)
            if not s or not s.get("n"):
                continue
            out.append(f"| {NAMES[v]} | {c} | {s['n']} | {pl(s['win_rate'], 2)} | {s['upsets']} | "
                       f"{100 * s['mean_price']:.2f}c | {pct(s['mean_r'], 2)} | {s['median_days']:.2f} | "
                       f"{pct(s['R'])} | {pct(s['E'])} |")
    out += ["", f"### {label}: sensitivities, the other side, capacity and money", "",
            "| Rule | Pay 0.5c more: mean net, E | Slow (15 min later): entries, missed, mean net, E | Days + 1: E "
            "| No fee: mean net | Other side: n, won, net | Capacity a chance (median, mean) | All markets a year "
            "| $2,000 becomes (trades, worst week) | $700 becomes |",
            "|---|---|---|---|---|---|---|---|---|---|"]
    for v in VARS:
        x = res["variants"].get(v)
        if not x or not x["all"].get("n"):
            continue
        s, sl, sw, dp, o = x["all"], x["slip_0.5c"], x["slow_15min"], x["days_plus_1"], x["other_side"]
        a2, a7 = x.get("account_2000", {}), x.get("account_700", {})
        slow = (f"{sw.get('n', 0)}, {sw.get('missed')}, {pct(sw.get('mean_r'), 2)}, {pct(sw.get('E'))}"
                if sw.get("n") else f"0, {sw.get('missed')}")
        out.append(f"| {NAMES[v]} | {pct(sl['mean_r'], 2)}, {pct(sl['E'])} | {slow} | {pct(dp['E'])} | "
                   f"{pct(x.get('no_fee_mean_r'), 2)} | {o['n']}, {o['won']}, {pct(o.get('mean_r'))} | "
                   f"${s['median_cap']:,.0f}, ${s['mean_cap']:,.0f} | {money(x.get('ceiling_per_year'))} | "
                   + (f"${a2['end']:,.0f} ({a2['trades_taken']}, ${a2['worst_week']:,.0f}) | ${a7['end']:,.0f} |"
                      if a2 else "- | - |"))
    return out


def calib_rows(res, label, key):
    tab = res["calibration"].get(key, {})
    if key.startswith("snap"):
        what = (f"snapshot: the leader's price at the last trade in the hour before {key[4:-1]} day(s) before the "
                "scheduled end (descriptive, added after the fit period was read)")
    else:
        what = f"first trade in each price bucket within {key[:-1]} day(s) of the scheduled end"
    out = [f"### {label}: calibration, {what}",
           "", "| Price bucket | Category | Markets | Mean price | Won | Lost | Won % (95% CI) | Won % minus price |",
           "|---|---|---|---|---|---|---|---|"]
    for b in sorted({x.split("|")[0] for x in tab}):
        for c in ("all", "sports", "politics", "other"):
            s = tab.get(f"{b}|{c}")
            if not s:
                continue
            out.append(f"| {b} | {c} | {s['n']} | {100 * s['mean_price']:.2f}c | {s['won']} | {s['lost']} | "
                       f"{100 * s['won'] / s['n']:.2f}% ({100 * s['win_lo95']:.1f}-{100 * s['win_hi95']:.1f}) | "
                       f"{100 * (s['won'] / s['n'] - s['mean_price']):+.2f} |")
    return out


def upset_rows(res, label, v):
    ups = res["variants"].get(v, {}).get("upsets", [])
    out = [f"### {label}: every upset of {NAMES[v]} ({len(ups)})", "",
           "| Date (UTC) | Category | Market | Bought | Price | Paid | Disputed | After scheduled end | Days to pay |",
           "|---|---|---|---|---|---|---|---|---|"]
    for u in ups:
        q = (u["question"] or "").replace("|", "/")[:110]
        out.append(f"| {u['date']} | {u['cat']} | {q} | {u['outcome']} | {100 * u['price']:.1f}c | {u['pay']} | "
                   f"{'yes' if u['disputed'] else ''} | {'yes' if u['after_S'] else ''} | {u['days_to_pay']} |")
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fit", required=True)
    ap.add_argument("--test", default=None)
    ap.add_argument("--kalshi", default=None)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    lines = ["# Near-certain contracts: all tables", "",
             "Made by report.py from results_fit.json and results_test.json. Prices are trade-confirmed (a real "
             "taker buy of $10 or more). Percentages a year are simple, on the money locked. 'All markets a year' = "
             "each entry's capacity x its net return x the inverse of its stratum's sampling share, per year: what "
             "taking every chance in the frame at its confirmed size would have made.", ""]
    for path, label in ((a.fit, "Fit (resolved Jan 2024 - Nov 2025)"), (a.test, "Test (resolved Dec 2025 - Nov 2026)")):
        if not path:
            continue
        res = json.load(open(path))
        ag = res["gamma_vs_onchain_agree"]
        lines += [f"## {label}", "", f"Markets: {res['markets']}; payout source: {res['payout_source']}; Gamma vs "
                  f"on-chain price agreement: {ag[0]} of {ag[1]}.", ""]
        lines += variant_rows(res, label) + [""]
        for key in ("7d", "1d", "snap7d", "snap1d"):
            lines += calib_rows(res, label, key) + [""]
        for v in ("V1", "V2", "V3", "V4", "V5"):
            if v in res["variants"]:
                lines += upset_rows(res, label, v) + [""]
    if a.kalshi:
        res = json.load(open(a.kalshi))
        lines += ["## Kalshi cross-check (descriptive, no bar)", "", f"Markets: {res['markets']}", ""]
        for per in ("fit", "test"):
            if per in res:
                lines += variant_rows(res[per], f"Kalshi {per}") + [""] + calib_rows(res[per], f"Kalshi {per}", "7d")
                lines += [""]
    open(a.out, "w").write("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
