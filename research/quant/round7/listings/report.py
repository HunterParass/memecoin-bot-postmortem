"""results.json -> the markdown tables of RESULTS.md (stdout) and variants.csv (every tested variant).

Usage: python -I report.py results.json [variants.csv]
"""
import csv
import json
import math
import sys

EX = ("upbit", "binance", "coinbase", "all")
NAMES = {"upbit": "Upbit", "binance": "Binance", "coinbase": "Coinbase", "all": "All"}
PER = {"disc": "discovery 2021 - Nov 2023", "hold": "holdout Dec 2023 - Nov 2026", "every": "all years",
       "pre": "2020"}


def pc(x, d=2, sign=True):
    if x is None or (isinstance(x, float) and not math.isfinite(x)):
        return "-"
    return f"{100 * x:+.{d}f}" if sign else f"{100 * x:.{d}f}"


def pv(p):
    if p is None or not math.isfinite(p):
        return "-"
    return "<0.0001" if p < 0.0001 else f"{p:.4f}"


def ci(s, d=2):
    if not s or not s.get("n"):
        return "-"
    return f"{pc(s['mean'], d)} ({pc(s['lo'], d)} to {pc(s['hi'], d)})"


def main():
    R = json.load(open(sys.argv[1]))
    out_csv = sys.argv[2] if len(sys.argv) > 2 else None
    D, Y = R["desc"], R["years"]
    print("### Events scored\n")
    print("| Exchange | 2020 | discovery | holdout | events a month, discovery | events a month, holdout |")
    print("|---|---|---|---|---|---|")
    for ex in EX:
        n = R["n_by"]
        print(f"| {NAMES[ex]} | {n[ex + '|pre']} | {n[ex + '|disc']} | {n[ex + '|hold']} | "
              f"{n[ex + '|disc'] / 35:.1f} | {n[ex + '|hold'] / 36:.1f} |")
    dr = R["drops"]
    print(f"\nDropped (of {sum(dr.values()) + n['all|pre'] + n['all|disc'] + n['all|hold']}): no venue with the coin "
          f"{dr.get('no_venue', 0)}, a venue but not trading 24 h before T {dr.get('no_usable_venue', 0)}, "
          f"a stale price "
          f"{dr.get('stale_price', 0)}, the\nblinding rule {dr.get('blinded_excluded', 0)}. Events with both a Binance "
          f"spot pair and a perpetual (F5): {R['perp_n'].get('disc')} in discovery, {R['perp_n'].get('hold')} in the "
          f"holdout.\n")

    print("### The path: price vs just before the announcement (gross %, mean (90%), median; null A = random times)\n")
    for per in ("disc", "hold"):
        print(f"\n{PER[per]}\n")
        hdr = "| From T | " + " | ".join(f"{NAMES[ex]} mean (90%) | median | null" for ex in EX[:3]) + " |"
        print(hdr)
        print("|---" * (1 + 3 * 3) + "|")
        for x in ("-3600", "-600", "-60", "1", "5", "15", "30", "60", "120", "300", "900", "3600"):
            cells = []
            for ex in EX[:3]:
                s = D.get(f"{ex}|{per}", {}).get("path", {}).get(x)
                cells.append(f"{ci(s)} | {pc(s['median']) if s and s.get('n') else '-'} | "
                             f"{pc(s.get('null')) if s and s.get('n') else '-'}")
            lab = {"-3600": "-60 min", "-600": "-10 min", "-60": "-1 min", "1": "+1 s", "5": "+5 s", "15": "+15 s",
                   "30": "+30 s", "60": "+60 s", "120": "+2 min", "300": "+5 min", "900": "+15 min",
                   "3600": "+60 min"}[x]
            print(f"| {lab} | " + " | ".join(cells) + " |")
        print("\nn: " + ", ".join(f"{NAMES[ex]} {D.get(ex + '|' + per, {}).get('n', 0)}" for ex in EX[:3]))

    print("\n### How fast: the share of the 5-minute move done by each delay (ratio of means, 90%)\n")
    print("| Exchange | Period | n | 5-min move | by +1 s | by +5 s | by +15 s | by +30 s | by +60 s | "
          "clear jumps n | their 5-min move | half the move in (median s) |")
    print("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for ex in EX:
        for per in ("pre", "disc", "hold"):
            d = D.get(f"{ex}|{per}")
            if not d:
                continue
            sh = d["share5"]
            cells = [f"{pc(sh[x][0], 0, False)}% ({pc(sh[x][1], 0, False)} to {pc(sh[x][2], 0, False)})"
                     if sh[x][0] is not None and math.isfinite(sh[x][0]) else "-" for x in ("1", "5", "15", "30", "60")]
            j = d["jumps"]
            print(f"| {NAMES[ex]} | {PER[per]} | {d['n']} | {pc(d['path']['300']['mean'])} | " + " | ".join(cells) +
                  f" | {j['n']} | {pc(j['r5'])} | {j['half_median'] if j['half_median'] is not None else '-'} |")

    print("\n### Over the years (net % a trade; follower sells 5 minutes after buying)\n")
    print("| Exchange | Year | n | 5-min move mean (median) | +1 s move | +5 s move | share by +5 s | share by +30 s | "
          "instant bot | buy +5 s | buy +30 s | insider (T-60 s) | run-up last hour |")
    print("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for ex in EX:
        for y in range(2020, 2027):
            d = Y.get(f"{ex}|{y}")
            if not d:
                continue
            print(f"| {NAMES[ex]} | {y} | {d['n']} | {pc(d['r5'])} ({pc(d['r5_med'])}) | {pc(d['move']['1'])} | "
                  f"{pc(d['move']['5'])} | {pc(d['share']['5'], 0, False)}% | {pc(d['share']['30'], 0, False)}% | "
                  f"{pc(d['instant'])} | {pc(d['f5'].get('mean'))} | {pc(d['f30'].get('mean'))} | "
                  f"{pc(d['insider'])} | {pc(d['run60'])} |")

    print("\n### Before the announcement (run-up to T - 10 s, gross %, mean (90%); null A in brackets)\n")
    print("| Exchange | Period | from T - 24 h | from T - 60 min | from T - 10 min | from T - 1 min | "
          "insider net (buy T - 60 s, sell T + 5 min) |")
    print("|---|---|---|---|---|---|---|")
    for ex in EX:
        for per in ("disc", "hold"):
            d = D.get(f"{ex}|{per}")
            if not d:
                continue
            cells = []
            for x in ("-86400", "-3600", "-600", "-60"):
                s = d["path"][x]
                # path(x) = p(T+x)/p0 - 1; the run-up is p0/p(T+x) - 1
                m = s.get("mean")
                ru = (1 / (1 + m) - 1) if m is not None and math.isfinite(m) else None
                nl = s.get("null")
                nr = (1 / (1 + nl) - 1) if nl is not None and math.isfinite(nl) else None
                cells.append(f"{pc(ru)} [{pc(nr)}]")
            print(f"| {NAMES[ex]} | {PER[per]} | " + " | ".join(cells) + f" | {ci(d['insider'])} |")

    print("\n### The follower by period (net % a trade after costs)\n")
    V = R["variants"]
    print("| Set | Buy -> sale | Disc. n | Disc. mean (90%) | median | lost | Hold. n | Hold. mean (90%) | median | "
          "w/o top 1% | lost | P(mean<=0) | lift over null | stress | 10x-depth n | its mean | passes |")
    print("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for v in V:
        if v["filter"] != "-":
            continue
        ds, hd = v["disc"], v.get("hold", {})
        print(f"| {v['set']} | {v['cell']} | {ds.get('n', 0)} | {ci(ds)} | {pc(ds.get('median'))} | "
              f"{pc(ds.get('lost'), 0, False)}% | {hd.get('n', 0)} | {ci(hd)} | {pc(hd.get('median'))} | "
              f"{pc(hd.get('wo_top1'))} | {pc(hd.get('lost'), 0, False)}% | {pv(hd.get('p'))} | {pc(hd.get('lift'))} | "
              f"{pc(hd.get('stress'))} | {hd.get('deep', {}).get('n', 0)} | {pc(hd.get('deep', {}).get('mean'))} | "
              f"{'yes' if v['passes'] else 'no'} |")

    print("\n### Filters (buy +5 s, sell 5 or 60 min later; buy +30 s, sell 5 min later; net %; all 18 timings "
          "in variants.csv)\n")
    print("| Set | Filter | Cell | Disc. n | Disc. mean | Hold. n | Hold. mean (90%) | P(mean<=0) | lift | passes |")
    print("|---|---|---|---|---|---|---|---|---|---|")
    for v in V:
        if v["filter"] == "-" or v["cell"] not in ("5s->5m", "30s->5m", "5s->60m"):
            continue
        ds, hd = v["disc"], v.get("hold", {})
        print(f"| {v['set']} | {v['filter']} | {v['cell']} | {ds.get('n', 0)} | {pc(ds.get('mean'))} | "
              f"{hd.get('n', 0)} | {ci(hd)} | {pv(hd.get('p'))} | {pc(hd.get('lift'))} | "
              f"{'yes' if v['passes'] else 'no'} |")
    npass = sum(v["passes"] for v in V)
    pos = sum(1 for v in V if v.get("hold", {}).get("n") and v["hold"]["mean"] > 0)
    best = sorted([v for v in V if v.get("hold", {}).get("n", 0) >= 20], key=lambda v: v["hold"]["p"])[:8]
    print(f"\nVariants: {len(V)}; holdout mean > 0: {pos}; passing the bar: {npass}.\n")
    print("Lowest holdout P (n >= 20):\n")
    print("| Set | Filter | Cell | Hold. n | mean (90%) | median | w/o top 1% | P | lift | disc. mean |")
    print("|---|---|---|---|---|---|---|---|---|---|")
    for v in best:
        hd = v["hold"]
        print(f"| {v['set']} | {v['filter']} | {v['cell']} | {hd['n']} | {ci(hd)} | {pc(hd['median'])} | "
              f"{pc(hd['wo_top1'])} | {pv(hd['p'])} | {pc(hd['lift'])} | {pc(v['disc'].get('mean'))} |")
    if out_csv:
        with open(out_csv, "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["set", "filter", "venue", "cell", "disc_n", "disc_mean", "disc_p", "hold_n", "hold_mean",
                        "hold_lo90", "hold_hi90", "hold_median", "hold_wo_top1", "hold_lost", "hold_p", "hold_lift",
                        "hold_stress", "passes"])
            for v in V:
                ds, hd = v["disc"], v.get("hold", {})
                w.writerow([v["set"], v["filter"], v["venue"], v["cell"], ds.get("n", 0), ds.get("mean"), ds.get("p"),
                            hd.get("n", 0), hd.get("mean"), hd.get("lo"), hd.get("hi"), hd.get("median"),
                            hd.get("wo_top1"), hd.get("lost"), hd.get("p"), hd.get("lift"), hd.get("stress"),
                            int(v["passes"])])


if __name__ == "__main__":
    main()
