"""How long do the Solana-native stablecoin dislocations last? The frozen rule of research/stablecoin_reversion_study.py
entered late by 1-30 minutes (Oct 26; deciding nothing; research/BEYOND_MEMECOINS_OCT26.md, candidate 8)

The hourly check (--solana) bought each signal at the signal hour's last trade price (GeckoTerminal's hourly open is
the previous close) and found nothing when filled an hour later. Between those two: GeckoTerminal's 1-minute candles
for the hour after each signal (an AMM's price stands between trades, so the last close at or before a moment is
the price then). For each trade the entry is taken K minutes after the signal hour ends, K in {0, 1, 5, 15, 30}, and
the exit is the hourly rule's own exit price. If the gain holds at K = 1-5, a bot quoting Jupiter every minute could
take some of it; if it is gone by K = 1, only same-slot arbitrage gets it.

DATA: the cached hourly candles of research/stablecoin_reversion_study.py --solana (data/beyond/gt/) and, per trade,
one request for 1-minute candles (api.geckoterminal.com; the free tier keeps 180 days).

  python research/stablecoin_minutes_check.py

RESULTS (Oct 26; minute candles exist only from Apr 29, the free tier's 180 days, so 8 early USD1 trades drop out)
  Mean net a trade at 1 bp a round trip, entry K minutes after the signal hour ends, the rule's own exit:
    PYUSD  8 trades:   0 min +32.4 bps, 1 min +31.0, 5 min +2.3 [+0.8, +5.0], 15 min +0.8, 30 min +0.7
    USDG  39 trades:   0 min +28.2, 1 min +24.6, 5 min +12.0 [+1.4, +27.0], 15 min +7.7 [+2.8, +13.0], 30 min +6.4
    USD1  61 trades:   0 min +13.4, 1 min +12.0, 5 min +12.9 [+4.9, +23.4], 15 min +10.3 [+3.2, +20.2],
                       30 min +8.0 [+1.7, +17.1]
  One US$1,000 balance (whichever coin signals first, entry hours with US$1,000+ of pool volume, as in --solana):
  73 trades; +16.7 bps [+8.8, +26.5] on time, +13.7 a minute late, +8.0 [+3.5, +13.5] 5 minutes late, +8.3 [+2.3,
  +16.6] 15 minutes late, +7.0 [+2.2, +13.5] 30 minutes late: about US$7-9 a month at 5-30 minutes' delay (with the
  signal hour's volume as the filter instead: +13.8 at 5 minutes, US$14 a month; the filter moves it, it's noisy).
  The best 5 weeks hold 67% of the total on time, 78% at 5 minutes, 85% at 15-30 minutes.
  What it means: PYUSD's rare dislocations are gone in minutes; USDG's halve in 5 minutes; USD1's last tens of
  minutes. The hourly "an hour late" check in the main script also moved the exit an hour and came out near 0, so the
  answer depends on how fast a bot sees the price: a minute-by-minute Jupiter watcher plausibly keeps ~8 bps a trade.
  All of it is one pool's trade prices in 6-7 months, 70-75% from 5 weeks: a lead for a forward test (F2), no more.
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import httpx
import numpy as np

sys.path.insert(0, "research")
import stablecoin_reversion_study as S  # noqa: E402
from beyond_common import ci_str, concentration, week_ci  # noqa: E402

CACHE = Path("data/beyond/gt/minutes")
KS = (0, 1, 5, 15, 30)


def minutes(pool: str, base: bool, start: int) -> dict[int, float]:
    """{minute open time: close} for the 60 minutes from `start` (cached)."""
    CACHE.mkdir(parents=True, exist_ok=True)
    f = CACHE / f"{pool[:8]}_{start}.json"
    if not f.exists():
        for _ in range(6):
            r = httpx.get(f"https://api.geckoterminal.com/api/v2/networks/solana/pools/{pool}/ohlcv/minute",
                          params={"aggregate": 1, "limit": 70, "currency": "token",
                                  "token": "base" if base else "quote",
                                  "before_timestamp": start + 3600}, timeout=30)
            time.sleep(4)
            if r.status_code == 200:
                f.write_text(json.dumps(r.json()["data"]["attributes"]["ohlcv_list"]))
                break
            if r.status_code == 401:        # older than the free tier's 180 days: no minute data, ever
                f.write_text("[]")
                break
            time.sleep(10)
        else:
            return {}
    return {int(x[0]): x[4] for x in json.loads(f.read_text())}


def main() -> None:
    v = S.FROZEN
    combined = {k: [] for k in KS}       # (entry time, exit time, net) for one balance across the coins
    for sym in S.MINTS:
        d = json.loads((S.GT_DIR / f"{sym}_USDC_1h.json").read_text())
        rows = np.array(d["rows"])
        t, o, c = rows[:, 0], rows[:, 1], rows[:, 2]
        base = S.gt_pool_base_is(sym, d["pool"])
        out = S.simulate(t, o, c, S.THETAS[v[0]], v[1], v[2], 0, 1e12)
        pos = {int(x): i for i, x in enumerate(t)}
        res = {k: [] for k in KS}
        tt = {k: [] for k in KS}
        for t_e, net, side, hold in out:
            e = pos[int(t_e)]                    # the entry bar; its open is the signal hour's close
            p_in0 = o[e]
            g0 = net + S.COST
            # the exit price the hourly rule used, recovered from its return
            p_out = p_in0 / (1 + g0) if side > 0 else p_in0 * (1 + g0)
            m = minutes(d["pool"], base, int(t_e))
            if not m:
                continue
            vol_ok = rows[e, 3] >= 1000      # the entry hour's pool volume, as in --solana
            for k in KS:
                before = [mt for mt in m if mt < t_e + k * 60]
                p = m[max(before)] if before else p_in0
                g = p / p_out - 1 if side > 0 else p_out / p - 1
                res[k].append(g - S.COST)
                tt[k].append(t_e)
                if vol_ok:
                    combined[k].append((t_e, t_e + hold * 3600, g - S.COST))
        n = len(res[0])
        line = ", ".join(f"{k} min {ci_str(week_ci(tt[k], res[k]), 1e4, ' bps')}" for k in KS if res[k])
        print(f"{sym}: {n} of {len(out)} trades with minute data; entry late by {line}")
    span = 6.9   # months the three pools' candles have in common (Mar 31 - Oct 26, 2026)
    for k in KS:
        free, taken = -1, []
        for t0, t1, net in sorted(combined[k]):
            if t0 >= free:
                taken.append((t0, net))
                free = t1
        ci = week_ci([x[0] for x in taken], [x[1] for x in taken])
        print(f"   one US$1,000 balance, entry hours with US$1,000+ volume, entry {k} min late: {len(taken)} trades, "
              f"{ci_str(ci, 1e4, ' bps')}, {sum(x[1] for x in taken) * 1000 / span:+.2f} US$ a month; best 5 weeks "
              f"{concentration([x[0] for x in taken], [x[1] for x in taken])['share_top']:.0%} of the total")


if __name__ == "__main__":
    main()
