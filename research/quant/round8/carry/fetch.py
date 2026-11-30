"""Download what the study needs (public, keyless, ~1 request a second). Re-running skips files already on disk.

Usage: python -I fetch.py universe   (CoinMarketCap's 2022-11-27 snapshot -> universe.json; names and ranks only)
       python -I fetch.py binance    (spot candles via the public market-data API; perp candles, funding and the
                                      1-minute premium index from data.binance.vision)
       python -I fetch.py deribit    (hourly funding and 1-hour perp candles, BTC and ETH)
       python -I fetch.py rates      (US Treasury bill rates; DefiLlama USDC lending and sUSDe)
       python -I fetch.py mark SYM YYYY-MM   (mark-price daily candles: only when the liquidation check asks)
"""
import json
import os
import re
import sys
import urllib.error
import zipfile

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script dir
from common import DERIBIT, HERE, LAST_DAY, SPOT_API, VISION, get, raw_dir, s3_list, universe

SNAPSHOT = "https://coinmarketcap.com/historical/20221127/"
SNAPSHOT_API = ("https://api.coinmarketcap.com/data-api/v3/cryptocurrency/listings/historical"
                "?date=2022-11-27&limit=60&start=1&convertId=2781")
N_UNIVERSE = 15
# PLAN section 5, rules 1-3 (fixed before any data). Names are CoinMarketCap symbols.
STABLE_OR_GOLD = {"USDT", "USDC", "BUSD", "DAI", "TUSD", "USDP", "USDD", "GUSD", "FRAX", "PAXG", "XAUT", "USDN",
                  "FEI", "LUSD", "EURS", "EURT", "USTC", "UST", "PAX", "HUSD", "SUSD", "USDJ", "XSGD", "EUROC"}
WRAPPED_OR_STAKED = {"WBTC", "STETH", "WETH", "WBNB", "HBTC", "RETH", "CBETH", "FRXETH", "BTCB", "RENBTC", "WTRX",
                     "WEMIX_W", "SETH2", "ANKRETH", "BETH"}
MEMECOINS = {"DOGE", "SHIB", "FLOKI", "BABYDOGE", "ELON", "SAMO", "AKITA", "KISHU", "LEASH", "BONE", "PEOPLE"}

LLAMA = {"aave_v3_usdc": "aa70268e-4b52-42bf-a116-608b370f9501",
         "compound_v2_usdc": "cefa9bb8-c230-459a-a855-3b94e96acd8c",
         "susde": "66985a81-9c51-46ca-9977-42b4fe7bc6df"}
TREASURY = ("https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/"
            "{y}/all?type=daily_treasury_bill_rates&field_tdr_date_value={y}&page&_format=csv")


def months(first, last):
    y, m = map(int, first.split("-"))
    ly, lm = map(int, last.split("-"))
    while (y, m) <= (ly, lm):
        yield f"{y:04d}-{m:02d}"
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)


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


def run(jobs, label):
    n = {"ok": 0, "skip": 0, "404": 0}
    for i, (url, dest) in enumerate(jobs, 1):
        n[save(url, dest)] += 1
        if i % 200 == 0 or i == len(jobs):
            print(f"{label}: {i}/{len(jobs)} {n}", flush=True)
    return n


def key_exists(key):
    return key in s3_list(key, delimiter=False)


def do_universe():
    """The snapshot page renders only its first 20 rows; its data come from CMC's public listing API (same date)."""
    d = raw_dir("cmc")
    f = d / "api.json"
    if not f.exists():
        f.write_bytes(get(SNAPSHOT_API))
    ranked = [{"rank": int(x["cmcRank"]), "symbol": x["symbol"], "name": x["name"],
               "tags": [t if isinstance(t, str) else t.get("slug", "") for t in (x.get("tags") or [])]}
              for x in json.loads(f.read_text())["data"]]
    ranked.sort(key=lambda c: c["rank"])
    coins, skipped = [], []
    for c in ranked:
        s = c["symbol"].upper()
        why = ("stablecoin or gold token" if s in STABLE_OR_GOLD else "wrapped or staked copy" if s in WRAPPED_OR_STAKED
               else "memecoin (excluded by rule)" if s in MEMECOINS or "memes" in c["tags"] else None)
        if why is None:
            sym = s + "USDT"
            spot = key_exists(f"data/spot/monthly/klines/{sym}/1d/{sym}-1d-2022-11.zip")
            perp = key_exists(f"data/futures/um/monthly/klines/{sym}/1d/{sym}-1d-2022-11.zip")
            if not (spot and perp):
                why = f"no Binance {'spot' if not spot else ''}{' and ' if not spot and not perp else ''}" \
                      f"{'USD-M perp' if not perp else ''} {sym} in Nov 2022"
        if why:
            skipped.append({**{k: v for k, v in c.items() if k != "tags"}, "why": why})
        else:
            coins.append({**{k: v for k, v in c.items() if k != "tags"}, "binance": s + "USDT"})
        print(c["rank"], s, "->", why or "IN", flush=True)
        if len(coins) == N_UNIVERSE:
            break
    out = {"rule": "PLAN.md section 5: CoinMarketCap snapshot 2022-11-27, first 15 eligible coins by rank",
           "source": [SNAPSHOT, SNAPSHOT_API], "coins": coins, "skipped": skipped}
    (HERE / "universe.json").write_text(json.dumps(out, indent=1) + "\n")
    print("universe:", [c["binance"] for c in coins])


def first_month(prefix, sym, kind):
    keys = [k for k in s3_list(prefix, delimiter=False) if k.endswith(".zip")]
    ms = sorted(re.search(r"(\d{4}-\d{2})\.zip$", k).group(1) for k in keys)
    print(f"{sym} {kind}: {len(ms)} monthly files, {ms[0] if ms else None} .. {ms[-1] if ms else None}", flush=True)
    return ms


def do_binance():
    nov = [f"2026-11-{d:02d}" for d in range(1, LAST_DAY.day + 1)]
    for c in universe():
        sym = c["binance"]
        # spot candles from the public market-data API (1,000 days a request), as JSON; a delisted symbol (the API
        # answers 400) falls back to the archive's monthly spot files
        d = raw_dir("binance_spot")
        start = pd.Timestamp("2019-12-01")
        jobs, delisted = [], False
        while start <= LAST_DAY and not delisted:
            dest = d / f"{sym}-{start:%Y%m%d}.json"
            if not dest.exists():
                end = min(start + pd.Timedelta(days=999), LAST_DAY)
                ms0, ms1 = int(start.timestamp() * 1000), int((end + pd.Timedelta(hours=23)).timestamp() * 1000)
                try:
                    b = get(f"{SPOT_API}?symbol={sym}&interval=1d&startTime={ms0}&endTime={ms1}&limit=1000")
                    dest.write_bytes(b)
                except urllib.error.HTTPError as e:
                    if e.code != 400:
                        raise
                    delisted = True
            start += pd.Timedelta(days=1000)
        if delisted:
            for f in d.glob(f"{sym}-*.json"):
                f.unlink()
            da = raw_dir("binance_spot_archive")
            for m in first_month(f"data/spot/monthly/klines/{sym}/1d/", sym, "spot klines (archive)"):
                if m >= "2019-12":
                    jobs.append((f"{VISION}/data/spot/monthly/klines/{sym}/1d/{sym}-1d-{m}.zip",
                                 da / f"{sym}-1d-{m}.zip"))
        d = raw_dir("binance_perp")
        for m in first_month(f"data/futures/um/monthly/klines/{sym}/1d/", sym, "perp klines"):
            if m <= "2026-10":
                jobs.append((f"{VISION}/data/futures/um/monthly/klines/{sym}/1d/{sym}-1d-{m}.zip",
                             d / f"{sym}-1d-{m}.zip"))
        for day in nov:
            jobs.append((f"{VISION}/data/futures/um/daily/klines/{sym}/1d/{sym}-1d-{day}.zip",
                         d / f"{sym}-1d-{day}.zip"))
        d = raw_dir("binance_funding")
        for m in first_month(f"data/futures/um/monthly/fundingRate/{sym}/", sym, "funding"):
            if m <= "2026-10":
                jobs.append((f"{VISION}/data/futures/um/monthly/fundingRate/{sym}/{sym}-fundingRate-{m}.zip",
                             d / f"{sym}-fundingRate-{m}.zip"))
        d = raw_dir("binance_premium1m")
        for m in ("2026-09", "2026-10"):
            jobs.append((f"{VISION}/data/futures/um/monthly/premiumIndexKlines/{sym}/1m/{sym}-1m-{m}.zip",
                         d / f"{sym}-1m-{m}.zip"))
        for day in nov:
            jobs.append((f"{VISION}/data/futures/um/daily/premiumIndexKlines/{sym}/1m/{sym}-1m-{day}.zip",
                         d / f"{sym}-1m-{day}.zip"))
        print(sym, run(jobs, sym), flush=True)


def do_deribit():
    d = raw_dir("deribit")
    for inst in ("BTC-PERPETUAL", "ETH-PERPETUAL"):
        for m in months("2019-12", "2026-11"):
            dest = d / f"{inst}-funding-{m}.json"
            if dest.exists():
                continue
            t0 = pd.Timestamp(m + "-01")
            t1 = min(t0 + pd.offsets.MonthBegin(1), LAST_DAY + pd.Timedelta(days=1))
            url = (f"{DERIBIT}/get_funding_rate_history?instrument_name={inst}"
                   f"&start_timestamp={int(t0.timestamp() * 1000)}&end_timestamp={int(t1.timestamp() * 1000)}")
            dest.write_bytes(get(url))
        # Deribit's 1D candles run 08:00-08:00 UTC, so UTC-day closes and highs are built from 1-hour candles
        for m in months("2019-12", "2026-11"):
            dest = d / f"{inst}-1h-{m}.json"
            if dest.exists():
                continue
            t0 = pd.Timestamp(m + "-01")
            t1 = min(t0 + pd.offsets.MonthBegin(1), LAST_DAY + pd.Timedelta(days=1))
            url = (f"{DERIBIT}/get_tradingview_chart_data?instrument_name={inst}&resolution=60"
                   f"&start_timestamp={int(t0.timestamp() * 1000)}&end_timestamp={int(t1.timestamp() * 1000)}")
            dest.write_bytes(get(url))
        print(inst, "done", flush=True)


def do_rates():
    d = raw_dir("treasury")
    for y in range(2019, 2027):
        dest = d / f"bills-{y}.csv"
        if not dest.exists():
            dest.write_bytes(get(TREASURY.format(y=y)))
    d = raw_dir("llama")
    for name, pool in LLAMA.items():
        dest = d / f"{name}.json"
        if not dest.exists():
            dest.write_bytes(get(f"https://yields.llama.fi/chart/{pool}"))
    print("rates done", flush=True)


def do_mark(sym, month):
    d = raw_dir("binance_mark")
    url = f"{VISION}/data/futures/um/monthly/markPriceKlines/{sym}/1d/{sym}-1d-{month}.zip"
    if month == "2026-11":
        for day in range(1, LAST_DAY.day + 1):
            save(f"{VISION}/data/futures/um/daily/markPriceKlines/{sym}/1d/{sym}-1d-2026-11-{day:02d}.zip",
                 d / f"{sym}-1d-2026-11-{day:02d}.zip")
        return
    print(save(url, d / f"{sym}-1d-{month}.zip"))


if __name__ == "__main__":
    what = sys.argv[1]
    {"universe": do_universe, "binance": do_binance, "deribit": do_deribit, "rates": do_rates}.get(
        what, lambda: do_mark(sys.argv[2], sys.argv[3]))()
