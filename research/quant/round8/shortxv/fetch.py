"""Downloads for the cross-venue short study (public, keyless, about one request a second per host).

Each source goes into its own folder under the scratch root (common.SCRATCH); nothing here goes into the repo.

  python -I fetch.py okx_inst              OKX's live swap list (names, list times, categories)
  python -I fetch.py okx_funding A B       OKX daily all-swap funding files for days A..B (YYYY-MM-DD)
  python -I fetch.py okx_tiers FILE        OKX isolated position tiers for the swap families in FILE (one a line)
  python -I fetch.py okx_api FILE          OKX daily candles (1Dutc) for live swaps: FILE = JSON [[instId, a, b], ...]
  python -I fetch.py okx_files FILE        OKX monthly 1-minute files -> UTC days: FILE = JSON [[instId, YYYY-MM]]
  python -I fetch.py hl_meta               Hyperliquid perp meta
  python -I fetch.py hl_candles FILE       Hyperliquid daily candles from 2023 for the coins in FILE (one a line)
  python -I fetch.py hl_funding FILE       Hyperliquid hourly funding: FILE = JSON [[coin, a, b], ...]
  python -I fetch.py bn_meta               data.binance.vision symbol lists (spot, USD-M) and USD-M funding file names
  python -I fetch.py bn_first FILE         first Binance day of each symbol in FILE ("spot SYM" / "um SYM" lines)
  python -I fetch.py bn_close FILE         Binance closes on given days: FILE = JSON [[kind, SYM, YYYY-MM-DD], ...]
  python -I fetch.py gecko | tbills | bench
"""
import io
import json
import re
import sys
import xml.etree.ElementTree as ET
import zipfile
from datetime import date, datetime, timedelta, timezone

sys.path.insert(0, __import__("os").path.dirname(__file__))
from common import BAPI, HL, OKX, S3, SCRATCH, VISION, get, newdir  # noqa: E402

NS = "{http://s3.amazonaws.com/doc/2006-03-01/}"
SAFE = re.compile(r"[A-Za-z0-9\-_.]{1,60}")


def ms(d: date) -> int:
    return int(datetime(d.year, d.month, d.day, tzinfo=timezone.utc).timestamp() * 1000)


def dayiter(a: date, b: date):
    while a <= b:
        yield a
        a += timedelta(days=1)


# ---------------------------------------------------------------- OKX
def cmd_okx_inst():
    d = newdir("okx_meta")
    (d / "swap_instruments.json").write_bytes(get(f"{OKX}/api/v5/public/instruments?instType=SWAP"))


def cmd_okx_funding(a, b):
    d = newdir("okx_funding")
    for day in dayiter(date.fromisoformat(a), date.fromisoformat(b)):
        f = d / f"{day.isoformat()}.zip"
        if f.exists() or (d / f"{day.isoformat()}.404").exists():
            continue
        url = (f"https://static.okx.com/cdn/okex/traderecords/swaprates/daily/{day:%Y%m%d}/"
               f"allswap-fundingrates-{day.isoformat()}.zip")
        try:
            raw = get(url, ok404=True)
        except Exception as e:  # noqa: BLE001 - a CDN refusal for a day is recorded, not fatal
            raw = None
            print("error", day, type(e).__name__, flush=True)
        if raw is None or raw[:2] != b"PK":
            (d / f"{day.isoformat()}.404").write_text("")
            continue
        f.write_bytes(raw)
        if day.day == 1:
            print(day, flush=True)


def cmd_okx_tiers(famfile):
    d = newdir("okx_tiers")
    for fam in [x.strip() for x in open(famfile) if x.strip()]:
        if not SAFE.fullmatch(fam):
            continue
        f = d / f"{fam}.json"
        if f.exists():
            continue
        f.write_bytes(get(f"{OKX}/api/v5/public/position-tiers?instType=SWAP&tdMode=isolated&instFamily={fam}"))


def cmd_okx_api(planfile):
    """Daily candles (bar 1Dutc) covering [a, b] for each live swap, 100 a request, saved per instId and window."""
    d = newdir("okx_api")
    for inst, a, b in json.loads(open(planfile).read()):
        if not SAFE.fullmatch(inst):
            continue
        f = d / f"{inst}_{a}_{b}.json"
        if f.exists():
            continue
        rows, end = [], date.fromisoformat(b) + timedelta(days=1)
        start = date.fromisoformat(a)
        while True:
            raw = json.loads(get(f"{OKX}/api/v5/market/history-candles?instId={inst}&bar=1Dutc&limit=100"
                                 f"&after={ms(end)}"))
            k = raw.get("data") or []
            rows += k
            if len(k) < 100:
                break
            first = datetime.fromtimestamp(int(k[-1][0]) / 1000, tz=timezone.utc).date()
            if first <= start:
                break
            end = first
        f.write_text(json.dumps({"code": raw.get("code"), "data": rows}))


def okx_file_url(inst, month):
    fam = inst.replace("-SWAP", "")
    y, m = int(month[:4]), int(month[5:])
    a = ms(date(y, m, 1))
    raw = json.loads(get(f"{OKX}/api/v5/public/market-data-history?module=2&instType=SWAP&instFamilyList={fam}"
                         f"&dateAggrType=monthly&begin={a}&end={a}"))
    for det in (raw.get("data") or [{}])[0].get("details", []):
        for g in det.get("groupDetails", []):
            if g.get("filename", "").startswith(inst):
                return g["url"]
    return None


def cmd_okx_files(planfile):
    """1-minute candle files -> one CSV of UTC days per (instId, month): open, high, low, close, quote volume."""
    d = newdir("okx_files")
    for inst, month in json.loads(open(planfile).read()):
        if not SAFE.fullmatch(inst) or not re.fullmatch(r"\d{4}-\d{2}", month):
            continue
        f = d / f"{inst}_{month}.csv"
        if f.exists() or (d / f"{inst}_{month}.none").exists():
            continue
        url = okx_file_url(inst, month)
        raw = get(url, ok404=True) if url else None
        if raw is None or raw[:2] != b"PK":
            (d / f"{inst}_{month}.none").write_text("")
            continue
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            name = [n for n in z.namelist() if n.endswith(".csv")][0]
            text = z.read(name).decode("utf-8", "replace")
        f.write_text(minute_to_days(text))


def minute_to_days(text):
    """Aggregate OKX's 1-minute candle CSV to UTC days (first open, max high, min low, last close, sum quote vol)."""
    import pandas as pd
    df = pd.read_csv(io.StringIO(text))
    cols = {c.lower(): c for c in df.columns}
    tcol = next(cols[c] for c in ("open_time", "ts", "timestamp") if c in cols)
    qcol = next((cols[c] for c in ("vol_quote", "volccyquote", "vol_ccy_quote", "volume_quote") if c in cols), None)
    t = pd.to_numeric(df[tcol])
    df["day"] = pd.to_datetime(t, unit="ms", utc=True).dt.date
    df = df.sort_values(tcol)
    g = df.groupby("day")
    out = pd.DataFrame({"open": g[cols["open"]].first(), "high": g[cols["high"]].max(), "low": g[cols["low"]].min(),
                        "close": g[cols["close"]].last(),
                        "quote_volume": g[qcol].sum() if qcol else float("nan"), "minutes": g.size()})
    return out.to_csv()


# ---------------------------------------------------------------- Hyperliquid
def cmd_hl_meta():
    d = newdir("hl_meta")
    (d / "meta.json").write_bytes(get(HL, data={"type": "meta"}))


def cmd_hl_candles(coinfile):
    d = newdir("hl_candles")
    a, b = ms(date(2022, 11, 1)), ms(date(2026, 12, 1))
    for c in [x.strip() for x in open(coinfile) if x.strip()]:
        if not SAFE.fullmatch(c):
            continue
        f = d / f"{c}.json"
        if f.exists():
            continue
        f.write_bytes(get(HL, data={"type": "candleSnapshot",
                                    "req": {"coin": c, "interval": "1d", "startTime": a, "endTime": b}}))


def cmd_hl_funding(planfile):
    d = newdir("hl_funding")
    for c, a, b in json.loads(open(planfile).read()):
        if not SAFE.fullmatch(c):
            continue
        f = d / f"{c}_{a}_{b}.json"
        if f.exists():
            continue
        rows, start, end = [], ms(date.fromisoformat(a)), ms(date.fromisoformat(b) + timedelta(days=1))
        while start < end:
            k = json.loads(get(HL, data={"type": "fundingHistory", "coin": c, "startTime": start, "endTime": end}))
            if not k:
                break
            rows += k
            nxt = max(int(x["time"]) for x in k) + 1
            if nxt <= start or len(k) < 500:
                break
            start = nxt
        f.write_text(json.dumps(rows))


# ---------------------------------------------------------------- Binance
def s3_list(prefix, delimiter="/"):
    prefixes, keys, marker = [], [], ""
    while True:
        root = ET.fromstring(get(f"{S3}?prefix={prefix}&delimiter={delimiter}&marker={marker}"))
        for cp in root.iter(NS + "CommonPrefixes"):
            prefixes.append(cp.find(NS + "Prefix").text)
        for c in root.iter(NS + "Contents"):
            keys.append(c.find(NS + "Key").text)
        if root.find(NS + "IsTruncated").text != "true":
            break
        last = root.find(NS + "NextMarker")
        marker = last.text if last is not None else (keys[-1] if keys else prefixes[-1])
    return prefixes, keys


def cmd_bn_meta():
    d = newdir("bn_meta")
    out = {}
    for name, prefix in [("spot_klines", "data/spot/monthly/klines/"),
                         ("um_klines", "data/futures/um/monthly/klines/")]:
        p, _ = s3_list(prefix)
        out[name] = [x[len(prefix):].strip("/") for x in p]
        print(name, len(out[name]), flush=True)
    (d / "symbols.json").write_text(json.dumps(out))
    _, keys = s3_list("data/futures/um/monthly/fundingRate/", delimiter="")
    (d / "funding_keys.json").write_text(json.dumps(keys))
    print("funding keys", len(keys))


def first_month(kind, sym):
    prefix = (f"data/spot/monthly/klines/{sym}/1d/" if kind == "spot" else f"data/futures/um/monthly/klines/{sym}/1d/")
    _, keys = s3_list(prefix)
    months = sorted(m.group(1) for k in keys if (m := re.search(r"-1d-(\d{4}-\d{2})\.zip$", k)))
    return months, prefix


def read_zip_rows(raw):
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        n = [x for x in z.namelist() if x.endswith(".csv")][0]
        lines = z.read(n).decode().splitlines()
    return [ln.split(",") for ln in lines if ln and ln[0].isdigit()]


def day_of(t):
    t = int(t)
    if t > 1e14:
        t //= 1000
    return datetime.fromtimestamp(t / 1000, tz=timezone.utc).date()


def cmd_bn_first(symfile):
    """First daily candle of each Binance symbol (from its first monthly zip) and its month list."""
    d = newdir("bn_first")
    path = d / "first.json"
    have = json.loads(path.read_text()) if path.exists() else {}
    for line in [x.strip() for x in open(symfile, encoding="utf-8") if x.strip()]:
        kind, sym = line.split()
        if line in have or not re.fullmatch(r"[A-Z0-9一-鿿]{2,30}", sym):
            continue
        rec = {"months": [], "first_day": None, "last_month": None, "via": "api"}
        if kind == "spot":  # a live spot pair: its first daily candle from the klines API (one request)
            try:
                raw = get(f"{BAPI}/klines?symbol={sym}&interval=1d&limit=1&startTime=0", ok404=True)
                k = json.loads(raw) if raw else None
            except Exception:  # noqa: BLE001 - 400 "invalid symbol": a delisted pair, read from the files
                k = None
            if isinstance(k, list) and k:
                rec["first_day"] = day_of(k[0][0]).isoformat()
                have[line] = rec
                path.write_text(json.dumps(have))
                continue
        months, prefix = first_month(kind, sym)
        rec = {"months": months, "first_day": None, "last_month": months[-1] if months else None, "via": "files"}
        if months:
            raw = get(f"{VISION}/{prefix}{sym}-1d-{months[0]}.zip", ok404=True)
            if raw:
                rows = read_zip_rows(raw)
                if rows:
                    rec["first_day"] = day_of(rows[0][0]).isoformat()
        have[line] = rec
        path.write_text(json.dumps(have))


def cmd_bn_close(planfile):
    """Binance daily closes for the identity check: spot via the klines API, USD-M via the monthly zip."""
    d = newdir("bn_close")
    path = d / "closes.json"
    have = json.loads(path.read_text()) if path.exists() else {}
    for kind, sym, day in json.loads(open(planfile).read()):
        key = f"{kind} {sym} {day}"
        if key in have or not re.fullmatch(r"[A-Z0-9一-鿿]{2,30}", sym):
            continue
        dd = date.fromisoformat(day)
        val = None
        if kind == "spot":
            raw = get(f"{BAPI}/klines?symbol={sym}&interval=1d&limit=1&startTime={ms(dd)}", ok404=True)
            try:
                k = json.loads(raw) if raw else []
            except ValueError:
                k = []
            if isinstance(k, list) and k and day_of(k[0][0]) == dd:
                val = float(k[0][4])
            elif not k or isinstance(k, dict):
                mz = get(f"{VISION}/data/spot/monthly/klines/{sym}/1d/{sym}-1d-{dd:%Y-%m}.zip", ok404=True)
                for r in read_zip_rows(mz) if mz else []:
                    if day_of(r[0]) == dd:
                        val = float(r[4])
        else:
            mz = get(f"{VISION}/data/futures/um/monthly/klines/{sym}/1d/{sym}-1d-{dd:%Y-%m}.zip", ok404=True)
            for r in read_zip_rows(mz) if mz else []:
                if day_of(r[0]) == dd:
                    val = float(r[4])
        have[key] = val
        path.write_text(json.dumps(have))


# ---------------------------------------------------------------- others
def cmd_gecko():
    d = newdir("gecko")
    f = d / "coins_platforms.json"
    if not f.exists():
        f.write_bytes(get("https://api.coingecko.com/api/v3/coins/list?include_platform=true"))


def cmd_tbills():
    d = newdir("treasury")
    url = ("https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/"
           "{y}/all?type=daily_treasury_bill_rates&field_tdr_date_value={y}&page&_format=csv")
    for y in range(2022, 2027):
        f = d / f"bills-{y}.csv"
        if not f.exists():
            f.write_bytes(get(url.format(y=y)))


def cmd_bench():
    d = newdir("bench")
    for s in ("BTCUSDT", "SOLUSDT"):
        rows, start = [], ms(date(2022, 1, 1))
        while True:
            k = json.loads(get(f"{BAPI}/klines?symbol={s}&interval=1d&limit=1000&startTime={start}"))
            rows += k
            if len(k) < 1000:
                break
            start = k[-1][0] + 86400000
        (d / f"{s}.json").write_text(json.dumps(rows))


if __name__ == "__main__":
    c, args = sys.argv[1], sys.argv[2:]
    fn = {"okx_inst": cmd_okx_inst, "okx_funding": cmd_okx_funding, "okx_tiers": cmd_okx_tiers,
          "okx_api": cmd_okx_api, "okx_files": cmd_okx_files, "hl_meta": cmd_hl_meta, "hl_candles": cmd_hl_candles,
          "hl_funding": cmd_hl_funding, "bn_meta": cmd_bn_meta, "bn_first": cmd_bn_first, "bn_close": cmd_bn_close,
          "gecko": cmd_gecko, "tbills": cmd_tbills, "bench": cmd_bench}.get(c)
    if fn is None:
        raise SystemExit(__doc__)
    fn(*args)
    print("done", c, SCRATCH)
