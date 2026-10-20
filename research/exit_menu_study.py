"""Sell fast for a high win rate, or hold the big ones? Every simple selling rule on the same coins (Oct 20, the user's
question: "should we hold big coins or just spam quick sells for like a 99% win rate")

EXPLORATORY: a menu, not a test. Nothing here changes what the bot does; a rule that looks better would need its own
pre-registered check on coins nobody has looked at (research/STATUS.md). Earlier answers this pulls together: selling
on the curve before graduation (#176: the median turns positive, the average falls 8-12 points), holding past 300 s
(#177: worse from 420 s on), letting 2x+ coins run (#249: +9 points in sample, -2.8 out of sample), spike exits
(#281), stops (#217, #266, stop_loss_study.py), laggard exits (#306, laggard_exit_study.py).

SETS (1-second prices; the bot's full buy rule, research/longwin_study.run V4, filled 7 s after the look)
  O    Oct 4-6 graduates the rule buys (research/skip_oct_study.bought), candles to g+310 s: graduates only
  F13  Oct 12-13 graduates the rule buys (data/fresh_oct13), the same way: graduates only
  W    the live watches of Oct 6-11 (research/nongrad_study.py), the rule's buys INCLUDING the coins that never
       graduated, candles to g+900 s or ~4 h after first sight. Few coins (54, 9 never graduated): a sanity check
RULES (a decision on a 1-second close, filled at the price 2 s later, as the bot reacts; NOW is the bot today: sell
at g+30 unless 1.1x+ the graduation price, else g+300; still on the curve 2 h after the buy, sold then)
  NOW, FIXED g+T (T = 5 ... 300; 600 and 900 on W), TP x% (sell everything the first time a close is x% over our
  fill, curve or pool, else NOW), CURVE TP x% (the same, only before graduation), HALF TP x% (half at x%, the rest
  NOW), HALF g+30 (half at g+30, the rest at g+300), HOLD 2x (NOW, but a coin at 2x+ our fill at g+300 is held to
  g+900 and sold then or on a 30% drop from its high; W only)
COSTS: audited, as a real trade would pay (SideCosts.realistic at 0.07 SOL: ~3% a round trip); a second sale pays
  its own network fee. WIN = a trade that makes money after costs. BLEND: the graduates' mean (O and F13 pooled) x
  85% + the never-graduates' mean (W's 9) x 15%, the home PC's graduation share (P, Oct 2-16: 84-85%).

  python research/exit_menu_study.py

RESULTS (Oct 20, rerun after the fourth review the same day: decisions on the price known when made, every sale
filled 2 s after its decision (today's held sale used to fill at g+300 sharp, the others at +2 s), "hold 2x" decided
on the price known at g+300, and the watches' never-graduates ending where their prices were fetched; net after ~3%
costs; "vs NOW" = points a graduate against the bot's rule, O and F13 pooled, 90% interval; BLEND as above; NOW: O
+11.4% a trade at 60% wins, F13 +21.9% at 60%, never-graduates -68.6%, BLEND +1.8)
  QUICK SELLS RAISE THE WIN RATE, NOT THE PROFIT. Take profit +2%: 55% wins, BLEND -1.1 (a +2% sale is a loss after
    3% costs); +5%: 73% wins, +0.1; +10%: 78% wins, +2.9; +20%: 66%, +3.2; on the curve only +5% / +10%: +1.1 / +3.7.
    vs NOW on graduates: -11.6 / -8.8 / -3.4 / -0.5. They save part of the never-graduates (-22% to -57% instead of
    -69%: most tick up a few % after our buy first) and give up more on the graduates' BOOST sale. No rule reaches 90%:
    the never-graduates that fall from the moment we buy, and the fees, keep it near 80% at best.
  HOLDING LONGER LOSES: sell at g+600 / g+890 (W) -45 / -60 points a graduate vs NOW; hold 2x+ coins to g+900 (W)
    -11.4 [-23.3, -1.1]. The buyback's lift is over by ~5 minutes (#177, #249 agree).
  SELLING SOONER: NO CLEAR DIFFERENCE. g+5 / g+15 s +1.3 [-3.7, +6.1] / +2.0 [-2.8, +6.7] a graduate vs NOW, win rate
    75-79% vs 60%, median +11.6 / +14.6% vs +4.0% on O. The intervals sit across 0 both ways (the fourth review: "as
    good" claimed more than they show), and NOW keeps the rare runners (W's NOW +12.7% a trade vs +4.8% at g+15 rests on
    one +394% coin). g+60 to g+300: worse (-1.6 to -3.9).
  SELLING IN PARTS lands between the two rules it mixes (half at +20%: -0.4; half at g+30 / half at g+300: -1.4).
  The never-graduates (-69% each, ~15% of buys: ~-10 points a trade) are what no selling rule fixes. The BLEND's own
  uncertainty is wider than the graduates' paired interval shown: its never-graduate side rests on 9 coins.
  Already measured on our own coins: the report's exit-timing line (ShadowBook.exit_timing_line) prices 15 and 30 s
  and both hybrids against the 300 s sale on the home PC's 1-second paths. Nothing changes in the bot.
"""

from __future__ import annotations

import random
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import longwin_study as lw  # noqa: E402
import stop_loss_study as sl  # noqa: E402
from memebot.config import Config  # noqa: E402
from memebot.risk.costs import CostModel  # noqa: E402
from memebot.strategy.boost import SideCosts  # noqa: E402

REACT = sl.REACT_S
W_AFTER_S = 900.0   # the watches fetched graduates to g+900 (research/nongrad_study.py)
GRAD_SHARE = 0.85
COSTS = SideCosts.realistic(CostModel(Config().execution), 0.07)


def fresh_oct13() -> list[dict]:
    _, old = lw.selection([str(ROOT / "data/fresh_oct13")])
    out = []
    for c in lw.load(ROOT / "data/fresh_oct13/longwin", old):
        r = lw.run(c, den="nominal")
        entry = c.at(r["fill_t"]) if r.get("trade") else None
        if not entry:
            continue
        path = sl.Path1s([(x[0], x[2], x[3]) for x in c.cs])
        t_exit, p_exit, grad = sl.exit_of(path, c.g, r["fill_t"])
        if p_exit is None:
            continue
        out.append({"path": path, "entry": entry, "fill_t": r["fill_t"], "g": c.g, "exit_t": t_exit,
                    "grad": grad, "seen_from": max(r["fill_t"], c.s1_from), "end": c.g + lw.AFTER_S})
    return out


def net(t: dict, sales: list[tuple[float, float, bool]]) -> float:
    """Net % of the stake after costs: `sales` = [(fraction of the tokens, price, on the curve)]."""
    c = COSTS
    back = sum(f * (1 - c.buy_pct / 100) * p / t["entry"] * (1 - (c.sell_curve_pct if curve else c.sell_amm_pct) / 100)
               for f, p, curve in sales)
    return (back - c.fixed_pct / 100 - c.extra_sell_pct / 100 * (len(sales) - 1) - 1) * 100


def known(path, x: float) -> float | None:
    """The price known at time x: the last 1-second close whose second was over by then (fourth review, Oct 20:
    Path1s.at reads a second's close at its start, up to a second early)."""
    i = lw.bisect.bisect_right(path.ts, x - 1) - 1
    return path.rows[i][2] if i >= 0 else None


def redo_exit(t: dict) -> dict:
    """Today's exit with the same clock as every rule here (fourth review, Oct 20): the g+30 call on the price known
    then, and every sale filling REACT after its decision (the held sale was at g+300 sharp, the alternatives at
    g+302). Sets exit_t (the decision), exit_px (the fill) and held (kept past g+30)."""
    path, g = t["path"], t["g"]
    if t["grad"]:
        seen = known(path, g + sl.HYB_S)
        held = not (seen is not None and seen < sl.HYB_X * lw.GRAD_PRICE_SOL)
        dec = g + sl.SALE_S if held else g + sl.HYB_S
    else:
        held, dec = False, t["fill_t"] + sl.TIME_STOP_S
    covered = dec + REACT <= t.get("end", float("inf"))
    return dict(t, exit_t=dec, held=held, exit_px=path.at(dec + REACT) if covered else None)


def now_sale(t: dict) -> tuple[float, float, bool]:
    return t["exit_t"], t["exit_px"], not t["grad"]


def first_cross(t: dict, level: float, until: float, curve_only: bool) -> tuple[float, float, bool] | None:
    """The first 1-s close at `level`+ after the fill (before graduation only, with curve_only), filled 2 s later."""
    path, start = t["path"], t.get("seen_from", t["fill_t"]) + 1
    stop = min(until, t["g"]) if curve_only and t["g"] else until
    i = lw.bisect.bisect_left(path.ts, start)
    for r in path.rows[i:]:
        if r[0] >= stop:
            return None
        if r[2] >= level:   # its close is known when its second is over; the sale fills REACT later
            fill = r[0] + 1 + REACT
            if fill > t.get("end", float("inf")):
                return None
            return fill, path.at(fill), not (t["g"] and fill >= t["g"])
    return None


def rule(t: dict, name: str, x: float = 0.0) -> float | None:
    path, g = t["path"], t["g"]
    if name == "NOW":
        _, p, curve = now_sale(t)
        return None if p is None else net(t, [(1.0, p, curve)])
    if name == "FIXED":
        if not t["grad"]:
            return rule(t, "NOW")
        if g + x + REACT > t.get("end", float("inf")):
            return None
        return net(t, [(1.0, path.at(g + x + REACT), False)])
    if name in ("TP", "CURVE TP", "HALF TP"):
        hit = first_cross(t, t["entry"] * (1 + x / 100), t["exit_t"], name == "CURVE TP")
        if hit is None:
            return rule(t, "NOW")
        _, p, curve = hit
        if name == "HALF TP":
            _, p2, curve2 = now_sale(t)
            return None if p2 is None else net(t, [(0.5, p, curve), (0.5, p2, curve2)])
        return net(t, [(1.0, p, curve)])
    if name == "HALF g+30":
        if not t["grad"]:
            return rule(t, "NOW")
        if g + 300 + REACT > t.get("end", float("inf")):
            return None
        return net(t, [(0.5, path.at(g + 30 + REACT), False), (0.5, path.at(g + 300 + REACT), False)])
    if name == "HOLD 2x":
        if not t["grad"] or not t["held"]:
            return rule(t, "NOW")
        last = g + 900 - REACT              # its last sale fills at g+900, where the watches' prices end
        if t.get("end", float("inf")) < last + REACT:
            return None
        p300 = known(path, g + 300)          # decided on what is known at the moment of today's sale
        if p300 is None or p300 < 2 * t["entry"]:
            return rule(t, "NOW")
        hi, i = p300, lw.bisect.bisect_left(path.ts, g + 300)
        for r in path.rows[i:]:
            if r[0] + 1 > last:
                break
            hi = max(hi, r[2])
            if r[2] < 0.7 * hi:          # known when its second is over, sold REACT later
                return net(t, [(1.0, path.at(r[0] + 1 + REACT), False)])
        return net(t, [(1.0, path.at(last + REACT), False)])
    raise KeyError(name)


MENU = ([("NOW", 0)] + [("FIXED", s) for s in (5, 15, 30, 60, 120, 180, 300, 600, 890)]
        + [("TP", x) for x in (2, 5, 10, 20, 50, 100, 200)] + [("CURVE TP", x) for x in (2, 5, 10)]
        + [("HALF TP", x) for x in (20, 100)] + [("HALF g+30", 0), ("HOLD 2x", 0)])


def label(name: str, x: float) -> str:
    return {"NOW": "NOW (the bot today)", "FIXED": f"sell at g+{x:g}s" + (" (W only)" if x > 310 else ""), "TP": f"take profit +{x:g}%",
            "CURVE TP": f"curve take profit +{x:g}%", "HALF TP": f"half at +{x:g}%, rest NOW",
            "HALF g+30": "half at g+30, half at g+300", "HOLD 2x": "hold 2x+ coins to g+900 (W only)"}[name]


def summary(rets: list[float]) -> str:
    if not rets:
        return "n/a"
    s = sorted(rets)
    cut = max(1, len(s) // 50)
    return (f"{len(s):3d} {sum(r > 0 for r in s) / len(s):4.0%} {st.mean(s):+7.1f} {st.median(s):+7.1f} "
            f"{st.mean(s[:-cut]):+7.1f}")


def boot(xs: list[float], n: int = 2000, seed: int = 3) -> tuple[float, float]:
    """A 90% interval of the mean (trades resampled)."""
    if len(xs) < 5:
        return float("nan"), float("nan")
    rng = random.Random(seed)
    ms = sorted(st.mean(rng.choice(xs) for _ in xs) for _ in range(n))
    return ms[int(0.05 * n)], ms[int(0.95 * n) - 1]


def main() -> None:
    # where each set's prices were fetched to (a pool price stands until the next trade, so the last trade isn't it)
    # the watches' never-graduates end where their prices were fetched to (fourth review: infinity hid missing data)
    sets = {"O": [redo_exit(dict(t, end=t["g"] + lw.AFTER_S)) for t in sl.october()],
            "F13": [redo_exit(t) for t in fresh_oct13()],
            "W": [redo_exit(dict(t, end=t["g"] + W_AFTER_S if t["g"] else t["t1"])) for t in sl.watches()]}
    grads = sets["O"] + sets["F13"]
    never = [t for t in sets["W"] if not t["grad"]]
    print(f"O {len(sets['O'])} graduates, F13 {len(sets['F13'])} graduates, W {len(sets['W'])} buys "
          f"({len(never)} never graduated); costs {COSTS.round_trip_pct:.1f}% a round trip")
    print("columns per set: trades, win rate, mean %, median %, mean without the best 2% (net, after costs)")
    print(f"{'rule':30s} | {'O graduates':30s} | {'F13 graduates':30s} | {'W all buys':30s} | "
          f"never-grads | BLEND")
    for name, x in MENU:
        cols, means = [], {}
        for k in ("O", "F13", "W"):
            rets = [r for r in (rule(t, name, x) for t in sets[k]) if r is not None]
            cols.append(summary(rets) if k == "W" or not (name == "HOLD 2x" or (name == "FIXED" and x > lw.AFTER_S))
                        else "(prices end at g+310 s)")
            means[k] = rets
        w_only = name == "HOLD 2x" or (name == "FIXED" and x > lw.AFTER_S)   # past O's and F13's prices
        pool = [t for t in sets["W"] if t["grad"]] if w_only else grads
        ng = [r for r in (rule(t, name, x) for t in never) if r is not None]
        gr = [r for r in (rule(t, name, x) for t in pool) if r is not None]
        blend = (GRAD_SHARE * st.mean(gr) + (1 - GRAD_SHARE) * st.mean(ng)) if gr and ng else float("nan")
        win = (GRAD_SHARE * sum(r > 0 for r in gr) / len(gr) + (1 - GRAD_SHARE) * sum(r > 0 for r in ng) / len(ng)
               if gr and ng else float("nan"))
        diff = [a - b for a, b in ((rule(t, name, x), rule(t, "NOW")) for t in pool) if a is not None and b is not None]
        lo, hi = boot(diff)
        print(f"{label(name, x):30s} | {cols[0]:30s} | {cols[1]:30s} | {cols[2]:30s} | "
              f"{st.mean(ng) if ng else float('nan'):+7.1f} | {blend:+6.1f} ({win:.0%} win) | graduates vs NOW "
              f"{st.mean(diff) if diff else float('nan'):+5.1f} [{lo:+.1f}, {hi:+.1f}]")


if __name__ == "__main__":
    main()
