"""Print RESULTS.md's tables from results_<stage>.json.  Usage: python -I report.py results_final.json [--yearly]"""
import json
import sys

FAMILIES = [("night", "Night vs day (S1, S2)"), ("tom", "Turn of the month (S3)"), ("fomc", "Pre-FOMC (S4, S5)"),
            ("macro", "CPI and jobs days (S6-S11)"), ("dow", "Crypto day of week and weekend (C1-C8)"),
            ("fng", "Crypto Fear & Greed (C9, C10)")]


def f(x, nd=2, sign=True):
    if x is None:
        return "-"
    return f"{x:+.{nd}f}" if sign else f"{x:.{nd}f}"


def fp(p):
    if p is None:
        return "-"
    return f"{p:.5f}" if p < 0.001 else f"{p:.3f}"


def main():
    res = json.load(open(sys.argv[1]))
    final = res["meta"]["stage"] == "final"
    pers = ["A", "B", "H", "B+H"] if final else ["A", "B"]
    V = res["variants"]
    bar = res["meta"]["bar"]
    print(f"stage {res['meta']['stage']}; k = {res['meta']['k']}; bar P < {bar:.5f}; data end {res['meta']['data_end']}")
    for fam, title in FAMILIES:
        print(f"\n### {title}\n")
        head = "| Rule | " + " | ".join(f"{p}: trades, net a trade %, P" for p in pers)
        if final:
            head += " | B+H: a year % (hold, hold same risk) | B+H: in market, worst drop % | 2 bps: net a trade % |"
        print(head)
        print("|" + "---|" * (1 + len(pers) + (3 if final else 0)))
        for name, v in V.items():
            if v["family"] != fam:
                continue
            row = [name]
            for p in pers:
                x = v["periods"].get(p)
                row.append("-" if not x else f"{x['n_trades']}, {f(x['mean_net_trade_pct'], 3)}, {fp(x.get('p_main'))}")
            if final:
                x = v["periods"].get("B+H")
                if x:
                    row.append(f"{f(x['cagr_pct'])} ({f(x['bh_cagr_pct'])}, {f(x['bh_same_risk_cagr_pct'])})")
                    row.append(f"{100 * x['time_share']:.0f}%, {x['maxdd_pct']:.0f}")
                    row.append(f(x["stress"]["mean_net_trade_pct"], 3) if "stress" in x else "-")
                else:
                    row += ["-", "-", "-"]
            print("| " + " | ".join(row) + " |")
    if final:
        print("\n### Verdicts\n")
        for name, vd in res["verdict"].items():
            if vd.get("passes_bar") or (vd.get("p_main") is not None and vd["p_main"] < 0.05):
                print(name, vd)
    if "--yearly" in sys.argv:
        print("\n### Yearly net returns, % (ALL period)\n")
        for name, v in V.items():
            y = v["periods"]["ALL"]["yearly_pct"]
            print(name, " ".join(f"{k}:{val:+.1f}" for k, val in y.items()))
    if "--macro" in sys.argv:
        print("\n### Macro days\n")
        for k, m in res["macro"].items():
            print(k, {a: (round(b, 4) if isinstance(b, float) else b) for a, b in m.items()})


if __name__ == "__main__":
    main()
