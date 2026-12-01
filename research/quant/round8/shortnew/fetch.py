"""Downloads for the short-new-listings study (public, keyless, about one request a second).

Each source goes into its own folder under the scratch root (common.SCRATCH); nothing here goes into the repo.

  python -I fetch.py meta                 S3 symbol lists for USD-M monthly klines and funding (names and months only)
  python -I fetch.py months FILE          per-symbol daily-kline month lists for the listing perps (names, months)
  python -I fetch.py perps PLAN           USD-M 1d klines + funding, monthly zips, for the listing perps' windows
  python -I fetch.py nullperps PLAN       USD-M 1d klines + funding, monthly zips, for the null coins' months
  python -I fetch.py spot FILE            spot daily klines (listings, BTC, SOL) from the public klines API
  python -I fetch.py tbills               US Treasury daily bill rates (one CSV a year)
  python -I fetch.py gecko                CoinGecko coin list with platforms (the pump.fun blinding check)
  python -I fetch.py llama FILE           DefiLlama emissions files for the listings it covers (variant 3)
"""
import json
import re
import sys
import xml.etree.ElementTree as ET

sys.path.insert(0, __import__("os").path.dirname(__file__))
from common import API, S3, SCRATCH, VISION, get, newdir  # noqa: E402

NS = "{http://s3.amazonaws.com/doc/2006-03-01/}"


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
                         ("um_funding", "data/futures/um/monthly/fundingRate/"),
                         ("um_daily_funding", "data/futures/um/daily/fundingRate/")]:
        p, _ = s3_list(prefix)
        out[name] = [x[len(prefix):].strip("/") for x in p]
        print(name, len(out[name]))
    (d / "symbols.json").write_text(json.dumps(out))
    # Every monthly funding file name (no delimiter: ~1,000 keys a page): which months each perp traded.
    _, keys = s3_list("data/futures/um/monthly/fundingRate/", delimiter="")
    (d / "funding_keys.json").write_text(json.dumps(keys))
    print("funding keys", len(keys))


def month_list(sym, kind):
    """Months (YYYY-MM) with a monthly file for a perp: kind 'klines1h', 'klines1d' or 'funding'."""
    if kind == "funding":
        prefix = f"data/futures/um/monthly/fundingRate/{sym}/"
        pat = re.compile(rf"{re.escape(sym)}-fundingRate-(\d{{4}}-\d{{2}})\.zip$")
    else:
        iv = kind[-2:]
        prefix = f"data/futures/um/monthly/klines/{sym}/{iv}/"
        pat = re.compile(rf"{re.escape(sym)}-{iv}-(\d{{4}}-\d{{2}})\.zip$")
    _, keys = s3_list(prefix)
    return sorted({m.group(1) for k in keys if (m := pat.search(k))})


def cmd_months(symfile):
    """Month lists of daily klines for each perp named in symfile (one a line); funding months come from meta."""
    d = newdir("s3_months")
    path = d / "months.json"
    have = json.loads(path.read_text()) if path.exists() else {}
    syms = [s.strip() for s in open(symfile) if s.strip()]
    for i, s in enumerate(syms):
        if s in have:
            continue
        if not re.fullmatch(r"[A-Z0-9\u4e00-\u9fff]{1,30}USDT", s):
            print("skip", s)
            continue
        have[s] = {"klines1d": month_list(s, "klines1d")}
        if i % 20 == 0:
            path.write_text(json.dumps(have))
            print(i, len(syms), s, flush=True)
    path.write_text(json.dumps(have))


def fetch_zip(folder, key):
    f = folder / key.rsplit("/", 1)[-1]
    if f.exists() and f.stat().st_size > 0:
        return
    b = get(f"{VISION}/{key}", ok404=True)
    if b is None:
        (folder / (f.name + ".404")).write_text("")
        return
    tmp = f.with_suffix(".part")
    tmp.write_bytes(b)
    tmp.rename(f)


def cmd_zips(planfile, folder_name):
    """Fetch the monthly zips listed in planfile (JSON list of [symbol, kind, month])."""
    d = newdir(folder_name)
    plan = json.loads(open(planfile).read())
    for i, (s, kind, m) in enumerate(plan):
        if not re.fullmatch(r"[A-Z0-9\u4e00-\u9fff]{1,30}USDT", s) or not re.fullmatch(r"\d{4}-\d{2}", m):
            continue
        if kind == "funding":
            key = f"data/futures/um/monthly/fundingRate/{s}/{s}-fundingRate-{m}.zip"
        else:
            iv = kind[-2:]
            key = f"data/futures/um/monthly/klines/{s}/{iv}/{s}-{iv}-{m}.zip"
        fetch_zip(d, key)
        if i % 100 == 0:
            print(i, len(plan), s, kind, m, flush=True)


def cmd_spot(symfile):
    """Daily spot klines from 2019-06-01 for each symbol (1,000 a request), into spot_api/<SYM>.json."""
    d = newdir("spot_api")
    syms = [s.strip() for s in open(symfile, encoding="utf-8") if s.strip()]
    for i, s in enumerate(syms):
        f = d / f"{s}.json"
        if f.exists():
            continue
        rows, start = [], 1559347200000  # 2019-06-01
        while True:
            b = get(f"{API}/klines?symbol={s}&interval=1d&limit=1000&startTime={start}", ok404=True)
            if b is None:
                break
            k = json.loads(b)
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


def cmd_llama(slugfile):
    d = newdir("llama")
    for s in [x.strip() for x in open(slugfile) if x.strip()]:
        if not re.fullmatch(r"[a-z0-9][a-z0-9.\-]{0,80}", s):
            continue
        f = d / f"{s}.json"
        if not f.exists():
            b = get(f"https://defillama-datasets.llama.fi/emissions/{s}", ok404=True)
            f.write_bytes(b if b is not None else b"null")


if __name__ == "__main__":
    c = sys.argv[1]
    if c == "meta":
        cmd_meta()
    elif c == "months":
        cmd_months(sys.argv[2])
    elif c == "perps":
        cmd_zips(sys.argv[2], "um_listing")
    elif c == "nullperps":
        cmd_zips(sys.argv[2], "um_null")
    elif c == "spot":
        cmd_spot(sys.argv[2])
    elif c == "tbills":
        cmd_tbills()
    elif c == "gecko":
        cmd_gecko()
    elif c == "llama":
        cmd_llama(sys.argv[2])
    else:
        raise SystemExit(__doc__)
    print("done", c, SCRATCH)
