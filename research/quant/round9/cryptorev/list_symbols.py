"""Step 1 (names and dates only, never a price).

  python -I list_symbols.py spot      exchangeInfo + every USDT spot pair's monthly 1d file months (S3 listing)
  python -I list_symbols.py perps     every USD-M monthly funding-rate file name (which months each perp traded)
  python -I list_symbols.py gecko     CoinGecko's public coin list with contract addresses (pump.fun check)

Writes into its own folders under the scratch root: listing/, api_exchangeinfo/, um_listing/, gecko/.
"""
import json
import re
import sys
import xml.etree.ElementTree as ET

sys.path.insert(0, __import__("os").path.dirname(__file__))
from common import API, S3, get, newdir  # noqa: E402

NS = "{http://s3.amazonaws.com/doc/2006-03-01/}"


def s3_list(prefix, delimiter="/"):
    """All keys and common prefixes under prefix (paginated by marker)."""
    keys, prefixes, marker = [], [], ""
    while True:
        url = f"{S3}?delimiter={delimiter}&prefix={prefix}&marker={marker}"
        root = ET.fromstring(get(url))
        for c in root.findall(f"{NS}CommonPrefixes"):
            prefixes.append(c.find(f"{NS}Prefix").text)
        for c in root.findall(f"{NS}Contents"):
            keys.append(c.find(f"{NS}Key").text)
        if root.find(f"{NS}IsTruncated").text != "true":
            return keys, prefixes
        nm = root.find(f"{NS}NextMarker")
        marker = nm.text if nm is not None else (keys[-1] if keys else prefixes[-1])


def cmd_spot():
    eid = newdir("api_exchangeinfo")
    if not (eid / "exchangeinfo.json").exists():
        (eid / "exchangeinfo.json").write_bytes(get(f"{API}/exchangeInfo"))
    out = newdir("listing")
    _, prefixes = s3_list("data/spot/monthly/klines/")
    syms = sorted(p.split("/")[-2] for p in prefixes)
    usdt = [s for s in syms if s.endswith("USDT")]
    print("spot symbols with monthly klines:", len(syms), " USDT:", len(usdt))
    part = out / "symbols.partial.json"
    res = json.loads(part.read_text()) if part.exists() else {}
    for i, s in enumerate(usdt):
        if s in res:
            continue
        keys, _ = s3_list(f"data/spot/monthly/klines/{s}/1d/")
        months = sorted(m.group(1) for k in keys if (m := re.search(r"(\d{4}-\d{2})\.zip$", k)))
        res[s] = {"months": months}
        if i % 50 == 0:
            print(i, len(usdt), flush=True)
            part.write_text(json.dumps(res))
    # pairs whose first monthly file is 2026-10 or later: first day from daily file names (blinding cutoff)
    for s, r in res.items():
        if r["months"] and r["months"][0] >= "2026-10" and "first_daily_file" not in r:
            keys, _ = s3_list(f"data/spot/daily/klines/{s}/1d/")
            days = sorted(m.group(1) for k in keys if (m := re.search(r"(\d{4}-\d{2}-\d{2})\.zip$", k)))
            r["first_daily_file"] = days[0] if days else None
    (out / "symbols.json").write_text(json.dumps({"all_spot": syms, "usdt": res}))
    part.unlink(missing_ok=True)
    print("done spot")


def cmd_perps():
    d = newdir("um_listing")
    _, prefixes = s3_list("data/futures/um/monthly/fundingRate/")
    names = sorted(p.split("/")[-2] for p in prefixes)
    keys, _ = s3_list("data/futures/um/monthly/fundingRate/", delimiter="")
    (d / "funding_keys.json").write_text(json.dumps({"symbols": names, "keys": keys}))
    print("perp symbols with funding files:", len(names), " files:", len(keys))


def cmd_gecko():
    d = newdir("gecko")
    f = d / "coins_platforms.json"
    if not f.exists():
        f.write_bytes(get("https://api.coingecko.com/api/v3/coins/list?include_platform=true"))
    print("done gecko")


if __name__ == "__main__":
    {"spot": cmd_spot, "perps": cmd_perps, "gecko": cmd_gecko}[sys.argv[1]]()
