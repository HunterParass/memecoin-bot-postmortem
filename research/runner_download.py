"""S24 for the runner study (research/runner_study.py): 24 h of prices for our own BOOST graduates (Oct 11).

S24 is the home PC's shadow book graduates that the rule bought (research/shadow_oct2.csv: bought_by_rule, closed,
graduated; Sept 25 - Oct 2, 153) and the live watches' graduates (research/stop_loss_study.watches() with grad,
Oct 6-8 and one Oct 11, 46). For each coin, from pump.fun's swap API (memebot's PumpSwapApi, as
research/market_map_study.py does):

  g            api.graduated_at(mint) (the PumpSwap pool's creation)
  min_candles  1-minute [t, close], SOL per token, g-120 s to g+24 h: /v2/coins/{mint}/candles interval 1m, paging
               backwards from beforeTs = g+24 h (the newest 1,000 come back; createdTs doesn't page), plus the last
               candle before g-120 so prices carry forward
  sec_candles  1-second [t, low, close] for every second that traded, g-60 s to g+900 s, plus the last traded second
               before g-60 s:
                 watch coins   reused from their watch file (data/nongrad/watch*/coins/<mint>.json `candles`)
                 shadow coins  pump.fun keeps 1-second candles for about a week (none for any coin graduated by
                               Oct 2 when fetched on Oct 11; the Oct 6 watch coins still have them), so they are
                               rebuilt from the coin's trades (/v2/coins/{mint}/trades, 100 a page, newest first):
                               close = the second's last trade in (slot, place) order, low = the lowest of the
                               second's trades and the previous second's close (pump.fun's own candles take one
                               of the second's trades as the close in no fixed order, so seconds with several
                               trades differ by their spread; --check). Every trade g-60..g+900 is ~50-60 pages a
                               coin (~12 h for 153 coins at 0.2/s; --full), so by default only the seconds the
                               baseline reads: one page ending at g, g+32 and g+302 (and at g+30 / g+300 when the
                               later page doesn't reach back): 100 trades, ~10-40 s of complete seconds, before
                               each anchor
  sec_spans    the [from, to] times whose every trade is in sec_candles (the first second of a span has the right
               close, its low may miss trades); between spans a shadow coin's series has gaps, where Path1s carries
               the last price forward, so its prices are right at g, g+30, g+32, g+300 and g+302 (what
               stop_loss_study.exit_of reads), not in between
  entry_frac   the entry price / GRAD_PRICE_SOL: the replay's fill (watch coins); the shadow book's buy_fill_frac
               where recorded (24 of 153), else null
  fetched      when the 1-minute prices were downloaded (a download short of g+24 h is not a coin that stopped)

One JSON per mint in data/runner/; a run skips what is done, so it resumes. Rate 0.2 requests/s (another
downloader shares the IP), Retry-After honoured up to 90 s. Pass 1 fetches g and the minutes for every coin, pass 2
the shadow coins' trades (3-5 pages a coin; --full: every trade, ~50-60 pages).

  python research/runner_download.py                # download (resumable), then the report
  python research/runner_download.py --report       # the report only
  python research/runner_download.py --check 6      # trades-built seconds vs pump.fun's 1-s candles, 6 watch coins

The report: unit checks (1-minute vs 1-second closes where both exist; the price at g against GRAD_PRICE_SOL), and,
descriptively, how often S24 coins ran after graduation + 300 s (the shadow book's sale) and the stories of the
shadow book's four biggest coins. No policy is tested here (runner_study.py does that).
"""

from __future__ import annotations

import argparse
import asyncio
import bisect
import csv
import json
import os
import statistics as st
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "research"))
import stop_loss_study as sl  # noqa: E402  (Path1s, exit_of, watches)
from memebot.data.pumpfun import PumpSwapApi  # noqa: E402
from memebot.execution.sandwich import parse_slot_index  # noqa: E402
from memebot.strategy.boost import GRAD_PRICE_SOL  # noqa: E402

OUT = ROOT / "data" / "runner"
SHADOW_CSV = ROOT / "research" / "shadow_oct2.csv"
REPLAY = ROOT / "data" / "nongrad" / "replay.jsonl"
DAY = 86400.0
MIN_BEFORE = 120.0
SEC_BEFORE, SEC_AFTER, SEC_SPLIT = 60.0, 900.0, 330.0
FRESH_1S = 6 * DAY              # pump.fun still has 1-second candles for coins graduated this recently
TRADE_PAGES = 80                # --full: per segment (8,000 trades)
ANCHORS = ((0, None), (32, 30), (302, 300))   # (a page of trades ending at g+a, and at g+b if it doesn't reach back)
BIG = {"8d5UvXa93ivPy82DuKBwLJ7hpdVsrUFsx4obwncDpump": "SI", "A71Uf3jwg57fNedSao9eFwm9eKSLYFbVJ85T4fuXpump": "cNFTs",
       "F1Zx9ye3wRxUmCVcbxgrW6raDh4F64zH25jQyW7Y1L1N": "ANTI", "4bAdGJBAnyAbtuDq27da1szAfYTtP8nSvPLtbRBLpump": "WLEE"}


# ---------------------------------------------------------------- the coins

def shadow_coins() -> list[dict]:
    out = []
    for r in csv.DictReader(SHADOW_CSV.open()):
        if r["bought_by_rule"] == "True" and r["closed"] == "True" and r["graduated"] == "True":
            out.append({"mint": r["mint"], "symbol": r["symbol"], "source": "shadow",
                        "entry_frac": float(r["buy_fill_frac"]) if r.get("buy_fill_frac") else None,
                        "fill_t": None, "shadow_ret_pct": float(r["ret_pct"]), "time_utc": r["time_utc"]})
    return out


def watch_coins() -> list[dict]:
    """stop_loss_study.watches()'s graduates, with their mints and watch files."""
    rows = [json.loads(x) for x in REPLAY.open()]
    first: dict[str, dict] = {}
    for r in sorted((r for r in rows if r.get("t85") and r.get("why") == "bought" and r.get("source") == "scan"
                     and not r.get("pending")), key=lambda r: r["t85"]):
        first.setdefault(r["mint"], r)
    out = []
    for r in first.values():
        f = ROOT / r["watch"] / "coins" / f"{r['mint']}.json"
        if not f.exists():
            continue
        d = json.loads(f.read_text())
        path = sl.Path1s([(c[0], c[1], c[2]) for c in d.get("candles") or []])
        _, p_exit, grad = sl.exit_of(path, d.get("g"), r["fill_ts"])
        if p_exit is None or not grad:
            continue
        out.append({"mint": r["mint"], "symbol": r.get("symbol"), "source": "watch",
                    "entry_frac": r["fill"] / GRAD_PRICE_SOL, "fill_t": r["fill_ts"], "shadow_ret_pct": None,
                    "watch_file": str(f.relative_to(ROOT)), "watch_g": d.get("g")})
    return out


def all_coins() -> list[dict]:
    sh, wa = shadow_coins(), watch_coins()
    ref = [t for t in sl.watches() if t["grad"]]         # the same 46 as the study's loader
    assert sorted(t["fill_t"] for t in ref) == sorted(c["fill_t"] for c in wa), "watch coins differ from watches()"
    dup = {c["mint"] for c in sh} & {c["mint"] for c in wa}
    return sh + [c for c in wa if c["mint"] not in dup]


# ---------------------------------------------------------------- download

def window(rows: list[list], start: float, end: float) -> list[list]:
    """Rows with start <= t <= end, plus the last row before start (so prices carry forward into the window)."""
    rows = sorted(rows)
    before = [r for r in rows if r[0] < start]
    return before[-1:] + [r for r in rows if start <= r[0] <= end]


async def minutes(api: PumpSwapApi, mint: str, g: float, now: float) -> list[list]:
    """market_map_study.download's request: 1-minute closes, paging backwards from g+24 h to g-120 s."""
    seen, before = {}, int(min(g + DAY, now))
    for _ in range(4):
        page = await api.get(f"/v2/coins/{mint}/candles", params={
            "interval": "1m", "currency": "SOL", "limit": 1000, "createdTs": int((g - MIN_BEFORE) * 1000),
            "beforeTs": before})
        page = [[int(x["timestamp"]) / 1000, float(x["close"])] for x in page or []]
        seen.update((t, [t, p]) for t, p in page)
        if len(page) < 1000 or min(t for t, _ in page) <= g - MIN_BEFORE:
            break
        before = int(min(t for t, _ in page))
    return window(list(seen.values()), g - MIN_BEFORE, g + DAY)


async def seconds_candles(api: PumpSwapApi, mint: str, g: float) -> list[list]:
    """boost_cliff_study.download's request: 1-second [t, low, close], paging backwards from g+900 s to g-60 s."""
    seen, before = {}, int(g + SEC_AFTER)
    for _ in range(4):
        page = await api.get(f"/v2/coins/{mint}/candles", params={
            "interval": "1s", "currency": "SOL", "limit": 1000, "createdTs": int((g - SEC_BEFORE) * 1000),
            "beforeTs": before})
        page = [[int(x["timestamp"]) / 1000, float(x["low"]), float(x["close"])] for x in page or []
                if x.get("low") is not None and x.get("close") is not None]
        seen.update((r[0], r) for r in page)
        if len(page) < 1000 or min(r[0] for r in page) <= g - SEC_BEFORE:
            break
        before = int(min(r[0] for r in page))
    return window(list(seen.values()), g - SEC_BEFORE, g + SEC_AFTER)


async def trades_back(api: PumpSwapApi, mint: str, since_s: float | None, before_s: float,
                      pages: int) -> tuple[dict, float | None]:
    """PumpSwapApi.trades_between's paging (100 a page, newest first, the cursor's time included), keeping each
    trade's (slot, place) and price: {(slot, place): (ts, price SOL per token)}, and the time from which every trade
    is in it (the oldest trade's second, whose close is right but whose low may miss trades; -inf at the coin's
    first trade; None if `pages` ran out before `since_s`). since_s None: one page."""
    cursor, out, covered = f"9999999999999999999999-{int(before_s * 1000)}", {}, None
    for _ in range(pages):
        d = await api.get(f"/v2/coins/{mint}/trades", params={"limit": 100, "cursor": cursor})
        rows = (d or {}).get("trades") or []
        for x in rows:
            try:
                key = parse_slot_index(x["slotIndexId"])
                ts = datetime.fromisoformat(x["timestamp"].replace("Z", "+00:00")).timestamp()
                p = float(x.get("priceSol") or 0)
            except (KeyError, TypeError, ValueError):
                continue
            if p > 0:
                out[key] = (ts, p)
        page = (d or {}).get("pagination") or {}
        oldest = min((ts for ts, _ in out.values()), default=None)
        if not rows or not page.get("hasMore"):
            covered = float("-inf") if d is not None else None
            break
        if since_s is None or (oldest is not None and oldest < since_s):
            covered = oldest
            break
        cursor = page["nextCursor"]
    return out, covered


def trades_to_seconds(trades: dict, spans: list[list]) -> list[list]:
    """[t, low, close] per traded second the way pump.fun's 1-s candles are built: close = the second's last trade,
    low = min(the second's trades, the previous second's close when that second is in the same covered span).
    pump.fun's own candles take one of the second's trades as the close in no fixed order (--check), so a second
    with several trades can differ from theirs by those trades' spread; the last trade in (slot, place) order is the
    price the second ended at."""
    last: dict[int, float] = {}
    low: dict[int, float] = {}
    for key in sorted(trades):
        ts, p = trades[key]
        s = int(ts)
        last[s] = p
        low[s] = min(low.get(s, p), p)
    out, prev = [], None
    for s in sorted(last):
        same = prev is not None and any(a <= prev[0] and s <= b for a, b in spans)
        out.append([float(s), min(low[s], prev[1]) if same else low[s], last[s]])
        prev = (s, last[s])
    return out


def merge(spans: list[list]) -> list[list]:
    out: list[list] = []
    for a, b in sorted(spans):
        if out and a <= out[-1][1] + 1:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return out


async def seconds_anchors(api: PumpSwapApi, mint: str, g: float) -> tuple[list[list], list[list]]:
    """The seconds the runner study's baseline reads (stop_loss_study.exit_of: the price at g+30, then g+32 or
    g+300): one page of trades ending at each anchor (g, g+32, g+302), and one ending at g+30 / g+300 if the
    later page doesn't reach back that far. Returns the rows and the spans they cover completely."""
    trades, spans = {}, []
    for a, need in ANCHORS:
        tr, cov = await trades_back(api, mint, None, g + a, 1)
        trades.update(tr)
        if cov is not None:
            spans.append([max(cov, g - SEC_BEFORE - 600), g + a])
        if need is not None and (cov is None or cov > g + need):
            tr, cov = await trades_back(api, mint, None, g + need, 1)
            trades.update(tr)
            if cov is not None:
                spans.append([max(cov, g - SEC_BEFORE - 600), g + need])
    spans = merge(spans)
    return trades_to_seconds(trades, spans), spans


async def seconds_full(api: PumpSwapApi, mint: str, g: float) -> tuple[list[list], list[list]]:
    """--full: every trade g-60 to g+900, in two segments (g+330 back to g-60, g+900 back to g+330) so a capped
    late segment can't cost the early one. ~50-60 pages a coin for busy graduations."""
    early, cov1 = await trades_back(api, mint, g - SEC_BEFORE, g + SEC_SPLIT, TRADE_PAGES)
    late, cov2 = await trades_back(api, mint, g + SEC_SPLIT, g + SEC_AFTER, TRADE_PAGES)
    spans = merge([[max(c, g - SEC_BEFORE - 600), e] for c, e in ((cov1, g + SEC_SPLIT), (cov2, g + SEC_AFTER))
                   if c is not None])
    return window(trades_to_seconds({**early, **late}, spans), g - SEC_BEFORE, g + SEC_AFTER), spans


def save(f: Path, d: dict) -> None:
    tmp = f.with_suffix(".tmp")
    tmp.write_text(json.dumps(d))
    os.replace(tmp, f)


async def download(coins: list[dict], rate: float, full: bool) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    api = PumpSwapApi(rate_per_s=rate)
    api.max_retry_wait_s, api.max_retries = 90.0, 8
    t0 = time.time()
    try:
        # pass 1: g and the 24 h of minutes (and the seconds where they are cheap)
        todo = [c for c in coins if not (OUT / f"{c['mint']}.json").exists()]
        print(f"pass 1: {len(todo)} of {len(coins)} coins to fetch", flush=True)
        for i, c in enumerate(todo, 1):
            f = OUT / f"{c['mint']}.json"
            now = time.time()
            try:
                g = await api.graduated_at(c["mint"])
                if g is None:
                    print(f"{c['symbol']} {c['mint'][:8]}: pump.fun has no pool (not graduated?)", flush=True)
                    continue
                if g > now - DAY:
                    print(f"{c['symbol']} {c['mint'][:8]}: graduated under 24 h ago, later", flush=True)
                    continue
                mins = await minutes(api, c["mint"], g, now)
                sec, src, spans = None, None, None
                if c["source"] == "watch":
                    wd = json.loads((ROOT / c["watch_file"]).read_text())
                    sec = window([[r[0], r[1], r[2]] for r in wd.get("candles") or []], g - SEC_BEFORE, g + SEC_AFTER)
                    src = "watch file (pump.fun 1-s candles)"
                    spans = [[max(wd.get("t0", g - SEC_BEFORE), g - SEC_BEFORE), min(wd.get("t1", g), g + SEC_AFTER)]]
                elif g > now - FRESH_1S:
                    sec, src = await seconds_candles(api, c["mint"], g), "pump.fun 1-s candles"
                    spans = [[g - SEC_BEFORE, g + SEC_AFTER]] if sec else None
            except Exception as exc:                # retried on the next run
                print(f"{c['symbol']} {c['mint'][:8]}: {exc}", flush=True)
                continue
            save(f, {**c, "g": g, "fetched": now, "sec_source": src, "sec_spans": spans, "sec_candles": sec,
                     "min_candles": mins})
            if i % 20 == 0:
                print(f"pass 1: {i}/{len(todo)}, {time.time() - t0:.0f} s", flush=True)
        # pass 2: the shadow coins' seconds from their trades (the coins with a recorded entry first, then the big four)
        todo = []
        for c in coins:
            f = OUT / f"{c['mint']}.json"
            if f.exists() and json.loads(f.read_text()).get("sec_candles") is None:
                todo.append(c)
        todo.sort(key=lambda c: (c["entry_frac"] is None, c["mint"] not in BIG))
        print(f"pass 2: {len(todo)} coins' trades ({'every trade g-60..g+900' if full else 'pages at the anchors'})",
              flush=True)
        for i, c in enumerate(todo, 1):
            f = OUT / f"{c['mint']}.json"
            d = json.loads(f.read_text())
            t1 = time.time()
            try:
                sec, spans = await (seconds_full if full else seconds_anchors)(api, c["mint"], d["g"])
            except Exception as exc:
                print(f"{c['symbol']} {c['mint'][:8]}: {exc}", flush=True)
                continue
            d.update(sec_source="trades, every one g-60..g+900" if full else "trades, pages ending at the anchors",
                     sec_spans=spans, sec_candles=sec)
            save(f, d)
            if i % 10 == 0 or full:
                print(f"pass 2: {i}/{len(todo)} {c['symbol'][:10]:<10} {len(sec):4d} s, spans "
                      f"{[[round(a - d['g']), round(b - d['g'])] for a, b in spans]}, "
                      f"{time.time() - t1:.0f} s (total {(time.time() - t0) / 60:.0f} min)", flush=True)
    finally:
        await api.close()


async def check(n: int, rate: float, full: bool) -> None:
    """Rebuild the seconds of `n` watch coins from their trades and compare with pump.fun's 1-s candles (the watch
    files), second by second: the method check for the shadow coins' seconds."""
    api = PumpSwapApi(rate_per_s=rate)
    api.max_retry_wait_s, api.max_retries = 90.0, 8
    coins = []
    for c in watch_coins():
        d = json.loads((ROOT / c["watch_file"]).read_text())
        g = d["g"]
        inside = [r for r in d["candles"] if g - SEC_BEFORE <= r[0] <= g + SEC_AFTER]
        coins.append((len(inside), c, d))
    coins.sort(key=lambda x: x[0])
    try:
        for k, c, d in coins[len(coins) // (2 * n)::max(1, len(coins) // n)][:n]:
            g = d["g"]
            rows, spans = await (seconds_full if full else seconds_anchors)(api, c["mint"], g)
            ref = {r[0]: r for r in d["candles"]}
            both = [(r, ref[r[0]]) for r in rows if r[0] in ref and g - SEC_BEFORE <= r[0] <= g + SEC_AFTER]
            close = sorted(a[2] / b[2] for a, b in both)
            low_eq = sum(abs(a[1] / b[1] - 1) < 1e-6 for a, b in both)
            mine = sum(1 for r in rows if g - SEC_BEFORE <= r[0] <= g + SEC_AFTER)
            mp = sl.Path1s([(r[0], r[1], r[2]) for r in rows])
            rp = sl.Path1s([(r[0], r[1], r[2]) for r in d["candles"]])
            anchors = " ".join(f"g+{a}: {mp.at(g + a) / rp.at(g + a):.3f}" for a in (0, 30, 32, 300, 302))
            print(f"{c['symbol']}: {k} seconds in pump.fun's candles g-60..g+900, {mine} from trades (spans "
                  f"{[[round(a - g), round(b - g)] for a, b in spans]}), {len(both)} in both: close equal "
                  f"{sum(abs(x - 1) < 1e-6 for x in close)}, within 1% {sum(abs(x - 1) < 0.01 for x in close)}, "
                  f"median {st.median(close):.4f}; low equal {low_eq}; price ours/theirs at {anchors}", flush=True)
    finally:
        await api.close()


# ---------------------------------------------------------------- report

class Minutes:
    """market_map_study's convention: the price at t is the close of the last 1-minute candle starting at or
    before t."""

    def __init__(self, rows):
        self.ts = [r[0] for r in rows]
        self.px = [r[1] for r in rows]

    def at(self, t):
        i = bisect.bisect_right(self.ts, t) - 1
        return self.px[i] if i >= 0 else None

    def best(self, a, b):
        xs = [(p, t) for t, p in zip(self.ts, self.px) if a <= t <= b]
        return max(xs) if xs else (None, None)


def share(xs, k):
    return f"{sum(x >= k for x in xs) / len(xs):4.0%}" if xs else "  - "


def hm(s):
    return f"{s / 60:.1f} min" if s < 3600 else f"{s / 3600:.1f} h"


def report() -> None:
    files = [json.loads(f.read_text()) for f in sorted(OUT.glob("*.json"))]
    coins = all_coins()
    have = {d["mint"] for d in files}
    n_sh = sum(c["source"] == "shadow" for c in coins)
    print(f"== data/runner: {len(files)} of {len(coins)} S24 coins saved ({n_sh} shadow, {len(coins) - n_sh} watch)")
    missing = [c for c in coins if c["mint"] not in have]
    if missing:
        print(f"   not saved ({len(missing)}): {', '.join(c['symbol'] + ' ' + c['mint'][:6] for c in missing[:12])}"
              + (" ..." if len(missing) > 12 else ""))
    srcs = {}
    for d in files:
        k = d.get("sec_source") or "none yet"
        srcs[k] = srcs.get(k, 0) + 1
    print(f"   1-second source: {srcs}; "
          f"with an entry_frac: {sum(d.get('entry_frac') is not None for d in files)}; "
          f"downloaded before g+24 h: {sum(d['fetched'] < d['g'] + DAY for d in files)}")
    dg = [abs(d["g"] - d["watch_g"]) for d in files if d.get("watch_g")]
    if dg:
        print(f"   watch coins: API g vs the watch file's g, max difference {max(dg):.0f} s")

    # unit checks
    ratio_1m1s, at_g, at_g0, at_g1m, by_src = {}, [], [], [], {}
    for d in files:
        m = Minutes(d["min_candles"])
        sec = d.get("sec_candles") or []
        if sec:
            p = sl.Path1s([(r[0], r[1], r[2]) for r in sec])
            if p.at(d["g"] - 1):
                at_g.append(p.at(d["g"] - 1) / GRAD_PRICE_SOL)
                at_g0.append(p.at(d["g"]) / GRAD_PRICE_SOL)
                by_src.setdefault(d["source"], []).append(at_g[-1])
            for t, c in zip(m.ts, m.px):
                # the minute's last trade is known if a covered span holds its end and a trade inside the minute
                for a, b in d.get("sec_spans") or []:
                    if a <= t + 59 <= b:
                        inside = [r for r in sec if max(a, t) <= r[0] <= t + 59]
                        if inside:
                            ratio_1m1s.setdefault(d["source"], []).append(c / inside[-1][2])
        curve = [p for t, p in zip(m.ts, m.px) if t + 60 <= d["g"]]
        if curve:
            at_g1m.append(curve[-1] / GRAD_PRICE_SOL)
    print("\n== units: a minute's 1-minute close / its last 1-second close, minutes whose end the 1-second data covers")
    for src, r in sorted(ratio_1m1s.items()):
        r = sorted(r)
        print(f"   {src}: {len(r)} minutes, median {st.median(r):.4f}, 5-95% {r[len(r) // 20]:.3f}-"
              f"{r[-1 - len(r) // 20]:.3f}, within 1% {sum(abs(x - 1) < 0.01 for x in r) / len(r):.0%}, within 5% "
              f"{sum(abs(x - 1) < 0.05 for x in r) / len(r):.0%}")
    if at_g:
        print(f"   the price at graduation (the last 1-second close before g's second: the curve's end; g's own "
              f"second already has pool trades) / GRAD_PRICE_SOL ({GRAD_PRICE_SOL:.4g}): median "
              f"{st.median(at_g):.3f} over {len(at_g)} coins (quartiles {sorted(at_g)[len(at_g) // 4]:.3f}-"
              f"{sorted(at_g)[3 * len(at_g) // 4]:.3f}"
              f"; {', '.join(f'{k} {st.median(v):.3f}' for k, v in sorted(by_src.items()))}); with g's own second "
              f"{st.median(at_g0):.3f}; the close of the last 1-minute candle ending by g: median "
              f"{st.median(at_g1m):.3f}")

    # descriptive: after the 300 s sale
    print("\n== after graduation + 300 s (p300 = the 1-second close at g+300; 1-minute closes after it)")
    rows = []
    for d in files:
        m = Minutes(d["min_candles"])
        sec = d.get("sec_candles")
        p300 = (sl.Path1s([(r[0], r[1], r[2]) for r in sec]).at(d["g"] + 300) if sec else None) or None
        if p300 is None:
            continue
        end = min(d["g"] + DAY, d["fetched"])
        best, _ = m.best(d["g"] + 300, end)
        row = {"src": d["source"], "best": (best or p300) / p300}
        for h in (3600, 6 * 3600, DAY):
            if d["g"] + h <= d["fetched"]:
                row[h] = m.at(d["g"] + h) / p300
        rows.append(row)
    print(f"   {'set':<8}{'coins':>6} | best close in 24 h >= 2x / 3x / 10x p300 | close at 1 h >= 1/2/3x | "
          f"at 6 h >= 1/2/3x | at 24 h >= 1/2/3x")
    for name, sel in (("shadow", "shadow"), ("watch", "watch"), ("S24", None)):
        rs = [r for r in rows if sel is None or r["src"] == sel]
        if not rs:
            continue
        b = [r["best"] for r in rs]
        cells = []
        for h in (3600, 6 * 3600, DAY):
            xs = [r[h] for r in rs if h in r]
            cells.append(" / ".join(share(xs, k) for k in (1, 2, 3)))
        print(f"   {name:<8}{len(rs):>6} | {' / '.join(share(b, k) for k in (2, 3, 10)):>30}          | "
              + " | ".join(cells))

    # the four biggest shadow coins
    print("\n== the shadow book's four biggest coins, prices x GRAD_PRICE_SOL (1-minute closes unless marked 1-s)")
    for mint, sym in BIG.items():
        d = next((x for x in files if x["mint"] == mint), None)
        if d is None:
            print(f"   {sym}: not downloaded")
            continue
        g, m = d["g"], Minutes(d["min_candles"])
        sec = d.get("sec_candles")
        p = sl.Path1s([(r[0], r[1], r[2]) for r in sec]) if sec else None

        def x(v):
            return f"{v / GRAD_PRICE_SOL:.2f}x" if v else "-"
        b_all, t_all = m.best(g - 60, g + DAY)
        b_after, t_after = m.best(g + 300, g + DAY)
        path = ", ".join(f"{(t + 60 - g) / 60:.1f} {x(c)}" for t, c in zip(m.ts, m.px) if g - 60 <= t < g + 900)
        print(f"   {sym} ({time.strftime('%m-%d %H:%M', time.gmtime(g))} UTC), shadow {d['shadow_ret_pct']:+.0f}% at "
              f"the 300 s sale: 1-s at g {x(p.at(g - 1) if p else None)}, g+30 {x(p.at(g + 30) if p else None)}, "
              f"g+300 {x(p.at(g + 300) if p else None)}")
        print(f"      best 1-minute close in 24 h {x(b_all)} (the minute ending g+{hm(t_all + 60 - g)}); best of the "
              f"minutes starting after g+300 {x(b_after)}{f' (ending g+{hm(t_after + 60 - g)})' if t_after else ''}; "
              f"at 1 h {x(m.at(g + 3600))}, 6 h {x(m.at(g + 6 * 3600))}, 24 h {x(m.at(g + DAY))}")
        print(f"      minute closes to g+15 min (by the minute's end, min after g): {path}")


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--rate", type=float, default=0.2)
    ap.add_argument("--report", action="store_true", help="the report only, no download")
    ap.add_argument("--check", type=int, default=0,
                    help="compare trades-built seconds with 1-s candles on n watch coins")
    ap.add_argument("--full", action="store_true", help="every trade g-60..g+900 for the shadow coins (~12 h at 0.2/s)")
    args = ap.parse_args()
    os.chdir(ROOT)                        # stop_loss_study.watches() reads relative paths
    if args.check:
        await check(args.check, args.rate, args.full)
        return
    if not args.report:
        await download(all_coins(), args.rate, args.full)
    report()


if __name__ == "__main__":
    asyncio.run(main())
