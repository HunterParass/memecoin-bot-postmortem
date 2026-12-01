"""Which Binance USDT spot pairs count as coins (PLAN.md section 3), decided from names and dates only.

  python -I universe.py pumpcheck     list kept bases that share a ticker with a pump.fun-style Solana mint
  python -I universe.py counts        write universe_counts.txt and pairs.json (no price is read)

Excluded by base asset: stablecoins, fiat and pegged tokens; wrapped and staked tokens; leveraged tokens;
tokenized stocks; pump.fun tokens (blinding.json); bases flagged by the name filter (namefilter.py; counted, never
named). Plus the blinding cutoff: a pair whose first Binance day is on or after 2026-10-17 is never downloaded.
"""
import json
import re
import sys
from collections import Counter, defaultdict
from datetime import date

sys.path.insert(0, __import__("os").path.dirname(__file__))
from common import BLIND_FIRST_DAY, HERE, scratch  # noqa: E402
from namefilter import flagged  # noqa: E402

# The same lists as round 6's altmom study (research/quant/round6/altmom/universe.py), plus a few pegged names.
STABLE_FIAT_PEGGED = {
    "USDC", "BUSD", "TUSD", "PAX", "USDP", "USDS", "USDSB", "USDSOLD", "DAI", "FDUSD", "UST", "USTC", "USDE",
    "USD1", "RLUSD", "BFUSD", "PYUSD", "SUSD", "XUSD", "AEUR", "EURI", "EUR", "GBP", "AUD", "TRY", "BRL", "RUB",
    "UAH", "NGN", "ZAR", "IDRT", "BIDR", "BVND", "BKRW", "PAXG", "XAUT", "USDT", "TUSDB", "U", "USDB", "FRAX",
    "LUSD", "GUSD", "EURC", "USDX", "USDD", "MXN", "ARS", "JPY", "COP", "CZK", "PLN", "RON", "VAI", "KGST",
}
WRAPPED = {
    "WBTC", "WBETH", "BETH", "BNSOL", "WBNB", "WETH", "BTCB", "RENBTC", "HBTC", "STETH", "WSTETH", "CBBTC",
    "LBTC", "SOLVBTC", "EETH", "WEETH", "CMETH", "METH", "RETH", "BBTC", "SBTC", "TBTC", "WSOL", "JITOSOL",
    "MSOL", "BNBX", "SLISBNB", "STBTC", "UBTC", "XSOLVBTC", "WBTCB",
}
LEVERAGED_SUFFIX = re.compile(r"^(?P<base>.+?)(UP|DOWN|BULL|BEAR)$")
TOKENIZED = {  # tokenized stocks, ETFs and RWA dollars listed in 2026 (altmom's hand list, Nov 30, 2026)
    "AAOIB", "AAPLB", "ADBEB", "AGPUB", "ALABB", "AMATB", "AMCB", "AMDB", "AMZNB", "ANTB", "APPB", "ARMB", "ARTYB",
    "ASMLB", "ASTSB", "AVGOB", "AXTIB", "BABAB", "BBB", "BEB", "BMNRB", "BNCB", "BOTB", "BRKBB", "BSPB", "CBRSB",
    "COHRB", "COINB", "CRCLB", "CRDOB", "CRMB", "CRWDB", "CRWVB", "CYPHB", "DELLB", "DJTB", "DRAMB", "EWJB", "EWTB",
    "EWYB", "EWZB", "EWZSB", "FLNCB", "FRHCB", "FWDIB", "GEVB", "GLWB", "GMEB", "GOOGLB", "GPROB", "GSB", "HIMSB",
    "HOODB", "HPEB", "IBITB", "IBMB", "IGVB", "INTCB", "INTWB", "IRENB", "IWMB", "JPMB", "KORUB", "KSTRB", "LITEB",
    "LLYB", "MDBB", "MELIB", "METAB", "MRNAB", "MRVLB", "MSFTB", "MSTRB", "MUB", "MUUB", "MVLLB", "NBISB", "NFLXB",
    "NOKB", "NUB", "NVDAB", "ORCLB", "PDDB", "PENGB", "PLTRB", "PYPLB", "QCOMB", "QNTB", "QQQB", "RDDTB", "RKLBB",
    "RWUSD", "SECZB", "SHAZB", "SKDDB", "SKHYB", "SKUUB", "SMCIB", "SMHB", "SNDKB", "SNXXB", "SOXLB", "SOXSB",
    "SOXXB", "SPCXB", "SPYB", "SQQQB", "STXB", "TMFB", "TQQQB", "TSLAB", "TSMB", "TTWOB", "USARB", "USDEB", "UVXYB",
    "VSTB", "WDCB", "WENB", "ZMB",
}


def load_blinding():
    return json.loads((HERE / "blinding.json").read_text())


def load_listing():
    sym = json.loads((scratch() / "listing" / "symbols.json").read_text())
    ei = json.loads((scratch() / "api_exchangeinfo" / "exchangeinfo.json").read_text())
    return sym, ei


def base_of(symbol, ei_map):
    if symbol in ei_map:
        return ei_map[symbol]["baseAsset"]
    return symbol[:-4] if symbol.endswith("USDT") else symbol


def is_leveraged(base, bases):
    if base in ("BULL", "BEAR"):
        return True
    m = LEVERAGED_SUFFIX.match(base)
    return bool(m and m.group("base") in bases)


def first_day(sym, s3):
    """The pair's first Binance day from file names only: the first monthly file (an upper bound on the first
    month is enough before October 2026), or the first daily file name from October 2026 on."""
    r = s3.get(sym)
    if r and r["months"]:
        if r["months"][0] < "2026-10":
            return date.fromisoformat(r["months"][0] + "-01")
        f = r.get("first_daily_file")
        return date.fromisoformat(f) if f else None
    return None  # no monthly file at all: listed in November 2026 or never traded


def exclusion_reason(base, bases, pump):
    if flagged(base):
        return "name filter"
    if base in pump:
        return "pump.fun token"
    if base in STABLE_FIAT_PEGGED:
        return "stable/fiat/pegged"
    if base in WRAPPED:
        return "wrapped/staked"
    if is_leveraged(base, bases):
        return "leveraged token"
    if base in TOKENIZED:
        return "tokenized stock"
    return None


def pairs():
    """Every USDT pair (S3 monthly klines or exchangeInfo) with its base, first day and exclusion reason."""
    sym, ei = load_listing()
    ei_map = {x["symbol"]: x for x in ei["symbols"]}
    s3 = sym["usdt"]
    pump = set(load_blinding()["excluded"])
    names = sorted(set(s3) | {s for s, x in ei_map.items() if x["quoteAsset"] == "USDT"})
    bases = {base_of(s, ei_map) for s in names}
    rows = []
    for s in names:
        b = base_of(s, ei_map)
        fd = first_day(s, s3)
        why = exclusion_reason(b, bases, pump)
        if why is None and (fd is None or fd >= BLIND_FIRST_DAY):
            why = "blinded (first day on/after 2026-10-17, or no monthly file)"
        rows.append({"symbol": s, "base": b, "in_api": s in ei_map, "in_s3": s in s3,
                     "status": ei_map.get(s, {}).get("status"), "first_month": fd.isoformat() if fd else None,
                     "months": (s3.get(s) or {}).get("months", []), "excluded": why})
    return rows


def cmd_pumpcheck():
    coins = json.loads((scratch() / "gecko" / "coins_platforms.json").read_text())
    by_sym = defaultdict(list)
    for c in coins:
        by_sym[(c.get("symbol") or "").upper()].append(c)
    rows = pairs()
    kept = sorted({r["base"] for r in rows if r["excluded"] in (None, "pump.fun token")})
    n = 0
    for b in kept:
        hits = [c for c in by_sym.get(b, []) if ((c.get("platforms") or {}).get("solana") or "").endswith("pump")]
        if hits:
            n += 1
            others = [c["id"] for c in by_sym[b] if c not in hits][:5]
            txt = f"{b}: pump-mint coins {[(c['id'], c.get('name')) for c in hits]} | other coins {others}"
            print(f"{b}: [name-filtered line; {len(hits)} pump-mint coins]" if flagged(txt) else txt)
    print(n, "kept bases share a ticker with a pump.fun-style mint, of", len(kept))


def cmd_counts():
    rows = pairs()
    keep = [r for r in rows if not r["excluded"]]
    c = Counter(r["excluded"] or "kept" for r in rows)
    lines = [f"USDT pairs (S3 monthly klines or exchangeInfo): {len(rows)}",
             f"in S3: {sum(r['in_s3'] for r in rows)}  in exchangeInfo: {sum(r['in_api'] for r in rows)}",
             "by outcome: " + ", ".join(f"{k}: {v}" for k, v in sorted(c.items())),
             f"kept: {len(keep)} (exchangeInfo status: "
             + ", ".join(f"{k}: {v}" for k, v in Counter(r['status'] for r in keep).items()) + ")",
             "kept pairs by first month's year: "
             + ", ".join(f"{k}: {v}" for k, v in sorted(Counter((r['first_month'] or '?')[:4] for r in keep).items()))]
    for why in sorted({r["excluded"] for r in rows if r["excluded"]}):
        if why == "name filter":
            continue  # counted above, never named
        lines.append(f"{why}: " + " ".join(r["base"] for r in rows if r["excluded"] == why))
    # pairs with a monthly file, by month (names and dates only): how many kept USDT pairs existed each January
    for y in range(2018, 2027):
        m = f"{y}-01"
        lines.append(f"kept pairs with a {m} monthly file: {sum(m in r['months'] for r in keep)}")
    (HERE / "universe_counts.txt").write_text("\n".join(lines) + "\n")
    (scratch() / "listing" / "pairs.json").write_text(json.dumps(rows))
    print("\n".join(lines[:6]))


if __name__ == "__main__":
    {"pumpcheck": cmd_pumpcheck, "counts": cmd_counts}[sys.argv[1]]()
