"""The exit sweep on discovery: every family of exits against the simulator's own hybrid (the same buys, the same
fills), each variant counted. Writes cache/variants.csv (one line a variant: its family, params, the score and the
paired difference) and prints the families' best with their walk-forward reads.

  python research/quant/exits/explore.py [family ...]
"""

from __future__ import annotations

import csv
import json
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import exitsim as xs  # noqa: E402
import qlab as lab  # noqa: E402

TRAIN_UNTIL = "2026-08-31"     # walk forward: choose on Aug 9-30, check on Aug 31 - Sep 13
LOG = xs.CACHE / "variants.csv"


def fam_curve():
    out = {}
    for s in (10, 15, 20, 25, 30, 40, 50):
        for h in (0, 5, 30, 120, 300):
            out[f"stop {s}% hold {h}s"] = xs.P(stop_pct=s, stop_hold_s=h)
    for t in (10, 20, 30, 45, 60, 90, 150):
        out[f"time stop {t} min"] = xs.P(time_stop_s=t * 60.0)
    for ps in (5, 10, 20, 30, 60):
        for px in (0.9, 0.95, 1.0, 1.05):
            out[f"no progress {ps} min under {px}x"] = xs.P(prog_s=ps * 60.0, prog_x=px)
    for tr in (10, 15, 20, 30, 40):
        for arm in (0, 5, 10):
            out[f"curve trail {tr}% arm {arm}%"] = xs.P(trail_pct=tr, trail_arm=arm)
    for x in (0.93, 0.95, 0.97, 0.99):
        out[f"curve TP {x}G"] = xs.P(ctp_x=x)
        out[f"curve TP {x}G half"] = [(0.5, xs.P(ctp_x=x)), (0.5, xs.P())]
    return out


def fam_hybrid():
    out = {}
    for j in (15, 30, 60):
        for h in (0.9, 1.0, 1.1, 1.2, 1.4):
            for s in (180, 300, 450, 600, 898):
                out[f"hybrid g+{j} {h}x sale {s}"] = xs.P(judge_s=j, hold_x=h, sale_s=s)
    for j in (15, 30, 60):
        for h in (1.0, 1.15, 1.3, 1.6):
            out[f"hybrid g+{j} {h}x entry sale 300"] = xs.P(judge_s=j, hold_x=h, hold_ref="entry", sale_s=300)
    for s in (5, 15, 30, 60, 120, 180, 240, 300, 360, 450, 600, 898):
        out[f"plain sale g+{s}"] = xs.P(judge_s=None, sale_s=s)
    return out


def fam_agent():
    out = {}
    for a in (240, 270, 294):
        out[f"hybrid, agent buy from {a} by 306"] = xs.P(sale_agent=True, agent_from_s=a, sale_s=306)
    for sp in (10, 12, 14, 15, 16, 17):
        out[f"hybrid, agent spent {sp} SOL (by 420)"] = xs.P(agent_spent=sp, sale_s=420)
    for j in (30,):
        out["hybrid g+30 then agent buy from 294 by 306, judge sale on agent"] = xs.P(sale_agent=True, sale_s=306)
    return out


def fam_pool():
    out = {}
    for x in (1.3, 1.5, 2.0, 3.0, 5.0):
        for s in (300, 898):
            out[f"pool TP {x}x entry, sale {s}"] = xs.P(ptp_x=x, sale_s=s)
    for tr in (10, 20, 30, 40):
        for f in (30, 60):
            for s in (300, 898):
                out[f"pool trail {tr}% from {f}, sale {s}"] = xs.P(ptrail_pct=tr, ptrail_from_s=f, sale_s=s)
    for x in (0.5, 0.7, 0.8, 0.9):
        out[f"pool stop {x}x entry"] = xs.P(pstop_x=x)
    for d in (10, 20):
        for w in (5, 15):
            out[f"pool drop {d}% in {w}s"] = xs.P(pdrop_pct=d, pdrop_s=w)
    for sh in (0.25, 0.5, 0.75):
        out[f"split {sh} at g+30, rest hybrid"] = [(sh, xs.P(judge_s=None, sale_s=30)), (1 - sh, xs.P())]
        out[f"split {sh} at g+30, rest hold 898"] = [(sh, xs.P(judge_s=None, sale_s=30)),
                                                     (1 - sh, xs.P(judge_s=None, sale_s=898))]
        out[f"split {sh} hybrid, rest hybrid to 898"] = [(sh, xs.P()), (1 - sh, xs.P(sale_s=898))]
    return out


def fam_curve2():
    out = {}
    for lvl in (30, 40, 50, 60, 70):
        for h in (60, 120, 180, 600):
            out[f"stop {lvl}% hold {h}s"] = xs.P(stop_pct=lvl, stop_hold_s=h)
    for lvl in (20, 30, 40, 50):
        for a in (120, 300, 600):
            for h in (0, 60):
                out[f"stop {lvl}% from {a}s hold {h}s"] = xs.P(stop_pct=lvl, stop_from_s=a, stop_hold_s=h)
    for sol in (3, 5, 10):
        for x in (None, 0.8, 0.6):
            out[f"dump sell {sol} SOL under {x}"] = xs.P(dump_sol=sol, dump_x=x)
    return out


def fam_reverse():
    out = {}
    for j in (20, 30, 45):
        for hi in (1.2, 1.3, 1.4, 1.6):
            for lo in (None, 0.9, 1.0):
                for s in (180, 300):
                    out[f"reverse g+{j}: sell if >= {hi}x or < {lo}x, else sale {s}"] = xs.P(
                        judge_s=j, hold_x=lo, sell_above_x=hi, sale_s=s)
    return out


DEAD = dict(stop_pct=70, stop_hold_s=180)   # the curve phase's steady rule (curve2)


def fam_combo():
    out = {}
    for hi in (1.2, 1.4, 1.6, 2.0):
        out[f"hybrid, popped >= {hi}x sold at g+30"] = xs.P(sell_above_x=hi)
    out["dead coin 70%/180s + hybrid"] = xs.P(**DEAD)
    out["dead coin 70%/180s + hybrid, agent-timed sale (live)"] = xs.P(**DEAD, sale_agent=True, sale_s=306)
    out["dead coin 70%/180s + plain sale g+30"] = xs.P(**DEAD, judge_s=None, sale_s=30)
    out["dead coin 60%/600s + hybrid"] = xs.P(stop_pct=60, stop_hold_s=600)
    for hi in (1.2, 1.4):
        out[f"dead coin + hybrid, popped >= {hi}x sold at g+30"] = xs.P(**DEAD, sell_above_x=hi)
    return out


FAMILIES = {"combo": fam_combo, "reverse": fam_reverse, "curve2": fam_curve2, "curve": fam_curve,
            "hybrid": fam_hybrid, "agent": fam_agent, "pool": fam_pool}
LATER = ("combo", "reverse", "curve2")   # run by name, after the first sweep


def fm(x, w=6):
    return " " * (w - 2) + "na" if x is None else f"{x:+{w}.2f}"


def score(name, fam, rows, ref, tried):
    e = lab.evaluate(rows)
    pd_all = xs.paired(rows, ref)
    tr = [r for r in rows if r["day"] < TRAIN_UNTIL]
    te = [r for r in rows if r["day"] >= TRAIN_UNTIL]
    pd_tr, pd_te = xs.paired(tr, ref), xs.paired(te, ref)
    wk = {}
    refm = {r["mint"]: r["ret"] for r in ref}
    for r in rows:
        if r["mint"] in refm:
            wk.setdefault(lab.week_of(r["day"]), []).append(r["ret"] - refm[r["mint"]])
    return {"family": fam, "name": name, "n": e["n"], "mean": e["mean"], "median": e["median"],
            "wo_top1": e["mean_wo_top1pct"], "lo90": e["lo90"], "hi90": e["hi90"], "p_le0": e["p_mean_le_0"],
            "d": pd_all.get("d"), "d_lo": pd_all.get("lo"), "d_hi": pd_all.get("hi"), "d_p": pd_all.get("p_le0"),
            "changed": pd_all.get("share_changed"), "d_train": pd_tr.get("d"), "d_test": pd_te.get("d"),
            "d_test_lo": pd_te.get("lo"), "d_test_hi": pd_te.get("hi"),
            "weeks_better": sum(statistics.mean(v) > 0 for v in wk.values()), "weeks": len(wk),
            "max_open": xs.max_open(rows), "tried": tried, "_wk": wk}


def rolling(scores):
    """Walk forward week by week: each week from the third on, the variant with the best mean difference on the
    weeks before it, read on that week. Returns (the out-of-sample mean a trade, trades, the picks)."""
    weeks = sorted({w for s in scores for w in s["_wk"]})
    oos, picks = [], []
    for k in weeks[2:]:
        def past(s):
            xs_ = [x for w, v in s["_wk"].items() if w < k for x in v]
            return statistics.mean(xs_) if xs_ else -1e9
        best = max(scores, key=past)
        got = best["_wk"].get(k, [])
        oos += got
        picks.append((k, best["name"], round(past(best), 2), round(statistics.mean(got), 2) if got else None))
    return (statistics.mean(oos) if oos else None), len(oos), picks


def main(argv):
    fams = argv or [f for f in FAMILIES if f not in LATER]
    t0 = time.time()
    coins = xs.load(lab, lab.days())
    cost = lab.costs()
    ref = xs.run(lab, coins, xs.P(), cost)
    print(f"{len(coins)} buys, {len(ref)} simulated, {time.time() - t0:.0f}s")
    print(lab.report("sim hybrid (today's exit, simulated)", ref, 1))
    print(lab.report("baseline (ret)", lab.baseline(), 1))
    seen = set()
    if LOG.exists():
        with LOG.open() as f:
            seen = {(r["family"], r["name"]) for r in csv.DictReader(f)}
    new = []
    for fam in fams:
        for name, legs in FAMILIES[fam]().items():
            rows = xs.run(lab, coins, legs, cost)
            seen.add((fam, name))
            s = score(name, fam, rows, ref, len(seen))
            s["params"] = json.dumps(legs if isinstance(legs, dict) else [[w, p] for w, p in legs])
            new.append(s)
        print(f"{fam}: {len(FAMILIES[fam]())} variants, {time.time() - t0:.0f}s", flush=True)
    keys = [k for k in new[0] if not k.startswith('_')]
    old = []
    if LOG.exists():
        with LOG.open() as f:
            old = [r for r in csv.DictReader(f) if (r["family"], r["name"]) not in {(s["family"], s["name"]) for s in new}]
    with LOG.open("w", newline="") as f:
        w = csv.DictWriter(f, keys)
        w.writeheader()
        for r in old + new:
            w.writerow({k: r.get(k) for k in keys})
    for fam in fams:
        rs = sorted((s for s in new if s["family"] == fam), key=lambda s: -(s["d"] if s["d"] is not None else -1e9))
        print(f"\n== {fam}: best by the paired difference against the sim hybrid (all discovery)")
        for s in rs[:12]:
            print(f"  {s['name']:<52} n {s['n']:>5} mean {fm(s['mean'])} med {fm(s['median'])} wo1 {fm(s['wo_top1'])} | "
                  f"d {fm(s['d'])} [{fm(s['d_lo'])},{fm(s['d_hi'])}] train {fm(s['d_train'])} test {fm(s['d_test'])} "
                  f"wk {s['weeks_better']}/{s['weeks']} chg {fm(s['changed'])} open {s['max_open']}")
        # walk forward: the train's best, read on the test weeks
        bt = max(rs, key=lambda s: s["d_train"] if s["d_train"] is not None else -1e9)
        print(f"  walk forward: train's best is {bt['name']!r} (train {fm(bt['d_train'])}) -> test "
              f"{fm(bt['d_test'])} [{fm(bt['d_test_lo'])},{fm(bt['d_test_hi'])}]")
        m, n, picks = rolling([s for s in new if s["family"] == fam])
        print(f"  rolling walk forward (pick on the weeks before, read the next): {fm(m)} a trade over {n} trades")
        for pk in picks:
            print(f"    {pk}")
    print(f"\nvariants logged: {len(old) + len(new)}")


if __name__ == "__main__":
    main(sys.argv[1:])
