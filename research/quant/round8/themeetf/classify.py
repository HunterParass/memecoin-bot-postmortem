"""The fixed name rule: which ETFs are US-equity, and which of those are specialized (sector or thematic) or broad.

Written and frozen before any price was downloaded (PLAN.md, section 3). It follows Ben-David, Franzoni, Kim and
Moussawi (2023) as closely as names allow: keep ETFs that hold US stocks; drop non-equity, foreign/global, leveraged
and inverse, option-overlay and industry-exclusion funds; specialized = one sector/industry (sector) or several tied
by a theme (thematic); broad = everything else that is left (broad indexes and smart beta: size, value, growth,
dividend, momentum, quality, low volatility, equal weight, broad ESG).

Usage as a check: python -I classify.py <names.csv>  (prints counts and a sample per class; no prices involved)
"""
import re

# ---- step 1: what is dropped (order matters only for the reason recorded) ----

LEVERAGED = [r"\b-?\d(\.\d+)?x\b", r"\bultra", r"\bshort\b", r"\binverse\b", r"\bbear\b", r"\bbull\b",
             r"\bleveraged?\b", r"\bdaily\b", r"\bmax\b", r"\bmicrosectors\b", r"\bstkd\b"]
OPTIONS = [r"\boptions?\b", r"covered call", r"buy-?write", r"premium income", r"\bbuffer", r"defined outcome",
           r"\bfloor\b", r"\baccelerated\b", r"\bbarrier\b", r"autocall", r"\bhedged?\b", r"tail risk",
           r"\bprotect", r"hedged\b", r"\benhanced income\b", r"income advantage", r"income edge", r"\bblast\b",
           r"\bweeklypay\b", r"\bcollar\b", r"\bboosted\b", r"\byieldmax\b", r"\bput ?write\b",
           r"\bdefined\b", r"\bstructured\b", r"\bincome strategy\b", r"\b0dte\b", r"\bweekly distribution\b"]
NONEQUITY = [r"\bbonds?\b", r"\btreasur(y|ies)\b", r"\bt-bills?\b", r"\bmunicipal\b", r"\bmuni\b",
             r"fixed income", r"\bcredit\b", r"\bloans?\b", r"\bmbs\b", r"mortgage-backed", r"\btips\b",
             r"inflation[- ]protected", r"money market", r"cash management", r"floating rate", r"\baggregate\b",
             r"\bduration\b", r"\bcurrenc(y|ies)\b", r"\bcurrencyshares\b", r"\bdollar\b", r"\byuan\b", r"\byen\b",
             r"\bcommodit(y|ies)\b", r"\bfutures\b", r"\bvix\b", r"\bpreferreds?\b", r"\bconvertibles?\b",
             r"real return", r"managed futures", r"\balternatives?\b", r"\barbitrage\b", r"long[/-]short",
             r"market neutral", r"\ballocation\b", r"\bbalanced\b", r"\bmoderate\b", r"\bconservative\b(?! values)",
             r"\baggressive\b", r"target date", r"\bretirement\b", r"multi-?asset", r"risk parity", r"\btactical\b",
             r"\betns?\b", r"exchange traded notes?", r"\bnotes?\b", r"\bipath\b", r"\belements\b", r"\btracers\b",
             r"\blinked\b", r"\bphysical\b", r"\bbullion\b", r"\bminishares\b", r"\bcorporate\b", r"\bsenior\b",
             r"\bincome opportunit", r"\bclo\b", r"\babs\b", r"\bsecuritized\b", r"\bsovereign\b(?!')",
             r"\bgovernment\b",
             r"(?<!equity )(?<!dividend )(?<!dividend & )\bincome\b", r"tax-exempt", r"\bladder\b", r"\b20[2-6]\d\b",
             r"inflation expectations", r"breakeven", r"inflation-linked", r"(?<!dividend )(?<!shareholder )\byield\b",
             r"yield(max|boost|shares)", r"nestyield", r"\bbdcs?\b", r"carbon (allowances?|credits?|strategy)",
             r"interest rate", r"beneficial interest", r"^ common units ", r"\bbitwise 10\b"]
VOL = r"\bvolatility\b"
VOL_OK = r"(low|minimum|min|lower)[ -]vol"
HIGH_YIELD = r"high[- ]yield"
CRYPTO_ASSET = r"\b(bitcoin|ether|ethereum|crypto|cryptocurrency|solana|xrp|litecoin|avalanche|cardano|polkadot|" \
               r"chainlink|sui|hbar|hedera|tron|stellar|aptos|digital assets?|staking|staked|hyperliquid|avax|" \
               r"injective|"\
               r"bittensor|ondo|near|polygon|altcoins?|zcash)\b"
CRYPTO_BRAND = r"\b(grayscale|canary|21shares|coinshares|osprey|hashdex|bitwise)\b"
CRYPTO_EQUITY = r"\b(miners?|mining|equit(y|ies)|industry|companies|blockchain|economy|innovators?|innovation|" \
                r"stocks?|treasury companies|infrastructure|technology|tech)\b"
COMMODITY = r"\b(oil|crude|natural gas|gasoline|heating oil|brent|gold|silver|platinum|palladium|copper|" \
            r"agricultur\w*|grains?|wheat|corn|soybeans?|sugar|coffee|cocoa|cotton|livestock|cattle|hogs|metals|" \
            r"aluminum|nickel|zinc)\b"
COMMODITY_EQUITY = r"\b(miners?|mining|equit(y|ies)|producers?|explorers?|exploration|royalt(y|ies)|companies|" \
                   r"stocks?|services|midstream|mlps?|pipelines?|infrastructure|agribusiness|& gas|and gas|" \
                   r"sector|industry|industries|select|energy|e&p|refin\w*|drillers|equipment|nuclear|" \
                   r"producers|streaming|juniors?)\b"
EQUITY_MARK = r"\b(equit(y|ies)|stocks?|dividends?|reits?|real estate)\b"
FOREIGN = [r"\binternational\b", r"\bintl\b", r"\bglobal\b", r"\bworld\b", r"\bworldwide\b", r"\bemerging\b",
           r"\bdeveloped\b", r"\beafe\b", r"\bacwi\b", r"\bforeign\b", r"\bex[- ]?u\.?s\.?a?\b", r"\bnon[- ]u\.?s",
           r"\bex-america", r"\bcountry\b", r"\bregions?\b", r"\bfrontier\b", r"\bbrics?\b", r"\badrs?\b",
           r"\beurope\w*", r"\beuro\w*", r"\basia\w*", r"\bpacific\b", r"\blatin\b", r"\bafrica\w*",
           r"middle east", r"\bgulf\b", r"\barab", r"\bnordic\b", r"\bscandinavia", r"far east", r"\bgreater\b",
           r"\bchin(a|ese)\b", r"\bjapan\w*", r"\bindia\b", r"\bindian\b", r"\bbrazil\w*", r"\bcanad\w*",
           r"\bmexic\w*", r"\bgerman\w*", r"\bfrance\b", r"\bfrench\b", r"\bital(y|ian)\b", r"\bspain\b",
           r"\bspanish\b", r"\bu\.?k\.?\b", r"united kingdom", r"\bbrit\w*", r"\bswi(tzerland|ss)\b",
           r"\bswed\w*", r"\bnorw\w*", r"\bdenmark\b", r"\bdanish\b", r"\bfinland\b", r"\bnetherlands\b",
           r"\bdutch\b", r"\bbelgi\w*", r"\baustria\w*", r"\bireland\b", r"\birish\b", r"\bisrael\w*",
           r"\bkorea\w*", r"\btaiwan\w*", r"hong kong", r"\bsingapore\b", r"\baustralia\w*", r"new zealand",
           r"\bindonesia\w*", r"\bmalaysia\w*", r"\bthai\w*", r"\bphilippine\w*", r"\bvietnam\w*", r"\brussia\w*",
           r"\bturk\w*", r"\bpol(and|ish)\b", r"\bgree(ce|k)\b", r"\bargentin\w*", r"\bchile\w*", r"\bcolombia\w*",
           r"\bperu\w*", r"\bsaudi\b", r"\bqatar\b", r"\buae\b", r"\begypt\w*", r"\bnigeria\w*", r"\bkenya\w*",
           r"\bpakistan\w*", r"\bportugal\b", r"\bhungar\w*", r"\bczech\b", r"\bkuwait\w*", r"\bbric\b",
           r"\bem\b", r"\bdm\b", r"\bkweb\b", r"\bcsi\b", r"\bmsci (all|emerging|eafe|world|acwi)",
           r"\bglobalization\b", r"\bint'l\b", r"chindia", r"\bnikkei\b", r"\bstoxx\b", r"\btopix\b", r"hang seng",
           r"\bdax\b", r"\bkospi\b", r"\bnifty\b", r"\bsensex\b", r"\bbovespa\b", r"\bnon-domestic\b", r"\boverseas\b",
           r"\babroad\b"]
EXCLUSION = [r"\bex[- ](energy|financials?|technology|tech|health|utilities|real estate|reits?|fossil|tobacco|"
             r"weapons?|china|sector)", r"fossil[- ]fuel[- ]free", r"fossil fuel reserves free", r"\bfossil free\b"]

# ---- step 2: specialized groups, first match wins; thematic groups come before sector groups ----

THEMATIC = [
    ("crypto_blockchain", r"\b(blockchain|bitcoin|crypto\w*|digital assets?|web3|ethereum|digital economy|stablecoins?|"
                          r"tokeni[sz]ation|onchain)\b"),
    ("cannabis", r"\b(cannabis|marijuana|hemp|alternative harvest|psychedelics?|psilocybin)\b"),
    ("clean_energy", r"\b(clean\w*|solar|wind|renewables?|hydrogen|fuel cells?|energy transition|smart grid|"
                     r"green energy|alternative energy|sustainable energy)\b"),
    ("ev_battery", r"\b(electric vehicles?|evs?|lithium|batter(y|ies)|autonomous|electrification|mobility|"
                   r"self-driving)\b"),
    ("ai_robotics", r"a\.i\.|\b(artificial intelligence|ai|robotics?|robots?|automation|machine learning|"
                    r"generative|intelligent|deep learning)\b"),
    ("space_drones", r"\b(space|satellites?|drones?|uav|rocket\w*|orbital)\b"),
    ("cyber", r"\b(cyber\w*|security|data security)\b"),
    ("cloud_data", r"\b(cloud|saas|data cent(er|re)s?|big data|internet of things|iot|digital infrastructure|"
                   r"edge computing|quantum|computing|5g|connectivity)\b"),
    ("internet_ecommerce", r"\b(internet|e-?commerce|online|social media|streaming|work from home|remote work|"
                           r"stay at home|creator economy|sharing economy|gig economy|subscription|digital)\b"),
    ("fintech", r"\b(fintech|financial technology|payments?|neobank\w*|digital banking)\b"),
    ("gaming_metaverse", r"\b(video games?|video gaming|e-?sports|gaming|metaverse|virtual reality|"
                         r"augmented reality|vr|sports betting|betting|igaming|casinos?|gambling|sports)\b"),
    ("genomics_medtech_theme", r"\b(genomic\w*|gene|genetics?|crispr|immunology|oncology|cancer|"
                               r"precision medicine|obesity|glp-?1|longevity|aging|telemedicine|telehealth|"
                               r"digital health|healthcare innovation|health innovation|psychedelic)\b"),
    ("innovation", r"\b(innovation|innovative|innovators?|disrupt\w*|next ?gen\w*|next generation|future\w*|"
                   r"transformational|exponential|breakthrough\w*|nanotech\w*|3d printing|fourth industrial|"
                   r"industrial revolution|emerging tech\w*|new economy|megatrends?|thematic|moonshots?)\b"),
    ("consumer_trends", r"\b(millennials?|gen z|generation z|pets?|pet care|wellness|fitness|luxury|women|gender|"
                        r"female|diversity|cannabis|food innovation|plant-based|vegan)\b"),
    ("values_religious", r"\b(catholic|christian|biblical\w*|faith\w*|shariah?|islamic|conservative values)\b"),
    ("new_issues", r"\b(ipos?|spacs?|spin-?offs?|spin off|new issues)\b"),
    ("resources_theme", r"\b(water|timber|forestry|agribusiness|agricultur\w*|farmland|rare earths?|"
                        r"critical minerals|strategic metals|uranium|nuclear|battery metals)\b"),
    ("infrastructure_theme", r"\b(infrastructure|reshoring|onshoring|nearshoring|manufacturing|"
                             r"american industrial renaissance|supply chains?)\b"),
]
SECTOR = [
    ("semis", r"\b(semiconductors?|semis?|chips?)\b"),
    ("tech", r"\b(technology|tech|software|information technology|networking)\b"),
    ("comms_media", r"\b(communications?|communication services|telecom\w*|media|entertainment|publishing)\b"),
    ("healthcare_biotech", r"\b(health|healthcare|health care|medical|pharmaceuticals?|pharma|biotech\w*|"
                           r"life sciences?|hospitals?|medtech|medical devices)\b"),
    ("energy", r"\b(energy|oil|gas|petroleum|exploration|midstream|mlps?|pipelines?|oil services|oilfield|"
               r"natural resources|coal|refiners?)\b"),
    ("financials", r"\b(financials?|finance|banks?|banking|bancorp|insurance|brokers?|capital markets|"
                   r"asset managers?|exchanges)\b"),
    ("real_estate", r"\b(real estate|reits?|homebuilders?|home construction|housing|mortgage)\b"),
    ("utilities", r"\b(utilit(y|ies))\b"),
    ("materials_mining", r"\b(materials|chemicals?|metals|mining|miners?|steel|gold|silver|copper|aluminum|"
                         r"precious metals|base metals|packaging)\b"),
    ("industrials_transport", r"\b(industrials?|aerospace|defen[cs]e|transportation|transports?|airlines?|jets|"
                              r"shipping|railroads?|trucking|construction|engineering|machinery|building|war|warfare|military|"
                              r"capital goods)\b"),
    ("consumer", r"\b(consumer|discretionary|staples|retail\w*|food|beverages?|restaurants?|leisure|travel|"
                 r"hotels?|lodging|apparel|automobiles?|autos?|household|cruise)\b"),
]
SECTOR_GROUPS = {g for g, _ in SECTOR}


def norm(name):
    """Lower-case, and neutralise sponsor names that contain rule words (Global X, U.S. Global, First Trust...)."""
    s = " " + (name or "").lower() + " "
    for a, b in [("global x", "globalx"), ("u.s. global", "usglobal"), ("us global", "usglobal"),
                 ("first trust", "firsttrust"), ("ark ", "ark "), ("spdr", "spdr"), ("direxion shares", "direxion"),
                 ("innovator etfs", "innovatoretfs"), ("innovator ", "innovatorfund "),
                 ("themes etf", "themesetf"), ("defiance", "defiance"), ("the future fund", "futurefund"),
                 ("future fund", "futurefund"), ("amplify", "amplify"), ("roundhill", "roundhill"),
                 ("strive", "strive"), ("subversive", "subversive"), ("columbia", "columbia"),
                 ("wisdomtree", "wisdomtree"), ("pacer", "pacer"), ("&", " & ")]:
        s = s.replace(a, b)
    return re.sub(r"\s+", " ", s)


def _any(pats, s):
    return any(re.search(p, s) for p in pats)


def classify(name):
    """-> (kind, group, reason). kind is 'specialized', 'broad' or 'excluded'."""
    s = norm(name)
    if _any(EXCLUSION, s):
        return "excluded", "", "industry exclusion"
    if _any(LEVERAGED, s):
        return "excluded", "", "leveraged/inverse"
    if _any(OPTIONS, s):
        return "excluded", "", "option overlay/hedged/buffer"
    if (re.search(CRYPTO_ASSET, s) or re.search(CRYPTO_BRAND, s)) and not re.search(CRYPTO_EQUITY, s):
        return "excluded", "", "crypto asset"
    if re.search(COMMODITY, s) and not re.search(COMMODITY_EQUITY, s):
        return "excluded", "", "commodity"
    if re.search(VOL, s) and not re.search(VOL_OK, s):
        return "excluded", "", "volatility product"
    if re.search(HIGH_YIELD, s) and not re.search(EQUITY_MARK, s):
        return "excluded", "", "non-equity"
    noneq = [p for p in NONEQUITY if re.search(p, s)]
    if noneq and not (re.search(EQUITY_MARK, s) and all(p in (r"\bcorporate\b", r"\bcredit\b", r"\bsenior\b")
                                                       for p in noneq)):
        if not (noneq == [r"\btreasur(y|ies)\b"] and re.search(r"treasury companies", s)):
            return "excluded", "", "non-equity"
    if _any(FOREIGN, s):
        return "excluded", "", "foreign/global"
    for g, p in THEMATIC:
        if re.search(p, s):
            return "specialized", g, "thematic"
    for g, p in SECTOR:
        if re.search(p, s):
            return "specialized", g, "sector"
    return "broad", "", "broad"


if __name__ == "__main__":
    import csv
    import random
    import sys
    from collections import Counter
    rows = list(csv.DictReader(open(sys.argv[1])))
    out = [(r["name"],) + classify(r["name"]) for r in rows]
    print(Counter((k, why) for _, k, _, why in out))
    print(Counter(g for _, k, g, _ in out if k == "specialized"))
    rnd = random.Random(1)
    for kind in ("specialized", "broad", "excluded"):
        sub = [o for o in out if o[1] == kind]
        print("----", kind, len(sub))
        for o in rnd.sample(sub, min(40, len(sub))):
            print("  ", o[2] or o[3], "|", o[0])
