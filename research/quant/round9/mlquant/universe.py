"""The universe (PLAN.md section 3): name exclusions (fixed before any price), the activity pre-filter and the
monthly top-20 by median daily quote volume of the previous month.

Usage (R9ML_SCRATCH set):
  python -I universe.py prefilter   # after fetch.py aggsizes: writes listing/prefilter.json
  python -I universe.py members     # after fetch.py rank: writes listing/universe.json and universe.csv here
"""
import json
import os
import sys
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script dir
from common import HERE, masked, raw_dir

FIRST_MONTH, LAST_MONTH = "2020-03", "2026-11"  # member months
N_MEMBERS, N_PREFILTER = 20, 150
BLIND_FIRST_MONTH = "2026-10"  # symbols whose first candle file is this month or later are never used

STABLE = {"USDC", "BUSD", "TUSD", "FDUSD", "USDP", "DAI", "USDE", "USD1", "RLUSD", "PYUSD", "USTC", "UST", "EUR", "GBP",
          "AEUR", "XUSD", "USDS", "FRAX", "SUSD", "LUSD", "GUSD", "EURI", "BFUSD"}
# commodities, indices, currencies and other non-crypto contracts
NONCRYPTO = {"PAXG", "XAUT", "XAU", "XAG", "XPT", "XPD", "COPPER", "NATGAS", "CL", "BZ", "BTCDOM", "DEFI", "FOOTBALL",
             "BLUEBIRD"}
# tokenized or synthetic stocks, ETFs and listed-company contracts (from symbol names only; all listed from 2026)
STOCKS = set("""
TSLA AMZN COIN CRCL HOOD INTC MSTR PLTR EWJ EWY GOOGL META NVDA PAYP AAPL AVGO BABA MSFT MU QQQ SNDK SPY TSM AMD ARM
BE BILL BRKB CBRS COHR CRWV CSCO DIS DRAM FLNC HD JPM LITE MRVL NBIS ORCL QCOM RKLB SOXL SPCX UBER USAR V WDC WMT AAOI
ADBE ALAB AMAT ASML ASTS AXTI BMNR BX CIEN COST CRDO CRM CRWD DELL DKNG EBAY EWT EWZ GLW GME HIMS HPE HYUNDAI IBM IREN
IWM KLAC KORU LLY LRCX NFLX NOK NOW NVO ONDS O RIVN SAMSUNG SKHYNIX SLX SMCI SONY SQQQ TQQQ URNM UVXY XLE ZM APP BITO
CAT FLEX FWDI GEV GS HK0700 HK1810 MUU PANW PENG POPMART PYPL SKHY SMH SNOW SNXX SOFI SOXS STRC TBT TENCENT TER TMF
TTWO TXN TZA VRT XBI CSOPSAMSUNG2L CSOPSKHYNIX2L CXMT DJT GDX GIGADEV HANMI IONQ KODEX200 KO KUAISHOU LGELECTRONICS
MARA MEITUAN MRK MRNA NAVER NET PDD RDDT SAMSUNGEM SHOP SKDD SKUU TEM UNITREE VST ZHONGJI ACN AMC ANET APLD BWET BYD
CRML CVNA DDOG GPRO GTLB HK0625 HK0992 HUT MDB MP NKE NVDL OKLO OURA PATH RUM TEAM TSLL TWST UNH XOM ZS ABBV AKAM
AMGN BAC CEG EIDO EQT EWZS IBKR MCD MELI MSTU OXY PFE RDW SMR SNPS STM VKTX ZCSH STXX
""".split())
# pump.fun-launched tokens (blinding; never used)
PUMPFUN = {"PNUT", "GOAT", "ACT", "MOODENG", "CHILLGUY", "FARTCOIN", "ZEREBRO", "GRIFFAIN", "PIPPIN", "SWARMS", "ARC",
           "ALCH", "AVAAI", "VINE", "BAN", "JELLYJELLY", "PUMP", "FWOG", "LUCE", "GIGA", "TROLL", "HOUSE", "MOTHER",
           "DADDY"}
MASKED_FROM = "2026-01"  # masked tickers listed from 2026 are listed-company contracts: excluded


def base_of(sym):
    b = sym[:-4]
    for p in ("1000000", "1000"):  # contract multipliers
        if b.startswith(p) and len(b) > len(p):
            return b[len(p):]
    return b


def excluded(sym, first_month):
    if not sym.endswith("USDT") or "_" in sym:
        return "name"
    b = base_of(sym)
    if b in STABLE or b.startswith("USD"):
        return "stable"
    if b in NONCRYPTO:
        return "noncrypto"
    if b in STOCKS:
        return "stock"
    if b in PUMPFUN:
        return "pumpfun"
    if masked(sym) != sym and (first_month is None or first_month >= MASKED_FROM):
        return "company"
    if first_month is None or first_month >= BLIND_FIRST_MONTH:
        return "late"
    return None


def candidates(syms):
    return sorted(s for s, v in syms.items() if excluded(s, (v["kl_months"] or [None])[0]) is None)


def month_add(m, k):
    y, mo = map(int, m.split("-"))
    t = y * 12 + mo - 1 + k
    return f"{t // 12:04d}-{t % 12 + 1:02d}"


def months_between(a, b):
    out, m = [], a
    while m <= b:
        out.append(m)
        m = month_add(m, 1)
    return out


def prefilter():
    lst = raw_dir("listing")
    syms = json.loads((lst / "symbols.json").read_text())
    agg = json.loads((lst / "aggsizes.json").read_text())
    cands = candidates(syms)
    pre = {}
    for m in months_between(FIRST_MONTH, LAST_MONTH):
        prev = month_add(m, -1)
        elig = [s for s in cands if syms[s]["kl_months"][0] <= month_add(m, -3) and prev in syms[s]["kl_months"]]
        sized = sorted((s for s in elig if prev in agg.get(s, {})), key=lambda s: (-agg[s][prev], s))
        extra = [s for s in elig if prev not in agg.get(s, {})]
        pre[m] = sized[:N_PREFILTER] + extra
    (lst / "prefilter.json").write_text(json.dumps(pre))
    print({m: len(v) for m, v in list(pre.items())[:3]}, "...", flush=True)


def month_daily_volume(path, month):
    """Median daily quote volume over the calendar month from a 4-hour candle file (missing days count as 0)."""
    import numpy as np
    import pandas as pd
    with zipfile.ZipFile(path) as z:
        raw = z.read(z.namelist()[0]).decode()
    rows = [ln.split(",") for ln in raw.splitlines() if ln and ln[0].isdigit()]
    t = pd.to_datetime([int(r[0]) for r in rows], unit="ms")
    qv = np.array([float(r[7]) for r in rows])
    s = pd.Series(qv, index=t)
    s = s[s.index.strftime("%Y-%m") == month]
    days = pd.date_range(f"{month}-01", periods=pd.Period(month).days_in_month, freq="D")
    return float(s.groupby(s.index.floor("D")).sum().reindex(days, fill_value=0.0).median())


def members():
    lst = raw_dir("listing")
    pre = json.loads((lst / "prefilter.json").read_text())
    agg = json.loads((lst / "aggsizes.json").read_text())
    kl = raw_dir("kl4h")
    uni, rows, recall = {}, [], []
    for m, ss in pre.items():
        prev = month_add(m, -1)
        vols = {}
        for s in ss:
            p = kl / f"{s}-4h-{prev}.zip"
            if p.exists():
                vols[s] = month_daily_volume(p, prev)
        ranked = sorted(vols, key=lambda s: (-vols[s], s))
        mem = ranked[:N_MEMBERS]
        if "BTCUSDT" not in mem and "BTCUSDT" in vols:
            mem = mem[:N_MEMBERS - 1] + ["BTCUSDT"]
        uni[m] = mem
        sized = [s for s in ss if prev in agg.get(s, {})]
        for i, s in enumerate(mem, 1):
            rows.append(f"{m},{i},{masked(s)},{vols[s]:.0f},{sized.index(s) + 1 if s in sized else ''}")
        recall.append(max((sized.index(s) + 1 for s in mem if s in sized), default=0))
    (lst / "universe.json").write_text(json.dumps(uni))
    (HERE / "universe.csv").write_text("month,rank,symbol,median_daily_quote_volume_prev_month,prefilter_rank\n"
                                       + "\n".join(rows) + "\n")
    late = sum(r > 0.8 * N_PREFILTER for r in recall)
    print(f"months {len(uni)}; members ever {len({s for v in uni.values() for s in v})}; "
          f"months whose worst member pre-filter rank is in the last fifth: {late}", flush=True)


if __name__ == "__main__":
    {"prefilter": prefilter, "members": members}[sys.argv[1]]()
