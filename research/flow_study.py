"""Order flow in a new pool's first seconds as a wipe-out warning (Ideas #275, Oct 8)

QUESTION
One BOOST graduate in ten is under 0.3x the graduation price at our 300 s sale (research/grad_dump_study.py, #267):
-8.9 points a trade, and selling exactly those at the first pool read would add ~+8.7. Every price rule (167 of
them) failed out of sample: at the moment a stop fires, the wipe-outs and the dips that recover look alike. One lead
was left: on 55 complete tapes, the pool's first 25-50 trades (~2-5 s) were 60% sells by SOL on the 11 wipe-outs vs
44-45% on the others (AUC 0.81-0.82, in sample). Order flow, not price. Does it hold on new coins, does it add
anything to the price at the same moment, and is an exit on it worth money?

PRE-REGISTERED DESIGN (written and committed before the test and holdout sets were analysed)
- Coins: SOL-paired graduations with pump.fun's buyback (boost_mode not NONE), on the curve 60 s+ (not one-buy
  launches), 1-s candles to g+300 and a pool tape (pump.fun's trades, g-2 .. g+31 s) that pages to its start and
  shows where the pool begins: the buy that completes the curve (its virtual SOL after the buy is 115.005, from the
  trade's SOL and tokens alone, as research/margin_study.py does). AMENDED Oct 8 before any outcome was looked at:
  the design first named the migration record (85.005 SOL / 793.1M tokens), which pump.fun's feed only shows for
  one-buy launches; the boundary rule doesn't touch the hypotheses. Population A: all of
  them. Population B: the coins our rule buys (holdout_check.rule_coins on the same folders).
- Label: a wipe-out = the 1-s close at g+300 under 0.3x GRAD_PRICE_SOL (P).
- Sets, by time: DEV = data/cliff + cliff_oct6 (Oct 4 16:34 - Oct 6 01:32 UTC; holds the 55 discovery tapes);
  TEST = cliff_oct7 + cliff_oct7b (Oct 6 01:34 - 21:34); HOLDOUT = data/flow_fresh (every graduation from Oct 6
  21:34 to the download, Oct 8 ~01:00; never looked at by any study). Everything is fitted or chosen on DEV.
- Decision times T = g + 5 / 10 / 15 / 20 / 30 s. The bot would see a trade ~1 s after its block, so features use
  pool trades with block time <= T - 1 (block times are whole seconds). The buyback agent (a different wallet per
  coin: buys only, 0.3-0.95 SOL each, 2+ buys 10-14 s apart) is left out of the flow; the bot could tell it by the
  burn (the mint's supply falls at each of its buys).
- Features at T (non-agent pool trades so far): SELL = SOL sold / SOL traded; NET = SOL bought - sold; N trades;
  sellers; the biggest sale; PRICE = the 1-s close at T-1 over P; the high since g over P.
- Models: M0 price only (-log PRICE); M1 flow only (SELL); M2 = logistic regression on (log PRICE, SELL) fitted on
  DEV-A at each T. M3 (exploratory, flagged as such): logistic on all features.
- H1, the signal (primary T = 10 s; the others reported): on TEST-A, AUC(M1) > 0.5 with the 95% bootstrap CI above
  0.5, and AUC(M2) - AUC(M0) > 0 with its paired 95% CI above 0; the same signs on HOLDOUT-A.
- H2, the money: rule "at T sell if M2's score >= the DEV-A q-quantile" (T in the 5 times, q in 0.5 .. 0.98),
  the (T, q) with the best mean gain on DEV-B. Gain, points of the stake: (the close at T+2, the sale landing 2 s
  after the decision, minus the close at g+302, today's sale) / our fill x 98.75 (both legs pay the 1.25% pool fee);
  0 for a coin not sold. Applied unchanged to TEST-B and HOLDOUT-B. PASS = mean gain > 0 on both, and a permutation
  test (scores shuffled among the coins of TEST-B + HOLDOUT-B, 5,000 times) gives p < 0.05. The same procedure on
  M0 (price only) is reported next to it. Population A (fill = 0.91 P) reported as support.
- Replication of the discovery: SELL over the first 25 / 50 pool trades, agent included, AUC per set.
- Only if H1 and H2 both pass: build it into the bot as a switchable exit, off by default, measured in the report.

RESULTS (Oct 8, 04:10 UTC; all as pre-registered, plus the one amendment above)
- Coins: 982 usable (DEV 490 / TEST 230 / HOLDOUT 262 in population A; our rule's coins 205 / 85 / 103). Left out:
  1,778 one-buy launches, 621 without the buyback or not SOL-paired, 22 tapes that don't show the pool's start. The
  buyback agent was identified on 93-96%. Wipe-outs: 18.2% / 15.2% / 16.0% of A; 23 / 8 / 9 of our rule's coins.
- The discovery doesn't hold at its size: on the 55 tapes the first 25-50 pool trades' SOL share sold had AUC 0.81-0.82;
  on DEV it is 0.62-0.63, on TEST 0.66 / 0.64, on HOLDOUT 0.66 / 0.67.
- H1 FAILS. The flow signal is real out of sample (primary g+10: TEST AUC 0.668 [0.579, 0.753], HOLDOUT 0.652
  [0.571, 0.728]), but the price at the same moment predicts the wipe-outs as well (0.661 / 0.658), and adding the flow
  to the price changes nothing: M2 - M0 = +0.005 [-0.019, +0.030] on TEST, +0.002 [-0.021, +0.025] on HOLDOUT (every
  decision time: -0.004 to +0.016, every CI across 0). Selling and falling are the same thing seen twice (on the
  discovery tapes the two correlate at -0.82). The exploratory all-features model reaches 0.71-0.80 but can't be
  separated from price without its own test.
- H2 FAILS. DEV-B chose "at g+20 sell if M2's score is above DEV's 60th percentile" (+4.67 in sample; price only:
  at g+15, 50th percentile, +5.12). On new coins: M2 +2.13 [-5.10, +8.39] (TEST-B) and +2.80 [-3.74, +9.13]
  (HOLDOUT-B); pooled +2.50 a trade, permutation p = 0.22. Price only: +2.28 / +3.33, pooled +2.85, p = 0.27. Both
  sell most wipe-outs (14 of 17) and ~30% of the rest. What drives it is the day: selling EVERY coin at g+15 made
  +9.2 on TEST (Oct 6, a weak day) and -2.1 on HOLDOUT (Oct 7), -4.1 on DEV; against a random 40% sold at the same
  time (+3.6 / -0.9), the scores added -1.5 on TEST and +3.7 on HOLDOUT. Chance-level, as grad_dump_study.py found for
  the price rules (2 of 9 families, chance 2.0).
- Perfect foresight (sell exactly the wipe-outs at g+10's landing) is worth +7.7 / +6.5 points a trade: the prize is
  real; nothing seen in the first 30 s finds it better than the price does.
- Feasibility (latency subcommand, 6 live graduations): pump.fun's trade feed shows every trade 2 s+ older than the read
  (198 of 198) and 95% of those 1 s+ old: a live exit could have read the flow; it has nothing to add.
VERDICT: no order-flow exit. Ideas #275 closed. The report's existing lines (the g+30 hybrid, selling at 15/30 s,
the spike exits of #281) keep measuring the price-based versions on our own coins.

  python research/flow_study.py download --sets data/cliff,data/cliff_oct6,data/cliff_oct7,data/cliff_oct7b
  python research/flow_study.py fresh --out data/flow_fresh        # list + candles + tapes for graduations since
                                                                   # the last saved set (the forward holdout)
  python research/flow_study.py analyse
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
import time
from dataclasses import asdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from memebot.data.pumpfun import PumpSwapApi  # noqa: E402
from memebot.utils.http import ApiError  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
FLOW = ROOT / "data/flow"                  # one tape a coin: every trade in TAPE (seconds from graduation)
TAPE = (-2.0, 31.0)                   # decisions up to g+30 use trades to g+29 (the first tapes were wider)
TAPE_PAGES = 30
SOL_MINT = "11111111111111111111111111111111"
LIST_URL = ("https://frontend-api-v3.pump.fun/coins?offset={offset}&limit=200&sort=created_timestamp"
            "&order=DESC&includeNsfw=true&complete=true")
CANDLES = (-90.0, 900.0)                   # fresh set: as the saved sets (the rule looks at the last 90 s)
CLIMB_S = 60.0


async def fetch_trades(api: PumpSwapApi, mint: str, since: float, before: float, pages: int):
    """research/sandwich_study.py's 429-safe wrapper: a 429 that outlasts the client's own retries waits 61 s."""
    for attempt in range(8):
        try:
            return await api.trades_detail(mint, since, before, pages)
        except ApiError as exc:
            if exc.status != 429 or attempt == 7:
                raise
            await asyncio.sleep(61)
    return [], False


async def tape(api: PumpSwapApi, mint: str, g: float) -> dict:
    trades, complete = await fetch_trades(api, mint, g + TAPE[0], g + TAPE[1], TAPE_PAGES)
    return {"complete": complete, "trades": [asdict(t) for t in trades]}


async def download(sets: list[Path], rate: float) -> None:
    FLOW.mkdir(parents=True, exist_ok=True)
    api = PumpSwapApi(rate_per_s=rate)
    api.max_retry_wait_s, api.max_retries = 90.0, 8
    n = 0
    from holdout_check import rule_coins

    todo = []
    for folder in sets:   # our rule's coins first (the money test), then every other graduate
        rule = {r["mint"] for r in rule_coins(folder)}
        files = sorted(f for f in folder.glob("*.json") if f.name != "list.jsonl")
        todo += [(0, folder, f) for f in files if f.stem in rule] + [(1, folder, f) for f in files if f.stem not in rule]
    todo.sort(key=lambda x: x[0])
    print(f"{len(todo)} coins, {sum(x[0] == 0 for x in todo)} of them our rule's", flush=True)
    try:
        for _, folder, f in todo:
            if True:
                out = FLOW / f.name
                if out.exists():
                    continue
                d = json.loads(f.read_text())
                if not d.get("g") or (d.get("quote_mint") or SOL_MINT) != SOL_MINT or d.get("boost_mode") == "NONE" \
                        or d["g"] - d["created_ms"] / 1000 < CLIMB_S:
                    continue   # outside the study's coins (no buyback, or a one-buy launch)
                try:
                    t = await tape(api, d["mint"], d["g"])
                except Exception as exc:
                    print(f"{d['mint'][:8]}: {exc}", flush=True)
                    continue
                out.write_text(json.dumps({"mint": d["mint"], "g": d["g"], "set": folder.name, **t}))
                n += 1
                if n % 50 == 0:
                    print(f"{n} tapes ({folder.name}), last {d.get('symbol', '')[:10]}: {len(t['trades'])} trades",
                          flush=True)
    finally:
        await api.close()


async def list_graduated(since_created_s: float) -> list[dict]:
    import httpx

    out, seen, offset = [], set(), 0
    async with httpx.AsyncClient(headers={"User-Agent": "Mozilla/5.0", "Accept": "application/json"},
                                 timeout=30) as client:
        while True:
            page = None
            for k in range(30):
                try:
                    r = await client.get(LIST_URL.format(offset=offset))
                except httpx.TransportError:
                    await asyncio.sleep(2 * (k + 1))
                    continue
                if r.status_code == 429 or r.status_code >= 500:
                    await asyncio.sleep(3.0 + min(k, 10))
                    continue
                page = r.json()
                break
            if not page:
                break
            for c in page:
                if c["mint"] in seen:
                    continue
                seen.add(c["mint"])
                out.append({"mint": c["mint"], "symbol": c.get("symbol", ""), "created_ms": c["created_timestamp"],
                            "boost_mode": c.get("boost_mode"), "quote_mint": c.get("quote_mint"),
                            "pool": c.get("pump_swap_pool") or c.get("pool_address"), "program": c.get("program")})
            offset += len(page)
            oldest = min(c["created_timestamp"] for c in page) / 1000
            print(f"listed {len(out)} (oldest created {time.strftime('%m-%d %H:%M', time.gmtime(oldest))})", flush=True)
            if oldest < since_created_s:
                break
            await asyncio.sleep(1.5)
    return out


async def fresh(out: Path, after_g: float, rate: float) -> None:
    """The forward holdout: every SOL-paired graduation after `after_g` (the last saved set's newest) that is at least
    16 minutes old, with 1-s candles g-1800 .. g+900 (cliff format: [t, low, close]) and the flow tape."""
    out.mkdir(parents=True, exist_ok=True)
    lst = out / "list.jsonl"
    if lst.exists():
        coins = [json.loads(x) for x in lst.read_text().splitlines()]
    else:
        coins = await list_graduated(after_g - 8 * 3600)   # graduations come within hours of creation
        lst.write_text("".join(json.dumps(c) + "\n" for c in coins))
    api = PumpSwapApi(rate_per_s=rate)
    api.max_retry_wait_s, api.max_retries = 90.0, 8
    now, n = time.time(), 0
    try:
        for c in coins:
            f = out / f"{c['mint']}.json"
            if f.exists() or (c.get("quote_mint") or SOL_MINT) != SOL_MINT:
                continue
            try:
                g = await api.graduated_at(c["mint"])
                if g is None or g <= after_g or g > now - CANDLES[1] - 60:
                    f.write_text(json.dumps({**c, "g": g, "skipped": True}))
                    continue
                seen, before = {}, int(g + CANDLES[1])
                for _ in range(6):
                    page = await api.get(f"/v2/coins/{c['mint']}/candles", params={
                        "interval": "1s", "currency": "SOL", "limit": 1000, "createdTs": int((g + CANDLES[0]) * 1000),
                        "beforeTs": before})
                    page = [[int(x["timestamp"]) / 1000, float(x["low"]), float(x["close"])] for x in page or []
                            if x.get("low") is not None and x.get("close") is not None]
                    seen.update((r[0], r) for r in page)
                    if len(page) < 1000 or min(r[0] for r in page) <= g + CANDLES[0]:
                        break
                    before = int(min(r[0] for r in page))
                study = c.get("boost_mode") != "NONE" and g - c["created_ms"] / 1000 >= CLIMB_S
                t = await tape(api, c["mint"], g) if study else None
            except Exception as exc:
                print(f"{c['mint'][:8]}: {exc}", flush=True)
                continue
            f.write_text(json.dumps({**c, "g": g, "candles": sorted(seen.values())}))
            if t is not None:
                FLOW.mkdir(parents=True, exist_ok=True)
                (FLOW / f.name).write_text(json.dumps({"mint": c["mint"], "g": g, "set": out.name, **t}))
            n += 1
            if n % 25 == 0:
                print(f"{n} fresh coins, last {c['symbol'][:10]} {time.strftime('%m-%d %H:%M', time.gmtime(g))}",
                      flush=True)
    finally:
        await api.close()


async def latency(n: int, rate: float) -> None:
    """Feasibility: how soon do a fresh pool's trades show in pump.fun's trade feed? For `n` live graduations (from
    PumpPortal's free migration events): read the feed's newest page at g+3 .. g+15, each read timed from when it was
    sent (a plain client, no rate limiter: run it while nothing else calls pump.fun), and compare with a read at g+60.
    For each early read: of the trades whose block time is 1 / 2 / 3 s+ older than the read, how many it showed."""
    import httpx

    from memebot.data.pumpportal import PumpMigration, PumpPortalStream

    stream = PumpPortalStream("wss://pumpportal.fun/api/data", new_tokens=False, migrations=True)
    queue: asyncio.Queue = asyncio.Queue()
    client = httpx.AsyncClient(base_url="https://swap-api.pump.fun", timeout=20.0,
                               headers={"User-Agent": "Mozilla/5.0", "Accept": "application/json"})

    async def handler(ev):
        if isinstance(ev, PumpMigration):
            await queue.put((ev.mint, time.time()))
    task = asyncio.create_task(stream.run(handler))
    rows = []

    async def read(mint: str) -> tuple[float, dict]:
        sent = time.time()
        r = await client.get(f"/v2/coins/{mint}/trades", params={"limit": 100,
                                                                 "cursor": f"9999999999999999999999-{int((sent + 5) * 1000)}"})
        r.raise_for_status()
        from datetime import datetime
        got = {t["slotIndexId"]: datetime.fromisoformat(t["timestamp"].replace("Z", "+00:00")).timestamp()
               for t in (r.json() or {}).get("trades") or []}
        return sent, got

    async def watch(mint: str, seen_at: float) -> None:
        early = []
        for k in (3, 6, 9, 12, 15):
            await asyncio.sleep(max(0.0, seen_at + k - time.time()))
            try:
                early.append(await read(mint))
            except Exception as exc:
                print(f"{mint[:8]} read at +{k}: {exc}", flush=True)
        await asyncio.sleep(max(0.0, seen_at + 60 - time.time()))
        try:
            _, full = await read(mint)
        except Exception as exc:
            print(f"{mint[:8]} full read: {exc}", flush=True)
            return
        for sent, got in early:
            for age in (1, 2, 3):
                want = [k for k, ts in full.items() if ts <= sent - age and ts >= sent - 30]
                if want:
                    rows.append((age, len(want), sum(k in got for k in want)))
        print(f"{mint[:8]}: event {round(time.time() - seen_at)} s ago; reads {len(early)}", flush=True)

    watchers = []
    try:
        while len(watchers) < n:
            mint, seen_at = await queue.get()
            watchers.append(asyncio.create_task(watch(mint, seen_at)))
            await asyncio.sleep(20)       # one graduation at a time: ~6 requests a minute
        await asyncio.gather(*watchers)
    finally:
        stream.stop()
        task.cancel()
        await client.aclose()
    for age in (1, 2, 3):
        rs = [r for r in rows if r[0] == age]
        if rs:
            print(f"trades {age} s+ older than the read: the read showed {sum(r[2] for r in rs)} of "
                  f"{sum(r[1] for r in rs)} ({sum(r[2] for r in rs) / sum(r[1] for r in rs):.0%}), {len(rs)} reads")
    print(f"{len(watchers)} graduations read")


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("download")
    d.add_argument("--sets", required=True)
    d.add_argument("--rate", type=float, default=2.0)
    fr = sub.add_parser("fresh")
    fr.add_argument("--out", default=str(ROOT / "data/flow_fresh"))
    fr.add_argument("--after", type=float, default=None, help="graduations after this unix time (default: the "
                                                                   "newest in data/cliff_oct7b)")
    fr.add_argument("--rate", type=float, default=2.0)
    la = sub.add_parser("latency")
    la.add_argument("--n", type=int, default=8)
    la.add_argument("--rate", type=float, default=0.5)
    an = sub.add_parser("analyse")
    an.add_argument("--stage", choices=("dev", "all"), default="dev")
    args = ap.parse_args()
    if args.cmd == "download":
        asyncio.run(download([ROOT / s if not Path(s).is_absolute() else Path(s) for s in args.sets.split(",")],
                             args.rate))
    elif args.cmd == "latency":
        asyncio.run(latency(args.n, args.rate))
    elif args.cmd == "fresh":
        after = args.after
        if after is None:
            after = max(json.loads(f.read_text()).get("g") or 0 for f in (ROOT / "data/cliff_oct7b").glob("*.json"))
        asyncio.run(fresh(Path(args.out), after, args.rate))
    else:
        analyse(args.stage)


# ---------------------------------------------------------------------------------------------- analysis

sys.path.insert(0, str(ROOT / "research"))
from memebot.strategy.boost import GRAD_PRICE_SOL  # noqa: E402

SETS = (("DEV", "data/cliff"), ("DEV", "data/cliff_oct6"), ("TEST", "data/cliff_oct7"), ("TEST", "data/cliff_oct7b"),
        ("HOLDOUT", "data/flow_fresh"))
TIMES = (5, 10, 15, 20, 30)
PRIMARY_T = 10
QS = (0.5, 0.6, 0.7, 0.8, 0.85, 0.9, 0.95, 0.98)
WIPE = 0.3
LAND_S = 2.0          # decision to landing
SALE_T = 302.0        # today's sale: the first 2 s read at 300 s+, landing ~2 s later
FEE = 0.0125
MIG_SOL, MIG_TOK = 85.005359, 793.1e6
CURVE_K, CURVE_DONE_SOL = 30.0 * 1_073_000_191.0, 115.005359


def candles_of(d: dict):
    cs = sorted({c[0]: c for c in d.get("candles") or []}.values())
    ts = [c[0] for c in cs]
    cl = [c[2] for c in cs]

    def at(t: float):
        import bisect
        i = bisect.bisect_right(ts, t) - 1
        return cl[i] if i >= 0 else None
    return cs, at


def curve_v(t: dict) -> float:
    """The curve's virtual SOL just before a buy, from its SOL and tokens alone (constant product, K = 30 x 1.073B)."""
    import math
    x, y = t["sol"], t["tokens"]
    return (-x + math.sqrt(x * x + 4 * CURVE_K * x / y)) / 2


def pool_of(tape: dict, g: float):
    """The pool's trades (after the buy that completes the curve), the agent's wallet, or None if the tape doesn't
    show where the pool begins."""
    tr = sorted((t for t in tape.get("trades") or [] if t["sol"] > 0 and t["tokens"] > 0),
                key=lambda t: (t["slot"], t["idx"]))
    done = next((i for i, t in enumerate(tr) if t["is_buy"] and abs(t["ts"] - g) <= 6
                 and abs(curve_v(t) + t["sol"] - CURVE_DONE_SOL) < 5e-4), None)
    if done is None:
        done = next((i for i, t in enumerate(tr) if t["is_buy"] and abs(t["sol"] - MIG_SOL) < 0.02
                     and abs(t["tokens"] - MIG_TOK) < 2e6), None)
    if done is None:
        return None
    pool = tr[done + 1:]
    by: dict[str, list] = {}
    for t in pool:
        by.setdefault(t["wallet"], []).append(t)
    agent = None
    for w, v in by.items():
        buys = [t for t in v if t["is_buy"]]
        if len(buys) < 2 or len(buys) != len(v) or not all(0.3 <= t["sol"] <= 0.95 for t in buys):
            continue
        gaps = [b["ts"] - a["ts"] for a, b in zip(buys, buys[1:])]
        if all(9 <= x <= 15 for x in gaps) and buys[0]["ts"] - g <= 20:
            agent = w
            break
    return pool, agent


def features(pool: list, agent: str | None, g: float, at, T: float) -> dict:
    seen = [t for t in pool if t["ts"] <= T - 1 and t["wallet"] != agent]
    sold = sum(t["sol"] for t in seen if not t["is_buy"])
    bought = sum(t["sol"] for t in seen if t["is_buy"])
    px = at(T - 1)
    hi = max([c for c in [at(g + k) for k in range(0, int(T - g))] if c] or [px or 0.0])
    return {"sell": sold / (sold + bought) if sold + bought > 0 else 0.5, "net": bought - sold, "n": len(seen),
            "sellers": len({t["wallet"] for t in seen if not t["is_buy"]}),
            "big": max([t["sol"] for t in seen if not t["is_buy"]] or [0.0]),
            "px": (px or 0.0) / GRAD_PRICE_SOL, "hi": hi / GRAD_PRICE_SOL}


def first_n_sell(pool: list, n: int) -> float:
    tr = pool[:n]
    tot = sum(t["sol"] for t in tr)
    return sum(t["sol"] for t in tr if not t["is_buy"]) / tot if tot else 0.5


def load_coins() -> list[dict]:
    from holdout_check import rule_coins

    out, why = [], {}
    for split, folder in SETS:
        fd = ROOT / folder
        if not fd.exists():
            continue
        rule = {r["mint"]: r for r in rule_coins(fd)}
        for f in sorted(fd.glob("*.json")):
            d = json.loads(f.read_text())
            g = d.get("g")
            if d.get("skipped") or not g or not d.get("candles"):
                continue
            if d.get("boost_mode") == "NONE" or (d.get("quote_mint") or SOL_MINT) != SOL_MINT:
                why["not BOOST / not SOL"] = why.get("not BOOST / not SOL", 0) + 1
                continue
            if g - d["created_ms"] / 1000 < CLIMB_S:
                why["one-buy launch"] = why.get("one-buy launch", 0) + 1
                continue
            tf = FLOW / f.name
            if not tf.exists():
                why["no tape yet"] = why.get("no tape yet", 0) + 1
                continue
            tape = json.loads(tf.read_text())
            if not tape.get("complete"):
                why["tape cut"] = why.get("tape cut", 0) + 1
                continue
            got = pool_of(tape, g)
            if got is None:
                why["no pool start in the tape"] = why.get("no pool start in the tape", 0) + 1
                continue
            pool, agent = got
            cs, at = candles_of(d)
            s300, s302 = at(g + 300), at(g + SALE_T)
            if not s300 or not s302 or cs[-1][0] < g + 300:
                why["candles short"] = why.get("candles short", 0) + 1
                continue
            r = rule.get(d["mint"])
            c = {"mint": d["mint"], "symbol": d.get("symbol") or "", "split": split, "set": fd.name, "g": g,
                 "wipe": s300 / GRAD_PRICE_SOL < WIPE, "s302": s302, "agent": agent is not None,
                 "rule": r is not None, "entry": r["sale"] and (s300 / r["sale"]) if r else 0.91 * GRAD_PRICE_SOL,
                 "f": {T: features(pool, agent, g, at, g + T) for T in TIMES},
                 "exit": {T: at(g + T + LAND_S) for T in TIMES},
                 "first": {n: first_n_sell(pool, n) for n in (25, 50)}}
            out.append(c)
    return out, why


def auc(score, y) -> float:
    import numpy as np

    score, y = np.asarray(score, float), np.asarray(y, bool)
    pos, neg = score[y], score[~y]
    if not len(pos) or not len(neg):
        return float("nan")
    order = np.argsort(np.concatenate([pos, neg]), kind="mergesort")
    ranks = np.empty(len(order))
    allv = np.concatenate([pos, neg])[order]
    # average ranks for ties
    i = 0
    while i < len(allv):
        j = i
        while j + 1 < len(allv) and allv[j + 1] == allv[i]:
            j += 1
        ranks[order[i:j + 1]] = (i + j) / 2 + 1
        i = j + 1
    return (ranks[:len(pos)].sum() - len(pos) * (len(pos) + 1) / 2) / (len(pos) * len(neg))


def boot_auc(score, y, n=2000, seed=7, other=None):
    """AUC's 95% CI over coins resampled; with `other`, the CI of AUC(score) - AUC(other) on the same draws."""
    import numpy as np

    rng = np.random.default_rng(seed)
    score, y = np.asarray(score, float), np.asarray(y, bool)
    o = np.asarray(other, float) if other is not None else None
    vals = []
    for _ in range(n):
        i = rng.integers(0, len(y), len(y))
        if y[i].all() or not y[i].any():
            continue
        vals.append(auc(score[i], y[i]) - (auc(o[i], y[i]) if o is not None else 0.0))
    return float(np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5))


def X(c, T):
    import math
    f = c["f"][T]
    return [math.log(max(f["px"], 1e-6)), f["sell"]]


def X3(c, T):
    import math
    f = c["f"][T]
    return [math.log(max(f["px"], 1e-6)), f["sell"], math.copysign(math.log1p(abs(f["net"])), f["net"]),
            math.log1p(f["n"]), math.log1p(f["sellers"]), math.log1p(f["big"]), math.log(max(f["hi"], 1e-6))]


def fit(rows, T, feat=X):
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler

    m = make_pipeline(StandardScaler(), LogisticRegression(C=1.0, max_iter=1000))
    m.fit([feat(c, T) for c in rows], [c["wipe"] for c in rows])
    return lambda cs: m.predict_proba([feat(c, T) for c in cs])[:, 1]


def gains(rows, T, fire):
    """Points of the stake a coin, selling at T+2 where `fire`, else today's sale."""
    out = []
    for c, f in zip(rows, fire):
        ex = c["exit"][T]
        out.append(((ex - c["s302"]) / c["entry"] * 100 * (1 - FEE)) if f and ex else 0.0)
    return out


def analyse(stage: str = "dev") -> None:
    import numpy as np

    coins, why = load_coins()
    print(f"coins: {len(coins)} usable; left out: {why}")
    for sp in ("DEV", "TEST", "HOLDOUT"):
        a = [c for c in coins if c["split"] == sp]
        b = [c for c in a if c["rule"]]
        if a:
            print(f"  {sp}: A {len(a)} coins, {sum(c['wipe'] for c in a)} wipe-outs ({sum(c['wipe'] for c in a) / len(a):.1%}); "
                  f"B (our rule) {len(b)}, {sum(c['wipe'] for c in b)} wipe-outs; agent found on "
                  f"{sum(c['agent'] for c in a) / len(a):.0%}")
    dev = [c for c in coins if c["split"] == "DEV"]
    devb = [c for c in dev if c["rule"]]
    y = np.array([c["wipe"] for c in dev])
    print("\n== DEV-A: each feature's AUC for a wipe-out by decision time (exploration allowed on DEV)")
    for T in TIMES:
        cells = []
        for k in ("sell", "net", "n", "sellers", "big", "px", "hi"):
            v = [c["f"][T][k] for c in dev]
            cells.append(f"{k} {auc(v, y):.2f}")
        print(f"   g+{T:2d}: " + ", ".join(cells))
    print("   discovery replication, SELL over the first 25 / 50 pool trades (agent included): "
          f"{auc([c['first'][25] for c in dev], y):.2f} / {auc([c['first'][50] for c in dev], y):.2f}")
    models = {T: (fit(dev, T), fit(dev, T, X3)) for T in TIMES}
    # H2's choice on DEV-B
    best = {}
    for name, score_of in (("M2", lambda cs, T: models[T][0](cs)), ("M0", lambda cs, T: -np.log(
            np.maximum([c["f"][T]["px"] for c in cs], 1e-6)))):
        cands = []
        for T in TIMES:
            sdev = score_of(dev, T)
            sb = score_of(devb, T) if devb else []
            for q in QS:
                thr = float(np.quantile(sdev, q))
                g_ = gains(devb, T, [s >= thr for s in sb])
                cands.append((float(np.mean(g_)) if g_ else -1e9, T, q, thr))
        cands.sort(reverse=True)
        best[name] = cands[0]
        print(f"\n== DEV-B ({len(devb)} rule coins), {name}'s best exit: at g+{cands[0][1]} sell if score >= DEV's "
              f"{cands[0][2]:.0%} quantile: {cands[0][0]:+.2f} points a trade (in sample); next best: "
              + "; ".join(f"g+{t} q{q:.2f} {m_:+.2f}" for m_, t, q, _ in cands[1:4]))
    if stage == "dev":
        print("\n(stage dev: TEST and HOLDOUT not analysed)")
        return
    for sp in ("TEST", "HOLDOUT"):
        a = [c for c in coins if c["split"] == sp]
        if not a:
            continue
        ya = np.array([c["wipe"] for c in a])
        print(f"\n== H1 on {sp}-A ({len(a)} coins, {int(ya.sum())} wipe-outs): AUC [95% CI]")
        for T in TIMES:
            s1 = [c["f"][T]["sell"] for c in a]
            s0 = -np.log(np.maximum([c["f"][T]["px"] for c in a], 1e-6))
            s2 = models[T][0](a)
            s3 = models[T][1](a)
            lo1, hi1 = boot_auc(s1, ya)
            dlo, dhi = boot_auc(s2, ya, other=s0)
            mark = "  <- primary" if T == PRIMARY_T else ""
            print(f"   g+{T:2d}: M1 flow {auc(s1, ya):.3f} [{lo1:.3f}, {hi1:.3f}]; M0 price {auc(s0, ya):.3f}; "
                  f"M2 both {auc(s2, ya):.3f} (M2 - M0 {auc(s2, ya) - auc(s0, ya):+.3f} [{dlo:+.3f}, {dhi:+.3f}]); "
                  f"M3 all (exploratory) {auc(s3, ya):.3f}{mark}")
        print(f"   discovery replication, first 25 / 50 trades: {auc([c['first'][25] for c in a], ya):.3f} / "
              f"{auc([c['first'][50] for c in a], ya):.3f}")
    print("\n== H2: the DEV-chosen exits on new coins, points of the stake a trade [95% CI over coins]")
    rng = np.random.default_rng(11)
    for name in ("M2", "M0"):
        _, T, q, thr = best[name]
        pooled_s, pooled = [], []
        for sp in ("TEST", "HOLDOUT"):
            for pop in ("B", "A"):
                a = [c for c in coins if c["split"] == sp and (c["rule"] or pop == "A")]
                if not a:
                    continue
                sc = models[T][0](a) if name == "M2" else -np.log(np.maximum([c["f"][T]["px"] for c in a], 1e-6))
                fire = [s >= thr for s in sc]
                g_ = np.array(gains(a, T, fire))
                bs = [g_[rng.integers(0, len(g_), len(g_))].mean() for _ in range(2000)]
                w = np.array([c["wipe"] for c in a])
                f_ = np.array(fire)
                print(f"   {name} {sp}-{pop} ({len(a)}): {g_.mean():+.2f} [{np.percentile(bs, 2.5):+.2f}, "
                      f"{np.percentile(bs, 97.5):+.2f}]; sells {int((f_ & w).sum())} of {int(w.sum())} wipe-outs "
                      f"({g_[f_ & w].sum() / len(a):+.2f} a trade) and {int((f_ & ~w).sum())} of {int((~w).sum())} "
                      f"others ({g_[f_ & ~w].sum() / len(a):+.2f})")
                if pop == "B":
                    pooled_s += list(sc)
                    pooled += a
        if pooled:
            sc = np.array(pooled_s)
            obs = np.mean(gains(pooled, T, sc >= thr))
            perm = [np.mean(gains(pooled, T, rng.permutation(sc) >= thr)) for _ in range(5000)]
            p = (1 + sum(x >= obs for x in perm)) / (1 + len(perm))
            print(f"   {name} TEST-B + HOLDOUT-B pooled ({len(pooled)}): {obs:+.2f} a trade; permutation p = {p:.3f}")
    print("\n   perfect foresight (sell exactly the wipe-outs at g+10's landing): " + "; ".join(
        f"{sp}-B {np.mean(gains(bb, 10, [c['wipe'] for c in bb])):+.2f}" for sp in ("TEST", "HOLDOUT")
        if (bb := [c for c in coins if c['split'] == sp and c['rule']])))


if __name__ == "__main__":
    main()
