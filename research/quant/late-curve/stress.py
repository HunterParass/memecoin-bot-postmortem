"""Stress strat-pool's finalist 1 (99% entry, 20% curve stop, 1.7x take-profit, the agent sale) on discovery.
Prints a markdown table (out/stress.md). `variant` may be given to stress another rule: python stress.py NAME."""
import json
import math
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import data  # noqa: E402
import lc  # noqa: E402
import qlab  # noqa: E402

OUT = HERE / "out"
OUT.mkdir(exist_ok=True)


def line(name, rows):
    if not rows:
        return f"| {name} | 0 | | | | | | |"
    e = qlab.evaluate(rows)
    a, b = data.halves(rows)
    return (f"| {name} | {e['n']} | {e['mean']:+.2f} | {e['mean_wo_top1pct']:+.2f} | {e['median']:+.2f} | "
            f"{lc.mean(a):+.2f} | {lc.mean(b):+.2f} | {e['lo90']:+.2f} to {e['hi90']:+.2f} | {e['p_mean_le_0']:.3f} |")


HEAD = ("| stress | trades | mean % | w/o top 1% | median | Aug 10-30 | Aug 31-Sep 13 | 90% interval | P(mean<=0) |\n"
        "|---|---|---|---|---|---|---|---|---|")


def stress(coins, base: dict, label: str) -> str:
    P = lambda **kw: {**base, **kw}  # noqa: E731
    out = [f"### {label}", "", HEAD]
    b = lc.run(coins, base)
    out.append(line("as scored (2 s, last swap, 0.07 SOL)", b))
    if base["poll"] is not None:
        per, ph0, lag = base["poll"]
        for ph in range(1, int(per)):
            out.append(line(f"the looks {ph} s later (grid phase {ph})", lc.run(coins, P(poll=(per, float(ph), lag)))))
        out.append(line("all 5 phases pooled", [r for ph in range(int(per)) for r in lc.run(coins, P(poll=(per, float(ph), lag)))]))
        for q in (2.0, 3.0, 10.0):
            out.append(line(f"a look every {q:g} s", lc.run(coins, P(poll=(q, 0.0, lag)))))
        for lg in (0.0, 2.0, 3.0):
            out.append(line(f"the look sees trades up to {lg:g} s ago", lc.run(coins, P(poll=(per, ph0, lg)))))
        out.append(line("no clock: decide at the trade's own second (strat-pool's)", lc.run(coins, P(poll=None))))
    for L in (1, 3, 5, 8):
        out.append(line(f"latency {L} s (buy and sales)", lc.run(coins, P(lat=float(L)))))
    for L in (3, 5):
        out.append(line(f"latency {L} s on the buy only", lc.run(coins, P(lat=float(L), lat_sell=2.0))))
        out.append(line(f"latency {L} s on the sales only", lc.run(coins, P(lat=2.0, lat_sell=float(L)))))
    out.append(line("buy at the highest curve price in its 2 s", lc.run(coins, P(buy_fill="worst"))))
    out.append(line("sales: the swap after the trigger", lc.run(coins, P(fill="next"))))
    out.append(line("sales: the first swap after trigger + 2 s", lc.run(coins, P(fill="next_lat"))))
    out.append(line("sales: the average price of the next 2 s", lc.run(coins, P(fill="mean"))))
    out.append(line("sales: the lowest small sale (<1 SOL) in the next 2 s", lc.run(coins, P(fill="sellmin"))))
    out.append(line("sales: the worst price in the next 2 s", lc.run(coins, P(fill="worst"))))
    out.append(line("3 s + sales at the average of the next 3 s", lc.run(coins, P(lat=3.0, fill="mean"))))
    out.append(line("take-profit triggered by swaps of 0.1 SOL+ only", lc.run(coins, P(min_trig_sol=0.1))))
    out.append(line("3 s + worst buy + worst sale", lc.run(coins, P(lat=3.0, buy_fill="worst", fill="worst"))))
    for s in (0.2, 0.5, 1.0):
        out.append(line(f"size {s} SOL (own impact, both sides)", lc.run(coins, P(size=s))))
    out.append(line("size 0.5 SOL + 3 s + worst sale", lc.run(coins, P(size=0.5, lat=3.0, fill="worst"))))
    out.append(line("at all hours (night too)", lc.run(coins, P(night=True))))
    out.append(line("2 positions at most", lc.cap_positions(b, 2)))
    out.append(line("1 position at most", lc.cap_positions(b, 1)))
    s = sorted(b, key=lambda r: r["ret"])
    out.append(line("top 5 trades removed", s[:-5]))
    out.append(line("top 5% of trades removed", s[:len(s) - len(s) // 20]))
    byday = defaultdict(list)
    for r in b:
        byday[r["day"]].append(r["ret"])
    best = max(byday, key=lambda d: sum(byday[d]))
    out.append(line(f"best day removed ({best})", [r for r in b if r["day"] != best]))
    best3 = sorted(byday, key=lambda d: -sum(byday[d]))[:3]
    out.append(line("best 3 days removed", [r for r in b if r["day"] not in best3]))
    out += ["", "By week (trigger week, Monday):", "", "| week | trades | mean % | w/o top 1% | median |", "|---|---|---|---|---|"]
    wk = defaultdict(list)
    for r in b:
        wk[qlab.week_of(r["day"])].append(r)
    for w in sorted(wk):
        v = wk[w]
        out.append(f"| {w} | {len(v)} | {lc.mean(v):+.2f} | {lc.wo_top(v):+.2f} | {np.median([r['ret'] for r in v]):+.2f} |")
    out += ["", "By hour of the buy (UTC):", "", "| hour | trades | mean % | w/o top 1% | median | Aug 10-30 | Aug 31-Sep 13 |",
            "|---|---|---|---|---|---|---|"]
    allh = lc.run(coins, P(night=True))
    hr = defaultdict(list)
    for r in allh:
        hr[int((r["entry_ts"] % 86400) // 3600)].append(r)
    for h in sorted(hr):
        v = hr[h]
        a, c2 = data.halves(v)
        out.append(f"| {h:02d} | {len(v)} | {lc.mean(v):+.2f} | {lc.wo_top(v):+.2f} | {np.median([r['ret'] for r in v]):+.2f} | "
                   f"{lc.mean(a):+.2f} | {lc.mean(c2):+.2f} |")
    for name, hs in (("06-11", range(6, 12)), ("12-17", range(12, 18)), ("18-23", range(18, 24)), ("00-05", range(0, 6))):
        v = [r for h in hs for r in hr.get(h, [])]
        a, c2 = data.halves(v)
        out.append(f"| **{name}** | {len(v)} | {lc.mean(v):+.2f} | {lc.wo_top(v):+.2f} | {np.median([r['ret'] for r in v]):+.2f} | "
                   f"{lc.mean(a):+.2f} | {lc.mean(c2):+.2f} |")
    # how trades end, capacity
    out += ["", "How trades end:", "", "| end | share | mean % |", "|---|---|---|"]
    kinds = defaultdict(list)
    for r in b:
        kinds[r["kind"] + ("" if r["grad"] else " (never graduated)")].append(r["ret"])
    for k, v in sorted(kinds.items(), key=lambda kv: -len(kv[1])):
        out.append(f"| {k} | {len(v) / len(b):.1%} | {np.mean(v):+.1f} |")
    days = sorted(byday)
    per = [len(byday[d]) for d in days]
    hold = [r["exit_ts"] - r["entry_ts"] for r in b]
    c2 = lc.cap_positions(b, 2)
    out += ["", f"Capacity: {len(b) / len(days):.0f} trades a day (min {min(per)}, median {int(np.median(per))}, max {max(per)}); "
            f"held a median {np.median(hold):.0f} s (p90 {np.percentile(hold, 90):.0f} s); at most {lc.concurrency(b)} open at once; "
            f"the 2-position limit skips {len(b) - len(c2)} of {len(b)} buys ({(len(b) - len(c2)) / len(b):.1%})."]
    # unpriced: graduated but no pool price
    have = {(r["mint"], r["day"]) for r in b}
    unpriced, failed = [], 0
    nofilt = {**base, "filt": None}
    for c in coins:
        if (c["mint"], c["day"]) in have:
            continue
        e = lc.entry(c, base["x"], base["max_x"], base["lat"], False, base["poll"])
        if e is not None:
            if not (not base["night"] and int((e[2] % 86400) // 3600) in lc.NIGHT) and (
                    base["filt"] is None or lc.sim(c, nofilt) is None and base["filt"](
                        lc.features(c, e[0], None if base["poll"] is None else e[1] - base["poll"][2]))):
                unpriced.append({"mint": c["mint"], "day": c["day"], "ret": -100.0})
            continue
        e0 = lc.entry(c, base["x"], base["max_x"], -1.0, False, base["poll"])     # decided, but the curve completed first
        if e0 is not None and not (not base["night"] and int(((e0[1] + base["lat"]) % 86400) // 3600) in lc.NIGHT):
            failed += 1
    fee = qlab.costs()["extra_sell_pct"] * failed / max(1, len(b))
    cons = [{**r, "ret": r["ret"] - fee} for r in b] + unpriced
    out.insert(out.index(HEAD) + 2, line(f"CONSERVATIVE: {len(unpriced)} unpriced buys at -100%, {failed} failed buys' fees charged", cons))
    big = sum(1 for r in b if lc.V_GRAD * math.sqrt(r["x_in"]) + 0.5 >= lc.V_GRAD)
    own = [r for r in b if lc.V_GRAD * math.sqrt(r["x_in"]) + lc.BASE_SIZE >= lc.V_GRAD]
    rest = [r for r in b if lc.V_GRAD * math.sqrt(r["x_in"]) + lc.BASE_SIZE < lc.V_GRAD]
    out.insert(out.index(HEAD) + 3, line(f"without the {len(own)} fills our own 0.07 SOL would complete the curve on", rest))
    out += ["", f"Unpriced: {len(unpriced)} buys (graduated with no pool price in the data) are left out of the score; "
            f"{failed} more decisions found the curve complete by the fill (no buy; a failed transaction's fee live). "
            f"Our own buy would complete the curve on {len(own)} of {len(b)} fills at 0.07 SOL ({len(own) / len(b):.1%}; those make "
            f"{lc.mean(own):+.2f}%) and on {big} ({big / len(b):.1%}) at 0.5 SOL."]
    xs = np.array([r["x_in"] for r in b])
    out += ["", f"Fill price / graduation price: median {np.median(xs):.3f}, p10 {np.percentile(xs, 10):.3f}, p90 {np.percentile(xs, 90):.3f}."]
    return "\n".join(out)


if __name__ == "__main__":
    coins = data.load()
    POLL = (5.0, 0.0, 1.0)
    JOBS = {
        "poll": (lc.params(poll=POLL), "the 5-s look at 99% (the auditor's version; stop 20%, tp 1.7x, agent 294 s, day)"),
        "base": (lc.params(), "the trade stream at 99%: strat-pool's finalist 1"),
        "995": (lc.params(x=0.995), "the trade stream at 99.5%"),
        "997": (lc.params(x=0.997), "the trade stream at 99.7%"),
        "poll995": (lc.params(poll=POLL, x=0.995), "the 5-s look at 99.5%"),
        "poll997": (lc.params(poll=POLL, x=0.997), "the 5-s look at 99.7%"),
    }
    for tag in sys.argv[1:] or ["poll"]:
        txt = stress(coins, JOBS[tag][0], JOBS[tag][1])
        (OUT / f"stress_{tag}.md").write_text(txt + "\n")
        print(txt, flush=True)
