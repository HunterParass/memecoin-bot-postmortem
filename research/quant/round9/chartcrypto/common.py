"""Shared code for the chart-pattern study (PLAN.md): constants, the eligibility rules, ticker masking, loading the
Binance archive files, the universe, bar series per coin, trades, portfolios, the random-entry null and the bootstrap.

Raw downloads live under the folder named by the environment variable R9CC_RAW (never in the repo).
"""
import glob
import hashlib
import io
import json
import os
import zipfile

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))


def raw_dir():
    d = os.environ.get("R9CC_RAW")
    if not d:
        raise SystemExit("set R9CC_RAW to the scratch folder that holds the downloads")
    return d


FIT = ("2018-01-01", "2023-11-30")
SCORE = ("2023-12-01", "2026-10-31")       # data end: the last month with a monthly file (2026-11 was missing)
FIRST_QUARTER = "2018-01-01"
LAST_QUARTER = "2026-10-01"
TOP_N = 50
ALWAYS = ("BTC", "ETH", "SOL")
FEE = 0.0010
SLIP_TIERS = ((100e6, 0.0002), (20e6, 0.0005), (5e6, 0.0010), (0.0, 0.0025))
BORROW_YEAR = 0.10
K_TESTS = 5
ALPHA = 0.05 / K_TESTS
N_RAND = 2000
N_BOOT = 10_000
BLOCK_DAYS = 20
H_DAYS = (1, 3, 5, 10)
BREAKOUT_BARS = 10

STABLE = set("""USDC BUSD TUSD PAX USDP USDS USDSB DAI FDUSD USDE PYUSD USD1 RLUSD XUSD EURI AEUR EUR GBP AUD BRL TRY
RUB UAH NGN ZAR IDRT BIDR BVND BKRW GYEN SUSD UST USTC VAI FRAX LUSD USDD USDJ BFUSD PAXG XAUT WBTC WBETH BETH BNSOL
BTCB""".split())
PUMPFUN = set("""PNUT ACT GOAT MOODENG CHILLGUY FARTCOIN PIPPIN ZEREBRO GRIFFAIN VINE JELLYJELLY PUMP BAN SWARMS ALCH
ARC LUCE MICHI RETARDIO SIGMA FWOG""".split())
LEVER_SUFFIX = ("UP", "DOWN", "BULL", "BEAR")
# SHA-256 prefixes of words that must never appear in a saved file (names of AI models and labs)
_MASK_HASHES = {
    "053ea4804ef1bb33", "09cf980b5ff304ac", "3ea125d0bff386e6", "45d780f82c9247fc", "5a5110ebe1544b31",
    "5d72436256ada538", "60965168ce762e94", "67f2d22514622d1b", "6f7ac1823da81d2e", "6fcba5d96a4fadfd",
    "72e8088a05b38ae3", "7d3194f79e645c42", "9058f79c893a1d7e", "90642c3dd333bc0e", "920510199770f4d6",
    "add92b9cde2bdbf3", "c70eca6b0f88f44d", "c857d09db23e6822", "c9ad8f2cc1294afa", "cd3ebf2708df4d4c",
    "d931372ba7f836a0", "e12ce8285efc67c6", "e4f9c522e1c89280", "fc5a1047f5919892"}


def needs_mask(ticker):
    t = ticker.lower()
    for i in range(len(t)):
        for j in range(i + 3, min(len(t), i + 14) + 1):
            if hashlib.sha256(t[i:j].encode()).hexdigest()[:16] in _MASK_HASHES:
                return True
    return False


def tokenized_stocks(months):
    """Binance's tokenized stocks and ETFs (amendment, PLAN.md): bases ending in "B" (AAPLB, SPYB, CRCLB...) whose
    first archive month is 2025-06 or later. Needs the listing {symbol: [months]}."""
    return {s[:-4] for s, ms in months.items() if s.endswith("BUSDT") and len(s) > 6 and ms and ms[0] >= "2025-06"}


def eligible_bases(usdt_symbols):
    """Base assets (USDT pairs) that may enter the universe, by the rules of PLAN.md section 1 (and its amendments:
    tokenized stocks out when the listing with months is given)."""
    bases = {s[:-4] for s in usdt_symbols if s.endswith("USDT") and len(s) > 4}
    stocks = tokenized_stocks(usdt_symbols) if isinstance(usdt_symbols, dict) else set()
    out = set()
    for b in bases:
        if b in STABLE or b in PUMPFUN or b in stocks:
            continue
        lev = False
        for suf in LEVER_SUFFIX:
            if b.endswith(suf):
                x = b[: -len(suf)]
                if x == "" or x in bases:
                    lev = True
        if not lev:
            out.add(b)
    return out


class Masker:
    """Stable masks for tickers that contain a blocked word: MASKED1, MASKED2, ... in order of first use."""

    def __init__(self, bases):
        self.map = {b: f"MASKED{i + 1}" for i, b in enumerate(sorted(b for b in bases if needs_mask(b)))}

    def __call__(self, base):
        return self.map.get(base, base)


# ---------------------------------------------------------------- archive files

def read_kline_zip(path):
    """Binance kline zip -> DataFrame indexed by the bar's UTC open time: open, high, low, close, quote volume."""
    with zipfile.ZipFile(path) as z:
        raw = z.read(z.namelist()[0]).decode()
    df = pd.read_csv(io.StringIO(raw), header=None)
    if not str(df.iloc[0, 0]).strip().lstrip("-").isdigit():      # some files carry a header row
        df = df.iloc[1:]
    df = df.iloc[:, [0, 1, 2, 3, 4, 7]].astype(float)
    df.columns = ["t", "open", "high", "low", "close", "qvol"]
    t = df["t"].to_numpy().astype("int64")
    t = np.where(t > 10**14, t // 1000, t)        # microseconds from 2025 on, milliseconds before
    df.index = pd.to_datetime(t, unit="ms", utc=True)
    return df[["open", "high", "low", "close", "qvol"]]


def quarter_starts():
    return pd.date_range(FIRST_QUARTER, LAST_QUARTER, freq="QS", tz="UTC")


def ranking_month(q):
    """The calendar month (YYYY-MM) whose volume ranks the quarter starting at q."""
    return (q - pd.DateOffset(months=1)).strftime("%Y-%m")


def load_universe():
    with open(os.path.join(raw_dir(), "derived", "universe.json")) as f:
        return json.load(f)


def membership(universe):
    """{base: [(start, end_exclusive), ...]} of quarter memberships (UTC timestamps), merged when consecutive."""
    spans = {}
    for q, members in universe["quarters"].items():
        qs = pd.Timestamp(q, tz="UTC")
        qe = qs + pd.DateOffset(months=3)
        for b in members:
            spans.setdefault(b, []).append((qs, qe))
    out = {}
    for b, sp in spans.items():
        sp.sort()
        merged = [list(sp[0])]
        for s, e in sp[1:]:
            if s <= merged[-1][1]:
                merged[-1][1] = max(merged[-1][1], e)
            else:
                merged.append([s, e])
        out[b] = [(s, e) for s, e in merged]
    return out


def load_4h(base):
    """All downloaded 4h bars of a coin (USDT pair), de-duplicated and sorted."""
    files = sorted(glob.glob(os.path.join(raw_dir(), "binance4h", f"{base}USDT-4h-*.zip")))
    if not files:
        return None
    df = pd.concat([read_kline_zip(f) for f in files])
    return df[~df.index.duplicated(keep="last")].sort_index()


def segments(df, freq):
    """Split bars into contiguous segments (no gap longer than 7 days) and forward-fill missing bars on the regular
    grid inside each (the paper fills a missing price with the last one). Returns [(DataFrame, n_filled)]."""
    step = pd.Timedelta(freq)
    gaps = df.index.to_series().diff() > pd.Timedelta(days=7)
    seg_id = gaps.cumsum().to_numpy()
    out = []
    for g in np.unique(seg_id):
        part = df[seg_id == g]
        grid = pd.date_range(part.index[0], part.index[-1], freq=step)
        filled = part.reindex(grid)
        n_fill = int(filled["close"].isna().sum())
        filled["qvol"] = filled["qvol"].fillna(0.0)
        filled = filled.ffill()
        out.append((filled, n_fill))
    return out


def to_daily(df4):
    """UTC daily bars from 4h bars: close = the day's last 4h close; quote volume summed; bar count kept."""
    g = df4.groupby(df4.index.floor("D"))
    d = pd.DataFrame({"close": g["close"].last(), "qvol": g["qvol"].sum(), "n4h": g["close"].size()})
    return d


# ---------------------------------------------------------------- costs

def slippage(avg_daily_qvol):
    for lim, s in SLIP_TIERS:
        if avg_daily_qvol >= lim:
            return s
    return SLIP_TIERS[-1][1]


def side_cost(avg_daily_qvol):
    return FEE + slippage(avg_daily_qvol)
