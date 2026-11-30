"""The universe rules (fixed in PLAN.md before any price was read): which USDT pairs count as coins.

Excluded by base asset: stablecoins and fiat, gold-backed and other pegged tokens, wrapped and staked tokens,
tokenized stocks, and leveraged tokens (UP/DOWN/BULL/BEAR). Plus the blinding cutoff: any pair whose first Binance
day is on or after 2026-10-17 is dropped before download.
"""
import json
import re

from common import BLIND_FIRST_DAY, SCRATCH

# Stablecoins, fiat currencies and other pegged tokens (by base asset).
STABLE_FIAT_PEGGED = {
    "USDC", "BUSD", "TUSD", "PAX", "USDP", "USDS", "USDSB", "USDSOLD", "DAI", "FDUSD", "UST", "USTC", "USDE",
    "USD1", "RLUSD", "BFUSD", "PYUSD", "SUSD", "XUSD", "AEUR", "EURI", "EUR", "GBP", "AUD", "TRY", "BRL", "RUB",
    "UAH", "NGN", "ZAR", "IDRT", "BIDR", "BVND", "BKRW", "PAXG", "XAUT", "USDT", "TUSDB", "U", "USDB", "FRAX",
    "LUSD", "GUSD", "EURC", "USDX", "USDD", "MXN", "ARS", "JPY", "COP", "CZK", "PLN", "RON", "VAI", "KGST",
}
# Wrapped, bridged or liquid-staking tokens that track another coin.
WRAPPED = {
    "WBTC", "WBETH", "BETH", "BNSOL", "WBNB", "WETH", "BTCB", "RENBTC", "HBTC", "STETH", "WSTETH", "CBBTC",
    "LBTC", "SOLVBTC", "EETH", "WEETH", "CMETH", "METH", "RETH", "BBTC", "SBTC", "TBTC", "WSOL", "JITOSOL",
    "MSOL", "BNBX", "SLISBNB", "STBTC", "UBTC", "XSOLVBTC", "WBTCB",
}
LEVERAGED_SUFFIX = re.compile(r"^(?P<base>.+?)(UP|DOWN|BULL|BEAR)$")


def load_listing():
    sym = json.loads((SCRATCH / "listing" / "symbols.json").read_text())
    ei = json.loads((SCRATCH / "api_exchangeinfo" / "exchangeinfo.json").read_text())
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


def is_tokenized_stock(base, ei_entry):
    """Tokenized stocks/ETFs, recognised from exchangeInfo's permission sets or a hand list (filled from the
    symbol listing before any price was read; see PLAN.md)."""
    return base in TOKENIZED


TOKENIZED = {  # tokenized stocks, ETFs and RWA dollars listed in 2026 (one permission group in exchangeInfo)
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


# The brief: open nothing about pump.fun. PUMP is pump.fun's own token, so it is left out (added before any of its
# data was read; see PLAN.md Amendments).
NOTHING_ABOUT = {"PUMP"}


def exclusion_reason(symbol, base, bases, ei_entry=None):
    if base in NOTHING_ABOUT:
        return "pump.fun's own token (left out by the brief)"
    if base in STABLE_FIAT_PEGGED:
        return "stable/fiat/pegged"
    if base in WRAPPED:
        return "wrapped/staked"
    if is_leveraged(base, bases):
        return "leveraged"
    if is_tokenized_stock(base, ei_entry):
        return "tokenized stock"
    return None


def blinded(first_day):
    """True if the pair must be excluded by the blinding rule (or its first day is unknown)."""
    return first_day is None or first_day >= BLIND_FIRST_DAY
