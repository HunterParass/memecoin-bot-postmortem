"""Can the bot's rule trade the pump.fun coins quoted in something other than SOL? (Oct 21, the owner's question)

pump.fun now launches coins quoted in USDC, in its own PUMP token, in tokenized stocks (Take-Two, "TTWO"), in pre-IPO
tokens ("Anthropic PreStock") and in other memecoins, and the BOOST buyback buys those back too. The bot's scanner
only accepts curves quoted in SOL. Ideas #338: on Oct 4-5 these were ~6% of graduations; on Oct 21 about a quarter
of the curve coins nearest graduation.

DATA: research/quote_watch.py's live watch of pump.fun's "graduating" board and of every listed coin's bonding curve
on-chain (from Oct 21), then for each coin that reached 60%: pump.fun's 1-second candles (in SOL), its graduation
time (PumpSwap's pool) and its Mayhem flag (the curve account). Nothing from the bot's own journal. Graduates and
never-graduates both, as the watch saw them, so the never-graduate share is the real one.

PROGRESS: frac = ((virtual tokens - real tokens) / virtual tokens)^2 on-chain, the share of the graduation price,
the same formula for every quote (every curve completes at 279.9M virtual tokens). A coin's candle prices are put
on that scale by its own on-chain reads: p_end = candle price / frac at each read (median), so frac(t) = p(t) /
p_end. For a non-SOL quote, a candle in SOL drifts with the quote's SOL price; over the minutes from 85% to
graduation that is small.

THE RULE: the bot's, as research/entry_bias_study.py replays it on 1-second prices (THE CLOCK there). The trigger
is the first on-chain read at 60%+: skipped if first seen past 97%, older than 12 h, 15%+ below its high, or a
Mayhem coin. Then:
  - the first sight of 85% on the 5-s scan grid (averaged over its five phases);
  - a look 15 s later, buying at 85-97%, else a look again every 60 s for 120 min;
  - the fill 7 s after the look;
  - two exits: the common one (sale 300 s after graduation, or the 120-min time stop), and the hybrid (at g+30 sell a
    coin under 1.1x its graduation price, else at g+300).
Gross, then at the book's costs (SideCosts) with an extra round trip for the quote swaps: 0, 0.6 points (USDC,
PUMP: deep pools) and 2 points (thin quotes). The SOL coins of the same watch are the control.

  python research/quote_coin_study.py --download     # after a watch (resumable)
  python research/quote_coin_study.py
"""

from __future__ import annotations

import argparse
import asyncio
import base64
import json
import statistics as st
import sys
import time
from collections import defaultdict
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import entry_bias_study as eb  # noqa: E402

from memebot.data.pool_price import MAYHEM_OFFSET  # noqa: E402
from memebot.data.pumpfun import PumpSwapApi  # noqa: E402
from memebot.strategy.boost import GRAD_PRICE_SOL  # noqa: E402

W = Path("data/quote_watch")
COINS = W / "coins"
SOLS = {None, "11111111111111111111111111111111", "So11111111111111111111111111111111111111112"}
NAMES = {"pumpCmXqMfrsAkQ5r49WcJnRayYRqmXz6ae8H7H9Dfn": "PUMP", "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v": "USDC",
         "TTWofwAge91oFhZs7kpQdyrVRkmevgM88xijGvQFbKo": "TTWO", "Pren1FvFX6J3E4kXhJuCiAD5aDmGEb7qJRncwA8Lkhw": "ANTHRP"}
DEEP = {"PUMP", "USDC"}                 # quotes with deep SOL pools: a cheap swap each way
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


async def candles(api: PumpSwapApi, mint: str, a: float, z: float) -> list[tuple[float, float]]:
    """pump.fun's 1-second closes (SOL) from `a` to `z`, newest pages first (only seconds that traded)."""
    seen: dict[float, float] = {}
    before = int(z)
    for _ in range(20):
        rows = await api.get(f"/v2/coins/{mint}/candles", params={
            "interval": "1s", "currency": "SOL", "limit": 1000, "createdTs": int(a * 1000), "beforeTs": before})
        xs = [(int(x["timestamp"]) / 1000, float(x["close"])) for x in rows or []]
        seen.update(xs)
        if len(xs) < 1000 or min(t for t, _ in xs) <= a:
            break
        before = int(min(t for t, _ in xs))
    return sorted((t, p) for t, p in seen.items() if a <= t <= z)


async def download(now: float) -> None:
    COINS.mkdir(parents=True, exist_ok=True)
    coins = load_watch()
    start = min(t for c in coins.values() for t, _ in c["board"])
    todo = []
    for m, c in coins.items():
        tr = trigger_of(c, start)
        if tr is None or tr[1] or (COINS / f"{m}.json").exists():
            continue
        todo.append((m, c, tr[0]))
    api = PumpSwapApi(rate_per_s=2.0)
    api.max_retry_wait_s, api.max_retries = 60.0, 6
    async with httpx.AsyncClient(timeout=30) as rpc:
        try:
            for m, c, t0 in todo:
                g = await api.graduated_at(m)
                if g is None and now - t0 < WAIT_S + STOP_S + 600:
                    continue                      # not settled yet: the next run takes it
                if g is not None and now < g + AFTER_S + 60:
                    continue
                z = (g + AFTER_S) if g is not None else t0 + WAIT_S + STOP_S + 60
                s1 = await candles(api, m, t0 - 120, z)
                mayhem = None
                try:
                    r = await rpc.post(RPC, json={"jsonrpc": "2.0", "id": 1, "method": "getAccountInfo",
                                                  "params": [c["bc"], {"encoding": "base64"}]})
                    raw = base64.b64decode(r.json()["result"]["value"]["data"][0])
                    mayhem = len(raw) > MAYHEM_OFFSET and raw[MAYHEM_OFFSET] == 1
                except (httpx.HTTPError, KeyError, TypeError, ValueError):
                    pass
                (COINS / f"{m}.json").write_text(json.dumps({"mint": m, "trig": t0, "g": g, "z": z, "s1": s1,
                                                            "mayhem": mayhem}))
        finally:
            await api.close()


def to_coin(c: dict, d: dict) -> dict | None:
    """The coin on the graduation-price scale entry_bias_study's rule reads (prices as frac x GRAD_PRICE_SOL)."""
    s1 = d["s1"]
    if len(s1) < 5:
        return None
    ts = [t for t, _ in s1]
    ends = []
    for t, f, done in c["chain"]:
        if done or f < 0.3 or not (s1[0][0] <= t <= s1[-1][0]):
            continue
        i = eb.bisect.bisect_right(ts, t) - 1
        if i >= 0:
            ends.append(s1[i][1] / f)
    if not ends:
        return None
    p_end = st.median(ends)
    return {"mint": d["mint"], "g": d["g"], "trig": d["trig"], "price": None, "t85": None,
            "s1": [(t, p / p_end * GRAD_PRICE_SOL) for t, p in s1], "s1_end": d["z"], "p_end": p_end,
            "q": quote_name(c.get("q")), "sym": c.get("sym")}


def hybrid_exit(c: dict, entry_t: float, entry_frac: float) -> float | None:
    """The hybrid: at g+30 sell a coin under 1.1x its graduation price, else at g+300; the time stop otherwise."""
    g = c["g"]
    if g is None or g > entry_t + STOP_S:
        return eb.one_exit(c, entry_t, entry_frac)
    p30 = eb.traded(c, g + 30)
    if p30 is None or g + 300 > c["s1_end"]:
        return None
    p = p30 if p30 < 1.1 * GRAD_PRICE_SOL else eb.traded(c, g + 300)
    return p / (entry_frac * GRAD_PRICE_SOL) - 1 if p else None


def run(coins: list[dict]) -> list[dict]:
    """Each coin under the rule on its 5-s scan grid, averaged over the five phases: one row a (coin, phase) buy."""
    out = []
    for c in coins:
        for ph in range(5):
            r = eb.rule_1s(c, phase=float(ph))
            if not r["buy"]:
                continue
            h = hybrid_exit(c, r["fill_t"], r["entry"])
            out.append({"mint": c["mint"], "q": c["q"], "ph": ph, "ret": r["ret"], "hyb": h,
                        "grad": r["grad"], "entry": r["entry"]})
    return out


def table(label: str, coins: list[dict], rows: list[dict], book) -> None:
    if not coins:
        return
    n = len(coins)
    grads = sum(c["g"] is not None for c in coins)
    buys = len(rows) / 5
    print(f"   {label:<12} {n:>4} coins at 60%+ ({grads / n:.0%} graduated); the bot buys {buys:5.1f} "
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
        cells = []
        for extra in (0.0, 0.6, 2.0):
            net = st.mean(book.renet(eb.ZERO, r[key] * 100, r["grad"]) - extra for r in xs)
            cells.append(f"{net:+.1f}%")
        pts = sum(book.renet(eb.ZERO, r[key] * 100, r["grad"]) for r in xs) / 5 / n
        jack = sum(r[key] >= 2.0 for r in xs) / 5
        print(f"\n      {name:<11} never graduated {ng:.0%}; gross {gross:+.1f}% a buy; net (book costs, + 0 / 0.6 / "
              f"2 points of quote swaps) {' / '.join(cells)}; {pts:+.1f} points a coin at 60%+; 3x+ {jack:.1f}",
              end="")
    print()


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--download", action="store_true")
    a = ap.parse_args()
    if a.download:
        asyncio.run(download(time.time()))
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
        c = to_coin(watch[d["mint"]], d)
        if c is None:
            skipped["no prices"] += 1
            continue
        coins.append(c)
    print(f"\n== the rule on the coins whose window is settled ({len(coins)}; left out: "
          + (", ".join(f"{k} {v}" for k, v in skipped.items()) or "none") + ")")
    rows = run(coins)
    for label, pick in (("SOL", lambda q: q == "SOL"), ("not SOL", lambda q: q != "SOL"),
                        ("  PUMP", lambda q: q == "PUMP"), ("  USDC", lambda q: q == "USDC"),
                        ("  TTWO", lambda q: q == "TTWO"), ("  ANTHRP", lambda q: q == "ANTHRP"),
                        ("  other", lambda q: q == "other")):
        cs = [c for c in coins if pick(c["q"])]
        table(label, cs, [r for r in rows if pick(r["q"])], book)
    # the calibration: for graduated coins p_end should match the last curve price before graduation
    chk = []
    for c in coins:
        if c["g"] is None:
            continue
        p = eb.traded(c, c["g"] - 1)
        if p:
            chk.append(p / GRAD_PRICE_SOL)
    if chk:
        print(f"\n   check: graduated coins' last curve price on the on-chain scale, median {st.median(chk):.3f} "
              f"(1 = the graduation price; q10 {sorted(chk)[len(chk) // 10]:.3f}, q90 "
              f"{sorted(chk)[len(chk) * 9 // 10]:.3f})")


if __name__ == "__main__":
    main()
