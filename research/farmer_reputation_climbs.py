"""Do the wallets buying just before our BOOST buy have a track record worth following? (Ideas #180)

Uses the trades around each coin's climb through 85% (research/fast_grads_download.py), so it covers every
coin that touched 85%, not only the ones the bot bought. In time order: the "late buyers" of a coin are the
wallets that bought in the 3 minutes before the bot's buy moment (30 s at 85%, then the first trade in
range, as `strategies.boost.buy_confirm_s`). Each wallet's record holds only coins whose outcome was known
before that moment: did the coin graduate, and how it moved (a buy at 90% of the graduation price, sold 300 s
after graduation or 2 hours later on the curve). At the buy moment:

  known       late buyers with 2+ coins on record
  rep_grad    their earlier graduation rate (SOL-weighted, shrunk towards 50%)
  rep_move    their earlier coins' average move
  farm_share  share of the late-buy SOL from wallets with 3+ coins on record

Then the bot's own trade on each coin it buys (the 30 s rule, 7 s reaction), split into thirds of each
feature per period, each coin weighted by its class's real share (the download fetched the coins that never
graduated first). A feature only counts if it points the same way in every period.

  python research/farmer_reputation_climbs.py --forward data/fwd --climbs data/climb_trades \\
      --calls data/call_candles --grad data/calls_all/grad --sol-prices sol_daily.json [--mayhem mayhem.json]
"""

from __future__ import annotations

import argparse
import bisect
import json
import statistics
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from realtime_entry_study import GP, candle_price, coins_touching_85, first_buy, net  # noqa: E402

TS, WALLET, BUY, SOL, TOK = range(5)
WAIT, REACT, CAP, LATE_S = 30.0, 7.0, 0.97, 180.0


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--forward", required=True)
    ap.add_argument("--climbs", required=True)
    ap.add_argument("--calls")
    ap.add_argument("--grad")
    ap.add_argument("--sol-prices")
    ap.add_argument("--mayhem")
    ap.add_argument("--late-s", type=float, default=LATE_S, help="look-back before the buy for late buyers")
    ap.add_argument("--min-record", type=int, default=2, help="earlier coins that make a wallet experienced")
    args = ap.parse_args()
    may = json.loads(Path(args.mayhem).read_text()) if args.mayhem else {}
    coins = []
    population: dict[tuple, int] = defaultdict(int)
    downloaded: dict[tuple, int] = defaultdict(int)
    for period, mint, cs, g, _ in coins_touching_85(args, may):
        population[(period, g is not None)] += 1
        cf = Path(args.climbs) / f"{mint}.json"
        if not cf.exists():
            continue
        downloaded[(period, g is not None)] += 1
        tr = [x for x in json.loads(cf.read_text())["trades"] if x[TOK] > 0 and (g is None or x[TS] < g)]
        if not tr:
            continue
        times = [x[TS] for x in tr]
        prices = [x[SOL] / x[TOK] / GP for x in tr]
        i85 = next((i for i, p in enumerate(prices) if p >= 0.85), None)
        if not i85:
            continue   # never at 85% in these trades, or above it from the first one (crossing not seen)
        ratios = [p / cp for t, p in zip(times, prices) if (cp := candle_price(cs, t))]
        k = statistics.median(ratios) if ratios else 1.0
        t85 = times[i85]
        exit_px = candle_price(cs, g + 300) if g is not None else candle_price(cs, t85 + 7200) or cs[-1][4]
        if exit_px is None:
            continue
        exit_px *= k
        fill = first_buy(times, prices, t85 + WAIT, g, CAP, REACT)
        # the moment the bot decides (or would have): used to cut off what is known
        i_buy = bisect.bisect_left(times, t85 + WAIT)
        t_buy = times[i_buy] if i_buy < len(times) else t85 + WAIT
        late: dict[str, float] = defaultdict(float)
        for x in tr:
            if t_buy - args.late_s <= x[TS] < t_buy and x[BUY]:
                late[x[WALLET]] += x[SOL]
        coins.append({"period": period, "t": t_buy, "known_at": (g + 300) if g is not None else t85 + 7200,
                      "grad": g is not None, "move": net(0.90, exit_px, g is not None),
                      "ret": net(fill, exit_px, g is not None) if fill is not None else None, "late": dict(late)})
    coins.sort(key=lambda c: c["t"])
    record: dict[str, list[tuple[bool, float]]] = defaultdict(list)
    order = sorted(range(len(coins)), key=lambda i: coins[i]["known_at"])
    j = 0
    rows = []
    for c in coins:
        while j < len(order) and coins[order[j]]["known_at"] < c["t"]:
            done = coins[order[j]]
            for w in done["late"]:
                record[w].append((done["grad"], done["move"]))
            j += 1
        if c["ret"] is None:
            continue   # the bot's rule didn't buy it
        vol = sum(c["late"].values()) or 1e-9
        known = {w: v for w, v in c["late"].items() if len(record[w]) >= args.min_record}
        kv = sum(known.values())
        shrink = lambda w: (sum(g for g, _ in record[w]) + 1) / (len(record[w]) + 2)   # noqa: E731
        feats = {"known": len(known),
                 "rep_grad": sum(v * shrink(w) for w, v in known.items()) / kv if kv else None,
                 "rep_move": sum(v * statistics.mean(m for _, m in record[w]) for w, v in known.items()) / kv
                 if kv else None,
                 "farm_share": sum(v for w, v in c["late"].items() if len(record[w]) >= args.min_record + 1) / vol * 100,
                 "late_buyers": len(c["late"])}
        # the download fetched coins that never graduated first: weigh each by its class's real share
        w = population[(c["period"], c["grad"])] / max(1, downloaded[(c["period"], c["grad"])])
        rows.append((c["period"], feats, c["grad"], c["ret"], w))
    periods = [p for p in ("H1", "H2", "F") if any(r[0] == p for r in rows)]
    print(f"{len(coins)} coins with their crossing in the trades, {len(rows)} bought by the 30 s rule "
          f"({', '.join(f'{p} {sum(r[0] == p for r in rows)}' for p in periods)}); {len(record)} wallets on record")
    for key in ("late_buyers", "known", "farm_share", "rep_grad", "rep_move"):
        cells, signs = [], []
        for p in periods:
            sel = sorted((r for r in rows if r[0] == p and r[1][key] is not None), key=lambda r: r[1][key])
            if len(sel) < 12:
                continue
            n = len(sel) // 3
            lo, hi = sel[:n], sel[-n:]
            gr = lambda s: sum(r[2] * r[4] for r in s) / sum(r[4] for r in s)   # noqa: E731
            m = lambda s: sum(r[3] * r[4] for r in s) / sum(r[4] for r in s)   # noqa: E731
            signs.append((m(hi) > m(lo)) - (m(hi) < m(lo)))
            cells.append(f"{p} n={len(sel)} low: grad {gr(lo):.0%} avg {m(lo):+.0f}% | "
                         f"high: grad {gr(hi):.0%} avg {m(hi):+.0f}%")
        same = len(set(signs)) == 1 and len(signs) == len(periods) >= 2
        print(f"{key:11} {'SAME WAY ' if same else '         '}" + "  ||  ".join(cells))


if __name__ == "__main__":
    main()
