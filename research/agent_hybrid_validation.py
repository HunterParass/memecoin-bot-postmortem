"""L5 of research/LEAD_L5_OCT13.md: the hybrid's 30 s sale timed to the buyback agent's buy (Ideas #312)

THE TEST (pre-registered Oct 13 in research/LEAD_L5_OCT13.md, commit ae68ab9, before the g+28..g+46 trades existed)
- L5: a coin the hybrid sells (its 1-s close at g+30 under 1.1x the nominal graduation price) is sold instead at the
  first buy of the buyback agent at or after g+30 s, filled at the first pool trade 2 s or more after it, at the
  latest at g+42 s. Against: the hybrid's sale, the 1-s close at g+32 (research/stop_loss_study.exit_of).
- Pricing, the agent and the statistics as L3 (research/agent_sale_validation.py: margin_study's pool, rebuilt from
  the buy that completes the curve; a 0.053 SOL stake; points of the stake a graduate, coins the hybrid holds count
  0; bootstrap 90%, 5,000, seed 1).
- B, primary: F1 (data/fresh_oct13), the rule's graduates the hybrid sells, tapes g-2..g+31 (on disk) joined with
  g+28..g+46 (this script's download, data/fresh_oct13/tapes_l5). The pool is rebuilt from its start; the block-time
  clock is fitted with the set's pooled seconds a slot and each tape's own intercept (a 48 s tape, as L3's windows).
- A, secondary: #263's 55 tapes (every trade g-120..g+450), the coins the hybrid sells; margin_study's rebuild.
- Verdicts: CONFIRMED if the mean a graduate is above 0 on B and on A and the pooled interval is above 0; CONSISTENT
  if above 0 on both and the pooled interval crosses 0; INCONCLUSIVE if above 0 on B and at or below 0 on A;
  REJECTED if at or below 0 on B.

  python research/agent_hybrid_validation.py download [--rate 0.4]   # g+28..g+46 for F1's hybrid-sold coins
  python research/agent_hybrid_validation.py analyse                  # the pre-registered table
"""

from __future__ import annotations

import argparse
import asyncio
import bisect
import json
import statistics as st
import sys
from collections import Counter
from dataclasses import asdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "research"))
import agent_sale_validation as av  # noqa: E402
import flow_study as fs  # noqa: E402
import longwin_study as lw  # noqa: E402
import margin_study as ms  # noqa: E402
import stop_loss_study as sl  # noqa: E402
from memebot.data.pumpfun import PumpSwapApi  # noqa: E402
from memebot.strategy.boost import GRAD_PRICE_SOL  # noqa: E402

DATA = ROOT / "data/fresh_oct13"
OUT = DATA / "tapes_l5"
SPAN = (28.0, 46.0)                  # the downloaded window, seconds after graduation (block time)
HYB_S, REACT_S = sl.HYB_S, av.REACT_S           # 30 s, the bot's 2 s pool reads
BASE_S = HYB_S + REACT_S                         # the hybrid's fill: the 1-s close at g+32
DEADLINE_S, ALT_DEADLINE_S = 42.0, 36.0          # L5's deadline (one agent cycle); the reported alternative
STAKE = av.STAKE


def hybrid_sold_f1() -> tuple[list[tuple], Counter, int]:
    """F1's rule buys (V4, nominal), split as L3 splits them: the coins the hybrid sells at g+32 (with the rule's
    fill), and how many it holds (they count 0 here)."""
    _, old = lw.selection([str(DATA)])
    coins = lw.load(DATA / "longwin", old)
    disc = {m["mint"] for m in ms.load_all()}
    sold, why, held = [], Counter(), 0
    for c in coins:
        r = lw.run(c, den="nominal")
        if not r["trade"]:
            continue
        if c.mint in disc:
            why["a discovery coin (#263's 55)"] += 1
            continue
        path = sl.Path1s([(x[0], x[2], x[3]) for x in c.cs])
        t_exit, _, grad = sl.exit_of(path, c.g, r["fill_t"])
        if not grad:
            why["sold on the curve (time stop)"] += 1
            continue
        if t_exit == c.g + sl.SALE_S:
            held += 1
            continue
        sold.append((c, r))
    return sold, why, held


async def download(rate: float) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    sold, _, _ = hybrid_sold_f1()
    api = PumpSwapApi(rate_per_s=rate)
    api.max_retry_wait_s, api.max_retries = 90.0, 8
    n = 0
    try:
        for c, _ in sold:
            f = OUT / f"{c.mint}.json"
            if f.exists():
                continue
            tr, ok = await fs.fetch_trades(api, c.mint, c.g + SPAN[0], c.g + SPAN[1], fs.TAPE_PAGES)
            f.write_text(json.dumps({"mint": c.mint, "g": c.g, "span": list(SPAN), "complete": ok,
                                     "trades": [asdict(t) for t in tr]}))
            n += 1
            print(f"{n}/{len(sold)} {c.mint[:8]}: {len(tr)} trades, complete {ok}", flush=True)
    finally:
        await api.close()
    print(f"downloaded {n}; {len(list(OUT.glob('*.json')))} of {len(sold)} on disk")


def joined(c, r) -> tuple[list[dict] | None, str | None]:
    """The coin's g-2..g+31 tape (pool start, the agent's first buys) joined with g+28..g+46, deduplicated."""
    tf, lf = DATA / "tapes" / f"{c.mint}.json", OUT / f"{c.mint}.json"
    if not tf.exists():
        return None, "no g-2..g+31 tape"
    if not lf.exists():
        return None, "no g+28..g+46 window"
    early, late = json.loads(tf.read_text()), json.loads(lf.read_text())
    if not late.get("complete"):
        return None, "g+28..g+46 window incomplete"
    rows = {}
    for t in [x for x in early.get("trades") or [] if x["ts"] - c.g <= av.EARLY_END] + (late.get("trades") or []):
        rows[(t["slot"], t["idx"], t.get("tx"))] = t
    return list(rows.values()), None


def load(trades: list[dict], g: float, slope: float, agent: str | None) -> dict | str:
    """av.load_full with the pooled clock (a 48 s tape) and no 50-trade floor."""
    tr = av.sorted_trades(trades)
    if len(tr) < av.MIN_TRADES:
        return "too few trades"
    a, b = av.clock(tr, slope)
    start = next((i + 1 for i, t in enumerate(tr) if abs(t["ts"] - g) <= 6 and t["is_buy"]
                  and abs(ms.curve_v(t) + t["sol"] - ms.CURVE_DONE_SOL) < 5e-4), None)
    if start is None:   # as av.load_full: the first trade from graduation on
        start = next((i for i, t in enumerate(tr) if t["ts"] >= g), None)
    if start is None:
        return "no pool trade on the tape"
    c = av.rebuild(tr[start:], g, ms.X0 * ms.Y0, ms.Y0, ms.SUPPLY0, agent, a, b)
    return "pool state broken" if c is None else c


def l5(c: dict, tokens: float, deadline: float = DEADLINE_S) -> dict:
    """L5 against the hybrid's g+32 sale: points of the stake, how it sold, when (slot clock, seconds after g)."""
    t_base = c["t"][bisect.bisect_right(c["ts"], BASE_S) - 1]
    a = next((x for x in c["agent_t"] if x >= HYB_S), None)
    how, t_fill = "deadline", deadline
    if a is not None and a < deadline:
        j = bisect.bisect_left(c["t"], a + REACT_S)
        if j < len(c["t"]) and c["t"][j] <= deadline:
            how, t_fill = "agent", c["t"][j]
    new, old = ms.sale_at(c, t_fill, tokens), ms.sale_at(c, t_base, tokens)
    return {"pts": 100 * (new - old) / STAKE, "rel": new / old - 1, "how": how, "fill": t_fill, "a": a}


def table(rows: list[dict], n_held: int, label: str) -> tuple[float, float, float] | None:
    if not rows:
        print(f"   {label}: no coins")
        return None
    pts = [r["pts"] for r in rows]
    ag = [r for r in rows if r["how"] == "agent"]
    waits = [r["fill"] - HYB_S for r in rows]
    print(f"   {label}: {len(rows)} coins the hybrid sells; on the agent's buy {len(ag)}, at the deadline "
          f"{len(rows) - len(ag)}; filled a median {st.median(waits):.1f} s after g+30 (the hybrid: 2 s)")
    print(f"      a coin it sells: {av.fmt(av.boot90(pts))} points of the stake (median {st.median(pts):+.2f}, better "
          f"on {sum(p > 0 for p in pts)} of {len(pts)}); {av.fmt(av.boot90([100 * r['rel'] for r in rows]))}% of "
          f"the sale")
    m = av.boot90(pts + [0.0] * n_held)
    print(f"      a graduate:      {av.fmt(m)} points ({n_held} coins the hybrid holds count 0)")
    return m


def verdict(b: tuple | None, a: tuple | None, pooled: tuple | None) -> str:
    if b is None:
        return "NO DATA"
    if b[0] <= 0:
        return "REJECTED (at or below 0 on B)"
    if a is None:
        return "NO VERDICT (A missing)"
    if a[0] <= 0:
        return "INCONCLUSIVE, keep measuring (above 0 on B, at or below 0 on A)"
    return "CONFIRMED (switch on in paper)" if pooled[1] > 0 else "CONSISTENT (keep measuring)"


def analyse() -> None:
    print("== L5: the hybrid's sale on the buyback agent's next buy (first agent buy at/after g+30, filled at the "
          "first pool trade 2 s+ later, at the latest g+42) against the hybrid's g+32 sale; points of the stake, "
          "before costs; bootstrap 90% (5,000, seed 1)")
    # B
    sold, why, n_held = hybrid_sold_f1()
    tapes = []
    for c, r in sold:
        tr, bad = joined(c, r)
        if bad:
            why[bad] += 1
            continue
        tapes.append((c, r, tr))
    slope = av.pooled_slope([av.sorted_trades(tr) for *_, tr in tapes])
    rows_b, rows_b36, rows_b08 = [], [], []
    for c, r, tr in tapes:
        agent = json.loads((DATA / "tapes" / f"{c.mint}.json").read_text()).get("agent")
        if agent is None:
            why["no agent identified"] += 1
            continue
        p = load(tr, c.g, slope, agent)
        if isinstance(p, str):
            why[p] += 1
            continue
        tokens = STAKE / c.at(r["fill_t"])
        rows_b.append(l5(p, tokens))
        rows_b36.append(l5(p, tokens, ALT_DEADLINE_S))
        if av.price_at_ts(p, HYB_S) >= 0.8 * GRAD_PRICE_SOL:
            rows_b08.append(rows_b[-1])
    print(f"\n   B (F1, Oct 12): {len(sold)} rule graduates the hybrid sells, {n_held} it holds; usable {len(rows_b)}; "
          f"left out: {dict(why) or 'none'}; clock {slope:.4f} s a slot")
    mb = table(rows_b, n_held, "B, L5 as pre-registered")
    # A
    coins = ms.load_all()
    tokens_a = STAKE / (0.91 * GRAD_PRICE_SOL)
    rows_a, n_held_a = [], 0
    for m in coins:
        d = json.loads((ROOT / "data" / m["src"] / f"{m['mint']}.json").read_text())
        c = av.load_full(d["trades"], d["g"])
        if isinstance(c, str):
            continue
        if av.price_at_ts(c, HYB_S) >= sl.HYB_X * GRAD_PRICE_SOL:
            n_held_a += 1
            continue
        rows_a.append(l5(c, tokens_a))
    print(f"\n   A (#263's 55 tapes, Oct 4-6): {len(rows_a)} the hybrid sells, {n_held_a} it holds")
    ma = table(rows_a, n_held_a, "A, L5 as pre-registered")
    pooled = av.boot90([r["pts"] for r in rows_b + rows_a] + [0.0] * (n_held + n_held_a)) if rows_b and rows_a else None
    if pooled:
        print(f"\n   B and A pooled, a graduate: {av.fmt(pooled)} points")
    print("\n   reported, not decided:")
    table(rows_b36, n_held, "B, deadline g+36 instead of g+42")
    table(rows_b08, n_held, "B, only coins at 0.8x+ at g+30")
    print(f"\n   L5 VERDICT (as pre-registered): {verdict(mb, ma, pooled)}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("download")
    d.add_argument("--rate", type=float, default=0.4)
    sub.add_parser("analyse")
    a = ap.parse_args()
    if a.cmd == "download":
        asyncio.run(download(a.rate))
    else:
        analyse()


if __name__ == "__main__":
    main()
