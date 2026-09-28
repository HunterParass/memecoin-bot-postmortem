"""Do the wallets buying a coin on its way to 85% know something? A walk-forward wallet reputation (Ideas #180).

Many wallets farm the BOOST trade: they buy late on the curve and sell into the buyback. For each coin the
bot's rule bought (research/full_trades_download.py), in time order, the "late buyers" are the wallets that
bought in the 10 minutes before our entry. Each wallet's record is built only from earlier coins whose
outcome was already known at this coin's entry (graduated or not; the bot's return on it). At the entry:

  farmers         late buyers with 3+ earlier coins on record
  farmer_share    their share of the late-buy SOL
  rep_grad        late buyers' earlier graduation rate (2+ coins on record; SOL-weighted, shrunk to 50%)
  rep_ret         late buyers' earlier average bot return (same weighting)

Each is split into thirds per period and compared on graduation and on the bot's return (candles).

  python research/farmer_reputation_study.py --trades data/full_trades --calls data/call_candles \\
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
from entry_flags_study import RULE, load_candles  # noqa: E402

TS, WALLET, BUY, SOL, TOK = range(5)
LATE_S = 600.0


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--trades", required=True)
    ap.add_argument("--calls", required=True)
    ap.add_argument("--grad", required=True)
    ap.add_argument("--sol-prices", required=True)
    ap.add_argument("--forward", required=True)
    ap.add_argument("--mayhem")
    args = ap.parse_args()
    may = json.loads(Path(args.mayhem).read_text()) if args.mayhem else {}
    cands = load_candles(args.calls, args.sol_prices, args.forward)
    coins = []
    for f in Path(args.trades).glob("*.json"):
        if may.get(f.stem, {}).get("mayhem") or f.stem not in cands:
            continue
        d = json.loads(f.read_text())
        res = bs.simulate(bs.Coin(d["period"], cands[f.stem], d["g"], None), RULE)
        if res is None:
            continue
        late: dict[str, float] = defaultdict(float)
        for x in d["trades"]:
            if d["entry_t"] - LATE_S <= x[TS] < d["entry_t"] and x[BUY]:
                late[x[WALLET]] += x[SOL]
        known_at = (d["g"] + 300) if d["g"] else d["entry_t"] + 7200
        coins.append({"period": d["period"], "t": d["entry_t"], "known": known_at, "grad": d["g"] is not None,
                      "ret": res[2], "late": dict(late)})
    coins.sort(key=lambda c: c["t"])
    record: dict[str, list[tuple[bool, float]]] = defaultdict(list)
    pending = sorted(range(len(coins)), key=lambda i: coins[i]["known"])
    k = 0
    rows = []
    for c in coins:
        while k < len(pending) and coins[pending[k]]["known"] < c["t"]:
            done = coins[pending[k]]
            for w in done["late"]:
                record[w].append((done["grad"], done["ret"]))
            k += 1
        vol = sum(c["late"].values()) or 1e-9
        farm = {w: v for w, v in c["late"].items() if len(record[w]) >= 3}
        known = {w: v for w, v in c["late"].items() if len(record[w]) >= 2}
        kv = sum(known.values())
        shrink = lambda w: (sum(g for g, _ in record[w]) + 1) / (len(record[w]) + 2)   # noqa: E731
        feats = {"farmers": len(farm), "farmer_share": sum(farm.values()) / vol * 100,
                 "rep_grad": sum(v * shrink(w) for w, v in known.items()) / kv if kv else None,
                 "rep_ret": sum(v * statistics.mean(r for _, r in record[w]) for w, v in known.items()) / kv
                 if kv else None, "late_buyers": len(c["late"])}
        rows.append((c["period"], feats, c["grad"], c["ret"]))
    periods = [p for p in ("H1", "H2", "F") if any(r[0] == p for r in rows)]
    print(f"{len(rows)} coins: " + ", ".join(f"{p} {sum(r[0] == p for r in rows)}" for p in periods)
          + f"; {len(record)} wallets on record")
    for key in ("late_buyers", "farmers", "farmer_share", "rep_grad", "rep_ret"):
        cells, signs = [], []
        for p in periods:
            sel = sorted((r for r in rows if r[0] == p and r[1][key] is not None), key=lambda r: r[1][key])
            if len(sel) < 9:
                continue
            n = len(sel) // 3
            lo, hi = sel[:n], sel[-n:]
            g = lambda s: sum(r[2] for r in s) / len(s)   # noqa: E731
            m = lambda s: statistics.mean(r[3] for r in s)   # noqa: E731
            md = lambda s: statistics.median(r[3] for r in s)   # noqa: E731
            signs.append((m(hi) > m(lo)) - (m(hi) < m(lo)))
            cells.append(f"{p} low<={lo[-1][1][key]:.3g}: grad {g(lo):.0%} avg {m(lo):+.0f}% med {md(lo):+.0f} | "
                         f"high>={hi[0][1][key]:.3g}: grad {g(hi):.0%} avg {m(hi):+.0f}% med {md(hi):+.0f}")
        same = len(set(signs)) == 1 and len(signs) == len(periods) >= 2
        print(f"{key:13} {'SAME WAY ' if same else '         '}" + "  ||  ".join(cells))


if __name__ == "__main__":
    main()
