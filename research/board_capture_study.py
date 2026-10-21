"""Does pump.fun's "graduating" board show every coin the bot's rule would buy? (Oct 21, the owner's question, more
coins a day; Ideas #338/#340)

Since Oct 16 the scanner's only source is the "graduating" board (Ideas #319: the old coin list went behind a
browser check): the 150 curve coins nearest graduation, read every 5 s. Ideas #338 said the scanner sees our kind of
coin from a capture check on the OLD source (Oct 6, 7 of 7). This checks the board on a full night of graduations.

DATA: research/quote_watch.py's live watch (the same board read every 20 s, and the "graduated" board every 10 min,
from Oct 21). For every SOL coin that graduated during the watch: pump.fun's record (created, program, boost_mode:
NONE is a Mayhem coin; the graduated board also lists other launchpads' coins, Meteora DBC on Oct 21, left apart),
its graduation time (PumpSwap's pool) and, for our kind (not Mayhem, not a one-buy launch), its 1-second candles
from 2 h before graduation to g+310 s. A coin the rule could buy sits at 85%+ for at least 22 s
before graduating (the look at +15 s, the fill at +7 s), longer than the watch's 20-s polls, so "the rule would have
bought it and it was never on the board" is a miss of the source itself, not of the watch's polling.

THE RULE: research/entry_bias_study.rule_1s on the candles as if the coin were seen at its first second at 60% (the
scan grid's five phases averaged), skipped if that was 12 h+ after launch or already past 97%. Graduates only (the
graduated board lists no never-graduates).

RESULTS (Oct 21, 03:08-09:00 UTC; Ideas #340): 357 SOL-quoted graduations on the board: another launchpad's 235
(Meteora DBC), 77 one-buy launches, 45 of our kind, no Mayhem coins. All 45 were on the graduating board before
graduating (first seen a median 2.8 min before). The rule would buy 7.8 of them seen at their first 60%, and 7.8 as
the board showed them: none lost to the source.

  python research/board_capture_study.py --download    # after a watch (resumable)
  python research/board_capture_study.py
"""

from __future__ import annotations

import argparse
import asyncio
import json
import statistics as st
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import entry_bias_study as eb  # noqa: E402
import quote_coin_study as qs  # noqa: E402

from memebot.data.pumpfun import PumpFunApi, PumpSwapApi  # noqa: E402
from memebot.strategy.boost import GRAD_PRICE_SOL  # noqa: E402

W = Path("data/quote_watch")
OUT = W / "capture"
CLIMB_S = 60.0                         # created and graduated within a minute: a one-buy launch, never a trigger
BACK_S, AFTER_S = 2 * 3600.0, 310.0


def graduations() -> dict[str, float]:
    """{mint: the first graduated-board poll that listed it} for the SOL coins that graduated during the watch (new
    after the board's first poll)."""
    polls: dict[float, set] = defaultdict(set)
    sol = set()
    for line in open(W / "graduated.jsonl"):
        r = json.loads(line)
        polls[r["t"]].add(r["mint"])
        if qs.quote_name(r["q"]) == "SOL":
            sol.add(r["mint"])
    ts = sorted(polls)
    seen, out = set(polls[ts[0]]), {}
    for t in ts[1:]:
        for m in polls[t] - seen:
            if m in sol:
                out[m] = t
        seen |= polls[t]
    return out


async def one(fun: PumpFunApi, swap: PumpSwapApi, m: str) -> dict:
    info = await fun.coin(m) or {}
    g = await swap.graduated_at(m)
    created = (info.get("created_timestamp") or 0) / 1000 or None
    d = {"mint": m, "g": g, "created": created, "boost_mode": info.get("boost_mode"), "sym": info.get("symbol"),
         "program": info.get("program")}
    if g is not None and created and g - created >= CLIMB_S and info.get("boost_mode") != "NONE":
        d["s1"] = await qs.candles(swap, m, max(created, g - BACK_S), g + AFTER_S)
    return d


async def download() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    fun = PumpFunApi(rate_per_s=2.0)
    swap = PumpSwapApi(rate_per_s=2.0)
    for api in (fun, swap):
        api.max_retry_wait_s, api.max_retries = 90.0, 8
    try:
        for m in graduations():
            f = OUT / f"{m}.json"
            if f.exists():
                d = json.loads(f.read_text())
                if "program" not in d:                  # records saved before the program was kept
                    d["program"] = (await fun.coin(m) or {}).get("program")
                    f.write_text(json.dumps(d))
                continue
            try:
                d = await asyncio.wait_for(one(fun, swap, m), 300)   # one coin hung for 2 h on Oct 21
            except asyncio.TimeoutError:
                print(f"{m[:8]}: timed out, the next run tries again", flush=True)
                continue
            f.write_text(json.dumps(d))
    finally:
        await fun.close()
        await swap.close()


def board_seen() -> dict[str, list[float]]:
    out: dict[str, list[float]] = defaultdict(list)
    for line in open(W / "board.jsonl"):
        r = json.loads(line)
        out[r["mint"]].append(r["t"])
    return out


def as_seen(d: dict) -> dict | None:
    """The coin for rule_1s, its trigger at its first second at 60%; None if never there or skipped at it."""
    s1, g = d.get("s1") or [], d["g"]
    trig = next((t for t, p in s1 if p >= eb.TRIGGER_FRAC * GRAD_PRICE_SOL and t < g), None)
    if trig is None:
        return None
    p0 = eb.traded({"s1": s1}, trig)
    if trig - d["created"] > qs.MAX_AGE_S or p0 > qs.MAX_FIRST * GRAD_PRICE_SOL:
        return None
    return {"mint": d["mint"], "g": g, "trig": trig, "s1": s1, "s1_end": g + AFTER_S, "price": p0, "t85": None}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--download", action="store_true")
    if ap.parse_args().download:
        asyncio.run(download())
        return
    seen = board_seen()
    rows = [json.loads(f.read_text()) for f in sorted(OUT.glob("*.json"))]
    lo = min(t for v in seen.values() for t in v)
    rows = [d for d in rows if d.get("g") is None or d["g"] > lo + 60]
    kinds = defaultdict(list)
    for d in rows:
        if d.get("program") not in (None, "pump"):
            kinds[f"another launchpad ({d['program']})"].append(d)   # on pump.fun's board, not its curve
        elif d.get("boost_mode") == "NONE":
            kinds["Mayhem (no buyback)"].append(d)
        elif not d.get("created") or not d.get("g"):
            kinds["no record"].append(d)
        elif d["g"] - d["created"] < CLIMB_S:
            kinds["one-buy launch"].append(d)
        else:
            kinds["our kind"].append(d)
    print(f"SOL graduations during the watch: {len(rows)} ("
          + ", ".join(f"{k} {len(v)}" for k, v in sorted(kinds.items(), key=lambda kv: -len(kv[1]))) + ")")
    ours = kinds["our kind"]
    on = [d for d in ours if any(t < d["g"] for t in seen.get(d["mint"], []))]
    leads = [d["g"] - min(seen[d["mint"]]) for d in on]
    print(f"   our kind on the board before graduating: {len(on)} of {len(ours)}"
          + (f" (first seen a median {st.median(leads) / 60:.1f} min before)" if leads else ""))
    buys = via = 0.0
    lost = []
    for d in ours:
        c = as_seen(d)
        if c is None:
            continue
        b = sum(eb.rule_1s(c, phase=float(ph))["buy"] for ph in range(5)) / 5
        first = min((t for t in seen.get(d["mint"], []) if t < d["g"]), default=None)
        v = 0.0
        if first is not None:
            t0 = max(c["trig"], first)                # the watch's first sighting: up to 20 s late against the bot's
            p0 = eb.traded(c, t0)
            if p0 is not None and p0 <= qs.MAX_FIRST * GRAD_PRICE_SOL:
                cb = {**c, "trig": t0, "price": p0}
                cb.pop("_ts", None)
                v = sum(eb.rule_1s(cb, phase=float(ph))["buy"] for ph in range(5)) / 5
        buys, via = buys + b, via + v
        if b > v:
            lost.append((d, b - v, first))
    print(f"   the rule would buy {buys:.1f} of them if seen at their first 60%, {via:.1f} as the board showed them "
          f"(lost to the board: {buys - via:.1f})")
    for d, b, f in lost:
        at85 = sum(1 for t, p in d["s1"] if p >= eb.BUY_FRAC * GRAD_PRICE_SOL and t < d["g"])
        where = "never" if f is None else f"{(d['g'] - f) / 60:.1f} min before graduating"
        print(f"      {d['mint'][:8]} {d.get('sym')!s:<12} {b:.1f} buys lost; {at85} s at 85%+ before graduating; on "
              f"the board: {where}")


if __name__ == "__main__":
    main()
