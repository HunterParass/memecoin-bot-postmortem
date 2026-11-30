"""Step 1 (no prices): list every spot symbol in data.binance.vision's monthly klines, keep USDT pairs, list each
one's monthly 1d files (first and last month), and fetch exchangeInfo for base/quote/status.

  python -I list_symbols.py            # writes SCRATCH/listing/symbols.json, SCRATCH/api_exchangeinfo/

Mechanism only: file names and dates, never a price.
"""
import json
import re
import sys
import xml.etree.ElementTree as ET

sys.path.insert(0, __import__("os").path.dirname(__file__))
from common import API, S3, SCRATCH, get  # noqa: E402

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


def main():
    out = SCRATCH / "listing"
    out.mkdir(parents=True, exist_ok=True)
    eid = SCRATCH / "api_exchangeinfo"
    eid.mkdir(parents=True, exist_ok=True)
    (eid / "exchangeinfo.json").write_bytes(get(f"{API}/exchangeInfo"))
    _, prefixes = s3_list("data/spot/monthly/klines/")
    syms = sorted(p.split("/")[-2] for p in prefixes)
    print("all spot symbols with monthly klines:", len(syms))
    usdt = [s for s in syms if s.endswith("USDT")]
    print("ending in USDT:", len(usdt))
    part = out / "symbols.partial.json"
    res = json.loads(part.read_text()) if part.exists() else {}
    for i, s in enumerate(usdt):
        if s in res:
            continue
        keys, _ = s3_list(f"data/spot/monthly/klines/{s}/1d/")
        months = sorted(re.search(r"(\d{4}-\d{2})\.zip$", k).group(1) for k in keys if k.endswith(".zip"))
        res[s] = {"months": months}
        if i % 50 == 0:
            print(i, s, months[:1], months[-1:], flush=True)
            part.write_text(json.dumps(res))
    # symbols whose first monthly file is 2026-10: their first day from daily file names (blinding cutoff)
    for s, r in res.items():
        if r["months"] and r["months"][0] >= "2026-10":
            keys, _ = s3_list(f"data/spot/daily/klines/{s}/1d/")
            days = sorted(re.search(r"(\d{4}-\d{2}-\d{2})\.zip$", k).group(1) for k in keys if k.endswith(".zip"))
            r["first_daily_file"] = days[0] if days else None
    (out / "symbols.json").write_text(json.dumps({"all_spot": syms, "usdt": res}, indent=0))
    print("done")


if __name__ == "__main__":
    main()
