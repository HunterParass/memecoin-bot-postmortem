"""Does pump.fun's "graduating" board show every coin the bot's rule would buy? (Oct 21, the owner's question, more
coins a day; Ideas #338/#340)

Since Oct 16 the scanner's only source is the "graduating" board (Ideas #319: the old coin list went behind a
browser check): the 150 curve coins nearest graduation, read every 5 s. Ideas #338 said the scanner sees our kind of
coin from a capture check on the OLD source (Oct 6, 7 of 7). This checks the board on a full night of graduations.

DATA: research/quote_watch.py's live watch (the same board read every 20 s, and the "graduated" board every 10 min,
from Oct 21). For every SOL coin that graduated during the watch: pump.fun's record (created, program, boost_mode:
NONE is a Mayhem coin; the graduated board also lists other launchpads' coins, Meteora DBC on Oct 21, left apart),
its graduation time (PumpSwap's pool) and, for our kind (not Mayhem, not a one-buy launch), its 1-second candles
from 2 h before graduation to g+310 s.

WHAT IT CAN AND CAN'T SHOW (seventh outside review, finding 10). An earlier version argued that a coin the rule
could buy sits at 85%+ for at least 22 s, longer than the watch's polls, so a miss would be the source's. That
doesn't hold: the rule reads discrete looks and a later fill, not 22 continuous seconds at 85%; time above a price
isn't time inside a ranked top-150 board; and the watch's 20 s is a target, not a maximum (the board, the chain
batches and the graduated board run one after another, with retries). So this measures, it doesn't prove:
  - the gaps between the board polls that answered (POLLS below);
  - per poll, whether each of our coins sitting at 85%+ before graduating was on the board then;
  - whether the graduated board (the latest ~150, read every 10 min) overlapped from one poll to the next (no
    overlap: graduations between them could have scrolled off unseen).
Its denominator is still the graduated board itself: graduates only (no never-graduates), coins graduating within a
minute of launch set apart by that proxy, and no list independent of pump.fun's. An independent launch and
migration list (the chain's own migration events), the watch's timestamped poll completions (quote_watch.py writes
polls.jsonl from Oct 21 evening) and never-graduates would settle whether the board is a complete source; until
then "the board is complete" is withdrawn: no miss was seen in this sample.

THE RULE: research/entry_bias_study.rule_1s on the candles as if the coin were seen at its first second at 60% (the
scan grid's five phases averaged), skipped if that was 12 h+ after launch or already past 97%. Graduates only (the
graduated board lists no never-graduates).

RESULTS (Oct 21, 03:08-09:00 UTC; Ideas #340): 357 SOL-quoted graduations on the board: another launchpad's 235
(Meteora DBC), 77 one-buy launches, 45 of our kind, no Mayhem coins. All 45 were on the graduating board before
graduating (first seen a median 2.8 min before). The rule would buy 7.8 of them seen at their first 60%, and 7.8 as
the board showed them: no miss seen in this sample (45 graduates, one night), which isn't a proof of completeness.
POLLS (rerun after the seventh review): 1,407 board polls answered; the gaps between them a median 20 s, q90 20 s,
max 46 s, none over a minute. These are rebuilt from the coins' poll times (this watch predates polls.jsonl), so
an answer with no coins wouldn't show (eighth review). 45 (coin, poll) pairs had one of our coins at 85%+ before
graduating (on 23 of the 45 coins; the other 22 crossed 85% and graduated between polls), and the board listed the
coin in all 45. "No miss detected among these observed graduates" is the claim, not completeness. The
graduated board's 49 polls shared a median 137 coins with the one before, but once only 1: that 10 minutes nearly
scrolled off graduations unseen (another launchpad's burst), so a busier night could lose coins from this
denominator. Within this sample: no miss of the source seen, at the poll level or the rule's.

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


def polls_line(seen: dict[str, list[float]]) -> None:
    """The board polls that answered and the gaps between them, and the graduated board's overlap from one poll to
    the next. From polls.jsonl (every poll, answered or not, and when it finished) when the watch wrote one; before
    that, from the times of the coins the polls returned (eighth review: an answer with no coins leaves no trace
    there, so a gap can be an empty answer, not a failed poll)."""
    log = W / "polls.jsonl"
    rows = [json.loads(x) for x in log.read_text().splitlines() if x.strip()] if log.exists() else []
    if rows:
        ok = sorted(r["done"] for r in rows if r.get("ok"))
        src = f"polls.jsonl, {len(rows)} polls, {len(rows) - len(ok)} unanswered, finish times"
    else:
        ok = sorted({t for v in seen.values() for t in v})
        src = "the returned coins' poll times (no polls.jsonl for this watch)"
    gaps = sorted(b - a for a, b in zip(ok, ok[1:]))
    if gaps:
        long = [x for x in gaps if x > 60]
        print(f"   the board polls that answered: {len(ok)} ({src}); the gap between them a median "
              f"{st.median(gaps):.0f} s, q90 {gaps[int(.9 * len(gaps))]:.0f} s, max {gaps[-1]:.0f} s; {len(long)} "
              f"over 60 s ({sum(long) / 60:.0f} min in all)")
    g: dict[float, set] = defaultdict(set)
    for line in open(W / "graduated.jsonl"):
        r = json.loads(line)
        g[r["t"]].add(r["mint"])
    ts = sorted(g)
    ov = [len(g[b] & g[a]) for a, b in zip(ts, ts[1:])]
    if ov:
        print(f"   the graduated board: {len(ts)} polls, up to {max(b - a for a, b in zip(ts, ts[1:])) / 60:.0f} min "
              f"apart, each sharing a median {st.median(ov):.0f} and at least {min(ov)} coins with the one before "
              f"(0 would mean graduations between them could have scrolled off unseen)")


def at85_polls(ours: list[dict], seen: dict[str, list[float]]) -> None:
    """For each of our coins, the board polls made while its last closed second stood at 85%+ before it graduated,
    and how many of them listed it: a coin at the buy level that a poll didn't list is a moment the source missed.
    The polls come from polls.jsonl when the watch wrote one (every answered poll, empty ones too: ninth review),
    else from the times of the coins the polls returned."""
    log = W / "polls.jsonl"
    rows = [json.loads(x) for x in log.read_text().splitlines() if x.strip()] if log.exists() else []
    polls = sorted(r["t"] for r in rows if r.get("ok")) if rows else sorted({t for v in seen.values() for t in v})
    made = listed = coins = 0
    never, distinct = [], set()
    for d in ours:
        s1, g = d.get("s1") or [], d["g"]
        if not s1:
            continue
        c = {"s1": s1}
        lo = s1[0][0]
        mine = set(seen.get(d["mint"], []))
        at = [t for t in polls if lo <= t < g and (eb.known(c, t) or 0) >= eb.BUY_FRAC * GRAD_PRICE_SOL]
        if not at:
            continue
        coins += 1
        made += len(at)
        distinct.update(at)
        hit = sum(t in mine for t in at)
        listed += hit
        if not hit:
            never.append(d)
    if made:
        print(f"   (coin, poll) pairs with one of our coins at 85%+ before graduating: {made} ({len(distinct)} polls, "
              f"{coins} coins); the board listed the coin in {listed} ({listed / made:.1%}); coins at 85%+ that no "
              f"such poll listed: {len(never)}")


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
    polls_line(seen)
    at85_polls(ours, seen)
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
