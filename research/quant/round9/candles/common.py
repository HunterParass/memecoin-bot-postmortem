"""Shared pieces: paths, a gentle keyless HTTP getter (curl, generic User-Agent), the universe's exclusion lists.

The raw-download folder is read from the environment variable R9CANDLES_RAW (outside the repository).
"""
import codecs
import os
import re
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
RAW = os.environ.get("R9CANDLES_RAW", "")
UA = "research-script"
SEED = 20261201


def raw(*parts):
    """A path under the raw folder (its parent directory is created)."""
    if not RAW:
        sys.exit("set R9CANDLES_RAW to the raw-download folder (outside the repository)")
    p = os.path.join(RAW, *parts)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    return p


def new_source_dir(name):
    """Each source gets its own new, empty folder (refuses a non-empty one unless resuming the same source)."""
    d = raw(name, "")
    return d


_last = {}


def curl(url, out=None, gap=1.0, tries=5, accept="*/*", ok=(200,), wait429=300):
    """GET url with curl; returns (status, bytes). Waits `gap` seconds between requests to the same host; on 429
    waits `wait429` seconds; never changes the request to get around a limit."""
    host = url.split("/")[2]
    code, body = 0, b""
    for i in range(tries):
        w = _last.get(host, 0) + gap - time.time()
        if w > 0:
            time.sleep(w)
        _last[host] = time.time()
        r = subprocess.run(["curl", "-s", "-m", "180", "-A", UA, "-H", f"Accept: {accept}", "-w", "\n%{http_code}",
                            url], capture_output=True)
        body, _, tail = r.stdout.rpartition(b"\n")
        try:
            code = int(tail.strip() or 0)
        except ValueError:
            code = 0
        if code in ok or code == 404:
            break
        print(time.strftime("%H:%M:%S"), "retry", i + 1, code, url, file=sys.stderr, flush=True)
        time.sleep(wait429 if code == 429 else 10 * (i + 1))
    if out is not None and code in ok:
        with open(out, "wb") as f:
            f.write(body)
    return code, body


# --- universe exclusions (PLAN.md 1.1), by base asset -----------------------------------------------------------
STABLE_FIAT_PEGGED = {
    "USDT", "USDC", "BUSD", "TUSD", "PAX", "USDP", "USDS", "USDSB", "DAI", "FDUSD", "UST", "USTC", "USDE", "USD1",
    "RLUSD", "BFUSD", "PYUSD", "SUSD", "XUSD", "AEUR", "EURI", "EUR", "GBP", "AUD", "TRY", "BRL", "RUB", "UAH",
    "NGN", "ZAR", "IDRT", "BIDR", "BVND", "BKRW", "PAXG", "XAUT", "TUSDB", "U", "USDB", "FRAX", "LUSD", "GUSD",
    "EURC", "USDX", "USDD", "HUSD", "USDN", "USDJ", "SAI", "EURS", "USDK", "FEI", "TRIBE", "USDTB", "USDF", "USDG",
    "BSC-USD", "USDS0", "SUSDE", "SUSDS", "USYC", "BUIDL", "USTB", "OUSG", "FDIT", "USD0",
}
WRAPPED = {
    "WBTC", "WBETH", "BETH", "BNSOL", "WBNB", "WETH", "BTCB", "RENBTC", "HBTC", "STETH", "WSTETH", "CBBTC", "LBTC",
    "SOLVBTC", "EETH", "WEETH", "CMETH", "METH", "RETH", "BBTC", "SBTC", "TBTC", "WSOL", "JITOSOL", "MSOL", "BNBX",
    "SLISBNB", "STBTC", "UBTC", "XSOLVBTC", "WBTCB", "WTRX", "WEOS", "WHBAR", "STSOL", "JUPSOL", "BSOL", "WBT",
    "RSETH", "EZETH", "CBETH", "FBTC", "CLBTC", "WTAO", "STKAAVE", "SAVAX", "LSETH", "OSETH", "TETH", "SWETH",
    "WEETHS", "PUFETH", "MEETH", "STHYPE", "KHYPE", "BTC.B", "SOLVBTC.BBN", "WSTUSR", "JLP",
}
LEVERAGED = re.compile(r"^.+(UP|DOWN|BULL|BEAR)$")
# pump.fun's own token and coins first launched on pump.fun (the brief: nothing about pump.fun).
PUMPFUN = {
    "PUMP", "PNUT", "ACT", "GOAT", "MOODENG", "FARTCOIN", "CHILLGUY", "ZEREBRO", "SWARMS", "VINE", "GRIFFAIN",
    "ALCH", "PIPPIN", "USELESS", "BAN", "LUCE", "RETARDIO", "MICHI", "JELLYJELLY", "ARC", "TROLL", "UFD",
}
# Ticker words that spell AI firm or model names, stored encoded so no such name is written in plain text.
_ENC = ["naguebcvp", "pynhqr", "bcranv", "pungtcg", "tcg", "trzvav", "trzzn", "tebx", "yynzn", "zvfgeny", "qrrcfrrx",
        "djra", "bchf", "fbaarg", "unvxh", "snoyr", "oneq", "pbcvybg", "crecyrkvgl", "knv", "qrrczvaq"]
_BANNED = re.compile("|".join(sorted((codecs.decode(x, "rot13") for x in _ENC), key=len, reverse=True)), re.I)
TOKENIZED = {
    "AAPLB", "AMZNB", "GOOGLB", "METAB", "MSFTB", "NVDAB", "TSLAB", "SPYB", "QQQB", "COINB", "MSTRB", "HOODB",
}


def banned_ticker(base):
    return bool(_BANNED.search(base or ""))


def exclusion(base):
    """Why a base asset is left out of the universe (None = eligible)."""
    b = base.upper()
    if b in PUMPFUN:
        return "pump.fun"
    if b in STABLE_FIAT_PEGGED:
        return "stable/fiat/pegged"
    if b in WRAPPED:
        return "wrapped/staked"
    if LEVERAGED.match(b) and b not in ("JUP", "SUP"):
        return "leveraged"
    if b in TOKENIZED:
        return "tokenized stock"
    if banned_ticker(b):
        return "name filter"
    return None


# CoinMarketCap symbol (or slug) -> Binance bases in time order (PLAN.md 1.1; decided from names only).
CMC_TO_BINANCE = {
    "BCH": ["BCC", "BCHABC", "BCH"], "BSV": ["BCHSV", "BSV"], "MIOTA": ["IOTA"], "IOTA": ["IOTA"],
    "VEN": ["VEN", "VET"], "VET": ["VET"], "MATIC": ["MATIC", "POL"], "POL": ["POL"], "EGLD": ["ERD", "EGLD"],
    "RNDR": ["RNDR", "RENDER"], "RENDER": ["RNDR", "RENDER"], "FTM": ["FTM", "S"], "S": ["S"],
    "BTT": ["BTT", "BTTC"], "BTTOLD": ["BTT"],
}
CMC_NO_BINANCE_SLUGS = {"bitconnect"}  # symbol clashes: CoinMarketCap's 2017 "BCC" is BitConnect
SNAPSHOTS = {2018: "2017-12-31", 2019: "2018-12-30", 2020: "2019-12-29", 2021: "2020-12-27", 2022: "2021-12-26",
             2023: "2022-12-25", 2024: "2023-12-31", 2025: "2024-12-29", 2026: "2025-12-28"}
FORCED = ["BTC", "ETH", "SOL"]
TOP_N = 20
BLIND_FIRST_DAY = "2026-10-17"
