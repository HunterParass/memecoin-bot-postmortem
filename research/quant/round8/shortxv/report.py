"""TABLES.md from the result files (no download). Usage: python -I report.py"""
import csv
import json
import sys
from collections import Counter, defaultdict

sys.path.insert(0, __import__("os").path.dirname(__file__))
from common import HERE, clean  # noqa: E402


def pct(x, nd=1):
    return "" if x is None else f"{100 * x:+.{nd}f}%"


def p(x):
    return "" if x is None else f"{x:.4f}"


def usd(x):
    return "" if x is None else f"${x:,.0f}"


def counts():
    uni = list(csv.DictReader(open(HERE / "universe.csv", encoding="utf-8")))
    ev = list(csv.DictReader(open(HERE / "events.csv", encoding="utf-8")))
    dr = list(csv.DictReader(open(HERE / "events_dropped.csv", encoding="utf-8")))
    out = ["## Listings: what each rule removed", "",
           "| Step | OKX | Hyperliquid |", "|---|---|---|"]
    for st in sorted({r["status"] for r in uni}):
        c = Counter(r["venue"] for r in uni if r["status"] == st)
        out.append(f"| universe: {st} | {c['okx']} | {c['hl']} |")
    dd = defaultdict(Counter)
    for r in dr:
        reason = r["reason"].split(":")[0] if r["reason"].startswith("blinding") else r["reason"]
        dd[reason][r["venue"]] += 1
    for reason, c in sorted(dd.items()):
        out.append(f"| dropped: {reason} | {c['okx']} | {c['hl']} |")
    tok = Counter((r["venue"], r["period"], r["set"], r["status"]) for r in ev)
    for (v, per, s, st), n in sorted(tok.items()):
        out.append(f"| token at its earliest venue: {per}, {s}, {st} | {n if v == 'okx' else ''} | "
                   f"{n if v == 'hl' else ''} |")
    out.append("")
    return out


def test_table(res, title):
    out = [f"## {title}", "",
           "| Test | Shorts | Mean | Median | Won | Wiped out | Random same-venue coins | Mean - T-bills "
           "| P vs T-bills | P vs random | Random paths as good | 10% account | P (account vs T-bills) "
           "| Null accounts as good | Pass? |", "|" + "---|" * 15]
    for k, v in res["tests"].items():
        if not v.get("trades"):
            out.append(f"| {k} | 0 | | | | | | | | | | | | | too few |")
            continue
        pf = v.get("portfolio", {})
        verdict = "yes" if v.get("passes") else ("too few" if v["trades"] < 30 else "no")
        out.append(f"| {k} | {v['trades']} | {pct(v['mean'])} | {pct(v['median'])} | {100 * v['win_rate']:.0f}% | "
                   f"{v['liquidations']} | {pct(v['null_mean'])} | {pct(v['mean_minus_tbill'])} | "
                   f"{p(v['P_net_vs_tbill'])} | {p(v['P_vs_null'])} | "
                   f"{p(v['uncentred_share_null_paths_at_least_as_good'])} | {usd(pf.get('end_2000'))} "
                   f"({pct(pf.get('worst_drop'), 0)}) | {p(pf.get('P_vs_tbill'))} | "
                   f"{p(pf.get('uncentred_share_null_accounts_at_least_as_good'))} | {verdict} |")
    out.append("")
    return out


def context_table(res, title):
    out = [f"## {title}", "", "| Option | Shorts | Mean | Median | Won | Wiped out | Random coins | P vs T-bills | "
           "P vs random | Mean funding | 10% account | All-in |", "|" + "---|" * 12]
    for k, v in res["context"].items():
        if not v.get("trades"):
            out.append(f"| {k} | 0 | | | | | | | | | | |")
            continue
        out.append(f"| {k} | {v['trades']} | {pct(v['mean'])} | {pct(v['median'])} | {100 * v['win_rate']:.0f}% | "
                   f"{v['liquidations']} | {pct(v['null_mean'])} | {p(v['P_net_vs_tbill'])} | {p(v['P_vs_null'])} | "
                   f"{pct(v['mean_funding'])} | {usd(v.get('sized_10pct_2000'))} | "
                   f"{usd(v['all_in_one_at_a_time_2000'])} |")
    out.append("")
    return out


def lists(res):
    out = ["## Every wipe-out", ""]
    for k, ws in res["wipeouts"].items():
        out.append(f"- **{k}** ({len(ws)}): " + "; ".join(
            f"{clean(w['inst'])} ({w['venue']}), short at the close of {w['entry_day']}, peak {w['max_x']:.2f}x"
            for w in ws))
    out += ["", "## Worst squeezes (test 1)", "", "| Coin | Venue | Entry close | Peak / entry | Result | Funding |",
            "|---|---|---|---|---|---|"]
    for t in res["worst_squeezes_test1"]:
        out.append(f"| {clean(t['inst'])} | {t['venue']} | {t['entry_day']} | {t['max_x']:.2f}x | {pct(t['ret'])} "
                   f"({t['reason']}) | {pct(t['funding'], 2)} |")
    out += ["", "## Most funding paid (test 1)", "", "| Coin | Venue | Entry close | Funding |", "|---|---|---|---|"]
    for t in res["funding_test1"]:
        out.append(f"| {clean(t['inst'])} | {t['venue']} | {t['entry_day']} | {pct(t['funding'], 2)} |")
    if res.get("sizing_test1"):
        out += ["", "## Test 1, $2,000 sized per short (context)", "", "| Share a short | End | Worst fall |",
                "|---|---|---|"]
        for f, v in res["sizing_test1"].items():
            out.append(f"| {float(f):.0%} | {usd(v['end'])} | {pct(v['worst_drop'], 0)} |")
    out.append("")
    return out


def paths():
    pj = json.loads((HERE / "paths.json").read_text())
    out = ["## Average price path from the day-2 close (perp closes on the event venue)", "",
           "| Set | Events | +1 day mean / median | +3 | +7 | +14 | +30 | below at +7 | below at +30 |",
           "|---|---|---|---|---|---|---|---|---|"]
    for k, v in pj.items():
        if k == "benchmarks" or not v.get("by_day"):
            continue
        b = v["by_day"]
        cells = " | ".join(f"{pct(b[d]['mean'])} / {pct(b[d]['median'])}" for d in ("1", "3", "7", "14", "30"))
        out.append(f"| {k} | {v['events']} | {cells} | {100 * b['7']['share_below']:.0f}% | "
                   f"{100 * b['30']['share_below']:.0f}% |")
    bm = pj["benchmarks"]
    out += ["", "## Benchmarks, $2,000 from Jan 1, 2023 to Nov 30, 2026", "",
            f"- BTC: {usd(bm['BTCUSDT']['dollars_2000'])}; SOL: {usd(bm['SOLUSDT']['dollars_2000'])}; SOL staked at "
            f"~5% a year: {usd(bm['SOL_staked_5pct_dollars_2000'])}; T-bills: {usd(bm['tbills_dollars_2000'])}", ""]
    return out


def draws():
    d = json.loads((HERE / "null_draws.json").read_text())
    sizes = defaultdict(list)
    for k, v in d.items():
        sizes[k.split()[0]].append(v["pool_size"])
    return ["## Null pools", ""] + [f"- {v}: {len(s)} months, pool of {min(s)}-{max(s)} established perps "
                                    f"(median {sorted(s)[len(s) // 2]})" for v, s in sizes.items()] + [""]


def main():
    out = ["# Tables (generated by report.py)", ""]
    out += counts()
    sc = json.loads((HERE / "results_scored.json").read_text())
    out += test_table(sc, "The frozen tests (scored: listings Jan 2023 - Oct 16, 2026)")
    out += context_table(sc, "Context options, scored years (never part of a verdict)")
    out += lists(sc)
    cpath = HERE / "results_context.json"
    if cpath.exists():
        cx = json.loads(cpath.read_text())
        out += test_table(cx, "Same tests on the 2022 OKX listings (context)")
        out += context_table(cx, "Context options, 2022 (context)")
    out += paths()
    out += draws()
    (HERE / "TABLES.md").write_text("\n".join(out) + "\n", encoding="utf-8")
    print("TABLES.md written")


if __name__ == "__main__":
    main()
