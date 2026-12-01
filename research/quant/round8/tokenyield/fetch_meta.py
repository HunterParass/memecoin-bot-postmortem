"""Step 1 downloads that hold no price: DefiLlama fee/revenue lists and series, its config (protocol -> CoinGecko
id), its emissions files (modelled supply), CoinGecko's coin list, Binance's symbol lists. Public and keyless,
about one request a second. Each source in its own folder under SCRATCH; resumable (existing files are skipped).

  python -I fetch_meta.py overview     # llama_overview/: fees overview for dailyFees and dailyHoldersRevenue
  python -I fetch_meta.py config       # llama_config/: api.llama.fi/config
  python -I fetch_meta.py emissions    # llama_emissions/: the list and one JSON per token (dollar fields never read)
  python -I fetch_meta.py cglist       # coingecko_list/: coins/list?include_platform=true
  python -I fetch_meta.py binance      # binance_meta/: exchangeInfo and data.binance.vision's spot symbol folders
  python -I fetch_meta.py summaries    # llama_summary/: per-entity series (needs map.py symbols: entities_mapped.json)
  python -I fetch_meta.py months       # binance_months/: monthly file names of mapped USDT pairs (dates only)
"""
import json
import re
import sys
import xml.etree.ElementTree as ET

sys.path.insert(0, __import__("os").path.dirname(__file__))
from common import BAPI, CG, HERE, LLAMA, LLAMA_DATA, S3, SCRATCH, get, newdir, save  # noqa: E402

NS = "{http://s3.amazonaws.com/doc/2006-03-01/}"
SLUG = re.compile(r"[a-z0-9][a-z0-9.\-_]{0,100}")


def cmd_overview():
    d = newdir("llama_overview")
    for dt in ("dailyFees", "dailyRevenue", "dailyHoldersRevenue"):
        p = d / f"{dt}.json"
        if not p.exists():
            save(p, get(f"{LLAMA}/overview/fees?excludeTotalDataChart=true"
                        f"&excludeTotalDataChartBreakdown=true&dataType={dt}"))
    print("done")


def cmd_config():
    d = newdir("llama_config")
    p = d / "config.json"
    if not p.exists():
        save(p, get(f"{LLAMA}/config"))
    print("done")


def cmd_emissions():
    d = newdir("llama_emissions")
    lp = d / "_list.json"
    if not lp.exists():
        save(lp, get(f"{LLAMA_DATA}/emissionsProtocolsList"))
    slugs = [s for s in json.loads(lp.read_text()) if isinstance(s, str) and SLUG.fullmatch(s)]
    for i, s in enumerate(slugs):
        p = d / f"{s}.json"
        if p.exists():
            continue
        b = get(f"{LLAMA_DATA}/emissions/{s}", ok404=True)
        save(p, b if b is not None else b"{}")
        if i % 50 == 0:
            print(i, len(slugs), s, flush=True)
    print("done", len(slugs))


def cmd_cglist():
    d = newdir("coingecko_list")
    p = d / "coins_list_platforms.json"
    if not p.exists():
        save(p, get(f"{CG}/coins/list?include_platform=true", gap=3))
    print("done")


def s3_list(prefix, delimiter="/"):
    keys, prefixes, marker = [], [], ""
    while True:
        root = ET.fromstring(get(f"{S3}?delimiter={delimiter}&prefix={prefix}&marker={marker}"))
        for c in root.findall(f"{NS}CommonPrefixes"):
            prefixes.append(c.find(f"{NS}Prefix").text)
        for c in root.findall(f"{NS}Contents"):
            keys.append(c.find(f"{NS}Key").text)
        if root.find(f"{NS}IsTruncated").text != "true":
            return keys, prefixes
        nm = root.find(f"{NS}NextMarker")
        marker = nm.text if nm is not None else (keys[-1] if keys else prefixes[-1])


def cmd_binance():
    d = newdir("binance_meta")
    p = d / "exchangeinfo.json"
    if not p.exists():
        save(p, get(f"{BAPI}/exchangeInfo"))
    q = d / "s3_spot_symbols.json"
    if not q.exists():
        _, prefixes = s3_list("data/spot/monthly/klines/")
        save(q, json.dumps(sorted(x.split("/")[-2] for x in prefixes)).encode())
    print("done")


def cmd_summaries():
    """For each entity (a parent protocol, a protocol or a chain), its daily holders-revenue and fees series."""
    ents = json.loads((HERE / "entities_mapped.json").read_text())
    d = newdir("llama_summary")
    todo = [(e["kind"], e["slug"]) for e in ents]
    for i, (kind, slug) in enumerate(todo):
        if not SLUG.fullmatch(slug):
            print("skip slug", slug)
            continue
        for dt in ("dailyHoldersRevenue", "dailyFees"):
            p = d / f"{slug}__{dt}.json"
            if p.exists():
                continue
            b = get(f"{LLAMA}/summary/fees/{slug}?dataType={dt}", ok404=True)
            save(p, b if b is not None else b"{}")
        if i % 25 == 0:
            print(i, len(todo), slug, flush=True)
    print("done", len(todo))


def cmd_months():
    """data.binance.vision monthly 1d file names (first and last month) for the mapped USDT pairs: dates only."""
    syms = json.loads((HERE / "symbols_to_list.json").read_text())
    d = newdir("binance_months")
    p = d / "months.json"
    res = json.loads(p.read_text()) if p.exists() else {}
    for i, s in enumerate(syms):
        if s in res or not re.fullmatch(r"[A-Z0-9]{1,20}USDT", s):
            continue
        keys, _ = s3_list(f"data/spot/monthly/klines/{s}/1d/")
        res[s] = sorted(re.search(r"(\d{4}-\d{2})\.zip$", k).group(1) for k in keys if k.endswith(".zip"))
        if i % 25 == 0:
            save(p, json.dumps(res).encode())
            print(i, len(syms), s, flush=True)
    # pairs whose first monthly file is Oct 2026 or later (or none): the first daily file name (blinding check)
    for s, months in res.items():
        if (not months or months[0] >= "2026-10") and not isinstance(res.get(s + "#daily"), list):
            keys, _ = s3_list(f"data/spot/daily/klines/{s}/1d/")
            res[s + "#daily"] = sorted(re.search(r"(\d{4}-\d{2}-\d{2})\.zip$", k).group(1)
                                       for k in keys if k.endswith(".zip"))[:1]
    save(p, json.dumps(res).encode())
    print("done", len(res))


def cmd_categories():
    """CoinGecko categories of each mapped token, for the memecoin rule: coins/{id} with market data, tickers,
    community and developer data all switched off (no price is requested). Gentle: one request every 7 s."""
    ents = json.loads((HERE / "entities_mapped.json").read_text())
    d = newdir("coingecko_coin")
    ids = sorted({e["gecko_id"] for e in ents})
    for i, gid in enumerate(ids):
        p = d / f"{gid}.json"
        if p.exists() or not SLUG.fullmatch(gid):
            continue
        b = get(f"{CG}/coins/{gid}?localization=false&tickers=false&market_data=false&community_data=false"
                f"&developer_data=false&sparkline=false", ok404=True, gap=7)
        save(p, b if b is not None else b"{}")
        if i % 25 == 0:
            print(i, len(ids), gid, flush=True)
    print("done", len(ids))


def cmd_supplynow():
    """Amendment A1: CoinGecko's supply figures today for each token in the panel, to check DefiLlama's supply
    model. The response also carries today's market data; only the three supply fields are kept on disk."""
    meta = json.loads((SCRATCH / "work" / "meta.json").read_text())
    d = newdir("coingecko_supply")
    p = d / "supply_now.json"
    res = json.loads(p.read_text()) if p.exists() else {}
    for i, t in enumerate(meta["tokens"]):
        gid = t["gecko_id"]
        if gid in res or not SLUG.fullmatch(gid):
            continue
        b = get(f"{CG}/coins/{gid}?localization=false&tickers=false&market_data=true&community_data=false"
                f"&developer_data=false&sparkline=false", ok404=True, gap=7)
        md = (json.loads(b) if b else {}).get("market_data") or {}
        res[gid] = {k: md.get(k) for k in ("circulating_supply", "total_supply", "max_supply")}
        if i % 10 == 0:
            save(p, json.dumps(res).encode())
            print(i, len(meta["tokens"]), gid, flush=True)
    save(p, json.dumps(res).encode())
    print("done", len(res))


if __name__ == "__main__":
    {"overview": cmd_overview, "config": cmd_config, "emissions": cmd_emissions, "cglist": cmd_cglist,
     "binance": cmd_binance, "summaries": cmd_summaries, "months": cmd_months,
     "categories": cmd_categories, "supplynow": cmd_supplynow}[sys.argv[1]]()
