"""Download prices (public, keyless): Binance spot daily candles, a cross-check sample from data.binance.vision,
USD-M perpetual daily candles and funding (data.binance.vision archive), Treasury bill rates, SPY (comparison).

  python -I fetch_prices.py spot      -> <scratch>/spot/<SYM>.csv         (date,open,close,quote_volume)
  python -I fetch_prices.py check     -> <scratch>/vision_check/*.csv     (random coin-months, monthly zips)
  python -I fetch_prices.py perps     -> <scratch>/perp/<SYM>.csv, <scratch>/funding/<SYM>.csv
                                         (symbols and months from perps_needed.json, written by prepare.py)
  python -I fetch_prices.py tbill     -> <scratch>/tbill/<year>.csv
  python -I fetch_prices.py spy       -> <scratch>/spy/spy.json
"""
import csv
import io
import json
import os
import random
import re
import sys
import zipfile
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I leaves the script's folder off the path
from coins import CANDIDATES  # noqa: E402
from common import HERE, SCRATCH, get, load  # noqa: E402

API = "https://data-api.binance.vision/api/v3/klines"
VISION = "https://data.binance.vision/data"
T0 = int(datetime(2017, 7, 1, tzinfo=timezone.utc).timestamp() * 1000)
T1 = int(datetime(2026, 11, 30, tzinfo=timezone.utc).timestamp() * 1000)  # last candle: Sunday Nov 29, 2026


def kept_coins():
    return load(HERE / "decisions.json")["kept"]


def spot_symbols():
    kept = set(kept_coins())
    return [(c, s) for c, spot, perp, tt in CANDIDATES if c in kept for s in spot]


def day(ms):
    return datetime.fromtimestamp(ms / 1000, tz=timezone.utc).strftime("%Y-%m-%d")


def spot():
    d = SCRATCH / "spot"
    d.mkdir(parents=True, exist_ok=True)
    for coin, sym in spot_symbols():
        f = d / f"{sym}.csv"
        if f.exists():
            continue
        rows, t = [], T0
        while t < T1:
            b = get(f"{API}?symbol={sym}&interval=1d&startTime={t}&limit=1000", gap=0.5, ok404=True)
            k = [] if b is None else json.loads(b)
            if not isinstance(k, list) or not k:
                break
            rows += [r for r in k if r[0] < T1]
            t = k[-1][0] + 86_400_000
            if len(k) < 1000:
                break
        tmp = f.with_suffix(".part")
        tmp.write_text("date,open,close,quote_volume\n" +
                       "".join(f"{day(r[0])},{r[1]},{r[4]},{r[7]}\n" for r in rows))
        tmp.rename(f)
        print(coin, sym, len(rows), "days", flush=True)


def unzip_csv(b):
    z = zipfile.ZipFile(io.BytesIO(b))
    return list(csv.reader(io.StringIO(z.read(z.namelist()[0]).decode())))


def check(n=16, seed=7):
    """Random (symbol, month) pairs among the downloaded spot files, re-read from the monthly zip archive."""
    d = SCRATCH / "vision_check"
    d.mkdir(parents=True, exist_ok=True)
    rng = random.Random(seed)
    pairs = []
    for coin, sym in spot_symbols():
        f = SCRATCH / "spot" / f"{sym}.csv"
        months = sorted({r["date"][:7] for r in csv.DictReader(f.open())} - {"2026-11"}) if f.exists() else []
        pairs += [(sym, m) for m in months]
    for sym, m in rng.sample(pairs, n):
        b = get(f"{VISION}/spot/monthly/klines/{sym}/1d/{sym}-1d-{m}.zip", gap=0.5, ok404=True)
        if b is None:
            print("missing", sym, m)
            continue
        rows = [r for r in unzip_csv(b) if r and r[0].isdigit()]
        with open(d / f"{sym}_{m}.csv", "w") as fh:
            fh.write("date,open,close,quote_volume\n")
            for r in rows:
                ms = int(r[0])
                ms = ms // 1000 if ms > 10**14 else ms  # 2025+ files are in microseconds
                fh.write(f"{day(ms)},{r[1]},{r[4]},{r[7]}\n")
        print("check", sym, m, len(rows), flush=True)


def months_listed(prefix):
    """Months with a monthly zip under an archive folder (file names only, from the bucket listing)."""
    url = f"https://s3-ap-northeast-1.amazonaws.com/data.binance.vision?prefix={prefix}"
    out, marker = set(), ""
    while True:
        x = get(url + (f"&marker={marker}" if marker else ""), gap=0.5).decode()
        keys = re.findall(r"<Key>([^<]+)</Key>", x)
        out |= {k[-11:-4] for k in keys if k.endswith(".zip")}
        if "<IsTruncated>true</IsTruncated>" not in x or not keys:
            return sorted(out)
        marker = keys[-1]


def perps():
    need = load(HERE / "perps_needed.json")["symbols"]
    dk, df = SCRATCH / "perp", SCRATCH / "funding"
    dk.mkdir(parents=True, exist_ok=True)
    df.mkdir(parents=True, exist_ok=True)
    for sym in need:
        fk, ff = dk / f"{sym}.csv", df / f"{sym}.csv"
        if fk.exists() and ff.exists():
            continue
        months = months_listed(f"data/futures/um/monthly/klines/{sym}/1d/")
        print(sym, "months listed:", len(months), months[:1], months[-1:], flush=True)
        krows, frows = [], []
        for m in months:
            b = get(f"{VISION}/futures/um/monthly/klines/{sym}/1d/{sym}-1d-{m}.zip", gap=0.25, ok404=True)
            for r in (unzip_csv(b) if b else []):
                if r and r[0].isdigit():
                    ms = int(r[0])
                    ms = ms // 1000 if ms > 10**14 else ms
                    krows.append(f"{day(ms)},{r[1]},{r[4]},{r[7]}\n")
            b = get(f"{VISION}/futures/um/monthly/fundingRate/{sym}/{sym}-fundingRate-{m}.zip", gap=0.25,
                    ok404=True)
            for r in (unzip_csv(b) if b else []):
                if r and r[0].isdigit():
                    ms = int(r[0])
                    ms = ms // 1000 if ms > 10**14 else ms
                    frows.append(f"{ms},{r[2]}\n")
        tmp = fk.with_suffix(".part")
        tmp.write_text("date,open,close,quote_volume\n" + "".join(sorted(set(krows))))
        tmp.rename(fk)
        tmp = ff.with_suffix(".part")
        tmp.write_text("time_ms,rate\n" + "".join(sorted(set(frows))))
        tmp.rename(ff)
        print(sym, len(months), "months:", len(krows), "candles,", len(frows), "funding", flush=True)


def tbill():
    d = SCRATCH / "tbill"
    d.mkdir(parents=True, exist_ok=True)
    for y in range(2017, 2027):
        f = d / f"{y}.csv"
        if f.exists():
            continue
        url = ("https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/"
               f"{y}/all?type=daily_treasury_bill_rates&field_tdr_date_value={y}&page&_format=csv")
        f.write_bytes(get(url, gap=1.0))
        print("tbill", y, flush=True)


def spy():
    d = SCRATCH / "spy"
    d.mkdir(parents=True, exist_ok=True)
    p1 = int(datetime(2023, 12, 1, tzinfo=timezone.utc).timestamp())
    p2 = int(datetime(2026, 12, 1, tzinfo=timezone.utc).timestamp())
    url = (f"https://query1.finance.yahoo.com/v8/finance/chart/SPY?period1={p1}&period2={p2}&interval=1d"
           "&events=div&includeAdjustedClose=true")
    (d / "spy.json").write_bytes(get(url, gap=1.0))
    print("spy saved", flush=True)


if __name__ == "__main__":
    {"spot": spot, "check": check, "perps": perps, "tbill": tbill, "spy": spy}[sys.argv[1]]()
