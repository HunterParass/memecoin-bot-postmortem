"""Universe rules fixed in PLAN.md before any price was read: which mapped tokens count.

Out by Binance base asset (the lists of round6/altmom, copied): stablecoins, fiat and pegged tokens, wrapped and
staked tokens, leveraged tokens, tokenized stocks. Out by the blinding and memecoin rules: pump.fun's own token,
any token whose CoinGecko Solana address ends in "pump" (created on pump.fun), any token CoinGecko files under a
category whose name contains "meme" (case-insensitive), and any token first traded on Binance on/after 2026-10-17.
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
LEVERAGED_SUFFIX = re.compile(r"^(?P<base>.+?)(UP|DOWN|BULL|BEAR)$")
TOKENIZED_SUFFIX_B = re.compile(r"^[A-Z]{1,6}B$")  # 2026 tokenized stocks: checked against the hand list below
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
NOTHING_ABOUT = {"PUMP"}  # pump.fun's own token
PUMP_GECKO_IDS = {"pump-fun"}
MEME_CATEGORY = re.compile(r"meme", re.I)


def exclusion_reason(base, all_bases=()):
    if base in NOTHING_ABOUT:
        return "pump.fun's own token"
    if base in STABLE_FIAT_PEGGED:
        return "stable/fiat/pegged"
    if base in WRAPPED:
        return "wrapped/staked"
    if base in ("BULL", "BEAR"):
        return "leveraged"
    m = LEVERAGED_SUFFIX.match(base)
    if m and m.group("base") in all_bases:
        return "leveraged"
    if base in TOKENIZED:
        return "tokenized stock"
    return None


def meme_reason(gecko_id, platforms, categories):
    """The memecoin rule (fixed before any return): pump.fun-made, pump.fun's own, or a CoinGecko meme category."""
    if gecko_id in PUMP_GECKO_IDS:
        return "pump.fun's own token"
    sol = (platforms or {}).get("solana") or ""
    if sol.endswith("pump"):
        return "created on pump.fun"
    if any(MEME_CATEGORY.search(c or "") for c in categories or []):
        return "memecoin (CoinGecko category)"
    return None
