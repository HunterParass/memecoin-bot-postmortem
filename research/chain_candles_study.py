"""Chain-built candles against GeckoTerminal's on F's coins (Nov 8, round 6; research/CHAIN_CANDLES_NOV08.md).

For a seeded sample of research/shadow_oct16.csv's rule buys (triggered Oct 1-16, every window ending before the
Oct 17 blind cut; F is already-read exploratory data), it reads the coin's candles two ways: from its own on-chain
trades (data/chain_candles.ChainCandles, "edges": the first and last transaction of each minute, through the public RPC
at 0.3 requests a second) and from GeckoTerminal (data/gecko_shadow.GeckoShadowApi, one call every 12 s), then compares
them minute by minute and replays the bot's rule (replay_variant under the book's exits) on each. It also counts the
transactions in each window, which prices the lookup in Helius credits (chain_candles.helius_credits).

    python research/chain_candles_study.py --grads 15 --nevers 7 --cache research/cache/chain_candles_study

Every RPC and GeckoTerminal answer is cached under --cache, so a second run (or --price paid, the trader's average
price instead of the reserves' price) costs no requests. Blinding: only triggers before Oct 16 12:00 UTC are sampled;
nothing after the cut is requested.
"""

from __future__ import annotations

import argparse
import asyncio
import csv
import hashlib
import json
import random
import statistics
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from memebot.cli import boost_book  # noqa: E402
from memebot.config import Config, ShadowVariant  # noqa: E402
from memebot.data.chain_candles import ChainCandles, helius_credits  # noqa: E402
from memebot.data.gecko_shadow import GeckoShadowApi  # noqa: E402
from memebot.data.geckoterminal import GeckoTerminal  # noqa: E402
from memebot.strategy.boost import GRAD_PRICE_SOL, HOLD_S, replay_variant  # noqa: E402

PUBLIC_RPC = "https://api.mainnet-beta.solana.com"
WINDOW_S = HOLD_S + 600.0
LAST_TRIGGER = datetime(2026, 10, 16, 12, tzinfo=timezone.utc).timestamp()
FIRST_TRIGGER = datetime(2026, 10, 1, tzinfo=timezone.utc).timestamp()
EARLY_MIN = 12          # the minutes after the trigger read in full (the entry is decided here)
STOP_WINDOW = (-120.0, 660.0)   # around trigger + 2 h: the curve time stop's candle
EXTRA_MINUTES = 24      # other minutes with trades, spread over the window (the comparison only)


class CachedRpc:
    """An async public-RPC client at <= `gap_s` between requests, every answer cached on disk by its request."""

    def __init__(self, cache: Path, gap_s: float = 3.4) -> None:
        self.cache, self.gap_s = cache / "rpc", gap_s
        self.cache.mkdir(parents=True, exist_ok=True)
        self.client = httpx.AsyncClient(timeout=60.0)
        self.last = 0.0
        self.sent = self.limited = 0

    async def call(self, method: str, params: list):
        key = hashlib.sha256(json.dumps([method, params], sort_keys=True).encode()).hexdigest()
        f = self.cache / f"{key}.json"
        if method != "getSlot" and f.exists():
            return json.loads(f.read_text())
        for attempt in range(12):
            wait = self.last + self.gap_s - time.monotonic()
            if wait > 0:
                await asyncio.sleep(wait)
            self.last = time.monotonic()
            self.sent += 1
            try:
                r = await self.client.post(PUBLIC_RPC, json={"jsonrpc": "2.0", "id": 1, "method": method,
                                                             "params": params})
                d = r.json()
            except (httpx.HTTPError, ValueError) as exc:
                print(f"   ({method}: {exc}; retrying)", flush=True)
                await asyncio.sleep(5.0)
                continue
            if r.status_code == 429 or (d.get("error") or {}).get("code") in (429, -32005, -32429):
                self.limited += 1
                await asyncio.sleep(10.0 + 5.0 * attempt + random.random() * 3.0)
                continue
            if "error" in d:
                raise RuntimeError(f"{method}: {d['error']}")
            res = d.get("result")
            if method != "getSlot":
                f.write_text(json.dumps(res))
            return res
        raise RuntimeError(f"{method}: gave up")


def ts_of(s: str) -> float:
    return datetime.strptime(s[:19], "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc).timestamp()


def sample(path: str, grads: int, nevers: int, seed: int) -> list[dict]:
    rows = [r for r in csv.DictReader(open(path)) if r["bought_by_rule"] == "True"
            and FIRST_TRIGGER <= ts_of(r["time_utc"]) < LAST_TRIGGER]
    g = [r for r in rows if r["graduated"] == "True" and r["minutes_to_graduation"]
         and 0.5 <= float(r["minutes_to_graduation"]) <= 8.0]
    n = [r for r in rows if r["graduated"] != "True" and r["reason"] in ("time stop", "6 h")]
    rnd = random.Random(seed)
    picked = rnd.sample(g, min(grads, len(g))) + rnd.sample(n, min(nevers, len(n)))
    out = []
    for r in picked:
        out.append({"mint": r["mint"], "symbol": r["symbol"], "ts": ts_of(r["time_utc"]), "frac": float(r["frac"]),
                    "graduated": r["graduated"] == "True", "f_ret": float(r["ret_pct"]) if r["ret_pct"] else None,
                    "f_reason": r["reason"],
                    "f_g": ts_of(r["time_utc"]) + float(r["minutes_to_graduation"]) * 60
                    if r["minutes_to_graduation"] else None})
    return sorted(out, key=lambda t: t["ts"])


def research_minutes(ts: float, g: float | None):
    """Which minutes with trades to read: the first EARLY_MIN after the trigger (the entry is decided here), the
    pool's minutes around the graduation, the curve time stop's window at trigger + 2 h, and EXTRA_MINUTES more
    spread over the rest (for the comparison only)."""
    def keep(minutes: list[float]) -> list[float]:
        core = [m for m in minutes if m < ts + EARLY_MIN * 60
                or g is not None and g - 60 <= m <= g + 660
                or ts + 7200 + STOP_WINDOW[0] <= m <= ts + 7200 + STOP_WINDOW[1]]
        rest = [m for m in minutes if m not in core]
        step = max(1, len(rest) // EXTRA_MINUTES)
        return core + rest[::step][:EXTRA_MINUTES]
    return keep


async def chain_lookup(cc: ChainCandles, t: dict) -> dict:
    g = await cc.graduated_at(t["mint"])
    cc.minute_filter = research_minutes(t["ts"], g)
    cs = await cc.candles(t["mint"], int((t["ts"] - 120) * 1000), t["ts"] + WINDOW_S)
    return {"g": g, "candles": cs, "detail": dict(cc.detail), "requests": cc.requests}


async def gecko_lookup(api: GeckoShadowApi, t: dict) -> dict:
    g = await api.graduated_at(t["mint"])
    cs = await api.candles(t["mint"], int((t["ts"] - 120) * 1000), t["ts"] + WINDOW_S)
    return {"g": g, "candles": cs}


async def download(trades: list[dict], cache: Path, price: str, gecko: bool) -> None:
    rpc = CachedRpc(cache)
    cc = ChainCandles(rpc, mode="edges", max_pages=200, max_txs=400)
    cc.price = price
    gt = GeckoTerminal("https://api.geckoterminal.com/api/v2", rate_per_s=1 / 12, timeout_s=30.0)
    api = GeckoShadowApi(gt, scheduled=False)
    try:
        for i, t in enumerate(trades):
            f = cache / f"chain_{price}_{t['mint']}.json"
            if not f.exists():
                t0 = time.time()
                cc.requests = 0
                try:
                    d = await chain_lookup(cc, t)
                except Exception as exc:   # noqa: BLE001
                    print(f"  {t['symbol']}: chain failed: {exc!r}", flush=True)
                    d = None
                if d is not None:
                    f.write_text(json.dumps(d))
                    print(f"  {i + 1}/{len(trades)} {t['symbol']} chain: {len(d['candles'])} candles, g "
                          f"{d['g'] and round(d['g'] - t['ts'])} s, {d['requests']} requests in "
                          f"{time.time() - t0:.0f} s ({rpc.sent} sent, {rpc.limited} limited); {d['detail']}",
                          flush=True)
            fg = cache / f"gecko_{t['mint']}.json"
            if gecko and not fg.exists():
                try:
                    d = await gecko_lookup(api, t)
                    fg.write_text(json.dumps(d))
                    print(f"  {i + 1}/{len(trades)} {t['symbol']} gecko: {len(d['candles'])} candles, g "
                          f"{d['g'] and round(d['g'] - t['ts'])} s", flush=True)
                except Exception as exc:   # noqa: BLE001
                    print(f"  {t['symbol']}: gecko failed: {exc!r}", flush=True)
    finally:
        await gt.close()
        await rpc.client.aclose()


def replay(book, bc, t: dict, candles: list, g: float | None) -> dict | None:
    return replay_variant(t["ts"], t["frac"] * GRAD_PRICE_SOL, t["frac"], {}, ShadowVariant(), candles, g,
                          t["ts"] + WINDOW_S, book.costs, book.stop_pct, book.exit_after_s, book.curve_time_stop_s,
                          with_exit=True, default_entry_frac=bc.buy_frac, skip_mayhem=bc.skip_mayhem,
                          entry_on_close=bc.buy_check_s > 0)


def q(xs: list[float], f: float) -> float:
    s = sorted(xs)
    return s[min(len(s) - 1, int(f * len(s)))]


def pct(a: float, b: float) -> float:
    return (a / b - 1) * 100 if b else float("nan")


def compare(trades: list[dict], cache: Path, price: str) -> None:
    book, bc = boost_book(Config(), None), Config().strategies.boost
    diffs = {"open": [], "high": [], "low": [], "close": []}
    pool_diffs = {"open": [], "close": []}
    rows, gs = [], []
    for t in trades:
        fc, fg = cache / f"chain_{price}_{t['mint']}.json", cache / f"gecko_{t['mint']}.json"
        if not fc.exists():
            continue
        c = json.loads(fc.read_text())
        gk = json.loads(fg.read_text()) if fg.exists() else None
        cc = [tuple(x) for x in c["candles"]]
        rc = replay(book, bc, t, cc, c["g"])
        rg = None
        if gk is not None:
            gc = [tuple(x) for x in gk["candles"]]
            rg = replay(book, bc, t, gc, gk["g"])
            by_t = {x[0]: x for x in gc}
            for x in cc:
                y = by_t.get(x[0])
                if y is None:
                    continue
                after_g = c["g"] is not None and x[0] >= c["g"]
                for k, i in (("open", 1), ("high", 2), ("low", 3), ("close", 4)):
                    diffs[k].append(pct(x[i], y[i]))
                    if after_g and k in pool_diffs:
                        pool_diffs[k].append(pct(x[i], y[i]))
            if c["g"] is not None and gk["g"] is not None:
                gs.append(c["g"] - gk["g"])
        d = c["detail"]
        credits = helius_credits(d, d.get("txs_ok"))
        rows.append({**t, "g_chain": c["g"], "g_gecko": gk and gk["g"], "n_chain": len(cc),
                     "n_gecko": gk and len(gk["candles"]), "rc": rc, "rg": rg, "detail": d, "credits": credits,
                     "common": sum(1 for x in cc if gk and x[0] in {y[0] for y in gk["candles"]})})
    print(f"\n== {len(rows)} coins, chain candles ({price}) vs GeckoTerminal ==")
    print(f"graduation time, chain (the migration) minus GeckoTerminal's pool record: n {len(gs)}, "
          f"median {statistics.median(gs) if gs else float('nan'):+.1f} s, "
          f"min {min(gs) if gs else 0:+.1f}, max {max(gs) if gs else 0:+.1f}")
    print(f"minutes compared: {len(diffs['open'])} (pool minutes {len(pool_diffs['open'])})")
    for k, xs in diffs.items():
        if xs:
            a = [abs(x) for x in xs]
            print(f"  {k:>5}: chain vs gecko, median {statistics.median(xs):+.2f}%, median |diff| "
                  f"{statistics.median(a):.2f}%, p90 |diff| {q(a, 0.9):.2f}%, within 1% {sum(x <= 1 for x in a)}"
                  f"/{len(a)}, within 5% {sum(x <= 5 for x in a)}/{len(a)}")
    for k, xs in pool_diffs.items():
        if xs:
            a = [abs(x) for x in xs]
            print(f"  pool {k:>5}: median {statistics.median(xs):+.2f}%, median |diff| {statistics.median(a):.2f}%, "
                  f"p90 |diff| {q(a, 0.9):.2f}%")
    both = [r for r in rows if r["rc"] and r["rg"] and r["rc"]["ret"] is not None and r["rg"]["ret"] is not None]
    if both:
        dd = [r["rc"]["ret"] - r["rg"]["ret"] for r in both]
        print(f"\nreplay (the bot's rule) on both: {len(both)} scored on both; chain minus gecko, mean "
              f"{statistics.mean(dd):+.2f} points (sd {statistics.pstdev(dd):.2f}), median |diff| "
              f"{statistics.median(abs(x) for x in dd):.2f}, within 2 / 5 points "
              f"{sum(abs(x) <= 2 for x in dd)} / {sum(abs(x) <= 5 for x in dd)}; same reason "
              f"{sum(r['rc']['reason'] == r['rg']['reason'] for r in both)}, same sign "
              f"{sum((r['rc']['ret'] > 0) == (r['rg']['ret'] > 0) for r in both)}")
    withf = [r for r in rows if r["rc"] and r["rc"]["ret"] is not None and r["f_ret"] is not None]
    if withf:
        dd = [r["rc"]["ret"] - r["f_ret"] for r in withf]
        print(f"replay on chain candles vs F's recorded result (pump.fun's candles): {len(withf)}, mean "
              f"{statistics.mean(dd):+.2f} points, median |diff| {statistics.median(abs(x) for x in dd):.2f}, "
              f"within 2 / 5 points {sum(abs(x) <= 2 for x in dd)} / {sum(abs(x) <= 5 for x in dd)}")
    print("\nper coin (ret %: F's, gecko's replay, chain's replay; reason: chain's):")
    for r in rows:
        rc, rg = r["rc"], r["rg"]
        fmt = lambda x: "open" if x is None else "no entry" if x["ret"] is None else f"{x['ret']:+7.2f}"  # noqa: E731
        print(f"  {r['symbol'][:10]:>10} {r['mint'][:8]} grad {str(r['graduated'])[0]} F {r['f_ret']:+7.2f} "
              f"gecko {fmt(rg):>8} chain {fmt(rc):>8}  {rc['reason'] if rc else '-':<28} candles chain "
              f"{r['n_chain']:>3} gecko {r['n_gecko'] if r['n_gecko'] is not None else '-':>3} common {r['common']:>3}")
    print("\nrequests and Helius credits a coin (edges as run; the whole window in full through "
          "getTransactionsForAddress):")
    for r in rows:
        d, cr = r["detail"], r["credits"]
        print(f"  {r['symbol'][:10]:>10} grad {str(r['graduated'])[0]} pages {d.get('pages', 0):>3} txs in window "
              f"{d.get('txs_all', 0):>6} ok {d.get('txs_ok', 0):>6} read {d.get('txs_read', 0):>3} minutes "
              f"{d.get('minutes', 0):>3} complete {str(d.get('complete'))[0]}  credits edges {cr['as_run']:>4} "
              f"full {cr.get('full_via_gtfa', 0):>5}")
    e = [r["credits"]["as_run"] for r in rows]
    f_ = [r["credits"].get("full_via_gtfa", 0) for r in rows]
    for label, flag in (("graduates", True), ("never-graduates", False)):
        sub = [r for r in rows if r["graduated"] == flag]
        if sub:
            e, f_ = [r["credits"]["as_run"] for r in sub], [r["credits"].get("full_via_gtfa", 0) for r in sub]
            print(f"  {label}: edges median {statistics.median(e):.0f} credits (max {max(e)}), full median "
                  f"{statistics.median(f_):.0f} (max {max(f_)}); successful transactions in the window median "
                  f"{statistics.median(r['detail'].get('txs_ok', 0) for r in sub):.0f}")
    (cache / f"results_{price}.json").write_text(json.dumps(rows, default=str))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--csv", default="research/shadow_oct16.csv")
    ap.add_argument("--grads", type=int, default=15)
    ap.add_argument("--nevers", type=int, default=7)
    ap.add_argument("--seed", type=int, default=8)
    ap.add_argument("--cache", default="research/cache/chain_candles_study")
    ap.add_argument("--price", default="paid", choices=("price", "paid"))
    ap.add_argument("--no-gecko", action="store_true")
    ap.add_argument("--compare-only", action="store_true")
    a = ap.parse_args()
    trades = sample(a.csv, a.grads, a.nevers, a.seed)
    cache = Path(a.cache)
    cache.mkdir(parents=True, exist_ok=True)
    print(f"{len(trades)} coins sampled ({sum(t['graduated'] for t in trades)} graduates)")
    if not a.compare_only:
        asyncio.run(download(trades, cache, a.price, not a.no_gecko))
    compare(trades, cache, a.price)


if __name__ == "__main__":
    main()
