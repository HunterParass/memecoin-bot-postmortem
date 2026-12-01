"""Download what the study needs (public, keyless, gently). Re-running skips files already on disk.

Usage: python -I fetch.py universe   (HL meta + BN funding listings + HL daily candles of every candidate ->
                                      universe.json; names and volumes only, no funding)
       python -I fetch.py hl         (HL hourly funding and daily candles for the universe)
       python -I fetch.py binance    (BN funding, daily perp candles, 1-minute premium index for the rebuild)
       python -I fetch.py deribit    (Deribit BTC/ETH hourly funding: description only)
       python -I fetch.py rates      (US Treasury bills; Aave v3 USDC; BN spot BTC and SOL daily closes)
       python -I fetch.py mark SYM YYYY-MM   (BN mark-price daily candles: only when the liquidation check asks)
"""
import json
import os
import sys
import zipfile

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script dir
from common import DERIBIT, HERE, SPOT_API, TREASURY, VISION, get, hl_post, months, raw_dir, s3_list

HL_START = pd.Timestamp("2023-05-12")
LAST_DAY = pd.Timestamp("2026-11-29")
RANK_FROM, RANK_TO = pd.Timestamp("2025-07-03"), pd.Timestamp("2025-09-30")
CORE = ["BTC", "ETH", "SOL"]
# PLAN section 2, fixed before any funding, price or volume was read (names only)
MEMES = {"DOGE", "SHIB", "PEPE", "BONK", "FLOKI", "WIF", "BOME", "MEME", "PEOPLE", "MYRO", "POPCAT", "NOT", "TURBO",
         "BRETT", "MEW", "HMSTR", "CATI", "DOGS", "NEIRO", "NEIROETH", "GOAT", "MOODENG", "PNUT", "CHILLGUY", "AI16Z",
         "ZEREBRO", "GRIFFAIN", "SPX", "TRUMP", "MELANIA", "VINE", "TST", "PENGU", "AIXBT", "FARTCOIN", "PUMP",
         "USELESS", "DOOD", "ANIME", "MOG", "BABYDOGE", "PURR", "JELLY", "LAUNCHCOIN", "YZY", "CASHCAT", "HPOS",
         "BROCCOLI", "MUBARAK"}
PEGGED = {"PAXG", "USTC", "XAUT", "USDC", "USDT", "USDE", "FDUSD", "TUSD", "DAI"}
LLAMA_AAVE = "aa70268e-4b52-42bf-a116-608b370f9501"


def ms(t):
    return int(pd.Timestamp(t).timestamp() * 1000)


def save(url, dest, check_zip=True):
    if dest.exists() and dest.stat().st_size > 0:
        return "skip"
    b = get(url, ok404=True)
    if b is None:
        return "404"
    tmp = dest.with_suffix(".part")
    tmp.write_bytes(b)
    if check_zip:
        zipfile.ZipFile(tmp).testzip()  # a broken download fails loudly here
    tmp.rename(dest)
    return "ok"


def hl_candles(coin, folder):
    dest = raw_dir(folder) / f"{coin}-1d.json"
    if not dest.exists():
        b = hl_post({"type": "candleSnapshot", "req": {"coin": coin, "interval": "1d", "startTime": ms("2023-05-01"),
                                                         "endTime": ms(LAST_DAY + pd.Timedelta(days=2))}})
        dest.write_bytes(b)
    return json.loads(dest.read_text())


def excluded(name):
    if name in MEMES:
        return "memecoin (fixed list)"
    if len(name) > 1 and name[0] == "k" and name[1:2].isupper():
        return "memecoin (k prefix)"
    if name.startswith("1000"):
        return "memecoin (1000 prefix)"
    if name in PEGGED:
        return "stablecoin or gold token"
    return None


def do_universe():
    d = raw_dir("hl_meta")
    f = d / "meta.json"
    if not f.exists():
        f.write_bytes(hl_post({"type": "meta"}))
    meta = json.loads(f.read_text())
    lst = raw_dir("bn_listing") / "funding_symbols.json"
    if not lst.exists():
        lst.write_text(json.dumps(s3_list("data/futures/um/monthly/fundingRate/")))
    bn = {s.rstrip("/").rsplit("/", 1)[1] for s in json.loads(lst.read_text())}
    cands, skipped = [], []
    for a in meta["universe"]:
        n = a["name"]
        why = None if n + "USDT" in bn else "no Binance USD-M <NAME>USDT contract"
        why = why or excluded(n)
        if why:
            skipped.append({"name": n, "why": why})
        else:
            cands.append(a)
    print("candidates:", len(cands), "skipped:", len(skipped), flush=True)
    ranked = []
    for i, a in enumerate(cands, 1):
        n, sym = a["name"], a["name"] + "USDT"
        keys = s3_list(f"data/futures/um/monthly/fundingRate/{sym}/{sym}-fundingRate-2025-", delimiter=False)
        have = {k[-11:-4] for k in keys if k.endswith(".zip")}
        if not {"2025-07", "2025-08", "2025-09", "2025-10"} <= have:
            skipped.append({"name": n, "why": "no BN funding files for all of Jul-Oct 2025"})
            continue
        c = pd.DataFrame(hl_candles(n, "hl_candles_rank"))
        if c.empty:
            skipped.append({"name": n, "why": "no HL daily candles"})
            continue
        c["day"] = pd.to_datetime(c["t"], unit="ms")
        w = c[(c["day"] >= RANK_FROM) & (c["day"] <= RANK_TO)]
        traded = w[w["n"].astype(int) > 0]
        if len(traded) < (RANK_TO - RANK_FROM).days + 1:
            skipped.append({"name": n, "why": f"HL traded on {len(traded)} of 90 ranking days"})
            continue
        vol = float((w["v"].astype(float) * w["c"].astype(float)).sum())
        ranked.append({"name": n, "binance": sym, "hl_notional_volume_90d_usd": round(vol),
                       "hl_max_leverage": a["maxLeverage"], "hl_sz_decimals": a["szDecimals"]})
        if i % 20 == 0:
            print(f"  {i}/{len(cands)}", flush=True)
    ranked.sort(key=lambda r: -r["hl_notional_volume_90d_usd"])
    for k, r in enumerate(ranked, 1):
        r["rank"] = k
    top = [r["name"] for r in ranked[:10]]
    out = {"rule": "PLAN.md section 2: shared HL/BN perps, memecoins and pegged tokens excluded, traded on HL every "
                   "day Jul 3 - Sep 30, 2025, BN funding files Jul-Oct 2025; top 10 by HL notional volume "
                   "(base volume x close, summed over those 90 days)",
           "top10": top, "core": CORE, "ranked": ranked, "skipped": skipped,
           "hl_meta": {a["name"]: {"maxLeverage": a["maxLeverage"], "szDecimals": a["szDecimals"]}
                       for a in meta["universe"] if a["name"] in set(top) | set(CORE)}}
    (HERE / "universe.json").write_text(json.dumps(out, indent=1) + "\n")
    print("top 10:", top)


def coins():
    u = json.loads((HERE / "universe.json").read_text())
    return list(dict.fromkeys(u["core"] + u["top10"]))


def do_hl():
    end = ms(LAST_DAY + pd.Timedelta(days=1, hours=1))
    for coin in coins():
        d = raw_dir("hl_funding")
        t, pages = ms(HL_START), 0
        while t < end:
            dest = d / f"{coin}-{t}.json"
            if dest.exists():
                rows = json.loads(dest.read_text())
            else:
                b = hl_post({"type": "fundingHistory", "coin": coin, "startTime": t, "endTime": end})
                rows = json.loads(b)
                if rows:
                    dest.write_bytes(b)
            pages += 1
            if not rows:
                break
            t = rows[-1]["time"] + 1
            if len(rows) < 500:
                break
        hl_candles(coin, "hl_candles")
        print(coin, "HL funding pages", pages, flush=True)


def do_binance():
    nov = [f"2026-11-{d:02d}" for d in range(1, LAST_DAY.day + 1)]
    for coin in coins():
        sym = coin + "USDT"
        jobs = []
        for m in months("2023-05", "2026-10"):
            jobs.append((f"{VISION}/data/futures/um/monthly/fundingRate/{sym}/{sym}-fundingRate-{m}.zip",
                         raw_dir("bn_funding") / f"{sym}-fundingRate-{m}.zip"))
            jobs.append((f"{VISION}/data/futures/um/monthly/klines/{sym}/1d/{sym}-1d-{m}.zip",
                         raw_dir("bn_perp") / f"{sym}-1d-{m}.zip"))
        for day in nov:
            jobs.append((f"{VISION}/data/futures/um/daily/klines/{sym}/1d/{sym}-1d-{day}.zip",
                         raw_dir("bn_perp") / f"{sym}-1d-{day}.zip"))
        for m in ("2026-09", "2026-10"):
            jobs.append((f"{VISION}/data/futures/um/monthly/premiumIndexKlines/{sym}/1m/{sym}-1m-{m}.zip",
                         raw_dir("bn_premium1m") / f"{sym}-1m-{m}.zip"))
        for day in nov:
            jobs.append((f"{VISION}/data/futures/um/daily/premiumIndexKlines/{sym}/1m/{sym}-1m-{day}.zip",
                         raw_dir("bn_premium1m") / f"{sym}-1m-{day}.zip"))
        n = {"ok": 0, "skip": 0, "404": 0}
        for url, dest in jobs:
            n[save(url, dest)] += 1
        print(sym, n, flush=True)


def do_deribit():
    d = raw_dir("deribit")
    for inst in ("BTC-PERPETUAL", "ETH-PERPETUAL"):
        for m in months("2023-05", "2026-11"):
            dest = d / f"{inst}-funding-{m}.json"
            if dest.exists():
                continue
            t0 = pd.Timestamp(m + "-01")
            t1 = min(t0 + pd.offsets.MonthBegin(1), LAST_DAY + pd.Timedelta(days=1))
            dest.write_bytes(get(f"{DERIBIT}/get_funding_rate_history?instrument_name={inst}"
                                 f"&start_timestamp={ms(t0)}&end_timestamp={ms(t1)}"))
        print(inst, "done", flush=True)


def do_rates():
    d = raw_dir("treasury")
    for y in range(2023, 2027):
        dest = d / f"bills-{y}.csv"
        if not dest.exists():
            dest.write_bytes(get(TREASURY.format(y=y)))
    dest = raw_dir("llama") / "aave_v3_usdc.json"
    if not dest.exists():
        dest.write_bytes(get(f"https://yields.llama.fi/chart/{LLAMA_AAVE}"))
    d = raw_dir("bn_spot")
    for sym in ("BTCUSDT", "SOLUSDT"):
        start = pd.Timestamp("2023-05-01")
        while start <= LAST_DAY:
            dest = d / f"{sym}-{start:%Y%m%d}.json"
            if not dest.exists():
                end = min(start + pd.Timedelta(days=999), LAST_DAY)
                dest.write_bytes(get(f"{SPOT_API}?symbol={sym}&interval=1d&startTime={ms(start)}"
                                     f"&endTime={ms(end + pd.Timedelta(hours=23))}&limit=1000"))
            start += pd.Timedelta(days=1000)
    print("rates done", flush=True)


def do_mark(sym, month):
    d = raw_dir("bn_mark")
    if month == "2026-11":
        for day in range(1, LAST_DAY.day + 1):
            save(f"{VISION}/data/futures/um/daily/markPriceKlines/{sym}/1d/{sym}-1d-2026-11-{day:02d}.zip",
                 d / f"{sym}-1d-2026-11-{day:02d}.zip")
        return
    print(save(f"{VISION}/data/futures/um/monthly/markPriceKlines/{sym}/1d/{sym}-1d-{month}.zip",
               d / f"{sym}-1d-{month}.zip"))


if __name__ == "__main__":
    what = sys.argv[1]
    {"universe": do_universe, "hl": do_hl, "binance": do_binance, "deribit": do_deribit, "rates": do_rates}.get(
        what, lambda: do_mark(sys.argv[2], sys.argv[3]))()
