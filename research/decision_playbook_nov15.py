"""The numbers behind research/DECISION_PLAYBOOK_NOV15.md (Nov 15): what certification test 3 and the "below the plan"
warning say, and when, at each true edge; what a settings change costs them; what luck does to a live wallet at
+3 / +1 / 0 / -2 % a buy, with and without the kill rules. F ONLY.

DATA (blinding): research/shadow_oct16.csv (F, already read) through research/tail_study.py's loader, which refuses
any row on or after 2026-10-17 00:00 UTC, and the F days (Sept 28 - Oct 16) embedded in research/boost_simulator.html.
No journal, report, export or result from Oct 17 on.

  python research/decision_playbook_nov15.py cert        # GO / warning odds by date, and what each says (~3 min)
  python research/decision_playbook_nov15.py restart     # a settings change on Nov 23 or Dec 18 against none
  python research/decision_playbook_nov15.py year        # a one-year test (bar 400): can it see +3%?
  python research/decision_playbook_nov15.py ruin        # 2 / 5 / 10 SOL at 0.05 SOL, the stops, the first stage
  python research/decision_playbook_nov15.py simulator   # research/boost_simulator.html's own generator

METHOD
  cert/restart/year: tail_study's LOOK model (the bot's own look-buys at the audited costs: a jackpot rate, F's GPD
    tail, day clustering and a day multiplier as fitted on F); each simulated day admitted as the certification admits
    (research/below_plan_design.py: the 8-stake day budget, the reserve) and moved to the book's costs (the ledger's).
    A library of --days days an edge, --tests tests of 150 days drawn from it. GO: edge_vs_luck_sim.go_now (version 8),
    checked against certify.first_go_day; the warning vectorised from below_plan (G_TABLE, LAMS, FIRE, DAY_CAP, W1 with
    no unscored buys), checked against below_plan.path. Test 3's day 0 is Nov 2, the warning's first day Nov 8 (day 6).
    The edge moves through the jackpot rate; below zero-edge's rate, every buy moves (edge_vs_luck_sim.lever).
  ruin: research/sizing_sim.py's own build(), scenario() and simulate() (its daily loss limit and weekly pause, the
    0.05 SOL minimum and reserve), its "day" and "iid" worlds, at four edges; the first stage is its stage loop with the
    end counted from the start.
  simulator: the page's generator (a random F day with 12+ buys, Poisson(per day) buys drawn from it, every return
    shifted to the edge; out of SOL when a stake can't be paid), no daily limit, as the page.

RESULTS (Nov 15; seeds fixed; noise ~1-3 points)
  cert, 61 offered buys a day, libraries of 60,000 days: GO by Nov 30 / Dec 15 / Jan 1 / Jan 31: +3% 0 / 0.1 / 0.3 /
    0.6%, +6% 0.5 / 3 / 8 / 20%, +8% 2 / 13 / 30 / 59%, +10% 9 / 35 / 65 / 90%; at 0% or below never. The warning by
    Nov 30 / Dec 31 / Jan 31 / Apr 1: -3% 2 / 53 / 82 / 98%, -2% 1 / 44 / 76 / 96%, 0% 0.2 / 12 / 26 / 46%, +1% 0.1 / 5
    / 12 / 22%, +3% 0 / 0.7 / 1.3 / 1.8%. Never both. Under research/EDGE_TEST.md's October forecast (+2.8, sd 4.9):
    Nov 30 reads "neither" 99%; by Jan 31 GO 11% (then the edge is almost surely above +3%), the warning 18% (then 90%
    at or below 0), neither 71% (55% at +3% or more, 18% at or below 0: about the prior). 44 a day: slower (GO by Jan
    31 at +8% 34%; the warning by Jan 31 at -2% 68%).
  restart: GO by Jan 31 with no change / a change on Nov 23 / on Dec 18: +6% 18 / 8 / 6%, +8% 59 / 34 / 24%, +10% 89 /
    70 / 57%; the warning by Jan 31: -2% 77 / 63 / 47%, 0% 27 / 21 / 13%, +1% 13 / 9 / 6%.
  year: a one-year test at bar 400: GO by day 365 at +3% 4% (bets tuned to +3%: 6%), at +6% 95% (97%).
  ruin (5 SOL, 0.05 SOL, 31.1 buys a day; iid ... day): mean in 90 days +4.2 / +1.4-1.6 / 0-0.3 / -1.8 to -2.5 SOL at
    +3 / +1 / 0 / -2%; half the wallet gone within 180 days 0-1 / 5-13 / 24-32 / 83-95%; emptied by day 180 only at
    -2% (4-24%). A stop at 1.25 SOL below the start: stopped by day 90 2-11 / 17-34 / 40-53 / 87-92%; today's 25% kill
    switch 5-32 / 34-64 / 62-80 / 97-98%. The first stage (1 slot, 0.5 SOL from the start): finishes 88-97%, worst 5%
    -0.35 to -0.52 SOL, in profit 34-45% even at -2%.
  simulator (5 SOL, 0.05 SOL, 45 a day, 90 days): out of SOL 24 / 43 / 53 / 73%; its days swing 13.3 stakes against
    F's real 9.5 at 45 buys (a small day re-drawn 45 times): the harshest world.
"""

from __future__ import annotations

import argparse
import contextlib
import io
import json
import math
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "research"))

import below_plan_design as bpd  # noqa: E402
import edge_vs_luck_sim as ev  # noqa: E402
import tail_study as ts  # noqa: E402

from memebot.strategy import below_plan as bp  # noqa: E402
from memebot.strategy import certify  # noqa: E402

HORIZON = 150                 # Nov 2 + 150 days = Apr 1
WARN_FROM = 6                 # the warning's first day, Nov 8
EDGES = (-3.0, -2.0, -1.0, 0.0, 1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 8.0, 10.0, 12.0)
GO_DAYS = {"Nov 30": 28, "Dec 15": 43, "Jan 1": 60, "Jan 31 (test end)": 90}
WARN_DAYS = {"Nov 30": 28, "Dec 31": 59, "Jan 31": 90, "Mar 1": 119, "Apr 1": 150}
PRIOR_MU, PRIOR_SD = 2.8, 4.9  # research/EDGE_TEST.md's sceptical forecast (October), set before any hidden day
CHAIN_RATE = 61.0              # buys a day the bot's look could make since Oct 31 (research/TEST_CALENDAR_NOV08.md)


# ------------------------------------------------------------------------------ the certification and the warning

def world(seed: int):
    rng = np.random.default_rng(seed)
    with contextlib.redirect_stdout(io.StringIO()):
        models, _, _ = ev.build_models(rng)          # tail_study.load(): F only
    c0, real, res = bpd.costs()
    return rng, models["LOOK"]["model"], c0, real, res


def library(model, edge: float, rng, c0, real, res, per_day: float, n_days: int) -> dict:
    """n_days simulated days at this audited edge: offered buys, admitted buys, the day's result in stakes at the
    book's costs (as the ledger writes it)."""
    p, shift = ev.lever(model, edge)
    raw = model.day_counts(rng, n_days, per_day / model.counts.mean())
    pd, m = model.day_effects(rng, n_days, p)
    day_of = np.repeat(np.arange(n_days), raw)
    x, hold, _ = model.draw(len(day_of), rng, p_by=pd[day_of], shift=shift, mult=m[day_of])
    n, s = bpd._admit_all(raw, x, hold, rng, c0, real, res)
    return {"raw": raw, "n": n, "s": s, "audited": float(x.mean()), "book": float(bpd.to_book(x, c0, real).mean()),
            "days": n_days}


def draw_paths(lib: dict, rng, tests: int, days: int = HORIZON):
    pick = rng.integers(0, lib["days"], (tests, days))
    return lib["s"][pick], lib["n"][pick], lib["raw"][pick]


def warn_first(S: np.ndarray, RAW: np.ndarray, start: int = WARN_FROM) -> np.ndarray:
    """The first day index the warning's score reaches FIRE (counting from `start`); S.shape[1] if never."""
    g = np.asarray(bp.G_TABLE)[np.minimum(RAW, len(bp.G_TABLE) - 1)]
    bet = g - np.minimum(S, bp.DAY_CAP)
    bet[:, :start] = 0.0
    logs = [np.cumsum(np.log(np.maximum(1e-300, 1 + lam * bet)), 1) for lam in bp.LAMS]
    w = np.logaddexp.reduce(np.array(logs), 0) - math.log(len(bp.LAMS))
    hit = w >= math.log(bp.FIRE)
    return np.where(hit.any(1), hit.argmax(1), S.shape[1])


def check_warn(S, RAW, N, first, res, k: int = 20) -> None:
    """The vectorised warning against below_plan.path on k paths."""
    rng = np.random.default_rng(5)
    t0 = certify.day_start("2026-11-02")
    for i in rng.choice(len(S), k, replace=False):
        days = [certify.Cohort(certify.day_name(t0 + d * 86400), int(N[i, d]), float(S[i, d]),
                               int(RAW[i, d] - N[i, d]), 0) for d in range(WARN_FROM, S.shape[1])]
        _, day = bp.path(days, res)
        mine = certify.day_name(t0 + int(first[i]) * 86400) if first[i] < S.shape[1] else None
        assert day == mine, (day, mine)


def go_first(S, N, j: int, days: int = 90, ks=certify.BET_KS) -> np.ndarray:
    """1-based first GO day of a test j over its first `days` days; days + 1 if never."""
    V = np.zeros_like(N[:, :days])
    return ev.first_day(ev.go_now(S[:, :days], N[:, :days], V, j, ks=ks)[0])


def cmd_cert(a) -> None:
    rng, model, c0, real, res = world(1115)
    for per_day in (CHAIN_RATE, 44.0):
        print(f"\n=== {per_day:.0f} offered buys a day (test 3: bar {1 / certify.alpha(3):.0f}); {a.tests} tests, "
              f"libraries of {a.days} days")
        rows = {}
        for e in EDGES:
            lib = library(model, e, rng, c0, real, res, per_day, a.days)
            S, N, RAW = draw_paths(lib, rng, a.tests)
            go3, wf = go_first(S, N, 3), warn_first(S, RAW)
            if e in (0.0, 3.0) and per_day == CHAIN_RATE:
                check_warn(S, RAW, N, wf, res)
                ev.check_go(S[:, :90], N[:, :90], np.zeros_like(N[:, :90]), 3, np.random.default_rng(9), k=8)
            r = {f"go {k}": float(np.mean(go3 <= d)) for k, d in GO_DAYS.items()}
            r.update({f"warn {k}": float(np.mean(wf < d)) for k, d in WARN_DAYS.items()})
            r["s30"] = (float(np.mean((go3 <= 28) & (wf >= 28))), float(np.mean((go3 > 28) & (wf < 28))),
                        float(np.mean((go3 > 28) & (wf >= 28))))
            r["s90"] = (float(np.mean((go3 <= 90) & (wf >= 90))), float(np.mean((go3 > 90) & (wf < 90))),
                        float(np.mean((go3 > 90) & (wf >= 90))))
            r["both"] = float(np.mean((go3 <= 90) & (wf < 90)))
            rows[e] = r
            print(f"  {e:+5.1f}% audited ({lib['audited']:+.2f}% drawn, {lib['book']:+.2f}% at the book's costs): GO "
                  "by " + ", ".join(f"{k} {r['go ' + k]:.1%}" for k in GO_DAYS) + "; the warning by "
                  + ", ".join(f"{k} {r['warn ' + k]:.1%}" for k in WARN_DAYS) + f"; both by Jan 31 {r['both']:.2%}",
                  flush=True)
        es = np.array(EDGES)
        w = np.exp(-0.5 * ((es - PRIOR_MU) / PRIOR_SD) ** 2)
        w /= w.sum()
        print(f"  the October forecast on this grid: +3% or more {w[es >= 3].sum():.0%}, 0% or less "
              f"{w[es <= 0].sum():.0%}, mean {np.dot(w, es):+.1f}%")
        for when, key in (("Nov 30", "s30"), ("Jan 31", "s90")):
            for i, name in enumerate(("GO", "the warning", "neither")):
                post = w * np.array([rows[e][key][i] for e in EDGES])
                tot = post.sum()
                if tot <= 0:
                    print(f"    {when}, {name}: never on this grid")
                    continue
                post /= tot
                print(f"    {when}, {name} ({tot:.1%} likely): +3% or more {post[es >= 3].sum():.0%}, 0% or less "
                      f"{post[es <= 0].sum():.0%}, mean {np.dot(post, es):+.1f}%")


def cmd_restart(a) -> None:
    rng, model, c0, real, res = world(1122)
    print(f"{CHAIN_RATE:.0f} offered buys a day. GO by Jan 31 / Mar 1 and the warning by Jan 31 / Mar 1: no change "
          "(test 3 to Jan 31, then test 4 at bar 400; the warning carries on) | a change on Nov 23 | on Dec 18 "
          "(test 4 from then, the warning restarted)")
    for e in (-2.0, 0.0, 1.0, 3.0, 6.0, 8.0, 10.0):
        lib = library(model, e, rng, c0, real, res, CHAIN_RATE, a.days)
        S, N, RAW = draw_paths(lib, rng, a.tests)
        S2, N2, RAW2 = draw_paths(lib, rng, a.tests)
        go3, go4 = go_first(S, N, 3), go_first(S2, N2, 4)
        w3, wf = warn_first(S, RAW), warn_first(S2, RAW2, start=0)
        cells = [f"no change GO {np.mean(go3 <= 90):.1%} / {np.mean((go3 <= 90) | (go4 <= 29)):.1%}, warning "
                 f"{np.mean(w3 < 90):.1%} / {np.mean(w3 < 119):.1%}"]
        for label, day in (("Nov 23", 21), ("Dec 18", 46)):
            to_j, to_m = 90 - day, 119 - day
            cells.append(f"{label}: GO {np.mean((go3 <= day) | (go4 <= min(to_j, 90))):.1%} / "
                         f"{np.mean((go3 <= day) | (go4 <= min(to_m, 90))):.1%}, warning "
                         f"{np.mean((w3 < day) | (wf < to_j)):.1%} / {np.mean((w3 < day) | (wf < to_m)):.1%}")
        print(f"  {e:+5.1f}%: " + " | ".join(cells), flush=True)


def cmd_year(a) -> None:
    rng, model, c0, real, res = world(1365)
    libs = {e: library(model, e, rng, c0, real, res, CHAIN_RATE, a.days) for e in (0.0, 1.0, 3.0, 6.0)}
    grid = 2.0 ** -np.arange(3.0, 10.01, 0.25)
    lam3 = float(grid[int(np.argmax([np.mean(np.log1p(lam * libs[3.0]["s"])) for lam in grid]))])
    tuned = [-math.log2(lam) for lam in (lam3 / 2, lam3, 2 * lam3) if lam <= 1 / 16]
    print(f"a one-year test 4 (bar 400) at {CHAIN_RATE:.0f} offered buys a day; bets tuned to +3%: "
          + ", ".join(f"1/{2 ** k:.0f}" for k in tuned))
    for e, lib in libs.items():
        S, N, _ = draw_paths(lib, rng, a.tests, 365)
        out = []
        for name, ks in (("standard bets", certify.BET_KS), ("tuned to +3%", tuned)):
            f = go_first(S, N, 4, 365, ks)
            out.append(f"{name}: GO by day 90 / 180 / 365 {np.mean(f <= 90):.0%} / {np.mean(f <= 180):.0%} / "
                       f"{np.mean(f <= 365):.0%}")
        print(f"  {e:+.0f}% audited: " + "; ".join(out), flush=True)


# ------------------------------------------------------------------------------------------- money (sizing_sim)

RUIN_EDGES = {"+3%": 3.0, "+1%": 1.0, "0%": 0.0, "-2%": -2.0}


def cmd_ruin(a) -> None:
    import sizing_sim as ss  # imported here: it reads --sims from the command line at import

    t0 = time.time()
    rng = np.random.default_rng(ss.SEED)
    models = ss.build()
    m = models["LOOK"]["model"]
    print(f"{models['per_day']:.1f} buys a day with 2 slots, {models['per_day_1']:.1f} with 1; {a.sims} paths a cell")
    print("\n== the chance of EVER losing 25 / 50 / 100 stakes at fixed stakes, no stop (day effects / independent)")
    for label, e in RUIN_EDGES.items():
        if e <= 0:
            print(f"  {label}: certain in the long run (no positive drift)")
            continue
        p, shift = ss.lever(m, e)
        rb = ss.lundberg(m.draw(400_000, rng, p, shift=shift)[0] / 100)
        res, _, _, day_of, _ = m.run(rng, 40_000, p, models["per_day"] / m.counts.mean(), shift=shift)
        rd = ss.lundberg(np.bincount(day_of, weights=res / 100))
        print(f"  {label}: " + " / ".join(f"{np.exp(-rd * u):.1%}" for u in (25, 50, 100)) + "  ("
              + " / ".join(f"{np.exp(-rb * u):.1%}" for u in (25, 50, 100)) + ")")
    cells = [(f"{b:g} SOL, 0.05 fixed, no stop", ss.Rule(f"{b:g}", b, "fixed", 0.05), None) for b in (2.0, 5.0, 10.0)]
    cells += [("5 SOL, 0.05 fixed, the 25% kill switch from the peak", ss.Rule("5", 5.0, "fixed", 0.05),
               ss.Stop("ks", peak_dd=0.25)),
              ("5 SOL, 0.05 fixed, stop at 1.25 SOL below the start", ss.Rule("5", 5.0, "fixed", 0.05),
               ss.Stop("lb", start_loss=0.25)),
              ("10 SOL, 0.05 fixed, the 25% kill switch (2.5 SOL)", ss.Rule("10", 10.0, "fixed", 0.05),
               ss.Stop("ks", peak_dd=0.25)),
              ("5 SOL, 0.10 fixed, no stop", ss.Rule("5", 5.0, "fixed", 0.10), None)]
    runs = [(models["per_day"], 90, "day"), (models["per_day"], 90, "iid"), (models["per_day"], 180, "day"),
            (models["per_day"], 180, "iid"), (38.5, 90, "day")]
    for per_day, days, wname in runs:
        mm, fx = ss.world_model(models, wname)
        print(f"\n== {days} days, {per_day:.1f} buys a day, world {wname}; the daily loss limit and weekly pause on")
        scen = {lab: ss.scenario(mm, [e] * days, per_day, ss.SEED + 31 * days + i + (7 if wname == "iid" else 0),
                                 sims=a.sims if days == 90 else max(1, a.sims * 2 // 3), day_fx=fx)
                for i, (lab, e) in enumerate(RUIN_EDGES.items())}
        for name, rule, stop in cells:
            parts = []
            for lab in RUIN_EDGES:
                o = ss.simulate(scen[lab], rule, stop)
                pnl = o["eq"] - rule.bankroll
                s = (f"{lab}: mean {pnl.mean():+.2f} (10% worst {np.percentile(pnl, 10):+.2f}), below the start "
                     f"{np.mean(pnl < 0):.0%}")
                if stop is None:
                    s += (f", half gone {np.mean(o['min'] <= rule.bankroll / 2):.0%}, emptied "
                          f"{np.mean(o['min'] < ss.MIN_STAKE + ss.RESERVE):.0%}")
                else:
                    sd = o["stop_day"]
                    s += f", stopped {np.mean(o['stopped']):.0%}" + (f" (median day {np.median(sd[sd >= 0]):.0f})"
                                                                      if (sd >= 0).any() else "")
                parts.append(s)
            print(f"  {name}\n    " + "\n    ".join(parts), flush=True)
    print("\n== the first live stage: 0.05 SOL, 1 slot, 100 round trips or 14 days, the day paused at 0.10 SOL, the "
          "end at 0.5 SOL below the start")
    for wname in ("day", "jack", "iid"):
        mm, fx = ss.world_model(models, wname)
        out = []
        for lab, e in RUIN_EDGES.items():
            sc = ss.scenario(mm, [e] * 14, models["per_day_1"], ss.SEED + 800 + int(e * 10), sims=6000, day_fx=fx)
            R = sc.R.astype(np.float64) * 0.05
            sims = R.shape[2]
            eq, n = np.zeros(sims), np.zeros(sims, int)
            ended, full = np.zeros(sims, bool), np.zeros(sims, bool)
            for d in range(14):
                day0, paused = eq.copy(), np.zeros(sims, bool)
                for k in range(int(sc.n[d].max())):
                    go = (sc.n[d] > k) & ~ended & ~full & ~paused
                    eq = np.where(go, eq + R[d, k], eq)
                    n += go
                    ended |= go & (eq <= -0.5 + 1e-12)
                    full |= n >= 100
                    paused |= go & (day0 - eq >= 0.10 - 1e-12)
            out.append(f"{lab} finished {full.mean():.0%}, mean {eq.mean():+.3f} SOL (5% worst "
                       f"{np.percentile(eq, 5):+.3f}), in profit {np.mean(eq > 0):.0%}")
        print(f"  {wname}: " + "; ".join(out), flush=True)
    print(f"\n{time.time() - t0:.0f} s")


# --------------------------------------------------------------------------------- the owner's simulator page

def sim_pool() -> list[np.ndarray]:
    """The F days research/boost_simulator.html embeds (its DAYS), those with 12+ buys, as the page keeps them."""
    text = (ROOT / "research" / "boost_simulator.html").read_text(encoding="utf-8")
    key = "const DAYS = "
    days, _ = json.JSONDecoder().raw_decode(text[text.index(key) + len(key):])
    if max(days) >= ts.F_END:
        raise SystemExit("the page holds a day on or after Oct 17: refusing")
    return [np.array([t[0] for t in v], float) for _, v in sorted(days.items()) if len(v) >= 12]


def cmd_simulator(a) -> None:
    pool = sim_pool()
    mean = float(np.concatenate(pool).mean())
    print(f"{len(pool)} F days with 12+ buys, mean {mean:+.1f}% a buy as recorded; F's own day sums: sd "
          f"{np.std([p.sum() / 100 for p in pool]):.1f} stakes at {np.mean([len(p) for p in pool]):.0f} buys a day")
    for per_day in (45, 31):
        for bank in (5.0, 10.0):
            out = []
            for edge in (3.0, 1.0, 0.0, -2.0):
                rng = np.random.default_rng(1107)
                stake, ups, halves, outs, sums = 0.05, 0, 0, 0, []
                for _ in range(a.runs):
                    b, low, gone = bank, bank, False
                    for _ in range(90):
                        day = pool[rng.integers(len(pool))]
                        r = np.maximum(-100, day[rng.integers(len(day), size=rng.poisson(per_day))] + edge - mean)
                        pnl = 0.0
                        for x in r:
                            if b + pnl < stake:
                                gone = True
                                break
                            pnl += stake * x / 100
                        b += pnl
                        low = min(low, b)
                        sums.append(pnl / stake)
                        if gone or b < stake:
                            gone = True
                            break
                    ups += b > bank
                    halves += low < bank / 2
                    outs += gone
                out.append(f"{edge:+g}%: ends up {ups / a.runs:.0%}, half gone {halves / a.runs:.0%}, out of SOL "
                           f"{outs / a.runs:.0%} (its days' sd {np.std(sums):.1f} stakes)")
            print(f"  {per_day} a day, {bank:g} SOL, 0.05 SOL, 90 days: " + "; ".join(out), flush=True)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("cert", "restart", "year"):
        p = sub.add_parser(name)
        p.add_argument("--days", type=int, default=60_000, help="simulated days in each edge's library")
        p.add_argument("--tests", type=int, default=10_000 if name != "year" else 4_000)
    p = sub.add_parser("ruin")
    p.add_argument("--sims", type=int, default=3_000)
    p = sub.add_parser("simulator")
    p.add_argument("--runs", type=int, default=4_000)
    a = ap.parse_args(argv)
    {"cert": cmd_cert, "restart": cmd_restart, "year": cmd_year, "ruin": cmd_ruin, "simulator": cmd_simulator}[a.cmd](a)
    print(f"blinding: F only (tail_study.load refuses rows on or after {ts.F_END})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
