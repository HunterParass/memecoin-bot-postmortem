"""Do the coins our BOOST rule buys graduate? October's graduation share, measured live (Oct 6).

Our October numbers (research/holdout_check.py, research/day_compare_study.py) come from 1-second candles of coins
that GRADUATED. The coins the rule buys that never graduate are missing from them, and they decide the result: on
Jul-Sep history they lost ~88% each, our late-September paper week had 90.5% of buys graduate, and the October sets
break even at 73-84%. pump.fun's lists can't find yesterday's non-graduates (checked Oct 6: /coins sorts are
created_timestamp, market_cap, ath_market_cap, reply_count, last_reply, last_trade_timestamp; the newest-created
list stops at offset ~1,000, about 30 minutes of launches, and the market-cap / ATH sorts are all-time, topped by
months-old coins on other curves). So this watches forward instead, and replays the rule on what it saw:

  watch    the bot's scan (memebot.strategy.boost.BoostScanner's call): pump.fun's most recently traded curve
           coins every 5 s; every standard SOL curve coin seen at 80%+ of the graduation market cap is kept, with
           every later sighting at 60%+. PumpPortal's migration feed lists every graduation meanwhile (to check how
           many of the rule's graduates the scan missed)
  resolve  per coin: its graduation (PumpSwap pool), its 1-second candles from up to 30 min before it was first
           seen to 900 s after graduation (or ~2.6 h after first sight if it hasn't graduated), and for the coins
           the rule buys, the curve trades of its climb (the bot's small-buy check). Run it again later: coins
           not yet graduated, or without their full follow-up, are fetched again
  analyse  the rule on the candles, at the theoretical graduation price (410.9 SOL market cap): first second at
           85%+ (it must fall inside the watch), a look 15 s later, bought if at 85-97%, else a look every 60 s
           for up to 120 min, filled 7 s after the look (before graduation). Mayhem coins, other quotes and coins
           older than 12 h are left out; climbs averaging under 0.3 SOL a buy are skipped (when their climb was
           read). Graduates sell at 300 s after graduation; non-graduates are marked 30 min after the buy (or at
           the end of the data). Then: the graduation share of the buys with a Wilson 95% CI, the non-graduates'
           average, the graduates' trade (and October's narrower replay, research/holdout_check.rule_coins, on the
           same coins), the scan's coverage of the window's graduates, and the October sets' rough after-costs
           result (research/day_compare_study.py D) with the measured share and loss instead of 90% / -88%

All pump.fun requests share one rate limit (default 0.4/s; Retry-After honoured): other jobs use the same address.

  python research/nongrad_study.py watch --minutes 120 --out data/nongrad
  python research/nongrad_study.py resolve --out data/nongrad
  python research/nongrad_study.py analyse --out data/nongrad --sets data/cliff data/cliff_oct6 data/cliff_oct7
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
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from memebot.constants import PUMP_GRADUATION_MCAP_SOL  # noqa: E402
from memebot.data.pumpfun import PumpFunApi, PumpSwapApi  # noqa: E402
from memebot.strategy.boost import GRAD_PRICE_SOL, climb_features, sol_quoted, standard_curve  # noqa: E402
from memebot.utils.ratelimit import RateLimiter  # noqa: E402

SCAN_S = 5.0                     # the bot's scan interval
KEEP_FRAC, TRACK_FRAC = 0.80, 0.60   # coins kept (seen at 80%+), and their sightings kept from 60%
BUY, CAP = 0.85, 0.97            # the rule's buy level and cap
LOOK_S, RETRY_S, WAIT_S, FILL_S = 15.0, 60.0, 120 * 60.0, 7.0
SALE_S, MARK_S = 300.0, 1800.0   # graduates sell 300 s after graduation; non-graduates are marked 30 min after the buy
MAX_AGE_S = 12 * 3600.0          # BoostStrategyConfig.max_age_hours
MIN_CLIMB_BUY = 0.3              # BoostStrategyConfig.min_climb_avg_buy_sol
LEAD_S = 1800.0                  # candles from this long before the first sighting (to find the first 85% second)
FOLLOW_S = WAIT_S + FILL_S + MARK_S + 120.0   # a non-graduate's candles reach this long after its first sighting
AFTER_S = 900.0                  # graduates: candles to this long after graduation
CANDLE_PAGES = 15
COSTS, OLD_LOSS = (0.061, 0.046), -0.88
BOOT, SEED = 5000, 1


def _mayhem(c: dict) -> bool:
    return bool(c.get("mayhem_state") or c.get("is_mayhem_mode") or c.get("mayhem"))


def _append(path: Path, row: dict) -> None:
    with path.open("a") as f:
        f.write(json.dumps(row) + "\n")


def _read(path: Path) -> list[dict]:
    return [json.loads(x) for x in path.read_text().splitlines() if x.strip()] if path.exists() else []


def _apis(rate: float) -> tuple[PumpFunApi, PumpSwapApi]:
    """Both pump.fun clients behind one limiter, so the total stays at `rate` requests a second."""
    limiter = RateLimiter(rate)
    fe, sw = PumpFunApi(rate_per_s=rate), PumpSwapApi(rate_per_s=rate)
    fe.limiter = sw.limiter = limiter
    sw.max_retry_wait_s, sw.max_retries = 90.0, 6
    fe.max_retry_wait_s, fe.max_retries = 30.0, 2
    return fe, sw


# ----------------------------------------------------------------------------------------------------- watch

async def watch(out: Path, minutes: float, rate: float) -> None:
    from memebot.data.pumpportal import PumpMigration, PumpPortalStream

    fe, _sw = _apis(rate)
    await _sw.close()
    coins_f, sight_f, mig_f, meta_f = (out / "coins.jsonl", out / "sightings.jsonl", out / "migrations.jsonl",
                                       out / "watch.json")
    kept = {c["mint"] for c in _read(coins_f)}
    migs = {m["mint"] for m in _read(mig_f)}

    async def on_event(ev):
        if isinstance(ev, PumpMigration) and ev.mint not in migs:
            migs.add(ev.mint)
            _append(mig_f, {"mint": ev.mint, "ts": ev.ts, "seen": time.time()})

    stream = PumpPortalStream("wss://pumpportal.fun/api/data", new_tokens=False, migrations=True)
    task = asyncio.create_task(stream.run(on_event))
    start = time.time()
    end = start + minutes * 60
    meta = {"start": start, "end": end, "polls": 0, "ok": 0, "span_s": []}
    try:
        while time.time() < end:
            now = time.time()
            meta["polls"] += 1
            try:
                rows = await fe.recently_traded(100)
                meta["ok"] += 1
            except Exception as exc:
                print(f"{time.strftime('%H:%M:%S')} scan failed: {exc}", flush=True)
                rows = []
            lt = [r.get("last_trade_timestamp") or 0 for r in rows if r.get("last_trade_timestamp")]
            if lt:
                meta["span_s"].append(round((max(lt) - min(lt)) / 1000, 1))
            seen = []
            for c in rows:
                m = c.get("mint")
                if not m or not sol_quoted(c) or not standard_curve(c):
                    continue
                frac = float(c.get("market_cap") or 0) / PUMP_GRADUATION_MCAP_SOL
                if frac >= TRACK_FRAC:
                    seen.append([m, round(frac, 4), bool(c.get("complete"))])
                if frac >= KEEP_FRAC and m not in kept:
                    kept.add(m)
                    _append(coins_f, {"mint": m, "first_ts": now, "first_frac": frac, "symbol": c.get("symbol"),
                                      "created_ms": c.get("created_timestamp"), "quote_mint": c.get("quote_mint"),
                                      "mayhem": _mayhem(c), "mayhem_state": c.get("mayhem_state"),
                                      "v_sol": c.get("virtual_sol_reserves"), "v_tok": c.get("virtual_token_reserves"),
                                      "ath_usd": c.get("ath_market_cap"), "usd_mcap": c.get("usd_market_cap"),
                                      "program": c.get("program")})
                    print(f"{time.strftime('%H:%M:%S')} {(c.get('symbol') or m[:6])[:12]:<12} first seen at "
                          f"{frac:.0%} ({len(kept)} kept, {len(migs)} graduations)", flush=True)
            if seen:
                _append(sight_f, {"t": round(now, 2), "rows": seen})
            if meta["polls"] % 60 == 0:
                meta_f.write_text(json.dumps(meta))
            await asyncio.sleep(max(0.0, SCAN_S - (time.time() - now)))
    finally:
        meta["end"] = time.time()
        meta_f.write_text(json.dumps(meta))
        stream.stop()
        task.cancel()
        await fe.close()
    print(f"watched {(meta['end'] - start) / 60:.0f} min: {meta['ok']}/{meta['polls']} scans worked, {len(kept)} coins "
          f"seen at {KEEP_FRAC:.0%}+, {len(migs)} graduations", flush=True)


# --------------------------------------------------------------------------------------------------- resolve

async def fetch_candles(sw: PumpSwapApi, mint: str, t0: float, t1: float) -> list[list]:
    """1-second candles [[t, low, close, SOL volume], ...] from t0 to t1, only seconds that traded. The endpoint
    returns the newest `limit` candles before beforeTs (createdTs doesn't page): page backwards and dedupe."""
    seen, before = {}, int(t1)
    for _ in range(CANDLE_PAGES):
        page = await sw.get(f"/v2/coins/{mint}/candles", params={
            "interval": "1s", "currency": "SOL", "limit": 1000, "createdTs": int(t0 * 1000), "beforeTs": before})
        rows = []
        for x in page or []:
            try:
                rows.append([int(x["timestamp"]) / 1000, float(x["low"]), float(x["close"]), float(x.get("volume") or 0)])
            except (KeyError, TypeError, ValueError):
                continue
        seen.update((r[0], r) for r in rows)
        if len(rows) < 1000 or min(r[0] for r in rows) <= t0:
            break
        before = int(min(r[0] for r in rows))
    return sorted(r for r in seen.values() if r[0] <= t1)


def final(d: dict) -> bool:
    """Nothing left to learn by fetching this coin again."""
    if d.get("g"):
        return d["t1"] >= d["g"] + AFTER_S
    return d.get("fetched", 0) >= d["first_ts"] + FOLLOW_S


async def resolve(out: Path, rate: float) -> None:
    fe, sw = _apis(rate)
    folder = out / "coins"
    folder.mkdir(exist_ok=True)
    meta = json.loads((out / "watch.json").read_text())
    todo = [{**c, "source": "scan"} for c in _read(out / "coins.jsonl")]
    have = {c["mint"] for c in todo}
    todo += [{"mint": m["mint"], "first_ts": m["ts"], "source": "migration"} for m in _read(out / "migrations.jsonl")
             if m["mint"] not in have and meta["start"] <= m["ts"] <= meta["end"]]
    n = 0
    try:
        for c in todo:
            f = folder / f"{c['mint']}.json"
            old = json.loads(f.read_text()) if f.exists() else None
            if old is not None and final(old):
                continue
            now = time.time()
            try:
                g = await sw.graduated_at(c["mint"])
                rec = {}
                if c["source"] == "migration" or g is not None:
                    rec = await fe.coin(c["mint"]) or {}
                created = (c.get("created_ms") or rec.get("created_timestamp") or 0) / 1000 or None
                t_first = c["first_ts"]
                t0 = max(created or 0.0, t_first - LEAD_S)
                t1 = min(now, g + AFTER_S) if g else min(now, t_first + FOLLOW_S)
                cs = await fetch_candles(sw, c["mint"], t0, t1)
                d = {**c, "symbol": c.get("symbol") or rec.get("symbol"),
                     "created_ms": c.get("created_ms") or rec.get("created_timestamp"),
                     "quote_mint": c.get("quote_mint") if c["source"] == "scan" else rec.get("quote_mint"),
                     "mayhem": bool(c.get("mayhem")) or _mayhem(rec), "mayhem_state": c.get("mayhem_state") or rec.get("mayhem_state"),
                     "boost_mode": rec.get("boost_mode"), "standard": c["source"] == "scan" or standard_curve(rec),
                     "g": g, "t0": t0, "t1": t1, "fetched": now, "candles": cs}
                r = replay(d, meta["start"], meta["end"])
                if r.get("fill_ts"):     # the bot reads the climb's trades before buying (#203)
                    first = r["t85"] + 1.0
                    trades, complete = await sw.trades_before(c["mint"], first, 1)
                    feats = climb_features(trades)
                    if not feats.get("climb_seen") and not complete:
                        trades, _ = await sw.trades_before(c["mint"], first, 3)
                        feats = climb_features(trades)
                    d["climb"] = feats
                elif old and old.get("climb"):
                    d["climb"] = old["climb"]
            except Exception as exc:
                print(f"{c['mint'][:8]}: {exc}", flush=True)
                continue
            f.write_text(json.dumps(d))
            n += 1
            if n % 10 == 0:
                print(f"{n} coins fetched", flush=True)
    finally:
        await fe.close()
        await sw.close()
    left = sum(1 for c in todo if not (folder / f"{c['mint']}.json").exists()
               or not final(json.loads((folder / f"{c['mint']}.json").read_text())))
    print(f"{n} coins fetched; {left} of {len(todo)} still need a later run (not graduated yet and short of "
          f"{FOLLOW_S / 3600:.1f} h of follow-up, or not fetched)", flush=True)


# --------------------------------------------------------------------------------------------------- the rule

def replay(d: dict, start: float, end: float) -> dict:
    """The rule on one coin's 1-second candles at the theoretical graduation price. Returns why it did or didn't
    buy, and with a buy the fill and its outcome."""
    cs, g, gp = d["candles"], d.get("g"), GRAD_PRICE_SOL
    created = (d.get("created_ms") or 0) / 1000 or None
    out: dict = {"mint": d["mint"], "g": g, "source": d.get("source")}
    if not cs:
        return {**out, "why": "no candles"}
    ts = [c[0] for c in cs]

    def at(t):
        i = bisect.bisect_right(ts, t) - 1
        return cs[i][2] if i >= 0 else None
    curve = [c for c in cs if g is None or c[0] < g]
    t85 = next((c[0] for c in curve if c[2] >= BUY * gp), None)
    if t85 is None:
        return {**out, "why": "never at 85% on the curve"}
    out["t85"] = t85
    out["before_data"] = t85 == cs[0][0] and (created is None or cs[0][0] > created + 2)
    f60 = next((c[2] / gp for c in curve if c[2] >= TRACK_FRAC * gp), None)
    if not start <= t85 <= end:
        return {**out, "why": "first at 85% outside the watch"}
    if d.get("quote_mint") not in (None, "", "11111111111111111111111111111111",
                                   "So11111111111111111111111111111111111111112") or not d.get("standard", True):
        return {**out, "why": "not a standard SOL curve"}
    if d.get("mayhem") or (g and d.get("boost_mode") == "NONE"):
        return {**out, "why": "Mayhem (no buyback)"}
    if created and t85 - created > MAX_AGE_S:
        return {**out, "why": "older than 12 h"}
    if f60 is not None and f60 > CAP and cs[0][0] < t85 - 1:
        return {**out, "why": "first seen past 97%"}
    if g and created and g - created < 60:
        return {**out, "why": "one-buy launch"}
    look = t85 + LOOK_S
    while look <= t85 + WAIT_S:
        if g is not None and look + FILL_S >= g:
            return {**out, "why": "graduated before a buy"}
        if look + FILL_S > d["t1"]:
            return {**out, "why": "data ends before a buy", "pending": True}
        p = at(look) / gp
        if BUY <= p <= CAP:
            fill = at(look + FILL_S)
            out.update(why="bought", look_ts=look, fill_ts=look + FILL_S, fill=fill, level=fill / gp,
                       looks=int((look - t85 - LOOK_S) / RETRY_S) + 1)
            break
        look += RETRY_S
    else:
        return {**out, "why": "never at 85-97% at a look in 120 min"}
    if g is not None:
        out["grad_after_buy_s"] = g - out["fill_ts"]
        if d["t1"] < g + SALE_S:
            out["pending"] = True
            return out
        out["ret"] = at(g + SALE_S) / out["fill"] - 1
        # October's narrower replay (research/holdout_check.rule_coins): graduation price = the last curve close,
        # first 85% within the 90 s before graduation, no retries
        gpl = curve[-1][2]
        t85o = next((c[0] for c in curve if c[0] >= g - 90 and c[2] >= BUY * gpl), None)
        if t85o is not None and g - t85o >= LOOK_S + FILL_S:
            out["ret_oct"] = at(g + SALE_S) / at(t85o + LOOK_S + FILL_S) - 1
    else:
        # not graduated by the last fetch: marked 30 min after the buy (pending until the data reaches that far)
        out["follow_s"] = d["t1"] - out["fill_ts"]
        if d["t1"] < out["fill_ts"] + MARK_S:
            out["pending"] = True
        mark = min(out["fill_ts"] + MARK_S, d["t1"])
        out.update(ret=at(mark) / out["fill"] - 1, mark_s=mark - out["fill_ts"], ret_end=at(d["t1"]) / out["fill"] - 1,
                   low=min(c[1] for c in cs if out["fill_ts"] <= c[0] <= mark) / out["fill"] - 1
                   if any(out["fill_ts"] <= c[0] <= mark for c in cs) else None)
    climb = d.get("climb") or {}
    out["climb_avg_buy"] = climb.get("climb_avg_buy") if climb.get("climb_seen") else None
    out["small_climb"] = bool(climb.get("climb_seen") and climb.get("climb_avg_buy", 1e9) < MIN_CLIMB_BUY)
    return out


def scan_replay(sightings: list[dict], mint: str) -> float | None:
    """What the live bot would have done from its own scans (no on-chain reads for coins missing from the list):
    the time of its buy decision, or None. First scan at 85%+, a look at the first scan 15 s+ later, buy at
    85-97%, else again a minute later, for up to 120 min."""
    rows = [(s["t"], r[1], r[2]) for s in sightings for r in s["rows"] if r[0] == mint]
    first = next((t for t, f, _ in rows if f >= BUY), None)
    if first is None:
        return None
    due = first + LOOK_S
    for t, f, complete in rows:
        if t < due:
            continue
        if complete or t - first > WAIT_S:
            return None
        if BUY <= f <= CAP:
            return t
        while due <= t:
            due += RETRY_S
    return None


# --------------------------------------------------------------------------------------------------- analyse

def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return math.nan, math.nan
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (c - h) / d, (c + h) / d


def boot(xs: list[float], rng: random.Random) -> tuple[float, float]:
    if len(xs) < 2:
        return math.nan, math.nan
    v = sorted(st.mean(rng.choices(xs, k=len(xs))) for _ in range(BOOT))
    return v[int(0.05 * BOOT)], v[int(0.95 * BOOT) - 1]


def hm(t: float) -> str:
    return time.strftime("%H:%M", time.gmtime(t))


def split_line(label: str, buys: list[dict], rng: random.Random) -> str:
    done = [r for r in buys if not r.get("pending")]
    k = sum(1 for r in done if r["g"])
    if not done:
        return f"   {label}: no resolved buys ({len(buys)} bought, not resolved yet)"
    lo, hi = wilson(k, len(done))
    gr = [r["ret"] for r in done if r["g"]]
    ng = [r["ret"] for r in done if not r["g"]]
    blo, bhi = boot(gr, rng)
    return (f"   {label}: {len(done)} buys, {k} graduated, {len(done) - k} did not: graduation share {k / len(done):.1%} "
            f"[Wilson 95% {lo:.1%}, {hi:.1%}]"
            + (f"\n      graduates at 300 s: mean {st.mean(gr):+.1%} [90% {blo:+.1%}, {bhi:+.1%}], median {st.median(gr):+.1%}"
               if gr else "")
            + (f"\n      non-graduates marked 30 min after the buy: mean {st.mean(ng):+.1%}, median {st.median(ng):+.1%}; "
               f"at the end of their data (the bot holds up to 6 h): mean "
               f"{st.mean(r['ret_end'] for r in done if not r['g']):+.1%}" if ng else "")
            + f"\n      every buy, before costs: mean {st.mean(r['ret'] for r in done):+.1%}, median "
              f"{st.median(r['ret'] for r in done):+.1%}"
            + (f"\n      ({len(buys) - len(done)} more bought but not resolved yet)" if len(buys) > len(done) else ""))


def analyse(out: Path, sets: list[str]) -> None:
    meta = json.loads((out / "watch.json").read_text())
    start, end = meta["start"], meta["end"]
    sightings = _read(out / "sightings.jsonl")
    files = sorted((out / "coins").glob("*.json"))
    coins = [json.loads(f.read_text()) for f in files]
    rows = [replay(d, start, end) | {"symbol": d.get("symbol"), "fetched": d.get("fetched")} for d in coins]
    by_mint = {d["mint"]: d for d in coins}
    rng = random.Random(SEED)
    spans = sorted(meta.get("span_s") or [0])
    print(f"== the watch: {hm(start)}-{hm(end)} UTC {time.strftime('%Y-%m-%d', time.gmtime(start))} "
          f"({(end - start) / 60:.0f} min); {meta['ok']}/{meta['polls']} scans worked (each covered a median "
          f"{spans[len(spans) // 2]:.0f} s of trading); {len(_read(out / 'coins.jsonl'))} coins seen at {KEEP_FRAC:.0%}+, "
          f"{sum(start <= m['ts'] <= end for m in _read(out / 'migrations.jsonl'))} graduations on PumpPortal's feed; "
          f"{len(coins)} coins resolved (last fetch {hm(max((d['fetched'] for d in coins), default=start))} UTC)")
    with (out / "replay.jsonl").open("w") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")

    inside = [r for r in rows if r.get("t85") and start <= r["t85"] <= end]
    print(f"\n== coins at 85%+ of the graduation price on the curve, first inside the watch (1-second candles): "
          f"{len(inside)}")
    for src in ("scan", "migration"):
        sel = [r for r in inside if r["source"] == src]
        if sel:
            why: dict[str, list] = {}
            for r in sel:
                why.setdefault(r["why"], []).append(r)
            print(f"   {'seen by the scan at 80%+' if src == 'scan' else 'graduated, never seen by the scan at 80%+'}: "
                  f"{len(sel)} ({sum(1 for r in sel if r['g'])} graduated); "
                  + ", ".join(f"{w} {len(v)} ({sum(1 for r in v if r['g'])} graduated)" for w, v in why.items()))
    early = sum(1 for r in inside if r.get("before_data"))
    if early:
        print(f"   !! {early} coins were already at 85% at the start of their candles (first 85% second unknown)")

    buys = [r for r in inside if r["why"] == "bought"]
    scan_buys = [r for r in buys if r["source"] == "scan"]
    kept = [r for r in scan_buys if not r["small_climb"]]
    print("\n== the rule's buys (seen by the scan; replayed on the candles), graduates vs never-graduated")
    print(split_line("every buy", scan_buys, rng))
    print(split_line(f"after the small-buy skip (climb average under {MIN_CLIMB_BUY} SOL: "
                     f"{sum(r['small_climb'] for r in scan_buys)} skipped, "
                     f"{sum(r['climb_avg_buy'] is None for r in scan_buys)} without a readable climb, kept)", kept, rng))
    ng = [r for r in scan_buys if not r["g"] and not r.get("pending")]
    for r in sorted(ng, key=lambda r: r["fill_ts"]):
        print(f"      never graduated: {(r['symbol'] or r['mint'][:6])[:12]:<12} bought {hm(r['fill_ts'])} at "
              f"{r['level']:.0%} (look #{r['looks']}), {r['ret']:+.0%} after {r['mark_s'] / 60:.0f} min"
              + (f", lowest {r['low']:+.0%}" if r["low"] is not None else "")
              + f", still not graduated {r['follow_s'] / 60:.0f} min after the buy ({r['ret_end']:+.0%} then)"
              + (", small-buy climb" if r["small_climb"] else "")
              + (f", climb avg buy {r['climb_avg_buy']:.2f} SOL" if r["climb_avg_buy"] is not None else ""))
    late = [r for r in scan_buys if r["g"] and r.get("grad_after_buy_s", 0) > 600]
    if late:
        print(f"      graduated more than 10 min after the buy: " + ", ".join(
            f"{(r['symbol'] or r['mint'][:6])[:10]} {r['grad_after_buy_s'] / 60:.0f} min" for r in late))
    oct_ = [r["ret_oct"] for r in scan_buys if r["g"] and r.get("ret_oct") is not None]
    if oct_:
        print(f"   the same graduates by October's replay (holdout_check.rule_coins): {len(oct_)} coins, mean "
              f"{st.mean(oct_):+.1%}, median {st.median(oct_):+.1%}")

    # how many of the window's buyable graduates did the scan see at all
    g_buys = [r for r in buys if r["g"]]
    if g_buys:
        seen = sum(1 for r in g_buys if r["source"] == "scan")
        print(f"\n== the scan's coverage: of {len(g_buys)} graduates the rule buys on the candles, the scan saw "
              f"{seen} ({seen / len(g_buys):.0%}) at 80%+")
    # the live bot's own decisions from its scans, as a check on the candle replay
    live = {r["mint"]: scan_replay(sightings, r["mint"]) for r in inside if r["source"] == "scan"}
    lb = [m for m, t in live.items() if t is not None]
    both = sum(1 for r in scan_buys if live.get(r["mint"]) is not None)
    lg = sum(1 for m in lb if by_mint[m].get("g"))
    lo, hi = wilson(lg, len(lb))
    print(f"   the bot's decisions from the scans alone (first scan at 85%+, a look at the first scan 15 s later, "
          f"85-97% buys, else a minute later): {len(lb)} buys, {lg} graduated ({lg / max(1, len(lb)):.0%} "
          f"[{lo:.0%}, {hi:.0%}]); {both} of the candle replay's {len(scan_buys)} buys among them")

    # the October sets, with the measured share and loss in place of 90% / -88%
    done = [r for r in kept if not r.get("pending")]
    if not done:
        return
    k, n = sum(1 for r in done if r["g"]), len(done)
    share, (slo, shi) = k / n, wilson(k, n)
    ngr = [r["ret"] for r in done if not r["g"]]
    loss = st.mean(ngr) if ngr else None
    print(f"\n== D. the October sets after costs (research/day_compare_study.py D) with the measured share "
          f"{share:.1%} [{slo:.1%}, {shi:.1%}] (buys after the small-buy skip) and the non-graduates at "
          + (f"{loss:+.0%} (measured, {len(ngr)} coins) or " if loss is not None else "")
          + f"{OLD_LOSS:+.0%} (Jul-Sep): s x graduates' mean + (1 - s) x loss - round trip")
    from day_compare_study import load
    for s_ in load([Path(x) for x in sets]):
        xs = [r["sale"] - 1 for r in s_["rows"] if r["sale"] is not None]
        if len(xs) < 5:
            continue
        m = st.mean(xs)
        for L in ([loss] if loss is not None else []) + [OLD_LOSS]:
            cells = []
            for c in COSTS:
                net = lambda s: s * m + (1 - s) * L - c  # noqa: E731
                cells.append(f"at {c:.1%} costs {net(share):+.1%} [{net(slo):+.1%}, {net(shi):+.1%}], "
                             f"break-even {(c - L) / (m - L):.0%}")
            print(f"   {s_['name']:<12} mean {m:+.1%} ({len(xs)}), loss {L:+.0%}: " + "; ".join(cells))
    allr = [r["ret"] for r in done]
    print(f"   this watch's own buys, every buy after costs: mean {st.mean(allr) - COSTS[0]:+.1%} at {COSTS[0]:.1%}, "
          f"{st.mean(allr) - COSTS[1]:+.1%} at {COSTS[1]:.1%} (n = {n})")


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=("watch", "resolve", "analyse"))
    ap.add_argument("--out", default="data/nongrad")
    ap.add_argument("--minutes", type=float, default=120)
    ap.add_argument("--rate", type=float, default=0.4, help="pump.fun requests a second, all clients together")
    ap.add_argument("--sets", nargs="+", default=["data/cliff", "data/cliff_oct6", "data/cliff_oct7"])
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    if args.cmd == "watch":
        await watch(out, args.minutes, args.rate)
    elif args.cmd == "resolve":
        await resolve(out, args.rate)
    else:
        analyse(out, args.sets)


if __name__ == "__main__":
    asyncio.run(main())
