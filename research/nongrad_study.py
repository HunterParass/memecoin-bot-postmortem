"""Do the coins our BOOST rule buys graduate? October's graduation share, measured live (Oct 6).

Our October numbers (research/holdout_check.py, research/day_compare_study.py) come from 1-second candles of coins
that GRADUATED. The coins the rule buys that never graduate are missing from them, and they decide the result: on
Jul-Sep history they lost ~88% each, our late-September paper week had 90.5% of buys graduate, and on the bot's
real rule the October sets' graduates make +12.6% to +17.3% a trade (research/longwin_study.py), so after costs
the rule breaks even only if ~88-92% of its buys graduate. pump.fun's lists can't find yesterday's non-graduates (checked Oct 6: /coins sorts are
created_timestamp, market_cap, ath_market_cap, reply_count, last_reply, last_trade_timestamp; the newest-created
list stops at offset ~1,000 (70 coins a page), about 30 minutes of launches, and the market-cap / ATH sorts are all-time, topped by
months-old coins on other curves). So this watches forward instead, and replays the rule on what it saw:

  watch    the bot's scan (memebot.strategy.boost.BoostScanner's call): pump.fun's most recently traded curve
           coins every 5 s; every standard SOL curve coin seen at 80%+ of the graduation market cap is kept, with
           every later sighting at 60%+. PumpPortal's migration feed lists every graduation meanwhile (to check how
           many of the rule's graduates the scan missed)
  resolve  per coin: its graduation (PumpSwap pool), its 1-second candles from up to 30 min before it was first
           seen to 900 s after graduation (or ~4 h after first sight if it hasn't graduated), and for the coins
           the rule buys, the curve trades of its climb (the bot's small-buy check). Graduations the rule can't
           buy (Mayhem, one-buy launches) get no candles. Run it again later: coins not yet graduated, or without
           their full follow-up, are fetched again
  analyse  the bot's full rule on the candles (memebot/engine.py _boost_pending_check, as research/longwin_study.run
           V4), at the NOMINAL graduation price (410.9 SOL market cap) for graduates and non-graduates alike: the
           trigger is the first second at 60%+ (skipped if then past 97%, older than 12 h or 15%+ below its high);
           the first second at 85%+ (it must fall inside the watch) starts the look 15 s later, which buys only at
           85-97%, else it looks again every 60 s until graduation or 120 min after the trigger; the fill is 7 s
           after the look, on the curve. Mayhem coins, other quotes and one-buy launches are left out; climbs
           averaging under 0.3 SOL a buy are skipped (when their climb was read). A graduate sells 300 s after
           graduation; a buy still on the curve is sold by the time stop 120 min after the buy (also shown: its price
           30 min after the buy). Then: the graduation share of the buys with a Wilson 95% CI, the non-graduates'
           result, the graduates' trade, the scan's coverage of the watch's graduates, the bot's own scan-by-scan
           decisions as a check, and the rough after-costs result: share x graduates' mean + (1 - share) x loss -
           round trip, with the graduates' mean of the bot's rule on the October sets (research/longwin_study.py:
           +12.6% on 1-s sight, +17.3% on 5-s scans) and with this watch's own

All pump.fun requests share one rate limit (default 0.4/s; Retry-After honoured): other jobs use the same address.

Result (Oct 6; two watches, 15:01-16:35 and 21:45-22:45 UTC, 154 min; 709 of 980 scans answered, the rest refused
by pump.fun's shared rate limit): 51 coins first reached 85% of the nominal graduation price inside the watches and
the bot's rule bought 20 of them. 17 graduated while held, 3 did not: 85.0% [Wilson 95% 64.0%, 94.8%]. With the
small-buy skip (it dropped 6 buys, all graduates) 11 of 14: 78.6% [52.4%, 92.4%]. The 3: -92% and -90% (still on the
curve 4 h later) and -32% (sold by the time stop; it graduated 130 min after the buy): -71% on average (-83% 30 min
after the buy). The graduates made +30.6% a trade (median +8.8%; one +394%). The scan saw every one of the 18
graduates the rule buys. With the October graduates' +12.6% / +17.3% (research/longwin_study.py) the bar is 87-94%
graduating; at the measured share the rule loses ~8-15% a trade after costs (95% CI of the share: about -40% to
+5%). Below the bar, but 14-20 buys can't rule it out. 4 coins were still in their 120-min look window at the last
fetch (44-75 min without a look at 85-97%; in the first watch all 3 such coins were never bought).

Final (Oct 8 afternoon; twenty watches Oct 6-8, 144 coins, each coin counted once; research/ROUND3.md 20): as
configured 41 buys, 32 graduated, 78.0% [63-88%], about -4% a trade after 4.6% costs; without the small-buy skip 54
buys, 45 graduated, 83.3% [71-91%], about +7%; the skip dropped 13 coins and all 13 graduated (+47% a trade on
average). From the bot's own scans 49 buys, 44 graduated (90%). The 9 never-graduates: -67% at the time stop.

  python research/nongrad_study.py watch --minutes 120 --out data/nongrad
  python research/nongrad_study.py resolve --out data/nongrad          # again later for coins not yet final
  python research/nongrad_study.py analyse --out data/nongrad data/nongrad/watch2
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
SALE_S, MARK_S = 300.0, 1800.0   # graduates sell 300 s after graduation; non-graduates are also marked 30 min after the buy
MAX_AGE_S = 12 * 3600.0          # BoostStrategyConfig.max_age_hours
MAX_BELOW_PEAK = 0.15            # BoostStrategyConfig.max_below_peak_pct (at the trigger)
TIME_STOP_S = 120 * 60.0         # exit_overrides.boost time_stop_minutes: a buy still on the curve 2 h later is sold
MIN_CLIMB_BUY = 0.3              # BoostStrategyConfig.min_climb_avg_buy_sol
LEAD_S = 1800.0                  # candles from this long before the first sighting (to find the first 85% second)
FOLLOW_S = WAIT_S + FILL_S + TIME_STOP_S + 300.0   # a non-graduate's candles reach this long after its first sighting
AFTER_S = 900.0                  # graduates: candles to this long after graduation
CANDLE_PAGES = 15
COSTS, OLD_LOSS = (0.061, 0.046), -0.88
# the graduates' gross trade on the bot's full rule, October sets pooled (research/longwin_study.py, corrected Oct 6);
# both are the rule *without* the small-buy skip: with it, V4's graduates made +8.6% (research/skip_oct_study.py)
GRAD_MEANS = {"Oct sets, bot's rule on 1-s sight (longwin V4, 272)": 0.126,
              "Oct sets, bot's rule on 5-s scans (longwin V5, 252)": 0.173}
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
    meta, start, end = window(out)
    todo = [{**c, "source": "scan"} for c in _read(out / "coins.jsonl")]
    have = {c["mint"] for c in todo}
    todo += [{"mint": m["mint"], "first_ts": m["ts"], "source": "migration"} for m in _read(out / "migrations.jsonl")
             if m["mint"] not in have and start <= m["ts"] <= end]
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
                skip = c["source"] == "migration" and (
                    "Mayhem" if _mayhem(rec) or rec.get("boost_mode") == "NONE" else
                    "one-buy launch" if g and created and g - created < 60 else
                    "not a standard SOL curve" if not sol_quoted(rec) or not standard_curve(rec) else None)
                if skip:     # graduations the rule can't buy: no candles needed
                    f.write_text(json.dumps({**c, "symbol": rec.get("symbol"), "g": g, "t1": now + AFTER_S,
                                             "fetched": now, "skip": skip, "candles": []}))
                    continue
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
                r = replay(d, start, end)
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
    """The bot's rule (memebot/engine.py _boost_pending_check; as research/longwin_study.run V4) on one coin's
    1-second candles at the nominal graduation price: why it did or didn't buy, and with a buy the fill and the
    outcome (sale at g+300, or the time stop 120 min after the buy if still on the curve)."""
    cs, g, gp = d["candles"], d.get("g"), GRAD_PRICE_SOL
    created = (d.get("created_ms") or 0) / 1000 or None
    out: dict = {"mint": d["mint"], "g": g, "source": d.get("source")}
    if d.get("skip"):
        return {**out, "why": d["skip"]}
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
    if not start <= t85 <= end:
        return {**out, "why": "first at 85% outside the watch"}
    if d.get("quote_mint") not in (None, "", "11111111111111111111111111111111",
                                   "So11111111111111111111111111111111111111112") or not d.get("standard", True):
        return {**out, "why": "not a standard SOL curve"}
    if d.get("mayhem") or (g and d.get("boost_mode") == "NONE"):
        return {**out, "why": "Mayhem (no buyback)"}
    if g and created and g - created < 60:
        return {**out, "why": "one-buy launch"}
    # the trigger: first sight at 60%+ (judged once: past 97%, older than 12 h or 15%+ below its high is skipped)
    trig = next((c[0] for c in curve if c[2] >= TRACK_FRAC * gp), t85)
    out["trigger_before_data"] = trig == cs[0][0] and (created is None or cs[0][0] > created + 2)
    price, peak = at(trig), max(c[2] for c in cs if c[0] <= trig)
    if price > CAP * gp:
        return {**out, "why": "first seen past 97%"}
    if created and trig - created > MAX_AGE_S:
        return {**out, "why": "older than 12 h"}
    if peak > 0 and 1 - price / peak > MAX_BELOW_PEAK:
        return {**out, "why": "15%+ below its high at the trigger"}
    look = t85 + LOOK_S
    while True:
        if g is not None and look >= g:
            return {**out, "why": "graduated before a look in range"}
        if look > trig + WAIT_S:
            return {**out, "why": "never at 85-97% at a look within 120 min"}
        if look + FILL_S > d["t1"]:
            return {**out, "why": "data ends before a buy", "pending": True}
        if BUY * gp <= at(look) <= CAP * gp:
            break
        look += RETRY_S
    fill_t = look + FILL_S
    if g is not None and fill_t > g:
        return {**out, "why": "graduated before the fill"}
    fill = at(fill_t)
    out.update(why="bought", look_ts=look, fill_ts=fill_t, fill=fill, level=fill / gp,
               looks=int((look - t85 - LOOK_S) / RETRY_S) + 1)
    climb = d.get("climb") or {}
    out["climb_avg_buy"] = climb.get("climb_avg_buy") if climb.get("climb_seen") else None
    out["small_climb"] = bool(climb.get("climb_seen") and climb.get("climb_avg_buy", 1e9) < MIN_CLIMB_BUY)
    out["grad"] = bool(g and g <= fill_t + TIME_STOP_S)      # graduated while the bot still held it
    exit_t = g + SALE_S if out["grad"] else fill_t + TIME_STOP_S
    if g:
        out["grad_after_buy_s"] = g - fill_t
    if d["t1"] < exit_t:
        if out["grad"] or d["t1"] < fill_t + MARK_S:
            out["pending"] = True
            return out
        # still on the curve 30+ min after the buy, but the data stops before the time stop: valued at its end
        out["short"], exit_t = True, d["t1"]
    out["ret"] = at(exit_t) / fill - 1
    if not out["grad"]:
        mark = fill_t + MARK_S
        out.update(ret30=at(mark) / fill - 1, follow_s=d["t1"] - fill_t,
                   low=min((c[1] for c in cs if fill_t <= c[0] <= exit_t), default=fill) / fill - 1)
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


def window(out: Path) -> tuple[dict, float, float]:
    """A watch's metadata and its real start / end (the last scan that answered, if the watch was cut short)."""
    meta = json.loads((out / "watch.json").read_text())
    last = max((s["t"] for s in _read(out / "sightings.jsonl")), default=meta["end"])
    return meta, meta["start"], min(meta["end"], last + SCAN_S)


def split_line(label: str, buys: list[dict], rng: random.Random) -> str:
    done = [r for r in buys if not r.get("pending")]
    if not done:
        return f"   {label}: no resolved buys ({len(buys)} bought, not resolved yet)"
    k = sum(1 for r in done if r["grad"])
    lo, hi = wilson(k, len(done))
    gr = [r["ret"] for r in done if r["grad"]]
    ng = [r for r in done if not r["grad"]]
    blo, bhi = boot(gr, rng)
    return (f"   {label}: {len(done)} buys, {k} graduated, {len(done) - k} did not: graduation share {k / len(done):.1%} "
            f"[Wilson 95% {lo:.1%}, {hi:.1%}]"
            + (f"\n      graduates, sold 300 s after graduation: mean {st.mean(gr):+.1%} [bootstrap 90% {blo:+.1%}, "
               f"{bhi:+.1%}], median {st.median(gr):+.1%}" if gr else "")
            + (f"\n      non-graduates: at the bot's 120-min time stop mean {st.mean(r['ret'] for r in ng):+.1%} "
               f"(median {st.median(r['ret'] for r in ng):+.1%}); marked 30 min after the buy mean "
               f"{st.mean(r['ret30'] for r in ng):+.1%}" if ng else "")
            + f"\n      every buy, before costs: mean {st.mean(r['ret'] for r in done):+.1%}, median "
              f"{st.median(r['ret'] for r in done):+.1%}"
            + (f"\n      ({len(buys) - len(done)} more bought but not resolved yet)" if len(buys) > len(done) else ""))


def analyse(outs: list[Path]) -> None:
    rows, coins, rng = [], {}, random.Random(SEED)
    for out in outs:
        meta, start, end = window(out)
        sightings = _read(out / "sightings.jsonl")
        ds = [json.loads(f.read_text()) for f in sorted((out / "coins").glob("*.json"))]
        spans = sorted(meta.get("span_s") or [0])
        print(f"== watch {out}: {time.strftime('%Y-%m-%d', time.gmtime(start))} {hm(start)}-{hm(end)} UTC "
              f"({(end - start) / 60:.0f} min); {meta['ok']}/{meta['polls']} scans answered (each covered a median "
              f"{spans[len(spans) // 2]:.0f} s of trading); {len(_read(out / 'coins.jsonl'))} coins seen at "
              f"{KEEP_FRAC:.0%}+, {sum(start <= m['ts'] <= end for m in _read(out / 'migrations.jsonl'))} graduations "
              f"on PumpPortal's feed; {len(ds)} coins resolved (last fetch "
              f"{hm(max((d['fetched'] for d in ds), default=start))} UTC)")
        for d in ds:
            r = replay(d, start, end) | {"symbol": d.get("symbol"), "watch": str(out)}
            if r["source"] == "scan":
                r["live"] = scan_replay(sightings, d["mint"])
            rows.append(r)
            coins[d["mint"]] = d
    with (outs[0] / "replay.jsonl").open("w") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")

    inside = [r for r in rows if r.get("t85") and r["why"] != "first at 85% outside the watch"]
    # a coin seen in two watches is counted once, at its earliest 85% crossing: the later watch's candles start 30 min
    # before its own sighting and can miss the first crossing (SKY was "bought" in watch17 and again in watch20)
    first: dict[str, dict] = {}
    for r in sorted(inside, key=lambda r: r["t85"]):
        first.setdefault(r["mint"], r)
    if len(first) < len(inside):
        print(f"\n   ({len(inside) - len(first)} coins were in two watches; each is counted once, at its earliest crossing)")
    inside = sorted(first.values(), key=lambda r: r["t85"])
    print(f"\n== coins first at 85%+ of the nominal graduation price inside a watch (1-second candles): {len(inside)}")
    for src in ("scan", "migration"):
        sel = [r for r in inside if r["source"] == src]
        if sel:
            why: dict[str, list] = {}
            for r in sel:
                why.setdefault(r["why"], []).append(r)
            print(f"   {'seen by the scan at 80%+' if src == 'scan' else 'graduated in the watch, never seen by the scan at 80%+'}: "
                  f"{len(sel)} ({sum(1 for r in sel if r['g'])} graduated); "
                  + ", ".join(f"{w} {len(v)} ({sum(1 for r in v if r['g'])} graduated)" for w, v in why.items()))
    early = [r for r in inside if r.get("before_data") or r.get("trigger_before_data")]
    if early:
        print(f"   !! {len(early)} coins were already at 60%/85% when their candles start (trigger or first 85% not timed)")

    buys = [r for r in inside if r["why"] == "bought"]
    scan_buys = [r for r in buys if r["source"] == "scan"]
    kept = [r for r in scan_buys if not r["small_climb"]]
    print("\n== the bot's rule on the coins the scan saw (replayed on the candles): graduates vs never-graduated")
    print(split_line("every buy", scan_buys, rng))
    print(split_line(f"after the small-buy skip (climb average under {MIN_CLIMB_BUY} SOL: "
                     f"{sum(r['small_climb'] for r in scan_buys)} skipped; "
                     f"{sum(r['climb_avg_buy'] is None for r in scan_buys)} with no readable climb kept)", kept, rng))
    for r in sorted((r for r in scan_buys if not r.get("pending") and not r["grad"]), key=lambda r: r["fill_ts"]):
        print(f"      no graduation: {(r['symbol'] or r['mint'][:6])[:12]:<12} bought {hm(r['fill_ts'])} at "
              f"{r['level']:.0%} (look #{r['looks']}): {r['ret30']:+.0%} at 30 min, {r['ret']:+.0%} at the time stop, "
              f"lowest {r['low']:+.0%}" + (" (data ends before the time stop: valued at its end)" if r.get("short") else "")
              + (f"; graduated {r['grad_after_buy_s'] / 60:.0f} min after the buy" if r["g"] else
                                           f"; not graduated {r['follow_s'] / 3600:.1f} h after the buy")
              + (", small-buy climb" if r["small_climb"] else "")
              + (f", climb avg buy {r['climb_avg_buy']:.2f} SOL" if r["climb_avg_buy"] is not None else ""))
    late = [r for r in scan_buys if r["grad"] and r.get("grad_after_buy_s", 0) > 600]
    if late:
        print("      graduated 10+ min after the buy: " + ", ".join(
            f"{(r['symbol'] or r['mint'][:6])[:10]} {r['grad_after_buy_s'] / 60:.0f} min" for r in late))

    g_buys = [r for r in buys if r["g"]]
    if g_buys:
        seen = sum(1 for r in g_buys if r["source"] == "scan")
        print(f"\n== the scan's coverage: of {len(g_buys)} graduates of the watches the rule buys on the candles, the "
              f"scan saw {seen} ({seen / len(g_buys):.0%}) at 80%+")
    lb = [r for r in inside if r["source"] == "scan" and r.get("live") is not None]
    lg = sum(1 for r in lb if r["g"] and r["g"] <= r["live"] + FILL_S + TIME_STOP_S)
    lo, hi = wilson(lg, len(lb))
    print(f"   the bot's decisions from the scans alone (first scan at 85%+, a look at the first scan 15 s later, "
          f"85-97% buys, else a minute later; no trigger filters): {len(lb)} buys, {lg} graduated "
          f"({lg / max(1, len(lb)):.0%} [{lo:.0%}, {hi:.0%}]); "
          f"{sum(1 for r in scan_buys if r.get('live') is not None)} of the candle replay's {len(scan_buys)} buys among them")

    done = [r for r in kept if not r.get("pending")]
    if not done:
        return
    k, n = sum(1 for r in done if r["grad"]), len(done)
    share, (slo, shi) = k / n, wilson(k, n)
    ngr = [r["ret"] for r in done if not r["grad"]]
    loss = st.mean(ngr) if ngr else None
    print(f"\n== after costs: s x graduates' mean + (1 - s) x non-graduates' loss - round trip, with the measured share "
          f"{share:.1%} [{slo:.1%}, {shi:.1%}] (buys after the small-buy skip), the non-graduates at "
          + (f"{loss:+.0%} (measured, {len(ngr)} coins) or " if loss is not None else "")
          + f"{OLD_LOSS:+.0%} (Jul-Sep)")
    gr = [r["ret"] for r in done if r["grad"]]
    means = dict(GRAD_MEANS)
    if gr:
        means[f"this watch's graduates ({len(gr)})"] = st.mean(gr)
    for name, m in means.items():
        for L in ([loss] if loss is not None else []) + [OLD_LOSS]:
            cells = []
            for c in COSTS:
                net = lambda s_: s_ * m + (1 - s_) * L - c  # noqa: E731
                cells.append(f"{c:.1%} costs: {net(share):+.1%} [{net(slo):+.1%}, {net(shi):+.1%}], break-even "
                             f"{(c - L) / (m - L):.0%}")
            print(f"   graduates {m:+.1%} ({name}), loss {L:+.0%}: " + "; ".join(cells))
    allr = [r["ret"] for r in done]
    print(f"   the watch's own buys, every buy after costs: mean {st.mean(allr) - COSTS[0]:+.1%} at {COSTS[0]:.1%}, "
          f"{st.mean(allr) - COSTS[1]:+.1%} at {COSTS[1]:.1%} (n = {n})")


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=("watch", "resolve", "analyse"))
    ap.add_argument("--out", nargs="+", default=["data/nongrad"], help="analyse pools several watch folders")
    ap.add_argument("--minutes", type=float, default=120)
    ap.add_argument("--rate", type=float, default=0.4, help="pump.fun requests a second, all clients together")
    args = ap.parse_args()
    out = Path(args.out[0])
    out.mkdir(parents=True, exist_ok=True)
    if args.cmd == "watch":
        await watch(out, args.minutes, args.rate)
    elif args.cmd == "resolve":
        await resolve(out, args.rate)
    else:
        analyse([Path(x) for x in args.out])


if __name__ == "__main__":
    asyncio.run(main())
