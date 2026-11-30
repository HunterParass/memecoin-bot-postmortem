"""results.json -> the markdown tables in RESULTS.md.  Usage: python -I report.py results.json [prep_stats.json]"""
import json
import sys

HS = ["1m", "3m", "6m", "12m"]
NAMES = {"B": "B all purchases", "F1": "F1 big ($50k+)", "F2": "F2 cluster", "F3": "F3 quick (<=14 d)",
         "F4": "F4 past winners", "S": "S sales (short)"}


def pc(x, nd=1, sign=True):
    if x is None:
        return "-"
    return (f"{x * 100:+.{nd}f}" if sign else f"{x * 100:.{nd}f}")


def ci(r, nd=1):
    if not r or r.get("lo") is None:
        return "-"
    return f"{pc(r['lo'], nd)} to {pc(r['hi'], nd)}"


def p(x):
    if x is None:
        return "-"
    return "<0.0001" if x < 0.0001 else f"{x:.4f}"


def variant_table(res, period):
    out = ["| Strategy | Hold | Signals | Trades done | Per trade: mean (90%) | median | beat SPY | "
           "Portfolio: a month over SPY (90%) | P | over the null (90%) | P | a year over SPY | Bar |",
           "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for c in NAMES:
        for h in HS:
            r = res["variants"][c][h][period]
            ev = r.get("events", {})
            po = r.get("port", {})
            vn = r.get("vs_null", {})
            bar = "PASS" if r.get("passes_bar") else "no"
            out.append(f"| {NAMES[c]} | {h} | {r['n_signals']} | {ev.get('n', 0)} | {pc(ev.get('mean'))} "
                       f"({ci(ev)}) | {pc(ev.get('median'))} | {pc(ev.get('share_pos'), 0, False)}% | "
                       f"{pc(po.get('mean'), 2)} ({ci(po, 2)}) | {p(po.get('P'))} | {pc(vn.get('mean'), 2)} "
                       f"({ci(vn, 2)}) | {p(vn.get('P'))} | {pc(po.get('ann_excess'))} | {bar} |")
    return "\n".join(out)


def compact(res):
    out = ["| Strategy | Hold | Fit: a year over SPY | Fit: a month over SPY, P | Fit: over the null, P | Candidate? | "
           "Scored: signals | Scored: a year over SPY | Scored: a month over SPY, P | Scored: over the null, P |",
           "|---|---|---|---|---|---|---|---|---|---|"]
    for c in NAMES:
        for h in HS:
            f = res["variants"][c][h]["fit"]
            s = res["variants"][c][h]["holdout"]
            fp, fv, sp, sv = f.get("port", {}), f.get("vs_null", {}), s.get("port", {}), s.get("vs_null", {})
            out.append(f"| {NAMES[c]} | {h} | {pc(fp.get('ann_excess'))} | {pc(fp.get('mean'), 2)}, {p(fp.get('P'))} | "
                       f"{pc(fv.get('mean'), 2)}, {p(fv.get('P'))} | {'yes' if f.get('passes_bar') else 'no'} | "
                       f"{s['n_signals']} | {pc(sp.get('ann_excess'))} | {pc(sp.get('mean'), 2)}, {p(sp.get('P'))} | "
                       f"{pc(sv.get('mean'), 2)}, {p(sv.get('P'))} |")
    return "\n".join(out)


def practical(res, period="full"):
    out = ["| Strategy | Hold | Months | Follower a year | SPY a year | Difference | Months beat SPY | "
           "Worst stretch vs SPY | 0.5% a side: a year over SPY |",
           "|---|---|---|---|---|---|---|---|---|"]
    for c in NAMES:
        for h in HS:
            r = res["variants"][c][h][period]
            po = r.get("port")
            if not po:
                continue
            w = po["worst"]
            out.append(f"| {NAMES[c]} | {h} | {po['months']} ({po['from']} to {po['to']}) | "
                       f"{pc(po['cagr_follower'])} | {pc(po['cagr_spy'])} | {pc(po['ann_excess'])} | "
                       f"{pc(po['share_months_beat'], 0, False)}% | -{w['depth'] * 100:.0f}% ({w['peak']} to "
                       f"{w['trough']}) | {pc(r.get('stress_ann_excess'))} |")
    return "\n".join(out)


def timing(res):
    out = ["| Strategy | Hold | Trades | Insider-timed: per trade over SPY | Gone before the public date | "
           "Follower: per trade over SPY | Insider-timed portfolio: a month over SPY |",
           "|---|---|---|---|---|---|---|"]
    for c in ["B", "F1", "F2", "F3", "F4"]:
        for h in HS:
            t = res["timing"][c][h]
            out.append(f"| {NAMES[c]} | {h} | {t['n']} | {pc(t['insider_events'].get('mean'), 2)} "
                       f"({ci(t['insider_events'], 2)}) | {pc(t['gap_events'].get('mean'), 2)} "
                       f"({ci(t['gap_events'], 2)}) | {pc(t['follower_events'].get('mean'), 2)} "
                       f"({ci(t['follower_events'], 2)}) | {pc(t['insider_port'].get('mean'), 2)} "
                       f"({ci(t['insider_port'], 2)}) |")
    return "\n".join(out)


def yearly(res, code="B"):
    ys = sorted(res["yearly"][code]["1m"].keys(), key=int)
    out = ["| Year | Signals filed | 1m hold: follower / SPY / null | 3m | 12m | Per trade, 3m hold: mean (median) |",
           "|---|---|---|---|---|---|"]
    for y in ys:
        row = [y, str(res["yearly"][code]["1m"][y]["signals_filed"])]
        for h in ("1m", "3m", "12m"):
            v = res["yearly"][code][h].get(y)
            row.append("-" if not v else f"{pc(v['follower'])} / {pc(v['spy'])} / {pc(v['null'])}")
        v = res["yearly"][code]["3m"].get(y)
        row.append("-" if not v or v["events_mean"] is None else
                   f"{pc(v['events_mean'], 2)} ({pc(v['events_median'], 2)}), n {v['events_n']}")
        out.append("| " + " | ".join(row) + " |")
    return "\n".join(out)


def chamber(res):
    out = ["| Hold | Chamber | Period | Signals | Per trade over SPY | Portfolio: a month over SPY (P) |",
           "|---|---|---|---|---|---|"]
    for h in HS:
        for ch in ("House", "Senate"):
            for per in ("fit", "full"):
                r = res["chamber_B"][h][ch][per]
                ev, po = r.get("events", {}), r.get("port", {})
                out.append(f"| {h} | {ch} | {per} | {r['n_signals']} | {pc(ev.get('mean'), 2)} | "
                           f"{pc(po.get('mean'), 2)} ({p(po.get('P'))}) |")
    return "\n".join(out)


def etf(res):
    out = ["| Fund | From | To | Total return | SPY same days | A year | SPY a year |", "|---|---|---|---|---|---|---|"]
    for s, v in res["etf"].items():
        out.append(f"| {s} | {v['from']} | {v['to']} | {pc(v['total'])} | {pc(v['spy_total'])} | {pc(v['cagr'])} | "
                   f"{pc(v['spy_cagr'])} |")
    out.append("")
    out.append("| Year | " + " | ".join(f"{s} / SPY" for s in res["etf"]) + " |")
    out.append("|---|" + "---|" * len(res["etf"]))
    years = sorted({y for v in res["etf"].values() for y in v["by_year"]}, key=int)
    for y in years:
        cells = []
        for s, v in res["etf"].items():
            b = v["by_year"].get(y)
            cells.append("-" if not b else f"{pc(b['etf'])} / {pc(b['spy'])}")
        out.append(f"| {y} | " + " | ".join(cells) + " |")
    return "\n".join(out)


def main():
    res = json.load(open(sys.argv[1]))
    print("## Compact\n")
    print(compact(res))
    print("\n## Fitting years\n")
    print(variant_table(res, "fit"))
    print("\n## Scored years\n")
    print(variant_table(res, "holdout"))
    print("\n## Full sample\n")
    print(variant_table(res, "full"))
    print("\n## Practical, full sample\n")
    print(practical(res))
    print("\n## Practical, scored years\n")
    print(practical(res, "holdout"))
    print("\n## Timing\n")
    print(timing(res))
    print("\n## Year by year (B)\n")
    print(yearly(res))
    print("\n## Year by year (S)\n")
    print(yearly(res, "S"))
    print("\n## Chamber\n")
    print(chamber(res))
    print("\n## ETFs\n")
    print(etf(res))
    print("\n## Other\n")
    for k in ("data", "delay", "filter_share", "filter_share_F4", "null_widening", "candidates", "holdout_verdict",
              "answer"):
        print(k, json.dumps(res.get(k)))


if __name__ == "__main__":
    main()
