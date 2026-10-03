"""Does the +15 s look miss the jackpots, and would a faster entry catch them without the crashes? (Oct 3, #219)

The profit of today's rule comes from a few coins worth 2.7x+ the graduation price 300 s after graduating (a 3x
trade for a buyer at ~90%). Most of them graduate within seconds of first touching 85%, before the look at
+15 s, so the rule never buys them. Buying at first sight lost money before (#182, #184: it buys into coins
that spike to 85% on bundled buys and crash). This replays, on every coin that touched 85% (the climbs from
research/fast_grads_download.py, never-graduated coins weighted to their real share, each coin once):

  today                look at +15 s, then each minute; small-buy climbs (< 0.3 SOL a buy) skipped
  first sight, R s     buy the first trade at 85-97%, filled R s later (R = 1 / 3 / 7: a trade stream / a fast
                       scan / today's scan), small-buy climbs skipped
  look at +S s         today's rule with the first look S s after first sight
  fast path if X       first sight (R s) if a signal at the touch says X, else today's rule. Two kinds of signal:
                       (a) the climb's own features at the touch (coin_types_study.features: how fast the last
                       stretch from 75% went, its buyers, average buy, biggest buyer's share, selling, bundles,
                       flippers), each threshold picked on two periods and scored on the third (out of sample);
                       (b) "calm": the price stayed at X+ for the W s before the touch.
                       Not used: net buying or buyers in the minute before the touch. The downloads of coins that
                       graduated go back to just under 75% (often only ~15 s before the touch), those of coins
                       that never graduated one page of 100 trades (often ~45 s, from ~50%), so any window longer
                       than the download sees more of the never-graduated coins' climbs and separates the two kinds
                       of coin by how they were downloaded. (It looked like +1 to +2 points a coin; it was that.)
                       For (b), a window the download doesn't reach is "not calm" for a graduate (its download
                       starts under 75%, so it wasn't) and unknown for the others (shown both ways).
  first sight + exit   first sight with the dead-coin exit of #217 (sell once 30% below the fill for 5 s, 1 s
                       reaction, 2% slippage), against today's rule with the same exit (needs --crashes for the
                       trades after the touch of the coins today's rule bought that never graduated)

Per period: per coin (a skip counts 0), per trade, jackpots bought, the average without the period's biggest
coin, and the chance that the rule beats today's (paired bootstrap of coins).

  python research/jackpot_capture_study.py --forward data/fwd --climbs data/climb_trades --calls data/call_candles \\
      --grad data/calls_all/grad --sol-prices sol_daily.json [--mayhem mayhem.json] [--crashes data/crash_trades]
"""

from __future__ import annotations

import argparse
import bisect
import json
import statistics
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from coin_types_study import check_decision, features  # noqa: E402
from first_sight_study import REACT  # noqa: E402
from entry_rules_study import fill_after, first_in_range  # noqa: E402
from realtime_entry_study import GP, candle_price, coins_touching_85, covers_touch, net  # noqa: E402

TS, WALLET, BUY, SOL, TOK = range(5)
C = 4
PERIODS = ("H1", "H2", "F")
JACKPOT = 2.7          # sold at 2.7x+ the graduation price: ~3x for a buyer at 90%
SMALL_BUY = 0.3
SIGNALS = ("climb_s", "climb_buyers", "climb_avg_buy", "climb_top1", "climb_sell", "bundle", "flippers")
DEAD_PCT, DEAD_S, DEAD_REACT, DEAD_SLIP = 0.30, 5.0, 1.0, 0.02   # the dead-coin exit (#217)


def small(f: dict) -> bool:
    return bool("climb_s" in f and f.get("climb_avg_buy", 1e9) < SMALL_BUY)


def dead_exit(times, prices, t_fill, fill, end) -> float | None:
    """Net % of the dead-coin sale after a fill at `t_fill`, or None if the price never stayed 30% under the fill
    for 5 s before `end` in the data."""
    since = None
    for k in range(bisect.bisect_left(times, t_fill), len(times)):
        t = times[k]
        if t >= end:
            return None
        if prices[k] / fill - 1 <= -DEAD_PCT:
            since = t if since is None else since
            if t - since >= DEAD_S:
                j = bisect.bisect_left(times, t + DEAD_REACT)
                if j >= len(times) or times[j] >= end:
                    return None
                return net(1.0, prices[j] / fill - DEAD_SLIP, False)
        else:
            since = None
    return None


def collect(args) -> tuple[list, dict, dict]:
    """(coins, weights, dropped). A coin: dict with period, graduated, exit multiple, the touch features and
    {rule: net % a trade, or None if the rule doesn't buy it}."""
    may = json.loads(Path(args.mayhem).read_text()) if args.mayhem else {}
    population, downloaded, dropped = defaultdict(int), defaultdict(int), defaultdict(int)
    coins = []
    for period, mint, cs, g, _ in coins_touching_85(args, may):
        key = (period, g is not None)
        population[key] += 1
        cf = Path(args.climbs) / f"{mint}.json"
        if not cf.exists():
            dropped["not downloaded (weighted up)"] += 1
            continue
        data = json.loads(cf.read_text())
        if g is None and not covers_touch(data, cs):
            dropped["never graduated, download misses the crossing (weighted up)"] += 1
            continue
        downloaded[key] += 1
        tr = sorted((x for x in data["trades"] if x[TOK] > 0 and (g is None or x[TS] < g)), key=lambda x: x[TS])
        if not tr:
            dropped["created and graduated at once (no curve trade)"] += 1
            continue
        cover = tr[next((i for i, x in enumerate(tr) if x[SOL] / x[TOK] / GP >= 0.85), 0)][TS] - tr[0][TS]
        xf = Path(args.crashes) / f"{mint}.json" if args.crashes else None
        if g is None and xf is not None and xf.exists():   # the crash after the touch, for the dead-coin exit
            seen = {(round(x[TS]), x[WALLET], round(x[SOL], 6)) for x in tr}
            tr = sorted(tr + [x[:5] for x in json.loads(xf.read_text())["trades"]
                              if x[TOK] > 0 and (round(x[TS]), x[WALLET], round(x[SOL], 6)) not in seen],
                        key=lambda x: x[TS])
        times = [x[TS] for x in tr]
        prices = [x[SOL] / x[TOK] / GP for x in tr]
        i85 = next((i for i, p in enumerate(prices) if p >= 0.85), None)
        if not i85:
            dropped["no crossing in the downloaded trades"] += 1
            continue
        t85 = times[i85]
        ratios = [p / cp for t, p in zip(times, prices) if (cp := candle_price(cs, t))]
        k = statistics.median(ratios) if ratios else 1.0
        exit_px = candle_price(cs, g + 300) if g is not None else candle_price(cs, t85 + 7200) or cs[-1][C]
        if exit_px is None:
            dropped["no price for the sale"] += 1
            continue
        mult = exit_px * k
        f = features(tr, prices, i85, t85, 0)          # what the bot could know at the touch
        skip = small(f)
        res: dict = {}

        end = g if g is not None else t85 + 7200

        def score(rule, t_fill, fill):
            if fill is None or skip:
                res[rule] = res[rule + ("exit",)] = None
                return
            res[rule] = net(fill, mult, g is not None)
            d = dead_exit(times, prices, t_fill, fill, end)
            res[rule + ("exit",)] = res[rule] if d is None else d

        for s in (3, 5, 10, 15):
            dec = check_decision(times, prices, t85, g, check_s=s)
            score(("look", s), dec and dec[0] + REACT, dec and dec[1])
        t = first_in_range(times, prices, t85, g)
        for r in (1, 3, 7):
            score(("first", r), t and t + r, None if t is None else fill_after(times, prices, t, g, r))
        # calm: the lowest price in the W s before the touch (None: the download starts inside the window)
        calm = {w: (min((p for x, p in zip(times, prices) if t85 - w <= x < t85), default=prices[i85 - 1])
                    if cover >= w else None) for w in (10, 20)}
        coins.append({"period": period, "grad": g is not None, "mult": mult if g is not None else 0.0,
                      "f": f, "res": res, "mint": mint, "t85_to_g": None if g is None else g - t85, "calm": calm})
    return coins, {key: population[key] / max(1, downloaded[key]) for key in population}, dict(dropped)


def hybrid(c: dict, sig: str, thr: float, above: bool, r: int):
    """First sight (r s) if the signal holds at the touch, else today's rule. Without the climb's features (its
    download has no trade under 75%) the coin goes to today's rule."""
    v = c["f"].get(sig)
    if v is not None and (v >= thr if above else v <= thr):
        return c["res"][("first", r)]
    return c["res"][("look", 15)]


def calm_rule(c: dict, w: int, x: float, r: int, worst: bool):
    """First sight (r s) if the price stayed at x+ for the w s before the touch, else today's rule; `worst`: a
    never-graduated coin whose download doesn't reach back w s counts as calm."""
    m = c["calm"][w]
    calm = (worst and not c["grad"]) if m is None else m >= x
    return c["res"][("first", r)] if calm else c["res"][("look", 15)]


def per_coin(sel, w, vals) -> float:
    v = np.array([0.0 if x is None else x for x in vals])
    return float((v * w).sum() / w.sum())


def summary(sel: list, weight: dict, p: str, vals: list, base: list, rng) -> str:
    w = np.array([weight[(p, c["grad"])] for c in sel])
    avg = per_coin(sel, w, vals)
    bought = np.array([x is not None for x in vals])
    share = w[bought].sum() / w.sum()
    jack = sum(1 for c, x in zip(sel, vals) if x is not None and c["mult"] >= JACKPOT)
    lost = w[bought & np.array([not c["grad"] for c in sel])].sum() / max(1e-9, w[bought].sum())
    top = max(range(len(sel)), key=lambda i: sel[i]["mult"])
    keep = np.arange(len(sel)) != top
    rest = per_coin(None, w[keep], [vals[i] for i in range(len(sel)) if keep[i]])
    v = np.array([0.0 if x is None else x for x in vals])
    b = np.array([0.0 if x is None else x for x in base])
    idx = rng.integers(0, len(sel), size=(2000, len(sel)))
    diff = ((v[idx] - b[idx]) * w[idx]).sum(1) / w[idx].sum(1)
    return (f"{avg:+6.1f}% a coin, without the top coin {rest:+6.1f}% | bought {share:4.0%} "
            f"({avg / share if share else 0:+5.1f}% a trade, {lost:4.0%} never graduated), jackpots {jack:2d} | "
            f"beats today {(diff > 0).mean():4.0%}")


def pick(coins: list, weight: dict, train: tuple, r: int):
    """The signal, threshold and side that does best per coin on the training periods (each period's own
    average, then the worst of them, so one lucky period can't carry it)."""
    best = None
    for sig in SIGNALS:
        vs = sorted({c["f"][sig] for c in coins if c["period"] in train and sig in c["f"]})
        if len(vs) < 10:
            continue
        for q in np.linspace(0.1, 0.9, 9):
            thr = float(np.quantile(vs, q))
            for above in (True, False):
                score = []
                for p in train:
                    sel = [c for c in coins if c["period"] == p]
                    w = np.array([weight[(p, c["grad"])] for c in sel])
                    score.append(per_coin(sel, w, [hybrid(c, sig, thr, above, r) for c in sel]))
                if best is None or min(score) > best[0]:
                    best = (min(score), sig, thr, above)
    return best


def main() -> None:
    ap = argparse.ArgumentParser()
    for a in ("--forward", "--climbs", "--calls", "--grad", "--sol-prices", "--mayhem", "--crashes"):
        ap.add_argument(a)
    args = ap.parse_args()
    coins, weight, dropped = collect(args)
    rng = np.random.default_rng(3)
    print(f"{len(coins)} coins touched 85% with their trades; left out: "
          + ", ".join(f"{n} {why}" for why, n in sorted(dropped.items(), key=lambda x: -x[1])))

    print("\n1. When do the jackpots graduate, and which entry could have bought them?")
    jp = [c for c in coins if c["mult"] >= JACKPOT]
    gr = [c for c in coins if c["grad"]]
    for name, sel in (("jackpots", jp), ("all graduated", gr)):
        d = sorted(c["t85_to_g"] for c in sel)
        cells = ", ".join(f"<{s} s {sum(x < s for x in d) / len(d):.0%}" for s in (3, 8, 15, 22, 60))
        print(f"  {name} ({len(sel)}): seconds from touching 85% to graduating, median "
              f"{statistics.median(d):.0f}; {cells}")
    for rule in (("look", 15), ("look", 5), ("first", 7), ("first", 3), ("first", 1)):
        n = sum(c["res"][rule] is not None for c in jp)
        print(f"  {rule[0]} {rule[1]} s: buys {n} of {len(jp)} jackpots")

    print("\n2. Each rule per period (never-graduated coins at their real share; a skip counts 0)")
    rules = [("look", 15), ("look", 10), ("look", 5), ("look", 3), ("first", 7), ("first", 3), ("first", 1)]
    for p in PERIODS:
        sel = [c for c in coins if c["period"] == p]
        if not sel:
            continue
        base = [c["res"][("look", 15)] for c in sel]
        print(f"== {p}: {len(sel)} coins, {sum(c['mult'] >= JACKPOT for c in sel)} jackpots")
        for rule in rules:
            label = ("today: look at +15 s" if rule == ("look", 15) else
                     f"look at +{rule[1]} s" if rule[0] == "look" else f"first sight, {rule[1]} s to fill")
            print(f"   {label:26} " + summary(sel, weight, p, [c["res"][rule] for c in sel], base, rng))

    print("\n3. Fast path on the climb's own features: first sight when a signal at the touch says so, else today's "
          "rule (picked on two periods, scored on the third)")
    for r in (7, 3, 1):
        for test in PERIODS:
            train = tuple(p for p in PERIODS if p != test)
            best = pick(coins, weight, train, r)
            if best is None:
                continue
            _, sig, thr, above = best
            sel = [c for c in coins if c["period"] == test]
            base = [c["res"][("look", 15)] for c in sel]
            vals = [hybrid(c, sig, thr, above, r) for c in sel]
            fast = sum(1 for c in sel if (v := c["f"].get(sig)) is not None and (v >= thr if above else v <= thr))
            print(f"   {r} s, test {test:2}: {sig} {'>=' if above else '<='} {thr:.3g} ({fast} of {len(sel)} at first "
                  f"sight): " + summary(sel, weight, test, vals, base, rng))

    print("\n4. Fast path if calm: first sight when the price stayed at X+ for the W s before the touch")
    for worst in (False, True):
        print("   " + ("worst case: never-graduated coins whose download doesn't reach back W s count as calm" if worst
                       else "a window the download doesn't reach counts as not calm"))
        for r in (3, 1):
            for w in (10, 20):
                for x in (0.75, 0.80):
                    cells = []
                    for p in PERIODS:
                        sel = [c for c in coins if c["period"] == p]
                        base = [c["res"][("look", 15)] for c in sel]
                        w_ = np.array([weight[(p, c["grad"])] for c in sel])
                        vals = [calm_rule(c, w, x, r, worst) for c in sel]
                        cells.append(f"{p} {per_coin(sel, w_, vals):+5.1f} (today {per_coin(sel, w_, base):+5.1f})")
                    print(f"     {r} s, W {w} s, X {x:.0%}: " + " | ".join(cells))

    if args.crashes:
        print("\n5. With the dead-coin exit (#217) on both: first sight + exit vs today's rule + exit")
        for p in PERIODS:
            sel = [c for c in coins if c["period"] == p]
            base = [c["res"][("look", 15, "exit")] for c in sel]
            print(f"== {p}")
            for rule in (("look", 15), ("first", 7), ("first", 3), ("first", 1)):
                label = "today + exit" if rule == ("look", 15) else f"first sight {rule[1]} s + exit"
                print(f"   {label:26} " + summary(sel, weight, p, [c["res"][rule + ("exit",)] for c in sel], base, rng))

if __name__ == "__main__":
    main()
