"""Download the public, keyless inputs into the scratch folder (never the repository). PLAN.md section 3.

Usage: python -I fetch.py SOURCE [SOURCE ...]
  coinbase: cb_hourly, cb_minute          binance: bn_spot, bn_perp, bn_funding, bn_premidx, bn_minute
  extra days (after the scored run only): cb_minute_extra YYYY-MM-DD ...   bn_minute_extra YYYY-MM-DD ...
Each source has its own folder; finished files are skipped, so a stopped run can be restarted.
"""
import datetime as dt
import json
import os
import sys
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script's folder
from common import DATA_END, ROOT, WARM_START, event_days, get, sample_days, src  # noqa: E402

VISION = "https://data.binance.vision/data"
CB = "https://api.exchange.coinbase.com/products"
UTC = dt.timezone.utc


def iso(t):
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def months(first, last):
    y, m = first
    while (y, m) <= last:
        yield y, m
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)


def cb_range(prod, gran, a, b, out):
    """Candles of `prod` on [a, b) in windows of 299 steps (one candle of overlap), appended to `out` (jsonl)."""
    step = dt.timedelta(seconds=gran)
    if os.path.exists(out):  # resume after the last window saved
        with open(out) as f:
            pages = [json.loads(line) for line in f if line.strip()]
        if pages:
            a = dt.datetime.fromtimestamp(max(p["end"] for p in pages), UTC)
    while a < b:
        e = min(a + 299 * step, b)
        raw = get(f"{CB}/{prod}/candles?granularity={gran}&start={iso(a)}&end={iso(e)}")
        rows = json.loads(raw) if raw else []
        with open(out, "a") as f:
            f.write(json.dumps({"start": a.timestamp(), "end": e.timestamp(), "rows": rows}) + "\n")
        a = e


def first_candle(prod):
    """The first daily candle of a Coinbase product (to skip years before its listing)."""
    a = dt.datetime(2015, 1, 1, tzinfo=UTC)
    while a < DATA_END.to_pydatetime():
        e = a + dt.timedelta(days=299)
        rows = json.loads(get(f"{CB}/{prod}/candles?granularity=86400&start={iso(a)}&end={iso(e)}") or b"[]")
        if rows:
            return dt.datetime.fromtimestamp(min(r[0] for r in rows), UTC)
        a = e
    return None


def cb_hourly():
    d = src("coinbase_hourly")
    meta_path = os.path.join(d, "first_candles.json")
    meta = json.load(open(meta_path)) if os.path.exists(meta_path) else {}
    for prod in ["BTC-USD", "ETH-USD", "SOL-USD", "USDT-USD"]:
        out = os.path.join(d, f"{prod}-3600.jsonl")
        if os.path.exists(out + ".done"):
            continue
        if prod not in meta:
            fc = first_candle(prod)
            meta[prod] = fc.isoformat()
            json.dump(meta, open(meta_path, "w"))
        start = max(WARM_START.to_pydatetime(), dt.datetime.fromisoformat(meta[prod]).replace(hour=0))
        cb_range(prod, 3600, start, DATA_END.to_pydatetime(), out)
        open(out + ".done", "w").close()
        print(prod, "hourly done; first daily candle", meta[prod], flush=True)


def _cb_minute_days(days, folder):
    d = src(folder)
    meta = json.load(open(os.path.join(ROOT, "coinbase_hourly", "first_candles.json")))
    usdt_first = dt.datetime.fromisoformat(meta["USDT-USD"]).date()
    for day in sorted(set(days)):
        for prod in ["BTC-USD", "USDT-USD"]:
            if prod == "USDT-USD" and day < usdt_first:
                continue
            out = os.path.join(d, f"{prod}-60-{day.isoformat()}.jsonl")
            if os.path.exists(out + ".done"):
                continue
            a = dt.datetime(day.year, day.month, day.day, tzinfo=UTC)
            cb_range(prod, 60, a, a + dt.timedelta(days=1), out)
            open(out + ".done", "w").close()
    print(folder, "done:", len(set(days)), "days", flush=True)


def cb_minute():
    _cb_minute_days(list(sample_days()) + list(event_days()), "coinbase_minute")


def fetch_zip(url, dest):
    if os.path.exists(dest) and os.path.getsize(dest) > 0:
        return "skip"
    b = get(url)
    if b is None:
        return "404"
    tmp = dest + ".part"
    with open(tmp, "wb") as f:
        f.write(b)
    zipfile.ZipFile(tmp).testzip()  # a broken download fails loudly here
    os.rename(tmp, dest)
    return "ok"


def run(jobs, label):
    n = {"ok": 0, "skip": 0, "404": 0}
    missing = []
    for url, dest in jobs:
        r = fetch_zip(url, dest)
        n[r] += 1
        if r == "404":
            missing.append(os.path.basename(dest))
    print(label, n, "missing:", missing[:40], flush=True)


NOV = [f"2026-11-{x:02d}" for x in range(1, 30)]


def bn_spot():
    d = src("binance_spot")
    first = {"BTCUSDT": (2019, 9), "ETHUSDT": (2019, 9), "SOLUSDT": (2020, 8), "USDCUSDT": (2019, 9)}
    jobs = []
    for s, f in first.items():
        for y, m in months(f, (2026, 10)):
            jobs.append((f"{VISION}/spot/monthly/klines/{s}/1h/{s}-1h-{y}-{m:02d}.zip",
                         os.path.join(d, f"{s}-1h-{y}-{m:02d}.zip")))
        for day in NOV:
            jobs.append((f"{VISION}/spot/daily/klines/{s}/1h/{s}-1h-{day}.zip", os.path.join(d, f"{s}-1h-{day}.zip")))
    run(jobs, "bn_spot")


def bn_perp():
    d = src("binance_perp")
    first = {"BTCUSDT": (2020, 1), "ETHUSDT": (2020, 1), "SOLUSDT": (2020, 9)}
    jobs = []
    for s, f in first.items():
        for y, m in months(f, (2026, 10)):
            jobs.append((f"{VISION}/futures/um/monthly/klines/{s}/1h/{s}-1h-{y}-{m:02d}.zip",
                         os.path.join(d, f"{s}-1h-{y}-{m:02d}.zip")))
        for day in NOV:
            jobs.append((f"{VISION}/futures/um/daily/klines/{s}/1h/{s}-1h-{day}.zip",
                         os.path.join(d, f"{s}-1h-{day}.zip")))
    run(jobs, "bn_perp")


def bn_funding():
    d = src("binance_funding")
    first = {"BTCUSDT": (2020, 1), "ETHUSDT": (2020, 1), "SOLUSDT": (2020, 9)}
    jobs = [(f"{VISION}/futures/um/monthly/fundingRate/{s}/{s}-fundingRate-{y}-{m:02d}.zip",
             os.path.join(d, f"{s}-fundingRate-{y}-{m:02d}.zip"))
            for s, f in first.items() for y, m in months(f, (2026, 10))]
    run(jobs, "bn_funding")


def bn_premidx():
    d = src("binance_premidx")
    jobs = []
    for s in ["BTCUSDT", "ETHUSDT", "SOLUSDT"]:
        for m in ["2026-09", "2026-10"]:
            jobs.append((f"{VISION}/futures/um/monthly/premiumIndexKlines/{s}/1m/{s}-1m-{m}.zip",
                         os.path.join(d, f"{s}-1m-{m}.zip")))
        for day in NOV:
            jobs.append((f"{VISION}/futures/um/daily/premiumIndexKlines/{s}/1m/{s}-1m-{day}.zip",
                         os.path.join(d, f"{s}-1m-{day}.zip")))
    run(jobs, "bn_premidx")


def _bn_minute_days(days, folder):
    d = src(folder)
    jobs = [(f"{VISION}/spot/daily/klines/{s}/1m/{s}-1m-{day.isoformat()}.zip",
             os.path.join(d, f"{s}-1m-{day.isoformat()}.zip"))
            for day in sorted(set(days)) for s in ["BTCUSDT", "USDCUSDT"]]
    run(jobs, folder)


def bn_minute():
    _bn_minute_days(list(sample_days()) + list(event_days()), "binance_minute")


if __name__ == "__main__":
    args = sys.argv[1:]
    if args and args[0] in ("cb_minute_extra", "bn_minute_extra"):
        days = [dt.date.fromisoformat(x) for x in args[1:]]
        if args[0] == "cb_minute_extra":
            _cb_minute_days(days, "coinbase_minute_extra")
        else:
            _bn_minute_days(days, "binance_minute_extra")
    else:
        for s in args:
            {"cb_hourly": cb_hourly, "cb_minute": cb_minute, "bn_spot": bn_spot, "bn_perp": bn_perp,
             "bn_funding": bn_funding, "bn_premidx": bn_premidx, "bn_minute": bn_minute}[s]()
    print("finished", args[:3], flush=True)
