"""JLP, Jupiter's perpetuals liquidity token: does it earn more than the SOL/ETH/BTC basket it holds, after the
traders' gains and losses? (Oct 26; research/BEYOND_MEMECOINS_OCT26.md, candidate "JLP")

MECHANISM: JLP is the pool Jupiter's perpetual-futures traders borrow from and trade against. Its holders own a basket
(by Jupiter's targets roughly 45-50% SOL, ~10% ETH, ~10-13% BTC, the rest USDC/USDT) and receive 75% of the traders'
fees (opening/closing, price impact, hourly borrow fees), and they take the other side of the traders' profit and
loss. Who pays: leveraged traders, in fees, and in their net losses if they lose. The holder keeps the basket's market
risk (the owner can't hedge it: no shorting), so the edge is only what JLP earns BEYOND the basket. A Solana token,
bought and sold through Jupiter; Jupiter's terms list restricted jurisdictions (the US, China, Singapore and sanctioned
regions, as reported Oct 26); Canada is not among them.

DATA: JLP's daily USD price from DefiLlama (coins.llama.fi chart, Nov 2023 - Oct 2026; quoted to 2 decimals until
mid-2024, so early daily returns carry up to +-0.3% of rounding noise, noise and not bias); SOL, ETH and BTC from
Binance's 1-hour candles (data.binance.vision), the open nearest each JLP time stamp.

THE TEST (one model, nothing else tried):
  daily return of JLP = alpha + b_SOL x SOL's + b_ETH x ETH's + b_BTC x BTC's + noise, over the same intervals.
PRE-REGISTERED (written before any JLP return was read, Oct 26):
  TRAIN  Jan 2024 - Dec 2024: ordinary least squares fixes the three betas (frozen in FROZEN).
  TEST   Jan 2025 - Sep 2026, read once with the frozen betas: the daily excess = JLP's return - the betas x the coins'
         returns. EDGE if its mean has a 95% interval (resampling whole calendar weeks) above 0; otherwise NO EDGE.
  Also shown, deciding nothing: TEST's own fitted betas (did the mix change?), JLP's total return and worst drawdown
  against the basket's, and the excess by quarter.
COSTS: a buy and a sale through Jupiter (quoted live in --quote); over a hold of months they are a few bps a month.

  python research/jlp_basket_study.py --train | --test | --quote

RESULTS (run Oct 26; FROZEN written before --test ran; nothing committed, per the task)
  TRAIN (2024), 364 days: alpha +17.0 bps a day; b_SOL 0.194, b_ETH 0.062, b_BTC 0.053; R^2 0.57 (JLP +132% in
  2024 against SOL +78%). The low betas aren't a timing artefact (adding the coins' previous and next days moves the
  summed betas to SOL 0.14, ETH 0.08, BTC 0.11): traders' net long positions offset much of what the pool holds, and
  the 2-decimal prices of early 2024 add noise.
  TEST (Jan 2025 - Sep 2026), 633 days, frozen betas: excess +4.34 bps [-2.81, +11.49] a day = +15.8% a year
  [-10.3, +41.9] -> NO EDGE. TEST's own fit is tighter (R^2 0.98, b_SOL 0.38, b_ETH 0.06, b_BTC 0.19) and gives
  alpha +4.1 bps a day too. By quarter: +9%, +51%, +43%, -31%, -34%, -3%, +76% a year: the traders won for half a
  year (Q4 2025 - Q1 2026). JLP +18% (worst drawdown -45%) while the beta basket did -1% (-28%) and SOL -35%.
  The best 5 of 92 weeks hold 99% of TEST's total excess; without them +0.1 bps a day.
  A Jupiter round trip at US$1,000 costs 3 bps (--quote, Oct 26).
  What it means: being the house against Jupiter's perps traders earned a lot in 2024 and an uncertain ~+16% a year
  beyond its market exposure since, with half-year losing spells and a -45% drawdown (most of it SOL). An
  investment with market risk the owner can't hedge, not a trading edge. One model, no variants.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import httpx
import numpy as np

sys.path.insert(0, "research")
from beyond_common import ci_str, concentration, load_spot, ts, week_ci  # noqa: E402

JLP = "27G8MtK7VtTcCHkpASjSDdkWWYfoqT6ggEuKidVJidD4"
USDC = "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"
CACHE = Path("data/beyond/jlp_defillama.json")
TRAIN = (ts(2024), ts(2025))
TEST = (ts(2025), ts(2026, 10))
FROZEN: tuple[float, float, float, float] | None = (0.001701, 0.1939, 0.0617, 0.0533)   # TRAIN (2024), Oct 26


def jlp_prices() -> np.ndarray:
    if not CACHE.exists():
        out, start = {}, int(ts(2023, 11, 20))
        while start < time.time():
            r = httpx.get(f"https://coins.llama.fi/chart/solana:{JLP}", params={"start": start, "span": 300,
                                                                                 "period": "1d"}, timeout=60).json()
            ps = list(r["coins"].values())[0]["prices"]
            for p in ps:
                out[p["timestamp"]] = p["price"]
            if not ps:
                break
            start = max(out) + 3600
            time.sleep(1)
        CACHE.parent.mkdir(parents=True, exist_ok=True)
        CACHE.write_text(json.dumps(sorted(out.items())))
    return np.array(json.loads(CACHE.read_text()), float)


def aligned():
    j = jlp_prices()
    coins = {}
    for s in ("SOLUSDT", "ETHUSDT", "BTCUSDT"):
        a = load_spot(s, "1h")
        coins[s] = dict(zip(a[:, 0].astype(int), a[:, 1]))
    rows = []
    for (t0, p0), (t1, p1) in zip(j[:-1], j[1:]):
        h0, h1 = int(round(t0 / 3600)) * 3600, int(round(t1 / 3600)) * 3600
        if not 0.5 * 86400 <= h1 - h0 <= 1.5 * 86400:
            continue
        try:
            rs = [coins[s][h1] / coins[s][h0] - 1 for s in ("SOLUSDT", "ETHUSDT", "BTCUSDT")]
        except KeyError:
            continue
        rows.append((t0, p1 / p0 - 1, *rs))
    return np.array(rows)


def fit(a: np.ndarray):
    X = np.column_stack([np.ones(len(a)), a[:, 2], a[:, 3], a[:, 4]])
    beta, *_ = np.linalg.lstsq(X, a[:, 1], rcond=None)
    resid = a[:, 1] - X @ beta
    r2 = 1 - resid.var() / a[:, 1].var()
    return beta, r2


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--train", action="store_true")
    ap.add_argument("--test", action="store_true")
    ap.add_argument("--quote", action="store_true")
    a = ap.parse_args()
    if a.quote:
        c = httpx.Client(timeout=30)
        b = c.get("https://lite-api.jup.ag/swap/v1/quote", params={"inputMint": USDC, "outputMint": JLP,
                                                                   "amount": 1_000_000_000, "slippageBps": 50}).json()
        time.sleep(2)
        s = c.get("https://lite-api.jup.ag/swap/v1/quote", params={"inputMint": JLP, "outputMint": USDC,
                                                                   "amount": b["outAmount"], "slippageBps": 50}).json()
        print(f"US$1,000 -> {int(b['outAmount']) / 1e6:.4f} JLP via {[p['swapInfo']['label'] for p in b['routePlan']]}"
              f" -> US${int(s['outAmount']) / 1e6:.2f} back: a round trip of "
              f"{(int(s['outAmount']) / 1e9 - 1) * 1e4:+.1f} bps")
        return
    d = aligned()
    print(f"{len(d)} daily intervals {datetime.fromtimestamp(d[0, 0], timezone.utc):%Y-%m-%d} to "
          f"{datetime.fromtimestamp(d[-1, 0], timezone.utc):%Y-%m-%d}")
    tr = d[(d[:, 0] >= TRAIN[0]) & (d[:, 0] < TRAIN[1])]
    if a.train:
        beta, r2 = fit(tr)
        print(f"TRAIN (2024): {len(tr)} days; alpha {beta[0] * 1e4:+.1f} bps a day; b_SOL {beta[1]:.3f}, b_ETH "
              f"{beta[2]:.3f}, b_BTC {beta[3]:.3f}; R^2 {r2:.2f}")
        print(f"FREEZE: ({beta[0]:.6f}, {beta[1]:.4f}, {beta[2]:.4f}, {beta[3]:.4f})")
        return
    if a.test:
        assert FROZEN is not None
        _, bs, be, bb = FROZEN
        te = d[(d[:, 0] >= TEST[0]) & (d[:, 0] < TEST[1])]
        exc = te[:, 1] - (bs * te[:, 2] + be * te[:, 3] + bb * te[:, 4])
        ci = week_ci(te[:, 0], exc)
        print(f"TEST (Jan 2025 - Sep 2026), frozen betas SOL {bs:.3f} ETH {be:.3f} BTC {bb:.3f}: {len(te)} days")
        print(f"   excess {ci_str(ci, 1e4, ' bps')} a day = {ci[0] * 365 * 100:+.1f}% a year "
              f"[{ci[1] * 365 * 100:+.1f}, {ci[2] * 365 * 100:+.1f}] -> {'EDGE' if ci[1] > 0 else 'NO EDGE'}")
        beta2, r2 = fit(te)
        print(f"   (deciding nothing) TEST's own fit: alpha {beta2[0] * 1e4:+.1f} bps a day, b_SOL {beta2[1]:.3f}, "
              f"b_ETH {beta2[2]:.3f}, b_BTC {beta2[3]:.3f}, R^2 {r2:.2f}")
        jl = np.cumprod(1 + te[:, 1])
        bk = np.cumprod(1 + bs * te[:, 2] + be * te[:, 3] + bb * te[:, 4])
        dd = lambda x: (x / np.maximum.accumulate(x) - 1).min()  # noqa: E731
        print(f"   JLP {jl[-1] - 1:+.0%} (worst drawdown {dd(jl):.0%}); the beta basket {bk[-1] - 1:+.0%} "
              f"(worst {dd(bk):.0%}); SOL alone {np.prod(1 + te[:, 2]) - 1:+.0%}")
        cc = concentration(te[:, 0], exc)
        print(f"   the best 5 of {cc['weeks']} weeks: {cc['share_top']:.0%} of the total excess; without them "
              f"{cc['mean_without_top'] * 1e4:+.1f} bps a day")
        print(f"   US$1,000 in JLP: excess {ci[0] * 30 * 1000:+.2f} US$ a month over the basket; total "
              f"{(jl[-1] ** (1 / (len(te) / 30)) - 1) * 1000:+.2f} US$ a month (market included)")
        for y in (2025, 2026):
            for q in range(4):
                lo, hi = ts(y, 1 + 3 * q), ts(y + (q == 3), 1 if q == 3 else 4 + 3 * q)
                m = (te[:, 0] >= lo) & (te[:, 0] < hi)
                if m.sum() > 20:
                    print(f"   {y} Q{q + 1}: {m.sum()} days, excess {exc[m].mean() * 1e4:+.1f} bps a day "
                          f"({exc[m].mean() * 365 * 100:+.0f}% a year)")


if __name__ == "__main__":
    main()
