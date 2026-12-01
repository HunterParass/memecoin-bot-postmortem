"""MOMLS forward read (research/forward/REGISTER.md, section 6). Frozen on Dec 1, 2026.

THE RULE (round9/mlquant's 30-day momentum long/short baseline, moved from daily to weekly rebalancing):
  Every Monday 00:00 UTC (t): take the eligible Binance USD-M USDT perpetuals (UNIVERSE below), keep the 20 with the
  highest median daily quote volume over the 30 UTC days before t (a day without a candle counts as 0), and rank
  those 20 by their 30-day return close(t) / close(t - 30 days) - 1 (close(x): the close of the daily candle that
  ends at x; ties by symbol, alphabetical first ranks higher). Go long the top 5 and short the bottom 5, each 1/5 of
  the account's value at t (1x gross a side, dollar neutral), traded at close(t). Positions drift with prices for the
  week; at the next Monday every position is traded back to its new target (names leaving are closed).
COSTS (round9/mlquant's normal costs): per side, on the traded notional, a 0.05% fee (Binance USD-M taker, VIP 0)
  plus slippage by the perp's mean daily quote volume over the 30 days before t: $1B or more 0.05%, $200M-1B 0.10%,
  less 0.20%. FUNDING: every real settlement s in (d, d + 1 day] is paid by longs and received by shorts (negative
  rates the other way) on the position's value at close(d) (a settlement exactly at a Monday 00:00 is charged to the
  outgoing week). Cash earns 0. A held perp with no candle on a day keeps its last close (0 return); one that does
  not trade at the next Monday is closed there at its last close (a delisting). If the account reaches 0 it is wiped
  out (-100%).
UNIVERSE at t (names, file names and file sizes only: decided before any price is read):
  1. USD-M perpetuals quoted in USDT: archive symbol folders ending in USDT with no underscore. Base = the symbol
     without USDT and without a 1000000, 10000, 1000 or 1M multiplier prefix.
  2. Not excluded by name: stablecoins, fiat and pegged (STABLE, or a base starting or ending with USD); gold, other
     commodities, indexes and other non-crypto contracts (NONCRYPTO); tokenized stocks, ETFs and company contracts
     (STOCKS); wrapped or staked coins (WRAPPED); pump.fun tokens (PUMPFUN; and for a perp first listed from Feb 2024
     on (pump.fun opened on Jan 19, 2024) whose base is not in KEPT, any base that a CoinGecko coin with a Solana
     address ending in "pump" uses as its ticker, from CoinGecko's coin list at the read).
  3. Listing age: its first monthly aggTrades file is for month(t) - 3 or earlier (about 60-90 days of history).
  4. A perp first listed on or after 2025-12-01 (from then on Binance listed stock and commodity perps) counts only
     if the spot pair base + USDT (or with the perp's multiplier prefix) has a daily candle file dated before the
     first day of month(t): only spot-listed crypto, so perp-only coins listed from Dec 2025 on are left out.
  5. Activity pre-filter: of those, the 150 with the largest monthly aggTrades file for month(t) - 1 (a trade count,
     known when that month ended); only these are ranked by volume.
  6. It has a close at t and at t - 30 days; of two perps on one base, the one with the higher volume.

WINDOW AND READS: weekly from the first rebalance, Monday 2026-12-07 00:00 UTC (look-back from 2026-11-06). Read 1
  (monitoring only): the 51 weeks to 2027-11-29, run from 2027-12-10. Final read: the 103 weeks to 2028-11-27, run
  from 2028-12-10 (2 years: power.py found under 50% power even at 3 years at the lead's own edge). Each read covers
  the whole weeks that end by Nov 30, so November's monthly funding files exist when it runs.
T-BILLS: the US Treasury's daily bill rates (13-week coupon equivalent, the rate published the day before, / 365).
THE BAR (both parts; P < 0.05 at the final read, P < 0.001 for an early claim at the interim read):
  1. Beats T-bills: mean weekly net log return minus the T-bill's > 0, P < 0.05 (circular block bootstrap of the
     weekly differences, 4-week blocks, 10,000 draws, seed 20261207, centred, one-sided). The uncentred position (the
     share of resampled means at or below 0) is reported.
  2. Beats random long/short picks with the same turnover: the rule ends above the random paths' median and fewer
     than 5% of 10,000 random paths end with at least as much money (P = (1 + that count) / 10,001; the share is the
     uncentred position). Each random path picks from the same 20 names each Monday, keeps as many names on each
     side as the rule kept, moves as many straight from one side to the other as the rule did and fills the rest at
     random from names it does not hold (round9/mlquant's null, weekly), same weights, costs and funding.
FUTILITY STOP (the interim read): if the cumulative net return is at or below the T-bills' over the same weeks, the
  test ends as a fail. A wiped-out account ends it as a fail too.

  python -I read.py --read 1|final        the registered reads (refuse to run before their dates)
  python -I read.py --historical START END [--raw DIR]
                                           validation on a past window: START a Monday, END = START + whole weeks,
                                           END at most 2024-08-01 (the lead's seen months stay out)
Downloads go to $FORWARD_SCRATCH/<folder> (one folder per source); nothing is written into the repository.
"""
import argparse
import datetime as dt
import io
import json
import re
import sys
import zipfile
from collections import defaultdict
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import fwcommon as fw  # noqa: E402

START = dt.date(2026, 12, 7)                # the first rebalance (a Monday)
# each read covers the whole weeks that end by Nov 30 of its year (the November funding files appear early December)
READS = {"1": {"weeks": 51, "not_before": dt.date(2027, 12, 10)},          # 2026-12-07 to 2027-11-29
         "final": {"weeks": 103, "not_before": dt.date(2028, 12, 10)}}     # 2026-12-07 to 2028-11-27
HIST_END_MAX = dt.date(2024, 8, 1)          # historical runs end by here: the lead's scored months stay unread
TOP, SIDE, PREFILTER, AGE_MONTHS = 20, 5, 150, 3
FEE = 0.0005
SPOT_RULE_FROM = "2025-12"                  # rule 4
PUMPFUN_OPEN = "2024-02"                    # rule 2: a perp first listed before this month cannot be a pump.fun token
ALPHA, ALPHA_EARLY = 0.05, 0.001
B_BOOT, B_RAND, BLOCK = 10_000, 10_000, 4
SEED = 20261207
DAY = dt.timedelta(days=1)
VISION = "https://data.binance.vision/data"
S3 = "https://s3-ap-northeast-1.amazonaws.com/data.binance.vision"
GECKO = "https://api.coingecko.com/api/v3/coins/list?include_platform=true"
TREASURY_SITE = "https://home.treasury.gov"
TREASURY_MANIFEST = TREASURY_SITE + "/api/rates/manifest.json"

# ---------------------------------------------------------------- frozen name lists (rule 2)
STABLE = {  # round9/mlquant's and shortnew's lists (any base starting or ending with USD is out as well)
    "USDC", "BUSD", "TUSD", "FDUSD", "USDP", "DAI", "USDE", "USD1", "RLUSD", "PYUSD", "USTC", "UST", "EUR", "GBP",
    "AEUR", "XUSD", "USDS", "FRAX", "SUSD", "LUSD", "GUSD", "EURI", "BFUSD", "PAX", "USDX", "USDD", "EURC", "U",
    "AUD", "TRY", "BRL", "USDB", "VAI", "IDRT", "BIDR"}
NONCRYPTO = {  # commodities, indexes and other non-crypto contracts
    "PAXG", "XAUT", "XAU", "XAG", "XPT", "XPD", "COPPER", "NATGAS", "CL", "BZ", "BTCDOM", "DEFI", "FOOTBALL",
    "BLUEBIRD", "DOTECO", "ALL"}
WRAPPED = {
    "WBTC", "WBETH", "BETH", "BNSOL", "WBNB", "WETH", "BTCB", "STETH", "WSTETH", "CBBTC", "LBTC", "SOLVBTC", "PUMPBTC",
    "EETH", "WEETH", "METH", "RETH", "TBTC", "WSOL", "JITOSOL", "MSOL", "BNBX", "SLISBNB", "STBTC", "UBTC"}
STOCKS = set("""
TSLA AMZN COIN CRCL HOOD INTC MSTR PLTR EWJ EWY GOOGL META NVDA PAYP AAPL AVGO BABA MSFT MU QQQ SNDK SPY TSM AMD ARM
BE BILL BRKB CBRS COHR CRWV CSCO DIS DRAM FLNC HD JPM LITE MRVL NBIS ORCL QCOM RKLB SOXL SPCX UBER USAR V WDC WMT AAOI
ADBE ALAB AMAT ASML ASTS AXTI BMNR BX CIEN COST CRDO CRM CRWD DELL DKNG EBAY EWT EWZ GLW GME HIMS HPE HYUNDAI IBM IREN
IWM KLAC KORU LLY LRCX NFLX NOK NOW NVO ONDS O RIVN SAMSUNG SKHYNIX SLX SMCI SONY SQQQ TQQQ URNM UVXY XLE ZM APP BITO
CAT FLEX FWDI GEV GS HK0700 HK1810 MUU PANW PENG POPMART PYPL SKHY SMH SNOW SNXX SOFI SOXS STRC TBT TENCENT TER TMF
TTWO TXN TZA VRT XBI CSOPSAMSUNG2L CSOPSKHYNIX2L CXMT DJT GDX GIGADEV HANMI IONQ KODEX200 KO KUAISHOU LGELECTRONICS
MARA MEITUAN MRK MRNA NAVER NET PDD RDDT SAMSUNGEM SHOP SKDD SKUU TEM UNITREE VST ZHONGJI ACN AMC ANET APLD BWET BYD
CRML CVNA DDOG GPRO GTLB HK0625 HK0992 HUT MDB MP NKE NVDL OKLO OURA PATH RUM TEAM TSLL TWST UNH XOM ZS ABBV AKAM
AMGN BAC CEG EIDO EQT EWZS IBKR MCD MELI MSTU OXY PFE RDW SMR SNPS STM VKTX ZCSH STXX AMDL ARTY CCJ ETN FRHC HK1888
IBIT IGV JNJ NIO SOXX XIAOMI AGPU BNC BOT BSP CYPH INTW KSTR MVLL SECZ SHAZ WEN MINIMAX ZHIPU USDBRL USDEX
""".split())
PUMPFUN = {  # round9/mlquant's list and shortnew's blinding.json exclusions
    "PNUT", "GOAT", "ACT", "MOODENG", "CHILLGUY", "FARTCOIN", "ZEREBRO", "GRIFFAIN", "PIPPIN", "SWARMS", "ARC", "ALCH",
    "AVAAI", "VINE", "BAN", "JELLYJELLY", "PUMP", "FWOG", "LUCE", "GIGA", "TROLL", "HOUSE", "MOTHER", "DADDY", "42",
    "ARIA", "LYN", "MYRO"}
KEPT = {  # shortnew's hand checks: same-ticker pump.fun coins exist, but this base is a different, older coin
    "ACE", "AI", "ALPACA", "ALPHA", "ANIME", "ATM", "AUTO", "AVA", "B", "BABY", "BANANA", "BEL", "BETA", "BID", "BOME",
    "CC", "CHIP", "DOT", "FARM", "FLOW", "FUN", "GAL", "GENIUS", "HOLO", "JOE", "LEVER", "MARSCOIN", "MASK", "MC",
    "ME", "MEGA", "MEME", "MIR", "NEIRO", "OMNI", "PEPE", "PERP", "PIXEL", "QI", "ROBO", "SOLV", "TAO", "THE", "TOKEN",
    "TRUTH", "TST", "TURTLE", "VOXEL", "WIF", "WLFI", "WOO"}
PREFIXES = ("1000000", "10000", "1000", "1M")


# ---------------------------------------------------------------- small helpers
def month_add(m: str, k: int) -> str:
    y, mo = int(m[:4]), int(m[5:7])
    t = y * 12 + mo - 1 + k
    return f"{t // 12:04d}-{t % 12 + 1:02d}"


def months_of(a: dt.date, b: dt.date):
    """'YYYY-MM' of every month that has a day in [a, b]."""
    out, m = [], f"{a:%Y-%m}"
    while m <= f"{b:%Y-%m}":
        out.append(m)
        m = month_add(m, 1)
    return out


def base_of(sym: str):
    """(base, multiplier prefix) of a USDT perp symbol."""
    b = sym[:-4]
    for p in PREFIXES:
        if b.startswith(p) and len(b) > len(p):
            return b[len(p):], p
    return b, ""


def name_rule(sym: str, first_month: str, pumps) -> str | None:
    """Why a symbol is out by name (rules 1-2), or None. Uses no price."""
    if not sym.endswith("USDT") or "_" in sym:
        return "not a USDT perpetual"
    b, _ = base_of(sym)
    if b in STABLE or b.startswith("USD") or b.endswith("USD"):
        return "stablecoin, fiat or pegged"
    if b in NONCRYPTO:
        return "commodity or index"
    if b in STOCKS:
        return "stock, ETF or company contract"
    if b in WRAPPED:
        return "wrapped or staked"
    if b in PUMPFUN:
        return "pump.fun"
    if first_month >= PUMPFUN_OPEN and b not in KEPT and b.upper() in pumps:
        return "pump.fun ticker (CoinGecko)"
    return None


def read_zip_rows(path: Path):
    """Rows of the CSV in a Binance archive zip, header lines skipped."""
    with zipfile.ZipFile(path) as z:
        raw = z.read(z.namelist()[0]).decode()
    return [ln.split(",") for ln in raw.splitlines() if ln and ln[0].isdigit()]


def to_ms(x: int) -> int:
    return x // 1000 if x > 10**14 else x   # some newer files stamp microseconds


def day_ms(d: dt.date) -> int:
    return int(dt.datetime(d.year, d.month, d.day, tzinfo=dt.timezone.utc).timestamp() * 1000)


# ---------------------------------------------------------------- names and file listings (no prices)
def s3_keys(prefix: str, max_keys: int | None = None):
    """(key, size) of every file under a data.binance.vision prefix."""
    out, marker = [], ""
    while True:
        q = f"{S3}?prefix={prefix}" + (f"&marker={marker}" if marker else "") + (
            f"&max-keys={max_keys}" if max_keys else "")
        body = fw.get(q).decode()
        keys = re.findall(r"<Key>([^<]+)</Key>", body)
        out += list(zip(keys, map(int, re.findall(r"<Size>(\d+)</Size>", body))))
        if max_keys or "<IsTruncated>true</IsTruncated>" not in body or not keys:
            return out
        marker = keys[-1]


def fetch_listing(raw: Path):
    """{symbol: {month: aggTrades file size}} for every USD-M symbol (the archive's monthly aggTrades listing)."""
    f = fw.newdir(raw, "listing") / "aggtrades_sizes.json"
    if f.exists():
        return json.loads(f.read_text())
    out = defaultdict(dict)
    for k, s in s3_keys("data/futures/um/monthly/aggTrades/"):
        m = re.fullmatch(r"data/futures/um/monthly/aggTrades/([^/]+)/\1-aggTrades-(\d{4})-(\d{2})\.zip", k)
        if m:
            out[m.group(1)][f"{m.group(2)}-{m.group(3)}"] = s
    f.write_text(json.dumps(out))
    return dict(out)


def fetch_pumps(raw: Path):
    """Upper-case tickers of every CoinGecko coin with a Solana address ending in 'pump' (pump.fun's suffix)."""
    f = fw.newdir(raw, "gecko") / "coins_platforms.json"
    if not f.exists():
        try:
            f.write_bytes(fw.get(GECKO, gap=2.0))
        except Exception as e:  # the blinding rule needs it: never go on without it
            sys.exit(f"CoinGecko's coin list is unavailable ({e}): run later")
    out = set()
    for c in json.loads(f.read_text()):
        if ((c.get("platforms") or {}).get("solana") or "").endswith("pump"):
            out.add((c.get("symbol") or "").upper())
    if len(out) < 100:
        sys.exit("CoinGecko's coin list looks incomplete: run later")
    return out


def spot_first_day(raw: Path):
    """A function: perp symbol -> the date of the first daily spot candle file of base + USDT (or with the perp's
    multiplier prefix), or None (rule 4). Answers are cached in the raw folder."""
    f = fw.newdir(raw, "spot_listing") / "first_days.json"
    have = json.loads(f.read_text()) if f.exists() else {}

    def first_day(s):
        if s not in have:
            b, p = base_of(s)
            first = None
            for pair in dict.fromkeys([f"{b}USDT", f"{p}{b}USDT"]):
                ks = s3_keys(f"data/spot/daily/klines/{pair}/1d/", max_keys=5)
                ds = [m.group(1) for m in (re.search(r"(\d{4}-\d{2}-\d{2})\.zip$", k) for k, _ in ks) if m]
                if ds and (first is None or min(ds) < first):
                    first = min(ds)
            have[s] = first
            f.write_text(json.dumps(have))
        return have[s]
    return first_day


# ---------------------------------------------------------------- the universe
def weeks_of(start: dt.date, n: int):
    return [start + dt.timedelta(days=7 * k) for k in range(n)]


def prefilter(listing, months, pumps, spot_first=lambda s: None, excluded=None):
    """{month M: the PREFILTER eligible symbols with the largest aggTrades file of M - 1} (rules 1-5). spot_first(s)
    gives the first spot day ('YYYY-MM-DD' or None) of a perp that rule 4 must check; it is asked only for perps
    that would otherwise make the cut (same result, fewer listings)."""
    first = {s: min(v) for s, v in listing.items() if v}
    ok = {}
    for s, fm in first.items():
        why = name_rule(s, fm, pumps)
        if why is None:
            ok[s] = fm
        elif excluded is not None:
            excluded[why].append(s)
    pre = {}
    for M in months:
        prev = month_add(M, -1)
        el = sorted((s for s, fm in ok.items() if fm <= month_add(M, -AGE_MONTHS) and prev in listing[s]),
                    key=lambda s: (-listing[s][prev], s))
        keep = []
        for s in el:
            if ok[s] >= SPOT_RULE_FROM:
                sf = spot_first(s)
                if sf is None or sf >= f"{M}-01":
                    continue
            keep.append(s)
            if len(keep) == PREFILTER:
                break
        pre[M] = keep
    return pre


# ---------------------------------------------------------------- prices and funding
def fetch_klines(raw: Path, needs, listing):
    """Daily candles: monthly 1d zips for each (symbol, month) needed, daily zips when a monthly one is missing."""
    d = fw.newdir(raw, "klines_1d")
    jobs = sorted((s, m) for s, ms in needs.items() for m in ms if m in listing.get(s, {}))
    for i, (s, m) in enumerate(jobs):
        f = d / f"{s}-1d-{m}.zip"
        if f.exists() or (d / f"{s}-1d-{m}.none").exists():
            continue
        b = fw.get(f"{VISION}/futures/um/monthly/klines/{s}/1d/{s}-1d-{m}.zip", ok404=True)
        if b is None:
            rows = []
            y, mo = int(m[:4]), int(m[5:])
            day = dt.date(y, mo, 1)
            while f"{day:%Y-%m}" == m and day < fw.today_utc():
                bd = fw.get(f"{VISION}/futures/um/daily/klines/{s}/1d/{s}-1d-{day}.zip", ok404=True)
                if bd is not None:
                    with zipfile.ZipFile(io.BytesIO(bd)) as z:
                        rows += [ln for ln in z.read(z.namelist()[0]).decode().splitlines() if ln[:1].isdigit()]
                day += DAY
            if not rows:
                (d / f"{s}-1d-{m}.none").write_text("")
                continue
            buf = io.BytesIO()
            with zipfile.ZipFile(buf, "w") as z:
                z.writestr(f"{s}-1d-{m}.csv", "\n".join(rows) + "\n")
            b = buf.getvalue()
        f.write_bytes(b)
        if (i + 1) % 200 == 0:
            print(f"  candles: {i + 1}/{len(jobs)} files", file=sys.stderr, flush=True)
    return d


def load_daily(folder: Path, syms, d0: dt.date, n_days: int):
    """close[day, sym] (the close of the candle that opens on d0 + day) and quote volume, NaN when absent."""
    pos = {s: j for j, s in enumerate(syms)}
    close = np.full((n_days, len(syms)), np.nan)
    qv = np.full((n_days, len(syms)), np.nan)
    m0 = day_ms(d0)
    for f in folder.glob("*.zip"):
        s = f.name.split("-1d-")[0]
        if s not in pos:
            continue
        for r in read_zip_rows(f):
            k = (to_ms(int(r[0])) - m0) // 86_400_000
            if 0 <= k < n_days:
                close[k, pos[s]] = float(r[4])
                qv[k, pos[s]] = float(r[7])
    return close, qv


def fetch_funding(raw: Path, needs, listing):
    """Monthly funding files for each (symbol, month) needed; a missing file is recorded (its funding counts 0)."""
    d = fw.newdir(raw, "funding")
    missing = []
    for s, ms in sorted(needs.items()):
        for m in sorted(ms):
            f = d / f"{s}-fundingRate-{m}.zip"
            if f.exists():
                continue
            if (d / f"{s}-fundingRate-{m}.none").exists():
                missing.append(f"{fw.safe(s)} {m}")
                continue
            b = fw.get(f"{VISION}/futures/um/monthly/fundingRate/{s}/{s}-fundingRate-{m}.zip", ok404=True)
            if b is None:
                if m in listing.get(s, {}):
                    missing.append(f"{fw.safe(s)} {m}")
                (d / f"{s}-fundingRate-{m}.none").write_text("")
                continue
            f.write_bytes(b)
    return d, missing


def load_funding(folder: Path, syms, d0: dt.date, n_days: int):
    """F[day, sym]: the sum of the funding rates settled in (day 00:00, day + 1 00:00]."""
    pos = {s: j for j, s in enumerate(syms)}
    F = np.zeros((n_days, len(syms)))
    m0 = day_ms(d0)
    seen = defaultdict(set)
    for f in folder.glob("*.zip"):
        s = f.name.split("-fundingRate-")[0]
        if s not in pos:
            continue
        for r in read_zip_rows(f):
            ms = (to_ms(int(r[0])) + 30_000) // 60_000 * 60_000   # stamps sit a few ms after the minute
            if ms in seen[s]:
                continue
            seen[s].add(ms)
            k = -(-(ms - m0) // 86_400_000) - 1                      # (day, day + 1] holds it
            if 0 <= k < n_days:
                F[k, pos[s]] += float(r[-1])
    return F


def fetch_bills(raw: Path, years):
    """The US Treasury's daily bill-rate CSVs into raw/treasury_bills/. Since Dec 1, 2026 the Treasury serves them as
    archive files listed in its rates manifest (bill-rates-2020-2023.csv, bill-rates-2024.csv, ...): for each year the
    narrowest file that covers it. Years no archive file covers come from the older one-file-a-year URL."""
    d = fw.newdir(raw, "treasury_bills")
    files = {}
    try:
        man = json.loads(fw.get(TREASURY_MANIFEST, gap=1.2))
        for a in man.get("artifacts", []):
            m = re.search(r"/daily-treasury-rate-archives/bill-rates-(\d{4})(?:-(\d{4}))?\.csv$", a.get("path", ""))
            if m:
                files[a["path"]] = (int(m.group(1)), int(m.group(2) or m.group(1)))
    except Exception as e:  # the manifest moved or failed: the older URL below
        print(f"Treasury manifest unavailable ({e})", file=sys.stderr, flush=True)
    todo = set(years)
    for y in sorted(years):
        cover = sorted((b - a, p) for p, (a, b) in files.items() if a <= y <= b)
        if not cover:
            continue
        p = cover[0][1]
        f = d / p.rsplit("/", 1)[1]
        if not f.exists() or f.stat().st_size == 0:
            f.write_bytes(fw.get(TREASURY_SITE + p, gap=1.2))
        todo.discard(y)
    for y in sorted(todo):
        f = d / f"legacy-{y}.csv"
        if not f.exists() or f.stat().st_size == 0:
            b = fw.get(fw.TREASURY.format(y=y), gap=1.2, ok404=True)
            if b is None:
                sys.exit(f"the Treasury's bill rates for {y} are unavailable: run later")
            f.write_bytes(b)
    return d


def tbill_daily(raw: Path, d0: dt.date, n_days: int):
    """Daily T-bill return (the 13-week coupon-equivalent rate known the day before, / 365) for each day."""
    years = range(d0.year - 1, (d0 + dt.timedelta(days=n_days)).year + 1)
    folder = fetch_bills(raw, [y for y in years if y <= fw.today_utc().year])
    return tbill_series(bill_rates([f.read_text() for f in sorted(folder.glob("*.csv"))]), d0, n_days)


def _bill_date(s: str) -> dt.date:
    """The Treasury's dates: 01/02/2024, or 1/4/10 in its 2010-2019 archive file, or 2024-01-02."""
    for f in ("%m/%d/%Y", "%m/%d/%y", "%Y-%m-%d"):
        try:
            return dt.datetime.strptime(s.strip(), f).date()
        except ValueError:
            pass
    raise ValueError(f"unknown Treasury date {s!r}")


def bill_rates(texts):
    """{date: 13-week coupon-equivalent rate in %} from the Treasury's CSV texts (old and new headers)."""
    vals = {}
    for t in texts:
        df = pd.read_csv(io.StringIO(t), dtype=str)
        dcol = [c for c in df.columns if c.strip().lower() == "date"][0]
        col = [c for c in df.columns if "13" in c and "COUPON" in c.upper()][0]
        for d, v in zip(df[dcol], pd.to_numeric(df[col], errors="coerce")):
            if isinstance(d, str) and v == v:
                vals[_bill_date(d)] = float(v)
    return vals


def tbill_series(vals, d0: dt.date, n_days: int):
    """Daily simple T-bill returns for d0 .. d0 + n_days - 1: the last rate published before each day, / 365."""
    s = pd.Series(vals).sort_index()
    idx = [d0 - dt.timedelta(days=10) + dt.timedelta(days=i) for i in range(n_days + 11)]
    s = s.reindex(s.index.union(idx)).ffill().shift(1).reindex(idx)   # the rate known the day before
    out = s.to_numpy()[10:10 + n_days] / 100 / 365
    if not np.isfinite(out).all():
        sys.exit("T-bill rates missing for some days")
    return out


# ---------------------------------------------------------------- picks
def picks(close, qv, pre_syms, k0, syms_pos):
    """The rule at day index k0 (= t): members (top 20 by 30-day median volume), longs and shorts. close/qv rows are
    candle days; close(t) is row k0 - 1, close(t - 30) row k0 - 31; volume rows k0 - 30 .. k0 - 1."""
    rows = []
    for s in pre_syms:
        j = syms_pos[s]
        c1, c0 = close[k0 - 1, j], close[k0 - 31, j]
        if not (c1 > 0 and c0 > 0):
            continue
        v = np.nan_to_num(qv[k0 - 30:k0, j], nan=0.0)
        rows.append((s, float(np.median(v)), float(v.mean()), c1 / c0 - 1))
    rows.sort(key=lambda r: (-r[1], r[0]))
    seen, mem = set(), []
    for r in rows:
        b = base_of(r[0])[0]
        if b in seen:
            continue
        seen.add(b)
        mem.append(r)
        if len(mem) == TOP:
            break
    n = min(SIDE, len(mem) // 2)
    srt = sorted(mem, key=lambda r: (-r[3], r[0]))
    return mem, [r[0] for r in srt[:n]], [r[0] for r in srt[len(srt) - n:]] if n else []


def slippage(avgvol):
    v = np.nan_to_num(avgvol, nan=0.0)
    return np.where(v >= 1e9, 0.0005, np.where(v >= 2e8, 0.0010, 0.0020))


# ---------------------------------------------------------------- the engine (one or many paths)
def simulate(weights, R, F, C, rebal_days, n_days, P=1, record_all=True):
    """Targets at each rebalance, daily drift in between. weights: an iterator giving the (P, S) target weights
    (fractions of the account) at each rebalance in turn; R: (n_days, S) daily simple returns; F: (n_days, S) funding
    rates settled in (day, day + 1]; C: (n_reb, S) cost a side. Returns the account values (P, n_days + 1) at every
    day boundary (record_all) or (P, n_reb + 1) at the rebalances and the end, and per-rebalance turnover, costs and
    funding (n_reb, P) as fractions of the account at the rebalance."""
    n_reb = len(rebal_days)
    S = R.shape[1]
    E = np.ones(P)
    q = np.zeros((P, S))
    vals = np.ones((P, n_days + 1 if record_all else n_reb + 1))
    turn, cost, fund = np.zeros((n_reb, P)), np.zeros((n_reb, P)), np.zeros((n_reb, P))
    rb = {d: i for i, d in enumerate(rebal_days)}
    alive = np.ones(P, bool)
    i, e0 = -1, np.ones(P)
    for d in range(n_days):
        if d in rb:
            i = rb[d]
            if not record_all:
                vals[:, i] = E
            e0 = np.where(E > 0, E, 1.0)
            tgt = next(weights) * E[:, None]
            tr = np.abs(tgt - q)
            c = tr @ C[i]
            turn[i], cost[i] = tr.sum(1) / e0, c / e0
            E = E - c
            q = tgt
        f = q @ F[d]
        fund[i] += f / e0
        E = E + q @ R[d] - f
        q = q * (1.0 + R[d])[None, :]
        dead = alive & (E <= 0)
        if dead.any():
            E[dead], q[dead] = 0.0, 0.0
            alive &= ~dead
        if record_all:
            vals[:, d + 1] = E
    if not record_all:
        vals[:, n_reb] = E
    return vals, turn, cost, fund


def _top(keys, m):
    """Mask of the m largest non-negative keys in each row (round9/mlquant's helper)."""
    P, S = keys.shape
    sel = np.zeros((P, S), bool)
    if m <= 0:
        return sel
    idx = np.argsort(-keys, axis=1)[:, :m]
    ok = np.take_along_axis(keys, idx, 1) >= 0
    rows = np.repeat(np.arange(P)[:, None], m, 1)
    sel[rows[ok], idx[ok]] = True
    return sel


def _top_var(keys, m):
    """As _top with a per-row count m (P,)."""
    P, S = keys.shape
    order = np.argsort(-keys, axis=1)
    rank = np.empty_like(order)
    np.put_along_axis(rank, order, np.arange(S)[None, :].repeat(P, 0), 1)
    return (rank < np.asarray(m)[:, None]) & (keys >= 0)


def rule_weights(Lm, Sm):
    """The rule's targets: +1/n on each long, -1/n on each short (1x gross a side). Yields (1, S) per rebalance."""
    for L, S in zip(Lm, Sm):
        yield (np.where(L, 1.0 / max(L.sum(), 1), 0.0) - np.where(S, 1.0 / max(S.sum(), 1), 0.0))[None, :]


def random_weights(Lm, Sm, member, n_paths, rng):
    """Random long/short picks with the rule's turnover (round9/mlquant's xs_random_paths, weekly): each Monday each
    side keeps as many of its names as the rule kept, takes as many straight from the other side as the rule moved,
    and fills the rest at random from members it holds on neither side. Lm, Sm, member: (n_reb, S) bool. Yields the
    (n_paths, S) targets per rebalance."""
    n_reb, S = Lm.shape
    HL, HS = np.zeros((n_paths, S), bool), np.zeros((n_paths, S), bool)
    pL, pS = np.zeros(S, bool), np.zeros(S, bool)
    for k in range(n_reb):
        nL, nS = int(Lm[k].sum()), int(Sm[k].sum())
        keepL, flipL = int((Lm[k] & pL).sum()), int((Lm[k] & pS).sum())
        keepS, flipS = int((Sm[k] & pS).sum()), int((Sm[k] & pL).sum())
        mem = member[k][None, :]
        newL, newS = np.zeros_like(HL), np.zeros_like(HS)
        if nL > 0:
            def key():
                return rng.random((n_paths, S))
            newL = _top(np.where(HL & mem, key(), -1.0), keepL)
            newS = _top(np.where(HS & mem, key(), -1.0), keepS)
            fL = _top(np.where(HS & mem & ~newS, key(), -1.0), flipL)
            fS = _top(np.where(HL & mem & ~newL, key(), -1.0), flipS)
            newL |= fL
            newS |= fS
            for side, n_side in ((newL, nL), (newS, nS)):
                fresh = mem & ~HL & ~HS & ~newL & ~newS
                side |= _top_var(np.where(fresh, key(), -1.0), n_side - side.sum(1))
                anyfree = mem & ~newL & ~newS
                side |= _top_var(np.where(anyfree, key(), -1.0), n_side - side.sum(1))
        yield np.where(newL, 1.0 / max(nL, 1), 0.0) - np.where(newS, 1.0 / max(nS, 1), 0.0)
        HL, HS, pL, pS = newL, newS, Lm[k], Sm[k]


# ---------------------------------------------------------------- statistics
def block_boot(d, b=B_BOOT, block=BLOCK, seed=SEED):
    """Circular block bootstrap of a weekly series: (mean, centred one-sided P, uncentred share of means <= 0)."""
    d = np.asarray(d, float)
    n = len(d)
    rng = np.random.default_rng(seed)
    nb = -(-n // block)
    st = rng.integers(0, n, size=(b, nb))
    idx = ((st[:, :, None] + np.arange(block)[None, None, :]).reshape(b, -1)[:, :n]) % n
    means = d[idx].mean(1)
    m = float(d.mean())
    return m, float((1 + np.sum(means - m >= m)) / (b + 1)), float(np.mean(means <= 0))


def summary(vals_day, turn, cost, fund, n_days):
    """CAGR, total, $2,000, worst drop, Sharpe (daily, 365) and yearly turnover, costs and funding of one path."""
    v = vals_day
    yrs = n_days / 365.0
    ok = v > 0
    lr = np.diff(np.log(np.where(ok, v, np.nan)))
    dd = float(np.min(v / np.maximum.accumulate(v) - 1))
    sd = np.nanstd(lr, ddof=1)
    g = v[-1]
    return {"cagr": float(g ** (1 / yrs) - 1) if g > 0 else -1.0, "total": float(g - 1), "usd_2000": float(2000 * g),
            "worst_drop": dd, "sharpe": float(np.nanmean(lr) / sd * np.sqrt(365)) if sd > 0 else None,
            "turnover_per_year": float(turn.sum() / yrs), "costs_per_year": float(cost.sum() / yrs),
            "funding_per_year": float(fund.sum() / yrs), "wiped_out": bool(g <= 0)}


# ---------------------------------------------------------------- the whole read
def build(raw: Path, start: dt.date, n_weeks: int, log=print):
    """Everything the rule needs for n_weeks from start: picks, matrices and T-bills (downloads as needed)."""
    weeks = weeks_of(start, n_weeks)
    end = start + dt.timedelta(days=7 * n_weeks)
    d0 = start - dt.timedelta(days=31)               # the first candle day needed (close(start - 30))
    n_days = (end - d0).days                         # candle days d0 .. end - 1
    months = sorted({f"{t:%Y-%m}" for t in weeks})
    listing = fetch_listing(raw)
    pumps = fetch_pumps(raw)                         # blinding by name, before any price is requested
    excluded = defaultdict(list)
    pre = prefilter(listing, months, pumps, spot_first_day(raw), excluded)
    needs = defaultdict(set)
    for t in weeks:
        for s in pre[f"{t:%Y-%m}"]:
            needs[s].update(months_of(t - dt.timedelta(days=31), t + dt.timedelta(days=6)))
    log(f"universe: {len(needs)} pre-filtered perps; downloading their daily candles")
    kfold = fetch_klines(raw, needs, listing)
    syms = sorted(needs)
    spos = {s: j for j, s in enumerate(syms)}
    close, qv = load_daily(kfold, syms, d0, n_days)
    reb = [(t - d0).days for t in weeks]
    per = []
    for t, k0 in zip(weeks, reb):
        mem, L, S = picks(close, qv, pre[f"{t:%Y-%m}"], k0, spos)
        per.append({"t": str(t), "members": mem, "long": L, "short": S})
    used = sorted({r[0] for p in per for r in p["members"]})
    fneeds = defaultdict(set)
    for p, t in zip(per, weeks):
        for r in p["members"]:
            fneeds[r[0]].update(months_of(t, t + dt.timedelta(days=7)))
    ffold, fmissing = fetch_funding(raw, fneeds, listing)
    upos = {s: j for j, s in enumerate(used)}
    cu = close[:, [spos[s] for s in used]]
    F = load_funding(ffold, used, d0, n_days)
    # daily returns of the days d0 + 1 .. : row d = close(d + 1 candle) / close(d candle) - 1 on carried prices
    cf = pd.DataFrame(cu).ffill().to_numpy()
    R = np.zeros((n_days, len(used)))
    with np.errstate(divide="ignore", invalid="ignore"):
        R[1:] = np.nan_to_num(cf[1:] / cf[:-1] - 1.0, nan=0.0, posinf=0.0, neginf=0.0)
    # the simulation runs on days start .. end - 1: day index k0 (= t) earns candle k0's return (close(t + 1) /
    # close(t)), which is R[k0]; funding settled in (t, t + 1 day] is F[k0]
    sim0 = reb[0]
    nd = n_days - sim0
    Rs, Fs = R[sim0:], F[sim0:]
    n_reb = len(weeks)
    Lm, Sm, member = (np.zeros((n_reb, len(used)), bool) for _ in range(3))
    C = np.full((n_reb, len(used)), FEE + 0.0020)
    for i, p in enumerate(per):
        for r in p["members"]:
            member[i, upos[r[0]]] = True
        Lm[i, [upos[s] for s in p["long"]]] = True
        Sm[i, [upos[s] for s in p["short"]]] = True
        av = np.nan_to_num(qv[reb[i] - 30:reb[i], [spos[s] for s in used]], nan=0.0).mean(0)
        C[i] = FEE + slippage(av)
    tb = tbill_daily(raw, start, nd)
    return {"weeks": weeks, "end": end, "per": per, "used": used, "Lm": Lm, "Sm": Sm, "member": member, "R": Rs,
            "F": Fs, "C": C, "rebal_days": [k - sim0 for k in reb], "n_days": nd, "tbill": tb,
            "funding_missing": fmissing, "excluded_by_name": {k: len(v) for k, v in excluded.items()},
            "prefilter": pre}


def weekly_log(v):
    """Weekly net log returns from account values at the rebalances and the end, (P, n_reb + 1)."""
    with np.errstate(divide="ignore", invalid="ignore"):
        return np.log(np.maximum(v[:, 1:], 0.0)) - np.log(np.maximum(v[:, :-1], 1e-300))


def evaluate(b, early=False, interim=False, n_rand=B_RAND, seed=SEED, keep_paths=False):
    """The bar on built data b (see build)."""
    nd, rd = b["n_days"], b["rebal_days"]
    out = {}
    for name, mult in (("normal", 1.0), ("gross", 0.0), ("double", 2.0)):
        vals, turn, cost, fund = simulate(rule_weights(b["Lm"], b["Sm"]), b["R"], b["F"], b["C"] * mult, rd, nd)
        out[name] = (vals[0], turn[:, 0], cost[:, 0], fund[:, 0])
    vals, turn, cost, fund = out["normal"]
    g = weekly_log(vals[None, list(rd) + [nd]])[0]
    tbw = np.array([np.log1p(b["tbill"][a:e].sum()) for a, e in zip(rd, list(rd[1:]) + [nd])])
    m, p_boot, unc = block_boot(g - tbw)
    rng = np.random.default_rng(seed)
    gen = random_weights(b["Lm"], b["Sm"], b["member"], n_rand, rng)
    rv, rturn, _, _ = simulate(gen, b["R"], b["F"], b["C"], rd, nd, P=n_rand, record_all=False)
    final_r = rv[:, -1]
    n_ge = int(np.sum(final_r >= vals[-1]))
    p_rand = (1 + n_ge) / (n_rand + 1)
    a = ALPHA_EARLY if early else ALPHA
    cum, cum_tb = float(vals[-1] - 1), float(np.exp(tbw.sum()) - 1)
    passes = bool(m > 0 and p_boot < a and vals[-1] > np.median(final_r) and p_rand < a and vals[-1] > 0)
    futility = bool(interim and cum <= cum_tb)
    res = {
        "weeks": len(rd), "window": [str(b["weeks"][0]), str(b["end"])],
        "rule_normal_costs": summary(vals, turn, cost, fund, nd),
        "rule_gross": summary(*out["gross"], nd), "rule_double_costs": summary(*out["double"], nd),
        "tbills": {"total": cum_tb, "usd_2000": 2000 * (1 + cum_tb)},
        "mean_weekly_log": float(g.mean()), "sd_weekly_log": float(g.std(ddof=1)),
        "mean_weekly_minus_tbill": m, "P_vs_tbill": p_boot, "uncentred_vs_tbill": unc,
        "random_paths": n_rand, "random_median_usd_2000": float(2000 * np.median(final_r)),
        "random_share_at_least_as_good": n_ge / n_rand, "P_vs_random": p_rand,
        "random_turnover_per_year_median": float(np.median(rturn.sum(0)) / (nd / 365)),
        "alpha_used": a, "passes": passes, "futility_stop": futility,
        "_weekly": {"rule": g.tolist(), "tbill": tbw.tolist()}}
    if keep_paths:
        res["_random_weekly"] = weekly_log(rv)
    return res


def verdict(res, mode):
    if res["rule_normal_costs"]["wiped_out"]:
        return "STOP: the account was wiped out (a fail)"
    if mode == "final" or mode == "historical":
        return "PASS" if res["passes"] else "FAIL"
    if res["passes"]:
        return "EARLY PASS (every part at P < 0.001)"
    if res["futility_stop"]:
        return "STOP (futility: no better than T-bills so far): the test ends as a fail"
    return "no early claim: the test goes on"


def main():
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--read", choices=list(READS))
    g.add_argument("--historical", nargs=2, metavar=("START", "END"))
    ap.add_argument("--raw")
    ap.add_argument("--out")
    ap.add_argument("--random-paths", type=int, default=B_RAND, help="historical runs only")
    a = ap.parse_args()
    if a.read:
        start, n_weeks = START, READS[a.read]["weeks"]
        end = start + dt.timedelta(days=7 * n_weeks)
        fw.guard("forward", end, READS[a.read]["not_before"])
        mode, n_rand = ("final" if a.read == "final" else "interim"), B_RAND
    else:
        start, end = (dt.date.fromisoformat(x) for x in a.historical)
        fw.guard("historical", end)
        if end > HIST_END_MAX:
            sys.exit(f"refused: a historical run must end by {HIST_END_MAX} (the lead's scored months stay unread)")
        if start.weekday() != 0 or (end - start).days % 7 or end <= start:
            sys.exit("START must be a Monday and END a whole number of weeks later")
        n_weeks, mode, n_rand = (end - start).days // 7, "historical", a.random_paths
    raw = Path(a.raw) if a.raw else fw.newdir(fw.SCRATCH, f"momls_{a.read or 'historical'}")
    b = build(raw, start, n_weeks)
    last = f"{end - DAY:%Y-%m}"
    if mode != "historical" and any(x.endswith(last) for x in b["funding_missing"]):
        sys.exit(f"funding files for {last} are not all published yet: run later")
    res = evaluate(b, early=mode == "interim", interim=mode == "interim", n_rand=n_rand)
    res["mode"], res["verdict"] = mode, verdict(res, mode)
    res["data"] = {"perps_ever_in_top20": len(b["used"]), "funding_files_missing": b["funding_missing"],
                   "excluded_by_name": b["excluded_by_name"],
                   "top20_size_min": int(min(len(p["members"]) for p in b["per"])),
                   "weeks_with_fewer_than_10_names": int(sum(len(p["members"]) < 10 for p in b["per"]))}
    res["picks"] = [{"t": p["t"], "long": [fw.safe(s) for s in p["long"]], "short": [fw.safe(s) for s in p["short"]],
                     "top20": [fw.safe(r[0]) for r in p["members"]]} for p in b["per"]]
    out = Path(a.out) if a.out else raw / "result.json"
    out.write_text(json.dumps(res, indent=1, default=float))
    show = {k: v for k, v in res.items() if not k.startswith("_") and k != "picks"}
    print(json.dumps(show, indent=1, default=float))
    r = res["rule_normal_costs"]
    print(f"\nMOMLS {mode} read, {res['window'][0]} to {res['window'][1]} ({res['weeks']} weeks): $2,000 became "
          f"${r['usd_2000']:,.0f} (T-bills ${res['tbills']['usd_2000']:,.0f}; random picks, median "
          f"${res['random_median_usd_2000']:,.0f}). P vs T-bills {res['P_vs_tbill']:.4f} (uncentred "
          f"{res['uncentred_vs_tbill']:.3f}); P vs random {res['P_vs_random']:.4f}. Verdict: {res['verdict']}")


if __name__ == "__main__":
    main()
