"""The Oct 13 round's leads L1 (hybrid timing), L2 (spike exits), L4 (night) and the edge's health check, on untouched
data, exactly as pre-registered in research/LEADS_OCT13.md (committed 099ea8c before any data; Ideas #310).
L3 (the agent-timed sale, #263) is another script's job.

What is computed (the pre-registration's words in brackets; Ideas #283, #281, #285 define the leads)
  sets     F1  [every coin that graduated in the ~24 h before the download, standard SOL-paired BOOST coins the rule
               can buy (60 s+ on the curve, not Mayhem, not a one-buy launch, SOL quote)]; the rule is the bot's full
               V4 (research/longwin_study.run, den="nominal": the +15 s look, the fill 7 s after it)
           S24 [the 198 graduates of research/runner_study.py] (runner_study.s24(): the home PC's shadow book Sept 25 -
               Oct 2 and the live watches Oct 6-11); L1 only
           OCT the Oct 4-7 reference sets (data/cliff, cliff_oct6, cliff_oct7 with data/longwin, the rule V4 as
               skip_oct_study.bought() / stop_loss_study.october() build it); health check only
           W2  (optional, --w2) the Oct 13 live watch (research/nongrad_study.py), the rule's buys resolved after; the
               earlier watches (every data/nongrad watch started before Oct 13) as a separate pooled line
  baseline [today's exit, the hybrid: at g+30 s sell unless at 1.1x+ the nominal graduation price, else sell at g+300]
           = research/stop_loss_study.exit_of (decision on the g+30 close, filled at the g+32 close; else the g+300
           close). Every result: points of the stake (sale / entry), before costs, a graduate
  L1       [judge at 15 s instead of 30 s (bar 1.1x)]: decision on the g+15 close, filled at the g+17 close.
           Secondary, reported not decided: (20 s, 1.1x), (30 s, 1.2x), (30 s, 1.3x)
  L2       on top of the hybrid, while it still holds the coin: (a) sell at a 1-second close of 5x the entry or more;
           (b) once a close reaches 3x the entry, sell on a close 40% under the highest close since, or at 5x. A
           trigger fills at the close 2 s later, never past the 300 s sale
  L4       the rule's buys filled 00:00-05:59 UTC against the rest: the result a graduate on F1, the graduation share
           on W2. Reported, not decided (its adoption rule needs 10+ new nights)
  stats    the change a graduate against the hybrid, bootstrap 90% interval (coins resampled, 5,000 draws, seed 1)
  verdicts CONFIRMED: mean change above 0 on F1 AND on S24 where measurable, AND the 90% interval of F1 and S24
           pooled above 0. CONSISTENT: above 0 on both, the pooled interval crosses 0. REJECTED: at or below 0 on F1.
           L2 with fewer than 5 coins fired on F1: "not enough coins", whatever the sign
  health   (descriptive) on F1 with today's exit: the result a graduate (mean, median, without the best 2 coins), the
           share 2x+ / 3x+ at the sale, the median price at g+30 and g+300 over the graduation price, the coins a
           day the rule buys; next to the same numbers on OCT with identical code. On W2: the graduation share of
           the rule's buys with a Wilson 95% interval, against the ~85-88% break-even

Readings where the text leaves a choice (each picked as close as possible to the cited Ideas entries and code)
  1. "A graduate" = a buy still held when its coin graduates (stop_loss_study.exit_of's graduated branch,
     nongrad_study's grad). A buy sold on the curve by the 120-min time stop has no post-graduation exit, so it is
     left out of every result (hybrid_exit_study does the same) but counted in "coins a day the rule buys".
  2. OCT uses F1's coin universe: skip_oct_study.bought() also holds 14 one-buy launches, which F1 excludes by its
     definition, so OCT here is the rule's buys among climbed (60 s+) coins; the loader is otherwise lw.selection +
     lw.load and reproduces bought()'s climbed buys coin for coin.
  3. L1's fill and the hybrid's are both 2 s after the decision second; the 300 s sale is the g+300 close (exit_of),
     not g+302 (hybrid_exit_study's scoring); a coin held by both rules changes by 0.
  4. S24: runner_study.s24() as is (a shadow coin without a recorded fill gets the 0.89x entry, its fill time = g).
     Its shadow coins' 1-second prices are right only inside their sec_spans (pages of trades ending at g, g+32,
     g+302), so a coin counts for a cell only when every second that cell and the hybrid read (the look, then the
     fill or g+300) lies inside a span; watch coins are complete. At g+15 only 92 of the 153 shadow coins are
     covered, so L1 on S24 is 137 of 198 coins (the shadow coins whose g+32 page reaches back past g+15: the quieter
     ones). (30 s, 1.2x / 1.3x) read on all 198, (20 s, 1.1x) on 167.
  5. L2 "only while the hybrid still holds the coin (it has passed its 30 s look)": a coin the hybrid sells at
     g+30 is never touched; on a kept coin a sale can be set off by the close of any second from g+31 (the price
     standing then, as the bot reads it every 2 s) to g+298 (whose fill, g+300, is the 300 s sale's own second; a
     later trigger would fill past it). The 3x arming and "the highest close since" are tracked on every close from
     the fill (as the report's spike-exit line, memebot/strategy/boost.py spike_exit_line, and the bot's trailing
     stop do), so a 3x+ close between g and g+30 arms the trail of a coin the hybrid keeps.
  6. L2 and L3 are measured on F1 only ("on F1 and, for L1, on S24"), so their "pooled" interval is F1's own.
  7. A case the verdict rules leave open (above 0 on F1, at or below 0 on S24) is printed as such, not forced.
  8. "The share 2x+ / 3x+ at the sale" = today's exit's sale price / entry; "the median price at g+30 and g+300 over
     the graduation price" = the 1-s close / GRAD_PRICE_SOL (the nominal price, the hybrid's level); "coins a day" =
     the rule's buys / the span of the set's graduations (first to last graduation among all its files, per set,
     the union for OCT); graduates only, as every set here.
  9. Each bootstrap starts its own random.Random(1), so a table is the same whether printed alone or under ALL.
 10. W2 (optional): the rule's buys as research/hours_study.py's W: coins the scan saw, each counted once at its
     earliest 85% crossing, without the small-buy skip (V4 has none; with it shown as an extra line), resolved buys
     only. "Night" is the fill's UTC hour everywhere.

F1's layout (data/fresh_oct13/, not downloaded yet when this was written): top-level <mint>.json coin files in the
October cliff sets' format (mint, symbol, created_ms, g, boost_mode, quote_mint, candles [t, low, close]), and the
30-minute 1-second files longwin_study.load reads ({s1: [[t, o, h, l, c, v]...], s1_from, m1}) either inside the
same file or as <mint>.json in a sub-folder (any sub-folder holding such files; --s1 names others). A coin with no
such file is replayed on its own `candles` and counted on a warning line (the rule can't see a first 85% before
them). Other files (tapes) are ignored.

  python research/leads_validation_study.py --set S24
  python research/leads_validation_study.py --set OCT
  python research/leads_validation_study.py --set F1 --data data/fresh_oct13 [--w2 data/nongrad/watch29]
  python research/leads_validation_study.py --set ALL --data data/fresh_oct13 [--w2 ...]   # everything + verdicts

Checks (Oct 13): the loader reproduces skip_oct_study.bought()'s 258 climbed buys coin for coin (same fill second and
entry); the hybrid here equals stop_loss_study.exit_of on every graduate (asserted); S24's hybrid mean on all 198 is
runner_study's B (+28.4%); the earlier watches give the pre-registration's 55 buys. The F1 path was run on a copy of
data/cliff_oct7 laid out as F1 (cliff files + longwin/ sub-folder): it reproduces OCT's cliff_oct7 column exactly
(a code check, not a result).

Results so far (Oct 13, before F1 exists):
  S24, L1 (change a graduate vs the hybrid, points; bootstrap 90%):
    (15 s, 1.1x) 137 coins  -0.9 [-7.0, +4.4]   (61 shadow coins not readable at g+15)   <- L1
    (20 s, 1.1x) 167 coins  -2.9 [-7.7, +1.0]   (30 s, 1.2x) 198 coins +1.2 [-0.9, +3.3]
    (30 s, 1.3x) 198 coins  +0.3 [-4.2, +4.2]
  OCT health reference (256 graduates of 258 buys, 1.89 days): +17.0% a graduate, median +8.1%, without the best 2
    +13.6%; 2x+ 7.0%, 3x+ 2.0% at the sale; median g+30 1.016x, g+300 0.958x the graduation price; 137 buys a day
    (cliff +25.3% / cliff_oct6 +8.0% / cliff_oct7 +0.7%).
  F1 and the verdicts: pending (python research/leads_validation_study.py --set ALL --data data/fresh_oct13).
  Power note, not a result: on OCT itself (where #281 was found) L2 under the pre-registered window (held coins,
  g+31..g+298) fires on 3 (a) / 4 (b) of 256 graduates, so one day of F1 may well read "not enough coins".
"""

from __future__ import annotations

import argparse
import calendar
import json
import math
import random
import statistics as st
import sys
import time
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "research"))
import longwin_study as lw  # noqa: E402
import nongrad_study as ng  # noqa: E402
import runner_study as rs  # noqa: E402
import stop_loss_study as sl  # noqa: E402  (Path1s, exit_of: the hybrid as the bot runs it)
from memebot.strategy.boost import GRAD_PRICE_SOL, SPIKE_ARM_X, SPIKE_TP_X, SPIKE_TRAIL  # noqa: E402

HYB_S, HYB_X, SALE_S, REACT_S = sl.HYB_S, sl.HYB_X, sl.SALE_S, sl.REACT_S        # 30 s, 1.1x, 300 s, 2 s
L1_MAIN = (15.0, 1.1)
L1_MORE = ((20.0, 1.1), (30.0, 1.2), (30.0, 1.3))                               # reported, not decided
MIN_FIRED = 5                                                                     # L2: fewer fired = not enough coins
NIGHT = (0, 6)                                                                    # 00:00-05:59 UTC, the fill's hour
CLIMB_S = lw.CLIMB_S                                                              # 60 s+ on the curve
BOOT, SEED = 5000, 1
OCT_SETS = tuple(ROOT / s for s in lw.SETS)                                       # cliff, cliff_oct6, cliff_oct7
OCT_S1 = ROOT / "data" / "longwin"
F1_DEFAULT = ROOT / "data" / "fresh_oct13"
SOL_QUOTES = (None, "", lw.SOL_MINT, "So11111111111111111111111111111111111111112")
W2_CUTOFF = calendar.timegm((2026, 10, 13, 0, 0, 0))                              # earlier watches: started before
BREAK_EVEN = "~85-88%"                                                            # research/LIVE_READINESS.md


# ------------------------------------------------------------------------------------------------- helpers

def boot(xs: list[float]) -> tuple[float, float]:
    """Bootstrap 90% interval of the mean (coins resampled), its own seed-1 generator."""
    if len(xs) < 2:
        return math.nan, math.nan
    rng = random.Random(SEED)
    ms = sorted(st.mean(rng.choices(xs, k=len(xs))) for _ in range(BOOT))
    return ms[int(0.05 * BOOT)], ms[int(0.95 * BOOT) - 1]


def is_night(t: float) -> bool:
    return NIGHT[0] <= time.gmtime(t).tm_hour < NIGHT[1]


def mean(xs) -> float:
    xs = list(xs)
    return st.mean(xs) if xs else math.nan


def med(xs) -> float:
    xs = list(xs)
    return st.median(xs) if xs else math.nan


def without_best(xs, k: int = 2) -> float:
    xs = sorted(xs)
    return st.mean(xs[:-k]) if len(xs) > k else math.nan


def pct(x: float, d: int = 1) -> str:
    return "n/a" if x is None or math.isnan(x) else f"{x:+.{d}%}"


def pts(x: float) -> str:
    return "n/a" if x is None or math.isnan(x) else f"{x:+.1f}"


def utc(t: float) -> str:
    return time.strftime("%m-%d %H:%M", time.gmtime(t))


def hybrid(path: sl.Path1s, g: float, at_s: float, hold_x: float) -> tuple[float, float | None, bool]:
    """(sale time, sale price, sold at the look?) of a graduate under the hybrid (at_s, hold_x): exit_of's graduated
    branch with its two numbers as parameters."""
    seen = path.at(g + at_s)
    if seen is not None and seen < hold_x * GRAD_PRICE_SOL:
        t = g + at_s + REACT_S
        return t, path.at(t), True
    t = g + SALE_S
    return t, path.at(t), False


def readable(tr: dict, times) -> bool:
    """Is the 1-second price right at every one of these times? (complete candles: always; S24's shadow coins: only
    inside a span of pages that hold every trade)"""
    spans = tr.get("spans")
    return spans is None or all(any(a <= t <= b for a, b in spans) for t in times)


# ------------------------------------------------------------------------------------------------- the sets

def _thlc(rows: list) -> list[tuple]:
    """1-second rows as longwin's Coin wants them, (t, high, low, close): cliff files keep [t, low, close] (the close
    stands in for the high, as lw.old_coin), longwin files [t, open, high, low, close, volume]."""
    out = []
    for r in rows:
        if len(r) == 3:
            out.append((r[0], r[2], r[1], r[2]))
        elif len(r) == 4:
            out.append((r[0], r[1], r[2], r[3]))
        else:
            out.append((r[0], r[2], r[3], r[4]))
    return out


def load_set(folders: list[Path], s1_dirs: list[Path]) -> tuple[list[lw.Coin], Counter, dict]:
    """lw.selection + lw.load, generalised to F1's layout: every top-level coin file of each folder, the universe
    filter (SOL quote, a buyback, not Mayhem, 60 s+ on the curve), its 30-minute 1-second file from the same file,
    the s1 folders or a sub-folder (else its own candles, counted). Returns (coins, why left out, {set: [g...]})."""
    old, drop, gs = {}, Counter(), {}
    subdirs: dict[Path, list[Path]] = {}
    for folder in folders:
        subdirs[folder] = sorted(x for x in folder.iterdir() if x.is_dir())
        gs[folder.name] = []
        for f in sorted(folder.glob("*.json")):
            try:
                d = json.loads(f.read_text())
            except ValueError:
                drop["unreadable file"] += 1
                continue
            if not isinstance(d, dict) or not d.get("mint") or not d.get("g"):
                drop["not a coin file"] += 1
                continue
            gs[folder.name].append(float(d["g"]))
            created = d["created_ms"] / 1000 if d.get("created_ms") else d.get("created")
            if created is None:
                drop["no creation time"] += 1
            elif (d.get("quote_mint") or None) not in SOL_QUOTES:
                drop["not SOL-quoted"] += 1
            elif d.get("boost_mode") == "NONE" or ng._mayhem(d):
                drop["no buyback (Mayhem)"] += 1
            elif d["g"] - created < CLIMB_S:
                drop["one-buy launch"] += 1
            else:
                old[d["mint"]] = (folder, d, created)
    coins = []
    for m, (folder, d, created) in old.items():
        src = d if d.get("s1") else None
        for sd in ([] if src else s1_dirs + subdirs[folder]):
            f = sd / f"{m}.json"
            if f.exists():
                x = json.loads(f.read_text())
                if isinstance(x, dict) and x.get("s1"):
                    src = x
                    break
        if src is not None:
            cs = sorted({r[0]: r for r in src["s1"]}.values())
            s1_from, m1 = src.get("s1_from", cs[0][0]), src.get("m1") or []
        elif d.get("candles"):
            cs = sorted({r[0]: r for r in d["candles"]}.values())
            s1_from, m1 = (created if cs[0][0] <= created + 2 else cs[0][0]), []
            drop["(kept) no 30-min 1-s file: replayed on its own candles"] += 1
        else:
            drop["no 1-second candles"] += 1
            continue
        coins.append(lw.Coin({"mint": m, "set": folder.name, "g": d["g"], "created": created, "candles": _thlc(cs),
                              "s1_from": s1_from, "m1": m1, "symbol": d.get("symbol")}))
        coins[-1].symbol = d.get("symbol")
    return coins, drop, gs


def rule_trades(coins: list[lw.Coin]) -> tuple[list[dict], Counter]:
    """The rule's buys (V4 at the nominal price) as trades: {mint, sym, set, g, fill_t, entry, path, spans,
    time_stop}; and why the other coins weren't bought."""
    out, why = [], Counter()
    for c in coins:
        r = lw.run(c, den="nominal")
        if not r["trade"]:
            why[r["why"]] += 1
            continue
        entry = c.at(r["fill_t"])
        out.append({"mint": c.mint, "sym": c.symbol or c.mint[:6], "set": c.set, "g": c.g, "fill_t": r["fill_t"],
                    "entry": entry, "path": sl.Path1s([(x[0], x[2], x[3]) for x in c.cs]), "spans": None,
                    "time_stop": bool(r.get("time_stop")), "src": c.set})
    return out, why


def graduates(trades: list[dict]) -> list[dict]:
    """Held when the coin graduated (exit_of's graduated branch); checks the hybrid here against exit_of itself."""
    out = []
    for t in trades:
        te, pe, grad = sl.exit_of(t["path"], t["g"], t["fill_t"])
        if not grad or pe is None or not t["entry"]:
            continue
        th, ph, sold = hybrid(t["path"], t["g"], HYB_S, HYB_X)
        assert (te, pe) == (th, ph), t["mint"]
        out.append({**t, "base_t": th, "base_p": ph, "base_sold": sold, "ret": ph / t["entry"] - 1})
    return out


def set_from_folders(folders: list[Path], s1_dirs: list[Path], label: str) -> dict:
    coins, drop, gs = load_set(folders, s1_dirs)
    trades, why = rule_trades(coins)
    grads = graduates(trades)
    spans = sorted((min(v), max(v)) for v in gs.values() if v)
    merged: list[list[float]] = []     # the union of the sets' graduation spans
    for a, b in spans:
        if merged and a <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], b)
        else:
            merged.append([a, b])
    days = sum(b - a for a, b in merged) / 86400
    set_days = {k: (max(v) - min(v)) / 86400 if v else None for k, v in gs.items()}
    n_files = sum(len(v) for v in gs.values())
    print(f"\n{label}: {n_files} coin files ({', '.join(f'{k} {len(v)}' for k, v in gs.items())}); graduations "
          + ", ".join(f"{utc(a)}-{utc(b)}" for a, b in spans) + f" UTC ({days:.2f} days)")
    print(f"   left out before the rule: {dict(drop)}")
    print(f"   {len(coins)} coins replayed, the rule (V4, nominal) buys {len(trades)}; not bought: "
          + ", ".join(f"{k} {n}" for k, n in why.most_common()))
    if why.get("uncovered"):
        print(f"   !! {why['uncovered']} coins touched 85% before their 1-second candles start (not timed: no trade)")
    if drop.get("(kept) no 30-min 1-s file: replayed on its own candles"):
        print("   !! some coins had no 30-minute 1-second file: the rule sees only their own candles (a first 85% "
              "or the trigger before them is invisible); treat this set's buys with care")
    ts = sum(t["time_stop"] for t in trades)
    print(f"   graduates (held at graduation): {len(grads)}; sold on the curve by the 120-min time stop: {ts}")
    return {"label": label, "trades": trades, "grads": grads, "days": days, "sets": list(gs), "set_days": set_days}


def s24_set() -> dict:
    """runner_study.s24() as is, with each coin's sec_spans and source (shadow / watch) from its file."""
    trades = rs.s24()
    out = []
    for t in trades:
        d = json.loads((rs.RUNNER / f"{t['mint']}.json").read_text())
        src = d.get("source")
        spans = None if src == "watch" else [tuple(x) for x in (d.get("sec_spans") or [])]
        out.append({**t, "sym": t.get("sym") or t["mint"][:6], "path": t["path1s"], "spans": spans, "src": src,
                    "set": "S24", "time_stop": False})
    grads = graduates(out)
    print(f"   S24: {len(grads)} graduates ({sum(t['src'] == 'shadow' for t in grads)} shadow book, "
          f"{sum(t['src'] == 'watch' for t in grads)} live watch; "
          f"{sum(t['src'] == 'shadow' and t['entry'] == rs.DEFAULT_ENTRY_FRAC * GRAD_PRICE_SOL for t in grads)} "
          f"with the 0.89x entry)")
    return {"label": "S24", "trades": out, "grads": grads, "days": None, "sets": ["S24"]}


# ------------------------------------------------------------------------------------------------- L1

def l1_rows(grads: list[dict], at_s: float, hold_x: float) -> tuple[list[dict], Counter]:
    rows, drop = [], Counter()
    for t in grads:
        path, g, e = t["path"], t["g"], t["entry"]
        tv, pv, sold = hybrid(path, g, at_s, hold_x)
        if not readable(t, (g + HYB_S, t["base_t"], g + at_s, tv)):
            drop[t["src"]] += 1
            continue
        rows.append({"t": t, "d": (pv - t["base_p"]) / e * 100, "var": pv / e - 1, "sold": sold,
                     "flip": sold != t["base_sold"]})
    return rows, drop


def l1_table(s: dict) -> dict:
    """L1 on one set: every cell's change a graduate vs the hybrid. Returns {cell: [changes]}."""
    print(f"\n== L1 hybrid timing on {s['label']}: change a graduate vs the hybrid (30 s, 1.1x), points of the stake")
    print(f"   {'cell':<14}{'n':>5}{'hybrid':>9}{'cell':>9}{'change':>9}{'median':>8}  {'90% interval':<17}"
          f"{'sold early':>11}{'(hybrid)':>9}{'held/sold flips':>16}")
    out = {}
    for cell in (L1_MAIN,) + L1_MORE:
        rows, drop = l1_rows(s["grads"], *cell)
        out[cell] = [r["d"] for r in rows]
        if not rows:
            print(f"   ({cell[0]:.0f} s, {cell[1]:g}x): no readable coin")
            continue
        d = out[cell]
        lo, hi = boot(d)
        tag = "L1" if cell == L1_MAIN else "secondary"
        print(f"   {f'({cell[0]:.0f} s, {cell[1]:g}x)':<14}{len(rows):>5}{mean(r['t']['ret'] for r in rows) * 100:>+9.1f}"
              f"{mean(r['var'] for r in rows) * 100:>+9.1f}{mean(d):>+9.1f}{med(d):>+8.1f}  [{lo:+6.1f}, {hi:+6.1f}]"
              f"{mean(r['sold'] for r in rows):>11.0%}{mean(r['t']['base_sold'] for r in rows):>9.0%}"
              f"{sum(r['flip'] for r in rows):>16}   {tag}"
              + (f"   (left out, price not readable: {dict(drop)})" if drop else ""))
        if s["label"] == "S24":
            by = {k: [r["d"] for r in rows if r["t"]["src"] == k] for k in ("shadow", "watch")}
            print(f"   {'':<14}(extra) by source: shadow book {len(by['shadow'])} coins {pts(mean(by['shadow']))}, "
                  f"live watch {len(by['watch'])} coins {pts(mean(by['watch']))}")
    print("   (hybrid / cell: mean trade, sale / entry - 1, in points; change: cell minus hybrid, coins held by both "
          "count 0; flips: coins one rule holds to 300 s and the other sells at its look)")
    return out


# ------------------------------------------------------------------------------------------------- L2

def spike_rows(grads: list[dict]) -> dict[str, list[dict]]:
    """L2 (a) take profit at SPIKE_TP_X, (b) armed at SPIKE_ARM_X, SPIKE_TRAIL under the high or SPIKE_TP_X: per
    graduate the change vs the hybrid and the trigger (None if it didn't fire)."""
    out = {"a": [], "b": []}
    last = int(SALE_S - REACT_S)                       # a trigger at g+298 fills at g+300, the sale's own second
    for t in grads:
        path, g, e = t["path"], t["g"], t["entry"]
        if t["base_sold"]:                             # the hybrid sold it at its look: never touched
            for k in out:
                out[k].append({"t": t, "d": 0.0, "hit": None})
            continue
        high = max((r[2] for r in path.rows if t["fill_t"] <= r[0] <= g + HYB_S), default=0.0)
        hit = {"a": None, "b": None}
        for k in range(int(HYB_S) + 1, last + 1):
            p = path.at(g + k)
            if p is None:
                continue
            high = max(high, p)
            if hit["a"] is None and p >= SPIKE_TP_X * e:
                hit["a"] = g + k
            if hit["b"] is None and (p >= SPIKE_TP_X * e or (high >= SPIKE_ARM_X * e and p <= high * (1 - SPIKE_TRAIL))):
                hit["b"] = (g + k, high)
            if hit["a"] is not None and hit["b"] is not None:
                break
        for k in out:
            h = hit[k]
            ht = h if k == "a" or h is None else h[0]
            if ht is None:
                out[k].append({"t": t, "d": 0.0, "hit": None})
                continue
            fill = path.at(ht + REACT_S)
            out[k].append({"t": t, "d": (fill - t["base_p"]) / e * 100, "hit": ht, "fill": fill / e,
                           "high": (h[1] / e) if k == "b" else None})
    return out


def l2_table(s: dict) -> dict:
    res = spike_rows(s["grads"])
    print(f"\n== L2 spike exits on {s['label']}, on top of the hybrid: change a graduate vs the hybrid, points of the "
          f"stake ({len(s['grads'])} graduates, {sum(not t['base_sold'] for t in s['grads'])} held past the look)")
    names = {"a": f"(a) sell at a close of {SPIKE_TP_X:g}x the entry",
             "b": f"(b) once {SPIKE_ARM_X:g}x, sell {SPIKE_TRAIL:.0%} under the high, or at {SPIKE_TP_X:g}x"}
    out = {}
    for k, rows in res.items():
        d = [r["d"] for r in rows]
        fired = [r for r in rows if r["hit"] is not None]
        lo, hi = boot(d)
        out[k] = {"d": d, "fired": len(fired)}
        print(f"   {names[k]:<52} fired on {len(fired):>3}: mean {pts(mean(d))} [90% {pts(lo)}, {pts(hi)}], "
              f"median {pts(med(d))}; on the fired coins {pts(mean(r['d'] for r in fired))} each"
              + ("   (fewer than 5 fired: not enough coins)" if len(fired) < MIN_FIRED else ""))
        for r in sorted(fired, key=lambda r: r["hit"] - r["t"]["g"]):
            t = r["t"]
            print(f"      {t['sym'][:12]:<12} {t['set']:<12} trigger g+{r['hit'] - t['g']:.0f} s"
                  + (f" (high {r['high']:.2f}x)" if r.get("high") else "")
                  + f", sold at {r['fill']:.2f}x the entry; the hybrid's 300 s sale {t['base_p'] / t['entry']:.2f}x: "
                  f"{r['d']:+.0f} points")
    return out


# ------------------------------------------------------------------------------------------------- L4, health

def l4_f1(s: dict) -> None:
    n = [t["ret"] for t in s["grads"] if is_night(t["fill_t"])]
    r = [t["ret"] for t in s["grads"] if not is_night(t["fill_t"])]
    nights = sorted({time.strftime("%m-%d", time.gmtime(t["fill_t"])) for t in s["grads"] if is_night(t["fill_t"])})
    print(f"\n== L4 night on {s['label']} (reported, not decided): the result a graduate with today's exit, by the "
          f"fill's UTC hour")
    print(f"   00:00-05:59  {len(n):>4} graduates: mean {pct(mean(n))}, median {pct(med(n))}  (nights: "
          f"{', '.join(nights) or 'none'})")
    print(f"   06:00-23:59  {len(r):>4} graduates: mean {pct(mean(r))}, median {pct(med(r))}")
    print(f"   night minus rest: {pct(mean(n) - mean(r)) if n and r else 'n/a'} (means), "
          f"{pct(med(n) - med(r)) if n and r else 'n/a'} (medians). Adoption needs 10+ new nights (#285): not decided")


def health_cols(s: dict) -> list[tuple[str, dict]]:
    """A set's health-check column, and for OCT one more for each of its sets."""
    if s["label"] != "OCT":
        return [(s["label"], s)]
    cols = [("OCT all", s)]
    for name in s["sets"]:
        cols.append((name, {"label": name, "trades": [t for t in s["trades"] if t["set"] == name],
                            "grads": [t for t in s["grads"] if t["set"] == name], "days": s["set_days"][name]}))
    return cols


def health_table(cols: list[tuple[str, dict]]) -> None:
    print("\n== health check (descriptive, no verdict): today's exit (the hybrid), graduates the rule buys, before "
          "costs")
    rows = [("rule's buys", lambda s: f"{len(s['trades'])}"),
            ("days of graduations", lambda s: f"{s['days']:.2f}" if s["days"] else "n/a"),
            ("buys a day", lambda s: f"{len(s['trades']) / s['days']:.0f}" if s["days"] else "n/a"),
            ("graduates (held)", lambda s: f"{len(s['grads'])}"),
            ("mean a graduate", lambda s: pct(mean(t["ret"] for t in s["grads"]))),
            ("median", lambda s: pct(med(t["ret"] for t in s["grads"]))),
            ("mean w/o best 2", lambda s: pct(without_best([t["ret"] for t in s["grads"]]))),
            ("2x+ at the sale", lambda s: f"{mean(t['ret'] >= 1 for t in s['grads']):.1%}"),
            ("3x+ at the sale", lambda s: f"{mean(t['ret'] >= 2 for t in s['grads']):.1%}"),
            ("median g+30 / grad", lambda s: f"{med(t['path'].at(t['g'] + 30) / GRAD_PRICE_SOL for t in s['grads']):.3f}x"),
            ("median g+300 / grad", lambda s: f"{med(t['path'].at(t['g'] + 300) / GRAD_PRICE_SOL for t in s['grads']):.3f}x"),
            ("sold at g+32", lambda s: f"{mean(t['base_sold'] for t in s['grads']):.0%}")]
    print("   " + " " * 22 + "".join(f"{name:>13}" for name, _ in cols))
    for i, (label, f) in enumerate(rows):
        cells = [f(s) if s["grads"] or i < 3 else "n/a" for _, s in cols]
        print(f"   {label:<22}" + "".join(f"{x:>13}" for x in cells))
    print("   (2x+ / 3x+: today's sale at 2x / 3x the entry or more; g+30 / g+300: the 1-s close over the nominal "
          "graduation price; buys a day: graduates only, the sets hold no never-graduates)")


# ------------------------------------------------------------------------------------------------- W2

def watch_buys(outs: list[Path]) -> list[dict]:
    """The rule's buys on the watches the scan saw (research/hours_study.py's W): each coin once at its earliest 85%
    crossing, every buy (no small-buy skip), resolved or not."""
    rows = []
    for out in outs:
        _meta, start, end = ng.window(out)
        for f in sorted((out / "coins").glob("*.json")):
            rows.append(ng.replay(json.loads(f.read_text()), start, end) | {"watch": out.name})
    inside = [r for r in rows if r.get("t85") and r["why"] != "first at 85% outside the watch"]
    first: dict[str, dict] = {}
    for r in sorted(inside, key=lambda r: r["t85"]):
        first.setdefault(r["mint"], r)
    return [r for r in first.values() if r["why"] == "bought" and r["source"] == "scan"]


def share_line(label: str, buys: list[dict]) -> str:
    done = [r for r in buys if not r.get("pending")]
    if not done:
        return f"   {label}: no resolved buy ({len(buys)} bought, not resolved yet)"
    k = sum(bool(r["grad"]) for r in done)
    lo, hi = ng.wilson(k, len(done))
    return (f"   {label}: {k} of {len(done)} graduated while held, {k / len(done):.1%} [Wilson 95% {lo:.1%}, {hi:.1%}]"
            + (f" ({len(buys) - len(done)} more not resolved yet)" if len(buys) > len(done) else ""))


def w2_section(w2: list[Path]) -> None:
    missing = [p for p in w2 if not (p / "watch.json").exists()]
    if missing:
        print(f"\n== W2: no watch.json in {', '.join(map(str, missing))} (the watch still running?): skipped")
        return
    buys = watch_buys(w2)
    base = ROOT / "data" / "nongrad"
    names = {p.resolve() for p in w2}
    earlier_dirs = [x for x in [base] + sorted(base.glob("watch*"))
                    if (x / "watch.json").exists() and x.resolve() not in names
                    and json.loads((x / "watch.json").read_text())["start"] < W2_CUTOFF]
    earlier = watch_buys(earlier_dirs)
    starts = [ng.window(p) for p in w2]
    print(f"\n== W2 live watch ({', '.join(str(p) for p in w2)}; "
          + ", ".join(f"{utc(a)}-{utc(b)}" for _, a, b in starts) + " UTC): graduation share of the rule's buys")
    print(share_line("W2, every buy (the rule, no small-buy skip)", buys))
    print(f"   against the {BREAK_EVEN} break-even (research/LIVE_READINESS.md)")
    print(share_line("W2 with the small-buy skip (extra, the bot's setting)", [r for r in buys if not r["small_climb"]]))
    print("\n== L4 night on W2 (reported, not decided): graduation share by the fill's UTC hour")
    print(share_line("00:00-05:59", [r for r in buys if is_night(r["fill_ts"])]))
    print(share_line("06:00-23:59", [r for r in buys if not is_night(r["fill_ts"])]))
    both = watch_buys(earlier_dirs + list(w2))           # each coin once across the two
    print(f"\n   separate line, pooled with the {sum(not r.get('pending') for r in earlier)} earlier watch buys "
          f"({len(earlier_dirs)} watches before Oct 13):")
    print(share_line("W2 + earlier, every buy", both))
    print(share_line("W2 + earlier, 00:00-05:59", [r for r in both if is_night(r["fill_ts"])]))
    print(share_line("W2 + earlier, 06:00-23:59", [r for r in both if not is_night(r["fill_ts"])]))


# ------------------------------------------------------------------------------------------------- verdicts

def verdicts(f1: dict, s24: dict | None, l1_f1: dict, l1_s24: dict | None, l2: dict) -> None:
    print("\n== VERDICTS (pre-registered rules, research/LEADS_OCT13.md)")
    for cell in (L1_MAIN,) + L1_MORE:
        a = l1_f1.get(cell) or []
        b = (l1_s24 or {}).get(cell) or []
        ma, mb = mean(a), mean(b) if b else None
        lo, hi = boot(a + b)
        if not a:
            v = "no F1 coins"
        elif ma <= 0:
            v = "REJECTED (at or below 0 on F1)"
        elif mb is not None and mb <= 0:
            v = "INCONCLUSIVE, keep measuring (above 0 on F1, at or below 0 on S24: the Oct 13 amendment, made before F1)"
        elif lo > 0:
            v = "CONFIRMED (switch on in paper)"
        else:
            v = "CONSISTENT (keep measuring)"
        tag = "L1" if cell == L1_MAIN else "L1 secondary, reported not decided; the rule would say"
        print(f"   {tag} ({cell[0]:.0f} s, {cell[1]:g}x): F1 {pts(ma)} ({len(a)} coins), S24 "
              f"{pts(mb) if mb is not None else 'n/a'} ({len(b)} coins), pooled {pts(mean(a + b))} "
              f"[90% {pts(lo)}, {pts(hi)}]: {v}")
    for k, name in (("a", "L2 (a) 5x take-profit"), ("b", "L2 (b) 3x-armed 40% trail or 5x")):
        d, fired = l2[k]["d"], l2[k]["fired"]
        lo, hi = boot(d)
        if fired < MIN_FIRED:
            v = f"NOT ENOUGH COINS ({fired} fired on F1, fewer than {MIN_FIRED})"
        elif mean(d) <= 0:
            v = "REJECTED (at or below 0 on F1)"
        elif lo > 0:
            v = "CONFIRMED (switch on in paper)"
        else:
            v = "CONSISTENT (keep measuring)"
        print(f"   {name}: F1 {pts(mean(d))} [90% {pts(lo)}, {pts(hi)}], {fired} fired (F1 only, so F1's interval is "
              f"the pooled one): {v}")
    print("   L3 agent-timed sale: another script (F1's tapes)")
    print("   L4 night: reported, not decided (needs 10+ new nights)")


# ------------------------------------------------------------------------------------------------- main

def oct_set() -> dict:
    s = set_from_folders(list(OCT_SETS), [OCT_S1], "OCT  Oct 4-7 reference sets (data/cliff, cliff_oct6, cliff_oct7)")
    s["label"] = "OCT"
    return s


def f1_set(data: Path, s1: list[Path]) -> dict | None:
    if not data.is_dir() or not any(data.glob("*.json")):
        print(f"\nF1: no coin files in {data} (not downloaded yet?)")
        return None
    s = set_from_folders([data], s1, f"F1  fresh graduates ({data})")
    s["label"] = "F1"
    return s


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--set", choices=("S24", "OCT", "F1", "ALL"), required=True)
    ap.add_argument("--data", type=Path, default=F1_DEFAULT, help="F1's folder (default data/fresh_oct13)")
    ap.add_argument("--s1", type=Path, nargs="*", default=[], help="extra folders holding F1's 30-min 1-s files")
    ap.add_argument("--w2", type=Path, nargs="*", default=[], help="the Oct 13 watch folder(s) (nongrad_study)")
    args = ap.parse_args()

    if args.set == "S24":
        l1_table(s24_set())
        return
    if args.set == "OCT":
        health_table(health_cols(oct_set()))
        return
    f1 = f1_set(args.data, args.s1)
    if args.set == "F1":
        if f1 is None:
            sys.exit(1)
        l1_table(f1)
        l2_table(f1)
        l4_f1(f1)
        if args.w2:
            w2_section(args.w2)
        oc = oct_set()
        health_table([("F1", f1), ("OCT all", oc)])
        return
    # ALL
    s24 = s24_set()
    l1_s = l1_table(s24)
    oc = oct_set()
    if f1 is None:
        health_table(health_cols(oc))
        if args.w2:
            w2_section(args.w2)
        print("\n== VERDICTS: none yet, F1 is not loaded")
        return
    l1_f = l1_table(f1)
    l2 = l2_table(f1)
    l4_f1(f1)
    if args.w2:
        w2_section(args.w2)
    health_table([("F1", f1)] + health_cols(oc))
    verdicts(f1, s24, l1_f, l1_s, l2)


if __name__ == "__main__":
    main()
