"""Liquid-staking tokens (LSTs) below their redemption value: is there a discount a patient holder can buy and redeem,
beyond JitoSOL? (Oct 26; research/BEYOND_MEMECOINS_OCT26.md, candidate "LST discount"; Ideas #345 for JitoSOL)

MECHANISM: an LST is a claim on staked SOL. Its pool can be redeemed two ways: withdraw a stake account (a fee, most
pools 0.1%; Marinade's delayed unstake 0.2%; then ~1 epoch, 2-3 days, to deactivate) or, where the reserve allows,
take SOL at once (a fee). A seller who wants SOL now sells below the value; a buyer who can wait buys and redeems.
The other side is the impatient seller. Arbitrage by routers (Sanctum's stake-account routes, Jupiter's
"Sanctum"/"VaultLiquidUnstake" venues) should hold the price inside [value x (1 - fee), value] at all times.

DATA:
  --live     research/beyond_recorder.py's sweeps (every 20 min from Oct 26 02:04 UTC): for 12 LSTs the Jupiter price
             buying with 1 and 10 SOL and selling 10 SOL's worth back, every SPL stake pool's value and fees read from
             its account on the public RPC, and Marinade's mSOL price (on-chain state, 1.41429 SOL on Oct 26; its
             delayed-unstake fee read from the same account: 2,000 bp-cents = 0.2%). INF (Sanctum's multi-LST pool) has
             no single redemption value here and is shown only as a round trip.
  --history  JitoSOL, the largest: its pool's daily SOL per token from Jito's stats API (kobe.mainnet.jito.network,
             TVL / supply; matches the on-chain value, 1.30822 on Oct 26) interpolated linearly between snapshots, and
             the hourly candles of the deepest JitoSOL/SOL pool (Orca, GeckoTerminal: the last 180 days).

THE RULE (one setting, nothing to fit except the margin): buy JitoSOL when its price is under value x (1 - 0.1%)
by at least MARGIN, redeem by withdrawing a stake account; the gain is value x (1 - 0.1%) / price - 1, less 1 bp of
transaction costs. MARGIN in {0, 3, 5} bps: 3 versions.
PRE-REGISTERED (Oct 26, before any history was read):
  TRAIN  the first half of the 180 days: the hours the rule could buy at the candle's CLOSE (the price an hour ends
         at, a fill one could have had), for each margin; the margin with the highest total gain is frozen.
  TEST   the second half, read once: EDGE if the frozen margin's mean gain a buy has a 95% interval (resampling weeks)
         above 0 AND it buys in at least 4 different weeks (a few one-off prints aren't a strategy). Hourly LOWS are
         shown beside it as an upper bound nobody could count on.
  AMENDED after TRAIN's first read and before TEST (Oct 26): the first TRAIN read counted every buyable hour (161 at
  margin 0, mostly the same episodes back to back), which a 1-10 SOL account can't do: a buy is redeemed through a
  stake account that unstakes for ~1 epoch. Both halves now take one position at a time, locked 72 h after a buy,
  and the margin is picked again on TRAIN under that rule (3 more versions read: 6 in all).

  python research/lst_discount_study.py --live data/beyond/rec_20261026_0204.jsonl
  python research/lst_discount_study.py --history

RESULTS (Oct 26; FROZEN written before the TEST half was read; nothing committed, per the task)
  LIVE (--live, 22 sweeps 02:04-09:43 UTC; median discount to the redemption value at 1 / 10 SOL; buy-and-redeem
  gain at 10 SOL after the fee and 1 bp, median and best sweep; 10 SOL in and straight out):
    JitoSOL +10.1 / +10.1 bps, gain -0.9 (best -0.5), round trip -0.3 | mSOL +16.6 / +16.6, -4.4 (-4.3), -0.3
    jupSOL +6.6 / +6.5, -4.5 (-4.3), -0.1 | bSOL +8.4 / +8.2, -2.8 (-2.6), -0.6 | PSOL +9.7 / +9.7, -1.3 (-1.0), -0.5
    hSOL +5.5 / +2.0, -9.0 (-8.4), -7.7 | vSOL +5.4 / +5.0, -6.0 (-6.0), -2.9 | BNSOL, dSOL, bbSOL at value, -11
    (their buy route is the pool's own deposit) | JSOL at value, -38 (a 0.38% fee) | INF round trip -2.3
    Every LST sits inside [value x (1 - fee), value]; the big ones a fraction of a bp from its lower edge.
  HISTORY (--history, JitoSOL/SOL Orca, 4,999 hours Mar 31 - Oct 26): the close's discount to value, 5th-95th
  +2.0 to +10.9 bps, 99th +13.6, max +104.3.
    TRAIN (first half), unlocked (as first registered): margin 0 bps, 161 buyable hours, +5.0 bps mean; 3 bps 29
    hours +24.3; 5 bps 24 hours +28.6. Under the 72 h lock (amended before TEST): 0 bps 21 buys +4.6; 3 bps 13 buys
    +24.4; 5 bps 13 buys +26.6 -> pick 5 bps.
    TEST (second half), frozen 5 bps: 7 buys in 6 weeks, +17.7 bps [+11.8, +23.0] -> EDGE as registered; the lows
    (an upper bound) 25 hours, +29.5.
    After the verdict: the 7 TEST hours traded US$0-130 in the pool (median US$8; 0 of 7 reached US$1,000), each
    close a single small trade, the next hour's close back at +6.3 bps (median), inside the band; TRAIN's 13: median
    US$9, 1 of 13 reached US$1,000. No 10 SOL fill existed at those prices.
  What it means: NO. The band [value x (1 - fee), value] holds at any size that matters, as Ideas #345 found for
  JitoSOL: routers (Sanctum's stake-account routes, Jupiter's liquid-unstake venues) arbitrage it. The registered
  "EDGE" is candle prints. Variants tried: 6.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

import httpx
import numpy as np

sys.path.insert(0, "research")
from beyond_common import ci_str, week_ci  # noqa: E402

GT_DIR = Path("data/beyond/gt")
POOL = "Hp53XEtt4S8SvPCXarsLSdGfZBuUr5mMmZmX2DRNXQKp"   # Orca JitoSOL/SOL, the deepest (US$5.7M, Oct 26)
JITOSOL = "J1toso1uCk3RLmjorhTtrVwY9HJ7X8V9yYac6Y7kGCPn"
FEE, TX = 0.001, 0.0001
MARGINS = (0.0, 0.0003, 0.0005)
FROZEN: float | None = 0.0005   # TRAIN's pick under the 72 h lock (Oct 26)
LOCK_H = 72   # amendment before TEST (Oct 26): a buy holds the account's stake ~1 epoch while it unstakes
MARINADE_DELAYED_FEE = 0.002


def live(path: str) -> None:
    rows = [json.loads(x) for x in open(path)]
    sw = [r for r in rows if r["k"] == "sweep"]
    print(f"{len(sw)} sweeps, {datetime.fromtimestamp(sw[0]['t'], timezone.utc):%Y-%m-%d %H:%M} to "
          f"{datetime.fromtimestamp(sw[-1]['t'], timezone.utc):%H:%M} UTC")
    by = defaultdict(lambda: defaultdict(list))
    for s in sw:
        for name, q in s["lst"].items():
            if name == "mSOL":
                value, fee = s.get("marinade_msol_price"), MARINADE_DELAYED_FEE
            elif name in s["pools"]:
                p = s["pools"][name]
                value, fee = p["lamports"] / p["supply"], p["stake_withdrawal_fee"]
            else:
                value, fee = None, None
            for size in ("buy1", "buy10"):
                b = q[size]
                if "out" in b and value:
                    price = b["in"] / b["out"]                  # SOL paid a token
                    by[name][f"disc_{size}"].append(1 - price / value)
                    by[name][f"arb_{size}"].append(value * (1 - fee) / price - 1 - TX)
            if "out" in q["buy10"] and "out" in q["sell10"]:
                by[name]["roundtrip10"].append(q["sell10"]["out"] / q["buy10"]["in"] - 1)
            by[name]["fee"].append(fee if fee is not None else float("nan"))
    print(f"{'LST':8s} {'fee':>6s} {'discount at 1 SOL':>18s} {'at 10 SOL':>14s} {'buy+redeem gain, 10 SOL':>26s}"
          f" {'best':>7s} {'round trip':>11s}")
    for name, d in by.items():
        def s(k, f=np.median):
            v = d.get(k)
            return f"{f(v) * 1e4:+.1f}" if v else "n/a"
        print(f"{name:8s} {np.nanmedian(d['fee']) * 100:5.2f}% {s('disc_buy1'):>14s} bps {s('disc_buy10'):>10s} bps"
              f" {s('arb_buy10'):>22s} bps {s('arb_buy10', np.max):>7s} {s('roundtrip10'):>8s} bps")
    print("  discount = 1 - the price paid / the redemption value (median over sweeps); "
          "gain = value x (1 - fee) / price"
          " - 1 - 1 bp; best = the best sweep; round trip = 10 SOL in and straight back out")


def jito_history(start: str, end: str) -> list[tuple[float, float]]:
    r = httpx.post("https://kobe.mainnet.jito.network/api/v1/stake_pool_stats", timeout=60, json={
        "bucket_type": "Daily", "range_filter": {"start": start, "end": end},
        "sort_by": {"field": "BlockTime", "order": "Asc"}}).json()
    out = []
    for a, b in zip(r["tvl"], r["supply"]):
        t = datetime.fromisoformat(a["date"].replace("Z", "+00:00")).timestamp()
        out.append((t, a["data"] / 1e9 / b["data"]))
    return out


def gt_hourly() -> list:
    GT_DIR.mkdir(parents=True, exist_ok=True)
    f = GT_DIR / "JitoSOL_SOL_orca_1h.json"
    if f.exists():
        return json.loads(f.read_text())
    c = httpx.Client(timeout=30)
    rows, before = {}, int(time.time())
    for _ in range(6):
        r = c.get(f"https://api.geckoterminal.com/api/v2/networks/solana/pools/{POOL}/ohlcv/hour",
                  params={"aggregate": 1, "limit": 1000, "currency": "token", "before_timestamp": before})
        time.sleep(3)
        if r.status_code != 200:
            break
        lst = r.json()["data"]["attributes"]["ohlcv_list"]
        if not lst:
            break
        for t, o, h, lo, cl, v in lst:
            rows[t] = (t, o, h, lo, cl, v)
        before = min(rows) - 1
    out = [rows[t] for t in sorted(rows)]
    f.write_text(json.dumps(out))
    return out


def history() -> None:
    bars = np.array(gt_hourly())
    mf = GT_DIR / "JitoSOL_SOL_orca_meta.json"
    for _ in range(6):
        if mf.exists():
            break
        r = httpx.get(f"https://api.geckoterminal.com/api/v2/networks/solana/pools/{POOL}", timeout=30)
        if r.status_code == 200:
            mf.write_text(r.text)
        else:
            time.sleep(10)          # GeckoTerminal's 30-a-minute limit
    meta = json.loads(mf.read_text())
    base = meta["data"]["relationships"]["base_token"]["data"]["id"]
    assert base == f"solana_{JITOSOL}", base      # prices are JitoSOL in SOL
    t0 = datetime.fromtimestamp(bars[0, 0] - 3 * 86400, timezone.utc).strftime("%Y-%m-%dT00:00:00Z")
    t1 = datetime.fromtimestamp(time.time() + 86400, timezone.utc).strftime("%Y-%m-%dT00:00:00Z")
    jh = np.array(jito_history(t0, t1))
    value = np.interp(bars[:, 0] + 1800, jh[:, 0], jh[:, 1])     # the value mid-hour
    t, close, low, vol = bars[:, 0], bars[:, 4], bars[:, 3], bars[:, 5]
    disc = 1 - close / value
    print(f"JitoSOL/SOL (Orca), {len(t)} hours {datetime.fromtimestamp(t[0], timezone.utc):%Y-%m-%d} to "
          f"{datetime.fromtimestamp(t[-1], timezone.utc):%Y-%m-%d}; Jito value snapshots: {len(jh)}")
    print(f"   discount of the hourly close to the value, bps: 5th {np.percentile(disc, 5) * 1e4:+.1f}, median "
          f"{np.median(disc) * 1e4:+.1f}, 95th {np.percentile(disc, 95) * 1e4:+.1f}, 99th "
          f"{np.percentile(disc, 99) * 1e4:+.1f}, max {disc.max() * 1e4:+.1f}")
    mid = t[0] + (t[-1] - t[0]) / 2

    def buys(margin, prices, lo, hi, lock=LOCK_H):
        """The buyable hours, one position at a time: a buy locks the stake for `lock` hours while it unstakes."""
        m = (t >= lo) & (t < hi)
        gain = value * (1 - FEE) / prices - 1 - TX
        ok = np.nonzero(m & (gain >= margin))[0]
        keep, free_at = [], -1.0
        for i in ok:
            if t[i] >= free_at:
                keep.append(i)
                free_at = t[i] + lock * 3600
        keep = np.array(keep, int)
        return t[keep], gain[keep]

    print("TRAIN (first half):")
    best = None
    for mg in MARGINS:
        tt, g = buys(mg, close, t[0], mid)
        tl, gl = buys(mg, low, t[0], mid)
        wk = len(set((tt // (7 * 86400)).astype(int)))
        print(f"   margin {mg * 1e4:.0f} bps: {len(tt)} hours buyable at the close in {wk} weeks, mean gain "
              f"{(g.mean() * 1e4 if len(g) else 0):+.1f} bps, total {g.sum() * 1e4:+.0f} bps; at the lows {len(tl)} "
              f"hours")
        if best is None or g.sum() > best[1]:
            best = (mg, g.sum())
    print(f"   PICK: margin {best[0] * 1e4:.0f} bps")
    if FROZEN is None:
        return
    tt, g = buys(FROZEN, close, mid, 1e12)
    tl, gl = buys(FROZEN, low, mid, 1e12)
    wk = len(set((tt // (7 * 86400)).astype(int)))
    ci = week_ci(tt, g) if len(g) else (np.nan,) * 3
    ok = len(g) and ci[1] > 0 and wk >= 4
    print(f"TEST (second half), frozen margin {FROZEN * 1e4:.0f} bps: {len(tt)} hours buyable at the close in {wk} "
          f"weeks; gain {ci_str(ci, 1e4, ' bps') if len(g) else 'none'} -> {'EDGE' if ok else 'NO EDGE'}")
    low_bps = gl.mean() * 1e4 if len(gl) else 0
    print(f"   at the hourly lows (an upper bound): {len(tl)} hours, mean {low_bps:+.1f} bps")
    if len(g):
        print(f"   at 10 SOL a buy, one buy per buyable hour: {g.sum() * 10:.4f} SOL over the half, "
              f"{g.sum() * 10 / ((t[-1] - mid) / (30 * 86400)):.4f} SOL a month")
    # AFTER THE VERDICT (deciding nothing; it changes the reading, not the registered verdict): could 10 SOL have
    # been filled there? The pool's volume in each buyable hour, and the next hour's discount.
    pos = {int(x): i for i, x in enumerate(t)}
    for lab, a_, b_ in (("TRAIN", t[0], mid), ("TEST", mid, 1e12)):
        tt, g = buys(FROZEN, close, a_, b_)
        vols = [vol[pos[int(x)]] for x in tt]
        nxt = [1 - close[pos[int(x)] + 1] / value[pos[int(x)] + 1] for x in tt if pos[int(x)] + 1 < len(t)]
        big = sum(v >= 1000 for v in vols)
        print(f"   {lab}: the buyable hours' pool volume: median US${np.median(vols):,.0f}, max US${max(vols):,.0f}; "
              f"{big} of {len(tt)} traded US$1,000+ (a 10 SOL buy); the next hour's close was "
              f"{np.median(nxt) * 1e4:+.1f} bps under value (median), back inside the {FEE * 1e4:.0f} bps band")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--live")
    ap.add_argument("--history", action="store_true")
    a = ap.parse_args()
    if a.live:
        live(a.live)
    if a.history:
        history()


if __name__ == "__main__":
    main()
