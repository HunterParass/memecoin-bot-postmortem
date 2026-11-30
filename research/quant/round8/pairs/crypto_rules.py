"""The crypto universe's exclusion rules, fixed in PLAN.md section 3 before any price was read.

Stablecoin, wrapped, leveraged and tokenized-stock lists are copied from ../../round6/altmom/universe.py.
"""
import re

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
TOKENIZED = {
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
MEMES = {
    "DOGE", "SHIB", "PEPE", "FLOKI", "BONK", "WIF", "BOME", "MEME", "PEOPLE", "TURBO", "NEIRO", "NEIROETH", "SATS",
    "1000SATS", "ORDI", "RATS", "PNUT", "ACT", "MOODENG", "GOAT", "BABYDOGE", "DOGS", "TRUMP", "MELANIA", "POPCAT",
    "MEW", "BRETT", "SPX", "FARTCOIN", "PENGU", "MOG", "BAN", "CHILLGUY", "CHEEMS", "BROCCOLI714", "BROCCOLIF3B",
    "TST", "MUBARAK", "KOMA", "HIPPO", "SLERF", "NOT", "ELON", "AKITA", "KISHU", "SAMO", "CAT", "COQ", "MYRO",
    "PONKE", "GIGA", "SUNDOG", "AIDOGE", "LADYS", "WEN", "DEGEN", "BANANAS31", "PIPPIN", "MEMEFI", "ZEREBRO", "FWOG",
    "GRIFFAIN", "AI16Z", "VINE", "JELLYJELLY", "TUT", "WHY", "X", "HMSTR", "CATI", "MAJOR", "PEIPEI", "WOJAK",
    "TOSHI", "MICHI", "MANEKI", "RETARDIO", "MOTHER", "DADDY", "BODEN", "TREMP", "LUCE", "NEIROCTO",
}
NOTHING_ABOUT = {"PUMP"}  # pump.fun's own token: the brief says nothing about pump.fun
LEVERAGED = re.compile(r"^(?P<base>.+?)(UP|DOWN|BULL|BEAR)$")
BLIND_FIRST_DAY = "2026-10-17"


def strip_prefix(base):
    for p in ("1000000", "1000", "1M"):
        if base.startswith(p) and len(base) > len(p):
            return base[len(p):]
    return base


def exclusion(base, bases):
    """Why a base coin is left out (None = kept)."""
    b = strip_prefix(base)
    if base in NOTHING_ABOUT or b in NOTHING_ABOUT:
        return "pump.fun"
    if base in MEMES or b in MEMES:
        return "memecoin"
    if b in STABLE_FIAT_PEGGED:
        return "stable/fiat/pegged"
    if b in WRAPPED:
        return "wrapped/staked"
    if b in ("BULL", "BEAR"):
        return "leveraged"
    m = LEVERAGED.match(b)
    if m and m.group("base") in bases:
        return "leveraged"
    if b in TOKENIZED:
        return "tokenized stock"
    return None


def perp_symbols(base):
    """The USD-M perpetual symbols a spot base coin may trade under (price multipliers don't change returns)."""
    return [base + "USDT", "1000" + base + "USDT", "1M" + base + "USDT", "1000000" + base + "USDT"]


def perp_multiplier(sym):
    for p, m in (("1000000", 1e6), ("1000", 1e3), ("1M", 1e6)):
        if sym.startswith(p):
            return m
    return 1.0
