"""Tables for RESULTS.md from score_calls.py's results file (numbers are never copied by hand).

  python research/quant/round3/calls/report_calls.py research/quant/round3/calls/results.json
"""

from __future__ import annotations

import json
import sys
from pathlib import Path


def f(x, d=1, sign=True):
    if x is None:
        return "-"
    return f"{x:+.{d}f}" if sign else f"{x:.{d}f}"


def line(s: dict) -> str:
    if not s or not s.get("n"):
        return "| 0 | - | - | - | - | - |"
    wo = s["mean_wo_top1pct"] if s["n"] >= 100 else s.get("mean_wo_best")
    return (f"| {s['n']} | {f(s['mean'])} ({f(s['lo90'])} to {f(s['hi90'])}) | {f(s['median'])} | "
            f"{f(wo)}{'' if s['n'] >= 100 else '*'} | {s['lost50']} ({100 * s['lost50_share']:.0f}%) | "
            f"{s['p_mean_le_0']:.3f} |")


def main(argv: list[str]) -> int:
    r = json.loads(Path(argv[0]).read_text())
    ch = r["channels"]
    names = [k for k in ch if k != "POOLED"] + ["POOLED"]
    pv = r.get("preview", {})
    print("### Channels\n")
    print("| Channel | Subscribers | Visible posts (paged span) | Post ids missing | Posts a day | Posts with an "
          "address | Calls Aug 10 - Oct 16 | On pump.fun coins with trades |")
    print("|---|---|---|---|---|---|---|---|")
    for k in sorted(pv):
        v = pv[k]
        c = ch.get(k, {})
        print(f"| {k} | {v['info'].get('subscribers', '-')} | {v['posts_visible']} ({(v['first'] or '')[:10]} to "
              f"{(v['last'] or '')[:10]}) | {100 * v['deleted_share_of_ids']:.0f}% | {v['posts_per_day']} | "
              f"{v['posts_with_mint']} | {c.get('calls', 0)} | {c.get('with_trades', 0)} |")
    print("\n### Compact: buy at the post + 5 s, mean net % a call (median), by sale\n")
    print("| Channel | Calls priced | 1 min | 5 min (90%) | 30 min | 60 min | 24 h | half at 2x |")
    print("|---|---|---|---|---|---|---|---|")
    for k in names:
        v = ch[k]["variants"]

        def mm(key):
            s = v.get(key) or {}
            return f"{f(s['mean'])} ({f(s['median'])})" if s.get("n") else "-"
        s5 = v.get("r_5_5m") or {}
        mid = (f"{f(s5['mean'])} ({f(s5['lo90'])} to {f(s5['hi90'])}), median {f(s5['median'])}"
               if s5.get("n") else "-")
        print(f"| {k} | {s5.get('n', 0)} | {mm('r_5_1m')} | {mid} | {mm('r_5_30m')} | {mm('r_5_60m')} | "
              f"{mm('r_5_24h')} (n {(v.get('r_5_24h') or {}).get('n', 0)}) | {mm('r_5_half2x')} |")
    print("\n### The follower: buy at the post + 5 s, net % a call after costs\n")
    for hold in ("1m", "5m", "30m", "60m", "24h", "half2x"):
        print(f"\n**Sell at {hold}**\n")
        print("| Channel | Calls priced | Mean (90%) | Median | Mean w/o top 1% (*: w/o best call) | Lost 50%+ "
              "| P(mean<=0) |")
        print("|---|---|---|---|---|---|---|")
        for k in names:
            print(f"| {k} " + line(ch[k]["variants"].get(f"r_5_{hold}")))
    print("\n### Delay, on the same calls (pooled)\n")
    print("| Sale | Delay | Calls | Mean (90%) | Median | Mean w/o top 1% | Lost 50%+ | P(mean<=0) |")
    print("|---|---|---|---|---|---|---|---|")
    for k in ("1m", "5m", "30m", "half2x"):
        for v, s in ch["POOLED"].get(f"same_calls_{k}", {}).items():
            print(f"| {k} | {v.split('_')[1]} s " + line(s))
    print("\n### Before the post (pooled; gross % rise to the post) and an insider's trade (net %)\n")
    print("| Measure | Calls | Mean (90%) | Median | Mean w/o top 1% |")
    print("|---|---|---|---|---|")
    for lab, s in ([(f"price rise in the {k} before the post (gross)", s) for k, s in
                    ch["POOLED"]["pre_rise"].items()]
                   + [(f"insider: buy {k.split('_')[1]} before, sell {k.split('_')[2]} after (net)", s)
                      for k, s in ch["POOLED"]["insider"].items()]
                   + [("follower: buy 5 s after, sell 5 min after (net)", ch["POOLED"]["variants"]["r_5_5m"])]):
        print(f"| {lab} | {s['n']} | {f(s['mean'])} ({f(s['lo90'])} to {f(s['hi90'])}) | {f(s['median'])} | "
              f"{f(s['mean_wo_top1pct'])} |")
    w = ch["POOLED"].get("wallet_groups")
    if w:
        print(f"\nWallets, on {w['calls']} calls: those that first bought in the 15 min before the post "
              f"({w['pre_wallets']:,} wallet-calls, {w['pre_spent_sol']:,.0f} SOL in) ended {f(w['pre_result_pct'])}% "
              f"by the post + 60 min (median call {f(w['pre_median_call_pct'])}%); those that first bought in the 5 "
              f"min "
              f"after ({w['post_wallets']:,}, {w['post_spent_sol']:,.0f} SOL) ended {f(w['post_result_pct'])}% (median "
              f"call {f(w['post_median_call_pct'])}%). The earlier group did better on {w['calls_pre_beat_post']} of "
              f"{w['calls']} calls; both had sold a median {100 * w['pre_sold_share_median']:.0f}% / "
              f"{100 * w['post_sold_share_median']:.0f}% of their tokens by then.")
    print("\n### Per channel: rise in the 5 min before, and the 5-min insider\n")
    print("| Channel | Calls | Rise 5 min before: mean (90%) | median | Insider 5m->5m: mean (90%) | median |")
    print("|---|---|---|---|---|---|")
    for k in names:
        a, b = ch[k]["pre_rise"]["5m"], ch[k]["insider"]["ins_5m_5m"]
        if a.get("n"):
            print(f"| {k} | {a['n']} | {f(a['mean'])} ({f(a['lo90'])} to {f(a['hi90'])}) | {f(a['median'])} | "
                  f"{f(b.get('mean'))} ({f(b.get('lo90'))} to {f(b.get('hi90'))}) | {f(b.get('median'))} |")
    print("\n### Wallets (pooled)\n")
    print(json.dumps(ch["POOLED"].get("wallet_groups"), indent=1))
    print("\n### Mid prices (sensitivity, pooled, 5 s)\n")
    for v, s in ch["POOLED"]["mid_prices_r_5"].items():
        print(f"| {v} " + line(s))
    print("\n### BOOST look bought\n")
    print("| Channel | Calls on coins the look bought | Called before the look | Follower 5 s -> 5 min on them | "
          "the rest |")
    print("|---|---|---|---|---|")
    for k in names:
        b = ch[k]["boost_look_bought"]
        x, y = b["r_5_5m"], b["rest_r_5_5m"]
        print(f"| {k} | {b['calls']} | {b['call_before_look']} | "
              f"{f(x.get('mean'))} ({f(x.get('lo90'))} to {f(x.get('hi90'))}), n {x.get('n', 0)} | "
              f"{f(y.get('mean'))} ({f(y.get('lo90'))} to {f(y.get('hi90'))}), n {y.get('n', 0)} |")
    print(json.dumps(ch["POOLED"]["boost_look_bought"]["r_5_half2x"], indent=1))
    print("\n### Stage and coverage (pooled)\n")
    for k in ("calls", "pump_suffix", "matched_as", "with_trades", "graduated_by_post", "pack_alone", "stage_at_buy",
              "hours_since_grad_median", "mc_sol_post_median"):
        print(f"- {k}: {ch['POOLED'].get(k)}")
    for k in names[:-1]:
        c = ch[k]
        print(f"- {k}: calls {c['calls']}, with trades {c['with_trades']}, hours since graduation (median) "
              f"{c['hours_since_grad_median']}, market cap at the post (median, SOL) {c['mc_sol_post_median']}, "
              f"pack alone {c['pack_alone']}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
