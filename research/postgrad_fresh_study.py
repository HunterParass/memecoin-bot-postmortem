"""The first minutes after graduation on fresh coins (Oct 10): does the BOOST buyback still last ~5 minutes, and does the
buy that completes a curve (now able to keep buying into the pool: pump.fun's Oct 8 "synthetic migration") predict the
slide? Ideas #286 / #287.

Why: our sale is timed off graduation (the hybrid at g+30, else g+300). The buyback agent bought ~0.58 SOL every ~10-12
s in early October (research/flow_study.py: 2.9 buys in the first 30 s), so 17.58 SOL lasted ~5 minutes. Solana moved
to 200 ms slots (scheduled Oct 9 ~15:00 UTC): if the agent's rhythm is counted in slots, the buyback now ends sooner and
the 300 s sale comes after it. And since Oct 7-8 the buy that completes a curve can continue into the new pool at its
opening price: one buyer with fresh pool tokens right where we sell.

Data (pump.fun's public API, rate-limited): SOL-paired graduations with the buyback (boost_mode not NONE) that spent 60+
s on the curve, graduated after Oct 8 06:00 UTC and 16+ min ago, a random sample of up to N_PER before and N_PER after
the 200 ms switch. Per coin: 1-s candles g-90 .. g+330, the pool tape g-2 .. g+31 (research/flow_study.py's agent and
curve-completion rules), and three short windows of trades at g+290-300, g+320-330 and g+350-360 to see whether the
agent is still buying.

Measured, before vs after the switch: the share with an agent found; its gaps between buys and its buy size; whether it
still buys at g+290-300 / g+320-330 / g+350-360 (the buyback's end); the completing buy and the same wallet's pool buys
in the next second (the synthetic part); the slide (price at g+30 and g+300 over GRAD_PRICE_SOL) and the hybrid's gain
over the 300 s sale, split by the size of the completing wallet's pool buy.

  python research/postgrad_fresh_study.py download     # ~10 requests a coin
  python research/postgrad_fresh_study.py analyse

Results (Oct 10, 82 coins graduated Oct 9 22:46 - Oct 10 20:01; pump.fun's graduation list stops ~1,000 coins back, so
no "before" sample: early October's tapes, research/flow_study.py, are the comparison):
  The buyback is unchanged. The agent was found on 95% (its rule only accepts 9-15 s gaps): a buy every 12 s (10-90%:
  11-12 s), 0.60 SOL, the first 2 s after graduation, still buying at g+290-300 on 88% and g+320-330 on 85%, done by
  g+350-360 on 87%. The 300 s sale still lands inside the buyback.
  The slide goes on (median 0.95x the graduation price at g+30, 0.84x at g+300), but the hybrid averaged -2.5 points a
  trade against the 300 s sale on these coins: a few coins that triple after g+30 carry the mean
  (research/adaptive_exit_study.py: over 1,094 graduations since Oct 4 the hybrid is +3.1 out of sample and no merged
  day lost).
  Synthetic migration is common: the completing wallet also bought in the new pool within a second on 54 of 82 coins.
  It doesn't predict a harder slide: with a 1+ SOL pool part (19 coins) g+300 median 0.89x and the hybrid -10.2;
  smaller or none (63) 0.84x and -0.2. Ideas #286 / #287.
"""

from __future__ import annotations

import argparse
import asyncio
import calendar
import json
import random
import statistics as st
import sys
import time
from dataclasses import asdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import flow_study as fs  # noqa: E402
from memebot.data.pumpfun import PumpSwapApi  # noqa: E402
from memebot.strategy.boost import GRAD_PRICE_SOL  # noqa: E402

OUT = Path("data/postgrad_fresh")
FROM = calendar.timegm((2026, 10, 8, 6, 0, 0))
SWITCH = calendar.timegm((2026, 10, 9, 14, 42, 0))     # 200 ms slots scheduled (Anza; epoch 1053)
WINDOWS = ((290, 300), (320, 330), (350, 360))
N_PER, SEED = 90, 3


async def download(rate: float) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    lst = OUT / "list.jsonl"
    if lst.exists():
        coins = [json.loads(x) for x in lst.read_text().splitlines()]
    else:
        coins = await fs.list_graduated(FROM - 8 * 3600)
        lst.write_text("".join(json.dumps(c) + "\n" for c in coins))
    coins = [c for c in coins if (c.get("quote_mint") or fs.SOL_MINT) == fs.SOL_MINT and c.get("boost_mode") != "NONE"]
    random.Random(SEED).shuffle(coins)
    api = PumpSwapApi(rate_per_s=rate)
    api.max_retry_wait_s, api.max_retries = 90.0, 8
    have = {"before": 0, "after": 0}
    for f in OUT.glob("*.json"):
        d = json.loads(f.read_text())
        if d.get("study"):
            have[d["period"]] += 1
    now = time.time()
    try:
        for c in coins:
            if min(have.values()) >= N_PER:
                break
            f = OUT / f"{c['mint']}.json"
            if f.exists():
                continue
            try:
                g = await api.graduated_at(c["mint"])
                ok = g is not None and FROM <= g <= now - 960 and g - c["created_ms"] / 1000 >= fs.CLIMB_S
                period = "after" if g and g >= SWITCH else "before"
                if not ok or have[period] >= N_PER:
                    f.write_text(json.dumps({**c, "g": g, "study": False}))
                    continue
                seen, before = {}, int(g + 330)
                for _ in range(3):
                    page = await api.get(f"/v2/coins/{c['mint']}/candles", params={
                        "interval": "1s", "currency": "SOL", "limit": 1000, "createdTs": int((g - 90) * 1000),
                        "beforeTs": before})
                    page = [[int(x["timestamp"]) / 1000, float(x["low"]), float(x["close"])] for x in page or []
                            if x.get("low") is not None and x.get("close") is not None]
                    seen.update((r[0], r) for r in page)
                    if len(page) < 1000 or min(r[0] for r in page) <= g - 90:
                        break
                    before = int(min(r[0] for r in page))
                tape = await fs.tape(api, c["mint"], g)
                late = {}
                for a, b in WINDOWS:
                    tr, _ = await fs.fetch_trades(api, c["mint"], g + a, g + b, 4)
                    late[f"{a}-{b}"] = [asdict(t) for t in tr]
            except Exception as exc:
                print(f"{c['mint'][:8]}: {exc}", flush=True)
                continue
            f.write_text(json.dumps({**c, "g": g, "study": True, "period": period, "candles": sorted(seen.values()),
                                     **tape, "late": late}))
            have[period] += 1
            if sum(have.values()) % 20 == 0:
                print(f"{have} coins, last {c['symbol'][:10]} {time.strftime('%m-%d %H:%M', time.gmtime(g))}", flush=True)
    finally:
        await api.close()


def price_at(cs, t):
    best = None
    for r in cs:
        if r[0] <= t:
            best = r[2]
        else:
            break
    return best


def coin_stats(d: dict) -> dict | None:
    g, cs = d["g"], d.get("candles") or []
    got = fs.pool_of(d, g)
    p30, p300 = price_at(cs, g + 32), price_at(cs, g + 302)
    if got is None or not p300 or not p30:
        return None
    pool, agent = got
    tr = sorted((t for t in d.get("trades") or [] if t["sol"] > 0 and t["tokens"] > 0),
                key=lambda t: (t["slot"], t["idx"]))
    done = next((t for t in tr if t["is_buy"] and abs(t["ts"] - g) <= 6
                 and abs(fs.curve_v(t) + t["sol"] - fs.CURVE_DONE_SOL) < 5e-4), None)
    post = sum(t["sol"] for t in pool if done and t["wallet"] == done["wallet"] and t["is_buy"]
               and t["ts"] - done["ts"] <= 1) if done else 0.0
    out = {"period": d["period"], "agent": agent is not None, "x30": p30 / GRAD_PRICE_SOL,
           "x300": p300 / GRAD_PRICE_SOL, "done_sol": done["sol"] if done else None, "post_sol": post}
    if agent:
        buys = [t for t in pool if t["wallet"] == agent]
        out["gaps"] = [b["ts"] - a["ts"] for a, b in zip(buys, buys[1:])]
        out["agent_sol"] = [t["sol"] for t in buys]
        out["agent_first"] = buys[0]["ts"] - g
        out["late"] = {w: any(t["wallet"] == agent and t["is_buy"] for t in v) for w, v in (d.get("late") or {}).items()}
        out["late_n"] = {w: len(v) for w, v in (d.get("late") or {}).items()}
    # the hybrid against the 300 s sale, in points of the graduation price (our fill is ~0.9 of it)
    seen30 = price_at(cs, g + 30)                 # judged on the price at g+30, sold 2 s later (the bot's rule)
    out["hybrid"] = 0.0 if seen30 is None or seen30 >= 1.1 * GRAD_PRICE_SOL else (p30 - p300) / (0.9 * GRAD_PRICE_SOL) * 100
    return out


def analyse() -> None:
    rows = []
    for f in OUT.glob("*.json"):
        if f.name == "list.jsonl":
            continue
        d = json.loads(f.read_text())
        if d.get("study"):
            s = coin_stats(d)
            if s:
                rows.append(s)
    for period in ("before", "after"):
        r = [x for x in rows if x["period"] == period]
        if not r:
            continue
        a = [x for x in r if x["agent"]]
        gaps = [g for x in a for g in x["gaps"]]
        print(f"\n== {period} the 200 ms switch: {len(r)} coins, agent found on {len(a)} ({len(a) / len(r):.0%})")
        if a:
            print(f"   agent: gaps between buys median {st.median(gaps):.1f} s (10-90%: "
                  f"{sorted(gaps)[len(gaps) // 10]:.0f}-{sorted(gaps)[len(gaps) * 9 // 10]:.0f}), buy size median "
                  f"{st.median(s for x in a for s in x['agent_sol']):.3f} SOL, first buy {st.median(x['agent_first'] for x in a):.1f} s "
                  f"after graduation, {st.mean(len(x['gaps']) + 1 for x in a):.1f} buys in the first 30 s")
            for w in ("290-300", "320-330", "350-360"):
                seen = [x["late"].get(w) for x in a if x.get("late") and w in x["late"] and x["late_n"].get(w)]
                if seen:
                    print(f"   agent still buying at g+{w} s: {sum(seen)} of {len(seen)} coins ({sum(seen) / len(seen):.0%})")
        print(f"   price over the graduation price: g+30 median {st.median(x['x30'] for x in r):.2f}, g+300 median "
              f"{st.median(x['x300'] for x in r):.2f}; the hybrid vs the 300 s sale {st.mean(x['hybrid'] for x in r):+.1f} "
              f"points a trade")
        post = [x for x in r if x["done_sol"] is not None]
        big = [x for x in post if x["post_sol"] >= 1.0]
        small = [x for x in post if x["post_sol"] < 1.0]
        print(f"   the completing buy found on {len(post)}: median {st.median(x['done_sol'] for x in post) if post else 0:.2f} SOL "
              f"on the curve; the same wallet's pool buys within 1 s: {sum(x['post_sol'] > 0 for x in post)} coins")
        for name, grp in (("pool part 1+ SOL", big), ("smaller or none", small)):
            if grp:
                print(f"     {name}: {len(grp)} coins, g+300 median {st.median(x['x300'] for x in grp):.2f}x, "
                      f"hybrid {st.mean(x['hybrid'] for x in grp):+.1f} points")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=("download", "analyse"))
    ap.add_argument("--rate", type=float, default=0.4)
    args = ap.parse_args()
    if args.cmd == "download":
        asyncio.run(download(args.rate))
    else:
        analyse()


if __name__ == "__main__":
    main()
