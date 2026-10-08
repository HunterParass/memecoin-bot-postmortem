"""Cost audit of a BOOST round trip at 0.053 SOL: the paper book's charges, line by line, against real fills (Oct 7)

DOCSTRING_RESULTS_PLACEHOLDER
"""

from __future__ import annotations

import argparse
import base64
import bisect
import glob
import hashlib
import json
import random
import statistics as st
import struct
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "research"))
import margin_study as ms  # noqa: E402  (pool rebuild, fee tiers, RPC client, event decoders)
from memebot.config import BoostStrategyConfig, ExecutionConfig, PaperConfig  # noqa: E402
from memebot.constants import PUMP_AMM_PROGRAM, PUMP_PROGRAM, TOKEN_2022_PROGRAM, TOKEN_PROGRAM  # noqa: E402
from memebot.models import Stage  # noqa: E402
from memebot.risk.costs import CostModel, price_impact_pct  # noqa: E402
from memebot.strategy.boost import GRAD_PRICE_SOL, TICK_DELAY_S, SideCosts  # noqa: E402

STAKE = 0.053                     # the bot's BOOST size on a ~0.8 SOL bankroll (2% risk over a 30% sizing stop)
K = ms.CURVE_K                    # pump.fun's curve: 30 virtual SOL x 1.073B virtual tokens
V_DONE = ms.CURVE_DONE_SOL        # virtual SOL when the curve completes (graduation)
CURVE_FEE = 0.0125                # 0.95% protocol + 0.30% creator, charged on top of the curve's SOL
BASE_FEE_SOL = 0.000005           # one signature
CLOSE_TX_SOL = (5000 + 20_000 * (10_000 + 12_000) / 1e6) / 1e9   # execution/accounts.py: 22k CU at 20k uL/CU
ATA_RENT = {TOKEN_PROGRAM: 0.00203928, TOKEN_2022_PROGRAM: 0.00207408}   # 165 / 170-byte accounts (ImmutableOwner)
QUOTE_LAG = 0.3                   # Jupiter's /build quote comes this long after the decision
POLL_S = 2.0                      # fast_exits_once reads held pools every 2 s: the sale decision is 0-2 s after 300 s
RETRY_S = 10.0                    # engine.BOOST_RETRY_S: a failed BOOST sale is tried again 10 s later
LATS = (1.0, 1.5, 2.5)            # decision -> landing (margin_study: 1.5-2.5 s on the live sell path)
LAT = 1.5
BUY_CAPS = (0.02, 0.03, 0.05, 0.08, 0.15)
SELL_CAPS = (0.01, 0.03, 0.05, 0.08, 0.10, 0.15)
CACHE = ROOT / "data" / "cost_audit" / "rpc.json"
JUP = "JUP6LkbZbjS1jKKwapdHNy74zcZ3tLUZoi5QNyVTaV4"
TRADE_EVENT = hashlib.sha256(b"event:TradeEvent").digest()[:8]


def pct(x: float, nd: int = 2) -> str:
    return f"{100 * x:+.{nd}f}%"


def pts(x: float, nd: int = 2) -> str:
    return f"{100 * x:+.{nd}f}"


def ci(m: tuple, nd: int = 2, unit: str = "%") -> str:
    f = pct if unit == "%" else pts
    return f"{f(m[0], nd)} [{f(m[1], nd)}, {f(m[2], nd)}]"


def q(v: list[float], f: float) -> float:
    v = sorted(v)
    return v[min(len(v) - 1, int(f * len(v)))]


# ---------------------------------------------------------------------------------------------- the curve tapes

def _norm(t) -> dict:
    if isinstance(t, dict):
        return t
    return {"slot": t[0], "idx": t[1], "wallet": t[2], "is_buy": t[3], "sol": t[4], "tokens": t[5], "tx": t[6], "ts": t[7]}


def load_curves() -> list[dict]:
    """Every curve trade we hold (data/wallets, data/agent, data/grouppump, data/sandwich), merged by coin. The curve
    state before each trade is exact from its SOL and tokens alone (pump.fun's amountSol is the curve's own SOL, fee
    excluded: consecutive trades chain to ~3e-9). Times from the slot (block time fitted on slot, per coin)."""
    coins: dict[str, dict] = {}
    for d in ("data/wallets", "data/agent", "data/grouppump", "data/sandwich"):
        for f in sorted(glob.glob(str(ROOT / d / "*.json"))):
            x = json.loads(Path(f).read_text())
            if d.endswith("sandwich"):
                tr = [_norm(t) for part in ("buy", "sell") for t in ((x.get(part) or {}).get("trades") or [])]
            else:
                tr = [_norm(t) for t in x.get("trades") or []]
            c = coins.setdefault(x["mint"], {"mint": x["mint"], "g": x.get("g"), "trades": {}, "look": None,
                                             "src": set()})
            c["src"].add(Path(d).name)
            if d.endswith("grouppump"):
                c["look"] = x.get("look_t")
            for t in tr:
                if t["sol"] > 0 and t["tokens"] > 0:
                    c["trades"][(t["tx"], t["idx"], t["is_buy"])] = t
    out = []
    for c in coins.values():
        g = c["g"]
        cur = []
        for t in sorted(c["trades"].values(), key=lambda t: (t["slot"], t["idx"])):
            if g is not None and t["ts"] > g + 3:
                break
            v = ms.curve_v(t)
            if 29.9 < v < V_DONE + 1e-3:
                cur.append((t, v))
        if len(cur) < 20:
            continue
        n = len(cur)
        m_s, m_t = sum(t["slot"] for t, _ in cur) / n, sum(t["ts"] + 0.5 for t, _ in cur) / n
        sxx = sum((t["slot"] - m_s) ** 2 for t, _ in cur)
        b = sum((t["slot"] - m_s) * (t["ts"] + 0.5 - m_t) for t, _ in cur) / sxx if sxx else 0.4
        a = m_t - b * m_s
        rows = [{"t": a + b * t["slot"], "ts": t["ts"], "v0": v, "v1": v + t["sol"] if t["is_buy"] else v - t["sol"],
                 "buy": t["is_buy"], "sol": t["sol"], "tok": t["tokens"], "tx": t["tx"], "slot": t["slot"]}
                for t, v in cur]
        c.update(rows=rows, T=[r["t"] for r in rows], spp=b)
        del c["trades"]
        out.append(c)
    return out


def v_at(c: dict, t: float) -> float | None:
    """Virtual SOL of the curve at time t (after the last trade at or before t)."""
    i = bisect.bisect_right(c["T"], t) - 1
    return c["rows"][i]["v1"] if i >= 0 else None


def frac(v: float) -> float:
    return v * v / K / GRAD_PRICE_SOL


def done_by(c: dict, t: float) -> bool:
    v = v_at(c, t)
    return v is not None and v >= V_DONE - 1e-3


def our_tokens(v: float, stake: float = STAKE) -> float | None:
    """Tokens a buy of `stake` SOL (fee on top: the curve gets stake / 1.0125) gets from a curve at v virtual SOL."""
    s = stake / (1 + CURVE_FEE)
    return K * s / (v * (v + s)) if v + s < V_DONE else None


def grid(c: dict, step: float = 1.0, span: float = 120.0) -> list[float]:
    """Decision moments: every `step` s in the last `span` s before graduation while the curve is at 85-97%."""
    if c["g"] is None:
        return []
    out, t = [], max(c["T"][0] + 1.0, c["g"] - span)
    while t < c["g"] - 0.5:
        v = v_at(c, t)
        if v and 0.85 <= frac(v) <= 0.97:
            out.append(t)
        t += step
    return out


def looks(c: dict) -> list[float]:
    """The rule's look (research/group_pump_study.py: the 1-s candle look 15 s after the first 85%), if the chain's
    curve is at 85-97% then (the bot checks the on-chain price before it buys)."""
    if not c.get("look"):
        return []
    v = v_at(c, c["look"])
    return [c["look"]] if v and 0.85 <= frac(v) <= 0.97 and c["T"][-1] >= c["look"] + 3 else []


# ---------------------------------------------------------------------------------------------- 0. the models

def section_models() -> dict:
    exe, bc, pc = ExecutionConfig(), BoostStrategyConfig(), PaperConfig()
    cm = CostModel(exe)
    book = SideCosts.from_model(cm, STAKE, 150.0, bc.priority_fee_sol)
    book07 = SideCosts.from_model(cm, bc.shadow_size_sol, 150.0, bc.priority_fee_sol)
    real = SideCosts.realistic(cm, STAKE, 150.0)
    curve_impact = min(10.0, 100.0 * STAKE / 60.0)
    amm_impact = price_impact_pct(STAKE, 2 * 85.0 * 150.0, 150.0)
    fx_buy = cm.fixed_cost_sol(Stage.CURVE, bc.priority_fee_sol)
    fx_sell = cm.fixed_cost_sol(Stage.MIGRATED)
    slip_mean = 0.6 * pc.extra_slippage_bps / 100.0          # uniform(0.2, 1.0) x 0.8%
    print(f"\n== 0. WHAT THE CODE CHARGES A {STAKE} SOL BOOST ROUND TRIP (today's defaults: router "
          f"{exe.router}, priority {exe.priority_fee_sol} / buys {bc.priority_fee_sol} SOL, {exe.build_compute_units:,} CU)")
    print("   a) the shadow book (strategy/boost.py SideCosts.from_model; the scorecard, the variants, the live gate):")
    rows = [("curve buy: pump.fun fee (0.95 protocol + 0.30 creator)", 1.25, "1.25 (1.235% of the SOL spent)"),
            ("curve buy: router fee (/build)", 0.0, "0"),
            ("curve buy: slippage allowance", 2.0, "see 1b"),
            ("curve buy: impact, 100 x size / 60 SOL", curve_impact, f"{100 * STAKE / (1.0125 * 106):.3f} (size / ~106 SOL)"),
            ("PumpSwap sale: fee (tier under 420 SOL)", 1.25, "1.23 (33 of 55 at 1.25, 22 at 1.20)"),
            ("PumpSwap sale: slippage allowance", 1.0, "see 2b"),
            ("PumpSwap sale: impact vs 85 SOL", amm_impact, "0.063 (rebuilt pools at 300 s)"),
            ("network: base + priority, buy", 100 * fx_buy / STAKE, f"{100 * fx_buy / STAKE:.3f}"),
            ("network: base + priority, sale", 100 * fx_sell / STAKE, f"{100 * fx_sell / STAKE:.3f}"),
            ("token account: close tx (rent refunded)", 100 * cm.account_cost_sol() / STAKE,
             f"{100 * CLOSE_TX_SOL / STAKE:.4f} (5,440 lamports)")]
    for name, v, real_v in rows:
        print(f"      {name:<52} {v:6.3f}%   real: {real_v}")
    print(f"      {'total (buy + sale + fixed)':<52} {book.round_trip_pct:6.3f}%   (book at shadow_size_sol "
          f"{bc.shadow_size_sol}: {book07.round_trip_pct:.3f}%; 'realistic' line: {real.round_trip_pct:.3f}%)")
    print(f"      the tick replay prices both legs {TICK_DELAY_S:.0f} s late at the median trade price within 1 s "
          f"(pump.fun's priceSol), then applies the above")
    pe = 2 * 1.25 + curve_impact + amm_impact + 2 * slip_mean + 100 * (fx_buy + fx_sell + cm.account_cost_sol()) / STAKE
    print(f"   b) the engine's paper fills (execution/paper.py PaperExecutor): fee 1.25% a side, impact as above, random "
          f"slippage uniform(0.2-1.0) x {pc.extra_slippage_bps} bp = {slip_mean:.2f}% a side on average, the same fixed "
          f"fees: ~{pe:.2f}% a round trip on the price the bot saw (decision price, no latency), plus {pc.fail_rate:.0%} of "
          f"transactions failing (fee charged). Slippage over the order's limit never happens in paper ({slip_mean * 2:.1f}% "
          f"max vs 3% / 8% limits).")
    return {"book": book, "book07": book07, "real": real, "slip_mean": slip_mean, "fx_buy": fx_buy, "fx_sell": fx_sell,
            "acct": cm.account_cost_sol(), "curve_impact": curve_impact}


# ---------------------------------------------------------------------------------------------- 1. buys on the curve

def section_buyers(curves: list[dict]) -> dict:
    """What real buyers at 85-97% paid against the curve price a second earlier: the fee, their own impact, and
    the drift between the price a second before and the state their trade met (same-block trades before it
    included)."""
    print(f"\n== 1a. REAL CURVE BUYS AT 85-97% OF THE GRADUATION PRICE ({len(curves)} coins: every curve trade we hold)"
          f": the SOL each paid (fee included) against the curve price 1 s before; pooled, mean / median")
    print(f"   {'size SOL':>10} {'buys':>6} {'total':>16} {'fee':>7} {'impact':>8} {'drift (mean / med / p10 / p90)':>36}")
    out = {}
    for lo, hi in ((0.005, 0.01), (0.01, 0.1), (0.1, 0.5), (0.5, 3.0)):
        r = []
        for c in curves:
            for x in c["rows"]:
                if not x["buy"] or not lo <= x["sol"] < hi or not 0.85 <= frac(x["v0"]) <= 0.97:
                    continue
                if c["T"][0] > x["t"] - 1.0:
                    continue
                vr = v_at(c, x["t"] - 1.0)
                spot_ref, spot0 = vr * vr / K, x["v0"] ** 2 / K
                avg = x["sol"] / x["tok"]
                r.append((avg * (1 + CURVE_FEE) / spot_ref - 1, avg / spot0 - 1, spot0 / spot_ref - 1))
        if not r:
            continue
        d = [z[2] for z in r]
        out[(lo, hi)] = {"n": len(r), "total": st.mean(z[0] for z in r), "impact": st.mean(z[1] for z in r),
                         "drift": st.mean(d), "drift_med": st.median(d)}
        print(f"   {lo:>4}-{hi:<5} {len(r):>6} {pct(st.mean(z[0] for z in r))} / {pct(st.median(z[0] for z in r))} "
              f"{pct(CURVE_FEE):>7} {pct(st.mean(z[1] for z in r), 3):>8}   {pct(st.mean(d))} / {pct(st.median(d))} / "
              f"{pct(q(d, .1))} / {pct(q(d, .9))}")
    print("   (real buyers are not random: they buy into rising seconds, so their drift is an upper bound for ours)")
    return out


def buy_cost(c: dict, t: float, lat: float) -> tuple[float, bool, dict[float, bool]] | None:
    """Our 0.053 SOL buy decided at t (the curve read), quoted at t + QUOTE_LAG, landing at t + lat. Returns (the price
    paid against the decision's price, our impact included in both, fee excluded; graduated before landing; refused
    at each cap: the tokens at landing under the quote's tokens less the cap)."""
    v0, vq, vl = v_at(c, t), v_at(c, t + QUOTE_LAG), v_at(c, t + lat)
    if v0 is None:
        return None
    if done_by(c, t + lat) or our_tokens(vl) is None:
        return 0.0, True, {cap: True for cap in BUY_CAPS}
    tok0, tokl = our_tokens(v0), our_tokens(vl)
    tokq = our_tokens(vq) or tok0
    return tok0 / tokl - 1, False, {cap: tokl < tokq * (1 - cap) for cap in BUY_CAPS}


def section_our_buy(curves: list[dict]) -> dict:
    print(f"\n== 1b. OUR {STAKE} SOL BUY: decided on the curve price, quoted {QUOTE_LAG} s later, landing `lat` s after the "
          f"decision. Price paid vs the decision's price (fee excluded; our own impact, ~{100 * STAKE / 1.0125 / 106:.3f}%, "
          f"cancels: it is in both); share refused by a slippage cap (the transaction fails); share that graduated first")
    out = {}
    for name, fn, lats in (("the rule's looks (data/grouppump, curve at 85-97% then)", looks, (0.5, 1.0, 1.5, 2.0, 3.0)),
                           ("every 1 s of the last 120 s at 85-97%", grid, (0.5, 1.0, 1.5, 2.0, 3.0, 5.0))):
        print(f"   {name}:")
        for lat in lats:
            per, n, grad, refused = [], 0, 0, Counter()
            for c in curves:
                vals = []
                for t in fn(c):
                    if fn is looks and c["T"][-1] < t + lat:
                        continue
                    r = buy_cost(c, t, lat)
                    if r is None:
                        continue
                    n += 1
                    if r[1]:
                        grad += 1
                        continue
                    vals.append(r[0])
                    for cap, x in r[2].items():
                        refused[cap] += x
                if vals:
                    per.append(vals)
            if not n:
                continue
            m = ms.boot(per)
            flat = [x for v in per for x in v]
            out[(fn.__name__, lat)] = {"n": n, "coins": len(per), "mean": m, "grad": grad / n,
                                       "refused": {cap: refused[cap] / n for cap in BUY_CAPS}}
            print(f"     lat {lat:3.1f} s: {n:5d} decisions on {len(per):3d} coins: {ci(m, 3)}, median {pct(st.median(flat), 3)}, "
                  f"p90 {pct(q(flat, .9))}, p99 {pct(q(flat, .99))}; graduated first {grad / n:.1%}; refused at "
                  + " ".join(f"{cap:.0%}:{refused[cap] / n:.1%}" for cap in BUY_CAPS))
    return out


# ---------------------------------------------------------------------------------------------- 2. the sale in the pool

def section_sellers(pools: list[dict]) -> dict:
    print(f"\n== 2a. REAL PUMPSWAP SALES 290-310 s AFTER GRADUATION ({len(pools)} complete tapes, pools rebuilt trade by "
          f"trade): SOL received against tokens x the pool price 1 s before; pooled, mean / median")
    print(f"   {'size SOL':>10} {'sales':>6} {'total':>16} {'fee':>7} {'impact':>8} {'drift (mean / med / p10 / p90)':>36}")
    out = {}
    for lo, hi in ((0.005, 0.01), (0.01, 0.1), (0.1, 0.5), (0.5, 5.0)):
        r = []
        for c in pools:
            for i in range(1, len(c["t"])):
                if c["is_buy"][i] or not 290 <= c["t"][i] <= 310 or not lo <= c["sol"][i] < hi:
                    continue
                k, y = c["k"][i - 1], c["y"][i - 1]
                x, dy = k / y, c["y"][i] - y
                ref = ms.price_at(c, c["t"][i] - 1.0)
                gross = x * dy / (y + dy)
                r.append((c["sol"][i] / (dy * ref) - 1, c["sol"][i] / gross - 1, gross / (dy * x / y) - 1, x / y / ref - 1))
        if not r:
            continue
        d = [z[3] for z in r]
        out[(lo, hi)] = {"n": len(r), "total": st.mean(z[0] for z in r), "fee": st.mean(z[1] for z in r),
                         "impact": st.mean(z[2] for z in r), "drift": st.mean(d)}
        print(f"   {lo:>4}-{hi:<5} {len(r):>6} {pct(st.mean(z[0] for z in r))} / {pct(st.median(z[0] for z in r))} "
              f"{pct(st.mean(z[1] for z in r)):>7} {pct(st.mean(z[2] for z in r), 3):>8}   {pct(st.mean(d))} / "
              f"{pct(st.median(d))} / {pct(q(d, .1))} / {pct(q(d, .9))}")
    return out


def sale_phases(c: dict, n: int = 8) -> list[float]:
    """The sale decision: the bot's BOOST clock starts when its 2-s curve read sees the curve complete (the first pool
    trade is a median 0.4 s after pump.fun's whole-second graduation time g), and the 2-s pool read 300 s later
    decides; its phase is uniform over the 2 s."""
    return [c["t"][0] + 300.0 + POLL_S * (j + 0.5) / n for j in range(n)]


def section_our_sale(pools: list[dict]) -> dict:
    tok = ms.our_tokens()
    print(f"\n== 2b. OUR SALE ({tok / 1e3:.0f}k tokens, a {STAKE} SOL buy at 0.91x): decided on the 2-s pool read 300-302 s after the bot saw the curve complete"
          f" (paper fills at that price), quoted {QUOTE_LAG} s later, landing `lat` s after the decision; in points of the"
          f" {STAKE} SOL stake (the sale is worth {st.mean(ms.price_at(c, 301) * tok for c in pools) / STAKE:.2f}x the "
          f"stake on average); 95% CI resampling coins")
    out = {"lat": {}, "caps": {}}
    for lat in (0.5, 1.0, 1.5, 2.0, 2.5, 3.0):
        per = []
        for c in pools:
            per.append([(ms.sale_at(c, T + lat, tok) - ms.price_at(c, T) * tok) / STAKE for T in sale_phases(c)])
        m = ms.boot(per)
        out["lat"][lat] = m
        print(f"   lat {lat:3.1f} s: real sale - tokens x the price seen = {ci(m, 2, 'pts')} pts (fee "
              f"{-1.23 * 1.05:.2f} and impact -0.07 of it)")
    print("   the BOOST sale's slippage limit (execution.default_slippage_bps, 300 = 3%; the engine passes it for a graduated,"
          " non-urgent sale): Jupiter's minimum out is the quote less the cap; a landing under it fails (fee paid), and the "
          f"engine tries again {RETRY_S:.0f} s later (BOOST_RETRY_S) with the limit x1.6. Cost = the retry's sale - the "
          "sale the first try would have made at any price, less the failed fee:")
    for lat in LATS:
        line = []
        for cap in SELL_CAPS:
            per, fails, n = [], 0, 0
            for c in pools:
                vals = []
                for T in sale_phases(c):
                    quote = ms.sale_at(c, T + QUOTE_LAG, tok)
                    first = ms.sale_at(c, T + lat, tok)
                    n += 1
                    if first < quote * (1 - cap):
                        fails += 1
                        t2 = T + lat + RETRY_S
                        q2 = ms.sale_at(c, t2 + QUOTE_LAG, tok)
                        second = ms.sale_at(c, t2 + lat, tok)
                        if second < q2 * (1 - min(0.12, cap * 1.6)):   # fails again: a third try 10 s later
                            t3 = t2 + lat + RETRY_S
                            second = ms.sale_at(c, t3 + lat, tok) - (BASE_FEE_SOL + 0.0001)
                        vals.append((second - first - (BASE_FEE_SOL + 0.0001)) / STAKE)
                    else:
                        vals.append(0.0)
                per.append(vals)
            m = ms.boot(per)
            out["caps"][(lat, cap)] = {"fail": fails / n, "cost": m}
            line.append(f"{cap:.0%}: fails {fails / n:4.1%}, {ci(m, 2, 'pts')}")
        print(f"   lat {lat:3.1f} s: " + " | ".join(line))
    return out


def section_sale_clock(pools: list[dict]) -> dict:
    tok = ms.our_tokens()
    print(f"\n== 2c. WHAT A SECOND OF SALE LATENCY COSTS: our sale landing at 300 + x s against landing at 300.0 s, points of "
          f"the stake (mean, 95% CI resampling coins), and the pool's sales a second (SOL a coin)")
    vol = Counter()
    for c in pools:
        for i in range(len(c["t"])):
            if not c["is_buy"][i] and 294 <= c["t"][i] < 310:
                vol[int(c["t"][i])] += c["sol"][i] / len(pools)
    out = {}
    base = {c["mint"]: ms.sale_at(c, 300.0, tok) for c in pools}
    line = []
    for x in (-3.0, -2.0, -1.0, 0.0, 0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 3.5, 4.0, 5.0, 6.0):
        m = ms.boot([[(ms.sale_at(c, 300.0 + x, tok) - base[c["mint"]]) / STAKE] for c in pools])
        out[x] = m
        line.append(f"{x:+.1f}s {pts(m[0])}")
    print("   " + ", ".join(line))
    print("   sales a second: " + ", ".join(f"{s}: {vol[s]:.2f}" for s in range(294, 310)))
    a = [((ms.sale_at(c, 302.5, tok) - ms.sale_at(c, 301.5, tok)) / STAKE) for c in pools]
    print(f"   one second later around the bot's landing (301.5 -> 302.5 s): {pts(st.mean(a))} pts (median {pts(st.median(a))})")
    return out


# ---------------------------------------------------------------------------------------------- 3. paper vs real

def raw_ticks(mint: str) -> list[tuple[float, float, float]]:
    """(block time, trade price = amountSol / baseAmount, curve-or-pool flag unused) of every trade of a complete tape:
    what the shadow book's tick replay reads (pump.fun's priceSol, taken here as the trade's own price)."""
    for d in ("data/wallets", "data/agent"):
        f = ROOT / d / f"{mint}.json"
        if f.exists():
            x = json.loads(f.read_text())
            return sorted((t["ts"], t["sol"] / t["tokens"], 0.0) for t in x["trades"] if t["sol"] > 0 and t["tokens"] > 0)
    return []


def tick_median(ticks: list, times: list, x: float) -> float | None:
    """strategy/boost.py simulate_ticks price_near: the median of trades within 1 s of x, else the last before."""
    w = [p for _, p, _ in ticks[bisect.bisect_left(times, x - 1.0):bisect.bisect_right(times, x + 1.0)]]
    if w:
        return st.median(w)
    i = bisect.bisect_right(times, x) - 1
    return ticks[i][1] if i >= 0 else None


def round_trips(curves: list[dict], pools: list[dict], models: dict, lat_b: float, lat_s: float) -> list[tuple]:
    """Per coin, every 2 s decision of the last 120 s at 85-97%, each with the 8 sale phases: (mint, rows) where a row
    holds the net return of the same trade under each model and its parts."""
    by_mint = {c["mint"]: c for c in curves}
    book, book07, realistic = models["book"], models["book07"], models["real"]
    slip, fx_b, fx_s, acct = models["slip_mean"] / 100, models["fx_buy"], models["fx_sell"], models["acct"]
    cimp = models["curve_impact"] / 100
    fixed_real = 2 * (BASE_FEE_SOL + 0.0001) + CLOSE_TX_SOL
    out = []
    for pc in pools:
        c = by_mint.get(pc["mint"])
        ticks = raw_ticks(pc["mint"])
        if c is None or not ticks:
            continue
        times = [t for t, _, _ in ticks]
        g = pc["g"]
        x_px = tick_median(ticks, times, g + 300.0 + TICK_DELAY_S)       # the book's sale: g + 300 + 2 s
        rows = []
        for t in grid(c, 2.0, 120.0):
            r = buy_cost(c, t, lat_b)
            if r is None:
                continue
            if r[1]:
                rows.append({"grad_first": True})
                continue
            v0, vl = v_at(c, t), v_at(c, t + lat_b)
            tok = our_tokens(vl)
            spot0 = v0 * v0 / K
            # the book's buy: median trade price within 1 s of the decision + 2 s (decision t is on the slot-time scale,
            # which estimates real time; block times are whole seconds)
            e_px = tick_median(ticks, times, t + TICK_DELAY_S) if times[0] <= t else None
            if e_px is None or x_px is None:
                continue
            fill_p = spot0 * (1 + cimp + slip)
            tok_p = STAKE * (1 - CURVE_FEE) / fill_p
            for T in sale_phases(pc, 4):
                sale = ms.sale_at(pc, T + lat_s, tok)
                real = (sale - STAKE - fixed_real) / STAKE
                seen = ms.price_at(pc, T)
                i = ms.idx_at(pc, T)
                xq = pc["k"][i] / pc["y"][i]
                gross_p = tok_p * seen
                out_p = gross_p * (1 - gross_p / (xq + gross_p) - slip) * (1 - CURVE_FEE) - fx_s
                paper = out_p / (STAKE + fx_b + acct) - 1

                def bk(sc: SideCosts) -> float:
                    return x_px / e_px * (1 - sc.buy_pct / 100) * (1 - sc.sell_amm_pct / 100) - sc.fixed_pct / 100 - 1
                rows.append({
                    "grad_first": False, "real": real, "book": bk(book), "book07": bk(book07), "realistic": bk(realistic),
                    "paper": paper, "gross": seen / spot0 - 1,
                    # parts: the book's prices against the real fill's, costs excluded
                    "e_timing": e_px / (STAKE / (1 + CURVE_FEE) / tok) - 1,    # book entry px vs our real avg curve price
                    "x_timing": x_px / (sale / tok / (1 - ms.tier(seen * pc["supply"][i])[1])) - 1,  # vs our real gross
                    "refused": r[2]})
        if rows:
            out.append((pc["mint"], rows))
    return out


def section_paper_vs_real(curves: list[dict], pools: list[dict], models: dict) -> dict:
    print(f"\n== 3. PAPER vs REAL, THE SAME TRADES: {len(pools)} complete tapes; a buy decided every 2 s of the last 120 s at"
          f" 85-97% (our {STAKE} SOL into the rebuilt curve `lat` s later, fee on top), sold into the rebuilt pool `lat` s "
          f"after the 2-s read 300-302 s past graduation; real = exact SOL in and out less 2 x (5,000 + 100,000 lamports) and"
          f" the 5,440-lamport close (rent refunded). Graduates only, net % a trade (mean over trades, 95% CI resampling "
          f"coins)")
    out = {}
    for lat in LATS:
        res = round_trips(curves, pools, models, lat, lat)
        ok = [(m, [r for r in rows if not r["grad_first"]]) for m, rows in res]
        ok = [(m, rows) for m, rows in ok if rows]
        n_all = sum(len(rows) for _, rows in res)
        n_grad = sum(1 for _, rows in res for r in rows if r["grad_first"])
        mm = {k: ms.boot([[r[k] for r in rows] for _, rows in ok]) for k in
              ("real", "book", "book07", "realistic", "paper", "gross", "e_timing", "x_timing")}
        diff = {k: ms.boot([[r[k] - r["real"] for r in rows] for _, rows in ok]) for k in
                ("book", "book07", "realistic", "paper")}
        out[lat] = {"mm": mm, "diff": diff, "res": res}
        print(f"   lat {lat:.1f} s (buy and sale): {len(ok)} coins, {n_all} decisions x 4 sale phases "
              f"({n_grad} decisions graduated before the buy landed: no trade)")
        print(f"      gross at the prices the bot saw {ci(mm['gross'])}; real {ci(mm['real'])}")
        for k, name in (("book", f"shadow book at {STAKE}"), ("book07", "shadow book as configured (shadow_size_sol 0.07)"),
                        ("realistic", "the report's 'realistic costs' line"), ("paper", "the engine's paper fills")):
            print(f"      {name:<48} {ci(mm[k])}   minus real: {ci(diff[k], 2, 'pts')} pts")
        print(f"      the book's prices vs our real fill (costs excluded): buy {ci(mm['e_timing'])} (the tick median 2 s "
              f"late vs our fill), sale {ci(mm['x_timing'])} (tick median at g+302 vs our sale before its fee)")
    # 1c: what a buy slippage cap throws away (lat 1.5 s)
    res = out[LAT]["res"]
    print(f"\n== 1c. WHAT A BUY SLIPPAGE CAP COSTS (lat {LAT} s, the decisions above): a refused buy is a trade not made; the "
          f"bot doesn't retry it (engine._boost_pending_check drops the coin)")
    caps = {}
    for cap in BUY_CAPS:
        per = [[(r["real"] if r["refused"][cap] else 0.0) for r in rows if not r["grad_first"]] for _, rows in res]
        per = [p for p in per if p]
        refused = [r["real"] for _, rows in res for r in rows if not r["grad_first"] and r["refused"][cap]]
        n = sum(len(p) for p in per)
        m = ms.boot(per)
        caps[cap] = {"share": len(refused) / n, "mean_refused": st.mean(refused) if refused else None, "cost": m}
        print(f"   cap {cap:4.0%}: refuses {len(refused) / n:5.1%} of buys; those trades averaged "
              f"{pct(st.mean(refused)) if refused else '  n/a'} net; lost a trade: {ci(m, 3, 'pts')} pts")
    out["caps"] = caps
    return out


# ---------------------------------------------------------------------------------------------- 4. the live path (RPC)

def decode_trade_event(raw: bytes) -> dict | None:
    """pump.fun TradeEvent (pump-public-docs idl/pump.json): the fee fields of a curve trade."""
    if raw[:8] != TRADE_EVENT or len(raw) < 262:
        return None
    u = lambda off: struct.unpack_from("<Q", raw, off)[0]  # noqa: E731
    ev = {"sol": u(40) / 1e9, "is_buy": bool(raw[56]), "fee_bps": u(161), "creator_fee_bps": u(209),
          "track_volume": bool(raw[225]), "unclaimed_tokens": u(226), "sol_volume": u(242) / 1e9}
    n = struct.unpack_from("<I", raw, 258)[0]
    off = 262 + n
    ev["ix"] = raw[262:off].decode(errors="replace")
    if len(raw) >= off + 17:
        ev["cashback_bps"] = u(off + 1)
    return ev


def tx_facts(tx: dict, mint: str) -> dict:
    meta = tx.get("meta") or {}
    msg = tx["transaction"]["message"]
    keys = [k if isinstance(k, str) else k.get("pubkey") for k in msg.get("accountKeys") or []]
    keys += (meta.get("loadedAddresses") or {}).get("writable", []) + (meta.get("loadedAddresses") or {}).get("readonly", [])
    payer = keys[0]
    pre = {b["accountIndex"] for b in meta.get("preTokenBalances") or []}
    new_rent = [(meta["postBalances"][b["accountIndex"]] - meta["preBalances"][b["accountIndex"]]) / 1e9
                for b in meta.get("postTokenBalances") or []
                if b.get("owner") == payer and b.get("mint") == mint and b["accountIndex"] not in pre]
    lim, price = ms.compute_budget(tx)
    nsig = len(tx["transaction"].get("signatures") or [1])
    evs = [e for e in (decode_trade_event(p) for p in ms.event_payloads(tx)) if e]
    amm = [e for e in (ms.decode_amm_event(p) for p in ms.event_payloads(tx)) if e and e["side"] == "sell"]
    return {"cu": meta.get("computeUnitsConsumed"), "cu_limit": lim, "cu_price": price or 0,
            "prio_sol": (meta.get("fee", 0) - 5000 * nsig) / 1e9, "jupiter": JUP in keys, "new_ata_rent": new_rent,
            "err": meta.get("err") is not None, "trade_event": evs[0] if evs else None,
            "amm_event": {k: amm[0][k] for k in ("lp_bps", "protocol_bps", "creator_bps", "cashback_bps", "buyback_bps")}
            if amm else None}


def rpc_collect(curves: list[dict], pools: list[dict], n_tx: int) -> dict:
    """~45 public-RPC calls, 0.7 s apart (under 2 a second). No pump.fun API."""
    from memebot.data.pool_price import bonding_curve_address

    rpc = ms.Rpc(gap=0.7)
    out: dict = {"when": time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime())}
    # failed transactions on the two programs, and live accounts to price landing on
    live: dict[str, list[str]] = {"curve": [], "pool": []}
    for name, prog in (("pump", PUMP_PROGRAM), ("pumpswap", PUMP_AMM_PROGRAM)):
        sigs = rpc.call("getSignaturesForAddress", [prog, {"limit": 1000}]) or []
        errs = Counter(json.dumps(s["err"], sort_keys=True) for s in sigs if s.get("err"))
        out[f"sigs_{name}"] = {"n": len(sigs), "failed": sum(errs.values()), "top": errs.most_common(6)}
        for s in [s for s in sigs if not s.get("err")][:6]:
            if len(live["curve" if name == "pump" else "pool"]) >= 2:
                break
            tx = ms.get_tx(rpc, s["signature"])
            if not tx:
                continue
            keys = [k if isinstance(k, str) else k.get("pubkey") for k in tx["transaction"]["message"]["accountKeys"]]
            keys += (tx["meta"].get("loadedAddresses") or {}).get("writable", []) + \
                (tx["meta"].get("loadedAddresses") or {}).get("readonly", [])
            inner = [ix for g in (tx["meta"].get("innerInstructions") or []) for ix in g.get("instructions") or []]
            for ix in (tx["transaction"]["message"].get("instructions") or []) + inner:
                if keys[ix["programIdIndex"]] == prog and len(ix.get("accounts") or []) >= 10:
                    acc = keys[ix["accounts"][3 if name == "pump" else 0]]
                    lst = live["curve" if name == "pump" else "pool"]
                    if acc not in lst:
                        lst.append(acc)
                    break
    fees = {}
    for name, accs in ([("all of Solana", []), ("pump program", [PUMP_PROGRAM]), ("PumpSwap program", [PUMP_AMM_PROGRAM])]
                       + [(f"live curve {a[:6]}", [a]) for a in live["curve"]]
                       + [(f"live pool {a[:6]}", [a]) for a in live["pool"]]):
        res = rpc.call("getRecentPrioritizationFees", [accs] if accs else [])
        fees[name] = sorted(float(r.get("prioritizationFee") or 0) for r in res or [])
    out["prio"] = fees
    # real BOOST-window trades at our size: their compute, priority, route, new token account, fees paid
    rnd = random.Random(3)
    by_mint = {c["mint"]: c for c in curves}
    buys, sales = [], []
    for pc in pools:
        c = by_mint.get(pc["mint"])
        if c:
            buys += [(pc["mint"], x["tx"]) for x in c["rows"] if x["buy"] and 0.01 <= x["sol"] < 0.1
                     and 0.85 <= frac(x["v0"]) <= 0.97]
        raw = None
        for d in ("data/wallets", "data/agent"):
            f = ROOT / d / f"{pc['mint']}.json"
            if f.exists():
                raw = json.loads(f.read_text())
                break
        if raw:
            sales += [(pc["mint"], t["tx"]) for t in raw["trades"] if not t["is_buy"] and 0.01 <= t["sol"] < 0.1
                      and 295 <= t["ts"] - raw["g"] <= 310]
    rows = {"buy": [], "sale": []}
    for side, cand in (("buy", buys), ("sale", sales)):
        for mint, sig in rnd.sample(cand, min(n_tx, len(cand))):
            try:
                tx = ms.get_tx(rpc, sig)
            except RuntimeError:
                continue
            if tx:
                rows[side].append(tx_facts(tx, mint))
    out["txs"] = rows
    # token programs and extensions of our coins' mints; flags and creator fee of their curves
    mints = [c["mint"] for c in curves][:200]
    ext, prog = Counter(), Counter()
    for i in range(0, len(mints), 100):
        res = rpc.call("getMultipleAccounts", [mints[i:i + 100], {"encoding": "jsonParsed"}])
        for acc in (res or {}).get("value") or []:
            if not acc:
                continue
            prog[acc.get("owner")] += 1
            info = ((acc.get("data") or {}).get("parsed") or {}).get("info") or {} if isinstance(acc.get("data"), dict) else {}
            for e in info.get("extensions") or []:
                ext[e.get("extension")] += 1
    out["mints"] = {"n": sum(prog.values()), "programs": dict(prog), "extensions": dict(ext)}
    flags = Counter()
    for i in range(0, len(mints), 100):
        res = rpc.call("getMultipleAccounts", [[bonding_curve_address(m) for m in mints[i:i + 100]], {"encoding": "base64"}])
        for acc in (res or {}).get("value") or []:
            if not acc or not acc.get("data"):
                continue
            raw = base64.b64decode(acc["data"][0])
            flags["read"] += 1
            if len(raw) > 82:
                flags["mayhem"] += raw[81] == 1
                flags["cashback"] += raw[82] == 1
            if len(raw) >= 123 and struct.unpack_from("<Q", raw, 115)[0]:
                flags["creator_fee_set"] += 1
    out["curves"] = dict(flags)
    out["rent"] = {str(n): rpc.call("getMinimumBalanceForRentExemption", [n]) / 1e9 for n in (165, 170)}
    out["calls"] = rpc.calls
    return out


def section_live(rpc_data: dict | None, models: dict) -> dict:
    exe = ExecutionConfig()
    our_price = exe.priority_fee_sol * 1e15 / exe.build_compute_units
    print(f"\n== 4. THE LIVE PATH (execution/live.py, route_build.py, accounts.py; engine.reclaim_accounts)")
    print(f"   a) per transaction: base 5,000 lamports + priority = execution.priority_fee_sol (sales) / strategies.boost."
          f"priority_fee_sol (buys), {exe.priority_fee_sol} SOL each, spread over a {exe.build_compute_units:,}-CU limit "
          f"(build_compute_units) = {our_price:,.0f} micro-lamports/CU; the fee is price x LIMIT, so the limit sets the"
          f" price per CU a given fee buys, not the fee. x3 on urgent sales (the BOOST sale is not urgent; 'BOOST sale "
          f"without a fresh price' is). dynamic_priority_fee is off.")
    print("   b) one transaction per swap: Jupiter /build's setup instructions create the token account (idempotent) and "
          "wrap/unwrap SOL inside the swap; the wSOL account is closed in the same transaction (rent back at once). No "
          "separate ATA transaction, no extra transfer, no tip (a route with a tip is refused). Simulation is a free RPC "
          "call. The only extra transaction is the token-account close after the sale.")
    print("   c) the token account: ~0.00207 SOL rent (pump coins are Token-2022: 170 bytes) paid inside the buy. After a "
          "full exit engine._sell -> reclaim_accounts spawns close_token_accounts: 3 s wait, getTokenAccountsByOwner "
          "(confirmed), one close transaction (5,440 lamports, preflight on), confirmed in ~1-3 s: the rent is back ~5-8 s "
          "after the sale. Missed only if the RPC still shows tokens, the close fails, or the position was written off "
          "unsellable (tokens left): then the daily catch-all (engine.record_equity_once at the UTC day change) closes it. "
          "Tie-up: ~0.002 SOL a held coin for ~6 min (2 slots) -> nothing.")
    print("   d) accounting: live._send_and_measure books the buy's SOL as the wallet's whole change (fee AND rent; "
          "live.py:253-257) and open_from_fill makes that entry_sol (portfolio.py:61), while the rent comes back through "
          f"the wallet sync, not the trade: every live trade's P&L reads {0.00207408 / STAKE:.1%} worse than it was "
          "(and the fee-only fees_sol is overstated the same way). Not a cost, but the live record would charge it.")
    out = {"our_price": our_price}
    if not rpc_data:
        print("   (run with --rpc for the on-chain measurements: priority fees, real trades' compute, failures, mints)")
        return out
    print(f"   e) on-chain, {rpc_data['when']} ({rpc_data.get('calls')} public-RPC calls):")
    for name, v in rpc_data["prio"].items():
        if not v:
            continue
        beats = lambda p: sum(1 for x in v if x < p) / len(v)  # noqa: E731
        print(f"      per-slot minimum to land, {name:>20} ({len(v)} slots): median {q(v, .5):,.0f}, 75% {q(v, .75):,.0f}, "
              f"90% {q(v, .9):,.0f}, max {v[-1]:,.0f} uL/CU; beaten by ours {beats(our_price):.0%}, by 0.00005 SOL at "
              f"150k CU {beats(0.00005e15 / 150_000):.0%}, by 0.00002 SOL at 150k {beats(0.00002e15 / 150_000):.0%}")
    for side in ("buy", "sale"):
        rows = rpc_data["txs"][side]
        if not rows:
            continue
        cu = [r["cu"] for r in rows if r["cu"]]
        jup = [r for r in rows if r["jupiter"]]
        pr = [r["prio_sol"] for r in rows]
        line = (f"      real {side}s at our size in the BOOST window ({len(rows)}): compute used median {q(cu, .5):,} (max "
                f"{max(cu):,}), limit set median {q([r['cu_limit'] or 0 for r in rows], .5):,}, priority paid median "
                f"{q(pr, .5):.6f} SOL (90% {q(pr, .9):.6f}); via Jupiter {len(jup)}")
        if jup:
            jcu = ", ".join(f"{r['cu']:,}" for r in jup[:6])
            line += f" (their compute {jcu})"
        rent = [x for r in rows for x in r["new_ata_rent"]]
        if rent:
            line += f"; {len(rent)} created the token account in the trade ({st.median(rent):.8f} SOL)"
        print(line)
        te = [r["trade_event"] for r in rows if r.get("trade_event")]
        if te:
            print(f"         curve fees paid: {Counter((e['fee_bps'], e['creator_fee_bps'], e.get('cashback_bps')) for e in te)}"
                  f" (protocol, creator, cashback bps); volume tracked for pump.fun's token incentives on "
                  f"{sum(e['track_volume'] for e in te)} of {len(te)} (unclaimed incentive tokens > 0 on "
                  f"{sum(1 for e in te if e['unclaimed_tokens'])}); instructions {Counter(e['ix'] for e in te)}")
        ae = [r["amm_event"] for r in rows if r.get("amm_event")]
        if ae:
            print(f"         PumpSwap fees paid: {Counter(tuple(sorted(e.items())) for e in ae).most_common(3)}")
        print(f"         failed: {sum(r['err'] for r in rows)} (these are landed trades from the tape)")
    for name in ("pump", "pumpswap"):
        s = rpc_data[f"sigs_{name}"]
        print(f"      last {s['n']} transactions of the {name} program: {s['failed']} failed ({s['failed'] / max(1, s['n']):.0%}),"
              f" top errors {s['top'][:4]}")
    m = rpc_data["mints"]
    print(f"      our {m['n']} coins' mints: programs {m['programs']}; Token-2022 extensions {m['extensions']} "
          f"(transferFeeConfig = a transfer fee)")
    print(f"      their curves: {rpc_data['curves']} (mayhem / cashback flags, creator-set fee)")
    return out


# ---------------------------------------------------------------------------------------------- main

def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--rpc", action="store_true", help=f"refresh the on-chain measurements (~50 public-RPC calls, "
                                                       f"saved to {CACHE.relative_to(ROOT)}); without it the saved ones are shown")
    ap.add_argument("--rpc-tx", type=int, default=12, help="real buys and sales read on-chain (each)")
    args = ap.parse_args()
    curves, pools = load_curves(), ms.load_all()
    models = section_models()
    buyers = section_buyers(curves)
    our_buy = section_our_buy(curves)
    sellers = section_sellers(pools)
    our_sale = section_our_sale(pools)
    clock = section_sale_clock(pools)
    pvr = section_paper_vs_real(curves, pools, models)
    rpc_data = None
    if args.rpc:
        rpc_data = rpc_collect(curves, pools, args.rpc_tx)
        CACHE.parent.mkdir(parents=True, exist_ok=True)
        CACHE.write_text(json.dumps(rpc_data))
    elif CACHE.exists():
        rpc_data = json.loads(CACHE.read_text())
    live = section_live(rpc_data, models)
    section_ranking(models, buyers, our_buy, sellers, our_sale, clock, pvr, live, rpc_data)


if __name__ == "__main__":
    main()
