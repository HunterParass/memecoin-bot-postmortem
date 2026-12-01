"""Universe exclusions for new Binance spot listings, copied verbatim from research/quant/round6/altmom/universe.py
(lines 12-69, minus two unused file helpers): stablecoins, fiat and pegged tokens, wrapped and staked tokens,
leveraged tokens, tokenized stocks and pump.fun's own token, so the forward listing finder applies the rules of the
list shortnew used.
"""
import re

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


# (altmom's load_listing() and base_of() stood here: file helpers this read does not use; left out.)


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
