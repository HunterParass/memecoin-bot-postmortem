"""Tables from events_base.csv, events_entry.csv, results_*.json and paths.json -> TABLES.md.

Usage: python -I report.py
"""
import csv
import json
import sys
from collections import Counter

sys.path.insert(0, __import__("os").path.dirname(__file__))
from common import HERE  # noqa: E402


def pct(x, d=1):
    return "-" if x is None else f"{100 * x:+.{d}f}%"


def p4(x):
    return "-" if x is None else f"{x:.4f}"


HEAD = ("| Option | Trades | A month | Mean | Median | Win | Mean - T-bills | P vs T-bills | Null mean | Mean - null | "
        "P vs null | Uncentred | Wiped out | Funding (mean) | Paid funding | Without best 5% | "
        "$2,000 all-in, one at a time | $2,000 at 10% a short (worst fall) | Pass |")


def row(name, v):
    if not v or not v.get("trades"):
        return f"| {name} | 0 |" + " - |" * 17
    sp = v.get("share_paying_funding")
    sz = v.get("sized_10pct") or {}
    pas = "yes" if v.get("passes") else ("too few" if v.get("too_few_to_judge") else "no")
    return (f"| {name} | {v['trades']} | {v['trades_a_month']:.1f} | {pct(v['mean'])} | {pct(v['median'])} | "
            f"{100 * v['win_rate']:.0f}% | {pct(v['mean_minus_tbill'])} | {p4(v['P_net_vs_tbill'])} | "
            f"{pct(v.get('null_mean'))} | {pct(v.get('mean_minus_null'))} | {p4(v.get('P_vs_null'))} | "
            f"{p4(v.get('uncentred_share_null_paths_at_least_as_good'))} | {v['liquidations']} | "
            f"{pct(v.get('mean_funding'), 2)} | {'-' if sp is None else f'{100 * sp:.0f}%'} | "
            f"{pct(v.get('mean_without_best_5pct'))} | ${v['dollars_one_at_a_time']:,.0f} "
            f"({v['trades_taken_one_at_a_time']}) | ${sz.get('end', 0):,.0f} "
            f"({pct(sz.get('worst_drop'), 0)}) | {pas} |")


def lite_row(name, v):
    if not v or not v.get("trades"):
        return f"| {name} | 0 | - | - | - | - | - |"
    return (f"| {name} | {v['trades']} | {pct(v['mean'])} | {pct(v['median'])} | {100 * v['win_rate']:.0f}% | "
            f"{p4(v['P_net_vs_tbill'])} | {v['liquidations']} |")


def counts():
    base = list(csv.DictReader(open(HERE / "events_base.csv", encoding="utf-8")))
    ent = list(csv.DictReader(open(HERE / "events_entry.csv", encoding="utf-8")))
    L = ["## Events: what each rule removed", "",
         "| Exchange | Period | Round 7 events | Blinded: on/after Oct 17, 2026 | Blinded: pump.fun | "
         "Ticker is another coin | No Binance perp symbol | Perp not trading at entry / opened after A | "
         "Price check failed | Shared with shortnew (out of tests) | Same coin within 30 days | Tested |",
         "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for ex in ("upbit", "coinbase"):
        for per in ("context", "score", "blind", "out"):
            b = [r for r in base if r["exchange"] == ex and r["period"] == per]
            if not b:
                continue
            c = Counter(r["status"] for r in b)
            e = [r for r in ent if r["exchange"] == ex and r["period"] == per]
            ok = [r for r in e if r["entry_status"].startswith("ok")]
            nottrading = sum(1 for r in e if r["entry_status"] in (
                "no perp candles near the event", "no perp close on E", "perp opened after the announcement day"))
            pc = sum(1 for r in e if r["entry_status"].startswith("price check"))
            shared = sum(1 for r in ok if r["shortnew_listing_day"])
            col = "in_upbit" if ex == "upbit" else "in_coinbase"
            tested = sum(1 for r in ok if r[col] == "1")
            dup = len(ok) - shared - tested
            L.append(f"| {ex} | {per} | {len(b)} | {c.get('blinded: on/after 2026-10-17', 0)} | "
                     f"{c.get('blinded: pump.fun token', 0)} | {c.get('ticker is a different coin on Binance', 0)} | "
                     f"{c.get('no Binance USD-M perp symbol', 0)} | {nottrading} | {pc} | {shared} | {dup} | "
                     f"{tested} |")
    L.append("")
    for per in ("context", "score"):
        ok = [r for r in ent if r["period"] == per and r["entry_status"].startswith("ok")]
        u = [r for r in ok if r["in_union"] == "1"]
        a = [r for r in ok if r["in_all"] == "1"]
        young = sum(1 for r in u if int(r["perp_age_at_entry"]) < 30)
        pops = [r for r in u if r["pop"] != ""]
        L.append(f"- **{per}**: Upbit + Coinbase tested set {len(u)} events ({young} with a perp under 30 days old at "
                 f"entry, i.e. a new token); all events including shortnew's coins {len(a)}. Pop flag known for "
                 f"{len(pops)}: {sum(1 for r in pops if r['pop'] == '1')} rose 20%+ from the close before the "
                 f"announcement to the entry. Price check: {sum(1 for r in ok if r['entry_status'] == 'ok')} checked "
                 f"against Binance spot, {sum(1 for r in ok if r['entry_status'] != 'ok')} with no spot to check.")
    return L


def period_tables(res, title):
    L = [f"## {title}", "", "### The five frozen tests", "", HEAD, "|" + "---|" * 19]
    for k, v in res["tests"].items():
        L.append(row(k, v))
    L += ["", "### Context options (never part of the verdict)", "", HEAD, "|" + "---|" * 19]
    for k, v in res["context"].items():
        if isinstance(v, dict) and "trades" in v and "passes" in v:
            L.append(row(k, v))
    L += ["", "| Option (no null) | Trades | Mean | Median | Win | P vs T-bills | Wiped out |",
          "|---|---|---|---|---|---|---|"]
    for k, v in res["context"].items():
        if isinstance(v, dict) and "trades" in v and "passes" not in v:
            L.append(lite_row(k, v))
    for k, v in res["context"].items():
        if k.endswith("_by_year"):
            L += ["", f"**{k}**", "", "| Year | Trades | Mean | Median | Win | P vs T-bills | Wiped out |",
                  "|---|---|---|---|---|---|---|"]
            for y, s in v.items():
                L.append(lite_row(y, s))
        if k.endswith("_sizing"):
            L += ["", f"**{k}** ($2,000; each short's margin a share of the account; shorts may overlap)", "",
                  "| Share a short | Ends at | Worst fall | Shorts taken | Skipped (no free cash) |",
                  "|---|---|---|---|---|"]
            for s in v:
                L.append(f"| {100 * s['share_per_short']:.0f}% | ${s['end']:,.0f} | {pct(s['worst_drop'], 0)} | "
                         f"{s['taken']} | {s['skipped']} |")
    L += ["", "### Every wipe-out (liquidation, -100% of the margin)", ""]
    for k, v in res["liquidations"].items():
        L.append(f"**{k}**: {len(v)}" + ("" if not v else ""))
        if v:
            L += ["", "| Coin | Exchange | Announced | Short at the close of | Wiped out on | Peak / entry | Funding | "
                  "Perp age at entry (days) |", "|---|---|---|---|---|---|---|---|"]
            for t in v:
                L.append(f"| {t['coin']} | {t['exchange']} | {t['A']} | {t['entry_day']} | {t['exit_day']} | "
                         f"{t['max_x']:.2f}x | {pct(t['funding'])} | {t['age']} |")
        L.append("")
    for k in ("3_both_7d", "5_both_30d"):
        L += [f"### Worst squeezes, {k}", "", "| Coin | Exchange | Announced | Entry | Peak / entry | Ended | Return | "
              "Funding |", "|---|---|---|---|---|---|---|---|"]
        for t in res["worst_squeezes"][k]:
            L.append(f"| {t['coin']} | {t['exchange']} | {t['A']} | {t['entry_day']} | {t['max_x']:.2f}x | "
                     f"{t['reason']} | {pct(t['ret'])} | {pct(t['funding'])} |")
        L.append("")
    return L


def paths(pj):
    L = ["## The average path after the announcement (perp closes)", "",
         "From the last daily close before the announcement (day A - 1). Day 1 is the entry (the close of the day "
         "after the announcement). Then from the entry. Paths stop at Oct 31, 2026.", ""]
    for k, v in pj.items():
        if k == "benchmarks":
            continue
        L += [f"**{k}** ({v['events']} events)", "",
              "| Days after the announcement day | n | Mean | Median | Below the start |", "|---|---|---|---|---|"]
        for d, x in v["from_close_before_announcement"].items():
            L.append(f"| {d} | {x['n']} | {pct(x['mean'])} | {pct(x['median'])} | {100 * x['share_below']:.0f}% |")
        L += ["", "| Days after the entry | n | Mean | Median | Below the entry |", "|---|---|---|---|---|"]
        for d, x in v["from_entry"].items():
            L.append(f"| {d} | {x['n']} | {pct(x['mean'])} | {pct(x['median'])} | {100 * x['share_below']:.0f}% |")
        L.append("")
    L += ["## Benchmarks over the same spans ($2,000)", "", "| Span | BTC | SOL | SOL + ~5% a year staking | T-bills |",
          "|---|---|---|---|---|"]
    for per, b in pj["benchmarks"].items():
        L.append(f"| {per}: {b['from']} to {b['to']} | ${b['BTCUSDT']['dollars_2000']:,.0f} | "
                 f"${b['SOLUSDT']['dollars_2000']:,.0f} | ${b['SOL_staked_5pct_dollars_2000']:,.0f} | "
                 f"${b['tbills_dollars_2000']:,.0f} |")
    return L


def main():
    L = ["# Shorting after Upbit and Coinbase listings: every table", "",
         "Generated by `report.py`. Returns are on the margin (1x unless the option says 2x), after fees, slippage "
         "and funding; a wipe-out is -100%. P values: block bootstrap over announcement months (one-sided). "
         "Uncentred: the share of 10,000 random null paths (one random established coin per trade) whose mean is at "
         "least the rule's. Pass needs P < 0.01 vs T-bills and vs the null, uncentred < 0.01, 30+ trades.", ""]
    L += counts() + [""]
    sc = json.loads((HERE / "results_scored.json").read_text())
    L += period_tables(sc, "Scored events (announced Dec 2023 - Oct 16, 2026)")
    cx = HERE / "results_context.json"
    if cx.exists():
        L += period_tables(json.loads(cx.read_text()), "Context: events announced Jul 2020 - Nov 2023 (not scored)")
    pj = HERE / "paths.json"
    if pj.exists():
        L += paths(json.loads(pj.read_text()))
    (HERE / "TABLES.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("wrote TABLES.md", len(L), "lines")


if __name__ == "__main__":
    main()
