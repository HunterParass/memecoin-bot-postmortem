"""Who else does our trade, and who actually profits? Wallet roles on our rule's BOOST coins (Oct 6)

Our rule buys a BOOST coin on the curve at 85%+ of its graduation price and sells 300 s after graduation. Other
wallets see the same buyback. Coins: our rule's graduates of Oct 5-6 as the bot picks them (research/
longwin_study.py's run() on the nominal graduation price, GRAD_PRICE_SOL: first 1-s close at 85%+, a look 15 s
later that buys only at 85-97%, else again every 60 s until graduation, fill 7 s after the look, sale at g+300;
not holdout_check.rule_coins, whose level is the last curve close and which never checks the look). For each,
every trade from 120 s before graduation to 450 s after (pump.fun's trade history: wallet, slot, SOL, tokens), and
from it:

  1. copycats: wallets whose buys all fall in the last 90 s of the curve at 80-95% of the graduation price and
     that sell at least half their tokens 200-400 s after graduation. How many a coin, their SOL against
     everyone else's, which wallets recur, and what they made from the SOL they actually paid and got back
     (pump.fun's amountSol, checked below to be the curve's own SOL: trading and priority fees not included);
     every pure late-curve buyer by when it sold and by buy level (no selection on the exit); their timing
     against ours; walk-forward: wallets picked on the first half of the coins (by time), measured on every
     late-curve trade they make in the second half, plus wallets picked on the day before (data/sandwich, Oct 5);
     the same walk-forward for the wallets that trade after graduation
  2. crowding: sales a second around 300 s against the seconds before and after (each coin cut 3 s before its
     cliff or biggest dump), who sells then, the price over those 10 s; the same on Oct 5's 280-320 s windows
     (data/sandwich); and whether more copycat SOL goes with a worse 300 s result (split half)
  3. the farm: SOL a coin for the curve's earlier holders as a group (everyone holding at -120 s; their cost is the
     curve's SOL then, exact from pump.fun's constant-product curve), late curve buyers, post-graduation buyers and
     the agent. Tokens still held at 450 s are valued at what selling them all into the pool would fetch (its
     17.6 virtual BOOST SOL can't be taken out). Some bots sell tokens from other wallets than the ones that
     bought them; where that is visible (more sold than all holders had) the excess goes back to the buyers, and
     a no-timing-skill version of the earlier holders is immune to it. Who sells in the biggest dump
  4. the agent's schedule: other wallets' trades by seconds since its last buy, in its own slot, and same-slot
     sandwiches of its buys

Graduates only (the coins that never graduate aren't in the tapes) and before costs, like the other replays.

  python research/wallet_roles_study.py --cliff data/cliff_oct6 --out data/wallets --n 80 --rate 0.4   # download (resumes)
  python research/wallet_roles_study.py --cliff data/cliff_oct6 --out data/wallets --analyse
"""

from __future__ import annotations

import argparse
import asyncio
import bisect
import json
import math
import random
import statistics as st
import sys
import time
from collections import Counter, defaultdict
from dataclasses import asdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from memebot.data.pumpfun import PumpSwapApi  # noqa: E402
from memebot.execution.sandwich import Trade, find_sandwiches  # noqa: E402
from memebot.strategy.boost import GRAD_PRICE_SOL  # noqa: E402
from memebot.utils.http import ApiError  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
import longwin_study as lw  # noqa: E402

LOOK_S, FILL_S = 15.0, 7.0
# the tape: every trade from 120 s before graduation to 450 s after, fetched in three pieces (the API pages
# backwards from the end, so a cut-off piece loses its start, not the whole pre-graduation window)
SEGMENTS = ((-120.0, 1.0, 15), (0.0, 201.0, 45), (200.0, 450.0, 45))      # (from, to, page cap)
# pump.fun's bonding curve: virtual SOL x virtual tokens is constant, starting at 30 SOL and 1.073B tokens
V_SOL0, V_TOK0 = 30.0, 1_073_000_191.0
K = V_SOL0 * V_TOK0
LATE = (-90.0, 0.0)             # the last 90 s of the curve (seconds from graduation)
LEVEL = (0.80, 0.95)            # copycat buy level, x the graduation price
EXIT = (200.0, 400.0)           # copycat sale window
MARK_S = 450.0                  # tokens still held are valued at the price here
BOOST_VIRTUAL = 17.585          # virtual SOL in every BOOST pool (memebot/data/pool_price.py)


# ---------------------------------------------------------------------------------------------- the coins

def rule_coins(folder: Path, longwin: Path) -> list[dict]:
    """Our rule's graduated coins as the bot picks them (research/longwin_study.py's run() on its 30-minute 1-second
    candles, on the nominal graduation price, no trigger filters): the first 1-s close at 85%+ of GRAD_PRICE_SOL,
    a look 15 s later that buys only at 85-97% (else again every 60 s until graduation), the fill 7 s after the
    look, the sale at g+300. Prices after graduation (to +900 s) come from `folder`'s candles."""
    order, old = lw.selection([str(folder)])
    out = []
    for c in lw.load(longwin, old):
        if c.g - c.created < lw.CLIMB_S:
            continue
        r = lw.run(c, den="nominal", filters=False)
        if not r["trade"]:
            continue
        d = json.loads((folder / f"{c.mint}.json").read_text())
        cs = sorted({x[0]: x for x in d.get("candles") or []}.values())
        g, gp = c.g, GRAD_PRICE_SOL
        cliff = None                                   # research/boost_cliff_study.py's cliff, on the nominal price
        for t, low, cl in cs:
            if t < g:
                continue
            if cl / gp < 0.3:
                cliff = t - g
                break
            if low / gp < 0.6 and cl / gp < 0.6:
                break
        out.append({"mint": c.mint, "symbol": d.get("symbol") or "", "g": g, "gp": gp, "t85": r["first_t"],
                    "fill_t": r["fill_t"], "entry": r["entry_nom"] * gp, "sale": r["ret"], "cliff": cliff,
                    "bot_filters": lw.run(c, den="nominal")["trade"], "candles": [[x[0], x[2]] for x in cs]})
    return sorted(out, key=lambda r: r["g"])


def price_at(c: dict, t: float) -> float:
    ts = c.setdefault("_ts", [x[0] for x in c["candles"]])
    i = bisect.bisect_right(ts, t) - 1
    return c["candles"][max(i, 0)][1]


# ---------------------------------------------------------------------------------------------- download

async def fetch(api: PumpSwapApi, mint: str, since: float, before: float, pages: int):
    """research/sandwich_study.py's 429-safe wrapper: a 429 that outlasts the client's own retries waits 61 s."""
    for attempt in range(8):
        try:
            return await api.trades_detail(mint, since, before, pages)
        except ApiError as exc:
            if exc.status != 429 or attempt == 7:
                raise
            await asyncio.sleep(61)
    return [], False


async def download(coins: list[dict], out: Path, rate: float) -> None:
    api = PumpSwapApi(rate_per_s=rate)
    api.max_retry_wait_s, api.max_retries = 90.0, 8     # honour Retry-After up to 90 s
    n = 0
    try:
        for c in coins:
            f = out / f"{c['mint']}.json"
            if f.exists():
                continue
            g, seen, parts = c["g"], {}, []
            t0 = time.time()
            try:
                for a, b, pages in SEGMENTS:
                    trades, complete = await fetch(api, c["mint"], g + a, g + b, pages)
                    for t in trades:
                        seen[(t.slot, t.idx, t.tx)] = asdict(t)
                    parts.append({"from": a, "to": b, "complete": complete, "n": len(trades),
                                  "first": min((t.ts - g for t in trades), default=None)})
            except Exception as exc:
                print(f"{c['mint'][:8]}: {exc}", flush=True)
                continue
            trades = sorted(seen.values(), key=lambda t: (t["slot"], t["idx"]))
            f.write_text(json.dumps({"mint": c["mint"], "symbol": c["symbol"], "g": g,
                                     "complete": all(p["complete"] for p in parts), "parts": parts,
                                     "trades": trades}))
            n += 1
            print(f"{n}: {c['symbol'][:12]:>12} {len(trades):5d} trades, "
                  f"{'complete' if all(p['complete'] for p in parts) else 'CUT: ' + str(parts)} "
                  f"({time.time() - t0:.0f} s)", flush=True)
    finally:
        await api.close()


def pick(coins: list[dict], n: int) -> list[dict]:
    """`n` coins spread evenly over the day, in an order whose every prefix is spread over the day too (so a
    download stopped early still has both halves for a time split)."""
    if len(coins) > n:
        coins = [coins[round(i * (len(coins) - 1) / (n - 1))] for i in range(n)]
    order, step = [], 1
    while step < len(coins):
        step *= 2
    while step >= 1:
        order += [i for i in range(0, len(coins), step) if i not in order]
        step //= 2
    return [coins[i] for i in order]


# ---------------------------------------------------------------------------------------------- helpers

def curve_v(t: dict) -> float:
    """The curve's virtual SOL just before this curve trade, from its SOL and tokens alone (constant product)."""
    x, y = t["sol"], t["tokens"]
    if t["is_buy"]:      # x in, y out: y = K/v - K/(v + x)
        return (-x + math.sqrt(x * x + 4 * K * x / y)) / 2
    return (x * y + math.sqrt((x * y) ** 2 + 4 * y * x * K)) / (2 * y)     # y in, x out


def spearman(xs: list[float], ys: list[float]) -> float | None:
    if len(xs) < 5:
        return None

    def ranks(v):
        order = sorted(range(len(v)), key=lambda i: v[i])
        r = [0.0] * len(v)
        i = 0
        while i < len(v):
            j = i
            while j + 1 < len(v) and v[order[j + 1]] == v[order[i]]:
                j += 1
            for k in range(i, j + 1):
                r[order[k]] = (i + j) / 2
            i = j + 1
        return r
    rx, ry = ranks(xs), ranks(ys)
    mx, my = st.mean(rx), st.mean(ry)
    sx = math.sqrt(sum((a - mx) ** 2 for a in rx))
    sy = math.sqrt(sum((b - my) ** 2 for b in ry))
    return sum((a - mx) * (b - my) for a, b in zip(rx, ry)) / (sx * sy) if sx and sy else None


def pct(x: float) -> str:
    return f"{x:+.1%}"


def ratio(out_sol: float, in_sol: float) -> float:
    return out_sol / in_sol - 1 if in_sol > 0 else float("nan")


def boot_ci(rows: list[tuple[float, float]], n: int = 2000, seed: int = 1) -> tuple[float, float]:
    """95% interval of sum(out)/sum(in) - 1 over (in, out) rows, resampled by row."""
    rnd = random.Random(seed)
    vals = []
    for _ in range(n):
        s = [rows[rnd.randrange(len(rows))] for _ in rows]
        i = sum(a for a, _ in s)
        vals.append(sum(b for _, b in s) / i - 1 if i else 0.0)
    vals.sort()
    return vals[int(0.025 * n)], vals[int(0.975 * n)]


# ---------------------------------------------------------------------------------------------- per coin

def wallets_of(c: dict) -> dict[str, dict]:
    """Per wallet: its trades in the tape, SOL and tokens in and out, and its role on this coin."""
    g, gp = c["g"], c["gp"]
    ws: dict[str, dict] = {}
    for t in c["trades"]:
        w = ws.setdefault(t["wallet"], {"buys": [], "sells": [], "b_sol": 0.0, "b_tok": 0.0, "s_sol": 0.0,
                                        "s_tok": 0.0})
        if t["is_buy"]:
            w["buys"].append(t)
            w["b_sol"] += t["sol"]
            w["b_tok"] += t["tokens"]
        else:
            w["sells"].append(t)
            w["s_sol"] += t["sol"]
            w["s_tok"] += t["tokens"]
    # the agent: 8+ buys after graduation, never sells, the most SOL
    cands = [(w["b_sol"], k) for k, w in ws.items()
             if len([b for b in w["buys"] if b["ts"] >= g]) >= 8 and not w["sells"]]
    agent = max(cands)[1] if cands else None
    p_mark = price_at(c, g + MARK_S)
    for k, w in ws.items():
        w["mark"] = max(0.0, w["b_tok"] - w["s_tok"]) * p_mark
        if k == agent:
            w["role"] = "agent"
            continue
        if w["s_tok"] > 1.02 * w["b_tok"] + 1:
            w["role"] = "earlier holder"          # sold tokens it didn't buy in the tape
            continue
        if not w["buys"]:
            w["role"] = "other"
            continue
        first = min(b["ts"] for b in w["buys"]) - g
        if first >= 0:
            w["role"] = "post-graduation buyer"
            continue
        w["role"] = "late curve buyer" if first >= LATE[0] else "curve buyer (-120..-90 s)"
        if w["role"] == "late curve buyer" and all(LATE[0] <= b["ts"] - g < LATE[1] for b in w["buys"]):
            w["level"] = w["b_sol"] / w["b_tok"] / gp
            w["buy_t"] = sum(b["ts"] * b["tokens"] for b in w["buys"]) / w["b_tok"] - g
            sold_in_exit = sum(s["tokens"] for s in w["sells"] if EXIT[0] <= s["ts"] - g <= EXIT[1])
            w["sell_t"] = (sum(s["ts"] * s["tokens"] for s in w["sells"]) / w["s_tok"] - g) if w["s_tok"] else None
            w["sold_share"] = w["s_tok"] / w["b_tok"]
            w["copycat"] = LEVEL[0] <= w["level"] <= LEVEL[1] and sold_in_exit >= 0.5 * w["b_tok"]
            w["result"] = ratio(w["s_sol"] + w["mark"], w["b_sol"])
            # the same tokens sold at the 300 s candle price instead (no price impact; a reference only)
            w["at300"] = ratio(w["b_tok"] * price_at(c, g + 300), w["b_sol"])
    return ws


def exit_bucket(w: dict) -> str:
    """When a late curve buyer sold most of its tokens."""
    if w["sold_share"] < 0.5:
        return "held most past 450 s"
    times = sorted((s["ts"] - w["_g"], s["tokens"]) for s in w["sells"])
    acc, half = 0.0, 0.5 * w["s_tok"]
    for t, tok in times:
        acc += tok
        if acc >= half:
            break
    if t < 0:
        return "on the curve (before graduation)"
    if t < 200:
        return "0-200 s"
    if t <= 400:
        return "200-400 s"
    return "400-450 s"


def load(out: Path, coins: list[dict]) -> tuple[list[dict], list[dict]]:
    by = {c["mint"]: c for c in coins}
    ok, cut = [], []
    for f in sorted(out.glob("*.json")):
        d = json.loads(f.read_text())
        c = by.get(d["mint"])
        if not c:
            continue
        c = {**c, "trades": d["trades"], "complete": d["complete"], "parts": d["parts"]}
        (ok if d["complete"] else cut).append(c)
    return sorted(ok, key=lambda c: c["g"]), sorted(cut, key=lambda c: c["g"])


# ---------------------------------------------------------------------------------------------- analysis

def section_tape(coins: list[dict], cut: list[dict]) -> None:
    print(f"\n== THE TAPES: {len(coins) + len(cut)} of our rule's coins downloaded, {len(coins)} complete "
          f"(every trade -120..+450 s), {len(cut)} cut off (left out below)")
    for c in cut:
        lost = [p for p in c["parts"] if not p["complete"]]
        print(f"   cut: {c['symbol'][:12]} " + ", ".join(f"piece {p['from']:+.0f}..{p['to']:+.0f} s starts at "
                                                         f"{p['first']:+.0f} s" for p in lost))
    n = [len(c["trades"]) for c in coins]
    print(f"   trades a coin: median {st.median(n):.0f}, max {max(n)}; our rule's 300 s sale on these coins: "
          f"avg {pct(st.mean(c['sale'] for c in coins) - 1)}, median {pct(st.median(c['sale'] for c in coins) - 1)} "
          f"(1 s candles, before costs)")
    # check: amountSol is the curve's own SOL (no fee inside): each curve trade's implied state chains exactly
    errs, fin = [], []
    for c in coins:
        curve = [t for t in c["trades"] if t["ts"] < c["g"] and t["tokens"] > 0 and t["sol"] > 0]
        prev = None
        for t in curve:
            v = curve_v(t)
            if prev:
                errs.append(abs(v / prev - 1))
            prev = v + t["sol"] if t["is_buy"] else v - t["sol"]
        if prev:
            fin.append(prev - V_SOL0)
    errs.sort()
    print(f"   check: pump.fun's amountSol chains the curve's reserves trade to trade (median error "
          f"{st.median(errs):.1e}, 99th pct {errs[int(0.99 * len(errs))]:.1e}): it is the curve's SOL, fees are on "
          f"top; curve SOL after the last curve trade: median {st.median(fin):.1f} SOL")


def section_copycats(coins: list[dict], prior: dict[str, int]) -> dict:
    print(f"\n== 1. COPYCATS: all buys in the last 90 s of the curve at {LEVEL[0]:.0%}-{LEVEL[1]:.0%} of the "
          f"graduation price, half or more of the tokens sold {EXIT[0]:.0f}-{EXIT[1]:.0f} s after graduation")
    per_coin, cc_rows, late_rows = [], [], []
    for c in coins:
        ws = c["ws"]
        late_sol = sum(b["sol"] for w in ws.values() for b in w["buys"] if LATE[0] <= b["ts"] - c["g"] < LATE[1])
        cc = [w for w in ws.values() if w.get("copycat")]
        cc_sol = sum(w["b_sol"] for w in cc)
        agent = next((w for w in ws.values() if w["role"] == "agent"), None)
        per_coin.append((len(cc), cc_sol, late_sol, agent["b_sol"] if agent else 0.0))
        for k, w in ws.items():
            if "level" in w:
                w["_g"] = c["g"]
                row = {"coin": c, "wallet": k, **{x: w[x] for x in ("level", "buy_t", "sell_t", "b_sol", "s_sol",
                                                                     "mark", "result", "at300", "copycat")},
                       "bucket": exit_bucket(w)}
                late_rows.append(row)
                if w["copycat"]:
                    cc_rows.append(row)
    n = len(coins)
    counts = sorted(x[0] for x in per_coin)
    print(f"   per coin: median {st.median(counts):.0f} copycats (10th-90th pct {counts[n // 10]}-{counts[9 * n // 10]}), "
          f"{sum(x[1] for x in per_coin) / n:.2f} SOL of buys a coin = {sum(x[1] for x in per_coin) / sum(x[2] for x in per_coin):.1%} "
          f"of all buying in the last 90 s of the curve ({sum(x[2] for x in per_coin) / n:.1f} SOL a coin); the agent "
          f"buys {st.median(x[3] for x in per_coin if x[3]):.2f} SOL (found on {sum(1 for x in per_coin if x[3])} coins)")
    ex_all = sum(t["sol"] for c in coins for t in c["trades"] if not t["is_buy"] and EXIT[0] <= t["ts"] - c["g"] <= EXIT[1])
    ex_cc = sum(t["sol"] for r in cc_rows for t in r["coin"]["ws"][r["wallet"]]["sells"]
                if EXIT[0] <= t["ts"] - r["coin"]["g"] <= EXIT[1])
    print(f"   they are {ex_cc / ex_all:.1%} of all SOL sold {EXIT[0]:.0f}-{EXIT[1]:.0f} s after graduation")
    sizes = sorted(r["b_sol"] for r in cc_rows)
    print(f"   {len(cc_rows)} copycat trades by {len({r['wallet'] for r in cc_rows})} wallets; size median "
          f"{st.median(sizes):.2f} SOL (10th-90th pct {sizes[len(sizes) // 10]:.2f}-{sizes[9 * len(sizes) // 10]:.2f}); "
          f"ours is ~0.053")
    rows = [(r["b_sol"], r["s_sol"] + r["mark"]) for r in cc_rows]
    lo, hi = boot_ci(rows)
    res = [r["result"] for r in cc_rows]
    ours = st.mean(r["coin"]["sale"] - 1 for r in cc_rows)       # our trade on the same coin, trade for trade
    print(f"   their realised result (SOL out / SOL in, before fees): {pct(ratio(sum(b for _, b in rows), sum(a for a, _ in rows)))} "
          f"of all their SOL (95% interval {pct(lo)} to {pct(hi)}), avg trade {pct(st.mean(res))}, median "
          f"{pct(st.median(res))}, {sum(x > 0 for x in res) / len(res):.0%} in profit; our 300 s sale on the same coins, trade "
          f"for trade: avg {pct(ours)}, median {pct(st.median(r['coin']['sale'] - 1 for r in cc_rows))}")
    # every late curve buyer at the copycat level, by when it sold (no selection on the exit)
    print(f"\n   every wallet that bought only in the last 90 s at {LEVEL[0]:.0%}-{LEVEL[1]:.0%}, by when it sold "
          f"most of its tokens (no selection on the exit):")
    lv = [r for r in late_rows if LEVEL[0] <= r["level"] <= LEVEL[1]]
    for b in ("on the curve (before graduation)", "0-200 s", "200-400 s", "400-450 s", "held most past 450 s"):
        rs = [r for r in lv if r["bucket"] == b]
        if not rs:
            continue
        print(f"      {b:>33}: {len(rs):4d} trades, {sum(r['b_sol'] for r in rs):7.1f} SOL in, result "
              f"{pct(ratio(sum(r['s_sol'] + r['mark'] for r in rs), sum(r['b_sol'] for r in rs)))} of the SOL, "
              f"median trade {pct(st.median(r['result'] for r in rs))}")
    print("   ...and every pure late-curve buyer by its buy level (x the graduation price):")
    for a, b in ((0.0, 0.8), (0.8, 0.9), (0.9, 0.95), (0.95, 1.0), (1.0, 9.0)):
        rs = [r for r in late_rows if a <= r["level"] < b]
        if rs:
            print(f"      {a:.2f}-{b:.2f}: {len(rs):4d} trades, {sum(r['b_sol'] for r in rs):7.1f} SOL in, result "
                  f"{pct(ratio(sum(r['s_sol'] + r['mark'] for r in rs), sum(r['b_sol'] for r in rs)))} of the SOL, "
                  f"median trade {pct(st.median(r['result'] for r in rs))}, sold a median "
                  f"{st.median(r['sell_t'] for r in rs if r['sell_t'] is not None):.0f} s after graduation")
    allv = [(r["b_sol"], r["s_sol"] + r["mark"]) for r in lv]
    print(f"      {'all':>33}: {len(lv):4d} trades, {sum(a for a, _ in allv):7.1f} SOL in, result "
          f"{pct(ratio(sum(b for _, b in allv), sum(a for a, _ in allv)))} of the SOL, median trade "
          f"{pct(st.median(r['result'] for r in lv))}")
    # timing against ours
    dt = [r["buy_t"] - (r["coin"]["fill_t"] - r["coin"]["g"]) for r in cc_rows]
    lvl = [r["level"] - r["coin"]["entry"] / r["coin"]["gp"] for r in cc_rows]
    sell = sorted(r["sell_t"] for r in cc_rows)
    print(f"\n   timing: copycats buy a median {st.median(dt):+.0f} s from our fill (10th-90th pct {sorted(dt)[len(dt) // 10]:+.0f} "
          f"to {sorted(dt)[9 * len(dt) // 10]:+.0f} s) at a median {st.median(lvl):+.3f}x of the graduation price "
          f"from our fill price; they sell a median {st.median(sell):.0f} s after graduation (10th-90th pct "
          f"{sell[len(sell) // 10]:.0f}-{sell[9 * len(sell) // 10]:.0f} s)")
    edge = [r["result"] - r["at300"] for r in cc_rows]
    print(f"   their real sales vs the same tokens at the 300 s price: {st.mean(edge) * 100:+.1f} points a trade "
          f"(median {st.median(edge) * 100:+.1f}); includes their price impact, which a 300 s reference doesn't")
    near = [r for r in cc_rows if 280 <= r["sell_t"] <= 320]
    if near:
        print(f"   real fills vs our candle numbers: the {len(near)} copycat trades that sold at 280-320 s made "
              f"{pct(st.mean(r['result'] for r in near))} a trade (median {pct(st.median(r['result'] for r in near))}); "
              f"our rule on the same coins (candle at the fill and at 300 s) {pct(st.mean(r['coin']['sale'] - 1 for r in near))} "
              f"(median {pct(st.median(r['coin']['sale'] - 1 for r in near))}); they bought at {st.median(r['level'] for r in near):.3f}x "
              f"the graduation price vs our {st.median(r['coin']['entry'] / r['coin']['gp'] for r in near):.3f}x")
    by_sell = defaultdict(list)
    for r in cc_rows:
        by_sell[int(r["sell_t"] // 25 * 25)].append(r)
    print("   by sale time (token-weighted, s after graduation): " + "; ".join(
        f"{k}-{k + 25}: {len(v)} trades {pct(ratio(sum(x['s_sol'] + x['mark'] for x in v), sum(x['b_sol'] for x in v)))}"
        f" (300 s ref {pct(ratio(sum(x['b_sol'] * (1 + x['at300']) for x in v), sum(x['b_sol'] for x in v)))})"
        for k, v in sorted(by_sell.items())))
    # recurring wallets
    cnt = Counter(r["wallet"] for r in cc_rows)
    rec = [w for w, k in cnt.items() if k >= 3]
    print(f"\n   recurring: {sum(1 for k in cnt.values() if k >= 2)} wallets were copycats on 2+ coins, {len(rec)} on "
          f"3+, {sum(1 for k in cnt.values() if k >= 5)} on 5+ (of {len(coins)} coins); top: " + ", ".join(
              f"{w[:6]}.. x{k}" for w, k in cnt.most_common(8)))
    top = []
    for w, k in cnt.most_common(12):
        rs = [r for r in cc_rows if r["wallet"] == w]
        allw = [r for r in late_rows if r["wallet"] == w]
        top.append(f"{w[:6]}.. {k} copycat trades {pct(ratio(sum(r['s_sol'] + r['mark'] for r in rs), sum(r['b_sol'] for r in rs)))}"
                   f" ({len(allw)} late-curve trades in all {pct(ratio(sum(r['s_sol'] + r['mark'] for r in allw), sum(r['b_sol'] for r in allw)))},"
                   f" size {st.median(r['b_sol'] for r in rs):.2f} SOL, sells at {st.median(r['sell_t'] for r in rs):.0f} s)")
    print("   their own results (SOL out / in): " + "\n      ".join([""] + top))
    seen_before = sum(1 for w in cnt if w in prior)
    print(f"   seen the day before (data/sandwich, Oct 5: bought in the last 90 s, sold 280-320 s): {seen_before} of "
          f"{len(cnt)} copycat wallets")
    return {"cc_rows": cc_rows, "late_rows": late_rows}


def section_walk_forward(coins: list[dict], late_rows: list[dict], prior: dict[str, int]) -> None:
    mid = len(coins) // 2
    first, second = coins[:mid], coins[mid:]
    ids2 = {id(c) for c in second}
    print(f"\n== 1b. WALK-FORWARD: wallets picked on the first {len(first)} coins (by time), measured on the "
          f"other {len(second)}: every late-curve trade they make there (any level, any exit: no look-ahead)")
    cc1 = defaultdict(list)
    for c in first:
        for k, w in c["ws"].items():
            if w.get("copycat"):
                cc1[k].append(w)
    lc1 = defaultdict(list)
    for r in late_rows:
        if id(r["coin"]) not in ids2:
            lc1[r["wallet"]].append(r)
    pools = {
        "pure late-curve buyers on 3+ first-half coins": {k for k, v in lc1.items() if len(v) >= 3},
        "...of which in profit there": {k for k, v in lc1.items() if len(v) >= 3
                                        and sum(r["s_sol"] + r["mark"] for r in v) > sum(r["b_sol"] for r in v)},
        "copycats on 2+ first-half coins": {k for k, v in cc1.items() if len(v) >= 2},
        "...of which in profit there ": {k for k, v in cc1.items() if len(v) >= 2
                                        and sum(w["s_sol"] + w["mark"] for w in v) > sum(w["b_sol"] for w in v)},
        "the 5 most profitable (SOL) with 2+": set(sorted((k for k, v in cc1.items() if len(v) >= 2),
                                                         key=lambda k: -sum(w["s_sol"] + w["mark"] - w["b_sol"]
                                                                            for w in cc1[k]))[:5]),
        "copycats the day before (Oct 5, 2+ coins)": {k for k, n in prior.items() if n >= 2},
    }
    sec = [r for r in late_rows if id(r["coin"]) in ids2]
    base = [r for r in sec if LEVEL[0] <= r["level"] <= LEVEL[1]]
    ours = st.mean(c["sale"] - 1 for c in second)
    print(f"   baseline, second half: every late-curve trade at {LEVEL[0]:.0%}-{LEVEL[1]:.0%}: {len(base)} trades, "
          f"{pct(ratio(sum(r['s_sol'] + r['mark'] for r in base), sum(r['b_sol'] for r in base)))} of the SOL, avg trade "
          f"{pct(st.mean(r['result'] for r in base))}; our 300 s sale {pct(ours)} a coin")
    for name, ws in pools.items():
        rs = [r for r in sec if r["wallet"] in ws]
        if not rs:
            print(f"   {name}: {len(ws)} wallets, no trades in the second half")
            continue
        rows = [(r["b_sol"], r["s_sol"] + r["mark"]) for r in rs]
        lo, hi = boot_ci(rows)
        on = {id(r["coin"]): r["coin"] for r in rs}.values()
        print(f"   {name}: {len(ws)} wallets, {len(rs)} trades on {len(on)} coins: {pct(ratio(sum(b for _, b in rows), sum(a for a, _ in rows)))} "
              f"of the SOL (95% {pct(lo)} to {pct(hi)}), avg trade {pct(st.mean(r['result'] for r in rs))}, median "
              f"{pct(st.median(r['result'] for r in rs))}; same tokens at 300 s {pct(st.mean(r['at300'] for r in rs))}; "
              f"our sale on those coins {pct(st.mean(c['sale'] - 1 for c in on))}; they sold at a median "
              f"{st.median(r['sell_t'] for r in rs if r['sell_t'] is not None):.0f} s")


def section_postgrad(coins: list[dict]) -> None:
    """The recurring traders after graduation: do the profitable ones stay profitable (walk-forward)?"""
    mid = len(coins) // 2
    rows = defaultdict(list)
    for i, c in enumerate(coins):
        for k, w in c["ws"].items():
            if w["role"] != "post-graduation buyer" or w["b_tok"] <= 0:
                continue
            rows[k].append({"half": int(i >= mid), "b": w["b_sol"], "s": w["s_sol"],
                            "closed": w["s_tok"] >= 0.95 * w["b_tok"],
                            "fb": min(b["ts"] for b in w["buys"]) - c["g"],
                            "ls": max((x["ts"] for x in w["sells"]), default=c["g"] + MARK_S) - c["g"]})
    closed = [r for v in rows.values() for r in v if r["closed"]]
    still = [r for v in rows.values() for r in v if not r["closed"]]
    print(f"\n== 1c. TRADERS AFTER GRADUATION: {len(closed)} wallet-coins sold out within 450 s: "
          f"{pct(ratio(sum(r['s'] for r in closed), sum(r['b'] for r in closed)))} of their SOL; {len(still)} didn't "
          f"(or moved the tokens to another wallet), {sum(r['b'] for r in still):.0f} SOL in")
    picks = {"wallets sold out on 3+ first-half coins": lambda v: len(v) >= 3,
             "...in profit there": lambda v: len(v) >= 3 and sum(r["s"] - r["b"] for r in v) > 0}
    for name, ok in picks.items():
        sel = [k for k, v in rows.items() if ok([r for r in v if r["half"] == 0 and r["closed"]])]
        first = [r for k in sel for r in rows[k] if r["half"] == 0 and r["closed"]]
        later = [r for k in sel for r in rows[k] if r["half"] == 1]
        later_c = [r for r in later if r["closed"]]
        if not first or not later_c:
            continue
        print(f"   {name}: {len(sel)} wallets; first half {pct(ratio(sum(r['s'] for r in first), sum(r['b'] for r in first)))} "
              f"({len(first)} trades) -> second half {pct(ratio(sum(r['s'] for r in later_c), sum(r['b'] for r in later_c)))} "
              f"({len(later_c)} sold out, {len(later) - len(later_c)} not); they buy a median {st.median(r['fb'] for r in later_c):.0f} s "
              f"after graduation and sell by {st.median(r['ls'] for r in later_c):.0f} s")


def dump_of(c: dict) -> dict | None:
    """The biggest sell-off after graduation in the tape: the 3 seconds with the most SOL sold (0-450 s), if it
    took 10+ SOL and the price fell 30%+ across it."""
    g, per = c["g"], defaultdict(float)
    for t in c["trades"]:
        s = int(t["ts"] - g)
        if not t["is_buy"] and 0 <= s <= MARK_S:
            per[s] += t["sol"]
    best = max(range(0, int(MARK_S) - 2), key=lambda s: per[s] + per[s + 1] + per[s + 2])
    sol = per[best] + per[best + 1] + per[best + 2]
    before, after = price_at(c, g + best - 1), price_at(c, g + best + 3)
    if sol < 10 or after > 0.7 * before:
        return None
    win = [t for t in c["trades"] if not t["is_buy"] and best <= t["ts"] - g <= best + 2]
    return {"t": best, "sol": sol, "trades": win, "drop": after / before}


def section_crowding(coins: list[dict]) -> None:
    print("\n== 2. CROWDING AT 300 s: sales a second, pooled over coins; each coin only up to 3 s before its cliff "
          "or its biggest dump (3 s with 10+ SOL sold and a 30%+ fall) if that comes after 240 s")
    sells = defaultdict(lambda: [0, 0.0, 0, 0.0, 0])  # second -> [sales, SOL, coins live, late-curve sales, sellers]
    per_coin, dumps = [], []
    roles_at, roles_before = Counter(), Counter()
    for c in coins:
        g = c["g"]
        d = c["dump"]
        if d:
            dumps.append(d["t"])
        end = min((c["cliff"] - 3) if c["cliff"] is not None else 999, (d["t"] - 3) if d and d["t"] >= 240 else 999)
        late = {k for k, w in c["ws"].items() if "level" in w}
        burst = base = 0
        who = defaultdict(set)
        for s in range(240, 361):
            if s < end:
                sells[s][2] += 1
        for t in c["trades"]:
            s = int(t["ts"] - g)
            if t["is_buy"] or not (240 <= s <= 360) or s >= end:
                continue
            sells[s][0] += 1
            sells[s][1] += t["sol"]
            sells[s][3] += t["wallet"] in late
            who[s].add(t["wallet"])
            if 295 <= s <= 305:
                burst += 1
            elif 270 <= s < 295 or 305 < s <= 330:
                base += 1
        for s, w in who.items():
            sells[s][4] += len(w)
            for k in w:
                role = c["ws"][k]["role"]
                if 300 <= s <= 305:
                    roles_at[role] += 1
                elif 285 <= s <= 294:
                    roles_before[role] += 1
        if end > 331:
            per_coin.append((burst / 11, base / 50))

    def rate(a, b, i):
        n = sum(sells[s][2] for s in range(a, b + 1))
        return sum(sells[s][i] for s in range(a, b + 1)) / n if n else float("nan")
    for lab, a, b in (("270-294 s", 270, 294), ("295-305 s", 295, 305), ("306-330 s", 306, 330)):
        print(f"   {lab}: {rate(a, b, 0):.2f} sales a coin-second ({rate(a, b, 4):.2f} wallets), {rate(a, b, 1):.3f} SOL "
              f"({rate(a, b, 1) / rate(a, b, 0):.3f} a sale); pure late-curve buyers' sales {rate(a, b, 3):.3f}")
    print("   second by second 292-308: " + " ".join(f"{s}:{sells[s][0] / max(1, sells[s][2]):.2f}"
                                                   for s in range(292, 309)))
    up = sum(1 for a, b in per_coin if a > b)
    dn = sum(1 for a, b in per_coin if a < b)
    diffs = [a - b for a, b in per_coin]
    se = st.stdev(diffs) / math.sqrt(len(diffs)) if len(diffs) > 2 else float("nan")
    print(f"   per coin (live past 331 s, {len(per_coin)} coins): 295-305 s busier than 270-330 s on {up}, quieter "
          f"on {dn}; extra {st.mean(diffs):+.2f} sales a second (+-{se:.2f} SE) on a base of "
          f"{st.mean(b for _, b in per_coin):.2f}")
    na, nb = sum(sells[x][2] for x in range(300, 306)), sum(sells[x][2] for x in range(285, 295))
    print("   sellers a coin-second by role, 300-305 s vs 285-294 s: " + ", ".join(
        f"{k} {roles_at[k] / na:.2f} vs {roles_before[k] / nb:.2f}" for k in
        ("earlier holder", "late curve buyer", "curve buyer (-120..-90 s)", "post-graduation buyer")))
    snipe, sizes, rec = [], [], Counter()
    for c in coins:
        for k, w in c["ws"].items():
            if w["role"] == "post-graduation buyer" and any(300 <= t["ts"] - c["g"] <= 305 for t in w["sells"]):
                snipe.append(min(b["ts"] for b in w["buys"]) - c["g"])
                sizes.append(w["b_sol"])
                rec[k] += 1
    if snipe:
        print(f"   post-graduation buyers selling at 300-305 s: {len(snipe)} wallet-coins, {sum(t <= 5 for t in snipe)} of them "
              f"bought within 5 s of graduation (a 'buy the graduation, sell at 300 s' timer), median buy "
              f"{st.median(sizes):.2f} SOL, {sum(1 for v in rec.values() if v >= 2)} wallets do it on 2+ coins")
    moves = []
    for c in coins:
        moves.append([math.log(price_at(c, c["g"] + b) / price_at(c, c["g"] + a))
                      for a, b in ((275, 285), (285, 295), (295, 305), (305, 315), (315, 325))])
    print("   price change over 10 s, mean / median over coins: " + ", ".join(
        f"{lab} {st.mean(v[i] for v in moves):+.1%} / {st.median(v[i] for v in moves):+.1%}"
        for i, lab in enumerate(("275-285", "285-295", "295-305", "305-315", "315-325"))))
    print(f"   biggest dumps: {len(dumps)} of {len(coins)} coins; at 0-60 s {sum(t < 60 for t in dumps)}, 60-240 s "
          f"{sum(60 <= t < 240 for t in dumps)}, 240-290 s {sum(240 <= t < 290 for t in dumps)}, 290-310 s "
          f"{sum(290 <= t < 310 for t in dumps)}, 310-450 s {sum(t >= 310 for t in dumps)}")


def crowding_oct5(folder: Path, cliff: Path) -> None:
    """The same burst check on the day before: data/sandwich's 280-320 s sale windows (Oct 5), cliffs from
    data/cliff's candles."""
    sells = defaultdict(lambda: [0, 0.0, 0])
    per, n = [], 0
    for f in folder.glob("*.json") if folder.exists() else []:
        if f.name == "list.jsonl" or not (cliff / f.name).exists():
            continue
        d = json.loads(f.read_text())
        if "sell" not in d or not d["sell"]["complete"]:
            continue
        cd = json.loads((cliff / f.name).read_text())
        g = cd["g"]
        cs = sorted({x[0]: x for x in cd["candles"]}.values())
        curve = [x for x in cs if x[0] < g]
        if not curve:
            continue
        gp, cl = GRAD_PRICE_SOL, None
        for t, low, c in cs:
            if t < g:
                continue
            if c / gp < 0.3:
                cl = t - g
                break
            if low / gp < 0.6 and c / gp < 0.6:
                break
        end = cl - 3 if cl is not None else 999
        n += 1
        for sec in range(280, 321):
            if sec < end:
                sells[sec][2] += 1
        b = a = 0
        for t in d["sell"]["trades"]:
            sec = int(t["ts"] - g)
            if t["is_buy"] or not (280 <= sec <= 320) or sec >= end:
                continue
            sells[sec][0] += 1
            sells[sec][1] += t["sol"]
            if 295 <= sec <= 305:
                b += 1
            else:
                a += 1
        if end > 321:
            per.append((b / 11, a / 30))
    if not n:
        return

    def rate(a, b, i):
        m = sum(sells[x][2] for x in range(a, b + 1))
        return sum(sells[x][i] for x in range(a, b + 1)) / m if m else float("nan")
    print(f"   the day before (Oct 5, data/sandwich, {n} coins, 280-320 s only): " + ", ".join(
        f"{a}-{b} s {rate(a, b, 0):.2f} sales ({rate(a, b, 1):.3f} SOL) a coin-second"
        for a, b in ((280, 294), (295, 305), (306, 320))))
    print("      second by second 292-308: " + " ".join(f"{x}:{sells[x][0] / max(1, sells[x][2]):.2f}"
                                                      for x in range(292, 309)))
    print(f"      per coin ({len(per)}): 295-305 s busier than the rest of 280-320 s on "
          f"{sum(1 for a, b in per if a > b)}, quieter on {sum(1 for a, b in per if a < b)}")


def section_crowd_vs_result(coins: list[dict]) -> None:
    print("\n== 2b. MORE COPYCAT SOL AT THE BUY, WORSE 300 s RESULT? (rank correlation with our 300 s sale; "
          "split by time)")
    known: set[str] = set()
    rows = []
    for c in coins:          # in time order: 'known' = copycat on an earlier coin
        g = c["g"]
        cc_sol = sum(w["b_sol"] for w in c["ws"].values() if w.get("copycat"))
        known_sol = sum(b["sol"] for k, w in c["ws"].items() if k in known for b in w["buys"]
                        if g + LATE[0] <= b["ts"] < g)
        late_sol = sum(b["sol"] for w in c["ws"].values() for b in w["buys"] if g + LATE[0] <= b["ts"] < g)
        rows.append({"cc": cc_sol, "known": known_sol, "late": late_sol, "sale": c["sale"]})
        known |= {k for k, w in c["ws"].items() if w.get("copycat")}
    mid = len(rows) // 2
    for key, lab in (("cc", "copycat SOL (seen afterwards)"), ("known", "SOL from known copycats (seen on earlier coins), last 90 s"),
                     ("late", "all buying in the last 90 s of the curve")):
        cells = []
        for name, h in (("1st half", rows[:mid]), ("2nd half", rows[mid:])):
            r = spearman([x[key] for x in h], [x["sale"] for x in h])
            m = st.median(x[key] for x in h)
            hi = [x["sale"] - 1 for x in h if x[key] > m]
            lo = [x["sale"] - 1 for x in h if x[key] <= m]
            cells.append(f"{name} rho {r:+.2f}, more {pct(st.mean(hi))} vs less {pct(st.mean(lo))} (medians "
                         f"{pct(st.median(hi))} / {pct(st.median(lo))})" if r is not None and hi and lo else f"{name} -")
        print(f"   {lab}: " + "; ".join(cells))
    print(f"   (noise level for a rank correlation on {mid} coins: about +-{2 / math.sqrt(mid):.2f})")


def pool_at(c: dict, t_s: float) -> tuple[float, float]:
    """The PumpSwap pool's token reserve (exact: the tokens left on the curve at graduation, then every trade's
    tokens) and its SOL reserve, virtual BOOST SOL included (token reserve x the candle price), at g + t_s."""
    g = c["g"]
    curve = [t for t in c["trades"] if t["ts"] < g and t["tokens"] > 0 and t["sol"] > 0]
    last = curve[-1]
    v_end = curve_v(last) + (last["sol"] if last["is_buy"] else -last["sol"])
    tok = 1e9 - (V_TOK0 - K / v_end)
    for t in c["trades"]:
        if g <= t["ts"] <= g + t_s:
            tok += -t["tokens"] if t["is_buy"] else t["tokens"]
    return tok, tok * price_at(c, g + t_s)


def section_farm(coins: list[dict]) -> None:
    print(f"\n== 3. THE FARM: SOL a coin by group, -120..+{MARK_S:.0f} s; tokens still held are valued at what "
          f"selling them all into the pool at {MARK_S:.0f} s would fetch (the pool's {BOOST_VIRTUAL} SOL of virtual "
          f"BOOST SOL can't be taken out), shared by tokens")
    print("   earlier holders = wallets that sold tokens they didn't buy in the tape (bought before -120 s) plus "
          "whatever was bought before -120 s and is still held; as a group they paid the curve's SOL at -120 s")
    groups = ("earlier holders", "curve buyer (-120..-90 s)", "copycats", "other late curve buyers",
              "post-graduation buyer", "agent")
    tot = defaultdict(list)
    r0s, early_share, cliff_rows, recur, dumpers = [], [], [], Counter(), []
    held_share, real_left, moved_coins, noskill = [], [], [], []
    for c in coins:
        g, ws = c["g"], c["ws"]
        curve = [t for t in c["trades"] if t["ts"] < g and t["tokens"] > 0 and t["sol"] > 0]
        v0 = curve_v(curve[0])
        r0, h0 = v0 - V_SOL0, V_TOK0 - K / v0
        r0s.append(r0)
        flow, held = defaultdict(float), defaultdict(float)
        x_early = 0.0
        for k, w in ws.items():
            role = w["role"]
            if role == "late curve buyer":
                role = "copycats" if w.get("copycat") else "other late curve buyers"
            if role in ("other", "earlier holder"):
                role = "earlier holders"
            flow[role] += w["s_sol"] - w["b_sol"]
            if role == "earlier holders":
                x_early += w["s_tok"] - w["b_tok"]
            elif role != "agent":                      # the agent's tokens are burned
                held[role] += max(0.0, w["b_tok"] - w["s_tok"])
        held["earlier holders"] += max(0.0, h0 - x_early)
        if x_early > h0:
            # more sold than all holders at -120 s had: tokens bought in the tape were sold from other wallets
            # (moved between a bot's wallets). Give that share of the sales back to the tape buyers who still
            # "hold" tokens, in proportion to what they hold
            moved = flow["earlier holders"] * (1 - h0 / x_early)
            flow["earlier holders"] -= moved
            others = {k: v for k, v in held.items() if k != "earlier holders"}
            tot_o = sum(others.values())
            for k, v in others.items():
                flow[k] += moved * v / tot_o if tot_o else 0.0
                held[k] = max(0.0, v - (x_early - h0) * v / tot_o) if tot_o else v
            moved_coins.append(c["symbol"])
        # the same cohort with no timing skill (immune to mixed-up wallets): its net sales at the tape's average
        # sale price
        tape_sold = [(t["sol"], t["tokens"]) for t in c["trades"] if not t["is_buy"] and t["wallet"] in ws
                     and ws[t["wallet"]]["role"] != "agent"]
        vwap = sum(a for a, _ in tape_sold) / sum(b for _, b in tape_sold)
        noskill_x = min(x_early, h0)
        tok, sol = pool_at(c, MARK_S)
        r_all = sum(held.values())
        worth = min(sol * r_all / (tok + r_all), max(0.0, sol - BOOST_VIRTUAL)) if r_all else 0.0
        real_left.append(max(0.0, sol - BOOST_VIRTUAL) - worth)
        held_share.append(r_all / 1e9)
        for k in groups:
            tot[k].append(flow[k] + (worth * held[k] / r_all if r_all else 0.0) - (r0 if k == "earlier holders" else 0))
        noskill.append(noskill_x * vwap + (worth * held["earlier holders"] / r_all if r_all else 0.0) - r0)
        # the biggest dump (dump_of) and who sold in it; earlier holders each at the group's average cost
        avg_cost = r0 / h0
        d = c["dump"]
        if d:
            win = d["trades"]
            big = max(win, key=lambda t: t["sol"])
            roles = Counter()
            for t in win:
                roles[ws[t["wallet"]]["role"]] += t["sol"]
            ag = next((w for w in ws.values() if w["role"] == "agent"), None)
            last = max(b["ts"] for b in ag["buys"]) - g if ag else None
            cliff_rows.append({"n": len({t["wallet"] for t in win}), "sol": d["sol"], "t": d["t"],
                               "vs_agent": d["t"] - last if last is not None else None,
                               "big": big["sol"], "big_role": ws[big["wallet"]]["role"], "roles": roles})
            recur[big["wallet"]] += 1
            for k in {t["wallet"] for t in win}:
                w = ws[k]
                if w["role"] == "earlier holder":
                    dumpers.append(w["s_sol"] - w["b_sol"] - (w["s_tok"] - w["b_tok"]) * avg_cost)
        early_share.append(sum(w["s_sol"] for w in ws.values() if w["role"] == "earlier holder")
                           / max(1e-9, sum(w["s_sol"] for w in ws.values())))
    n = len(coins)
    print(f"   the curve's SOL when the tape starts (-120 s): median {st.median(r0s):.1f} SOL of the 85 at graduation; "
          f"tokens still held at {MARK_S:.0f} s: median {st.median(held_share):.0%} of the supply")
    print(f"   on {len(moved_coins)} of {n} coins the 'earlier holders' sold more tokens than all holders had at -120 s: "
          f"tokens bought in the tape were sold from other wallets (a bot's sister wallets); that excess is given back "
          f"to the tape buyers, but smaller moves can't be seen, so the split between groups is rough")
    for k in groups:
        v = sorted(tot[k])
        print(f"   {k:>26}: avg {st.mean(v):+6.2f} SOL a coin, median {st.median(v):+6.2f}, in profit on "
              f"{sum(x > 0 for x in v)} of {n}")
    allsum = [sum(tot[k][i] for k in groups if k != "agent") for i in range(n)]
    print(f"   all traders but the agent: avg {st.mean(allsum):+.2f} SOL a coin (median {st.median(allsum):+.2f}; real "
          f"SOL a full sell-off would still leave in the pool: median {st.median(real_left):.1f}). The pool's price "
          f"starts at the curve's last price on its ~207M tokens, ~85 SOL of which {BOOST_VIRTUAL} virtual: the agent's "
          f"17.6 SOL is the curve buyers' own money handed back, so this is a zero-sum game between traders, less fees")
    print(f"   earlier holders with no timing skill (their net sales at the tape's average sale price; wallet "
          f"mix-ups can't move this): avg {st.mean(noskill):+.2f} SOL a coin, median {st.median(noskill):+.2f}, in profit "
          f"on {sum(x > 0 for x in noskill)} of {n}")
    mid = n // 2
    e = tot["earlier holders"]
    print(f"   earlier holders by half of the day: {st.mean(e[:mid]):+.2f} / {st.mean(e[mid:]):+.2f} SOL a coin, i.e. "
          f"{st.mean(e) / st.mean(r0s):+.0%} on their ~{st.mean(r0s):.0f} SOL; {st.mean(early_share):.0%} of all SOL "
          f"sold in the tape is theirs")
    seen, vol = defaultdict(set), defaultdict(float)
    for c in coins:
        for k, w in c["ws"].items():
            seen[(w["role"], k)].add(c["mint"])
            vol[(w["role"], k)] += w["b_sol"] + w["s_sol"]
    cells = []
    for role in ("earlier holder", "late curve buyer", "post-graduation buyer", "agent"):
        keys = [k for k in seen if k[0] == role]
        rec3 = [k for k in keys if len(seen[k]) >= 3]
        tv = sum(vol[k] for k in keys)
        cells.append(f"{role}s {len(rec3)} of {len(keys)} ({sum(vol[k] for k in rec3) / tv:.0%} of their SOL traded)"
                     if tv else f"{role}s -")
    print("   wallets seen in the same role on 3+ coins: " + "; ".join(cells))
    if cliff_rows:
        va = sorted(r["vs_agent"] for r in cliff_rows if r["vs_agent"] is not None)
        print(f"   the biggest dump (3 s with 10+ SOL sold and a 30%+ fall) on {len(cliff_rows)} of {n} coins: at a median "
              f"{st.median(r['t'] for r in cliff_rows):.0f} s after graduation ({sum(r['t'] >= 300 for r in cliff_rows)} "
              f"after 300 s), {st.median(va):+.0f} s from the agent's last buy (within 15 s after it: "
              f"{sum(0 <= v <= 15 for v in va)}); median {st.median(r['n'] for r in cliff_rows):.0f} wallets sell "
              f"{st.median(r['sol'] for r in cliff_rows):.1f} SOL; the biggest single sale median "
              f"{st.median(r['big'] for r in cliff_rows):.1f} SOL, by: " + ", ".join(
                  f"{k} {v}" for k, v in Counter(r["big_role"] for r in cliff_rows).most_common()))
        roles = Counter()
        for r in cliff_rows:
            roles.update(r["roles"])
        s = sum(roles.values())
        print("   dump SOL by seller: " + ", ".join(f"{k} {v / s:.0%}" for k, v in roles.most_common()))
        if dumpers:
            print(f"   earlier holders selling in the dump, each at the group's average cost: {len(dumpers)} wallet-coins, "
                  f"median {st.median(dumpers):+.2f} SOL, {sum(dumpers) / len(cliff_rows):+.1f} SOL a coin in all, "
                  f"{sum(x > 0 for x in dumpers) / len(dumpers):.0%} in profit")
        print(f"   the dump's biggest seller recurs: {sum(1 for v in recur.values() if v >= 2)} wallets on 2+ coins "
              f"(of {len(recur)})" + ("; top " + ", ".join(f"{w[:6]}.. x{k}" for w, k in recur.most_common(3))
                                       if recur and recur.most_common(1)[0][1] >= 2 else ""))


def section_agent(coins: list[dict]) -> None:
    print("\n== 4. AROUND THE AGENT'S BUYS: other wallets' trades by seconds since its last buy (0-11), "
          "from its first to its last buy")
    buys, sells, nsec = [0.0] * 12, [0.0] * 12, [0] * 12
    sw_n = sw_profit = n_agent_buys = 0
    slot = {"buys before it": 0.0, "sales after it": 0.0, "buys after it": 0.0, "sales before it": 0.0}
    backrun = Counter()
    first_last, pairs = [], []
    for c in coins:
        ws = c["ws"]
        agent = next((k for k, w in ws.items() if w["role"] == "agent"), None)
        if not agent:
            continue
        ab = sorted(ws[agent]["buys"], key=lambda b: (b["slot"], b["idx"]))
        at = [b["ts"] for b in ab]
        first_last.append((at[0] - c["g"], at[-1] - c["g"], len(at), ws[agent]["b_sol"]))
        n_agent_buys += len(at)
        by_slot = {b["slot"]: b["idx"] for b in ab}
        here = {"buys before it": 0.0, "sales after it": 0.0, "buys after it": 0.0, "sales before it": 0.0}
        br_here = Counter()
        for t in c["trades"]:
            if t["wallet"] == agent:
                continue
            if t["slot"] in by_slot:
                after = t["idx"] > by_slot[t["slot"]]
                key = ("buys " if t["is_buy"] else "sales ") + ("after it" if after else "before it")
                slot[key] += t["sol"]
                here[key] += t["sol"]
                if after and not t["is_buy"]:
                    br_here[t["wallet"]] += 1
            if not (at[0] < t["ts"] <= at[-1]):
                continue
            i = bisect.bisect_right(at, t["ts"]) - 1
            ph = min(11, int(t["ts"] - at[i]))
            (buys if t["is_buy"] else sells)[ph] += t["sol"]
        pairs.append((here["sales after it"] - here["sales before it"], here["buys before it"] - here["buys after it"]))
        for k, v in br_here.items():
            if v >= 3:
                backrun[k] += 1
        for a, b in zip(at, at[1:]):
            for s in range(int(b - a)):
                nsec[min(11, s)] += 1
        for s in find_sandwiches([Trade(**t) for t in c["trades"]]):
            if any(v.wallet == agent for v in s.victims):
                sw_n += 1
                sw_profit += s.profit_sol
    if not first_last:
        return
    print(f"   the agent: {len(first_last)} coins, {st.median(x[2] for x in first_last):.0f} buys, "
          f"{st.median(x[3] for x in first_last):.2f} SOL, first buy {st.median(x[0] for x in first_last):.0f} s, last "
          f"{min(x[1] for x in first_last):.0f}-{max(x[1] for x in first_last):.0f} s (median {st.median(x[1] for x in first_last):.0f})")
    print("   SOL a coin-second, buys / sales: " + " ".join(
        f"{i}:{buys[i] / max(1, nsec[i]):.2f}/{sells[i] / max(1, nsec[i]):.2f}" for i in range(12)))
    print(f"   in the agent's own slot, SOL a coin: " + ", ".join(f"{k} {v / len(first_last):.2f}" for k, v in slot.items())
          + f"; wallets that sell right after it in its slot on 3+ of its buys of a coin: {len(backrun)} "
          f"(on 2+ coins: {sum(1 for v in backrun.values() if v >= 2)})")
    for i, lab in ((0, "sales after it minus before it"), (1, "buys before it minus after it")):
        v = [p[i] for p in pairs]
        print(f"      {lab}: {st.mean(v):+.2f} SOL a coin (+-{st.stdev(v) / math.sqrt(len(v)):.2f} SE), positive on "
              f"{sum(x > 0 for x in v)} of {len(v)} coins")
    print(f"   same-slot sandwiches of the agent's buys: {sw_n} of {n_agent_buys} buys, bots made {sw_profit:+.3f} SOL")


def prior_copycats(folder: Path) -> dict[str, int]:
    """Wallets that did the copycat trade on Oct 5 (data/sandwich: bought in the last 90 s of the curve at 80-95%
    of the nominal graduation price, sold something 280-320 s after graduation), by number of coins."""
    out: Counter = Counter()
    if not folder.exists():
        return out
    for f in folder.glob("*.json"):
        if f.name == "list.jsonl":
            continue
        d = json.loads(f.read_text())
        if "buy" not in d or not d.get("g"):
            continue
        g = d["g"]
        b = defaultdict(lambda: [0.0, 0.0])
        for t in d["buy"]["trades"]:
            if t["is_buy"] and g - 90 <= t["ts"] < g and t["tokens"] > 0:
                b[t["wallet"]][0] += t["sol"]
                b[t["wallet"]][1] += t["tokens"]
        sold = {t["wallet"] for t in d["sell"]["trades"] if not t["is_buy"]}
        for w, (sol, tok) in b.items():
            if w in sold and LEVEL[0] <= sol / tok / GRAD_PRICE_SOL <= LEVEL[1]:
                out[w] += 1
    return out


def analyse(out: Path, coins: list[dict]) -> None:
    ok, cut = load(out, coins)
    if len(ok) < 10:
        print(f"only {len(ok)} complete tapes")
        return
    for c in ok:
        c["ws"] = wallets_of(c)
        c["dump"] = dump_of(c)
    section_tape(ok, cut)
    prior = prior_copycats(Path("data/sandwich"))
    res = section_copycats(ok, prior)
    section_walk_forward(ok, res["late_rows"], prior)
    section_postgrad(ok)
    section_crowding(ok)
    crowding_oct5(Path("data/sandwich"), Path("data/cliff"))
    section_crowd_vs_result(ok)
    section_farm(ok)
    section_agent(ok)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cliff", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--longwin", default="data/longwin", help="research/longwin_study.py's 30-minute candles")
    ap.add_argument("--n", type=int, default=80)
    ap.add_argument("--rate", type=float, default=0.4)
    ap.add_argument("--analyse", action="store_true", help="only print the tables from what's downloaded")
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    coins = rule_coins(Path(args.cliff), Path(args.longwin))
    if not args.analyse:
        todo = pick(coins, args.n)
        print(f"{len(coins)} rule coins; fetching {len(todo)}", flush=True)
        asyncio.run(download(todo, out, min(args.rate, 0.4)))
    analyse(out, coins)


if __name__ == "__main__":
    main()
