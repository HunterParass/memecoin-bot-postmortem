"""Downloads (public, keyless, about one request a second); each source in its own folder under common.SCRATCH.

Adapted from round8/shortnew/fetch.py (same hosts and file layout).

  python -I fetch.py meta              S3 symbol lists for USD-M monthly klines and funding (names and months only)
  python -I fetch.py zips PLAN FOLDER  USD-M monthly zips listed in PLAN (JSON list of [symbol, kind, month])
  python -I fetch.py spot FILE         spot daily klines (event coins, BTC, SOL) from the public klines API
  python -I fetch.py tbills            US Treasury daily bill rates (one CSV a year)
  python -I fetch.py gecko             CoinGecko coin list with platforms (the pump.fun blinding check)
"""
import json
import re
import sys
import urllib.error
import xml.etree.ElementTree as ET

sys.path.insert(0, __import__("os").path.dirname(__file__))
from common import API, S3, SCRATCH, VISION, get, newdir  # noqa: E402

NS = "{http://s3.amazonaws.com/doc/2006-03-01/}"
SYM = re.compile(r"[A-Z0-9一-鿿]{1,30}USDT")


def s3_list(prefix, delimiter="/"):
    """All CommonPrefixes and Keys under a prefix (follows truncation)."""
    prefixes, keys, marker = [], [], ""
    while True:
        url = f"{S3}?prefix={prefix}&delimiter={delimiter}&marker={marker}"
        root = ET.fromstring(get(url))
        for cp in root.iter(NS + "CommonPrefixes"):
            prefixes.append(cp.find(NS + "Prefix").text)
        for c in root.iter(NS + "Contents"):
            keys.append(c.find(NS + "Key").text)
        if root.find(NS + "IsTruncated").text != "true":
            break
        last = root.find(NS + "NextMarker")
        marker = last.text if last is not None else (keys[-1] if keys else prefixes[-1])
    return prefixes, keys


def cmd_meta():
    d = newdir("s3_meta")
    out = {}
    for name, prefix in [("um_klines", "data/futures/um/monthly/klines/"),
                         ("um_funding", "data/futures/um/monthly/fundingRate/")]:
        p, _ = s3_list(prefix)
        out[name] = [x[len(prefix):].strip("/") for x in p]
        print(name, len(out[name]), flush=True)
    (d / "symbols.json").write_text(json.dumps(out))
    _, keys = s3_list("data/futures/um/monthly/fundingRate/", delimiter="")
    (d / "funding_keys.json").write_text(json.dumps(keys))
    print("funding keys", len(keys))


def fetch_zip(folder, key):
    f = folder / key.rsplit("/", 1)[-1]
    if f.exists() and f.stat().st_size > 0 or (folder / (f.name + ".404")).exists():
        return
    b = get(f"{VISION}/{key}", ok404=True)
    if b is None:
        (folder / (f.name + ".404")).write_text("")
        return
    tmp = f.with_suffix(".part")
    tmp.write_bytes(b)
    tmp.rename(f)


def cmd_zips(planfile, folder_name):
    d = newdir(folder_name)
    plan = json.loads(open(planfile).read())
    for i, (s, kind, m) in enumerate(plan):
        if not SYM.fullmatch(s) or not re.fullmatch(r"\d{4}-\d{2}", m):
            continue
        if kind == "funding":
            key = f"data/futures/um/monthly/fundingRate/{s}/{s}-fundingRate-{m}.zip"
        else:
            key = f"data/futures/um/monthly/klines/{s}/1d/{s}-1d-{m}.zip"
        fetch_zip(d, key)
        if i % 200 == 0:
            print(i, len(plan), s, kind, m, flush=True)


def cmd_spot(symfile):
    """Daily spot klines from 2019-06-01 for each symbol (1,000 a request), into spot_api/<SYM>.json."""
    d = newdir("spot_api")
    syms = [s.strip() for s in open(symfile, encoding="utf-8") if s.strip()]
    for i, s in enumerate(syms):
        if not SYM.fullmatch(s):
            continue
        f = d / f"{s}.json"
        if f.exists():
            continue
        rows, start = [], 1559347200000  # 2019-06-01
        while True:
            try:
                b = get(f"{API}/klines?symbol={s}&interval=1d&limit=1000&startTime={start}", ok404=True)
            except urllib.error.HTTPError as e:
                if e.code != 400:  # 400: the symbol no longer trades (delisted); keep what we have
                    raise
                b = None
            if b is None:
                break
            try:
                k = json.loads(b)
            except ValueError:
                break
            if not isinstance(k, list):
                break
            rows += k
            if len(k) < 1000:
                break
            start = k[-1][0] + 86400000
        f.write_text(json.dumps(rows))
        if i % 25 == 0:
            print(i, len(syms), s, len(rows), flush=True)


def cmd_tbills():
    d = newdir("treasury")
    url = ("https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/"
           "{y}/all?type=daily_treasury_bill_rates&field_tdr_date_value={y}&page&_format=csv")
    for y in range(2019, 2027):
        f = d / f"bills-{y}.csv"
        if not f.exists():
            f.write_bytes(get(url.format(y=y)))


def cmd_gecko():
    d = newdir("gecko")
    f = d / "coins_platforms.json"
    if not f.exists():
        f.write_bytes(get("https://api.coingecko.com/api/v3/coins/list?include_platform=true"))


if __name__ == "__main__":
    c = sys.argv[1]
    if c == "meta":
        cmd_meta()
    elif c == "zips":
        cmd_zips(sys.argv[2], sys.argv[3])
    elif c == "spot":
        cmd_spot(sys.argv[2])
    elif c == "tbills":
        cmd_tbills()
    elif c == "gecko":
        cmd_gecko()
    else:
        raise SystemExit(__doc__)
    print("done", c, SCRATCH)
