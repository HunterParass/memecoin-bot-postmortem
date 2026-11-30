"""Write TABLES.md from fit_results.json, frozen.json, results.json and checks.json. Usage: python -I report.py"""
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script dir
from common import COINS, COST, HERE

F = json.loads((HERE / "fit_results.json").read_text())
Z = json.loads((HERE / "frozen.json").read_text())
OUT = Path(os.environ.get("R8SESSIONS_OUT", HERE))  # a dry run on synthetic prices reads and writes elsewhere
R = json.loads((OUT / "results.json").read_text())
C = json.loads((HERE / "checks.json").read_text())
out = []


def w(s=""):
    out.append(s)


def pct(x, d=1):
    return "n/a" if x is None else f"{x * 100:+.{d}f}%"


def num(x, d=2):
    return "n/a" if x is None else f"{x:.{d}f}"


def pv(x):
    return f"{x:.4f}" if x >= 0.0001 else "<0.0001"


def table(head, rows):
    w("| " + " | ".join(head) + " |")
    w("|" + "---|" * len(head))
    for r in rows:
        w("| " + " | ".join(str(x) for x in r) + " |")
    w()


NAMES = {"V1": "V1 BTC, best session ({})", "V2_ETH": "V2 ETH, best session ({})",
         "V2_SOL": "V2 SOL, best session ({})", "V4": "V4 BTC, avoid US stock hours", "V5": "V5 BTC placebo ({})"}


def label(k):
    if k == "V1":
        return NAMES[k].format(Z["V1_BTC_block"])
    if k == "V2_ETH":
        return NAMES[k].format(Z["V2_ETH_block"])
    if k == "V2_SOL":
        return NAMES[k].format(Z["V2_SOL_block"])
    if k == "V5":
        p = Z["V5_placebo"]
        return NAMES[k].format(f"{p['start_hour']:02d}:00 + {p['length_hours']} h")
    return NAMES[k]


def main():
    T = R["tests"]
    w("# Tables: crypto hour-of-day, sessions and intraday momentum")
    w()
    w(f"Scored years: {R['period'][0]} to {R['period'][1]} (exclusive), read once. Fit years: see section 1. "
      "Returns are after the base costs (spot 0.12% a side, perp 0.07% a side) unless marked gross. "
      "P_ret / P_sharpe: weekly block bootstrap (share of resampled histories where the rule does not beat holding). "
      "P_random: the share of random-hours (V3: random-direction) paths at least as good (uncentred); anchored = "
      "the planned null, circular = Amendment 1 (any start hour, wrapping). Bar (k = 5): P_ret, P_sharpe and both "
      "P_random < 0.01; V3: bootstrap P and random-direction P < 0.01.")
    w()
    w("## 1. Fit years: the six candidate blocks (net annual return at base costs; gross in brackets)")
    w()
    rows = []
    for name in Z["blocks"]:
        hr, L = Z["blocks"][name]
        r = [f"{name} ({hr:02d}:00 + {L} h)"]
        for coin in COINS:
            b = F["coins"][coin]["blocks"][name]
            r.append(f"{pct(b['base']['ann_ret'])} ({pct(b['gross']['ann_ret'])})")
        rows.append(r)
    rows.append(["Hold (for comparison)"] + [pct(F["coins"][c]["hold"]["base"]["ann_ret"]) for c in COINS])
    rows.append(["Chosen"] + [F["coins"][c]["chosen"] for c in COINS])
    rows.append(["Fit period"] + [f"{F['coins'][c]['period'][0][:10]} to {F['coins'][c]['period'][1][:10]}"
                                  for c in COINS])
    rows.append(["Chosen block's in-sample P_random, anchored / circular (biased by the choice)"]
                + [f"{pv(F['coins'][c]['chosen_in_sample_p_random'])} / "
                   f"{pv(F['coins'][c]['chosen_in_sample_p_random_circular'])}" for c in COINS])
    table(["Block", "BTC", "ETH", "SOL"], rows)
    m = F["V3_momentum_fit"]
    w("Momentum anchors on the fit years (perps, pooled over coins):")
    w()
    table(["Anchor", "Trades", "Gross mean a trade", "Net mean a trade (base)", "In-sample P (mean > 0)"],
          [[a, m[a]["trades"], f"{m[a]['pooled_gross_mean_per_trade_pct']:+.4f}%",
            f"{m[a]['pooled_net_mean_per_trade_pct']:+.4f}%", pv(m[a]["in_sample_p_boot"])] for a in m])
    w(f"Frozen: V1 = {Z['V1_BTC_block']}, V2 ETH = {Z['V2_ETH_block']}, V2 SOL = {Z['V2_SOL_block']}, "
      f"V3 anchor = {Z['V3_anchor']}, V5 = {Z['V5_placebo']}.")
    w()

    w("## 2. The frozen tests on the scored years")
    w()
    rows = []
    for k in ("V1", "V2_ETH", "V2_SOL", "V4", "V5"):
        x = T[k]
        b, t = x["base"], x["test"]
        rows.append([label(k), pct(b["ann_ret"]), pct(x["gross"]["ann_ret"]), pct(b["hold"]["ann_ret"]),
                     num(b["sharpe"]), num(b["hold"]["sharpe"]), pct(b["max_dd"], 0), pct(b["hold"]["max_dd"], 0),
                     f"{b['trades_per_year']:.0f}", f"{b['net_mean_per_trade_pct']:+.3f}%",
                     f"${b['usd_2000']:,.0f}", f"${b['hold']['usd_2000']:,.0f}", pv(t["p_ret"]), pv(t["p_sharpe"]),
                     pv(t["p_random"]), pv(t["p_random_circular"]), "PASS" if x["passes"] else "fail"])
    table(["Rule", "Annual (net)", "Annual (gross)", "Hold annual", "Sharpe", "Hold Sharpe", "Worst drop",
           "Hold worst drop", "Round trips a year", "Net a trade", "$2,000 ->", "Hold $2,000 ->", "P_ret",
           "P_sharpe", "P_random (anchored)", "P_random (circular)", "Verdict"], rows)
    w(f"V2 passes only if both ETH and SOL pass: {'PASS' if T['V2_passes'] else 'fail'}.")
    w()
    v3 = T["V3"]
    w(f"**V3 intraday momentum ({v3['anchor']} anchor), BTC+ETH+SOL perps, a third each:**")
    w()
    rows = []
    for sc in COST:
        x = v3[sc]
        rows.append([sc, f"{COST[sc]['perp'] * 100:.3f}%", f"{x['net_mean_per_trade_pct']:+.4f}%", pct(x["ann_ret"]),
                     num(x["sharpe"]), pct(x["max_dd"], 0), f"${x['usd_2000']:,.0f}"])
    table(["Costs", "A side", "Mean a trade", "Annual", "Sharpe", "Worst drop", "$2,000 ->"], rows)
    w(f"Trades a year per coin: {v3['base']['trades_per_coin_per_year']:.0f}. Bootstrap P (mean > 0): "
      f"{pv(v3['p_boot'])}; random-direction P: {pv(v3['p_random_direction'])}. "
      f"Verdict: {'PASS' if v3['passes'] else 'fail'}.")
    w()
    w("Per coin, scored years (base costs):")
    w()
    rows = []
    for c in COINS:
        for r in v3["per_coin"][c]:
            rows.append([c, r["year"], r["trades"], num(r["corr"], 3), f"{r['hit_rate'] * 100:.1f}%",
                         f"{r['gross_pct']:+.4f}%", f"{r['net_pct']:+.4f}%", f"{r['abs_last_pct']:.3f}%"])
    table(["Coin", "Year", "Trades", "Corr(first, last)", "Hit rate", "Gross a trade", "Net a trade",
           "Typical last half-hour move"], rows)

    w("## 3. What costs do (scored years, annual return and $2,000 at the end)")
    w()
    rows = []
    for k in ("V1", "V2_ETH", "V2_SOL", "V4", "V5"):
        rows.append([label(k)] + [f"{pct(T[k][sc]['ann_ret'])} (${T[k][sc]['usd_2000']:,.0f})" for sc in COST])
    rows.append(["V3 momentum (perps)"] + [f"{pct(v3[sc]['ann_ret'])} (${v3[sc]['usd_2000']:,.0f})" for sc in COST])
    table(["Rule", "Gross", "Low", "Base", "Stress"], rows)

    w("## 4. Year by year (scored years, net at base costs; the rule against holding the same coin)")
    w()
    yrs = list(T["V1"]["base"]["by_year"].keys())
    rows = []
    for k in ("V1", "V2_ETH", "V2_SOL", "V4", "V5"):
        rows.append([label(k)] + [f"{pct(T[k]['base']['by_year'][y], 0)} / {pct(T[k]['hold_by_year'][y], 0)}"
                                  for y in yrs])
    rows.append(["V3 momentum"] + [pct(v3["base"]["by_year"].get(y), 0) for y in yrs])
    table(["Rule (rule / hold)"] + [f"{y}{' (Dec)' if y == '2022' else ' (to Nov 29)' if y == '2026' else ''}"
                                   for y in yrs], rows)

    w("## 5. Every block on every coin, scored years (descriptive, not tests)")
    w()
    rows = []
    for name in Z["blocks"]:
        r = [name]
        for c in COINS:
            b = R["coins"][c]["blocks_score"][name]
            r.append(f"{pct(b['base']['ann_ret'])} ({pct(b['gross']['ann_ret'])}), P_random "
                     f"{pv(b['p_random'])} / {pv(b['p_random_circular'])}")
        rows.append(r)
    rows.append(["Hold"] + [pct(R["coins"][c]["hold_score"]["ann_ret"]) for c in COINS])
    table(["Block", "BTC net (gross), P_random anchored / circular", "ETH", "SOL"], rows)

    w("## 6. Mean return by UTC hour (% a hour): fit years against scored years")
    w()
    for c in COINS:
        x = R["coins"][c]
        w(f"**{c}**: correlation of the 24-hour profiles, fit vs scored: {x['hour_profile_corr_fit_vs_score']:+.2f}; "
          f"hours whose sign flipped: {x['hours_sign_flipped']} of 24.")
        w()
        rows = []
        for a, b in zip(x["hour_profile_fit"], x["hour_profile_score"]):
            rows.append([f"{a['hour']:02d}", f"{a['mean_pct']:+.4f}", num(a["t"]), f"{a['up_share'] * 100:.1f}%",
                         f"{b['mean_pct']:+.4f}", num(b["t"]), f"{b['up_share'] * 100:.1f}%"])
        table(["UTC hour", "Fit mean", "Fit t", "Fit up share", "Scored mean", "Scored t", "Scored up share"], rows)

    w("## 7. Mean return by UTC hour, each calendar year (% a hour)")
    w()
    for c in COINS:
        by = R["coins"][c]["hour_by_year"]
        ys = list(by.keys())
        w(f"**{c}**")
        w()
        rows = [[f"{int(h):02d}"] + [f"{by[y][h]:+.3f}" for y in ys] for h in by[ys[0]].keys()]
        table(["Hour"] + ys, rows)

    w("## 8. Sessions by year: what holding only that session made that year (sum of log returns, gross, %)")
    w()
    w("A = 00-08 UTC, E = 08-16, U = 16-24; NY = US stock hours (Mon-Fri 09:30-16:00 New York); not_NY = the rest of "
      "the day (weekends whole). Holding only one session also pays costs every day (about -58% a year on spot).")
    w()
    for c in COINS:
        sb = R["coins"][c]["sessions_by_year"]
        ys = sorted({r["year"] for r in sb})
        rows = []
        for y in ys:
            d = {r["session"]: r for r in sb if r["year"] == y}
            rows.append([y] + [f"{d[s]['sum_log_pct']:+.0f} (t {num(d[s]['t'], 1)})"
                               for s in ("A", "E", "U", "NY", "not_NY", "day_total")])
        w(f"**{c}**")
        w()
        table(["Year", "A", "E", "U", "NY", "not_NY", "Whole day"], rows)
        rows = []
        for lab, key in (("Fit", "sessions_fit"), ("Scored", "sessions_score")):
            for r in R["coins"][c][key]:
                rows.append([lab, r["session"], r["days"], f"{r['mean_pct']:+.3f}%", num(r["t"]),
                             f"{r['up_share'] * 100:.1f}%", f"{r['ann_log_pct']:+.1f}%"])
        table(["Period", "Session", "Days", "Mean a day", "t", "Up days", "A year (log, gross)"], rows)

    w("## 9. First half-hour against last half-hour, every year, both anchors (perps; net at base costs)")
    w()
    for a, coins in R["momentum_all_years"].items():
        rows = []
        for c, lst in coins.items():
            for r in lst:
                rows.append([c, r["year"], r["trades"], num(r["corr"], 3), f"{r['hit_rate'] * 100:.1f}%",
                             f"{r['gross_pct']:+.4f}%", f"{r['net_pct']:+.4f}%"])
        w(f"**Anchor {a}**")
        w()
        table(["Coin", "Year", "Trades", "Corr", "Hit rate", "Gross a trade", "Net a trade"], rows)

    e = R["extra_V4_long_short_perp"]
    w("## 10. Extra (descriptive, not a test): V4 as a long/short perp")
    w()
    w(f"Long the BTC perp outside US stock hours, short during them, {e['flips_per_year']:.0f} flips a year: price "
      f"and costs {pct(e['ann_log_price_and_costs'])} a year (log), funding {pct(e['ann_log_funding'])} a year (log, "
      f"{e['funding_settlements']} settlements to Oct 2026); $2,000 -> ${e['usd_2000']:,.0f}.")
    w()

    w("## 11. Data checks (prices only, before any return)")
    w()
    rows = []
    for k, v in C.items():
        if "missing_by_year" in v:
            mis = sum(v["missing_by_year"].values())
            rows.append([k, v["first_bar"][:16], v["bars"], mis, v["longest_gap_bars"], v["longest_gap_start"][:16]
                         if v["longest_gap_start"] else "-", v["open_vs_prev_close_over_2pct"]])
    table(["Series", "First bar", "Bars", "Missing bars", "Longest gap (bars)", "Gap start", "Open vs prev close > 2%"],
          rows)
    rows = []
    for c in COINS:
        f = C[f"{c}USDT funding"]
        g = C[f"{c}USDT perp_vs_spot"]
        rows.append([c, f["settlements"], ", ".join(f"{k}: {v}" for k, v in f["clock_times_seen"].items()),
                     f["inside_utc_momentum_window"], f["inside_us_momentum_window"], g["over_2pct"],
                     f"{g['median_gap_pct']:.3f}%"])
    table(["Coin", "Funding settlements", "Clock times seen", "Inside 23:30-24:00 UTC", "Inside 15:30-16:00 NY",
           "Perp vs spot gap > 2% (bars)", "Median perp-spot gap"], rows)
    (OUT / "TABLES.md").write_text("\n".join(out) + "\n")
    print("TABLES.md", len(out), "lines")


if __name__ == "__main__":
    main()
