"""Margin on the BOOST sale: timing it around the agent's buys, PumpSwap's fee tiers, and landing it (Oct 7)

METHOD
- 55 complete trade tapes (data/wallets: 50 of the rule's Oct 5-6 coins, every trade -120..+450 s; data/agent: the 5
  complete ones of Oct 4-5, 0..+420 s). No downloads.
- The pool is rebuilt trade by trade from the tokens alone: constant product on the effective reserves (real + virtual
  SOL), starting after the buy that completes the curve at 84.990 SOL x 206.9M tokens (what the first pool trade of 50
  tapes implies exactly), k growing by the tier's LP fee. pump.fun's SOL per trade is only used as a check: every
  trade matches the rebuilt pool after its fee (median error 0.006%); the 1-s candles of data/cliff_oct6 agree; 30
  on-chain SellEvents near 300 s (--rpc) agree with the rebuilt reserves to 0.015% (median, max 0.037%) and with the
  rebuilt mint supply exactly.
- The agent: 8+ buys after graduation, no sells, the most SOL. 26-30 buys a coin, 17.585 SOL, 0.60 SOL each (5-95%
  0.38-0.86), every 11.8 s (5-95% 11.0-12.6), first at 1-19 s, last at 328-358 s. Its tokens are burned: the mint
  supply falls at each of its buys (the fee tier and the events' base_supply both follow the burned supply).
- Times from the slot (block time fitted on slot, 0.268 s a slot). Our sale: the tokens of a 0.053 SOL buy at 0.91x of
  the graduation price, sold into the rebuilt pool (impact + that moment's fee tier). Gains in % of the sale and in
  points of the stake; 95% CIs resample coins. Graduates only.

RESULTS
1. Timing the sale around the agent's buys: a real ~2% sawtooth, worth ~+0.5 pts a trade after our latency.
   - Each agent buy lifts the price +1.87% [1.61, 2.15]. Few trades follow (2.9 pool trades a second at 290-310 s), so
     the lift holds ~3 s, then sellers take it back. Price by time since the agent's last buy, against the mean of its
     12 s cycle: 0-1 s +1.28% [0.56, 2.20], 1-2 s +1.13%, 2-3 s +0.81%, 4-5 s +0.08%, 8-9 s -0.87% [-1.23, -0.48].
   - 300 s falls at a random phase of that cycle (2.2 to 9.5 s after the agent's last buy, 10-90%), so no fixed sale
     time can aim at the lift.
   - One sale a coin: 1.5 s after the agent buy nearest 300 s against 1.5 s before it: +1.04% of the sale [-0.17,
     +2.14], +1.32 pts of the stake [+0.29, +2.38]; against exactly 300.0 s: -0.92% [-2.60, +0.76] (one sale a coin has
     a ~6% spread; 300 s was itself a median 4.8 s after a buy). Too noisy alone, hence the sweep:
   - Policies, the sale time T swept over 285-315 s, against today's rule (decide at T + the 0-2 s price poll, land `lat`
     s later): sell on the first agent buy (a fall in the mint supply) seen from T - 6 s by today's 2 s pool polls:
     lat 1 s +0.58 pts [+0.31, +0.86], lat 2 s +0.51 [+0.06, +0.92], lat 3 s +0.51 [-0.09, +1.03]; by 1 s polls lat 1 s
     +0.84 [+0.39, +1.34]; timing it from the agent's rhythm (misses its real buy by a median 0.47 s) +0.80 at lat 1 s.
     Both halves of the coins by time: +0.52 and +0.38 pts (lat 1.5 s). Coins still at 0.6x+ at 300 s gain more
     (+0.8 pts at lat 1 s); crashed coins little, in SOL. The agent-timed sale lands 0.7 s earlier on average.
   - Drift at 290-310 s: -0.09%/s [-0.30, +0.12] (-0.03% a slot), against 1.65% of noise a second.
   - Feasibility: fast_exits_once already reads every held pool every 2 s (PoolPriceWatcher.prices, one
     getMultipleAccounts); adding the coin's mint to that call shows its supply, and a drop between polls is an agent
     buy. Sell on the first drop from boost_sell_after_s - 6 s, with a deadline (~306 s). No new RPC calls, no websocket
     (the only stream client is PumpPortal's, whose token-trade feed is metered). The live sell path (two balance reads,
     Jupiter /build, simulate, send) puts ~1.5-2.5 s between decision and landing; reading the balances beforehand helps.
2. Fee tiers: nothing to gain.
   - Our sale at 300 s: market cap median 391 SOL (10-90% 42-673): 33 of 55 coins pay 1.25% (0.30 creator + 0.93
     protocol + 0.02 LP), 22 pay 1.20% (0.95 + 0.05 + 0.20). Market cap = effective price x the mint supply after the
     agent's burns (3.8% by 300 s): the cut-off is ~1.06x the graduation price. In the tapes, 743 sales above 420 SOL on
     a 1B supply but under it after burns all paid 1.25%; on-chain events show only (125 bps, creator 30) and (120 bps,
     creator 95), with buyback_fee_bps 5000.
   - Picking the moment in 280-320 s with the cheaper tier: 0.003% a trade. No route avoids it (Jupiter routes to the
     canonical pool; non-canonical pools charge 0.30% but don't hold these coins).
   - The creator part is not variable per coin for SOL-paired coins: pump-public-docs (Sep 12) says the curve's and
     pool's creator_fee_bps is for custom-pair coins only, "on SOL- and USDC-paired coins the value is ignored". 0 of
     our 55 coins' curves carry a non-zero value; all 30 on-chain sales paid exactly the schedule. decode_curve's byte
     115 matches the current IDL (pump.json, Sep 12), so the reader is right, but max_creator_fee_bps guards against a
     fee SOL coins can't charge: a SOL coin it skips is a wrongly skipped trade (worth checking the bot's
     "BOOST: creator fee" skips).
3. Landing: 0.0001 SOL is plenty.
   - 0.0001 SOL over the 300,000 CU limit = 333,333 micro-lamports/CU. PumpSwap sales near 300 s used 96k CU (median;
     10-90% 86k-227k). The per-slot minimum price that landed over the last 150 slots (getRecentPrioritizationFees, two
     snapshots Oct 7): PumpSwap program median 0, 90th pct 4.6k-46k; live pools 0-8k. Ours beats 94-100% of slots and
     57% of what other sellers paid at 300 s on our coins (their median 173k, median fee 0.0001 SOL): it lands in the
     next slot or two.
   - A slower landing costs ~0.03% a slot at a fixed-time sale (the drift, not significant). Halving the fee to
     0.00005 SOL saves 0.09% of the stake a transaction (0.19 pts a round trip), break-even at ~3-4 slots of delay;
     at the per-slot minima above it would not delay. For an agent-timed sale speed matters more (the lift fades
     ~0.3-0.4%/s after 2 s).

VERDICT: build the agent-timed sale (~+0.5 pts a trade, CI ~0 to +0.9; ~1 day). Optional: priority fee 0.00005 SOL on
BOOST buys and sales (+0.19 pts a round trip, config only; watch landing on live fills). Fee tiers: nothing.

  python research/margin_study.py                         # the tapes only (no network, ~15 s)
  python research/margin_study.py --rpc --rpc-coins 30    # + ~60 public-RPC reads (fee events, priority fees)
  python research/margin_study.py --per-coin              # section 1c coin by coin
"""

from __future__ import annotations

import argparse
import base64
import bisect
import json
import math
import random
import statistics as st
import struct
import sys
import time
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from memebot.constants import PUMP_AMM_PROGRAM  # noqa: E402
from memebot.strategy.boost import GRAD_PRICE_SOL  # noqa: E402

PUMP_GRAD_MCAP = GRAD_PRICE_SOL * 1e9      # ~411 SOL

TAPES = (ROOT / "data/wallets", ROOT / "data/agent")
# pump.fun's curve (constant product of 30 virtual SOL x 1.073B virtual tokens) completes at 115.005 virtual SOL
CURVE_K = 30.0 * 1_073_000_191.0
CURVE_DONE_SOL = 115.005359
# the canonical PumpSwap pool at migration (measured: the first pool trade of 50 of 56 tapes implies exactly this):
# 84.99 effective SOL (real + 17.585 virtual BOOST SOL) against the 206.9M tokens kept off the curve
X0, Y0 = 84.990361, 206.9e6
SUPPLY0 = 1e9
# pump.fun's fee tiers for canonical SOL pools (pump.fun/docs/fees, Oct 7): (market cap from, lp, protocol, creator)
# in bps; market cap = effective SOL reserve x mint supply / token reserve (FEE_PROGRAM_README.md), mint supply
# after the BOOST burns. Only the first rows matter here.
TIERS = ((0.0, 2, 93, 30), (420.0, 20, 5, 95), (1470.0, 20, 5, 90), (2460.0, 20, 5, 85))
TRADE_SOL = 0.053            # our trade size; tokens = TRADE_SOL / (0.91 x the graduation price)
WINDOW = (240.0, 330.0)      # the window of the agent-buy event study (seconds after graduation)
SALE_T = 300.0
RPC_URL = "https://api.mainnet-beta.solana.com"


def tier(mcap: float) -> tuple[float, float]:
    """(LP fee, total fee) as fractions at this market cap (SOL)."""
    row = TIERS[0]
    for r in TIERS:
        if mcap >= r[0]:
            row = r
    return row[1] / 1e4, (row[1] + row[2] + row[3]) / 1e4


# ---------------------------------------------------------------------------------------------- the tapes

def curve_v(t: dict) -> float:
    """The curve's virtual SOL just before a curve trade, from its SOL and tokens alone (constant product)."""
    x, y = t["sol"], t["tokens"]
    if t["is_buy"]:
        return (-x + math.sqrt(x * x + 4 * CURVE_K * x / y)) / 2
    return (x * y + math.sqrt((x * y) ** 2 + 4 * y * x * CURVE_K)) / (2 * y)


def agent_of(trades: list[dict], g: float) -> str | None:
    """pump.fun's buyback agent: 8+ buys after graduation, never sells, the most SOL."""
    by: dict[str, list[dict]] = defaultdict(list)
    for t in trades:
        if t["ts"] >= g:
            by[t["wallet"]].append(t)
    c = [(sum(x["sol"] for x in v), k) for k, v in by.items()
         if len([x for x in v if x["is_buy"]]) >= 8 and all(x["is_buy"] for x in v)]
    return max(c)[1] if c else None


def load_coin(path: Path) -> dict | None:
    """One tape -> the pool's state after every pool trade, rebuilt from the tokens of each trade alone.

    Constant product on the effective reserves: tokens are exact in the tape, so the token reserve Y is exact and
    the SOL reserve is k / Y; k grows only by the LP fee (0.02% under 420 SOL of market cap, 0.2% above) of each
    trade. The tape's SOL is not used for the state (pump.fun reports some buys with the fee and some without); it
    is used to check it: every buy's SOL must be the pool's input (+0) or the input plus the fee (+1.20-1.25%), and
    every sale's SOL the pool's output less the fee."""
    d = json.loads(path.read_text())
    if not d.get("complete"):
        return None
    g = d["g"]
    tr = sorted((t for t in d["trades"] if t["sol"] > 0 and t["tokens"] > 0), key=lambda t: (t["slot"], t["idx"]))
    if len(tr) < 50:
        return None
    # time of a slot: least squares of the block time (whole seconds, so +0.5) on the slot
    n = len(tr)
    ms, mt = sum(t["slot"] for t in tr) / n, sum(t["ts"] + 0.5 for t in tr) / n
    sxx = sum((t["slot"] - ms) ** 2 for t in tr)
    b = sum((t["slot"] - ms) * (t["ts"] + 0.5 - mt) for t in tr) / sxx
    a = mt - b * ms
    # the pool starts after the buy that completes the curve
    start = None
    for i, t in enumerate(tr):
        if abs(t["ts"] - g) <= 6 and t["is_buy"] and abs(curve_v(t) + t["sol"] - CURVE_DONE_SOL) < 5e-4:
            start = i + 1
            break
    if start is None:
        start = next((i for i, t in enumerate(tr) if t["ts"] >= g), None)
    if start is None:
        return None
    agent = agent_of(tr, g)
    k, y, supply = X0 * Y0, Y0, SUPPLY0
    rows, errs, agent_rows = [], [], []
    for t in tr[start:]:
        x = k / y
        lp, fee = tier(x / y * supply)
        dy = t["tokens"]
        if t["is_buy"]:
            net = x * dy / (y - dy)
            e = t["sol"] / net - 1
            errs.append(min(abs(e), abs(e - fee)))
            y -= dy
            k = (x + net * (1 + lp)) * y
            if t["wallet"] == agent:
                supply -= dy                         # the agent's tokens are burned
                agent_rows.append(len(rows))
        else:
            gross = x * dy / (y + dy)
            errs.append(abs(t["sol"] / gross - 1 + fee))
            y += dy
            k = (x - gross * (1 - lp)) * y
        rows.append((a + b * t["slot"] - g, t["slot"], k / y / y, k, y, supply, t["is_buy"], t["sol"], t["wallet"]))
    errs.sort()
    return {"mint": d["mint"], "symbol": d.get("symbol") or "", "src": path.parent.name, "g": g, "s_per_slot": b,
            "t": [r[0] for r in rows], "slot": [r[1] for r in rows], "p": [r[2] for r in rows],
            "k": [r[3] for r in rows], "y": [r[4] for r in rows], "supply": [r[5] for r in rows],
            "is_buy": [r[6] for r in rows], "sol": [r[7] for r in rows], "wallet": [r[8] for r in rows],
            "agent": agent, "agent_i": agent_rows, "agent_t": [rows[i][0] for i in agent_rows],
            "agent_sol": sum(rows[i][7] for i in agent_rows), "err_med": errs[len(errs) // 2],
            "err_p90": errs[int(0.9 * len(errs))]}


def load_all() -> list[dict]:
    coins, seen = [], set()
    for folder in TAPES:
        for f in sorted(folder.glob("*.json")):
            c = load_coin(f)
            if c is None or c["mint"] in seen or len(c["agent_i"]) < 20:
                continue
            seen.add(c["mint"])
            coins.append(c)
    return coins


# ---------------------------------------------------------------------------------------------- pool state

def idx_at(c: dict, t: float) -> int:
    """Index of the last pool trade at or before time t (seconds after graduation)."""
    return bisect.bisect_right(c["t"], t) - 1


def price_at(c: dict, t: float) -> float:
    i = idx_at(c, t)
    return c["p"][i] if i >= 0 else X0 / Y0


def sale_at(c: dict, t: float, tokens: float) -> float:
    """SOL our sale of `tokens` would get at time t: constant product on the pool then, less that moment's fee."""
    i = idx_at(c, t)
    k, y, supply = (c["k"][i], c["y"][i], c["supply"][i]) if i >= 0 else (X0 * Y0, Y0, SUPPLY0)
    x = k / y
    _, fee = tier(x / y * supply)
    return x * tokens / (y + tokens) * (1 - fee)


def mcap_at(c: dict, t: float) -> float:
    i = idx_at(c, t)
    return c["p"][i] * c["supply"][i] if i >= 0 else X0 / Y0 * SUPPLY0


def window_avg(c: dict, a: float, b: float, step: float = 0.25) -> float:
    n = int((b - a) / step)
    return sum(price_at(c, a + j * step) for j in range(n)) / n


# ---------------------------------------------------------------------------------------------- statistics

def boot(vals_by_coin: list[list[float]], n: int = 2000, seed: int = 7) -> tuple[float, float, float]:
    """Mean of all values pooled, and its 95% interval resampling coins (the values of a coin move together)."""
    rnd = random.Random(seed)
    flat = [v for vs in vals_by_coin for v in vs]
    if not flat:
        return float("nan"), float("nan"), float("nan")
    out = []
    for _ in range(n):
        s = [vals_by_coin[rnd.randrange(len(vals_by_coin))] for _ in vals_by_coin]
        f = [v for vs in s for v in vs]
        out.append(sum(f) / len(f) if f else 0.0)
    out.sort()
    return sum(flat) / len(flat), out[int(0.025 * n)], out[int(0.975 * n)]


def pct(x: float, nd: int = 2) -> str:
    return f"{100 * x:+.{nd}f}%"


def ci(m: tuple[float, float, float], nd: int = 2) -> str:
    return f"{pct(m[0], nd)} [{pct(m[1], nd)}, {pct(m[2], nd)}]"


# ---------------------------------------------------------------------------------------------- 0. the tapes

def section_tapes(coins: list[dict]) -> None:
    print(f"\n== 0. THE TAPES: {len(coins)} complete tapes ({sum(c['src'] == 'wallets' for c in coins)} from "
          f"data/wallets, {sum(c['src'] == 'agent' for c in coins)} from data/agent), pool state rebuilt trade by trade")
    em = st.median(c["err_med"] for c in coins)
    e9 = st.median(c["err_p90"] for c in coins)
    print(f"   check: each trade's SOL against the rebuilt pool (after allowing for the fee): median error {pct(em, 3)},"
          f" 90th pct {pct(e9, 3)} (median over coins); worst coin's median {pct(max(c['err_med'] for c in coins), 3)}")
    n_ag = [len(c["agent_i"]) for c in coins]
    gaps = [b - a for c in coins for a, b in zip(c["agent_t"], c["agent_t"][1:])]
    print(f"   the agent: {min(n_ag)}-{max(n_ag)} buys a coin (median {st.median(n_ag):.0f}), "
          f"{st.median(c['agent_sol'] for c in coins):.3f} SOL a coin (median), first buy at "
          f"{st.median(c['agent_t'][0] for c in coins):.1f} s (range {min(c['agent_t'][0] for c in coins):.1f}-"
          f"{max(c['agent_t'][0] for c in coins):.1f}), last at {st.median(c['agent_t'][-1] for c in coins):.0f} s "
          f"({min(c['agent_t'][-1] for c in coins):.0f}-{max(c['agent_t'][-1] for c in coins):.0f}); gap between "
          f"buys median {st.median(gaps):.2f} s, 5-95% {sorted(gaps)[len(gaps) // 20]:.2f}-"
          f"{sorted(gaps)[19 * len(gaps) // 20]:.2f} s; seconds a slot {st.median(c['s_per_slot'] for c in coins):.3f}")
    sizes = [c["sol"][i] for c in coins for i in c["agent_i"]]
    print(f"   agent buy size: median {st.median(sizes):.3f} SOL, 5-95% {sorted(sizes)[len(sizes) // 20]:.3f}-"
          f"{sorted(sizes)[19 * len(sizes) // 20]:.3f}")


# ---------------------------------------------------------------------------------------------- 1. the agent's buys

OFFSETS = (-3.0, -2.0, -1.0, -0.5, 0.0, 0.5, 1.0, 1.5, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0)


def events(c: dict) -> list[dict]:
    """The agent's buys in the window, with the pool price around each."""
    out = []
    w_avg = window_avg(c, *WINDOW)
    for j, i in enumerate(c["agent_i"]):
        ta = c["t"][i]
        if not WINDOW[0] <= ta <= WINDOW[1] - 11:
            continue
        before = c["p"][i - 1]
        after = c["p"][i]                                       # right after the agent's own trade
        local = window_avg(c, ta - 6, ta + 6)                   # the 12 s around it (one agent cycle)
        nxt = c["agent_t"][j + 1] if j + 1 < len(c["agent_t"]) else None
        # price at ta + k: k = 0 is the end of the agent's slot (same-slot trades after it included)
        at = {k: price_at(c, ta + k) for k in OFFSETS}
        out.append({"ta": ta, "before": before, "after": after, "w": w_avg, "local": local, "at": at, "next": nxt,
                    "same_slot_after": price_at(c, c["t"][i])})
    return out


def section_events(coins: list[dict]) -> None:
    print(f"\n== 1a. THE PRICE AROUND EACH AGENT BUY ({WINDOW[0]:.0f}-{WINDOW[1]:.0f} s after graduation): mean over "
          f"buys, 95% CI resampling coins")
    ev = {c["mint"]: events(c) for c in coins}
    n = sum(len(v) for v in ev.values())
    imp = boot([[e["after"] / e["before"] - 1 for e in v] for v in ev.values()])
    print(f"   {n} agent buys on {len(coins)} coins; the agent's own trade moves the price {ci(imp)}")
    print(f"   {'t - agent buy':>14} {'vs the 90 s window avg':>28} {'vs the 12 s around the buy':>28} "
          f"{'vs just before the buy':>28}")
    rows = [("just before", lambda e: e["before"]), ("just after", lambda e: e["after"])]
    rows += [(f"{k:+.1f} s", (lambda kk: lambda e: e["at"][kk])(k)) for k in OFFSETS]
    for name, fn in rows:
        a = boot([[fn(e) / e["w"] - 1 for e in v] for v in ev.values()])
        b = boot([[fn(e) / e["local"] - 1 for e in v] for v in ev.values()])
        cc = boot([[fn(e) / e["before"] - 1 for e in v] for v in ev.values()])
        print(f"   {name:>14} {ci(a):>28} {ci(b):>28} {ci(cc):>28}")
    # how much of the agent's push is gone after k seconds
    for k in (1.0, 2.0, 3.0, 6.0, 11.0):
        kept = [[(e["at"][k] / e["before"] - 1) / (e["after"] / e["before"] - 1) for e in v
                 if e["after"] > e["before"]] for v in ev.values()]
        flat = sorted(x for v in kept for x in v)
        print(f"   share of the agent's push still in the price {k:4.1f} s later: median {flat[len(flat) // 2]:+.2f}")


def our_tokens() -> float:
    return TRADE_SOL / (0.91 * GRAD_PRICE_SOL)


def nearest_agent(c: dict, t: float, lo: float = -6.0, hi: float = 6.0) -> float | None:
    """The agent buy nearest to t, within [t + lo, t + hi]."""
    cand = [a for a in c["agent_t"] if t + lo <= a <= t + hi]
    return min(cand, key=lambda a: abs(a - t)) if cand else None


def first_agent_after(c: dict, t: float, within: float = 13.0) -> float | None:
    return next((a for a in c["agent_t"] if t <= a <= t + within), None)


def gain(c: dict, t_new: float, t_base: float) -> tuple[float, float]:
    """A sale at t_new instead of t_base: (change in % of the sale, change in points of our 0.053 SOL stake)."""
    tok = our_tokens()
    new, base = sale_at(c, t_new, tok), sale_at(c, t_base, tok)
    return new / base - 1, (new - base) / TRADE_SOL


def healthy(c: dict) -> bool:
    """The coin still trades at 0.6x+ of the graduation price at 300 s (16 of the 55 had crashed by then)."""
    return price_at(c, SALE_T) >= 0.6 * GRAD_PRICE_SOL


def section_sale(coins: list[dict], verbose: bool = True) -> dict:
    tok = our_tokens()
    print(f"\n== 1c. OUR SALE AROUND 300 s, ONE SALE A COIN ({TRADE_SOL} SOL trade = {tok / 1e3:.0f}k tokens bought at 0.91x;"
          f" SOL received incl. impact and that moment's fee tier, against a sale at exactly 300.0 s; in % of the sale and"
          f" in points of the stake; 95% CI resampling coins)")
    rows = []
    for c in coins:
        a = nearest_agent(c, SALE_T)
        if a is None:
            continue
        r = {"sym": c["symbol"][:10], "a": a, "ok": healthy(c), "lvl": price_at(c, SALE_T) / GRAD_PRICE_SOL}
        for d in (0.5, 1.0, 1.5, 2.0, 3.0):
            r[f"after{d}"] = gain(c, a + d, SALE_T)
            r[f"before{d}"] = gain(c, a - d, SALE_T)
        r["avb"] = gain(c, a + 1.5, a - 1.5)
        rows.append(r)
    print(f"   {len(rows)} coins with an agent buy within 6 s of 300 s (median {st.median(r['a'] for r in rows) - 300:+.1f} s "
          f"from 300); {sum(r['ok'] for r in rows)} still at 0.6x+ of the graduation price at 300 s")
    for d in (0.5, 1.0, 1.5, 2.0, 3.0):
        print(f"   {d:3.1f} s after the agent buy nearest 300 s: {ci(boot([[r[f'after{d}'][0]] for r in rows]))} of the sale, "
              f"{ci(boot([[r[f'after{d}'][1]] for r in rows]))} pts;  {d:3.1f} s before it: "
              f"{ci(boot([[r[f'before{d}'][0]] for r in rows]))}, {ci(boot([[r[f'before{d}'][1]] for r in rows]))} pts")
    for name, sel in (("all coins", rows), ("0.6x+ at 300 s", [r for r in rows if r["ok"]]),
                      ("crashed by 300 s", [r for r in rows if not r["ok"]])):
        wins = sum(r["avb"][0] > 0 for r in sel)
        print(f"   1.5 s after vs 1.5 s before the same agent buy, {name:>16} ({len(sel)}): "
              f"{ci(boot([[r['avb'][0]] for r in sel]))} of the sale (median {pct(st.median(r['avb'][0] for r in sel))}, "
              f"better on {wins}), {ci(boot([[r['avb'][1]] for r in sel]))} pts of the stake")
    if verbose:
        print(f"   per coin: {'coin':>10} {'x grad':>6} {'agent buy':>9} {'+1.5 s':>8} {'-1.5 s':>8} {'+1.5 vs -1.5':>12}")
        for r in rows:
            print(f"   {'':9} {r['sym']:>10} {r['lvl']:6.2f} {r['a'] - 300:+8.1f}s {pct(r['after1.5'][0]):>8} "
                  f"{pct(r['before1.5'][0]):>8} {pct(r['avb'][0]):>12}")
    return {"rows": rows}


def section_policy(coins: list[dict]) -> None:
    """What the bot could actually do: its sale lands `lat` s after it decides. Today it decides at 300 s (+ up to
    its 2 s price poll, 1 s on average); agent-timed, it watches the pool from 6 s before its sale time and sells when
    it sees the agent's next buy (pool polls every `poll` s: seen 0-`poll` s late), or times the agent's next buy from
    its rhythm so far. The sale time T is swept over 285-315 s every 0.5 s (300 s itself has a random phase in the
    agent's cycle, so one sale a coin wastes most of the data); the coin is the resampling unit."""
    print("\n== 1d. POLICIES THE BOT COULD RUN, sale time T swept over 285-315 s (lands `lat` s after the decision; "
          "against today's rule, T + 0-2 s poll + lat; % of the sale / points of the stake; one value a coin, 95% CI "
          "resampling coins)")
    rnd = random.Random(11)
    sched_err = []
    out = {}
    names = ("detect1", "detect2", "schedule", "before1")
    for lat in (0.5, 1.0, 2.0, 3.0):
        res: dict[str, dict[str, list[list[float]]]] = {k: {"rel": [], "pts": [], "ok": []} for k in names}
        shift = []
        for c in coins:
            vals: dict[str, dict[str, list[float]]] = {k: {"rel": [], "pts": []} for k in names}
            for j in range(60):
                T = 285.0 + 0.5 * j
                u2, u1 = rnd.uniform(0, 2), rnd.uniform(0, 1)
                t_base = T + u2 + lat
                a = first_agent_after(c, T - 6.0, 14.0)
                if a is None:
                    continue
                times = {"detect1": a + u1 + lat,          # 1 s pool polls from T - 6 s
                         "detect2": a + u2 + lat,          # today's 2 s polls
                         "before1": a - 1.0}               # the worst case
                past = [x for x in c["agent_t"] if x < T - 10.0]
                if len(past) >= 3:
                    per = (past[-1] - past[0]) / (len(past) - 1)
                    nxt = past[-1]
                    while nxt < T - 6.0:
                        nxt += per
                    times["schedule"] = nxt + 0.3 + lat    # send 0.3 s after the predicted buy
                    if lat == 1.0:
                        real = nearest_agent(c, nxt, -6, 6)
                        if real is not None:
                            sched_err.append(abs(nxt - real))
                shift.append(times["detect1"] - t_base)
                for k, tn in times.items():
                    r, p = gain(c, tn, t_base)
                    vals[k]["rel"].append(r)
                    vals[k]["pts"].append(p)
            for k in names:
                res[k]["rel"].append(vals[k]["rel"])
                res[k]["pts"].append(vals[k]["pts"])
                res[k]["ok"].append(vals[k]["pts"] if healthy(c) else [])
        out[lat] = {k: {m: boot(v) for m, v in res[k].items()} for k in names}
        o = out[lat]
        print(f"   lands {lat:.1f} s after deciding (agent-timed sales land {st.mean(shift):+.1f} s from today's on average):")
        for k, label in (("detect1", "sell on the agent buy seen by 1 s polls"), ("detect2", "seen by today's 2 s polls"),
                         ("schedule", "timed from its rhythm"), ("before1", "1 s before an agent buy (worst)")):
            print(f"      {label:>40}: {ci(o[k]['rel'])} of the sale, {ci(o[k]['pts'])} pts of the stake "
                  f"(0.6x+ coins only: {ci(o[k]['ok'])} pts)")
    # robustness: the 2 s-poll rule (lands 1.5 s after deciding) on each half of the coins, by graduation time
    order = sorted(coins, key=lambda c: c["g"])
    for name, half in (("first half by time", order[:len(order) // 2]), ("second half", order[len(order) // 2:])):
        v = []
        for c in half:
            vv = []
            for j in range(60):
                T = 285.0 + 0.5 * j
                u2 = rnd.uniform(0, 2)
                a = first_agent_after(c, T - 6.0, 14.0)
                if a is not None:
                    vv.append(gain(c, a + rnd.uniform(0, 2) + 1.5, T + u2 + 1.5)[1])
            v.append(vv)
        print(f"   2 s polls, lands 1.5 s after deciding, {name} ({len(half)} coins): {ci(boot(v))} pts of the stake")
    sched_err.sort()
    print(f"   the rhythm (mean gap of the agent's earlier buys) misses its real next buy by median "
          f"{sched_err[len(sched_err) // 2]:.2f} s, 90th pct {sched_err[int(0.9 * len(sched_err))]:.2f} s")
    return out


def section_phase(coins: list[dict]) -> None:
    """Price against the agent's cycle: every cycle (agent buy to the next, under 13 s apart) starting 200-330 s, the
    price at each 0.1 s against the cycle's own mean (which removes the coin's level and most of the trend)."""
    print("\n== 1b. THE AGENT'S CYCLE: price by time since the agent's last buy, against the mean of that cycle (cycles "
          "starting 200-330 s; mean, 95% CI resampling coins)")
    per_bin: dict[int, list[list[float]]] = defaultdict(list)
    for c in coins:
        mine: dict[int, list[float]] = defaultdict(list)
        at = c["agent_t"]
        for a, b in zip(at, at[1:]):
            if not 200 <= a <= 330 or b - a > 13:
                continue
            cyc = [price_at(c, a + 1e-4 + 0.1 * j) for j in range(int((b - a) / 0.1))]
            mean = sum(cyc) / len(cyc)
            for j, p in enumerate(cyc):
                mine[int(j * 0.1 / 1.0)].append(p / mean - 1)
        for k in range(12):
            per_bin[k].append(mine.get(k, []))
    for k in range(12):
        print(f"   {k:2d}-{k + 1:2d} s after the agent's buy: {ci(boot(per_bin[k]))}")
    last = []
    for c in coins:
        prev = [a for a in c["agent_t"] if a <= SALE_T]
        if prev:
            last.append(SALE_T - prev[-1])
    last.sort()
    q = [last[int(f * len(last))] for f in (0.1, 0.25, 0.5, 0.75, 0.9)]
    print(f"   300 s falls this long after the agent's last buy (10/25/50/75/90%): "
          f"{', '.join(f'{x:.1f}' for x in q)} s: a random phase, so a fixed sale time can't pick the good part")


def section_drift(coins: list[dict]) -> None:
    print("\n== 1e. THE DRIFT AROUND 300 s (cost of a later sale): mean price change from t to t + d, t every 0.25 s "
          "in 290-310 s, one value a coin")
    for d in (0.27, 0.54, 1.0, 2.0, 3.0, 6.0):
        vals = []
        for c in coins:
            v = [price_at(c, 290 + j * 0.25 + d) / price_at(c, 290 + j * 0.25) - 1 for j in range(80)]
            vals.append([sum(v) / len(v)])
        absd = []
        for c in coins:
            absd += [abs(price_at(c, 290 + j * 0.25 + d) / price_at(c, 290 + j * 0.25) - 1) for j in range(80)]
        print(f"   +{d:4.2f} s ({d / 0.268:4.1f} slots): mean {ci(boot(vals), 3)}, mean |change| {pct(st.mean(absd), 2)}")
    # the long trend: 240 -> 330 s
    tr = [[price_at(c, 330) / price_at(c, 240) - 1] for c in coins]
    print(f"   240 -> 330 s: {ci(boot(tr))} ({pct(boot(tr)[0] / 90, 3)}/s)")
    # trades a second around the sale (how often a 1 s poll sees a new state at all)
    rate = [sum(1 for t in c["t"] if 290 <= t < 310) / 20 for c in coins]
    print(f"   pool trades a second at 290-310 s: median {st.median(rate):.1f} (10-90%: "
          f"{sorted(rate)[len(rate) // 10]:.1f}-{sorted(rate)[9 * len(rate) // 10]:.1f})")


# ---------------------------------------------------------------------------------------------- 2. fee tiers

def section_tiers(coins: list[dict]) -> None:
    print("\n== 2a. PUMPSWAP FEE TIER OF OUR SALE (pump.fun/docs/fees, read Oct 7: under 420 SOL of market cap 1.25% = 0.30"
          " creator + 0.93 protocol + 0.02 LP; 420-1,470 SOL 1.20% = 0.95 + 0.05 + 0.20; market cap = price x mint supply,"
          " FEE_PROGRAM_README.md)")
    # the tape says which tier each sale paid: its SOL against the rebuilt pool's output (nearest of 1.20 / 1.25%; the
    # rebuilt state drifts up to ~0.04% above 420 SOL, where the LP keeps 0.2%)
    hits: dict[tuple[str, str], int] = defaultdict(int)
    paid: dict[str, list[float]] = defaultdict(list)
    for c in coins:
        for i in range(1, len(c["t"])):
            tp = tier_paid(c, i)
            if tp is None:
                continue
            m_burn, fee = tp
            m_1b = m_burn / c["supply"][i - 1] * SUPPLY0
            if 380 <= m_1b <= 470:
                side = ("<420" if m_burn < 420 else ">=420") + " with burns / " + ("<420" if m_1b < 420 else ">=420") \
                    + " on 1B"
                hits[(side, "1.25%" if abs(fee - 0.0125) < abs(fee - 0.012) else "1.20%")] += 1
            if 300 <= m_burn <= 600:
                paid["<420" if m_burn < 420 else ">=420"].append(fee)
    print("   sales of 0.01+ SOL at 380-470 SOL of market cap on a 1B supply, by the tier they paid (from the tape):")
    for side in sorted({s for s, _ in hits}):
        print(f"      market cap {side:>30}: " + ", ".join(f"{f} {hits[(side, f)]}" for f in ("1.25%", "1.20%")))
    for side, v in sorted(paid.items()):
        v.sort()
        print(f"   sales at 300-600 SOL, market cap {side:>5} (with burns): fee paid median {v[len(v) // 2]:.3%}, "
              f"10-90% {v[len(v) // 10]:.3%}-{v[9 * len(v) // 10]:.3%} ({len(v)} sales)")
    m300 = [mcap_at(c, SALE_T) for c in coins]
    lo = sum(1 for m in m300 if m < 420)
    print(f"   our sale at 300 s: market cap median {st.median(m300):.0f} SOL (10-90%: {sorted(m300)[len(m300) // 10]:.0f}-"
          f"{sorted(m300)[9 * len(m300) // 10]:.0f}); {lo} of {len(m300)} coins in the 1.25% tier, "
          f"{len(m300) - lo} in the 1.20% tier; burned by then: median "
          f"{st.median(1 - c['supply'][max(idx_at(c, SALE_T), 0)] / SUPPLY0 for c in coins):.1%} of supply, so the "
          f"cut-off is ~{420 / (1 - st.median(1 - c['supply'][max(idx_at(c, SALE_T), 0)] / SUPPLY0 for c in coins)) / PUMP_GRAD_MCAP:.2f}x"
          f" the graduation price")
    # the best moment in 280-320 s for the fee alone
    best = []
    for c in coins:
        f300 = tier(mcap_at(c, SALE_T))[1]
        fbest = min(tier(mcap_at(c, SALE_T + d))[1] for d in range(-20, 21))
        best.append(f300 - fbest)
    print(f"   choosing the cheapest tier anywhere in 280-320 s would save {st.mean(best):.3%} of the sale on average "
          f"(only coins near 420 SOL can change tier, and by 0.05 points)")


# ---------------------------------------------------------------------------------------------- RPC (sections 2b, 3)

class Rpc:
    """A polite JSON-RPC client for the public endpoint: one call at a time, `gap` s apart, backs off on 429."""

    def __init__(self, url: str = RPC_URL, gap: float = 0.7) -> None:
        import ssl

        import httpx

        ctx = ssl.create_default_context()
        try:
            import certifi

            ctx.load_verify_locations(certifi.where())
        except Exception:
            pass
        self.http = httpx.Client(timeout=30.0, verify=ctx)
        self.url, self.gap, self.last, self.calls = url, gap, 0.0, 0

    def call(self, method: str, params: list | None = None):
        for attempt in range(6):
            wait = self.last + self.gap - time.time()
            if wait > 0:
                time.sleep(wait)
            self.last = time.time()
            self.calls += 1
            try:
                r = self.http.post(self.url, json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params or []})
            except Exception as exc:
                print(f"   ({method}: {exc}; retrying)")
                time.sleep(2.0 * (attempt + 1))
                continue
            if r.status_code == 429:
                time.sleep(float(r.headers.get("retry-after") or 5 * (attempt + 1)))
                continue
            d = r.json()
            if "error" in d:
                if attempt < 5 and d["error"].get("code") in (-32005, 429):
                    time.sleep(5 * (attempt + 1))
                    continue
                raise RuntimeError(f"{method}: {d['error']}")
            return d.get("result")
        raise RuntimeError(f"{method}: gave up")


B58 = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
EVENT_IX_TAG = bytes.fromhex("e445a52e51cb9a1d")      # anchor emit_cpi! prefix
SELL_EVENT = bytes([62, 47, 55, 10, 165, 3, 220, 42])
BUY_EVENT = bytes([103, 244, 82, 31, 44, 245, 119, 119])
COMPUTE_BUDGET = "ComputeBudget111111111111111111111111111111"


def b58decode(s: str) -> bytes:
    n = 0
    for ch in s:
        n = n * 58 + B58.index(ch)
    raw = n.to_bytes((n.bit_length() + 7) // 8, "big")
    return bytes(len(s) - len(s.lstrip("1"))) + raw


def event_payloads(tx: dict) -> list[bytes]:
    """Anchor events of a transaction: 'Program data:' logs and emit_cpi! inner instructions."""
    out = []
    for line in (tx.get("meta") or {}).get("logMessages") or []:
        if line.startswith("Program data: "):
            try:
                out.append(base64.b64decode(line[14:]))
            except ValueError:
                pass
    for inner in (tx.get("meta") or {}).get("innerInstructions") or []:
        for ix in inner.get("instructions") or []:
            data = ix.get("data")
            if isinstance(data, str):
                try:
                    raw = b58decode(data)
                except ValueError:
                    continue
                if raw[:8] == EVENT_IX_TAG:
                    out.append(raw[8:])
    return out


def decode_amm_event(raw: bytes) -> dict | None:
    """pump_amm SellEvent / BuyEvent (pump-public-docs idl/pump_amm.json, Sep 12): the fields this study reads."""
    if raw[:8] not in (SELL_EVENT, BUY_EVENT):
        return None
    sell = raw[:8] == SELL_EVENT
    u = lambda off: struct.unpack_from("<Q", raw, off)[0]  # noqa: E731
    ev = {"side": "sell" if sell else "buy", "pool_base": u(48) / 1e6, "pool_quote": u(56) / 1e9,
          "quote_amount": u(64) / 1e9, "lp_bps": u(72), "protocol_bps": u(88), "user_quote": u(112) / 1e9}
    if sell:
        off = 120 + 7 * 32
        ev.update({"creator_bps": u(off), "cashback_bps": u(off + 16), "buyback_bps": u(off + 32)})
        off += 48
    else:
        return ev             # the buy event's tail has a string in it; sells are what we need
    ev["virtual_quote"] = int.from_bytes(raw[off:off + 16], "little", signed=True) / 1e9
    ev["base_supply"] = u(off + 17) / 1e6 if len(raw) >= off + 25 else None
    return ev


def compute_budget(tx: dict) -> tuple[int | None, int | None]:
    """(compute unit limit, price in micro-lamports per unit) from the ComputeBudget instructions."""
    msg = tx["transaction"]["message"]
    keys = msg.get("accountKeys") or []
    keys = [k["pubkey"] if isinstance(k, dict) else k for k in keys]
    keys += ((tx.get("meta") or {}).get("loadedAddresses") or {}).get("writable", []) + \
        ((tx.get("meta") or {}).get("loadedAddresses") or {}).get("readonly", [])
    limit = price = None
    for ix in msg.get("instructions") or []:
        pid = ix.get("programId") or (keys[ix["programIdIndex"]] if "programIdIndex" in ix else None)
        if pid != COMPUTE_BUDGET or not isinstance(ix.get("data"), str):
            continue
        raw = b58decode(ix["data"])
        if raw[:1] == b"\x02" and len(raw) >= 5:
            limit = struct.unpack_from("<I", raw, 1)[0]
        elif raw[:1] == b"\x03" and len(raw) >= 9:
            price = struct.unpack_from("<Q", raw, 1)[0]
    return limit, price


def get_tx(rpc: Rpc, sig: str) -> dict | None:
    return rpc.call("getTransaction", [sig, {"encoding": "json", "maxSupportedTransactionVersion": 1,
                                             "commitment": "confirmed"}])


def section_rpc_fees(coins: list[dict], rpc: Rpc, n: int) -> list[dict]:
    """The sale nearest 300 s on each coin, read on-chain: the fee tier it paid, the pool it saw (a check of the rebuilt
    state), and what it paid to land."""
    print(f"\n== 2b. ON-CHAIN CHECK: the PumpSwap sale nearest 300 s (0.01-0.5 SOL) on {n} coins, its SellEvent and its "
          f"compute budget (public RPC)")
    from memebot.data.pool_price import bonding_curve_address

    rows = []
    for c in coins[:n]:
        d = json.loads(((ROOT / "data" / c["src"]) / f"{c['mint']}.json").read_text())
        sells = [t for t in d["trades"] if not t["is_buy"] and 0.01 <= t["sol"] <= 0.5 and t["ts"] >= c["g"] + 1]
        if not sells:
            continue
        t = min(sells, key=lambda t: abs(t["ts"] - c["g"] - SALE_T))
        try:
            tx = get_tx(rpc, t["tx"])
        except RuntimeError as exc:
            print(f"   {c['symbol'][:10]}: {exc}")
            continue
        if not tx:
            continue
        ev = next((e for e in (decode_amm_event(p) for p in event_payloads(tx)) if e and e["side"] == "sell"), None)
        if ev is None:
            continue
        lim, price = compute_budget(tx)
        meta = tx.get("meta") or {}
        nsig = len(tx["transaction"].get("signatures") or [1])
        i = bisect.bisect_left(c["slot"], t["slot"])            # the rebuilt state just before this slot's trades
        j = next((jj for jj in range(max(i, 0), len(c["slot"])) if c["slot"][jj] == t["slot"]
                  and c["is_buy"][jj] is False and abs(c["sol"][jj] - t["sol"]) < 1e-9), None)
        mine = c["p"][j - 1] if j else None
        eff_quote = ev["pool_quote"] + ev["virtual_quote"]
        chain_price = eff_quote / ev["pool_base"] if ev["pool_base"] else None
        rows.append({"sym": c["symbol"][:10], "t": t["ts"] - c["g"], "fee_bps": ev["lp_bps"] + ev["protocol_bps"]
                     + ev["creator_bps"], "creator_bps": ev["creator_bps"], "buyback_bps": ev["buyback_bps"],
                     "mcap": eff_quote * (ev["base_supply"] or SUPPLY0) / ev["pool_base"] if ev["pool_base"] else None,
                     "virtual": ev["virtual_quote"], "price_err": (mine / chain_price - 1) if mine and chain_price else None,
                     "cu": meta.get("computeUnitsConsumed"), "cu_limit": lim, "cu_price": price or 0,
                     "prio_sol": (meta.get("fee", 0) - 5000 * nsig) / 1e9, "supply": ev["base_supply"],
                     "my_supply": c["supply"][j - 1] if j else None})
    if not rows:
        print("   no transactions read")
        return rows
    fees = defaultdict(int)
    for r in rows:
        fees[(r["fee_bps"], r["creator_bps"], r["buyback_bps"])] += 1
    print("   fee paid (total bps, creator bps, buyback bps): " + ", ".join(f"{k}: {v}" for k, v in sorted(fees.items())))
    errs = sorted(abs(r["price_err"]) for r in rows if r["price_err"] is not None)
    if errs:
        print(f"   rebuilt pool price vs the event's reserves (real + virtual SOL / tokens): median |error| "
              f"{errs[len(errs) // 2]:.4%}, max {errs[-1]:.4%} ({len(errs)} matched)")
    sup = [(r["my_supply"] / r["supply"] - 1) for r in rows if r["supply"] and r["my_supply"]]
    if sup:
        print(f"   rebuilt mint supply (1B less the agent's tokens) vs the event's base_supply: median "
              f"{st.median(sup):+.4%}, max |.| {max(abs(x) for x in sup):.4%}")
    print(f"   virtual SOL in these pools: {sorted({round(r['virtual'], 3) for r in rows})}")
    lo = sum(1 for r in rows if r["mcap"] and r["mcap"] < 420)
    print(f"   market cap from the event: median {st.median(r['mcap'] for r in rows if r['mcap']):.0f} SOL; {lo} of "
          f"{len(rows)} under 420")
    # creator-set fees on our coins' curves (SOL-paired coins should all read 0, or be ignored)
    try:
        res = rpc.call("getMultipleAccounts", [[bonding_curve_address(c["mint"]) for c in coins[:100]],
                                               {"encoding": "base64"}])
        nz = []
        for c, acc in zip(coins, (res or {}).get("value") or []):
            if acc and acc.get("data"):
                raw = base64.b64decode(acc["data"][0])
                if len(raw) >= 123:
                    bps = struct.unpack_from("<Q", raw, 115)[0]
                    if bps:
                        nz.append((c["symbol"][:10], bps))
        print(f"   creator_fee_bps on our {min(len(coins), 100)} coins' curves (decode_curve's byte 115): "
              f"{len(nz)} non-zero {nz[:8]}")
    except RuntimeError as exc:
        print(f"   curve accounts: {exc}")
    return rows


def tier_paid(c: dict, i: int) -> tuple[float, float] | None:
    """(market cap before the sale, fee it paid) for pool trade i if it is a sale of 0.01+ SOL."""
    if c["is_buy"][i] or c["sol"][i] < 0.01 or i == 0:
        return None
    k, y = c["k"][i - 1], c["y"][i - 1]
    x = k / y
    dy = c["y"][i] - y
    return x / y * c["supply"][i - 1], 1 - c["sol"][i] / (x * dy / (y + dy))


def section_rpc_landing(rows: list[dict], rpc: Rpc, our_cu_limit: int, our_fee_sol: float) -> None:
    our_price = our_fee_sol * 1e15 / our_cu_limit
    print(f"\n== 3. LANDING THE SALE: our sale sets {our_cu_limit:,} CU at {our_price:,.0f} micro-lamports/CU "
          f"(= {our_fee_sol} SOL)")
    if rows:
        cu = sorted(r["cu"] for r in rows if r["cu"])
        pr = sorted(r["cu_price"] for r in rows)
        ps = sorted(r["prio_sol"] for r in rows)
        q = lambda v, f: v[min(len(v) - 1, int(f * len(v)))]  # noqa: E731
        print(f"   the {len(rows)} sales above (all landed): compute used median {q(cu, .5):,} (10-90% {q(cu, .1):,}-"
              f"{q(cu, .9):,}); their CU price median {q(pr, .5):,.0f}, 75% {q(pr, .75):,.0f}, 90% {q(pr, .9):,.0f}; "
              f"priority fee paid median {q(ps, .5):.6f} SOL, 90% {q(ps, .9):.6f}; ours ranks above "
              f"{sum(1 for p in pr if p < our_price) / len(pr):.0%} of them by CU price")
    # what it takes to land now: per-slot minimum fees of transactions touching hot PumpSwap pools
    try:
        sigs = rpc.call("getSignaturesForAddress", [PUMP_AMM_PROGRAM, {"limit": 25}]) or []
    except RuntimeError as exc:
        print(f"   {exc}")
        return
    pools = []
    for s in sigs[:12]:
        if len(pools) >= 4:
            break
        if s.get("err"):
            continue
        tx = get_tx(rpc, s["signature"])
        if not tx:
            continue
        msg = tx["transaction"]["message"]
        keys = list(msg.get("accountKeys") or []) + (tx["meta"].get("loadedAddresses") or {}).get("writable", []) + \
            (tx["meta"].get("loadedAddresses") or {}).get("readonly", [])
        inner = [ix for g in (tx["meta"].get("innerInstructions") or []) for ix in g.get("instructions") or []]
        for ix in (msg.get("instructions") or []) + inner:
            if keys[ix["programIdIndex"]] == PUMP_AMM_PROGRAM and len(ix.get("accounts") or []) >= 10:
                p = keys[ix["accounts"][0]]
                if p not in pools:
                    pools.append(p)
    sets = [("all of Solana", []), ("the PumpSwap program id", [PUMP_AMM_PROGRAM])] + \
        [(f"pool {p[:6]} (live now)", [p]) for p in pools]
    for name, accs in sets:
        try:
            res = rpc.call("getRecentPrioritizationFees", [accs] if accs else [])
        except RuntimeError as exc:
            print(f"   {name}: {exc}")
            continue
        v = sorted(float(r.get("prioritizationFee") or 0) for r in res or [])
        if not v:
            continue
        q = lambda f: v[min(len(v) - 1, int(f * len(v)))]  # noqa: E731
        print(f"   {name:>26}: per-slot minimum to land over {len(v)} slots: median {q(.5):,.0f}, 75% {q(.75):,.0f}, "
              f"90% {q(.9):,.0f}, max {v[-1]:,.0f} micro-lamports/CU; ours beats {sum(1 for x in v if x < our_price) / len(v):.0%}"
              f" of slots")


# ---------------------------------------------------------------------------------------------- main

def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--rpc", action="store_true", help="also read fee events and priority fees from the public RPC")
    ap.add_argument("--rpc-coins", type=int, default=30, help="coins whose 300 s sale is read on-chain")
    ap.add_argument("--per-coin", action="store_true", help="print section 1c coin by coin")
    args = ap.parse_args()
    coins = load_all()
    section_tapes(coins)
    section_events(coins)
    section_phase(coins)
    section_sale(coins, verbose=args.per_coin)
    section_policy(coins)
    section_drift(coins)
    section_tiers(coins)
    if args.rpc:
        sys.path.insert(0, str(ROOT))
        from memebot.config import ExecutionConfig

        exe = ExecutionConfig()
        rpc = Rpc()
        rows = section_rpc_fees(coins, rpc, args.rpc_coins)
        section_rpc_landing(rows, rpc, exe.build_compute_units, exe.priority_fee_sol)
        print(f"\n   ({rpc.calls} public RPC calls)")


if __name__ == "__main__":
    main()
