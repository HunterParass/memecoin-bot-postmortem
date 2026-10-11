"""S24 for the runner study (research/runner_study.py): 24 h of prices for our own BOOST graduates (Oct 11).

S24 is the home PC's shadow book graduates that the rule bought (research/shadow_oct2.csv: bought_by_rule, closed,
graduated; Sept 25 - Oct 2, 153) and the live watches' graduates (research/stop_loss_study.watches() with grad,
Oct 6-8, 46). For each coin, from pump.fun's swap API (memebot's PumpSwapApi, as research/market_map_study.py does):

  g            api.graduated_at(mint) (the PumpSwap pool's creation)
  min_candles  1-minute [t, close], SOL per token, g-120 s to g+24 h: /v2/coins/{mint}/candles interval 1m, paging
               backwards from beforeTs = g+24 h (the newest 1,000 come back; createdTs doesn't page), plus the last
               candle before g-120 so prices carry forward
  sec_candles  1-second [t, low, close] for every second that traded, g-60 s to g+900 s, plus the last traded second
               before g-60 s:
                 watch coins   reused from their watch file (data/nongrad/watch*/coins/<mint>.json `candles`)
                 shadow coins  pump.fun keeps 1-second candles for about a week (none for any coin graduated by
                               Oct 2 when fetched on Oct 11), so they are rebuilt from the coin's trades
                               (/v2/coins/{mint}/trades, 100 a page, backwards from g+900 and from g+330): close =
                               the last trade of the second in (slot, place) order, low = the lowest of the
                               second's trades and the previous second's close, which is how pump.fun builds its
                               1-second candles (--check compares the two on watch coins); a coin graduated
                               within 6 days gets the 1-second candles themselves
  entry_frac   the entry price / GRAD_PRICE_SOL: the replay's fill (watch coins); the shadow book's buy_fill_frac
               where recorded (24 of 153), else null
  fetched      when the 1-minute prices were downloaded (a download short of g+24 h is not a coin that stopped)

One JSON per mint in data/runner/; a run skips what is done, so it resumes. Rate 0.2 requests/s (another
downloader shares the IP), Retry-After honoured up to 90 s. Pass 1 fetches g and the minutes for every coin, pass 2
the shadow coins' trades (the long part: ~10-40 pages a coin).

  python research/runner_download.py                # download (resumable), then the report
  python research/runner_download.py --report       # the report only
  python research/runner_download.py --check 2      # trades-built seconds vs pump.fun's 1-s candles, 2 watch coins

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
TRADE_PAGES = 80                # per segment (8,000 trades)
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


async def trades_back(api: PumpSwapApi, mint: str, since_s: float, before_s: float, pages: int) -> tuple[dict, bool]:
    """PumpSwapApi.trades_between's paging, keeping each trade's (slot, place) and price:
    {(slot, place): (ts, price SOL per token)}, plus whether the pages reached `since_s`."""
    cursor, out, complete = f"9999999999999999999999-{int(before_s * 1000)}", {}, False
    for _ in range(pages):
        d = await api.get(f"/v2/coins/{mint}/trades", params={"limit": 100, "cursor": cursor})
        rows = (d or {}).get("trades") or []
        oldest = None
        for x in rows:
            try:
                key = parse_slot_index(x["slotIndexId"])
                ts = datetime.fromisoformat(x["timestamp"].replace("Z", "+00:00")).timestamp()
                p = float(x.get("priceSol") or 0)
            except (KeyError, TypeError, ValueError):
                continue
            oldest = ts if oldest is None else min(oldest, ts)
            if p > 0:
                out[key] = (ts, p)
        page = (d or {}).get("pagination") or {}
        if not rows or not page.get("hasMore"):
            complete = d is not None
            break
        if oldest is not None and oldest < since_s:
            complete = True
            break
        cursor = page["nextCursor"]
    return out, complete


def trades_to_seconds(trades: dict) -> list[list]:
    """[t, low, close] per traded second the way pump.fun's 1-s candles are built: close = the second's last trade
    (slot, place order), low = min(the second's trades, the previous second's close)."""
    last: dict[int, float] = {}
    low: dict[int, float] = {}
    for key in sorted(trades):
        ts, p = trades[key]
        s = int(ts)
        last[s] = p
        low[s] = min(low.get(s, p), p)
    out, prev = [], None
    for s in sorted(last):
        out.append([float(s), min(low[s], prev) if prev is not None else low[s], last[s]])
        prev = last[s]
    return out


async def seconds_from_trades(api: PumpSwapApi, mint: str, g: float) -> tuple[list[list], bool, float | None]:
    """Two segments (g+330 back to g-60, g+900 back to g+330) so a capped late segment can't cost the early one."""
    early, ok1 = await trades_back(api, mint, g - SEC_BEFORE, g + SEC_SPLIT + 1, TRADE_PAGES)
    late, ok2 = await trades_back(api, mint, g + SEC_SPLIT, g + SEC_AFTER + 1, TRADE_PAGES)
    rows = trades_to_seconds({**early, **late})
    first = min((ts for ts, _ in early.values()), default=None)
    return window(rows, g - SEC_BEFORE, g + SEC_AFTER), ok1 and ok2, first


def save(f: Path, d: dict) -> None:
    tmp = f.with_suffix(".tmp")
    tmp.write_text(json.dumps(d))
    os.replace(tmp, f)


async def download(coins: list[dict], rate: float) -> None:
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
                sec, src, complete, sec_from = None, None, None, None
                if c["source"] == "watch":
                    wd = json.loads((ROOT / c["watch_file"]).read_text())
                    sec = window([[r[0], r[1], r[2]] for r in wd.get("candles") or []], g - SEC_BEFORE, g + SEC_AFTER)
                    src, complete = "watch file", wd.get("t0", g) <= g - SEC_BEFORE and wd.get("t1", 0) >= g + SEC_AFTER
                elif g > now - FRESH_1S:
                    sec, src = await seconds_candles(api, c["mint"], g), "1s candles"
                    complete = bool(sec)
            except Exception as exc:                # retried on the next run
                print(f"{c['symbol']} {c['mint'][:8]}: {exc}", flush=True)
                continue
            save(f, {**c, "g": g, "fetched": now, "sec_source": src, "sec_complete": complete,
                     "sec_from": sec_from, "sec_candles": sec, "min_candles": mins})
            if i % 20 == 0:
                print(f"pass 1: {i}/{len(todo)}, {time.time() - t0:.0f} s", flush=True)
        # pass 2: the shadow coins' seconds from their trades (the coins with a recorded entry first, then the big four)
        todo = []
        for c in coins:
            f = OUT / f"{c['mint']}.json"
            if f.exists() and json.loads(f.read_text()).get("sec_candles") is None:
                todo.append(c)
        todo.sort(key=lambda c: (c["entry_frac"] is None, c["mint"] not in BIG))
        print(f"pass 2: {len(todo)} coins' trades", flush=True)
        for i, c in enumerate(todo, 1):
            f = OUT / f"{c['mint']}.json"
            d = json.loads(f.read_text())
            t1 = time.time()
            try:
                sec, complete, first = await seconds_from_trades(api, c["mint"], d["g"])
            except Exception as exc:
                print(f"{c['symbol']} {c['mint'][:8]}: {exc}", flush=True)
                continue
            d.update(sec_source="trades", sec_complete=complete, sec_from=first, sec_candles=sec)
            save(f, d)
            print(f"pass 2: {i}/{len(todo)} {c['symbol'][:10]:<10} {len(sec):4d} s, complete {complete}, "
                  f"{time.time() - t1:.0f} s (total {(time.time() - t0) / 60:.0f} min)", flush=True)
    finally:
        await api.close()


async def check(n: int, rate: float) -> None:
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
        for k, c, d in coins[len(coins) // 3: len(coins) // 3 + n]:
            g = d["g"]
            rows, complete, _ = await seconds_from_trades(api, c["mint"], g)
            ref = {r[0]: r for r in d["candles"]}
            both = [(r, ref[r[0]]) for r in rows if r[0] in ref and g - SEC_BEFORE <= r[0] <= g + SEC_AFTER]
            close_eq = sum(abs(a[2] / b[2] - 1) < 1e-6 for a, b in both)
            low_eq = sum(abs(a[1] / b[1] - 1) < 1e-6 for a, b in both)
            mine = sum(1 for r in rows if g - SEC_BEFORE <= r[0] <= g + SEC_AFTER)
            print(f"{c['symbol']}: {k} seconds in pump.fun's candles, {mine} from trades (complete {complete}), "
                  f"{len(both)} in both: close equal {close_eq}, low equal {low_eq}", flush=True)
    finally:
        await api.close()


# ---------------------------------------------------------------- report

class Minutes:
    """market_map_study's convention: the price at t is the close of the last 1-minute candle starting at or before t."""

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
    return f"{s / 60:.0f} min" if s < 3600 else f"{s / 3600:.1f} h"


def report() -> None:
    files = [json.loads(f.read_text()) for f in sorted(OUT.glob("*.json"))]
    coins = all_coins()
    have = {d["mint"] for d in files}
    print(f"== data/runner: {len(files)} of {len(coins)} S24 coins saved ({sum(c['source'] == 'shadow' for c in coins)} "
          f"shadow, {sum(c['source'] == 'watch' for c in coins)} watch)")
    missing = [c for c in coins if c["mint"] not in have]
    if missing:
        print(f"   not saved: {', '.join(c['symbol'] + ' ' + c['mint'][:6] for c in missing)}")
    srcs = {}
    for d in files:
        k = d.get("sec_source") or "none yet"
        srcs[k] = srcs.get(k, 0) + 1
    print(f"   1-second source: {srcs}; seconds incomplete: "
          f"{sum(1 for d in files if d.get('sec_candles') is not None and not d.get('sec_complete'))}; "
          f"with an entry_frac: {sum(d.get('entry_frac') is not None for d in files)}; "
          f"downloaded before g+24 h: {sum(d['fetched'] < d['g'] + DAY for d in files)}")
    dg = [abs(d["g"] - d["watch_g"]) for d in files if d.get("watch_g")]
    if dg:
        print(f"   watch coins: API g vs the watch file's g, max difference {max(dg):.0f} s")

    # unit checks
    ratio_1m1s, at_g, at_g1m = [], [], []
    for d in files:
        m = Minutes(d["min_candles"])
        sec = d.get("sec_candles") or []
        if sec:
            p = sl.Path1s([(r[0], r[1], r[2]) for r in sec])
            if p.at(d["g"]):
                at_g.append(p.at(d["g"]) / GRAD_PRICE_SOL)
            lo = max(d["g"] - SEC_BEFORE, d.get("sec_from") or 0)
            for t, c in zip(m.ts, m.px):
                if lo <= t and t + 60 <= d["g"] + SEC_AFTER:
                    inside = [r for r in sec if t <= r[0] < t + 60]
                    if inside:
                        ratio_1m1s.append(inside[-1][2] / c)
        curve = [p for t, p in zip(m.ts, m.px) if t + 60 <= d["g"]]
        if curve:
            at_g1m.append(curve[-1] / GRAD_PRICE_SOL)
    if ratio_1m1s:
        r = sorted(ratio_1m1s)
        print(f"\n== units: a minute's 1-minute close / its last 1-second close, {len(r)} minutes inside the 1-second "
              f"window: median {st.median(r):.4f}, 5-95% {r[len(r) // 20]:.3f}-{r[-1 - len(r) // 20]:.3f}, "
              f"within 1% {sum(abs(x - 1) < 0.01 for x in r) / len(r):.0%}")
    if at_g:
        print(f"   the price at g (last 1-second close at or before g) / GRAD_PRICE_SOL ({GRAD_PRICE_SOL:.4g}): median "
              f"{st.median(at_g):.3f} over {len(at_g)} coins (quartiles {sorted(at_g)[len(at_g) // 4]:.3f}-"
              f"{sorted(at_g)[3 * len(at_g) // 4]:.3f}); the close of the last 1-minute candle ending by g: median "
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
    print("\n== the shadow book's four biggest coins (x GRAD_PRICE_SOL)")
    for mint, sym in BIG.items():
        d = next((x for x in files if x["mint"] == mint), None)
        if d is None:
            print(f"   {sym}: not downloaded")
            continue
        g, m = d["g"], Minutes(d["min_candles"])
        sec = d.get("sec_candles")
        p = sl.Path1s([(r[0], r[1], r[2]) for r in sec]) if sec else None
        x = lambda v: f"{v / GRAD_PRICE_SOL:.2f}x" if v else "-"   # noqa: E731
        b_all, t_all = m.best(g - 60, g + DAY)
        b_after, t_after = m.best(g + 300, g + DAY)
        peak = max(sec, key=lambda r: r[2]) if sec else None
        print(f"   {sym:<6} shadow {d['shadow_ret_pct']:+.0f}%, entry {x(d['entry_frac'] * GRAD_PRICE_SOL) if d.get('entry_frac') else '-'}"
              f"; at g {x(p.at(g) if p else m.at(g))}, g+30 {x(p.at(g + 30) if p else None)}, "
              f"g+300 {x(p.at(g + 300) if p else m.at(g + 300))}"
              + (f"; 1-s peak {x(peak[2])} at g+{peak[0] - g:.0f} s" if peak else "")
              + f"; best 1-min close {x(b_all)} at g+{hm(t_all - g)}; best after g+300 {x(b_after)} at "
              f"g+{hm(t_after - g) if t_after else '-'}; at 1 h {x(m.at(g + 3600))}, 6 h {x(m.at(g + 6 * 3600))}, "
              f"24 h {x(m.at(g + DAY))}")


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--rate", type=float, default=0.2)
    ap.add_argument("--report", action="store_true", help="the report only, no download")
    ap.add_argument("--check", type=int, default=0, help="compare trades-built seconds with 1-s candles on n watch coins")
    args = ap.parse_args()
    os.chdir(ROOT)                        # stop_loss_study.watches() reads relative paths
    if args.check:
        await check(args.check, args.rate)
        return
    if not args.report:
        await download(all_coins(), args.rate)
    report()


if __name__ == "__main__":
    asyncio.run(main())
