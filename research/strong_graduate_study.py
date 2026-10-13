"""L6 of research/LEAD_L6_OCT13.md: buy the graduates already strong at 30 s, sell into the buyback at 300 s (#313)

THE TEST (pre-registered Oct 13 in research/LEAD_L6_OCT13.md, commit f2b4d17, before any of this was computed)
- Universe: every graduate the scanner could trade (SOL-quoted, with the buyback, not Mayhem, 60 s+ on the curve:
  research/leads_validation_study.load_set's filter), bought by the curve rule or not.
- L6: if the 1-s close at g+30 is 1.1x+ the nominal graduation price, buy at the 1-s close at g+32, sell at the 1-s
  close at g+300. 3.0% costs a round trip.
- B (primary, fresh): F1, Oct 12 (data/fresh_oct13). C (fresh): postgrad_fresh's 90 study coins, Oct 9-10. A: the
  Oct 4-7 sets (the hybrid's 30 s / 1.1x were chosen there, as a hold rule).
- PROMISING if the mean after costs is above 0 on B with its 90% interval above 0 and above 0 on A and C; NO if at or
  below 0 on B; else WEAK.

  python research/strong_graduate_study.py
"""

from __future__ import annotations

import json
import statistics as st
import sys
import time
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "research"))
import agent_sale_validation as av  # noqa: E402
import leads_validation_study as lvs  # noqa: E402
import longwin_study as lw  # noqa: E402
import nongrad_study as ng  # noqa: E402
import stop_loss_study as sl  # noqa: E402
from memebot.strategy.boost import GRAD_PRICE_SOL  # noqa: E402

AT_S, ENTRY_S, EXIT_S, BAR = 30.0, 32.0, 300.0, 1.1
COST = 0.030                         # a round trip, as a fraction of the stake
AGENT_SALE = 0.0126                  # L3's measured lift of the 300 s sale timed to the agent (% of the sale)
F1 = ROOT / "data/fresh_oct13"
PG = ROOT / "data/postgrad_fresh"


def rows_of(items: list[tuple[str, float, sl.Path1s, bool]], bar: float = BAR) -> list[dict]:
    """(mint, g, 1-s path, bought by the curve rule) -> L6's trades."""
    out = []
    for mint, g, path, by_rule in items:
        p30 = path.at(g + AT_S)
        if p30 is None or p30 < bar * GRAD_PRICE_SOL:
            continue
        pin, pout = path.at(g + ENTRY_S), path.at(g + EXIT_S)
        if not pin or not pout:
            continue
        out.append({"mint": mint, "g": g, "by_rule": by_rule, "gross": pout / pin - 1,
                    "ret": pout / pin - 1 - COST, "ret_agent": pout * (1 + AGENT_SALE) / pin - 1 - COST,
                    "x30": p30 / GRAD_PRICE_SOL})
    return out


def from_coins(coins: list[lw.Coin]) -> list[tuple]:
    out = []
    for c in coins:
        by_rule = bool(lw.run(c, den="nominal")["trade"])
        out.append((c.mint, c.g, sl.Path1s([(x[0], x[2], x[3]) for x in c.cs]), by_rule))
    return out


def postgrad() -> tuple[list[tuple], float]:
    out, gs = [], []
    for f in sorted(PG.glob("*.json")):
        d = json.loads(f.read_text())
        if not d.get("study") or not d.get("candles"):
            continue
        created = d["created_ms"] / 1000
        if (d.get("quote_mint") or None) not in lvs.SOL_QUOTES or d.get("boost_mode") == "NONE" or ng._mayhem(d) \
                or d["g"] - created < lvs.CLIMB_S:
            continue
        cs = sorted({r[0]: r for r in d["candles"]}.values())
        out.append((d["mint"], d["g"], sl.Path1s([(r[0], r[1], r[2]) for r in cs]), False))
        gs.append(d["g"])
    return out, (max(gs) - min(gs)) / 86400 if gs else 0.0


def line(label: str, rows: list[dict], days: float | None, key: str = "ret") -> tuple | None:
    if not rows:
        print(f"   {label}: no trades")
        return None
    xs = [100 * r[key] for r in rows]
    m = av.boot90(xs)
    top = sorted(xs, reverse=True)[max(1, round(0.02 * len(xs))):]
    per_day = f", {len(rows) / days:.0f} a day" if days else ""
    print(f"   {label}: {len(rows)} trades{per_day}; after costs mean {av.fmt(m)}%, median {st.median(xs):+.1f}%, "
          f"above 0 {sum(x > 0 for x in xs) / len(xs):.0%}, without the best 2% {st.mean(top):+.1f}%")
    return m


def run_set(name: str, items: list[tuple], days: float) -> tuple | None:
    print(f"\n== {name}: {len(items)} graduates in the universe ({days:.2f} days)")
    rows = rows_of(items)
    print(f"   at 1.1x+ at g+30: {len(rows)} ({len(rows) / max(1, len(items)):.0%}); median at g+30 "
          f"{st.median(r['x30'] for r in rows) if rows else float('nan'):.2f}x")
    m = line("L6 as pre-registered", rows, days)
    print("   reported, not decided:")
    line("not bought by the curve rule (the trades L6 adds)", [r for r in rows if not r["by_rule"]], days)
    line("the sale timed to the agent's buy (+1.26% of the sale)", rows, days, "ret_agent")
    for bar in (1.2, 1.3):
        line(f"bar {bar}x", rows_of(items, bar), days)
    by_day = defaultdict(list)
    for r in rows:
        by_day[time.strftime("%m-%d", time.gmtime(r["g"]))].append(100 * r["ret"])
    print("   by day (UTC): " + ", ".join(f"{d} {st.mean(v):+.1f}% ({len(v)})" for d, v in sorted(by_day.items())))
    return m


def main() -> None:
    print("L6: buy at g+32 when the 1-s close at g+30 is 1.1x+ the graduation price, sell at g+300; 3.0% costs; "
          "bootstrap 90% (5,000, seed 1)")
    f1_coins, _, f1_gs = lvs.load_set([F1], [F1 / "longwin"])
    gs = [g for v in f1_gs.values() for g in v]
    mb = run_set("B, F1 (Oct 12)", from_coins(f1_coins), (max(gs) - min(gs)) / 86400)
    pg_items, pg_days = postgrad()
    mc = run_set("C, postgrad_fresh (Oct 9-10)", pg_items, pg_days)
    oct_coins, _, oct_gs = lvs.load_set(list(lvs.OCT_SETS), [lvs.OCT_S1])
    spans = [(min(v), max(v)) for v in oct_gs.values() if v]
    ma = run_set("A, Oct 4-7", from_coins(oct_coins), sum(b - a for a, b in spans) / 86400)
    if mb is None or mb[0] <= 0:
        v = "NO (at or below 0 on B)"
    elif mb[1] > 0 and ma and ma[0] > 0 and mc and mc[0] > 0:
        v = "PROMISING (build it as a shadow line, no trading)"
    else:
        v = "WEAK (record, nothing to build)"
    print(f"\nL6 VERDICT (as pre-registered): {v}")


if __name__ == "__main__":
    main()
