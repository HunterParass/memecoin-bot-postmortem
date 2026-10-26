"""Cross-check the shadow book's results against GeckoTerminal's candles (Oct 26, round 4;
research/SHADOW_DATA_FALLBACK_OCT26.md): does the bot's own replay, run on the fallback's data, give each trade the
result pump.fun's candles gave it?

  python research/shadow_fallback_xval.py --csv research/shadow_oct16.csv --until 2026-10-16T17:00 --n 300
  python research/shadow_fallback_xval.py --journal data/memebot.db --days 14   # only trades before the cut (below)

Each sampled closed trade's pool record and candles are read once with the bot's own client
(data/gecko_shadow.GeckoShadowApi, unscheduled) and cached under --cache; the trade is then replayed with the book's
replay under the bot's exits (cli.boost_book's settings) and compared with the recorded result: the net %, the exit
reason and the graduated flag per trade, and the means in aggregate. The hybrid's candle score is compared with the
recorded policy result too (that one may have come from 1-second prices, so it is shown apart).
--until keeps every trade whose 7 h window ends before it, and never later than BLIND_CUT (Oct 17 00:00 UTC, the
registered tests' windows: their results stay unread until each test reads; the merge, Oct 26). Moving the cut is a
commit, logged in research/EXPOSURE_LOG.md."""

from __future__ import annotations

import argparse
import asyncio
import csv
import json
import random
import statistics
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from memebot.cli import boost_book  # noqa: E402
from memebot.config import Config, ShadowVariant, load_config  # noqa: E402
from memebot.data.gecko_shadow import GeckoShadowApi  # noqa: E402
from memebot.data.geckoterminal import GeckoTerminal  # noqa: E402
from memebot.strategy.boost import GRAD_PRICE_SOL, HOLD_S, hybrid_on_candles, replay_variant  # noqa: E402

WINDOW_S = HOLD_S + 600.0
BLIND_CUT = 1792195200.0   # 2026-10-17 00:00 UTC: the registered tests' windows start here


def ts_of(s: str) -> float:
    s = s.replace("T", " ")
    fmt = "%Y-%m-%d %H:%M:%S" if s.count(":") == 2 else "%Y-%m-%d %H:%M"
    return datetime.strptime(s, fmt).replace(tzinfo=timezone.utc).timestamp()


def from_csv(path: str) -> list[dict]:
    out = []
    for r in csv.DictReader(open(path)):
        if r.get("closed") != "True" or not r.get("ret_pct"):
            continue
        ts = ts_of(r["time_utc"])
        g = ts + 60 * float(r["minutes_to_graduation"]) if r.get("minutes_to_graduation") else None
        out.append({"mint": r["mint"], "symbol": r["symbol"], "ts": ts, "frac": float(r["frac"]),
                    "ret": float(r["ret_pct"]), "reason": r["reason"], "graduated": r["graduated"] == "True", "g": g,
                    "policy": float(r["policy_ret_pct"]) if r.get("policy_ret_pct") else None,
                    "tick": float(r["tick_ret_pct"]) if r.get("tick_ret_pct") else None})
    return out


def from_journal(path: str, days: float) -> list[dict]:
    from memebot.portfolio.store import Store

    out = []
    for d in Store(path).shadow_load(time.time() - days * 86400):
        if d.get("ret_pct") is None:
            continue
        out.append({"mint": d["mint"], "symbol": d.get("symbol", ""), "ts": d["ts"], "frac": d["frac"],
                    "ret": d["ret_pct"], "reason": d.get("reason") or "", "g": d.get("graduated_at"),
                    "graduated": d.get("graduated_at") is not None, "policy": d.get("policy_ret_pct"),
                    "tick": d.get("tick_ret_pct"), "src": (d.get("features") or {}).get("candle_src")})
    return out


async def download(trades: list[dict], cache: Path, base_url: str) -> None:
    cache.mkdir(parents=True, exist_ok=True)
    gt = GeckoTerminal(base_url, rate_per_s=0.4, timeout_s=30.0)
    api = GeckoShadowApi(gt, scheduled=False)
    try:
        for i, t in enumerate(trades):
            f = cache / f"{t['mint']}.json"
            if f.exists():
                continue
            try:
                g = await api.graduated_at(t["mint"])
                cs = await api.candles(t["mint"], int((t["ts"] - 3600) * 1000), t["ts"] + WINDOW_S)
            except Exception as exc:
                print(f"  {t['symbol']}: {exc}", flush=True)
                continue
            f.write_text(json.dumps({"g": g, "candles": cs}))
            print(f"  {i + 1}/{len(trades)} {t['symbol']}: {len(cs)} candles, graduated {g is not None} "
                  f"({api.requests} requests)", flush=True)
    finally:
        await gt.close()


def replay(book, bc, t: dict, candles: list, g: float | None) -> dict | None:
    return replay_variant(t["ts"], t["frac"] * GRAD_PRICE_SOL, t["frac"], {}, ShadowVariant(), candles, g,
                          t["ts"] + WINDOW_S, book.costs, book.stop_pct, book.exit_after_s, book.curve_time_stop_s,
                          with_exit=True, default_entry_frac=bc.buy_frac, skip_mayhem=bc.skip_mayhem,
                          entry_on_close=bc.buy_check_s > 0)


def q(xs: list[float], f: float) -> float:
    s = sorted(xs)
    return s[min(len(s) - 1, int(f * len(s)))]


def report(rows: list[dict], label: str) -> None:
    scored = [x for x in rows if x["res"] is not None and x["res"]["ret"] is not None]
    open_ = sum(x["res"] is None for x in rows)
    none = sum(x["res"] is not None and x["res"]["ret"] is None for x in rows)
    print(f"\n== {label}: {len(rows)} trades; on GeckoTerminal's data {len(scored)} scored, {none} never bought, "
          f"{open_} still open")
    if not scored:
        return
    diffs = [x["res"]["ret"] - x["ret"] for x in scored]
    ad = [abs(d) for d in diffs]
    within = ", ".join(f"{k} {sum(a <= k for a in ad) / len(ad):.0%}" for k in (1, 2, 5))
    print(f"   net %: recorded {statistics.mean(x['ret'] for x in scored):+.2f}, GeckoTerminal "
          f"{statistics.mean(x['res']['ret'] for x in scored):+.2f}; difference {statistics.mean(diffs):+.2f} points a "
          f"trade (sd {statistics.pstdev(diffs):.2f}), median |diff| {q(ad, 0.5):.2f}, p90 {q(ad, 0.9):.2f}, max "
          f"{max(ad):.2f}; within points: {within}")
    print(f"   same exit reason {sum(x['res']['reason'] == x['reason'] for x in scored)}/{len(scored)}; same graduated "
          f"flag {sum(bool(x['res'].get('grad')) == x['graduated'] for x in scored)}/{len(scored)}; same sign "
          f"{sum((x['res']['ret'] > 0) == (x['ret'] > 0) for x in scored)}/{len(scored)}")
    hp = [x for x in scored if x["hyb"] is not None and x["policy"] is not None]
    for name, xs in (("every trade", hp), ("trades whose policy result had no 1-second path",
                                          [x for x in hp if x["tick"] is None])):
        if xs:
            hd = [x["hyb"] - x["policy"] for x in xs]
            print(f"   hybrid on GeckoTerminal's candles vs the recorded policy result, {name}: {len(xs)}, "
                  f"{statistics.mean(hd):+.2f} points a trade, median |diff| {q([abs(d) for d in hd], 0.5):.2f}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--csv", help="an export-shadow CSV")
    ap.add_argument("--journal", help="the bot's journal (memebot.db)")
    ap.add_argument("--days", type=float, default=14.0, help="journal: trades of the last N days")
    ap.add_argument("--until", help="keep only trades whose 7 h window ends before this UTC time")
    ap.add_argument("--n", type=int, default=300, help="trades to sample (seeded)")
    ap.add_argument("--cache", default="/tmp/shadow_fallback_xval")
    ap.add_argument("--config", default="config.yaml")
    ap.add_argument("--detail", action="store_true", help="list the biggest disagreements")
    a = ap.parse_args()
    try:
        cfg = load_config(a.config)
    except Exception:
        cfg = Config()
    trades = from_csv(a.csv) if a.csv else from_journal(a.journal, a.days) if a.journal else []
    if not trades:
        sys.exit("no closed trades: give --csv or --journal")
    cut = min(ts_of(a.until), BLIND_CUT) if a.until else BLIND_CUT
    # always: no result from inside the registered windows is read or printed
    trades = [t for t in trades if t["ts"] + WINDOW_S < cut and (t["g"] is None or t["g"] < cut)]
    random.Random(26).shuffle(trades)
    trades = sorted(trades[:a.n], key=lambda t: t["ts"])
    print(f"{len(trades)} closed trades sampled; downloading what the cache lacks ({a.cache})")
    asyncio.run(download(trades, Path(a.cache), cfg.api.geckoterminal_base_url))
    book, bc = boost_book(cfg, None), cfg.strategies.boost
    rows = []
    for t in trades:
        f = Path(a.cache) / f"{t['mint']}.json"
        if not f.exists():
            continue
        d = json.loads(f.read_text())
        candles = [tuple(c) for c in d["candles"]]
        res = replay(book, bc, t, candles, d["g"])
        hyb = None
        if res and res.get("ret") is not None:
            hyb = res["ret"]
            if d["g"] is not None and res["exit_ts"] >= d["g"] + book.hybrid_at_s and book.hybrid_at_s:
                h = hybrid_on_candles(candles, d["g"], res["entry_px"], res["ret"], book.hybrid_at_s,
                                      book.hybrid_hold_x, book.costs)
                hyb = h[0] if h else None
        rows.append({**t, "g_gt": d["g"], "res": res, "hyb": hyb, "n": len(candles)})
    gs = [x["g_gt"] - x["g"] for x in rows if x["g_gt"] is not None and x["g"] is not None]
    if gs:
        print(f"\ngraduation time, GeckoTerminal's pool record minus the recorded one: {len(gs)} trades, median "
              f"{q(gs, 0.5):+.1f} s, p10 {q(gs, 0.1):+.1f}, p90 {q(gs, 0.9):+.1f}, min {min(gs):+.1f}, "
              f"max {max(gs):+.1f}")
    print(f"recorded graduates {sum(x['graduated'] for x in rows)}, pools GeckoTerminal knows "
          f"{sum(x['g_gt'] is not None for x in rows)} (graduates it lacks: "
          f"{sum(x['graduated'] and x['g_gt'] is None for x in rows)}); trades without any candles "
          f"{sum(x['n'] == 0 for x in rows)}")
    report(rows, "all")
    for reason in sorted({x["reason"] for x in rows}):
        report([x for x in rows if x["reason"] == reason], reason)
    if a.detail:
        print("\nbiggest disagreements:")
        scored = [x for x in rows if x["res"] is not None and x["res"]["ret"] is not None]
        for x in sorted(scored, key=lambda x: -abs(x["res"]["ret"] - x["ret"]))[:20]:
            print(f"  {x['symbol']:>10} {x['mint'][:8]}  recorded {x['ret']:+8.2f} {x['reason']:>15}  GeckoTerminal "
                  f"{x['res']['ret']:+8.2f} {x['res']['reason']:>15}  candles {x['n']}")
        for x in rows:
            if x["res"] is None or x["res"]["ret"] is None:
                print(f"  {x['symbol']:>10} {x['mint'][:8]}  recorded {x['ret']:+8.2f} {x['reason']:>15}  "
                      f"GeckoTerminal {x['res']}  candles {x['n']}")


if __name__ == "__main__":
    main()
