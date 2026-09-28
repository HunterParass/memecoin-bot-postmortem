"""Exit when the coin's insiders start selling? (Ideas #179) Replayed trade by trade on full trade histories.

For each coin the BOOST rule bought at 85% (research/full_trades_download.py), the insiders are fixed at
the entry from the trades so far: the first buyer (usually the creator), the largest holders, and
optionally every wallet that bought in the first 30 s after launch. After the entry and before
graduation, an alarm fires once they have sold a given share of what they held at the entry; the bot sells
2 s later at the price trades were then going at (median of the trades within a second of it).

Without an alarm the trade is what the bot does now, replayed on candles as in research/boost_sweep.py
(sell 300 s after graduation, or after 2 hours on the curve). Where the alarm fires, its result replaces
that; elsewhere nothing changes. Costs as the bot's.

  python research/insider_exit_study.py --trades data/full_trades --calls data/call_candles \\
      --grad data/calls_all/grad --sol-prices sol_daily.json --forward data/fwd [--mayhem mayhem.json]
"""

from __future__ import annotations

import argparse
import bisect
import json
import statistics
import sys
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import boost_sweep as bs  # noqa: E402
from entry_flags_study import RULE, load_candles  # noqa: E402

COSTS = bs.COSTS
SUPPLY = 1e9
REACT_S = 2.0
TS, WALLET, BUY, SOL, TOK = range(5)


@dataclass
class Coin:
    mint: str
    period: str
    g: float | None
    entry_t: float
    trades: list          # [ts, wallet, is_buy, sol, tokens], oldest first
    times: list[float]
    prices: list[float]   # SOL per token of each trade
    hold: float           # the bot's result now (candles), net %

    def price_at(self, t: float) -> float | None:
        """Median price of the trades within a second of t (the next trade's if none)."""
        lo, hi = bisect.bisect_left(self.times, t - 1.0), bisect.bisect_right(self.times, t + 1.0)
        if hi > lo:
            return statistics.median(self.prices[lo:hi])
        return self.prices[lo] if lo < len(self.prices) else (self.prices[-1] if self.prices else None)


def load(folder: Path, cands: dict, skip: set[str]) -> list[Coin]:
    out = []
    for f in folder.glob("*.json"):
        if f.stem in skip or f.stem not in cands:
            continue
        d = json.loads(f.read_text())
        tr = [x for x in d["trades"] if x[TOK] > 0 and x[SOL] > 0]
        if not d.get("complete") or len(tr) < 20:
            continue
        res = bs.simulate(bs.Coin(d["period"], cands[f.stem], d["g"], None), RULE)
        if res is None:
            continue
        out.append(Coin(f.stem, d["period"], d["g"], d["entry_t"], tr, [x[TS] for x in tr],
                        [x[SOL] / x[TOK] for x in tr], res[2]))
    return out


def insiders(c: Coin, first_s: float, top_k: int) -> dict[str, float]:
    """Tokens held at the entry by the first buyer, the `top_k` largest holders, and (first_s > 0) the
    wallets that bought within `first_s` of launch; only wallets still holding something."""
    held: dict[str, float] = defaultdict(float)
    first_seen: dict[str, float] = {}
    t0 = c.trades[0][TS]
    for x in c.trades:
        if x[TS] >= c.entry_t:
            break
        held[x[WALLET]] += x[TOK] if x[BUY] else -x[TOK]
        first_seen.setdefault(x[WALLET], x[TS])
    group = {c.trades[0][WALLET]} | {w for w, _ in sorted(held.items(), key=lambda kv: -kv[1])[:top_k]}
    if first_s > 0:
        group |= {w for w, t in first_seen.items() if t - t0 <= first_s}
    return {w: held[w] for w in group if held[w] > SUPPLY * 1e-4}


def alarm(c: Coin, rule: tuple, react_s: float = REACT_S) -> tuple[float, float] | None:
    """(time after entry, net %) if the alarm fires before graduation, else None.
    rule: (first_s, top_k, share of their holdings sold, min share of supply they must hold, and seconds after
    the entry before it may fire: most winners graduate within a minute, and insiders selling into that final
    push is profit-taking, while a coin still on the curve after it with insiders selling is stalling)."""
    first_s, top_k, share, min_supply = rule[:4]
    min_age = rule[4] if len(rule) > 4 else 0.0
    group = insiders(c, first_s, top_k)
    total = sum(group.values())
    if total < SUPPLY * min_supply / 100:
        return None
    entry_px = c.price_at(c.entry_t + REACT_S)
    end = c.g if c.g is not None else c.entry_t + 7200
    sold = 0.0
    for x in c.trades:
        if x[TS] < c.entry_t:
            continue
        if x[TS] + react_s >= end:
            return None
        if not x[BUY] and x[WALLET] in group:
            sold += min(x[TOK], group[x[WALLET]])
            if sold >= share * total and x[TS] - c.entry_t >= min_age:
                px = c.price_at(x[TS] + react_s)
                net = (px / entry_px * (1 - COSTS.buy_pct / 100) * (1 - COSTS.sell_curve_pct / 100)
                       - COSTS.fixed_pct / 100 - 1) * 100
                return x[TS] - c.entry_t, net
    return None


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--trades", required=True)
    ap.add_argument("--calls", required=True)
    ap.add_argument("--grad", required=True)
    ap.add_argument("--sol-prices", required=True)
    ap.add_argument("--forward", required=True)
    ap.add_argument("--mayhem", help="JSON {mint: {mayhem: bool}}: leave Mayhem coins out (the bot skips them)")
    ap.add_argument("--react", type=float, default=REACT_S, help="seconds from the insider's sell to ours")
    args = ap.parse_args()
    may = json.loads(Path(args.mayhem).read_text()) if args.mayhem else {}
    cands = load_candles(args.calls, args.sol_prices, args.forward)
    coins = load(Path(args.trades), cands, {m for m, v in may.items() if v.get("mayhem")})
    periods = [p for p in ("H1", "H2", "F") if any(c.period == p for c in coins)]
    # the download fetched every loser first and the winners in random order, so the sample over-weights
    # losers: combine the saving per loser and the cost per winner at each period's real loser rate
    # (every coin the rule bought, from the candles)
    import full_trades_download as ftd
    skip = {m for m, v in may.items() if v.get("mayhem")}
    everyone = [x for x in ftd.coins(Path(args.calls), Path(args.grad), args.sol_prices, Path(args.forward))
                if x["mint"] not in skip]
    loser_rate = {p: sum(x["g"] is None for x in everyone if x["period"] == p)
                  / max(1, sum(x["period"] == p for x in everyone)) for p in periods}
    print("real loser rate: " + ", ".join(f"{p} {loser_rate[p]:.0%}" for p in periods))
    print(f"{len(coins)} coins: " + ", ".join(
        f"{p} {sum(c.period == p for c in coins)} ({sum(c.g is None for c in coins if c.period == p)} never graduated)"
        for p in periods))
    print("hold (the bot now): " + " | ".join(
        f"{p} avg {statistics.mean(c.hold for c in coins if c.period == p):+.1f}%" for p in periods))
    for rule in [(0.0, k, sh, 5.0, age) for k in (10, 19) for sh in (0.05, 0.1, 0.25) for age in (0.0, 30.0, 60.0, 120.0)]:
        cells = []
        for p in periods:
            sel = [c for c in coins if c.period == p]
            fired = {c.mint: a for c in sel if (a := alarm(c, rule, args.react)) is not None}
            losers = [c for c in sel if c.g is None]
            winners = [c for c in sel if c.g is not None]
            saved = sum(fired[c.mint][1] - c.hold for c in losers if c.mint in fired)
            cost = sum(fired[c.mint][1] - c.hold for c in winners if c.mint in fired)
            per_l = saved / len(losers) if losers else 0.0
            per_w = cost / len(winners) if winners else 0.0
            net = loser_rate[p] * per_l + (1 - loser_rate[p]) * per_w
            cells.append(f"{p} {net:+5.1f} pts/trade [losers {sum(c.mint in fired for c in losers)}/{len(losers)} "
                         f"{per_l:+.0f} each; winners {sum(c.mint in fired for c in winners)}/{len(winners)} "
                         f"{per_w:+.1f} each]")
        label = f"top {rule[1]} sold {rule[2]:.0%}, after {rule[4]:.0f}s"
        print(f"{label:28} " + " | ".join(cells))


if __name__ == "__main__":
    main()
