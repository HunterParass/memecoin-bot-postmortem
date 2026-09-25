"""What do profitable wallets do differently, and can the crowd's habits be traded against?

Uses the trade histories saved by research/copy_trading_study.py (every trade of each coin, with the
wallet, from launch). Two parts:

1. Wallet profiles. Every wallet's result on every coin (sold SOL + unsold tokens at the last price -
   SOL spent), then how the best wallets differ from everyone else: how soon after launch they buy,
   at what market cap, how long they hold, how big and how often they trade.
2. Fading the crowd. Per coin and minute, the net buying of small "retail" wallets. After the
   crowd's heaviest selling (capitulation) or heaviest buying (FOMO), what does the price do over
   the next 5 and 15 minutes? A round trip costs ~6%, so a tradeable fade needs more than that.

  python research/wallet_behavior_study.py --dir data/copy
"""

from __future__ import annotations

import argparse
import json
import statistics
from collections import defaultdict
from pathlib import Path

from memebot.constants import PUMP_GRADUATION_MCAP_SOL

GRAD_PRICE_SOL = PUMP_GRADUATION_MCAP_SOL / 1e9
TS, WALLET, BUY, SOL, TOK, PX, PROG = range(7)
ROUND_TRIP_PCT = 6.0


def load(d: Path) -> list[dict]:
    coins = []
    for f in sorted(d.glob("*.json")):
        c = json.loads(f.read_text())
        if c.get("trades") and c.get("closes"):
            coins.append(c)
    coins.sort(key=lambda c: c["created"])
    return coins


def positions(c: dict) -> dict[str, dict]:
    """Each wallet's position in one coin."""
    last_px = c["closes"][-1][1] / 1  # USD close; only used as a ratio below
    last_px_sol = next((t[PX] for t in reversed(c["trades"]) if t[PX]), None)
    out: dict[str, dict] = {}
    for t in c["trades"]:
        p = out.setdefault(t[WALLET], {"in": 0.0, "out": 0.0, "bought": 0.0, "sold": 0.0, "buys": 0, "sells": 0,
                                       "first": t[TS], "last_sell": None, "entry_px": t[PX], "entry_prog": t[PROG],
                                       "sizes": []})
        if t[BUY]:
            p["in"] += t[SOL]; p["bought"] += t[TOK]; p["buys"] += 1; p["sizes"].append(t[SOL])
        else:
            p["out"] += t[SOL]; p["sold"] += t[TOK]; p["sells"] += 1; p["last_sell"] = t[TS]
    for w, p in list(out.items()):
        if p["in"] <= 0.01:  # sellers of tokens they got elsewhere (airdrops, transfers): no cost basis
            del out[w]
            continue
        held = max(0.0, p["bought"] - p["sold"])
        p["pnl"] = p["out"] + held * (last_px_sol or 0.0) - p["in"]
        p["ret"] = p["pnl"] / p["in"]
        p["delay_s"] = p["first"] - c["created"]
        p["hold_s"] = ((p["last_sell"] or c["end"]) - p["first"])
        p["entry_frac"] = (p["entry_px"] or 0) / GRAD_PRICE_SOL
        p["sold_most"] = p["sold"] >= 0.9 * p["bought"]
    del last_px
    return out


def med(xs):
    xs = [x for x in xs if x is not None]
    return statistics.median(xs) if xs else float("nan")


def wallet_profiles(coins: list[dict]) -> None:
    per_wallet: dict[str, list[dict]] = defaultdict(list)
    for c in coins:
        for w, p in positions(c).items():
            per_wallet[w].append(p)
    rows = []
    for w, ps in per_wallet.items():
        spent = sum(p["in"] for p in ps)
        pnl = sum(p["pnl"] for p in ps)
        rows.append({"w": w, "coins": len(ps), "spent": spent, "pnl": pnl, "roi": pnl / spent,
                     "win": sum(p["pnl"] > 0 for p in ps) / len(ps),
                     "delay": med([p["delay_s"] for p in ps]), "hold": med([p["hold_s"] for p in ps]),
                     "entry_frac": med([p["entry_frac"] for p in ps]),
                     "size": med([s for p in ps for s in p["sizes"]]),
                     "buys_per_coin": statistics.mean(p["buys"] for p in ps),
                     "sold_most": sum(p["sold_most"] for p in ps) / len(ps),
                     "curve_entry": sum(p["entry_prog"] == "pump" for p in ps) / len(ps)})
    total_pnl = sum(r["pnl"] for r in rows)
    active = [r for r in rows if r["coins"] >= 5]
    print(f"{len(rows):,} wallets with a cost basis; {len(active):,} traded 5+ of the {len(coins)} coins")
    print(f"all wallets together: {total_pnl:+,.0f} SOL (before fees; fees are extra losses)")
    winners = sorted(active, key=lambda r: -r["pnl"])
    top = winners[: max(20, len(active) // 20)]
    bottom = winners[-max(20, len(active) // 20):]
    mid = winners[len(top):-len(bottom)]
    tourists = [r for r in rows if r["coins"] <= 2]
    groups = [("top 5% (5+ coins)", top), ("middle", mid), ("bottom 5%", bottom), ("1-2 coins (tourists)", tourists)]
    print(f"\n{'group':22s} {'wallets':>8s} {'PnL SOL':>10s} {'ROI':>7s} {'win':>5s} {'buy after':>10s} "
          f"{'hold':>8s} {'entry':>7s} {'buy size':>9s} {'buys/coin':>9s} {'sold 90%':>8s} {'on curve':>8s}")
    for name, g in groups:
        print(f"{name:22s} {len(g):8,d} {sum(r['pnl'] for r in g):+10,.0f} "
              f"{sum(r['pnl'] for r in g) / sum(r['spent'] for r in g) * 100:+6.0f}% "
              f"{med([r['win'] for r in g]):5.0%} {med([r['delay'] for r in g]):9.0f}s "
              f"{med([r['hold'] for r in g]):7.0f}s {med([r['entry_frac'] for r in g]):6.0%} "
              f"{med([r['size'] for r in g]):8.2f}  {med([r['buys_per_coin'] for r in g]):9.1f} "
              f"{med([r['sold_most'] for r in g]):8.0%} {med([r['curve_entry'] for r in g]):8.0%}")
    print("  (buy after = median seconds from launch to the wallet's first buy; entry = price as a share of the "
          "graduation price; hold = first buy to last sell)")
    # Is the edge speed? Winners' results split by how early they bought.
    print("\nevery wallet-coin position, by how soon after launch the wallet first bought:")
    allp = [p for c in coins for p in positions(c).values()]
    for lo, hi in ((0, 5), (5, 30), (30, 120), (120, 600), (600, 1800), (1800, 1e9)):
        ps = [p for p in allp if lo <= p["delay_s"] < hi]
        if ps:
            inv = sum(p["in"] for p in ps)
            print(f"  {lo:>5.0f}-{hi:<6.0f}s  {len(ps):8,d} positions  ROI {sum(p['pnl'] for p in ps) / inv * 100:+6.1f}%  "
                  f"profitable {sum(p['pnl'] > 0 for p in ps) / len(ps):4.0%}")
    print("by hold time (first buy to last sell):")
    for lo, hi in ((0, 10), (10, 60), (60, 300), (300, 1800), (1800, 1e9)):
        ps = [p for p in allp if lo <= p["hold_s"] < hi]
        if ps:
            inv = sum(p["in"] for p in ps)
            print(f"  {lo:>5.0f}-{hi:<6.0f}s  {len(ps):8,d} positions  ROI {sum(p['pnl'] for p in ps) / inv * 100:+6.1f}%  "
                  f"profitable {sum(p['pnl'] > 0 for p in ps) / len(ps):4.0%}")


def crowd_fade(coins: list[dict]) -> None:
    """Minute-level retail flow vs the next minutes' price."""
    n_coins = defaultdict(int)
    for c in coins:
        for w in {t[WALLET] for t in c["trades"]}:
            n_coins[w] += 1
    half = coins[len(coins) // 2]["created"]
    rows = []
    for c in coins:
        closes = {int(t): px for t, px in c["closes"]}
        minutes = sorted(closes)
        flow = defaultdict(lambda: [0.0, 0.0, 0])  # minute -> [retail net SOL, total volume, retail sellers]
        for t in c["trades"]:
            m = int(t[TS] // 60 * 60)
            f = flow[m]
            f[1] += t[SOL]
            if n_coins[t[WALLET]] <= 2 and t[SOL] < 1.0:  # small wallets seen on 1-2 coins: the crowd
                f[0] += t[SOL] if t[BUY] else -t[SOL]
                if not t[BUY]:
                    f[2] += 1
        for k, m in enumerate(minutes[:-15]):
            if m - c["created"] < 120 or flow[m][1] < 5.0:
                continue
            p0 = closes[m]
            prev = closes.get(m - 60)
            if not p0 or not prev:
                continue
            nxt5, nxt15 = closes.get(m + 300), closes.get(m + 900)
            if not nxt5 or not nxt15:
                continue
            rows.append({"early": c["created"] < half, "share": flow[m][0] / flow[m][1],
                         "chg": (p0 / prev - 1) * 100, "f5": (nxt5 / p0 - 1) * 100, "f15": (nxt15 / p0 - 1) * 100})
    print(f"\n{len(rows):,} coin-minutes with 5+ SOL of volume (from minute 2 of each coin)")
    print("retail net flow as a share of the minute's volume -> price change over the next 5 / 15 minutes "
          "(no fees; a round trip costs ~6%)")
    qs = sorted(r["share"] for r in rows if r["early"])
    edges = [qs[int(len(qs) * q)] for q in (0.05, 0.2, 0.5, 0.8, 0.95)]
    labels = ["heaviest selling 5%", "selling", "mild selling", "mild buying", "buying", "heaviest buying 5%"]
    bounds = [-1e9] + edges + [1e9]
    for label, lo, hi in zip(labels, bounds, bounds[1:]):
        out = []
        for part, sel in (("first half", True), ("second half", False)):
            rs = [r for r in rows if r["early"] == sel and lo <= r["share"] < hi]
            out.append(f"{part}: {med([r['f5'] for r in rs]):+5.1f}% / {med([r['f15'] for r in rs]):+5.1f}% "
                       f"(avg {statistics.mean(r['f15'] for r in rs) if rs else float('nan'):+5.1f}%, {len(rs):,})")
        print(f"  {label:20s} " + " | ".join(out))
    print("same, only minutes where the price fell 20%+ (panic selling into a dump):")
    for label, lo, hi in zip(labels, bounds, bounds[1:]):
        out = []
        for part, sel in (("first half", True), ("second half", False)):
            rs = [r for r in rows if r["early"] == sel and lo <= r["share"] < hi and r["chg"] <= -20]
            out.append(f"{part}: median {med([r['f15'] for r in rs]):+5.1f}%, avg "
                       f"{statistics.mean(r['f15'] for r in rs) if rs else float('nan'):+5.1f}% ({len(rs):,})")
        print(f"  {label:20s} " + " | ".join(out))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", required=True)
    args = ap.parse_args()
    coins = load(Path(args.dir))
    print(f"{len(coins)} coins, {sum(len(c['trades']) for c in coins):,} trades\n")
    wallet_profiles(coins)
    crowd_fade(coins)


if __name__ == "__main__":
    main()
