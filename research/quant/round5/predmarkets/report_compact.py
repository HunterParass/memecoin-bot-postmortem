"""The compact tables at the top of RESULTS.md, from results_fit.json, results_test.json and results_kalshi.json.

    python -I report_compact.py research/quant/round5/predmarkets
"""
import json
import os
import sys

D = sys.argv[1]
fit, test, kal = (json.load(open(os.path.join(D, f))) for f in
                  ("results_fit.json", "results_test.json", "results_kalshi.json"))


def pct(x, nd=1):
    return "-" if x is None else f"{x * 100:+.{nd}f}"


def pv(p):
    return "<0.0001" if p == 0 else f"{p:.3f}"


def yr(x):
    return "below -100%" if x < -1 else f"{x * 100:+.0f}%"


def var(res, name):
    return next(v for v in res["variants"] if v["name"] == name)


chosen = [test["choice"][k] for k in sorted(test["choice"])]
print("### The verdict: the 5 fit-chosen rules on the year they weren't tuned on\n")
print("| Rule (the variant the fit period chose) | Fit 2023-01 to 2025-11: bets, net a bet, P | "
      "**Test 2025-12 to 2026-11: bets, net a bet (90%), P** | Holds? |")
print("|---|---|---|---|")
for name in chosen:
    f, t = var(fit, name), var(test, name)
    holds = test["verdict"][str(t["family"])]["holds"]
    print(f"| {t['family']}. {name} | {f['bets']}, {pct(f['mean'])}%, {pv(f['P'])} | "
          f"**{t['bets']}, {pct(t['mean'])}% ({pct(t['lo'])} to {pct(t['hi'])}), {pv(t['P'])}** | "
          f"{'YES' if holds else 'no'} |")
print(f"\nThe bar: P < 0.05 / 18 = {test['bar']:.4f} on the test period, with a mean above 0.\n")

print("### Risk and money, the same 5 on the test period\n")
print("| Rule | Won | Lost the whole stake (95% upper) | Break-even loss rate | One worst loss erases | "
      "Days locked | Return a year (90%) | Before costs | Random-time null | Rule minus null (90%) |")
print("|---|---|---|---|---|---|---|---|---|---|")
for name in chosen:
    t = var(test, name)
    held = t["family"] != 4
    lost = (f"{t['lost']} of {t['bets']} = {t['lost'] / t['bets'] * 100:.1f}% ({t['lost_upper95'] * 100:.1f}%)"
            if held else "- (sold after 24 h)")
    be = f"{t['breakeven_loss_rate'] * 100:.1f}%" if held else "-"
    w = t.get("wins_erased_by_worst")
    erased = (f"{w:.0f} win" + ("" if round(w) == 1 else "s")) if w else "-"
    print(f"| {t['family']}. {name} | {t['win_rate'] * 100:.0f}% | {lost} | {be} | {erased} |", end="")
    print(f" {t['days_mean']:.1f} | {yr(t['per_year'])} ({yr(t['per_year_lo'])} to {yr(t['per_year_hi'])}) | "
          f"{pct(t['gross_mean'])}% | {pct(t['null_mean'])}% | {pct(t['minus_null'])} "
          f"({pct(t['minus_null_lo'])} to {pct(t['minus_null_hi'])}) |")

print("\n### Calibration 7 days before the scheduled end (how often YES won, against its price)\n")
print("| YES price, cents | Fit: markets | Fit: avg price | Fit: won YES | Test: markets | Test: avg price | "
      "Test: won YES |")
print("|---|---|---|---|---|---|---|")
for a, b in zip(fit["calibration"]["7d"]["table"], test["calibration"]["7d"]["table"]):
    lo, hi = a["bucket"]

    def c(x):
        return f"{x['n']} | {x['price'] * 100:.1f} | {x['share_yes'] * 100:.1f}%" if x["n"] else "0 | - | -"
    print(f"| {lo * 100:.0f}-{hi * 100:.0f} | {c(a)} | {c(b)} |")
print(f"| Brier score (lower is better) | {fit['calibration']['7d']['markets']} | | "
      f"{fit['calibration']['7d']['brier']:.3f} | {test['calibration']['7d']['markets']} | | "
      f"{test['calibration']['7d']['brier']:.3f} |")

print("\n### Kalshi cross-check: the same 5 rules on Kalshi's real bid and ask, with its fee\n")
print("| Rule | Fit: bets, net a bet, P | Test: bets, net a bet (90%), P |")
print("|---|---|---|")
kf, kt = kal["periods"]["fit"], kal["periods"]["test"]
for name in chosen:
    f, t = var(kf, name), var(kt, name)
    fc = f"{f['bets']}, {pct(f['mean'])}%, {pv(f['P'])}" if f["bets"] else "0"
    tc = f"{t['bets']}, {pct(t['mean'])}% ({pct(t['lo'])} to {pct(t['hi'])}), {pv(t['P'])}" if t["bets"] else "0"
    print(f"| {f['family']}. {name} | {fc} | {tc} |")
print(f"\nKalshi markets: {kf['markets']} fit, {kt['markets']} test.")
