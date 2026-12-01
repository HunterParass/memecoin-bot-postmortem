"""Which Binance USDT spot pairs count as coins (PLAN.md section 2b). Decided from names only, before any price.

The exclusion sets for stablecoins, wrapped tokens, leveraged tokens and tokenized stocks are round 6's altcoin
study's (research/quant/round6/altmom/universe.py), reused. Added here: pump.fun tokens and every Solana memecoin
launched in 2024-2026 (pump.fun origin is hard to rule out from public lists), and the name filter (common.py).
"""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common  # noqa: E402

STABLE_FIAT_PEGGED = {
    'USDC', 'BUSD', 'TUSD', 'PAX', 'USDP', 'USDS', 'USDSB', 'USDSOLD', 'DAI', 'FDUSD', 'UST', 'USTC', 'USDE',
    'USD1', 'RLUSD', 'BFUSD', 'PYUSD', 'SUSD', 'XUSD', 'AEUR', 'EURI', 'EUR', 'GBP', 'AUD', 'TRY', 'BRL', 'RUB',
    'UAH', 'NGN', 'ZAR', 'IDRT', 'BIDR', 'BVND', 'BKRW', 'PAXG', 'XAUT', 'USDT', 'TUSDB', 'U', 'USDB', 'FRAX',
    'LUSD', 'GUSD', 'EURC', 'USDX', 'USDD', 'MXN', 'ARS', 'JPY', 'COP', 'CZK', 'PLN', 'RON', 'VAI', 'KGST',
}
WRAPPED = {
    'WBTC', 'WBETH', 'BETH', 'BNSOL', 'WBNB', 'WETH', 'BTCB', 'RENBTC', 'HBTC', 'STETH', 'WSTETH', 'CBBTC',
    'LBTC', 'SOLVBTC', 'EETH', 'WEETH', 'CMETH', 'METH', 'RETH', 'BBTC', 'SBTC', 'TBTC', 'WSOL', 'JITOSOL',
    'MSOL', 'BNBX', 'SLISBNB', 'STBTC', 'UBTC', 'XSOLVBTC', 'WBTCB',
}
TOKENIZED = {  # tokenized stocks, ETFs and RWA dollars listed in 2026
    'AAOIB', 'AAPLB', 'ADBEB', 'AGPUB', 'ALABB', 'AMATB', 'AMCB', 'AMDB', 'AMZNB', 'ANTB', 'APPB', 'ARMB', 'ARTYB',
    'ASMLB', 'ASTSB', 'AVGOB', 'AXTIB', 'BABAB', 'BBB', 'BEB', 'BMNRB', 'BNCB', 'BOTB', 'BRKBB', 'BSPB', 'CBRSB',
    'COHRB', 'COINB', 'CRCLB', 'CRDOB', 'CRMB', 'CRWDB', 'CRWVB', 'CYPHB', 'DELLB', 'DJTB', 'DRAMB', 'EWJB', 'EWTB',
    'EWYB', 'EWZB', 'EWZSB', 'FLNCB', 'FRHCB', 'FWDIB', 'GEVB', 'GLWB', 'GMEB', 'GOOGLB', 'GPROB', 'GSB', 'HIMSB',
    'HOODB', 'HPEB', 'IBITB', 'IBMB', 'IGVB', 'INTCB', 'INTWB', 'IRENB', 'IWMB', 'JPMB', 'KORUB', 'KSTRB', 'LITEB',
    'LLYB', 'MDBB', 'MELIB', 'METAB', 'MRNAB', 'MRVLB', 'MSFTB', 'MSTRB', 'MUB', 'MUUB', 'MVLLB', 'NBISB', 'NFLXB',
    'NOKB', 'NUB', 'NVDAB', 'ORCLB', 'PDDB', 'PENGB', 'PLTRB', 'PYPLB', 'QCOMB', 'QNTB', 'QQQB', 'RDDTB', 'RKLBB',
    'RWUSD', 'SECZB', 'SHAZB', 'SKDDB', 'SKHYB', 'SKUUB', 'SMCIB', 'SMHB', 'SNDKB', 'SNXXB', 'SOXLB', 'SOXSB',
    'SOXXB', 'SPCXB', 'SPYB', 'SQQQB', 'STXB', 'TMFB', 'TQQQB', 'TSLAB', 'TSMB', 'TTWOB', 'USARB', 'USDEB', 'UVXYB',
    'VSTB', 'WDCB', 'WENB', 'ZMB', 'TENCENTB',
}
LEVERAGED = re.compile(r'^(?P<base>.+?)(UP|DOWN|BULL|BEAR)$')
# pump.fun's own token, tokens launched on pump.fun, and every other Solana memecoin launched in 2024-2026 (filled
# from the list of base names, before any price; see PLAN.md section 2b).
PUMPFUN_OR_SOLANA_MEME_2024 = {'PUMP', 'PNUT', 'ACT', 'BOME', 'PENGU'}
# Kept: TRUMP (launched through Meteora, not pump.fun, as in round 8's attention study); WIF and BONK (launched
# before pump.fun existed); BNB Chain and Ethereum memecoins (not pump.fun).


def load_meta():
    ei = json.loads((common.RAW / 'binance_meta' / 'exchangeinfo.json').read_text())
    s3 = set()
    for p in sorted((common.RAW / 'binance_meta').glob('s3_list_*.xml')):
        s3 |= set(re.findall(r'<Prefix>data/spot/monthly/klines/([^<]+)/</Prefix>', p.read_text()))
    return ei, s3


def all_usdt_pairs():
    """{symbol: (base, status)} for every USDT spot pair in exchangeInfo or the archive listing."""
    ei, s3 = load_meta()
    out = {s['symbol']: (s['baseAsset'], s['status']) for s in ei['symbols'] if s['quoteAsset'] == 'USDT'}
    for s in s3:
        if s.endswith('USDT') and s not in out:
            out[s] = (s[:-4], 'archive only')
    return out


def exclusion(base, bases):
    if common.blocked_ticker(base):
        return 'name filter'
    if base in PUMPFUN_OR_SOLANA_MEME_2024:
        return 'pump.fun or 2024-26 Solana memecoin'
    if base in STABLE_FIAT_PEGGED:
        return 'stable/fiat/pegged'
    if base in WRAPPED:
        return 'wrapped/staked'
    m = LEVERAGED.match(base)
    if base in ('BULL', 'BEAR') or (m and m.group('base') in bases):
        return 'leveraged'
    if base in TOKENIZED:
        return 'tokenized stock'
    return None


def kept_pairs():
    pairs = all_usdt_pairs()
    bases = {b for b, _ in pairs.values()}
    return {s: v for s, v in pairs.items() if exclusion(v[0], bases) is None}
