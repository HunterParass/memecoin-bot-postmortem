"""Pool holes, step 3: how much the holes and the late stamps move the numbers (round 3, pool-holes).

Today's hybrid on the 2,835 eligible buys of the 48 days, two ways (x-audit's xa_sim.hybrid, written from the bot's
code, and exitsim's agent-timed variant), under:
  (a) as now: the dataset's receive stamps;
  (b) the same, the 130 hole coins left out (a 30 s+ gap in g..g+330 on the receive clock: x-audit's C2);
  (c) the swaps put on the chain clock (ph_data.py): every swap the dataset has, at its block's time;
  (c2) (c) with the swaps the RPC check found inside the holes it read (ph_rpc.py) filled in;
  (d) (c) with the remaining chain-clock hole coins left out.
Then two paired checks on both clocks: r2-nevergrad's filter A (its out-of-sample skips, out/a_skips.csv) and round
1's dead_coin exit against exitsim's P().

Writes out/rescore.txt (also printed).
"""

from __future__ import annotations

import json
import random
import statistics
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1] / "round2" / "x-audit"))
sys.path.insert(0, str(HERE.parents[1] / "exits"))
import exitsim as xs  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import ph_data as D  # noqa: E402
import xa_bar as B  # noqa: E402
import xa_calib as XC  # noqa: E402
import xa_sim as S  # noqa: E402

lab = D.lab
OUT = HERE / "out"
DEAD = dict(stop_pct=70.0, stop_hold_s=180.0)
AGENT = xs.P(sale_agent=True, agent_from_s=294.0, sale_s=306.0)
LINES: list[str] = []


def say(s=""):
    print(s, flush=True)
    LINES.append(s)


def fill_rpc(x, clock_coin, swaps):
    """clock_coin (chain clock) with the RPC's swaps inside the hole added (price = SOL over tokens of the swap; the
    fee payer stands for the wallet; time = the block's)."""
    if not swaps:
        return clock_coin
    y = dict(clock_coin)
    y.pop("_agent", None)
    add_t = np.array([float(D.chain_time([s["slot"]])[0]) for s in swaps])
    keep = (add_t >= x["g"]) & (add_t <= x["g"] + lab.POOL_AFTER_S)
    if not keep.any():
        return y
    sw = [s for s, k in zip(swaps, keep) if k]
    t = np.concatenate([y["pts"], add_t[keep]])
    o = np.argsort(t, kind="stable")
    y["pts"] = t[o]
    y["ppx"] = np.concatenate([y["ppx"], [s["px"] for s in sw]])[o]
    y["psol"] = np.concatenate([y["psol"], [s["sol"] for s in sw]])[o]
    y["pbuy"] = np.concatenate([y["pbuy"], [bool(s["buy"]) for s in sw]])[o]
    y["pwal"] = np.concatenate([y["pwal"].astype(object), [s["payer"] for s in sw]])[o].astype(str)
    return y


def views(coins):
    """{clock name: list of coins in x-audit's layout}."""
    out = {"recv": [D.on_clock(x, "recv") for x in coins], "chain": [D.on_clock(x, "chain") for x in coins]}
    f = OUT / "rpc_swaps.json"
    rpc = json.loads(f.read_text()) if f.exists() else {}
    by: dict = {}
    for k, v in rpc.items():
        grp, mint = k.split("|", 1)
        if grp not in ("receive-only", "control"):
            by.setdefault(mint, []).extend(v)
    out["chain+rpc"] = [fill_rpc(x, y, by.get(x["mint"])) for x, y in zip(coins, out["chain"])]
    return out, set(by)


def tail(rows, top=25):
    s = sorted(rows, key=lambda r: -r["ret"])
    k = max(1, len(s) // 100)
    return {"top1_mean": statistics.mean(r["ret"] for r in s[:k]), "top1_stakes": sum(r["ret"] for r in s[:k]) / 100,
            "p99": s[k - 1]["ret"], "top": [r["mint"] for r in s[:top]]}


def line(name, rows, holes=None):
    e = lab.evaluate(rows)
    t = tail(rows)
    early = [r["ret"] for r in rows if r["day"] < "2026-09-14"]
    late = [r["ret"] for r in rows if r["day"] >= "2026-09-14"]
    h = f", hole coins in its top 25: {sum(m in holes for m in t['top'])}" if holes is not None else ""
    say(f"{name}: n {e['n']}, mean {e['mean']:+.2f} (90% {e['lo90']:+.2f} to {e['hi90']:+.2f}), median "
        f"{e['median']:+.2f}, w/o top 1% {e['mean_wo_top1pct']:+.2f}, top 1% mean {t['top1_mean']:+.1f} "
        f"({t['top1_stakes']:+.1f} stakes), {e['sum_stakes']:+.1f} stakes | Aug 10-Sep 13 {statistics.mean(early):+.2f}"
        f", Sep 14-Oct 6 {statistics.mean(late):+.2f}{h}")
    return e


def lift(rows, skips, boot=2000, seed=7):
    """Filter A's lift on these rows: kept buys' mean minus all buys' mean, fold weeks only, a day-resampled 90%."""
    r = [x for x in rows if x["mint"] in skips and B.week_of(x["day"]) in B.FOLDS]
    by: dict = {}
    for x in r:
        by.setdefault(x["day"], []).append((x["ret"], skips[x["mint"]]))

    def one(days):
        allr = [v for d in days for v, _ in by[d]]
        kept = [v for d in days for v, s in by[d] if not s]
        return statistics.mean(kept) - statistics.mean(allr)
    keys = sorted(by)
    rng = random.Random(seed)
    bs = sorted(one([keys[rng.randrange(len(keys))] for _ in keys]) for _ in range(boot))
    wk: dict = {}
    for x in r:
        wk.setdefault(B.week_of(x["day"]), []).append((x["ret"], skips[x["mint"]]))
    up = sum(statistics.mean([v for v, s in g if not s]) > statistics.mean([v for v, _ in g]) for g in wk.values())
    return one(keys), bs[int(0.05 * boot)], bs[int(0.95 * boot)], up, len(r)


def main():
    coins = D.all_coins()
    cen = pd.read_csv(OUT / "census.csv")
    recv_holes = set(cen.loc[cen["recv_hole"] > 30, "mint"])
    chain_holes = set(cen.loc[cen["chain_hole"] > 30, "mint"])
    lagged = set(cen.loc[cen["lag_max"] > 10, "mint"])
    fl = pd.read_csv(OUT / "flags.csv")
    missing = set(fl.loc[fl["pool_hole_dark"].astype(bool) | fl["pool_cut"].astype(bool), "mint"])
    V, rpc_mints = views(coins)
    say(f"buys {len(coins)}; held graduates {len(cen)}; receive-clock holes {len(recv_holes)}; chain-clock holes "
        f"{len(chain_holes)}; coins with a receive lag over 10 s in g..g+330: {len(lagged)}; RPC-filled coins "
        f"{len(rpc_mints)}")
    say()
    res = {}
    for clock, cs in V.items():
        rows, unp = S.run(cs)
        xc = [XC.to_xs(c) for c in cs]
        res[clock] = {"xa": rows, "agent": xs.run(lab, xc, AGENT), "flat": xs.run(lab, xc, xs.P()),
                      "dead": xs.run(lab, xc, xs.P(**DEAD)), "unpriced": len(unp),
                      "agent_stale30": xs.run(lab, xc, {**AGENT, "max_stale_s": 30.0})}
    base = lab.baseline("all")
    say("THE REFERENCE (today's hybrid), 48 days")
    line("ret (the paper system's replay, for scale)", base, recv_holes)
    for key, name in (("xa", "x-audit hybrid (agent sale)"), ("agent", "exitsim agent-timed 294-306")):
        say(f"-- {name}")
        a = res["recv"][key]
        line("(a) as now, receive clock", a, recv_holes)
        line("(b) receive clock, the 130 hole coins out", [r for r in a if r["mint"] not in recv_holes], recv_holes)
        line("(c) chain clock", res["chain"][key], recv_holes)
        line("(c2) chain clock + the RPC's swaps", res["chain+rpc"][key], recv_holes)
        line("(d) chain clock, the 66 chain-hole coins out",
             [r for r in res["chain"][key] if r["mint"] not in chain_holes], recv_holes)
        line(f"(d2) chain clock, the {len(missing)} coins with data known missing (dark feed or cut) out",
             [r for r in res["chain"][key] if r["mint"] not in missing], recv_holes)
        line("(e) chain clock, the 404 lagged coins out (to see what they carry)",
             [r for r in res["chain"][key] if r["mint"] not in lagged], recv_holes)
        if key == "agent":
            line("(f) chain clock, a fill older than 30 s unpriced (max_stale_s=30)", res["chain"]["agent_stale30"],
                 recv_holes)
        p = xs.paired(res["chain"][key], a)
        say(f"   chain minus receive, same buys: {p['d']:+.2f} (90% {p['lo']:+.2f} to {p['hi']:+.2f}), "
            f"{p['share_changed']:.0%} of buys changed")
        ca = {r["mint"]: r["ret"] for r in res["chain"][key]}
        dd = [ca[r["mint"]] - r["ret"] for r in a if r["mint"] in ca]
        say(f"   a buy's move between the clocks: over 1 point {sum(abs(x) > 1 for x in dd) / len(dd):.0%}, over 5 "
            f"points {sum(abs(x) > 5 for x in dd) / len(dd):.0%}")
        for grp, ms in (("receive-clock hole coins", recv_holes), ("lagged coins (10 s+)", lagged),
                        ("coins with data known missing", missing)):
            dd = [ca[r["mint"]] - r["ret"] for r in a if r["mint"] in ms and r["mint"] in ca]
            mr = [r["ret"] for r in a if r["mint"] in ms]
            mc = [ca[m] for m in ms if m in ca]
            say(f"   the {grp}: {len(mr)} buys, receive {statistics.mean(mr):+.1f}% a buy ({sum(mr) / 100:+.1f} "
                f"stakes), chain {statistics.mean(mc):+.1f}% ({sum(mc) / 100:+.1f}); paired chain minus receive "
                f"{statistics.mean(dd):+.2f} a buy")
        rb = {r["mint"]: r["ret"] for r in base}

        def gap(rows, keep):
            return statistics.mean(r["ret"] - rb[r["mint"]] for r in rows if r["mint"] in rb and keep(r["day"]))
        for clock in ("recv", "chain"):
            rows = res[clock][key]
            early, late = gap(rows, lambda d: d < "2026-09-14"), gap(rows, lambda d: d >= "2026-09-14")
            say(f"   the gap to ret on the {clock} clock: {gap(rows, lambda d: True):+.2f} a buy (Aug 10-Sep 13 "
                f"{early:+.2f}, Sep 14-Oct 6 {late:+.2f})")
    say("unpriced (x-audit hybrid): " + ", ".join(f"{k} {v['unpriced']}" for k, v in res.items()))
    say()
    # the top jackpots on each clock
    say("THE RIGHT TAIL: the receive clock's top 25 (x-audit hybrid), and the same coins on the chain clock")
    ra = {r["mint"]: r for r in res["recv"]["xa"]}
    rc = {r["mint"]: r for r in res["chain"]["xa"]}
    for m in tail(res["recv"]["xa"])["top"]:
        c = rc.get(m)
        say(f"   {m[:8]} {ra[m]['day']} recv {ra[m]['ret']:+.0f}% ({ra[m]['why']}) -> chain "
            f"{(c['ret'] if c else float('nan')):+.0f}% ({c['why'] if c else 'unpriced'})"
            f"{' [receive hole]' if m in recv_holes else ''}{' [chain hole]' if m in chain_holes else ''}")
    say()
    # paired checks
    sk = pd.read_csv(OUT / "a_skips.csv")
    skips = dict(zip(sk["mint"], sk["skip"].astype(bool)))
    say("PAIRED CHECK 1: r2-nevergrad's filter A (its out-of-sample skips; fold weeks Aug 17 - Oct 5)")
    for name, rows in (("on ret", base), ("on x-audit hybrid, receive clock", res["recv"]["xa"]),
                       ("on x-audit hybrid, chain clock", res["chain"]["xa"]),
                       ("on exitsim agent-timed, receive clock", res["recv"]["agent"]),
                       ("on exitsim agent-timed, chain clock", res["chain"]["agent"])):
        lf, lo, hi, up, n = lift(rows, skips)
        say(f"   A's lift {name}: {lf:+.2f} (90% {lo:+.2f} to {hi:+.2f}), weeks up {up}/8, n {n}")
    say("PAIRED CHECK 2: round 1's dead_coin exit against exitsim's P() (all 48 days; the bar's 8 fold weeks)")
    for clock in ("recv", "chain"):
        p = xs.paired(res[clock]["dead"], res[clock]["flat"])
        q = B.paired(res[clock]["dead"], res[clock]["flat"])
        say(f"   {clock:5s}: {p['d']:+.3f} a buy (90% {p['lo']:+.3f} to {p['hi']:+.3f}), changed "
            f"{p['share_changed']:.1%}; fold weeks {q['gain']:+.3f}, up {q['folds_up']}/8")
    (OUT / "rescore.txt").write_text("\n".join(LINES) + "\n")


if __name__ == "__main__":
    main()
