"""What kinds of coin does the check rule buy, and does any kind win or lose for sure? (Sept 29)

The bot buys a coin 15 s after first seeing it at 85% of the graduation price if it is still there (or at a
later minute check), holds it with no stop and sells 300 s after graduation (or after 2 hours on the curve).
Its profit comes from rare coins that 5-15x after graduating; most trades lose a little and coins that never
graduate lose ~90%. This asks whether the trades before the buy (research/fast_grads_download.py saves every
trade from ~75% of the graduation price on) tell the kinds apart. At the moment the bot decides:

  climb_s          seconds from the last trade under 75% to the first at 85% (how fast the last stretch went)
  climb_buyers     distinct wallets that bought on that stretch
  climb_top1       share of that stretch's buying done by its biggest buyer (%)
  climb_sell       share of that stretch's SOL volume that was selling (%)
  climb_avg_buy    average buy on that stretch (SOL)
  bundle           most distinct wallets buying in the same second on that stretch (bundled buys)
  flippers         share of the stretch's wallets that bought and also sold before the decision (%)
  last60_buyers    distinct buyers in the minute before the decision
  last60_net       buying minus selling in the minute before the decision (SOL)
  wait_move        price at the decision against the first price at 85% (%)
  wait_peak        highest price between first sight and the decision (% of the graduation price)
  late             1 if the +15 s look failed and a later minute check bought
  hour             hour of the decision (UTC; Ideas #197)

Part 1 splits each feature into thirds per period and counts it only if it points the same way in all three
periods. Part 2 sorts coins into named types by how they climbed. Part 3 tests every one-feature skip rule
out of sample: the threshold is picked on two periods and scored on the third. Never-graduated coins are
weighted to their real share (the download fetched them all first); returns are per trade.

  python research/coin_types_study.py --forward data/fwd --climbs data/climb_trades --calls data/call_candles \\
      --grad data/calls_all/grad --sol-prices sol_daily.json [--mayhem mayhem.json]
"""

from __future__ import annotations

import argparse
import bisect
import json
import statistics
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from entry_rules_study import fill_after, first_in_range, price_at  # noqa: E402
from first_sight_study import CAP, REACT  # noqa: E402
from realtime_entry_study import GP, candle_price, coins_touching_85, covers_touch, net  # noqa: E402

TS, WALLET, BUY, SOL, TOK = range(5)
C = 4
CHECK_S = 15.0
PERIODS = ("H1", "H2", "F")


def check_decision(times, prices, t85, g, check_s=CHECK_S):
    """(decision time, fill) under the check rule, or None if it never buys."""
    t = first_in_range(times, prices, t85, g)
    if t is None:
        return None
    m = t + check_s
    while (g is None or m < g) and m <= t + 3600 and m <= times[-1]:
        p = price_at(times, prices, m)
        if p >= 0.85:
            if p > CAP:
                return None
            f = fill_after(times, prices, m, g, REACT)
            return (m, f, m > t + check_s) if f else None
        m += 60
    return None


def features(tr, prices, t85, t_dec, late) -> dict:
    i85 = bisect.bisect_left([x[TS] for x in tr], t85)
    below = [i for i in range(i85) if prices[i] < 0.75]
    f: dict = {"late": float(late), "hour": datetime.fromtimestamp(t_dec, timezone.utc).hour}
    if below:
        s = below[-1]
        stretch = tr[s + 1:i85 + 1]
        buys = [x for x in stretch if x[BUY]]
        by_wallet = Counter()
        for x in buys:
            by_wallet[x[WALLET]] += x[SOL]
        vol = sum(x[SOL] for x in stretch)
        per_sec = defaultdict(set)
        for x in buys:
            per_sec[x[TS]].add(x[WALLET])
        wallets = {x[WALLET] for x in stretch}
        after = [x for x in tr if x[TS] < t_dec]
        sold = {x[WALLET] for x in after if not x[BUY]}
        bought = {x[WALLET] for x in after if x[BUY]}
        f.update({
            "climb_s": t85 - tr[s][TS],
            "climb_buyers": float(len(by_wallet)),
            "climb_top1": max(by_wallet.values()) / sum(by_wallet.values()) * 100 if by_wallet else 100.0,
            "climb_sell": sum(x[SOL] for x in stretch if not x[BUY]) / vol * 100 if vol else 0.0,
            "climb_avg_buy": sum(by_wallet.values()) / len(buys) if buys else 0.0,
            "bundle": float(max((len(v) for v in per_sec.values()), default=0)),
            "flippers": len(wallets & sold & bought) / len(wallets) * 100 if wallets else 0.0,
        })
    last = [x for x in tr if t_dec - 60 <= x[TS] < t_dec]
    first_px = prices[i85]
    wait = [p for x, p in zip(tr, prices) if t85 <= x[TS] <= t_dec]
    f.update({
        "last60_buyers": float(len({x[WALLET] for x in last if x[BUY]})),
        "last60_net": sum(x[SOL] if x[BUY] else -x[SOL] for x in last),
        "wait_move": (price_at([x[TS] for x in tr], prices, t_dec) / first_px - 1) * 100,
        "wait_peak": max(wait, default=first_px) * 100,
    })
    return f


def collect(args) -> tuple[list, dict, dict]:
    """(rows, weights, dropped): per coin the check rule buys, (period, graduated, net % a trade, features)."""
    may = json.loads(Path(args.mayhem).read_text()) if args.mayhem else {}
    population, downloaded, dropped = defaultdict(int), defaultdict(int), defaultdict(int)
    rows = []
    for period, mint, cs, g, _ in coins_touching_85(args, may):
        key = (period, g is not None)
        population[key] += 1
        cf = Path(args.climbs) / f"{mint}.json"
        if not cf.exists():
            dropped["not downloaded yet (weighted up)"] += 1
            continue
        data = json.loads(cf.read_text())
        if g is None and not covers_touch(data, cs):
            dropped["never graduated, download misses the crossing (weighted up)"] += 1
            continue
        downloaded[key] += 1
        tr = [x for x in data["trades"] if x[TOK] > 0 and (g is None or x[TS] < g)]
        tr.sort(key=lambda x: x[TS])
        if not tr:
            dropped["created and graduated at once"] += 1
            continue
        times = [x[TS] for x in tr]
        prices = [x[SOL] / x[TOK] / GP for x in tr]
        i85 = next((i for i, p in enumerate(prices) if p >= 0.85), None)
        if not i85:
            dropped["no crossing in the downloaded trades"] += 1
            continue
        t85 = times[i85]
        dec = check_decision(times, prices, t85, g)
        if dec is None:
            dropped["the check rule never buys it (counts 0)"] += 1
            continue
        t_dec, fill, late = dec
        ratios = [p / cp for t, p in zip(times, prices) if (cp := candle_price(cs, t))]
        k = statistics.median(ratios) if ratios else 1.0
        exit_px = candle_price(cs, g + 300) if g is not None else candle_price(cs, t85 + 7200) or cs[-1][C]
        if exit_px is None:
            dropped["no price for the sale"] += 1
            continue
        rows.append((period, g is not None, net(fill, exit_px * k, g is not None),
                     features(tr, prices, t85, t_dec, late), mint))
    return rows, {key: population[key] / max(1, downloaded[key]) for key in population}, dict(dropped)


def stats(sel, weight, period) -> tuple[float, float, float, float]:
    """(avg % a trade, graduated share, jackpots 3x+ per 100, avg without the best coin), weighted."""
    if not sel:
        return float("nan"), float("nan"), float("nan"), float("nan")
    w = [weight[(period, r[1])] for r in sel]
    tot = sum(w)
    avg = sum(r[2] * x for r, x in zip(sel, w)) / tot
    grad = sum(x for r, x in zip(sel, w) if r[1]) / tot
    jack = sum(x for r, x in zip(sel, w) if r[2] >= 200) / tot * 100
    best = max(range(len(sel)), key=lambda i: sel[i][2])
    rest = (avg * tot - sel[best][2] * w[best]) / (tot - w[best]) if tot > w[best] else float("nan")
    return avg, grad, jack, rest


def feature_keys(rows) -> list[str]:
    return sorted({k for r in rows for k in r[3]})


def thirds(rows, weight) -> None:
    print("\n== Part 1: each feature in thirds (low third | high third), per period: graduated share, avg a trade")
    for key in feature_keys(rows):
        cells, signs, gsigns = [], [], []
        for p in PERIODS:
            sel = sorted((r for r in rows if r[0] == p and key in r[3]), key=lambda r: r[3][key])
            if len(sel) < 15:
                continue
            n = len(sel) // 3
            lo, hi = sel[:n], sel[-n:]
            a_lo, g_lo, _, r_lo = stats(lo, weight, p)
            a_hi, g_hi, _, r_hi = stats(hi, weight, p)
            signs.append((r_hi > r_lo) - (r_hi < r_lo))
            gsigns.append((g_hi > g_lo) - (g_hi < g_lo))
            cells.append(f"{p} <={lo[-1][3][key]:.3g}: {g_lo:.0%} {a_lo:+.0f}% | >={hi[0][3][key]:.3g}: {g_hi:.0%} {a_hi:+.0f}%")
        flag = ("RET+GRAD" if len(set(signs)) == len(set(gsigns)) == 1 else "RET" if len(set(signs)) == 1
                else "GRAD" if len(set(gsigns)) == 1 else "") if len(signs) == 3 else ""
        print(f"  {key:14} {flag:9}" + "  ||  ".join(cells))
    print("  (a flag means the high third beat the low third the same way in all three periods: on the average"
          " without each third's best coin (RET) and/or on graduation (GRAD))")


def coin_type(f: dict) -> str:
    if "climb_s" not in f:
        return "slow climb (started below the download)"
    if f["climb_top1"] >= 40:
        return "one wallet pushed it"
    if f["bundle"] >= 4:
        return "bundled push (4+ wallets in one second)"
    if f["climb_s"] <= 60:
        return "rocket (75->85% within a minute)"
    if f["climb_s"] >= 900:
        return "slow grind (15+ min from 75% to 85%)"
    if f["climb_buyers"] >= 40:
        return "crowd climb (40+ buyers)"
    return "ordinary climb"


def types(rows, weight) -> None:
    print("\n== Part 2: coin types (first matching type wins), per period: share of trades, graduated, avg a trade,"
          " 3x+ per 100, avg without its best coin")
    names = sorted({coin_type(r[3]) for r in rows})
    for name in names:
        cells = []
        for p in PERIODS:
            allp = [r for r in rows if r[0] == p]
            sel = [r for r in allp if coin_type(r[3]) == name]
            share = sum(weight[(p, r[1])] for r in sel) / max(1e-9, sum(weight[(p, r[1])] for r in allp))
            a, g, j, rest = stats(sel, weight, p)
            cells.append(f"{p} {len(sel):3d} ({share:3.0%}) grad {g:4.0%} {a:+5.0f}% jp {j:3.0f} rest {rest:+5.0f}%")
        print(f"  {name:42} " + " | ".join(cells))
    for p in PERIODS:
        a, g, j, rest = stats([r for r in rows if r[0] == p], weight, p)
        print(f"  all {p}: {sum(r[0] == p for r in rows)} trades, graduated {g:.0%}, {a:+.1f}% a trade, "
              f"{j:.1f} jackpots per 100, {rest:+.1f}% without the best coin")


def skip_rules(rows, weight) -> None:
    """Out of sample: for each feature and side, pick the cut (tercile edges of the two training periods) that
    helps most there, then score it on the held-out period."""
    print("\n== Part 3: one-feature skip rules, picked on two periods and scored on the third (change in avg a trade,"
          " all coins counted, skips count 0; and without the period's best coin)")
    keys = feature_keys(rows)

    def gain(sel, p, key, cut, side):
        w = [weight[(p, r[1])] for r in sel]
        tot = sum(w)
        keep = [(r, x) for r, x in zip(sel, w) if key in r[3] and not ((r[3][key] > cut) if side > 0 else (r[3][key] < cut))]
        base = sum(r[2] * x for r, x in zip(sel, w)) / tot
        new = sum(r[2] * x for r, x in keep) / tot
        return new - base

    def robust_gain(sel, p, key, cut, side):
        best = max(sel, key=lambda r: r[2])
        return gain([r for r in sel if r is not best], p, key, cut, side)

    for key in keys:
        cells = []
        for test in PERIODS:
            train = [p for p in PERIODS if p != test]
            vals = sorted(r[3][key] for r in rows if r[0] in train and key in r[3])
            if len(vals) < 30:
                continue
            cuts = sorted({vals[len(vals) // 3], vals[2 * len(vals) // 3], vals[len(vals) // 6], vals[5 * len(vals) // 6]})
            best, best_g = None, 0.0
            for cut in cuts:
                for side in (1, -1):
                    g = sum(robust_gain([r for r in rows if r[0] == p], p, key, cut, side) for p in train)
                    if g > best_g:
                        best, best_g = (cut, side), g
            if best is None:
                cells.append(f"{test}: no helpful cut")
                continue
            sel = [r for r in rows if r[0] == test]
            cut, side = best
            cells.append(f"{test}: skip {'>' if side > 0 else '<'}{cut:.3g} -> {gain(sel, test, key, cut, side):+5.1f} "
                         f"(w/o best {robust_gain(sel, test, key, cut, side):+5.1f})")
        print(f"  {key:14} " + " | ".join(cells))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--forward", required=True)
    ap.add_argument("--climbs", required=True)
    ap.add_argument("--calls")
    ap.add_argument("--grad")
    ap.add_argument("--sol-prices")
    ap.add_argument("--mayhem")
    ap.add_argument("--dump", help="write the per-coin rows as JSON lines here")
    args = ap.parse_args()
    rows, weight, dropped = collect(args)
    print(f"{len(rows)} coins bought by the check rule; left out: " + ", ".join(
        f"{n} {why}" for why, n in sorted(dropped.items(), key=lambda x: -x[1])))
    if args.dump:
        with open(args.dump, "w") as fh:
            for r in rows:
                fh.write(json.dumps({"period": r[0], "graduated": r[1], "ret": r[2], "mint": r[4], **r[3]}) + "\n")
    thirds(rows, weight)
    types(rows, weight)
    skip_rules(rows, weight)


if __name__ == "__main__":
    main()
