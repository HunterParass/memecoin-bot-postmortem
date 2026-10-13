"""F1 for research/LEADS_OCT13.md: every BOOST graduation of the ~24 h before the download, in the October sets' format.

Data only: no lead, no health check (those read F1 with their own script). Reuses the existing downloaders:
pump.fun's graduated list (research/boost_week_download.LIST_URL, newest created first, as far back as it reaches),
each coin's graduation time (PumpSwapApi.graduated_at), research/longwin_study.py's 1-second candles (candles_1s:
from 30 min before graduation, or creation, to g+420 s here instead of g+310) and 1-minute candles back to creation
for older coins (with the same page-back when a minute before the window touched 85%), and research/flow_study.py's
429-safe trade fetch (fetch_trades) and buyback-agent identification (pool_of).

Kept (F1): SOL quote, not Mayhem (boost_mode NONE), graduated in [listed - 24 h, listed], 60 s+ from creation to
graduation (not a one-buy launch). Saved exactly as longwin_study reads the October sets:
  data/fresh_oct13/<mint>.json          the set file (cliff format: mint, symbol, created_ms, boost_mode, quote_mint,
                                        pool, program, g, candles [[t, low, close], ...] 1 s, every downloaded second)
  data/fresh_oct13/longwin/<mint>.json  longwin format (set "fresh_oct13", rule90, start, s1_from, pages,
                                        s1 [[t, open, high, low, close, SOL volume], ...], m1 [[t, o, h, l, c], ...])
  data/fresh_oct13/tapes/<mint>.json    for the coins V4 (the bot's rule) buys: flow_study's tape format (mint, g,
                                        set, complete, trades [{slot, idx, wallet, is_buy, sol, tokens, tx, ts}])
                                        over two spans, g-2 .. g+31 (flow_study.TAPE: the pool's start and the agent's
                                        first buys, what pool_of needs) and g+285 .. g+312; plus "spans",
                                        "span_complete" and "agent" = flow_study.pool_of on the FIRST span's trades
                                        only (pool_of on both spans fails: the agent's gap across them isn't 9-15 s)
  data/fresh_oct13/list.jsonl, list.meta, grad.jsonl (graduation-time cache and each coin's fate), buys.jsonl,
  failed.jsonl, download.log

One pump.fun budget for everything (0.15 requests/s by default, Retry-After honoured, 403 stops the job), resumable
(per-coin files and caches). Reload F1 and the rule's buys:

  import sys; sys.path.insert(0, "research"); import longwin_study as lw; from pathlib import Path
  _, old = lw.selection(["data/fresh_oct13"])
  coins = lw.load(Path("data/fresh_oct13/longwin"), old)
  buys = [(c, r) for c in coins if (r := lw.run(c, den="nominal"))["trade"]]      # V4, the bot's rule

  nohup .venv/bin/python research/fresh_oct13_download.py download >> data/fresh_oct13/download.log 2>&1 &
  .venv/bin/python research/fresh_oct13_download.py report
"""

from __future__ import annotations

import argparse
import asyncio
import json
import statistics as st
import sys
import time
from dataclasses import asdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "research"))
import boost_week_download as bw  # noqa: E402
import flow_study as fs  # noqa: E402
import longwin_study as lw  # noqa: E402
from memebot.data.pumpfun import PumpSwapApi  # noqa: E402
from memebot.strategy.boost import GRAD_PRICE_SOL  # noqa: E402
from memebot.utils.http import ApiError  # noqa: E402

OUT = ROOT / "data/fresh_oct13"
SET = OUT.name
WINDOW_S = 24 * 3600.0
AFTER_S = 420.0                     # 1-s candles to g+420 (longwin_study stops at g+310)
READY_S = AFTER_S + 60.0            # a coin is fetched once g+480 has passed
SPANS = ((-2.0, 31.0), (285.0, 312.0))
SOL_MINT = lw.SOL_MINT


class Blocked(RuntimeError):
    pass


class Api(PumpSwapApi):
    """PumpSwapApi with a request count; the list (frontend-api) goes through it too, so one limiter paces all."""

    n = 0

    async def request(self, method, path, **kw):
        self.n += 1
        try:
            return await super().request(method, path, **kw)
        except ApiError as exc:
            if exc.status == 403:
                raise Blocked(f"{exc}: {(exc.body or '')[:300]}") from exc
            raise


def log(msg: str) -> None:
    print(f"{time.strftime('%m-%d %H:%M:%S', time.gmtime())} {msg}", flush=True)


def jsonl(path: Path) -> list[dict]:
    return [json.loads(x) for x in path.read_text().splitlines() if x.strip()] if path.exists() else []


def append(path: Path, row: dict) -> None:
    with path.open("a") as f:
        f.write(json.dumps(row) + "\n")


# ---------------------------------------------------------------- the list

async def list_graduated(api: Api) -> tuple[list[dict], dict]:
    """boost_week_download.list_coins' list and fields, paced by the shared limiter, as far back as it reaches."""
    path, meta_path = OUT / "list.jsonl", OUT / "list.meta"
    if path.exists() and meta_path.exists():
        return jsonl(path), json.loads(meta_path.read_text())
    t0 = time.time()
    out, seen, offset, end = [], set(), 0, "empty page"
    while offset < 20000:
        page = None
        for k in range(6):
            try:
                page = await api.get(bw.LIST_URL.format(offset=offset))
                break
            except ApiError as exc:
                if exc.status == 429:
                    await asyncio.sleep(61)
                    continue
                end = f"HTTP {exc.status} at offset {offset}"
                break
        if not isinstance(page, list) or not page:
            if page is not None and not isinstance(page, list):
                end = f"not a list at offset {offset}: {str(page)[:200]}"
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
        log(f"listed {len(out)} (page of {len(page)}; oldest created {time.strftime('%m-%d %H:%M', time.gmtime(oldest))})")
    meta = {"listed_at": t0, "n": len(out), "end": end, "offset": offset,
            "oldest_created": min((c["created_ms"] for c in out), default=0) / 1000}
    path.write_text("".join(json.dumps(c) + "\n" for c in out))
    meta_path.write_text(json.dumps(meta))
    return out, meta


# ---------------------------------------------------------------- one coin

async def candles(api: Api, c: dict, g: float) -> dict:
    """longwin_study.download's per-coin fetch, to g+AFTER_S: 1-s candles from 30 min before graduation (or creation),
    1-min candles from creation for an older coin, and the 1-s page-back if a minute before the window touched 85%."""
    created = c["created_ms"] / 1000
    start = max(created, g - lw.BEFORE_S)
    seen: dict = {}
    cover, pages = await lw.candles_1s(api, c["mint"], start, g + AFTER_S + 1, 12, seen)
    m1 = []
    if cover is not None and cover > created:
        rows = await api.get(f"/v2/coins/{c['mint']}/candles", params={
            "interval": "1m", "currency": "SOL", "limit": lw.PAGE, "createdTs": int(created * 1000),
            "beforeTs": int(cover)})
        m1 = sorted([int(x["timestamp"]) / 1000, float(x["open"]), float(x["high"]), float(x["low"]),
                     float(x["close"])] for x in rows or [])
        curve = sorted(r for r in seen.values() if r[0] < g)
        level = lw.BUY_FRAC * min(curve[-1][4], GRAD_PRICE_SOL) if curve else None
        first = next((r[0] for r in m1 if level and r[0] + 60 <= cover and r[2] >= level), None)
        if first is not None:
            cover2, ext = await lw.candles_1s(api, c["mint"], first - 120, cover, 25, seen)
            cover = cover2 if cover2 is not None else min(seen)
            pages += ext
    s1_from = created if cover is not None and cover == float("-inf") else (
        cover if cover is not None else min(seen) if seen else g)
    return {"start": start, "s1_from": max(s1_from, created), "pages": pages, "s1": sorted(seen.values()), "m1": m1}


def set_file(c: dict, g: float, s1: list) -> dict:
    """The cliff-format set file (data/cliff_oct7b's keys), candles [t, low, close]."""
    return {k: c.get(k) for k in ("mint", "symbol", "created_ms", "boost_mode", "quote_mint", "pool", "program")} \
        | {"g": g, "candles": [[r[0], r[3], r[4]] for r in s1]}


def coin_of(d: dict, lwd: dict) -> lw.Coin:
    """The coin exactly as longwin_study.selection + load build it."""
    o = lw.old_coin(d)
    cs = sorted({r[0]: r for r in lwd["s1"]}.values())
    return lw.Coin({"mint": d["mint"], "set": SET, "g": o["g"], "created": o["created"], "rule90": lwd["rule90"],
                    "candles": [(r[0], r[2], r[3], r[4]) for r in cs], "s1_from": lwd["s1_from"],
                    "m1": lwd.get("m1") or []})


async def tape(api: Api, mint: str, g: float) -> dict:
    trades, comp = {}, []
    for a, b in SPANS:
        tr, ok = await fs.fetch_trades(api, mint, g + a, g + b, fs.TAPE_PAGES)
        comp.append(ok)
        for t in tr:
            x = asdict(t)
            trades[(x["slot"], x["idx"], x["tx"])] = x
    rows = sorted(trades.values(), key=lambda t: (t["slot"], t["idx"]))
    got = fs.pool_of({"trades": [t for t in rows if t["ts"] <= g + SPANS[0][1]]}, g)
    return {"mint": mint, "g": g, "set": SET, "complete": all(comp), "trades": rows,
            "spans": [list(s) for s in SPANS], "span_complete": comp,
            "agent": got[1] if got else None, "pool_start_found": got is not None}


# ---------------------------------------------------------------- the job

def reconcile() -> set[str]:
    """The rule's buys among the coins already saved (V4 on the saved files), written to buys.jsonl."""
    rows = []
    for f in sorted(OUT.glob("*.json")):
        lf = OUT / "longwin" / f.name
        if not lf.exists():
            continue
        d, lwd = json.loads(f.read_text()), json.loads(lf.read_text())
        r = lw.run(coin_of(d, lwd), den="nominal")
        if r["trade"]:
            rows.append({"mint": d["mint"], "symbol": d.get("symbol"), "g": d["g"], "first_t": r["first_t"],
                         "fill_t": r["fill_t"], "looks": r["looks"]})
    (OUT / "buys.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    return {r["mint"] for r in rows}


async def download(rate: float) -> None:
    for d in (OUT, OUT / "longwin", OUT / "tapes"):
        d.mkdir(parents=True, exist_ok=True)
    api = Api(rate_per_s=rate, timeout_s=30.0)
    api.max_retry_wait_s, api.max_retries = 180.0, 8
    t_start = time.time()
    try:
        coins, meta = await list_graduated(api)
        t0 = meta["listed_at"]
        lo = t0 - WINDOW_S
        log(f"{len(coins)} graduated coins listed at {time.strftime('%m-%d %H:%M', time.gmtime(t0))} (list ended: "
            f"{meta['end']}); oldest created {time.strftime('%m-%d %H:%M', time.gmtime(meta['oldest_created']))}; "
            f"window: graduations {time.strftime('%m-%d %H:%M', time.gmtime(lo))} .. "
            f"{time.strftime('%m-%d %H:%M', time.gmtime(t0))}")
        gcache = {r["mint"]: r for r in jsonl(OUT / "grad.jsonl")}
        bought = reconcile()
        # created inside the window first (every one graduated in it), newest first; then the older ones
        todo = sorted(coins, key=lambda c: (c["created_ms"] / 1000 < lo, -c["created_ms"]))
        n_done = 0
        for rnd in range(50):
            deferred = []
            for i, c in enumerate(todo):
                mint = c["mint"]
                if (c.get("quote_mint") or SOL_MINT) != SOL_MINT or c.get("boost_mode") == "NONE":
                    continue                          # not SOL-paired, or Mayhem: known from the list
                f, lf, tf = OUT / f"{mint}.json", OUT / "longwin" / f"{mint}.json", OUT / "tapes" / f"{mint}.json"
                if f.exists() and lf.exists() and (tf.exists() or mint not in bought):
                    continue
                for attempt in range(4):
                    try:
                        if mint not in gcache:
                            g = await api.graduated_at(mint)
                            created = c["created_ms"] / 1000
                            fate = ("no pool" if g is None else "outside the window" if not lo <= g <= t0 + 60
                                    else "one-buy launch" if g - created < lw.CLIMB_S else "catchable")
                            gcache[mint] = {"mint": mint, "g": g, "fate": fate}
                            append(OUT / "grad.jsonl", gcache[mint])
                        gc = gcache[mint]
                        if gc["fate"] != "catchable":
                            break
                        g = gc["g"]
                        if not (f.exists() and lf.exists()):
                            if g + READY_S > time.time():
                                deferred.append(c)
                                break
                            data = await candles(api, c, g)
                            if not any(r[0] < g for r in data["s1"]) or not any(r[0] >= g for r in data["s1"]):
                                raise ValueError(f"no curve or no pool candle: {len(data['s1'])} rows, "
                                                 f"{(min(r[0] for r in data['s1']) - g) if data['s1'] else 0:.0f} .. "
                                                 f"{(max(r[0] for r in data['s1']) - g) if data['s1'] else 0:.0f} s")
                            if max(r[0] for r in data["s1"]) < g + 300:
                                log(f"{mint[:8]}: last 1-s candle at g+{max(r[0] for r in data['s1']) - g:.0f} s")
                            d = set_file(c, g, data["s1"])
                            o = lw.old_coin(d)
                            ret90 = lw.replay90(o["candles"], g) if g - o["created"] >= lw.CLIMB_S else None
                            lwd = {"mint": mint, "symbol": c.get("symbol"), "created_ms": c["created_ms"], "g": g,
                                   "set": SET, "rule90": ret90 is not None, **data}
                            lf.write_text(json.dumps(lwd))
                            f.write_text(json.dumps(d))           # the set file last: it marks the coin done
                            n_done += 1
                        else:
                            d, lwd = json.loads(f.read_text()), json.loads(lf.read_text())
                        if mint not in bought:
                            r = lw.run(coin_of(d, lwd), den="nominal")
                            if r["trade"]:
                                bought.add(mint)
                                append(OUT / "buys.jsonl", {"mint": mint, "symbol": c.get("symbol"), "g": g,
                                                            "first_t": r["first_t"], "fill_t": r["fill_t"],
                                                            "looks": r["looks"]})
                        if mint in bought and not tf.exists():
                            tf.write_text(json.dumps(await tape(api, mint, g)))
                        break
                    except Blocked:
                        raise
                    except ApiError as exc:
                        if exc.status == 429 and attempt < 3:
                            log(f"{mint[:8]}: 429 after the client's retries, waiting 120 s")
                            await asyncio.sleep(120)
                            continue
                        append(OUT / "failed.jsonl", {"mint": mint, "why": str(exc)[:300], "at": time.time()})
                        log(f"{mint[:8]}: {exc}")
                        break
                    except Exception as exc:          # a refused coin is retried on the next run
                        append(OUT / "failed.jsonl", {"mint": mint, "why": f"{type(exc).__name__}: {exc}"[:300],
                                                      "at": time.time()})
                        log(f"{mint[:8]}: {type(exc).__name__}: {exc}")
                        break
                if (i + 1) % 25 == 0:
                    el = time.time() - t_start
                    log(f"round {rnd + 1}: {i + 1}/{len(todo)} listed coins gone through; {n_done} coins saved, "
                        f"{len(bought)} buys, {sum(1 for _ in (OUT / 'tapes').glob('*.json'))} tapes; {api.n} requests "
                        f"in {el / 60:.0f} min ({api.n / max(el, 1):.3f}/s)")
            if not deferred:
                break
            wait = min(gcache[c["mint"]]["g"] for c in deferred) + READY_S - time.time()
            log(f"{len(deferred)} coins graduated too recently; next round in {max(wait, 0):.0f} s")
            await asyncio.sleep(max(wait, 0) + 5)
            todo = deferred
    except Blocked as exc:
        log(f"BLOCKED, stopping: {exc}")
        raise SystemExit(2)
    finally:
        await api.close()
    log(f"done: {n_done} coins saved this run, {len(bought)} buys, {api.n} requests in "
        f"{(time.time() - t_start) / 60:.0f} min")


# ---------------------------------------------------------------- report (counts and units only, no results)

def report() -> None:
    fmt = lambda t: time.strftime("%m-%d %H:%M", time.gmtime(t))  # noqa: E731
    coins = jsonl(OUT / "list.jsonl")
    meta = json.loads((OUT / "list.meta").read_text())
    t0 = meta["listed_at"]
    gcache = {r["mint"]: r for r in jsonl(OUT / "grad.jsonl")}
    fate: dict[str, int] = {}
    catch = []
    for c in coins:
        if (c.get("quote_mint") or SOL_MINT) != SOL_MINT:
            k = "not SOL-paired"
        elif c.get("boost_mode") == "NONE":
            k = "Mayhem"
        elif c["mint"] not in gcache:
            k = "graduation time not fetched yet"
        else:
            k = gcache[c["mint"]]["fate"]
            if k == "catchable":
                catch.append(c)
        fate[k] = fate.get(k, 0) + 1
    print(f"list: {len(coins)} graduated coins, created {fmt(meta['oldest_created'])} .. "
          f"{fmt(max(c['created_ms'] for c in coins) / 1000)} UTC, listed {fmt(t0)} (ended: {meta['end']})")
    print(f"window: graduations {fmt(t0 - WINDOW_S)} .. {fmt(t0)} UTC")
    print("fates: " + ", ".join(f"{k} {n}" for k, n in sorted(fate.items(), key=lambda x: -x[1])))
    inw = [r for r in gcache.values() if r["g"] and t0 - WINDOW_S <= r["g"] <= t0 + 60]
    late = [m for m in (c["mint"] for c in coins if c["created_ms"] / 1000 < t0 - WINDOW_S)
            if m in gcache and gcache[m]["fate"] != "outside the window" and gcache[m]["g"]]
    print(f"in-window graduations found among SOL BOOST coins: {len(inw)}; {len(late)} of them created before the "
          f"window opened (the list's reach there: created from {fmt(meta['oldest_created'])})")
    done = [c for c in catch if (OUT / f"{c['mint']}.json").exists() and (OUT / "longwin" / f"{c['mint']}.json").exists()]
    failed = {r["mint"]: r["why"] for r in jsonl(OUT / "failed.jsonl")}
    missing = [c for c in catch if c not in done]
    print(f"catchable (SOL, BOOST, climbed 60 s+, in the window): {len(catch)}; downloaded {len(done)}; "
          f"missing {len(missing)}")
    for c in missing[:20]:
        print(f"   {c['mint']}: {failed.get(c['mint'], 'not tried yet')}")
    if done:
        gs = [gcache[c["mint"]]["g"] for c in done]
        print(f"F1 graduations: {fmt(min(gs))} .. {fmt(max(gs))} UTC")
    _, old = lw.selection([str(OUT)])
    lc = lw.load(OUT / "longwin", old)
    res = {c.mint: lw.run(c, den="nominal") for c in lc}
    buys = sorted(((c, r) for c in lc if (r := res[c.mint])["trade"]), key=lambda x: x[1]["fill_t"])
    why: dict[str, int] = {}
    for r in res.values():
        if not r["trade"]:
            why[r["why"]] = why.get(r["why"], 0) + 1
    print(f"reloaded with longwin_study.selection + load: {len(lc)} coins; V4 buys {len(buys)}; not bought: "
          + ", ".join(f"{k} {n}" for k, n in sorted(why.items(), key=lambda x: -x[1])))
    if buys:
        print("   fills (UTC): " + ", ".join(time.strftime("%H:%M:%S", time.gmtime(r["fill_t"])) for _, r in buys))
        print(f"   fill to graduation: median {st.median(c.g - r['fill_t'] for c, r in buys):.0f} s; "
              f"{sum(r['looks'] > 1 for _, r in buys)} bought on a later look")
    tapes = [json.loads(f.read_text()) for f in (OUT / "tapes").glob("*.json")]
    if tapes:
        print(f"tapes: {len(tapes)} of {len(buys)} buys; both spans complete {sum(t['complete'] for t in tapes)}; "
              f"pool start found {sum(t['pool_start_found'] for t in tapes)}; agent identified "
              f"{sum(t['agent'] is not None for t in tapes)}; trades median "
              f"{st.median(len(t['trades']) for t in tapes):.0f}, in g+285..312 median "
              f"{st.median(sum(t['g'] + 285 <= x['ts'] <= t['g'] + 312 for x in t['trades']) for t in tapes):.0f}")
    # units: the price around graduation against the nominal graduation price
    gp = [c.gp / GRAD_PRICE_SOL for c in lc if c.gp]
    first_pool = [p / GRAD_PRICE_SOL for c in lc if (p := next((x[3] for x in c.cs if x[0] >= c.g), None))]
    q = lambda xs, p: sorted(xs)[min(len(xs) - 1, int(p * len(xs)))]  # noqa: E731
    print(f"units: GRAD_PRICE_SOL {GRAD_PRICE_SOL:.4e} SOL a token; last curve close before g / nominal: median "
          f"{st.median(gp):.3f} (q10 {q(gp, 0.1):.3f}, q90 {q(gp, 0.9):.3f}); first close at/after g / nominal: median "
          f"{st.median(first_pool):.3f} (q10 {q(first_pool, 0.1):.3f}, q90 {q(first_pool, 0.9):.3f})")
    cover = [(c.ts[0] - c.g, c.ts[-1] - c.g) for c in lc]
    print(f"1-s coverage: starts {st.median(a for a, _ in cover):.0f} s from g (median; reaches creation on "
          f"{sum(c.s1_from <= c.created + 1 for c in lc)}), ends median {st.median(b for _, b in cover):.0f} s, "
          f"min {min(b for _, b in cover):.0f} s; candles at g-120 .. g+420 present on "
          f"{sum(c.ts[0] <= max(c.g - 120, c.created + 2) and c.ts[-1] >= c.g + 400 for c in lc)} of {len(lc)}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=("download", "report"))
    ap.add_argument("--rate", type=float, default=0.15)
    args = ap.parse_args()
    if args.cmd == "download":
        asyncio.run(download(min(args.rate, 0.15)))
    else:
        report()


if __name__ == "__main__":
    main()
