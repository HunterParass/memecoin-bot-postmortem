"""Red flags at the 85% buy, from each coin's full trade history (Ideas #179).

The forward test showed coins that reached 85% on a couple of hundred trades, with the launch wallets and
the largest holders owning everything sold so far, then dumping within seconds of our entry. This measures,
at the entry, from every trade since launch: trades and distinct buyers so far, the share of the
circulating tokens (everything bought from the curve) held by the top 1 / top 10 wallets and by the
wallets that bought in the first 30 s, how much of the volume was selling, and minutes since launch.
Each is split into thirds per period and compared on graduation and on the bot's return (candles, as in
research/boost_sweep.py). A flag only counts if it points the same way in every period.

  python research/entry_flags_study.py --trades data/full_trades --calls data/call_candles \\
      --grad data/calls_all/grad --sol-prices sol_daily.json --forward data/fwd [--mayhem mayhem.json]
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import boost_sweep as bs  # noqa: E402
from entry_features_study import load_sol  # noqa: E402

RULE = bs.Rule(0.85, None, None, 120.0, 300.0)   # the bot's rule
TS, WALLET, BUY, SOL, TOK = range(5)


def entry_features(d: dict) -> dict | None:
    tr = [x for x in d["trades"] if x[TOK] > 0]
    pre = [x for x in tr if x[TS] < d["entry_t"]]
    if len(pre) < 5:
        return None
    t0 = pre[0][TS]
    held: dict[str, float] = defaultdict(float)
    first: dict[str, float] = {}
    buy_sol = sell_sol = 0.0
    for x in pre:
        held[x[WALLET]] += x[TOK] if x[BUY] else -x[TOK]
        first.setdefault(x[WALLET], x[TS])
        if x[BUY]:
            buy_sol += x[SOL]
        else:
            sell_sol += x[SOL]
    pos = {w: v for w, v in held.items() if v > 0}
    circ = sum(pos.values()) or 1.0
    top = sorted(pos.values(), reverse=True)
    early = {w for w, t in first.items() if t - t0 <= 30}
    last5 = [x for x in pre if x[TS] >= d["entry_t"] - 300]
    return {
        "trades": len(pre),
        "buyers": len({x[WALLET] for x in pre if x[BUY]}),
        "holders": len(pos),
        "top1_circ": top[0] / circ * 100 if top else 0.0,
        "top10_circ": sum(top[:10]) / circ * 100,
        "launch30s_circ": sum(v for w, v in pos.items() if w in early) / circ * 100,
        "creator_circ": pos.get(pre[0][WALLET], 0.0) / circ * 100,
        "sell_share": sell_sol / max(buy_sol + sell_sol, 1e-9) * 100,
        "age_min": (d["entry_t"] - t0) / 60,
        "buyers_5m": len({x[WALLET] for x in last5 if x[BUY]}),
    }


def load_candles(calls: str, sol_prices: str, forward: str) -> dict[str, list]:
    """1-minute candles by mint, prices as a share of the graduation price (as research/boost_sweep.py)."""
    sol_at = load_sol(sol_prices)
    cands: dict[str, list] = {}
    for f in Path(calls).glob("*.json"):
        c = json.loads(f.read_text())
        if c["candles"] and c["mint"] not in cands:
            gp = bs.GRAD_SOL * sol_at(c["t"]) / 1e9
            cands[c["mint"]] = [(x[0], x[1] / gp, x[2] / gp, x[3] / gp, x[4] / gp) for x in c["candles"]]
    gp = bs.GRAD_SOL / 1e9
    for f in (Path(forward) / "fwd_cache").glob("*.json"):
        cs = json.loads(f.read_text()).get("cs") or []
        cands[f.stem] = [(x[0], x[1] / gp, x[2] / gp, x[3] / gp, x[4] / gp) for x in cs]
    return cands


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--trades", required=True)
    ap.add_argument("--calls", required=True)
    ap.add_argument("--grad", required=True)
    ap.add_argument("--sol-prices", required=True)
    ap.add_argument("--forward", required=True)
    ap.add_argument("--mayhem", help="JSON {mint: {mayhem: bool}}: leave Mayhem coins out (the bot skips them)")
    args = ap.parse_args()
    may = json.loads(Path(args.mayhem).read_text()) if args.mayhem else {}
    cands = load_candles(args.calls, args.sol_prices, args.forward)
    rows = []
    for f in Path(args.trades).glob("*.json"):
        d = json.loads(f.read_text())
        if may.get(f.stem, {}).get("mayhem") or not d.get("complete") or f.stem not in cands:
            continue
        feats = entry_features(d)
        res = bs.simulate(bs.Coin(d["period"], cands[f.stem], d["g"], None), RULE)
        if feats is None or res is None:
            continue
        rows.append((d["period"], feats, d["g"] is not None, res[2]))
    periods = [p for p in ("H1", "H2", "F") if any(r[0] == p for r in rows)]
    print(f"{len(rows)} coins: " + ", ".join(f"{p} {sum(r[0] == p for r in rows)} "
                                               f"({sum(not r[2] for r in rows if r[0] == p)} never graduated)"
                                               for p in periods))
    for key in rows[0][1] if rows else []:
        cells, signs = [], []
        for p in periods:
            sel = sorted((r for r in rows if r[0] == p), key=lambda r: r[1][key])
            if len(sel) < 9:
                continue
            k = len(sel) // 3
            lo, hi = sel[:k], sel[-k:]
            g = lambda s: sum(r[2] for r in s) / len(s)   # noqa: E731
            m = lambda s: statistics.mean(r[3] for r in s)   # noqa: E731
            signs.append((m(hi) > m(lo)) - (m(hi) < m(lo)))
            cells.append(f"{p} low {lo[-1][1][key]:.4g}: grad {g(lo):.0%} avg {m(lo):+.0f}% | high {hi[0][1][key]:.4g}+: "
                         f"grad {g(hi):.0%} avg {m(hi):+.0f}%")
        same = len(set(signs)) == 1 and len(signs) == len(periods) >= 2
        print(f"{key:15} {'SAME WAY ' if same else '         '}" + "  ||  ".join(cells))


if __name__ == "__main__":
    main()
