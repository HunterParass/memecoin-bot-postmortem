"""What a bonding curve's trades looked like just before a BOOST trigger (Ideas #81, #83, #137).

Trades are [ts, wallet, is_buy, sol, tokens, ...], oldest first. The same features as
research/boost_features_study.py, so the bot's own triggers and the historical study line up:

  n_trades, buyers           how many trades and distinct buyers the window holds
  top1_share, top10_share    share of the tokens still held (net bought) by the top 1 / 10 wallets
  flipper_share              SOL bought by wallets that sold at least half of what they bought
  churn_per_wallet           SOL traded per wallet
  vol_5m_sol, vol_1m_sol     SOL traded in the last 5 minutes / last minute
  net_5m_sol                 buys minus sells over the last 5 minutes
  buy_count_share_5m         share of the last 5 minutes' trades that were buys
  buyers_5m, big_buy_5m_sol  distinct buyers and the largest buy in the last 5 minutes
  sell_share                 SOL sold / SOL traded
  (window reaches the coin's first trade only:)
  age_min, launch_5s_share, creator_sold, creator_holds
"""

from __future__ import annotations

import statistics
from collections import defaultdict


def curve_tape_features(trades: list[list], entry_t: float, complete: bool) -> dict:
    """`complete`: the trades reach back to the coin's first trade (the creator's buy)."""
    tr = [t for t in trades if t[0] < entry_t]
    if not tr:
        return {}
    f: dict[str, float | None] = {"n_trades": len(tr)}
    buys, sells = [t for t in tr if t[2]], [t for t in tr if not t[2]]
    net: dict[str, float] = defaultdict(float)
    bought: dict[str, float] = defaultdict(float)
    sold: dict[str, float] = defaultdict(float)
    for t in tr:
        w, is_buy, tok = t[1], t[2], t[4]
        (bought if is_buy else sold)[w] += tok
        net[w] += tok if is_buy else -tok
    held = sorted((v for v in net.values() if v > 0), reverse=True)
    total = sum(held) or 1.0
    f["buyers"] = len(bought)
    f["top1_share"] = held[0] / total if held else 0.0
    f["top10_share"] = sum(held[:10]) / total
    f["flipper_share"] = (sum(t[3] for t in buys if sold[t[1]] >= 0.5 * bought[t[1]])
                          / (sum(t[3] for t in buys) or 1.0))
    f["churn_per_wallet"] = sum(t[3] for t in tr) / max(1, len({t[1] for t in tr}))
    f["avg_buy_sol"] = statistics.mean(t[3] for t in buys) if buys else 0.0
    last5 = [t for t in tr if t[0] >= entry_t - 300]
    last1 = [t for t in tr if t[0] >= entry_t - 60]
    f["vol_5m_sol"] = sum(t[3] for t in last5)
    f["vol_1m_sol"] = sum(t[3] for t in last1)
    f["net_5m_sol"] = sum(t[3] if t[2] else -t[3] for t in last5)
    f["buy_count_share_5m"] = sum(t[2] for t in last5) / len(last5) if last5 else None
    f["buyers_5m"] = len({t[1] for t in last5 if t[2]})
    f["big_buy_5m_sol"] = max((t[3] for t in last5 if t[2]), default=0.0)
    f["sell_share"] = sum(t[3] for t in sells) / (sum(t[3] for t in tr) or 1.0)
    if complete:
        start = tr[0][0]
        creator = tr[0][1]
        f["age_min"] = (entry_t - start) / 60
        f["launch_5s_share"] = (sum(t[3] for t in buys if t[0] <= start + 5) / (sum(t[3] for t in buys) or 1.0))
        f["creator_sold"] = sold[creator] / bought[creator] if bought[creator] else 0.0
        f["creator_holds"] = max(0.0, net[creator]) / total
    return f
