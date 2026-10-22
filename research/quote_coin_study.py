"""Can the bot's rule trade the pump.fun coins quoted in something other than SOL? (Oct 21, the owner's question)

pump.fun now launches coins quoted in USDC, in its own PUMP token, in tokenized stocks (Take-Two, "TTWO"), in pre-IPO
tokens ("Anthropic PreStock") and in other memecoins, and the BOOST buyback buys those back too. The bot's scanner
only accepts curves quoted in SOL. Ideas #338: on Oct 4-5 these were ~6% of graduations; on Oct 21 about a quarter
of the curve coins nearest graduation.

DATA, two sets, nothing from the bot's own journal:
  live  research/quote_watch.py's watch of pump.fun's "graduating" board and of every listed coin's bonding curve
        on-chain (from Oct 21, in pieces), then for each coin that reached 60%: pump.fun's 1-second candles (in SOL
        and in its QUOTE), its graduation time (PumpSwap's pool), its Mayhem flag (the curve account) and k (below).
        Graduates and never-graduates both, as the watch saw them, so the never-graduate share is the real one.
  H     the Oct 4-5 graduations (data/sandwich/list.jsonl, research/market_map_study.py: 1,049 in 22 h): every
        non-SOL one the scanner could trigger on (not a one-buy launch, not Mayhem: 28 PUMP, 17 other quotes, no
        USDC: 10 of 14 USDC graduations were Mayhem coins and the rest one-buy launches), with 40 SOL ones drawn at
        random. Graduates only, which flatters any rule (no never-graduates); the SOL control flatters the same way:
        set O, the SOL graduates of the same hours whose 1-second candles were saved on Oct 6 (research/
        longwin_study.py, research/entry_bias_study.o_coins). pump.fun no longer keeps H's 1-second candles, so its
        prices come from its trades (trade_path); the 40 SOL coins check those against O's candles, buy for buy.
        The trigger is the first second at 60% in the minute the 1-minute closes first reach it (the 15%-below-high
        filter isn't applied to H).

PROGRESS: frac = ((virtual tokens - real tokens) / virtual tokens)^2 on-chain, the share of the graduation price,
the same formula for every quote (every curve completes at 279.9M virtual tokens). The rule's prices are pump.fun's
1-second candles in the coin's own quote token ("QUOTE"), put on that scale by the curve's constant k = virtual
quote x virtual tokens: the graduation price is k / 279.9M^2. k comes from the coin's own curve trades: each trade
gives its post-trade virtual tokens as tokens / (marginal price / fill price - 1) (a sell: 1 - that ratio), so
k = marginal price x virtual tokens^2, the median over ~100 trades (they agree to 1 in 10^6). k is fixed for a
curve but set at launch, so it differs between coins of the same quote (TTWO's start between 14.7 and 20.1 virtual
quote). A first try put the SOL candles on the scale by matching them to the 30-s on-chain reads; a candle and a
read a second apart differ by up to 30% near graduation, so that was dropped. SOL curves off the standard k by over
2% are left out: the bot's scanner doesn't price them (memebot/data/pool_price.decode_curve).

Returns are in the quote token, as the curve and the pool trade. The bot pays and is paid in SOL, so a non-SOL
buy also carries the quote's own move against SOL over the hold: shown apart, from the SOL candles (the same
seconds in SOL / in QUOTE), and in the SOL-terms column.

THE RULE: the bot's, as research/entry_bias_study.py replays it on 1-second prices (THE CLOCK there). The trigger
is the first on-chain read at 60%+: skipped if first seen past 97%, older than 12 h, 15%+ below its high, or a
Mayhem coin. Then:
  - the first sight of 85% on the 5-s scan grid (averaged over its five phases);
  - a look 15 s later, buying at 85-97%, else a look again every 60 s for 120 min;
  - the fill 7 s after the look;
  - two exits: the common one (sale 300 s after graduation, or the 120-min time stop), and the hybrid (at g+30 sell a
    coin under 1.1x its graduation price, else at g+300).
Gross, then at the book's costs (SideCosts) in the quote, then in SOL: the quote's own move over the hold and a
SOL <-> quote round trip as measured on Jupiter at 0.05 SOL on Oct 21 (SWAP_PTS: USDC 0.003 points, PUMP 0.03, TTWO
0.1, ANTHRP 0.76, thin memecoin quotes 2), and with 2 points of swaps for every quote as a stress. Intervals are 90%,
resampling coins (a coin's five scan phases move together).

BLINDING: the live set's SOL coins are the forward tests' period (the night test and P read the bot's own journal
from Oct 17, research/night_test.py, research/pace_week_study.py; the edge test, research/EDGE_TEST.md, hasn't
started its clock), so the rule's results on them are not printed. An early run did print them for Oct 21
03:08-07:04 UTC (28 coins, 2.8 buys, -24% / -8% a buy, and their median 0.79x at g+300): an unplanned look at one
night of the night test's window, logged in research/EXPOSURE_LOG.md. The night test's rules were frozen before it;
P's day requirement came about 5 h after it (a structural fix that can only make P harder to pass). That night is
neither dropped nor relabelled untouched. The non-SOL coins and the counts stay shown.

RESULTS (Oct 21; Ideas #339; rerun after the seventh outside review, below):
  How many: on Oct 4-5, 68 of 1,049 graduations (6.5%) were quoted in something else: PUMP 34, USDC 14, other 20.
  The scanner could trigger on 45 of them (28 PUMP, 17 other; every USDC one was a Mayhem coin or a one-buy launch),
  next to 342 SOL coins of our kind: +13% coins. Live on Oct 21, 03:08-09:00 UTC: 12 of pump.fun's 136 graduations
  (8.8%; its graduated board also lists another launchpad's coins, 235 Meteora DBC ones that night, left out).
  The rule on them (set H, graduates only, in SOL with the quote's swaps), against two SOL controls: H's own SOL
  coins (the same selection and the same trade-built prices) and O (the SOL graduates of the same hours, on candles):
                    coins  buys        300 s sale                 hybrid
    not SOL (H)       36   12.2   -25.7% [-51.2, +6.0]   -10.8% [-30.8, +14.8]
      PUMP            25    9.4   -19.8%                  -1.0%
      other           11    2.8   -45.5%                 -43.5%
    SOL (H)           37   15.0   +47.3% [+9.9, +85.6]   +22.2% [-6.0, +49.9]
    SOL (O)          333  135.0   +18.1% [+7.2, +29.7]   +17.6% [+8.9, +27.5]
    not SOL minus SOL (H)        -73.0 [-119.7, -24.2]  -32.9 [-68.7, +8.0]   points a buy
    not SOL minus SOL (O)        -43.8 [-71.0, -11.6]   -28.3 [-50.3, -1.0]
  Neither control is a fair estimate of the quote's own effect (seventh review, finding 9): both sides are graduates
  only (which flatters a rule, by different amounts on each side); H skips the 15%-below-high filter and finds its
  trigger from 1-minute closes, O applies the filter and has its own trigger; neither is matched hour by hour or by
  operator; and the intervals resample coins alone (shared hours and operators would widen them). Never-graduates
  aren't a bound either way: one can still sell above its entry at the 2 h stop. Exploration, not a measurement.
  Why: they sell off after graduating. The price over the graduation price, median (share above 1x):
                    g+30          g+60          g+120         g+300
    SOL (O)       1.03 (57%)    1.01 (54%)    0.99 (49%)    0.93 (46%)
    PUMP (H)      0.93 (44%)    0.86 (32%)    0.73 (36%)    0.54 (20%)
    other (H)     1.00 (55%)    1.09 (55%)    0.82 (45%)    0.63 (27%)
  The buyback runs for them as for SOL coins (the agent in 27 of 28 PUMP pools and 16 of 17 others, a median 25
  buys and 13.4 SOL; in 38 of 40 SOL pools, 25 buys and 15.0 SOL), and their pools' first 5 minutes are as balanced
  (~50% sells by SOL value in each group). What sinks them isn't the buyback or the overall selling; the price still
  falls.
  Not the reason: the quote's own move over a hold (mean -0.00%, sd 0.16%) and the swaps (PUMP 0.03 points).
  The method: k from trades reads every standard SOL curve's 32.19e9 to 1 in 10^5; the QUOTE candles on that scale
  over the on-chain progress, median 1.000 (2,303 reads). Trade-built prices against O's candles on the same 37 SOL
  coins, decision by decision (method_check): of 185 (coin, phase), 71 bought by both, 105 by neither, 4 by the
  trades only and 5 by the candles only (all 9 from the graduation's timing: one says it graduated before a look in
  range or the fill, the other bought); on the 71, the fill a median 0 s apart (max 115 s: a look a minute or two
  later), the entry 0.1% apart (q90 4.0%), the hybrid's call the same on all 71, the 300-s return a median 0.9
  points apart (-1.3 on average). Approximate reconstruction, not the same decisions on every coin; the trade-built
  SOL coins read +47% / +22% a buy, so the method doesn't make the non-SOL loss.
  Live, Oct 21 03:08-10:58 UTC (7.8 h; too few to read alone, the same direction): 9 non-SOL coins at 60%+ (4 PUMP,
  5 other; 67% graduated), the rule bought 3.0: -32% a buy with the 300 s sale, -24% with the hybrid (in SOL; a thin
  quote moved 7-9% against SOL over a hold).
  THE SEVENTH REVIEW'S FIXES, and what they moved: k is computed only where the two prices differ (an exact ratio of
  1 divided by zero) and without the trade that completes the curve, and a coin is used only if its trades' k agree
  within the scanner's 2% (K_MAX_SPREAD): 8 coins read 3% to 114%, all non-SOL (4 of set H's "other" coins had been
  in the table: other went from 15 coins at -27% / -20% to 11 at -46% / -44%); trade prices bucketed into whole
  seconds explicitly; the hybrid's g+30 call reads the last second closed by then (it read the second starting at
  g+30), its sale the second it lands in; a quote's SOL price older than 2 minutes, or none before the buy, is
  missing (it was read as no move, or taken from later); a buy without an exit price is counted in the buys but not
  in the means (none here); the trade/candle check is the full table above, not matched returns alone; the
  same-pipeline SOL control.
  THE EIGHTH REVIEW: the saved k values came from curve_k's first version, so the completing-trade fix hadn't
  reached them. All 158 recomputed with today's code (--rek, Oct 22): each moved by at most 0.014% (median 1e-9),
  and the rerun prints exactly the same tables. The 2% rule is on the q90/q10 spread, not the largest discrepancy;
  decoded transactions would be the real check of what the API's fields mean.
  MY CALL: not enough reason to extend the scanner to non-SOL quotes (+13% coins, every comparison here at a loss
  each, one non-SOL quote's swaps and pricing to build). That is not a finding that non-SOL quotes lose: a frozen
  comparison going forward (the same eligibility and prices for both, never-graduates included, by hour) would settle
  it; re-check if a longer live watch shows non-SOL graduates holding up after graduation.

  python research/quote_watch.py --hours 2           # the live watch, in pieces
  python research/quote_coin_study.py --download     # after a watch (resumable)
  python research/quote_coin_study.py --history      # set H (resumable; ~2 min a coin, the trades API is slow)
  python research/quote_coin_study.py --agents       # the buyback agent in each H pool
  python research/quote_coin_study.py
"""

from __future__ import annotations

import argparse
import asyncio
import base64
import json
import random
import statistics as st
import sys
import time
from collections import defaultdict
from datetime import datetime
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import entry_bias_study as eb  # noqa: E402

from memebot.constants import PUMP_CURVE_K, PUMP_INITIAL_REAL_TOKENS, PUMP_INITIAL_VIRTUAL_TOKENS  # noqa: E402
from memebot.data.pool_price import MAYHEM_OFFSET  # noqa: E402
from memebot.data.pumpfun import PumpSwapApi  # noqa: E402
from memebot.strategy.boost import GRAD_PRICE_SOL  # noqa: E402

W = Path("data/quote_watch")
COINS = W / "coins"
HIST = W / "history"                    # set H: the Oct 4-5 graduations (research/market_map_study.py's list)
HIST_LIST, HIST_G = Path("data/sandwich/list.jsonl"), Path("data/market_map")
SOLS = {None, "11111111111111111111111111111111", "So11111111111111111111111111111111111111112"}
NAMES = {"pumpCmXqMfrsAkQ5r49WcJnRayYRqmXz6ae8H7H9Dfn": "PUMP", "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v": "USDC",
         "TTWofwAge91oFhZs7kpQdyrVRkmevgM88xijGvQFbKo": "TTWO", "Pren1FvFX6J3E4kXhJuCiAD5aDmGEb7qJRncwA8Lkhw": "ANTHRP"}
# a SOL <-> quote round trip on Jupiter at 0.05 SOL, Oct 21 (points); "other": the thin memecoin quotes measured
# 1 to 7, so 2 as a floor
SWAP_PTS = {"SOL": 0.0, "USDC": 0.003, "PUMP": 0.03, "TTWO": 0.1, "ANTHRP": 0.76, "other": 2.0}
VT_END = PUMP_INITIAL_VIRTUAL_TOKENS - PUMP_INITIAL_REAL_TOKENS     # 279.9M: every curve's virtual tokens at the end
K_TOL = 0.02                            # the scanner's tolerance on a SOL curve's k
# k is accepted only from enough trades that agree (seventh outside review, finding 7): their spread (q90/q10 - 1)
# within the scanner's own 2% on a SOL curve's k. Most coins' trades agree to 0.03% (median); 8 of the 158 coins
# read spreads of 3% to 114% (all non-SOL), trades that aren't one plain curve leg each, so their scale is unknown
K_MIN_N, K_MAX_SPREAD = 10, K_TOL
TRIGGER, MAX_FIRST = 0.60, 0.97
MAX_AGE_S, MAX_BELOW_PCT = 12 * 3600.0, 15.0
WAIT_S, STOP_S, AFTER_S = 120 * 60.0, 120 * 60.0, 420.0
RPC = "https://api.mainnet-beta.solana.com"


def quote_name(q: str | None) -> str:
    return "SOL" if q in SOLS else NAMES.get(q, "other")


def load_watch() -> dict[str, dict]:
    """{mint: {"q", "bc", "created", "board": [(t, row)], "chain": [(t, frac, complete)]}} from the watch's files."""
    coins: dict[str, dict] = defaultdict(lambda: {"board": [], "chain": []})
    for line in open(W / "board.jsonl"):
        r = json.loads(line)
        c = coins[r["mint"]]
        c.update(q=r["q"], bc=r["bc"], created=r["created"], sym=r["sym"], program=r["program"])
        c["board"].append((r["t"], r))
    for line in open(W / "chain.jsonl"):
        r = json.loads(line)
        if r["mint"] in coins:
            coins[r["mint"]]["chain"].append((r["t"], r["frac"], r["complete"]))
    return dict(coins)


def trigger_of(c: dict, watch_start: float) -> tuple[float, str] | None:
    """(the trigger time, why skipped or "") from the coin's first on-chain read at TRIGGER or more. A coin already
    there when the watch began has no known trigger time: left out, as "before the watch"."""
    reads = sorted(x for x in c["chain"] if not x[2])
    first = next(((t, f) for t, f, _ in reads if f >= TRIGGER), None)
    if first is None:
        return None
    t, f = first
    if reads[0][1] >= TRIGGER and reads[0][0] < watch_start + 300:
        return t, "at 60%+ before the watch"
    if f > MAX_FIRST:
        return t, "first seen past 97%"
    if c.get("created") and t - c["created"] / 1000 > MAX_AGE_S:
        return t, "older than 12 h"
    row = min(c["board"], key=lambda b: abs(b[0] - t))[1]
    if row.get("usd") and row.get("ath") and (1 - row["usd"] / row["ath"]) * 100 > MAX_BELOW_PCT:
        return t, "15%+ below its high"
    return t, ""


async def candles(api: PumpSwapApi, mint: str, a: float, z: float,
                  currency: str = "SOL") -> list[tuple[float, float]]:
    """pump.fun's 1-second closes from `a` to `z` in SOL or the coin's QUOTE token, newest pages first (only seconds
    that traded)."""
    seen: dict[float, float] = {}
    before = int(z)
    for _ in range(20):
        rows = await api.get(f"/v2/coins/{mint}/candles", params={
            "interval": "1s", "currency": currency, "limit": 1000, "createdTs": int(a * 1000), "beforeTs": before})
        xs = [(int(x["timestamp"]) / 1000, float(x["close"])) for x in rows or []]
        seen.update(xs)
        if len(xs) < 1000 or min(t for t, _ in xs) <= a:
            break
        before = int(min(t for t, _ in xs))
    return sorted((t, p) for t, p in seen.items() if a <= t <= z)


async def curve_k(api: PumpSwapApi, mint: str, before: float) -> tuple[float, int, float] | None:
    """(k, trades used, their spread q90/q10 - 1) of the coin's curve from its curve trades before `before` (see
    PROGRESS above), or None without any. The identity holds for one plain constant-product leg whose fill price
    excludes fees; the trade that completes the curve is left out (pump.fun can split it into a curve leg and a pool
    leg, and a combined record isn't one ordinary swap: its post-trade virtual tokens would read at or under the
    curve's end), as is any trade whose two prices are too close to tell apart. Whether every API field has exactly
    that meaning isn't proven here; the acceptance rule (K_MIN_N, K_MAX_SPREAD, in to_coin) turns away a coin whose
    trades disagree."""
    ks = []
    cursor = f"9999999999999999999999-{int(before * 1000)}"
    for _ in range(3):
        d = await api.get(f"/v2/coins/{mint}/trades", params={"limit": 100, "cursor": cursor})
        for t in (d or {}).get("trades") or []:
            if t.get("program") != "pump":
                continue
            try:
                b, q = float(t["baseAmount"]), float(t["quoteAmount"])
                r = float(t["priceSol"]) / float(t["fillPriceSol"])
            except (KeyError, TypeError, ValueError, ZeroDivisionError):
                continue
            if b <= 0 or abs(r - 1) <= 1e-5:                  # a tiny trade's ratio is all rounding (and r = 1: no vt)
                continue
            vt = b / (r - 1) if t.get("type") == "buy" else b / (1 - r)
            if vt > VT_END * (1 + 1e-4):                     # not the completing trade, nor a nonsense one
                ks.append(q / b * r * vt * vt)
        page = (d or {}).get("pagination") or {}
        if len(ks) >= 50 or not page.get("hasMore"):
            break
        cursor = page["nextCursor"]
    if not ks:
        return None
    ks.sort()
    return st.median(ks), len(ks), ks[len(ks) * 9 // 10] / ks[len(ks) // 10] - 1


async def download(now: float) -> None:
    """Each settled coin's candles (SOL and QUOTE), graduation time, Mayhem flag and k. Coins already downloaded
    before the QUOTE scale get the missing parts."""
    COINS.mkdir(parents=True, exist_ok=True)
    coins = load_watch()
    start = min(t for c in coins.values() for t, _ in c["board"])
    todo = []
    for m, c in coins.items():
        tr = trigger_of(c, start)
        if tr is None or tr[1]:
            continue
        f = COINS / f"{m}.json"
        if f.exists() and "k" in json.loads(f.read_text()):
            continue
        todo.append((m, c, tr[0]))
    api = PumpSwapApi(rate_per_s=2.0)
    api.max_retry_wait_s, api.max_retries = 60.0, 6
    async with httpx.AsyncClient(timeout=30) as rpc:
        try:
            for m, c, t0 in todo:
                f = COINS / f"{m}.json"
                d = json.loads(f.read_text()) if f.exists() else None
                if d is None:
                    g = await api.graduated_at(m)
                    if g is None and now - t0 < WAIT_S + STOP_S + 600:
                        continue                      # not settled yet: the next run takes it
                    if g is not None and now < g + AFTER_S + 60:
                        continue
                    z = (g + AFTER_S) if g is not None else t0 + WAIT_S + STOP_S + 60
                    d = {"mint": m, "trig": t0, "g": g, "z": z, "s1": await candles(api, m, t0 - 120, z)}
                    mayhem = None
                    try:
                        r = await rpc.post(RPC, json={"jsonrpc": "2.0", "id": 1, "method": "getAccountInfo",
                                                      "params": [c["bc"], {"encoding": "base64"}]})
                        raw = base64.b64decode(r.json()["result"]["value"]["data"][0])
                        mayhem = len(raw) > MAYHEM_OFFSET and raw[MAYHEM_OFFSET] == 1
                    except (httpx.HTTPError, KeyError, TypeError, ValueError):
                        pass
                    d["mayhem"] = mayhem
                d["s1q"] = await candles(api, m, d["trig"] - 120, d["z"], "QUOTE")
                k = await curve_k(api, m, min(d["g"] or d["z"], d["trig"] + 60))
                d["k"], d["k_n"], d["k_spread"] = k if k else (None, 0, None)
                f.write_text(json.dumps(d))
        finally:
            await api.close()


def hist_pick() -> list[dict]:
    """Set H's coins: every Oct 4-5 graduation the scanner could trigger on (not a one-buy launch, not Mayhem), with
    its graduation time from the market map."""
    out = []
    for line in open(HIST_LIST):
        r = json.loads(line)
        f = HIST_G / f"{r['mint']}.json"
        if r.get("boost_mode") == "NONE" or not f.exists():
            continue
        g = json.loads(f.read_text()).get("g")
        if g is None or g - r["created_ms"] / 1000 < 60:
            continue
        out.append({**r, "g": g, "q": quote_name(r.get("quote_mint"))})
    return out


async def trade_path(api: PumpSwapApi, mint: str, a: float, z: float,
                     max_pages: int = 200) -> tuple[list, list, bool]:
    """1-second prices from the coin's own trades, `a` to `z`: (QUOTE closes, SOL closes, reached `a`). Each trade's
    marginal price in the quote is quote amount / tokens x (marginal / fill, both in SOL); a second's close is its
    last trade (slot, index), bucketed explicitly into the whole second it happened in (a candle is stamped with
    the start of its second). For set H, whose 1-second candles pump.fun no longer keeps: on Oct 21's coins these
    closes match the candles' (median ratio 1.000, 80% of seconds within 2%, both before and after graduation).
    The slotIndexId order and whole-second timestamps are what pump.fun's API returned in the samples read, not a
    documented contract."""
    cursor, rows, reached = f"9999999999999999999999-{int(z * 1000)}", [], False
    for _ in range(max_pages):
        d = await api.get(f"/v2/coins/{mint}/trades", params={"limit": 100, "cursor": cursor})
        page = (d or {}).get("trades") or []
        for t in page:
            try:
                ts = datetime.fromisoformat(t["timestamp"].replace("Z", "+00:00")).timestamp()
                b, qa, ps = float(t["baseAmount"]), float(t["quoteAmount"]), float(t["priceSol"])
                rows.append((t["slotIndexId"], ts, qa / b * ps / float(t["fillPriceSol"]), ps))
            except (KeyError, TypeError, ValueError, ZeroDivisionError):
                continue
        nxt = (d or {}).get("pagination") or {}
        if not page or not nxt.get("hasMore") or (rows and rows[-1][1] < a):
            reached = d is not None
            break
        cursor = nxt["nextCursor"]
    last: dict[float, tuple[float, float]] = {}
    for _, ts, pq, ps in sorted(rows):       # slot order; each trade in the second it happened in, as candles are
        if a <= ts <= z and pq > 0:
            last[float(int(ts))] = (pq, ps)
    return sorted((t, v[0]) for t, v in last.items()), sorted((t, v[1]) for t, v in last.items()), reached


async def hist_download(n_sol: int = 40) -> None:
    """For each H coin (every non-SOL one, `n_sol` SOL ones drawn at random, to check the trade prices against the
    O set's candles on the same coins): k from its curve trades, its 1-minute
    QUOTE candles from launch to graduation (to find the trigger), then 1-second prices from its trades
    (trade_path) from the trigger to the sale window."""
    HIST.mkdir(parents=True, exist_ok=True)
    picks = hist_pick()
    sol = [c for c in picks if c["q"] == "SOL"]
    random.Random(1).shuffle(sol)
    api = PumpSwapApi(rate_per_s=1.5)
    api.max_retry_wait_s, api.max_retries = 90.0, 8
    n = 0
    try:
        for c in [c for c in picks if c["q"] != "SOL"] + sol[:n_sol]:
            f = HIST / f"{c['mint']}.json"
            if f.exists() and json.loads(f.read_text()).get("v") == 2:
                continue
            m, g, created = c["mint"], c["g"], c["created_ms"] / 1000
            d = {"v": 2, "mint": m, "q": c["q"], "sym": c.get("symbol"), "g": g, "created": created, "k": None}
            k = await curve_k(api, m, g)
            if k:
                d["k"], d["k_n"], d["k_spread"] = k
                p60 = TRIGGER * d["k"] / VT_END ** 2
                rows = await api.get(f"/v2/coins/{m}/candles", params={
                    "interval": "1m", "currency": "QUOTE", "limit": 1000,
                    "createdTs": int(max(created, g - 13 * 3600) * 1000), "beforeTs": int(g)})
                mins = sorted((int(x["timestamp"]) / 1000, float(x["close"])) for x in rows or [])
                first = next((t for t, p in mins if p >= p60 and t < g), None)
                if first is not None:
                    a, z = first - 120, min(g + AFTER_S, first + 60 + WAIT_S + STOP_S + 60)
                    s1q, s1, reached = await trade_path(api, m, a, z)
                    d.update(m1_first=first, z=z, s1q=s1q, s1=s1, reached=reached)
            f.write_text(json.dumps(d))
            n += 1
            if n % 25 == 0:
                print(f"{n} coins", flush=True)
    finally:
        await api.close()


async def agent_of(api: PumpSwapApi, mint: str, g: float) -> dict:
    """The BOOST buyback agent in the pool's first 5 minutes, found much as research/flow_study.pool_of finds it,
    loosened for a quote whose SOL value moves: a wallet with 5+ trades, all buys of 0.1-1.5 SOL (SOL value), 80% of
    them 8-16 s apart, from within 20 s of graduation (a PUMP pool's agent: 25 buys of 0.37-0.73 SOL, 11-12 s
    apart). {"buys", "sol"} (0 and 0.0 when there is none) and the pool's own buy and sell SOL."""
    cursor, by, rows = f"9999999999999999999999-{int((g + 300) * 1000)}", defaultdict(list), []
    for _ in range(60):
        d = await api.get(f"/v2/coins/{mint}/trades", params={"limit": 100, "cursor": cursor})
        page = (d or {}).get("trades") or []
        for t in page:
            try:
                ts = datetime.fromisoformat(t["timestamp"].replace("Z", "+00:00")).timestamp()
                rows.append((ts, t["userAddress"], t["type"] == "buy", float(t["amountSol"]), t.get("program")))
            except (KeyError, TypeError, ValueError):
                continue
        nxt = (d or {}).get("pagination") or {}
        if not page or not nxt.get("hasMore") or (rows and rows[-1][0] < g):
            break
        cursor = nxt["nextCursor"]
    pool = sorted(r for r in rows if r[0] >= g and r[4] != "pump")
    for r in pool:
        by[r[1]].append(r)
    out = {"buys": 0, "sol": 0.0, "pool_buy": sum(r[3] for r in pool if r[2]),
           "pool_sell": sum(r[3] for r in pool if not r[2])}
    for v in by.values():
        if len(v) < 5 or not all(r[2] and 0.1 <= r[3] <= 1.5 for r in v) or v[0][0] - g > 20:
            continue
        gaps = [b[0] - a[0] for a, b in zip(v, v[1:])]
        if sum(8 <= x <= 16 for x in gaps) >= 0.8 * len(gaps):
            out.update(buys=len(v), sol=sum(r[3] for r in v))
            break
    return out


async def rek() -> None:
    """k again for every saved coin with today's curve_k (eighth review: the saved values came from its first
    version, which kept the completing trade and divided before its check), marked k_v 2. Resumable."""
    api = PumpSwapApi(rate_per_s=0.7)
    api.max_retry_wait_s, api.max_retries = 90.0, 10
    try:
        for f in sorted(COINS.glob("*.json")) + sorted(HIST.glob("*.json")):
            d = json.loads(f.read_text())
            if d.get("k_v") == 2 or not d.get("k"):
                continue
            before = d["g"] if f.parent == HIST else min(d["g"] or d["z"], d["trig"] + 60)
            k = await curve_k(api, d["mint"], before)
            d["k_old"] = d["k"]
            d["k"], d["k_n"], d["k_spread"] = k if k else (None, 0, None)
            d["k_v"] = 2
            f.write_text(json.dumps(d))
    finally:
        await api.close()


async def hist_agents() -> None:
    """agent_of for every downloaded H coin that lacks it."""
    api = PumpSwapApi(rate_per_s=1.0)
    api.max_retry_wait_s, api.max_retries = 90.0, 8
    try:
        for f in sorted(HIST.glob("*.json")):
            d = json.loads(f.read_text())
            if "agent" in d:
                continue
            d["agent"] = await agent_of(api, d["mint"], d["g"])
            f.write_text(json.dumps(d))
    finally:
        await api.close()


def hist_coins() -> tuple[list[dict], dict[str, int]]:
    """Set H on the scale, with its triggers: the first second at 60% (in the minute the 1-minute closes first
    reach it), skipped past 97% or 12 h after launch."""
    coins, skipped = [], defaultdict(int)
    for f in sorted(HIST.glob("*.json")):
        d = json.loads(f.read_text())
        if not d.get("k"):
            skipped["no curve trades"] += 1
            continue
        if d.get("m1_first") is None:
            skipped["never at 60% in the minutes"] += 1
            continue
        if not d.get("reached"):
            skipped["trades not reaching the trigger"] += 1
            continue
        c, why = to_coin(d["q"], d.get("sym"), d | {"trig": 0.0})
        if c is None:
            skipped[why] += 1
            continue
        trig = next(((t, p) for t, p in c["s1"] if p >= TRIGGER * GRAD_PRICE_SOL and t < d["g"]), None)
        if trig is None:
            trig = (d["m1_first"] + 59, eb.known(c, d["m1_first"] + 60))
        if trig[1] is None or trig[1] > MAX_FIRST * GRAD_PRICE_SOL:
            skipped["first seen past 97%"] += 1
            continue
        if trig[0] - d["created"] > MAX_AGE_S:
            skipped["older than 12 h"] += 1
            continue
        c["trig"] = trig[0]
        coins.append(c)
    return coins, skipped


def to_coin(q: str, sym: str | None, d: dict) -> tuple[dict | None, str]:
    """(the coin, quoted in `q`, on the graduation-price scale entry_bias_study's rule reads, prices as frac x
    GRAD_PRICE_SOL; or None and why). Its quote's SOL price per second (SOL candle / QUOTE candle, same second)
    rides along."""
    s1q = d.get("s1q") or []
    if not d.get("k"):
        return None, "no curve trades"
    if (d.get("k_n") or 0) < K_MIN_N or (d.get("k_spread") or 0) > K_MAX_SPREAD:
        return None, "k not settled by its trades"
    if len(s1q) < 5:
        return None, "no prices"
    if q == "SOL" and abs(d["k"] / PUMP_CURVE_K - 1) > K_TOL:
        return None, "non-standard SOL curve"
    p_end = d["k"] / VT_END ** 2
    sol = dict((t, p) for t, p in d["s1"])
    qs = sorted((t, sol[t] / p) for t, p in s1q if t in sol and p > 0)
    return {"mint": d["mint"], "g": d["g"], "trig": d["trig"], "price": None, "t85": None,
            "s1": [(t, p / p_end * GRAD_PRICE_SOL) for t, p in s1q], "s1_end": d["z"], "p_end": p_end,
            "qs": qs, "q": q, "sym": sym}, ""


QS_STALE_S = 120.0     # a quote's SOL price older than this isn't its price now


def quote_move(c: dict, t0: float, t1: float) -> float | None:
    """The quote's SOL price at `t1` over that at `t0` (1 for SOL coins), from the nearest earlier seconds; None
    when either has no SOL price from the QS_STALE_S before it (seventh review, finding 8: a missing one read as no
    move, and one before the first point took a later one)."""
    qs = c["qs"]
    if c["q"] == "SOL":
        return 1.0
    ts = [t for t, _ in qs]
    out = []
    for t in (t0, t1):
        i = eb.bisect.bisect_right(ts, t) - 1
        if i < 0 or t - ts[i] > QS_STALE_S:
            return None
        out.append(qs[i][1])
    return out[1] / out[0]


def exit_times(c: dict, entry_t: float) -> tuple[float, float]:
    """(the common exit's time, the hybrid's), as one_exit and hybrid_exit choose them."""
    g = c["g"]
    if g is None or g > entry_t + STOP_S:
        return entry_t + STOP_S, entry_t + STOP_S
    p30 = eb.known(c, g + 30)
    return g + 300, (g + 30 if p30 is not None and p30 < 1.1 * GRAD_PRICE_SOL else g + 300)


def hybrid_exit(c: dict, entry_t: float, entry_frac: float) -> float | None:
    """The hybrid: at g+30 sell a coin under 1.1x its graduation price, else at g+300; the time stop otherwise. The
    call reads the last second closed by g+30 (THE CLOCK, research/entry_bias_study.py; seventh review, finding 8:
    it read the second starting at g+30); the sale trades in the second it lands in."""
    g = c["g"]
    if g is None or g > entry_t + STOP_S:
        return eb.one_exit(c, entry_t, entry_frac)
    p30 = eb.known(c, g + 30)
    if p30 is None or g + 300 > c["s1_end"]:
        return None
    p = eb.traded(c, g + 30) if p30 < 1.1 * GRAD_PRICE_SOL else eb.traded(c, g + 300)
    return p / (entry_frac * GRAD_PRICE_SOL) - 1 if p else None


def run(coins: list[dict]) -> list[dict]:
    """Each coin under the rule on its 5-s scan grid, averaged over the five phases: one row a (coin, phase) buy."""
    out = []
    for c in coins:
        for ph in range(5):
            r = eb.rule_1s(c, phase=float(ph))
            if not r["buy"] and r.get("why") != "no exit price":
                continue
            # a buy whose exit has no price stays a buy (seventh review, finding 8: it dropped out of the count)
            ret = r["ret"] if r["buy"] else None
            h = hybrid_exit(c, r["fill_t"], r["entry"])
            x1, x2 = exit_times(c, r["fill_t"])
            m1, m2 = quote_move(c, r["fill_t"], x1), quote_move(c, r["fill_t"], x2)
            out.append({"mint": c["mint"], "q": c["q"], "ph": ph, "ret": ret, "hyb": h, "fill_t": r["fill_t"],
                        "ret_sol": None if ret is None or m1 is None else (1 + ret) * m1 - 1,
                        "hyb_sol": None if h is None or m2 is None else (1 + h) * m2 - 1,
                        "move": None if m2 is None else m2 - 1, "grad": r["grad"], "entry": r["entry"],
                        "call": exit_times(c, r["fill_t"])[1]})
    return out


def coin_ci(rows: list[dict], vals: list[float], boot: int = 2000) -> str:
    """A 90% interval of the mean a buy, resampling coins (a coin's five scan phases move together)."""
    by: dict[str, list[float]] = defaultdict(list)
    for r, v in zip(rows, vals):
        by[r["mint"]].append(v)
    groups = list(by.values())
    if len(groups) < 3:
        return ""
    rng, means = random.Random(1), []
    for _ in range(boot):
        pick = [rng.choice(groups) for _ in groups]
        means.append(sum(map(sum, pick)) / sum(map(len, pick)))
    means.sort()
    return f"[{means[int(.05 * boot)]:+.1f}, {means[int(.95 * boot) - 1]:+.1f}]"


def diff_ci(a: list[dict], b: list[dict], key: str, book, boot: int = 2000) -> str:
    """The mean a buy in SOL (with the quote's swaps) of `a` minus `b`, with a 90% interval resampling coins in
    each."""
    def groups(rows):
        by: dict[str, list[float]] = defaultdict(list)
        for r in rows:
            if r[key + "_sol"] is not None:
                by[r["mint"]].append(book.renet(eb.ZERO, r[key + "_sol"] * 100, r["grad"]) - SWAP_PTS[r["q"]])
        return list(by.values())
    ga, gb = groups(a), groups(b)
    if len(ga) < 3 or len(gb) < 3:
        return "too few"
    mean = lambda gs: sum(map(sum, gs)) / sum(map(len, gs))  # noqa: E731
    rng, ds = random.Random(1), []
    for _ in range(boot):
        ds.append(mean([rng.choice(ga) for _ in ga]) - mean([rng.choice(gb) for _ in gb]))
    ds.sort()
    return f"{mean(ga) - mean(gb):+.1f} points [{ds[int(.05 * boot)]:+.1f}, {ds[int(.95 * boot) - 1]:+.1f}]"


def table(label: str, coins: list[dict], rows: list[dict], book) -> None:
    if not coins:
        return
    n = len(coins)
    grads = sum(c["g"] is not None for c in coins)
    buys = len(rows) / 5
    print(f"   {label:<10} {n:>4} coins at 60%+ ({grads / n:.0%} graduated); the bot buys {buys:5.1f} "
          f"({buys / n:.0%})", end="")
    if not rows:
        print()
        return
    ng = sum(not r["grad"] for r in rows) / len(rows)
    for key, name in (("ret", "300 s sale"), ("hyb", "hybrid")):
        xs = [r for r in rows if r[key] is not None]
        if not xs:
            continue
        gross = st.mean(r[key] for r in xs) * 100
        net = st.mean(book.renet(eb.ZERO, r[key] * 100, r["grad"]) for r in xs)
        xq = [r for r in xs if r[key + "_sol"] is not None]
        sol = [book.renet(eb.ZERO, r[key + "_sol"] * 100, r["grad"]) - SWAP_PTS[r["q"]] for r in xq]
        stress = st.mean(x - 2.0 + SWAP_PTS[r["q"]] for x, r in zip(sol, xq)) if sol else float("nan")
        pts = sum(sol) / 5 / n
        jack = sum(r[key] >= 2.0 for r in xs) / 5
        # kept in the count, not in the means: a buy without an exit price, one without the quote's SOL price
        gaps = (f"; {(len(rows) - len(xs)) / 5:.1f} buys without an exit price" if len(xs) < len(rows) else "") + (
            f"; {(len(xs) - len(xq)) / 5:.1f} without the quote's SOL price" if len(xq) < len(xs) else "")
        print(f"\n      {name:<10} never graduated {ng:.0%}; gross {gross:+.1f}% a buy; net {net:+.1f}% (book "
              f"costs, in the quote); in SOL with the quote's swaps "
              + (f"{st.mean(sol):+.1f}% {coin_ci(xq, sol)}" if sol else "n/a")
              + f" (2 points of swaps: {stress:+.1f}%); {pts:+.1f} points a coin at 60%+; 3x+ {jack:.1f}{gaps}",
              end="")
    moves = [r["move"] * 100 for r in rows if r["q"] != "SOL" and r["move"] is not None]
    if moves:
        print(f"\n      the quote against SOL over the hold: mean {st.mean(moves):+.2f}%, "
              f"sd {st.pstdev(moves):.2f}%", end="")
    print()


def after_graduation(label: str, coins: list[dict]) -> None:
    """Why: each graduate's price over the graduation price 30, 60, 120 and 300 s after graduating (the BOOST
    window), the median and the share above it."""
    gs = [c for c in coins if c["g"] is not None]
    if not gs:
        return
    cells = []
    for dt in (30, 60, 120, 300):
        xs = sorted(p / GRAD_PRICE_SOL for c in gs for p in [eb.traded(c, c["g"] + dt)] if p)
        if xs:
            cells.append(f"g+{dt} median {st.median(xs):.2f}x, {sum(x > 1 for x in xs) / len(xs):.0%} above")
    print(f"   {label:<10} {len(gs):>4} graduates: " + "; ".join(cells))


def by_quote(coins: list[dict], rows: list[dict], book, sol: bool = True) -> None:
    """The table by quote. `sol` False: the SOL coins' results stay hidden (the live set; see BLINDING)."""
    if not sol:
        n = sum(c["q"] == "SOL" for c in coins)
        print(f"   SOL         {n:>4} coins at 60%+: results hidden (BLINDING)")
    for label, pick in ((("SOL", lambda q: q == "SOL"),) if sol else ()) + (("not SOL", lambda q: q != "SOL"),
                        ("  PUMP", lambda q: q == "PUMP"), ("  USDC", lambda q: q == "USDC"),
                        ("  TTWO", lambda q: q == "TTWO"), ("  ANTHRP", lambda q: q == "ANTHRP"),
                        ("  other", lambda q: q == "other")):
        table(label, [c for c in coins if pick(c["q"])], [r for r in rows if pick(r["q"])], book)


def method_check(hc: list[dict], oc: list[dict]) -> None:
    """The trade-built prices (H) against the candles (O) on the SOL coins in both sets, decision by decision
    (seventh review, finding 8: buy counts and matched returns alone don't show the same decisions): each (coin,
    phase) as bought, bought without an exit price, or not, in a full table with why they disagree; on the ones both
    buy, the fill time, the entry price, the hybrid's call (sold at g+30 or held) and the 300-s return."""
    hm, om = {c["mint"]: c for c in hc if c["q"] == "SOL"}, {c["mint"]: c for c in oc}
    both = sorted(set(hm) & set(om))
    if not both:
        return
    kind = lambda r: "buy" if r["buy"] else "unpriced" if r.get("why") == "no exit price" else "no"  # noqa: E731
    cells, why = defaultdict(int), defaultdict(int)
    dt, dp, dr, same_call = [], [], [], [0, 0]
    for m in both:
        for ph in range(5):
            a, b = eb.rule_1s(hm[m], phase=float(ph)), eb.rule_1s(om[m], phase=float(ph))
            cells[(kind(a), kind(b))] += 1
            if kind(a) != kind(b):
                why[(a.get("why") or "bought", b.get("why") or "bought")] += 1
            if "fill_t" in a and "fill_t" in b:
                dt.append(abs(a["fill_t"] - b["fill_t"]))
                dp.append(abs(a["entry"] / b["entry"] - 1) * 100)
                ca, cb = exit_times(hm[m], a["fill_t"])[1], exit_times(om[m], b["fill_t"])[1]
                if hm[m]["g"] is not None and om[m]["g"] is not None:
                    same_call[0] += (ca - hm[m]["g"] < 100) == (cb - om[m]["g"] < 100)
                    same_call[1] += 1
                if a["ret"] is not None and b["ret"] is not None:
                    dr.append((a["ret"] - b["ret"]) * 100)
    ks = ("buy", "unpriced", "no")
    print(f"   method check, the {len(both)} SOL coins in both sets, each (coin, phase), trades (rows) by candles:")
    print("      " + " " * 10 + "".join(f"{k:>10}" for k in ks))
    for x in ks:
        print(f"      {x:<10}" + "".join(f"{cells[(x, y)]:>10}" for y in ks))
    if why:
        print("      where they disagree (trades' reason / candles'): "
              + "; ".join(f"{a} / {b} {n}" for (a, b), n in sorted(why.items(), key=lambda kv: -kv[1])))
    if dt:
        dt.sort()
        dp.sort()
        print(f"      on the {len(dt)} both buy: the fill a median {st.median(dt):.0f} s apart (max {dt[-1]:.0f}), "
              f"the entry price a median {st.median(dp):.1f}% apart (q90 {dp[int(.9 * len(dp))]:.1f}%); the hybrid's "
              f"call the same on {same_call[0]} of {same_call[1]}"
              + (f"; the 300-s return a median {st.median(map(abs, dr)):.1f} points apart, {st.mean(dr):+.1f} on "
                 f"average" if dr else ""))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--download", action="store_true")
    ap.add_argument("--history", action="store_true", help="download set H (the Oct 4-5 graduations)")
    ap.add_argument("--agents", action="store_true", help="find the buyback agent in each H coin's pool")
    ap.add_argument("--rek", action="store_true", help="every saved coin's k again with today's curve_k")
    a = ap.parse_args()
    if a.rek:
        asyncio.run(rek())
        return
    if a.download:
        asyncio.run(download(time.time()))
        return
    if a.history:
        asyncio.run(hist_download())
        return
    if a.agents:
        asyncio.run(hist_agents())
        return
    from memebot.cli import boost_book
    from memebot.config import Config

    book = boost_book(Config(), None, api=None).costs
    watch = load_watch()
    t_all = [t for c in watch.values() for t, _ in c["board"]]
    hours = (max(t_all) - min(t_all)) / 3600
    print(f"the watch: {hours:.1f} h ({time.strftime('%m-%d %H:%M', time.gmtime(min(t_all)))} to "
          f"{time.strftime('%m-%d %H:%M', time.gmtime(max(t_all)))} UTC), {len(watch)} curve coins on the board")
    trig = defaultdict(lambda: defaultdict(int))
    for c in watch.values():
        tr = trigger_of(c, min(t_all))
        if tr is not None:
            trig[quote_name(c.get("q"))][tr[1] or "triggers"] += 1
    for q, d in sorted(trig.items(), key=lambda kv: -sum(kv[1].values())):
        print(f"   {q:<6} " + ", ".join(f"{k} {v}" for k, v in d.items()))
    grads = defaultdict(set)
    for line in open(W / "graduated.jsonl"):
        r = json.loads(line)
        grads[quote_name(r["q"])].add(r["mint"])
    print("   graduations listed (the graduated board, every 10 min): "
          + ", ".join(f"{q} {len(m)}" for q, m in sorted(grads.items(), key=lambda kv: -len(kv[1]))))
    coins, skipped = [], defaultdict(int)
    for f in sorted(COINS.glob("*.json")):
        d = json.loads(f.read_text())
        if d.get("mayhem"):
            skipped["Mayhem"] += 1
            continue
        w = watch[d["mint"]]
        c, why = to_coin(quote_name(w.get("q")), w.get("sym"), d)
        if c is None:
            skipped[why] += 1
            continue
        coins.append(c)
    print(f"\n== the rule on the coins whose window is settled ({len(coins)}; left out: "
          + (", ".join(f"{k} {v}" for k, v in skipped.items()) or "none") + ")")
    by_quote(coins, run(coins), book, sol=False)
    for q in ("PUMP", "USDC", "TTWO", "ANTHRP", "other"):
        after_graduation(q, [c for c in coins if c["q"] == q])
    # the scale's check against the 30-s on-chain reads (exact, but a read and a candle can be a second or two
    # apart, which near graduation is a few percent either way): the median should be 1
    chk = sorted(p / (f * GRAD_PRICE_SOL) for c in coins for t, f, done in watch[c["mint"]]["chain"]
                 if not done and f >= 0.3 and c["s1"][0][0] <= t <= c["s1_end"] for p in [eb.traded(c, t)] if p)
    if chk:
        print(f"\n   check: the candle scale over the on-chain progress at each 30-s read, median {st.median(chk):.3f} "
              f"(q25 {chk[len(chk) // 4]:.3f}, q75 {chk[len(chk) * 3 // 4]:.3f}, {len(chk)} reads)")
    stale = sum(1 for f in list(COINS.glob("*.json")) + list(HIST.glob("*.json"))
                if json.loads(f.read_text()).get("k") and json.loads(f.read_text()).get("k_v") != 2)
    if stale:   # ninth review: say when a saved k predates today's curve_k (python ... --rek recomputes it)
        print(f"   {stale} saved coins' k predate today's curve_k: run --rek first")
    spread = sorted(json.loads(f.read_text()).get("k_spread") or 0 for f in COINS.glob("*.json"))
    if spread:
        print(f"   k from the trades: the spread q90/q10 - 1 within a coin, median {st.median(spread):.1e}, "
              f"max {spread[-1]:.1e}")
    if HIST.exists():
        hc, hs = hist_coins()
        print(f"\n== set H: the Oct 4-5 graduations, graduates only ({len(hc)} coins; left out: "
              + (", ".join(f"{k} {v}" for k, v in hs.items()) or "none") + ")")
        hrows = run(hc)
        by_quote(hc, hrows, book)
        lo, hi = min(x["g"] for x in hist_pick()), max(x["g"] for x in hist_pick())
        oc = [{**c, "q": "SOL", "qs": []} for c in eb.o_coins() if lo <= c["g"] <= hi]
        print(f"\n== the control: set O's SOL graduates of the same hours (research/longwin_study.py, 1-second candles "
              f"saved Oct 6; {len(oc)} coins)")
        orows = run(oc)
        table("SOL (O)", oc, orows, book)
        nons = [r for r in hrows if r["q"] != "SOL"]
        sols = [r for r in hrows if r["q"] == "SOL"]
        # like for like first (seventh review, finding 9): H's own SOL coins went through the same selection and the
        # same trade-built prices; O differs in both (it applies the 15%-below-high filter, its own trigger, its
        # candles) and is matched only on the hours overall, not coin by coin. Graduates only in both, and coins
        # resampled alone (shared hours and operators would widen these): exploration, not the quote's effect.
        print(f"   not SOL (H) minus SOL (H), same pipeline, a buy in SOL: the 300 s sale "
              f"{diff_ci(nons, sols, 'ret', book)}; the hybrid {diff_ci(nons, sols, 'hyb', book)}")
        print(f"   not SOL (H) minus SOL (O), a buy in SOL: the 300 s sale {diff_ci(nons, orows, 'ret', book)}; the "
              f"hybrid {diff_ci(nons, orows, 'hyb', book)}")
        print("\n== why: after graduation (the price over the graduation price)")
        after_graduation("SOL (O)", oc)
        for q in ("PUMP", "other"):
            after_graduation(q + " (H)", [c for c in hc if c["q"] == q])
        ag = defaultdict(list)
        for f in HIST.glob("*.json"):
            d = json.loads(f.read_text())
            if "agent" in d:
                ag[d["q"]].append(d["agent"])
        for q, v in sorted(ag.items()):
            have = [a for a in v if a["buys"]]
            sells = [a["pool_sell"] / (a["pool_buy"] + a["pool_sell"]) for a in v if a["pool_buy"] + a["pool_sell"]]
            print(f"   the buyback agent, {q}: found in {len(have)} of {len(v)} pools"
                  + (f", a median {st.median(a['buys'] for a in have):.0f} buys, {st.median(a['sol'] for a in have):.1f}"
                     f" SOL" if have else "")
                  + (f"; the pool's first 5 min were {st.median(sells):.0%} sells (SOL value, median)" if sells else ""))
        method_check(hc, oc)


if __name__ == "__main__":
    main()
