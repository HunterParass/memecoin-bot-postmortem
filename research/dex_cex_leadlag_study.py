"""Does Jupiter's SOL price lag the exchanges by enough to trade on: buy (or sell) SOL on Jupiter seconds after
Binance moves, and close the trade once Jupiter has caught up? (Oct 26; research/BEYOND_MEMECOINS_OCT26.md,
candidate "DEX/CEX lead-lag")

MECHANISM: price discovery for SOL happens on the big order books (Binance spot and perps). An on-chain pool only
moves when someone trades against it, so a stale pool sells SOL too cheaply after the exchanges rise. The other side:
the pool's liquidity providers (the loss is known as LVR). Who competes: arbitrage searchers landing in the same slot
through Jito bundles, and since 2025 the "prop AMMs" (HumidiFi, SolFi, Tessera, ZeroFi, Kipseli...) that reprice
from their own market feed every slot. A retail bot sees Binance over the public internet ~1 s late and lands a
transaction 1-2 s after deciding.

DATA: research/beyond_recorder.py, Oct 26 from 02:04 UTC: Binance's best bid/ask (SOLUSDT, USDCUSDT) and Coinbase's
(SOL-USD) about every second, and Jupiter quotes (lite-api.jup.ag) alternating every ~1.4 s between selling 5 SOL
for USDC and buying SOL with 500 USDC (a size inside the account range). No archive keeps Jupiter quotes; this test is
only as long as the recording.
  fair price F = Binance SOLUSDT mid / USDCUSDT mid (USDC a SOL); Jupiter's sell price = USDC out / 5; buy price =
  500 / SOL out (the quotes include every pool fee and the price impact at that size).

THE RULE FAMILY (one position at a time):
  at each exchange tick tau: m = log F(tau) - log F(tau - L);
    m >= +THETA: buy SOL on Jupiter at the first BUY quote requested at least 1.0 s after tau (the bot's reaction and
                 landing), sell at the first SELL quote requested at least HOLD s after the buy;
    m <= -THETA: sell SOL at the first SELL quote >= 1.0 s after tau, buy it back at the first BUY quote HOLD s later;
  net = the round trip's return - 0.5 bp (2 x ~0.000105 SOL of base and priority fees on 5 SOL);
  L in {3, 10, 30} s, THETA in {5, 10, 20} bps, HOLD in {10, 30, 120} s: 27 versions.
  For scale: a round trip at a random moment (buy, then sell HOLD s later) is the cost of the spread.

PRE-REGISTERED (written Oct 26 02:25 UTC, before any of the recording was read beyond a sanity check of its format):
  TRAIN  quotes from 02:05 to 04:05 UTC: all 27 versions; the pick is the highest mean net a trade among versions with
         20+ trades; frozen in FROZEN before TEST is read.
  TEST   04:05 to 07:05 UTC, read once: EDGE if the mean net a trade has a 95% interval above 0 (resampling 10-minute
         blocks: there is no week to resample in a few hours) with 30+ trades; otherwise NO EDGE.
  After the verdict, deciding nothing: how far Jupiter's mid strays from F, and whether the exchange move over L
  seconds predicts Jupiter's next move at all (the slope), on the whole recording.

  python research/dex_cex_leadlag_study.py data/beyond/rec_20261026_0204.jsonl --train | --test | --replicate

RESULTS
  TRAIN (02:05-04:05 UTC Oct 26, read 04:07; a quiet Monday-morning market: 10+ bp moves in 3-10 s happened 2-11
  times): a random round trip cost -0.50 bps at a 10 s hold, -0.80 at 30 s, -1.99 at 120 s (Jupiter's SOL spread at
  5 SOL is about half a bp). Following the exchange did worse than random at short holds (L 10 s, theta 5 bps,
  hold 10 s: 119 trades, -1.13 bps [-1.84, -0.46]; L 30 s, theta 5, hold 10 s: -0.61 [-1.10, -0.12]): Jupiter's
  price had already moved. Versions with 20+ trades: -3.54 to +1.29 bps. Pick L 30 s, theta 5 bps, hold 120 s (48
  trades, +1.29 bps [-1.32, +4.53]); frozen 04:08 UTC.
  TEST (04:05-07:05 UTC, read once at 07:07): 55 trades (31 buys first, 24 sales first), net +2.65 bps [+0.10,
  +5.35] -> EDGE as registered; a random round trip with the same hold +0.36 bps.
  After the verdict (whole recording, deciding nothing): Jupiter's mid sits within -0.9 to +0.9 bps of the exchange
  price (5th-95th, median 0.0); its spread at 5 SOL is under half a bp. Jupiter's move beyond the exchange's, against
  the exchange's last L seconds: slope +0.14 after 3 s moves (a 5 bp move leaves ~0.7 bp to catch up, less than a
  round trip costs), +0.02 to +0.04 after 10 s, -0.002 to +0.009 after 30 s. So the frozen rule (30 s moves) did not
  catch a stale Jupiter price: whatever it earned was SOL's own move continuing for 2 minutes, in one 3-hour window,
  the lower bound +0.10 bps, after a 27-version search and among 9 TEST reads in this round (Bonferroni would not
  pass it).
  REPLICATION, registered 07:08 UTC before any of it was read (the recorder runs to 10:04): the same frozen rule on
  07:05-10:04 UTC (--replicate). It counts as replicated only with the mean net above 0 and its 95% interval
  (10-minute blocks) above 0 with 30+ trades; otherwise the TEST pass is treated as chance.
  REPLICATION (read once at 10:06): 60 trades, net -1.10 bps [-3.18, +0.68] -> NOT REPLICATED (a random round trip
  with the same hold +0.67). TEST and replication together, deciding nothing: 115 trades, +0.70 bps [-1.01, +2.43].
  What it means: NO. Jupiter's SOL price is not stale at any delay a retail bot has: it sits within a bp of
  Binance's and keeps nothing to catch up after 10-30 s; the prop AMMs reprice every slot. The one pass was chance
  (one of 27 versions, one 3-hour window). Variants tried: 27.
  TOKENS (--tokens on data/beyond/tokens_20261026_1006.jsonl, 42 minutes from 10:06 UTC, ~220 Jupiter mids each,
  descriptive, deciding nothing):
    JUP: Jupiter's mid -4.6 to +3.8 bps from Binance's (5th-95th); round trip at US$500 3.0 bps; after Binance's last
    3 s, Jupiter's next 10 s go a further 0.41 of that move (0.36 over 30 s), after 10 s 0.10, after 30 s ~0. A real
    partial lag, but a 3 s move must be ~8 bps or more before the catch-up beats the round trip, which is rare for JUP.
    WIF: round trip at US$500 41 bps; slopes -0.21 to +0.09. Nothing a retail bot could pay for.
  What it means: the lag grows as the token gets thinner, and so does the cost of trading it; on these two, the cost
  wins.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone

import numpy as np

sys.path.insert(0, "research")
from beyond_common import ci_str, week_ci  # noqa: E402

DAY = datetime(2026, 10, 26, tzinfo=timezone.utc).timestamp()
TRAIN = (DAY + 2 * 3600 + 300, DAY + 4 * 3600 + 300)
TEST = (DAY + 4 * 3600 + 300, DAY + 7 * 3600 + 300)
REPLICATE = (DAY + 7 * 3600 + 300, DAY + 10 * 3600 + 240)    # registered 07:08 UTC, before it was read
LS, THETAS, HOLDS = (3, 10, 30), (0.0005, 0.0010, 0.0020), (10, 30, 120)
REACT = 1.0
FEES = 0.00005
MIN_TRAIN, MIN_TEST = 20, 30
FROZEN: tuple[int, float, int] | None = (30, 0.0005, 120)   # TRAIN's pick, frozen Oct 26 04:08 UTC


def load(path: str):
    cex_t, fair, cb = [], [], []
    bt, bp, st, sp = [], [], [], []
    for line in open(path):
        r = json.loads(line)
        if r["k"] == "cex" and "SOLUSDT" in r and "USDCUSDT" in r:
            cex_t.append(r["tb"])
            fair.append(sum(r["SOLUSDT"]) / sum(r["USDCUSDT"]))
            cb.append(sum(r["CB"]) / 2 if "CB" in r else np.nan)
        elif r["k"] == "jup" and "out" in r:
            if r["side"] == "buy":
                bt.append(r["t0"])
                bp.append(500 / (r["out"] / 1e9))
            else:
                st.append(r["t0"])
                sp.append(r["out"] / 1e6 / 5)
    a = lambda x: np.array(x, float)  # noqa: E731
    return a(cex_t), a(fair), a(cb), a(bt), a(bp), a(st), a(sp)


def simulate(d, L, th, hold, lo, hi):
    cex_t, fair, _, bt, bp, st, sp = d
    out = []
    free = lo
    lf = np.log(fair)
    j0 = np.searchsorted(cex_t, cex_t - L)          # the tick L seconds before each tick
    for i in range(len(cex_t)):
        tau = cex_t[i]
        if tau < free or tau < lo or tau >= hi:
            continue
        k = j0[i]
        if k >= i or cex_t[i] - cex_t[k] > L + 2:
            continue
        m = lf[i] - lf[k]
        if abs(m) < th:
            continue
        if m > 0:      # buy now, sell later
            a = np.searchsorted(bt, tau + REACT)
            if a >= len(bt):
                break
            b = np.searchsorted(st, bt[a] + hold)
            if b >= len(st) or st[b] >= hi:
                break
            g = sp[b] / bp[a] - 1
            done = st[b]
        else:          # sell now, buy back later
            a = np.searchsorted(st, tau + REACT)
            if a >= len(st):
                break
            b = np.searchsorted(bt, st[a] + hold)
            if b >= len(bt) or bt[b] >= hi:
                break
            g = sp[a] / bp[b] - 1
            done = bt[b]
        out.append((tau, g - FEES, 1 if m > 0 else -1))
        free = done
    return out


def random_roundtrip(d, hold, lo, hi):
    _, _, _, bt, bp, st, sp = d
    g = []
    for a in range(len(bt)):
        if not lo <= bt[a] < hi:
            continue
        b = np.searchsorted(st, bt[a] + hold)
        if b < len(st) and st[b] < hi:
            g.append(sp[b] / bp[a] - 1 - FEES)
    return np.array(g)


def tokens(path: str) -> None:
    """Descriptive, deciding nothing: is Jupiter's price for JUP and WIF (US$500) stale against Binance's book?
    The same diagnostics as for SOL: the deviation of Jupiter's mid (a buy quote and the sale just before it) from
    Binance's mid / USDCUSDT, the round trip between them, and the slope of Jupiter's next move beyond Binance's on
    Binance's last L seconds."""
    cex = {}
    jq = {}
    for line in open(path):
        r = json.loads(line)
        if r["k"] == "tcex" and "USDCUSDT" in r:
            u = sum(r["USDCUSDT"]) / 2
            for k, v in r.items():
                if k.endswith("USDT") and k != "USDCUSDT":
                    cex.setdefault(k[:-4], []).append((r["tb"], sum(v) / 2 / u))
        elif r["k"] == "tjup" and "out" in r:
            if r["side"] == "buy":
                px = 500 / (r["out"] / 1e6)
            else:
                px = r["out"] / 1e6 / (r["in"] / 1e6)
            jq.setdefault(r["sym"], []).append((r["t0"], r["side"], px))
    for sym, xs in jq.items():
        ct = np.array([x[0] for x in cex[sym]])
        cf = np.array([x[1] for x in cex[sym]])
        mids, spreads = [], []
        last_sell = None
        for t, side, px in xs:
            if side == "sell":
                last_sell = (t, px)
            elif last_sell and t - last_sell[0] < 3:
                mids.append((t, (px + last_sell[1]) / 2))
                spreads.append(px / last_sell[1] - 1)
        mt = np.array([m[0] for m in mids])
        mv = np.array([m[1] for m in mids])
        dev = (mv / np.interp(mt, ct, cf) - 1) * 1e4
        print(f"{sym}: {len(mids)} Jupiter mids over {(mt[-1] - mt[0]) / 3600:.1f} h; against Binance, bps: 5th "
              f"{np.percentile(dev, 5):+.1f}, median {np.median(dev):+.1f}, 95th {np.percentile(dev, 95):+.1f}; "
              f"round trip (buy / the sale before it - 1) median {np.median(spreads) * 1e4:.1f} bps")
        for L in LS:
            for h in (10, 30):
                x, y = [], []
                for i in range(len(mt) - 1):
                    j = np.searchsorted(mt, mt[i] + h)
                    if j >= len(mt):
                        break
                    f0, fl, f1 = (np.interp(mt[i], ct, cf), np.interp(mt[i] - L, ct, cf), np.interp(mt[j], ct, cf))
                    x.append(np.log(f0 / fl))
                    y.append(np.log(mv[j] / mv[i]) - np.log(f1 / f0))
                slope = np.polyfit(np.array(x), np.array(y), 1)[0]
                print(f"   Binance's last {L:2d} s -> Jupiter's next {h:2d} s beyond Binance's: slope {slope:+.3f} "
                      f"({len(x)} points)")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("path")
    ap.add_argument("--train", action="store_true")
    ap.add_argument("--test", action="store_true")
    ap.add_argument("--replicate", action="store_true", help="the frozen rule on 07:05-10:04 UTC, once")
    ap.add_argument("--tokens", action="store_true", help="the path is a beyond_recorder.py --tokens file")
    a = ap.parse_args()
    if a.tokens:
        tokens(a.path)
        return
    d = load(a.path)
    cex_t, fair, cb, bt, bp, st, sp = d
    print(f"{len(cex_t)} exchange ticks, {len(bt)} Jupiter buy quotes, {len(st)} sell quotes, "
          f"{datetime.fromtimestamp(cex_t[0], timezone.utc):%H:%M} to "
          f"{datetime.fromtimestamp(cex_t[-1], timezone.utc):%H:%M} UTC")
    if a.train:
        lo, hi = TRAIN
        for h in HOLDS:
            g = random_roundtrip(d, h, lo, hi)
            print(f"   a random round trip, hold {h:3d} s: {len(g)} draws, net {np.mean(g) * 1e4:+.2f} bps "
                  f"(median {np.median(g) * 1e4:+.2f})")
        res = []
        for L in LS:
            for th in THETAS:
                for h in HOLDS:
                    tr = simulate(d, L, th, h, lo, hi)
                    tt = np.array([x[0] for x in tr])
                    nn = np.array([x[1] for x in tr])
                    ci = week_ci(tt, nn, block_days=600 / 86400) if len(nn) else (np.nan,) * 3
                    res.append((nn.mean() if len(nn) >= MIN_TRAIN else -9, (L, th, h)))
                    print(f"   L {L:2d} s, theta {th * 1e4:2.0f} bps, hold {h:3d} s: {len(nn):4d} trades, net "
                          f"{ci_str(ci, 1e4, ' bps') if len(nn) else 'none'}")
        best = max(res)
        print(f"PICK: {best[1]}")
        return
    if a.replicate:
        L, th, h = FROZEN
        lo, hi = REPLICATE
        assert cex_t[-1] >= hi - 300, "the recording doesn't cover the replication window yet"
        tr = simulate(d, L, th, h, lo, hi)
        tt = np.array([x[0] for x in tr])
        nn = np.array([x[1] for x in tr])
        ci = week_ci(tt, nn, block_days=600 / 86400) if len(nn) else (np.nan,) * 3
        ok = len(nn) >= MIN_TEST and ci[1] > 0
        print(f"REPLICATION (07:05-10:04 UTC), frozen L {L} s, theta {th * 1e4:.0f} bps, hold {h} s: {len(nn)} trades")
        print(f"   net {ci_str(ci, 1e4, ' bps') if len(nn) else 'none'} a trade -> "
              f"{'REPLICATED' if ok else 'NOT REPLICATED'}")
        g = random_roundtrip(d, h, lo, hi)
        print(f"   a random round trip with the same hold: {np.mean(g) * 1e4:+.2f} bps")
        both = [x for x in simulate(d, L, th, h, *TEST) + tr]
        tb, nb = np.array([x[0] for x in both]), np.array([x[1] for x in both])
        print(f"   TEST and replication together (deciding nothing): {len(nb)} trades, "
              f"{ci_str(week_ci(tb, nb, block_days=600 / 86400), 1e4, ' bps')}")
        return
    if a.test:
        assert FROZEN is not None
        L, th, h = FROZEN
        lo, hi = TEST
        assert cex_t[-1] >= hi - 60, "the recording doesn't cover TEST yet"
        tr = simulate(d, L, th, h, lo, hi)
        tt = np.array([x[0] for x in tr])
        nn = np.array([x[1] for x in tr])
        ci = week_ci(tt, nn, block_days=600 / 86400) if len(nn) else (np.nan,) * 3
        ok = len(nn) >= MIN_TEST and ci[1] > 0
        print(f"TEST (04:05-07:05 UTC), frozen L {L} s, theta {th * 1e4:.0f} bps, hold {h} s: {len(nn)} trades "
              f"({sum(x[2] > 0 for x in tr)} buys first, {sum(x[2] < 0 for x in tr)} sales first)")
        print(f"   net {ci_str(ci, 1e4, ' bps') if len(nn) else 'none'} a trade -> {'EDGE' if ok else 'NO EDGE'}")
        g = random_roundtrip(d, h, lo, hi)
        print(f"   a random round trip with the same hold: {np.mean(g) * 1e4:+.2f} bps")
        # diagnostics on the whole recording
        lo, hi = cex_t[0], cex_t[-1]
        jm_t, jm = [], []
        for i in range(len(bt)):
            k = np.searchsorted(st, bt[i])
            if 0 < k < len(st) and bt[i] - st[k - 1] < 2:
                jm_t.append(bt[i])
                jm.append((bp[i] + sp[k - 1]) / 2)
        jm_t, jm = np.array(jm_t), np.array(jm)
        f_at = np.interp(jm_t, cex_t, fair)
        dev = (jm / f_at - 1) * 1e4
        prev = np.searchsorted(st, bt) - 1
        spread = [bp[i] / sp[k] - 1 for i, k in enumerate(prev) if k >= 0]
        print(f"AFTER THE VERDICT: Jupiter's mid (a buy and the sale just before it) against F, bps: 5th "
              f"{np.percentile(dev, 5):+.1f}, median {np.median(dev):+.1f}, 95th {np.percentile(dev, 95):+.1f}; "
              f"spread (buy / the sale before it - 1) median {np.median(spread) * 1e4:.2f} bps")
        for L2 in LS:
            for h2 in HOLDS:
                x, y = [], []
                for i in range(len(jm_t) - 1):
                    t0 = jm_t[i]
                    j = np.searchsorted(jm_t, t0 + h2)
                    if j >= len(jm_t):
                        break
                    x.append(np.log(np.interp(t0, cex_t, fair) / np.interp(t0 - L2, cex_t, fair)))
                    f0, f1 = np.interp(t0, cex_t, fair), np.interp(jm_t[j], cex_t, fair)
                    y.append(np.log(jm[j] / jm[i]) - np.log(f1 / f0))
                x, y = np.array(x), np.array(y)
                slope = np.polyfit(x, y, 1)[0]
                print(f"   L {L2:2d} s -> the next {h2:3d} s: Jupiter's move beyond the exchange's, slope on the "
                      f"exchange's last move {slope:+.3f} ({len(x)} points)")


if __name__ == "__main__":
    main()
