"""Do the wallets that buy a coin's climb to 85% have a track record? (Sept 30, Ideas #205)

The climbs (research/fast_grads_download.py) name every wallet that bought a coin between its last trade under
75% and its first at 85%+ of the graduation price. Some wallets turn up on many coins. This scores each wallet
by what happened to the coins it bought on the climb BEFORE (walk-forward: a coin's outcome counts only once it
is known, 300 s after graduation or 2 hours after the touch), and each new coin by its climb buyers' records:

  record_grad     SOL-weighted share of the climb buyers' earlier coins that graduated
  record_ret      SOL-weighted average of what a buyer at 87% made on their earlier coins (capped at +300%)
  known_share     share of the climb's buying done by wallets with 2+ earlier coins

Then the check rule's buys (research/coin_types_study.py) are split into thirds per period on each score.

  python research/wallet_record_study.py --forward data/fwd --climbs data/climb_trades --calls data/call_candles \\
      --grad data/calls_all/grad --sol-prices sol_daily.json [--mayhem mayhem.json]
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from coin_types_study import PERIODS, collect, stats  # noqa: E402
from realtime_entry_study import GP, candle_price, coins_touching_85, net  # noqa: E402

TS, WALLET, BUY, SOL, TOK = range(5)
MIN_PAST = 2
CLIMB_WINDOW_S = 300.0


def climb_buyers(trades: list) -> tuple[float, dict] | None:
    """(time of the first trade at 85%+, {wallet: SOL bought on the climb}), or None. The climb runs from the last
    trade under 75%, or at most 5 minutes back (most never-graduated coins' downloads start near the touch)."""
    tr = sorted((x for x in trades if x[TOK] > 0), key=lambda x: x[TS])
    fr = [x[SOL] / x[TOK] / GP for x in tr]
    i85 = next((i for i, f in enumerate(fr) if f >= 0.85), None)
    if not i85:
        return None
    below = [i for i in range(i85) if fr[i] < 0.75]
    start = below[-1] + 1 if below else 0
    t85 = tr[i85][TS]
    buyers: dict[str, float] = defaultdict(float)
    for x in tr[start:i85 + 1]:
        if x[BUY] and x[TS] >= t85 - CLIMB_WINDOW_S:
            buyers[x[WALLET]] += x[SOL]
    return (t85, dict(buyers)) if buyers else None


def scores(args) -> tuple[dict, int, int]:
    """({mint: {known_share, record_grad, record_ret}}, climbs scored, wallets with MIN_PAST+ climbs)."""
    may = json.loads(Path(args.mayhem).read_text()) if args.mayhem else {}
    events = []   # (t85, known_at, mint, buyers, graduated, buyer return)
    for period, mint, cs, g, _ in coins_touching_85(args, may):
        f = Path(args.climbs) / f"{mint}.json"
        if not f.exists():
            continue
        cb = climb_buyers(json.loads(f.read_text())["trades"])
        if cb is None:
            continue
        t85, buyers = cb
        if g is not None:
            mult = candle_price(cs, g + 300)
            if mult is None:
                continue
            outcome, known = min(net(0.87, mult, True), 300.0), g + 300
        else:
            outcome, known = -88.0, t85 + 7200
        events.append((t85, known, mint, buyers, g is not None, outcome))
    events.sort()
    # walk forward: each coin is scored from the outcomes known before its touch
    record: dict[str, list] = defaultdict(list)   # wallet -> [(graduated, outcome)]
    pending = sorted(events, key=lambda e: e[1])
    j, score = 0, {}
    for t85, _, mint, buyers, _, _ in events:
        while j < len(pending) and pending[j][1] <= t85:
            for w in pending[j][3]:
                record[w].append((pending[j][4], pending[j][5]))
            j += 1
        tot = sum(buyers.values()) or 1e-9
        known = {w: s for w, s in buyers.items() if len(record[w]) >= MIN_PAST}
        ks = sum(known.values())
        s = {"known_share": ks / tot * 100}
        if ks > 0:
            s["record_grad"] = sum(s_ * sum(g for g, _ in record[w]) / len(record[w]) for w, s_ in known.items()) / ks * 100
            s["record_ret"] = sum(s_ * sum(o for _, o in record[w]) / len(record[w]) for w, s_ in known.items()) / ks
        score[mint] = s
    return score, len(events), sum(1 for v in record.values() if len(v) >= MIN_PAST)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--forward", required=True)
    ap.add_argument("--climbs", required=True)
    ap.add_argument("--calls")
    ap.add_argument("--grad")
    ap.add_argument("--sol-prices")
    ap.add_argument("--mayhem")
    args = ap.parse_args()
    score, n_climbs, wallets = scores(args)
    print(f"{n_climbs} climbs scored; {wallets} wallets bought on {MIN_PAST}+ climbs")
    rows, weight, _ = collect(args)
    rows = [r for r in rows if r[4] in score]
    print(f"{len(rows)} of the check rule's buys have a score")
    for key in ("known_share", "record_grad", "record_ret"):
        cells = []
        for p in PERIODS:
            sel = sorted((r for r in rows if r[0] == p and key in score[r[4]]), key=lambda r: score[r[4]][key])
            if len(sel) < 15:
                continue
            n = len(sel) // 3
            lo, hi = sel[:n], sel[-n:]
            a_lo, g_lo, _, r_lo = stats(lo, weight, p)
            a_hi, g_hi, _, r_hi = stats(hi, weight, p)
            cells.append(f"{p} <={score[lo[-1][4]][key]:.3g}: grad {g_lo:.0%} {a_lo:+.0f}% (w/o best {r_lo:+.0f}%) | "
                         f">={score[hi[0][4]][key]:.3g}: grad {g_hi:.0%} {a_hi:+.0f}% (w/o best {r_hi:+.0f}%)")
        print(f"  {key}:\n    " + "\n    ".join(cells))


if __name__ == "__main__":
    main()
