"""Three days of graduations side by side: is the BOOST edge stable or drifting? (Oct 6, Ideas #250)

Both leads found on Oct 4-5 (#247 entry level, #249 let winners run) failed on Oct 5-6. pump.fun's list only
reaches back about a day, so each new download is a fresh, untouched set. This puts the three sets of 1-second
candles (research/boost_cliff_study.py) next to each other, nothing tuned, for every set and every ~6-hour block of it (UTC clock blocks 00/06/12/18 h;
a piece shorter than 2 h is merged into its neighbour, so the same hours of the day line up across sets). Every
price is over the nominal graduation price (memebot.strategy.boost.GRAD_PRICE_SOL), not the last curve close:

  A. the flow: graduations per hour, the share with the buyback, the share of one-buy launches (graduated within
     60 s of creation: no climb to buy), climbed BOOST coins per hour, our rule's coins per hour (and as a share of
     the climbed BOOST coins), the cliff (first second under 0.3x the graduation price after holding 0.6x+; only
     13-16% of climbed BOOST coins have one: how many, their median second, and the share of all climbed BOOST
     coins it hit before 300 s), and the BOOST's footprint (median price at +60 / +150 / +300 s over the
     graduation price, climbed BOOST coins)
  B. our rule's trade at 300 s (research/holdout_check.rule_coins as corrected on Oct 6, checked coin by coin
     below: first sight at 85%+ in the last 90 s, a look 15 s later that buys only at 85-97% of nominal, else
     again every 60 s, the fill 7 s after the look and no later than graduation): mean with a bootstrap 90% CI,
     median, mean without the best 2%, the shares at 2x+ / 3x+ / 10x+, the median fill over the graduation
     price, and how many of these coins fell off the cliff before our sale
     The same trade by UTC hour of the day, all sets pooled (the sets cover different hours: a day-to-day change
     can be a time-of-day one)
  C. each later set minus each earlier one: bootstrap 90% CI of the change in the mean, median and mean without
     the best 2%
  D. a rough after-costs estimate per set: 90% of buys graduate at the set's average, the other 10% lose 88%,
     minus a 6.1% (paper book) or 4.6% (realistic) round trip, the break-even graduation share, and trades a
     day and 10x+ coins a month at that set's pace

Sets after the first keep only coins that graduated after the previous set's last graduation (a later list can
re-include stragglers); a mint is counted once. Gross prices, graduates only; the candles carry no volume, so the
bot's small-buy skip (climbs averaging under 0.3 SOL a buy) is not applied and the rule's coins per hour are an
upper bound. Data: data/cliff (Oct 4-5), data/cliff_oct6 (Oct 5-6), data/cliff_oct7 (Oct 6).

Result (Oct 6 evening, corrected rule, 244 coins over 45 h): the trade fell set by set, mean +25.1% / +9.2% / -0.1%,
median +7.5% / +7.2% / -15.0% (Oct 6 minus Oct 4-5: both 90% CIs exclude 0; no 10x+ coin in any set). Rough
after costs (6.1%, 90% graduating): +7.7% / -6.6% / -15.0%. The buyback's footprint and the cliff's timing did not
move. Our rule's coins fell from 6.3-6.7/h to 2.6/h on Oct 6: fewer climbed BOOST coins (15/h -> 9/h, more one-buy
launches and Mayhem) and fewer of them passing the look (41-45% -> 28%). Oct 6 is mostly 00-12 UTC, the weakest
hours pooled, and 32 coins: one day, possibly a bad market day; worth re-checking on the next set.
(The first version of this study used the old replay: +33% / +24% / +41%, wrong; see holdout_check's docstring.)

  python research/day_compare_study.py --sets data/cliff data/cliff_oct6 data/cliff_oct7
"""

from __future__ import annotations

import argparse
import bisect
import json
import random
import statistics as st
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from holdout_check import BUY_FRAC, FILL_S, LOOK_S, MAX_BUY_FRAC, RETRY_S, rule_coins  # noqa: E402
from memebot.strategy.boost import GRAD_PRICE_SOL  # noqa: E402

SALE_S = 300.0
CLIFF, HELD = 0.3, 0.6
BLOCK_S, MIN_BLOCK_S = 6 * 3600, 2 * 3600
GRAD_SHARE, NONGRAD_LOSS, COSTS = 0.90, -0.88, (0.061, 0.046)
BOOT, SEED = 5000, 1


def coin(d: dict) -> dict | None:
    """One graduate's numbers from its 1-second candles [[t, low, close], ...], every price over the nominal
    graduation price (GRAD_PRICE_SOL). A one-buy launch has no curve candle: it counts as a graduation, with no
    footprint, cliff or trade. The trade is research/holdout_check.rule_coins' (corrected Oct 6): first sight at
    85%+ of nominal in the last 90 s before graduation, a look 15 s later that buys only at 85-97% of nominal
    (else again every 60 s), the fill 7 s after the look and no later than graduation, the sale at +300 s."""
    cs = sorted({c[0]: c for c in d.get("candles") or []}.values())  # early downloads repeated a page
    g = d.get("g")
    if not g:
        return None
    out = {"mint": d["mint"], "g": g, "boost": d.get("boost_mode") != "NONE",
           "climbed": g - d["created_ms"] / 1000 >= 60, "curve": any(c[0] < g for c in cs), "m": {}, "cliff": None,
           "sale": None, "level": None}
    if not out["curve"]:
        return out
    gp = GRAD_PRICE_SOL
    ts = [c[0] for c in cs]

    def at(t):
        i = bisect.bisect_right(ts, t) - 1
        return cs[i][2] if i >= 0 else None
    out["m"] = {s: (at(g + s) or 0) / gp for s in (60, 150, 300)}
    for t, low, c in cs:
        if t < g:
            continue
        if c / gp < CLIFF:
            out["cliff"] = t - g
            break
        if low / gp < HELD and c / gp < HELD:
            break                                   # faded below 0.6x first: no clean cliff
    if out["boost"] and out["climbed"]:
        lo, hi = BUY_FRAC * gp, MAX_BUY_FRAC * gp
        first = next((t for t, _, c in cs if g - 90 <= t < g and c >= lo), None)
        if first is not None:
            look = first + LOOK_S
            while look < g and not lo <= (at(look) or 0) <= hi:
                look += RETRY_S
            te = look + FILL_S
            e, sale = at(te), at(g + SALE_S)
            if look < g and te <= g and e and sale:
                out["sale"], out["level"] = sale / e, e / gp
    return out


def load(folders: list[Path]) -> list[dict]:
    sets, seen, prev_end = [], set(), None
    for folder in folders:
        rows, dropped = [], 0
        for f in sorted(folder.glob("*.json")):
            d = json.loads(f.read_text())
            if d["mint"] in seen or "candles" not in d:
                continue
            r = coin(d)
            if r is None:
                continue
            if prev_end is not None and r["g"] <= prev_end:
                dropped += 1
                continue
            seen.add(d["mint"])
            rows.append(r)
        rows.sort(key=lambda r: r["g"])
        start = prev_end if prev_end is not None else rows[0]["g"]
        sets.append({"name": folder.name, "rows": rows, "start": start, "end": rows[-1]["g"], "dropped": dropped})
        prev_end = rows[-1]["g"]
    return sets


def blocks(start: float, end: float) -> list[tuple[float, float]]:
    edges = [start] + [t for t in range(int(start // BLOCK_S + 1) * BLOCK_S, int(end), BLOCK_S)] + [end]
    out = [[a, b] for a, b in zip(edges, edges[1:])]
    while len(out) > 1 and out[0][1] - out[0][0] < MIN_BLOCK_S:
        a = out.pop(0)[0]
        out[0][0] = a
    while len(out) > 1 and out[-1][1] - out[-1][0] < MIN_BLOCK_S:
        b = out.pop()[1]
        out[-1][1] = b
    return [tuple(x) for x in out]


def boot_ci(xs: list[float], stat=st.mean, rng: random.Random | None = None) -> tuple[float, float]:
    rng = rng or random.Random(SEED)
    v = sorted(stat(rng.choices(xs, k=len(xs))) for _ in range(BOOT))
    return v[int(0.05 * BOOT)], v[int(0.95 * BOOT) - 1]


def trim(xs: list[float]) -> float:
    """The mean without the best 2% (as research/boost_cliff_study.py)."""
    v = sorted(xs)
    return st.mean(v[:max(1, int(len(v) * 0.98))])


def hm(t: float) -> str:
    return time.strftime("%m-%d %H:%M", time.gmtime(t))


def flow_line(label: str, rows: list[dict], hours: float) -> str:
    if not rows:
        return f"   {label:<24}{hours:5.1f} h  no graduates"
    cb = [r for r in rows if r["boost"] and r["climbed"] and r["curve"]]
    rule = [r for r in rows if r["sale"] is not None]
    cl = [r["cliff"] for r in cb if r["cliff"] is not None]
    fp = " / ".join(f"{st.median(r['m'][s] for r in cb):.2f}" for s in (60, 150, 300)) if cb else "-"
    return (f"   {label:<24}{hours:5.1f} h  {len(rows) / hours:5.1f}/h  BOOST {sum(r['boost'] for r in rows) / len(rows):4.0%}"
            f"  one-buy {sum(not r['climbed'] for r in rows) / len(rows):4.0%}  climbed BOOST {len(cb) / hours:4.1f}/h"
            f"  rule {len(rule) / hours:4.1f}/h ({len(rule) / max(1, len(cb)):3.0%})"
            f"  cliff {len(cl):3d}: median {st.median(cl) if cl else float('nan'):4.0f} s, before 300 s "
            f"{sum(c < SALE_S for c in cl) / max(1, len(cb)):4.0%}  footprint {fp}")


def trade_line(label: str, rows: list[dict]) -> str:
    rule = [r for r in rows if r["sale"] is not None]
    if len(rule) < 5:
        return f"   {label:<24}{len(rule)} coins"
    xs = [r["sale"] - 1 for r in rule]
    lo, hi = boot_ci(xs)
    share = lambda m: sum(r["sale"] >= m for r in rule) / len(rule)  # noqa: E731
    early = sum(r["cliff"] is not None and r["cliff"] < SALE_S for r in rule)
    return (f"   {label:<24}{len(rule):4d}  mean {st.mean(xs):+6.1%} [{lo:+6.1%}, {hi:+6.1%}]  median "
            f"{st.median(xs):+6.1%}  w/o best 2% {trim(xs):+6.1%}  2x+ {share(2):4.1%}  3x+ {share(3):4.1%}  "
            f"10x+ {share(10):4.1%}  fill {st.median(r['level'] for r in rule):.3f}  cliff<300 s {early}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--sets", nargs="+", default=["data/cliff", "data/cliff_oct6", "data/cliff_oct7"])
    args = ap.parse_args()
    folders = [Path(x) for x in args.sets]
    sets = load(folders)

    print("== the sets (graduates with 1-second candles; SOL-paired pump.fun coins)")
    for s in sets:
        print(f"   {s['name']:<14} graduated {hm(s['start'])} - {hm(s['end'])} UTC ({(s['end'] - s['start']) / 3600:.1f} h): "
              f"{len(s['rows'])} graduates, {sum(r['sale'] is not None for r in s['rows'])} our rule's coins"
              + (f"; {s['dropped']} dropped (graduated inside the previous set's window)" if s["dropped"] else ""))
    # the trade here must be research/holdout_check.rule_coins' trade (that script runs on the whole folder)
    for folder, s in zip(folders, sets):
        ref = {r["mint"]: round(r["sale"], 9) for r in rule_coins(folder) if r["g"] > s["start"] or s is sets[0]}
        mine = {r["mint"]: round(r["sale"], 9) for r in s["rows"] if r["sale"] is not None}
        print(f"   {s['name']}: {len(mine)} rule coins, " + ("the same coins and trades as holdout_check.rule_coins"
              if ref == mine else f"!! NOT the same as holdout_check.rule_coins ({len(ref)} coins there)"))

    print("\n== A. flow, cliff and footprint per ~6 h UTC block: graduations, BOOST share, one-buy launches, climbed "
          "BOOST coins, our rule's coins (share of climbed BOOST), clean cliffs (count, median, share of climbed BOOST "
          "before 300 s), footprint (median price at +60 / +150 / +300 s over the graduation price, climbed BOOST)")
    for s in sets:
        print(f"  {s['name']}")
        for a, b in blocks(s["start"], s["end"]):
            rows = [r for r in s["rows"] if a <= r["g"] < b or (b == s["end"] and r["g"] == b)]
            print(flow_line(f"{hm(a)}-{hm(b)[6:]}", rows, (b - a) / 3600))
        print(flow_line("whole set", s["rows"], (s["end"] - s["start"]) / 3600))

    print("\n== B. our rule's trade at 300 s, before costs, graduates only: coins, mean [bootstrap 90% CI], median, "
          "mean without the best 2%, shares at 2x+/3x+/10x+, median fill / graduation price, coins whose cliff came "
          "before 300 s")
    for s in sets:
        print(f"  {s['name']}")
        for a, b in blocks(s["start"], s["end"]):
            rows = [r for r in s["rows"] if a <= r["g"] < b or (b == s["end"] and r["g"] == b)]
            print(trade_line(f"{hm(a)}-{hm(b)[6:]}", rows))
        print(trade_line("whole set", s["rows"]))
    allrows = [r for s in sets for r in s["rows"]]
    print(trade_line("all sets pooled", allrows))

    print("  by UTC hour of the graduation, all sets pooled (the sets cover different hours of the day)")
    for h in range(0, 24, 6):
        print(trade_line(f"{h:02d}-{h + 6:02d} h UTC", [r for r in allrows if h <= time.gmtime(r["g"]).tm_hour < h + 6]))

    print(f"\n== C. change between sets in our rule's trade (bootstrap 90% CI, {BOOT} resamples of each set)")
    rng = random.Random(SEED)
    trades = [[r["sale"] - 1 for r in s["rows"] if r["sale"] is not None] for s in sets]
    for i in range(len(sets)):
        for j in range(i + 1, len(sets)):
            a, b = trades[i], trades[j]
            cells = []
            for name, f in (("mean", st.mean), ("median", st.median), ("mean without the best 2%", trim)):
                d = sorted(f(rng.choices(b, k=len(b))) - f(rng.choices(a, k=len(a))) for _ in range(BOOT))
                cells.append(f"{name} {f(b) - f(a):+.1%} [{d[int(0.05 * BOOT)]:+.1%}, {d[int(0.95 * BOOT) - 1]:+.1%}]")
            print(f"   {sets[j]['name']} minus {sets[i]['name']}: " + ", ".join(cells))

    print(f"\n== D. rough estimate after costs and non-graduates: {GRAD_SHARE:.0%} of buys graduate at the set's "
          f"average, the rest at {NONGRAD_LOSS:.0%}, minus the round trip (a trade's return)")
    for s in sets:
        rule = [r for r in s["rows"] if r["sale"] is not None]
        if len(rule) < 5:
            continue
        xs = [r["sale"] - 1 for r in rule]
        m, (lo, hi), tm = st.mean(xs), boot_ci(xs), trim(xs)
        net = lambda x, c: GRAD_SHARE * x + (1 - GRAD_SHARE) * NONGRAD_LOSS - c  # noqa: E731
        hours = (s["end"] - s["start"]) / 3600
        per_day = len(rule) / hours * 24 / GRAD_SHARE
        be = lambda c: (c - NONGRAD_LOSS) / (m - NONGRAD_LOSS)  # noqa: E731  the graduation share at net 0
        cells = [f"at {c:.1%}: {net(m, c):+.1%} [{net(lo, c):+.1%}, {net(hi, c):+.1%}], w/o best 2% {net(tm, c):+.1%}, "
                 + (f"break-even at {be(c):.0%} graduating" if be(c) <= 1 else "no graduation share breaks even")
                 for c in COSTS]
        print(f"   {s['name']:<14} " + "; ".join(cells))
        print(f"   {'':<14} ~{per_day:.0f} buys a day; 10x+ coins at this pace: "
              f"{sum(r['sale'] >= 10 for r in rule) / hours * 24 * 30:.0f} a month ({sum(r['sale'] >= 10 for r in rule)} in the set)")


if __name__ == "__main__":
    main()
