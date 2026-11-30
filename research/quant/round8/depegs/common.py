"""Shared loaders and the rule's simulation for the stablecoin-depeg study (PLAN.md; its Amendments win).

Raw downloads live outside the repo, in the scratch folder given by DEPEG_RAW (default below); see fetch.py.
Days are UTC calendar days; "the price of day d" is the price at 00:00 UTC of d.
"""
import glob
import io
import json
import os
import re
import zipfile

import numpy as np
import pandas as pd

ROOT = os.environ.get("DEPEG_RAW", "/tmp/claude-0/-home-user-ClaudeBot/f62d2d9a-0cec-5214-adbc-86d9abf319f5/"
                                   "scratchpad/r8depegs")
HERE = os.path.dirname(os.path.abspath(__file__))

START = pd.Timestamp("2018-01-01")
LLAMA_FROM = pd.Timestamp("2020-12-30")
SCORED_FROM = pd.Timestamp("2022-01-01")
END = pd.Timestamp("2026-11-30")
DAYS = pd.date_range(START, END, freq="D")

FEE = 0.001                 # a side
ENTRY, ENTRY_DEEP, EXIT = 0.98, 0.95, 0.995
LIMIT, HOLD5 = 90, 30       # days
NOTABLE = 1e8               # tokens in circulation on the day before
STAKE = 2000.0
SEED = 20261130
GLITCH = 0.99               # a second source at or above this says the trigger was a bad print
EPISODE_GAP = 7             # days

# Second sources and the pre-2021 price: Binance pairs against USDT, by DefiLlama id. FRAXUSDT is checked in
# checks.py before use (FXS was renamed FRAX in 2025, so that pair may be the governance token, not the stablecoin).
BINANCE_MAP = {"2": ["USDCUSDT"], "11": ["PAXUSDT", "USDPUSDT"], "7": ["TUSDUSDT"], "4": ["BUSDUSDT"],
               "5": ["DAIUSDT"], "22": ["SUSDUSDT"], "119": ["FDUSDUSDT"], "3": ["USTUSDT", "USTCUSDT"],
               "146": ["USDEUSDT"], "262": ["USD1USDT"], "250": ["RLUSDUSDT"], "290": ["XUSDUSDT"]}
BINANCE_EXTRA = {"3": ["USTBUSD", "USTCBUSD"]}      # more volume for the depth figures
COINBASE_MAP = {"3": "UST-USD", "1": "USDT-USD", "5": "DAI-USD", "4": "BUSD-USD", "11": "PAX-USD", "19": "GUSD-USD",
                "120": "PYUSD-USD", "209": "USDS-USD", "262": "USD1-USD"}
BITSTAMP_MAP = {"1": "usdtusd", "2": "usdcusd", "120": "pyusdusd"}


def slip(p, mult=1.0):
    """Slippage a side, as a fraction of the price: 0.05% plus 10% of the discount below $1 (widens in a panic)."""
    return mult * (0.0005 + 0.10 * np.maximum(0.0, 1.0 - np.asarray(p, dtype=float)))


def buy_cost(p, mult=1.0):
    return np.asarray(p, dtype=float) * (1 + mult * FEE + slip(p, mult))


def sell_net(p, mult=1.0):
    return np.asarray(p, dtype=float) * (1 - mult * FEE - slip(p, mult))


# ---------------------------------------------------------------- loaders

def coin_list():
    """Candidates (PLAN section 1): USD-pegged, minus bridged copies. Columns id, symbol, name, mech, gecko."""
    lst = json.load(open(os.path.join(ROOT, "llama", "stablecoins.json")))["peggedAssets"]
    rows = [(str(x["id"]), x["symbol"], x["name"], x["pegMechanism"].replace("crytpo", "crypto"), x["gecko_id"])
            for x in lst if x["pegType"] == "peggedUSD" and not re.search(r"Peg|Bridged|Wrapped", x["name"])]
    return pd.DataFrame(rows, columns=["id", "symbol", "name", "mech", "gecko"]).set_index("id")


def llama_prices():
    """DefiLlama daily prices (00:00 UTC) as a day x gecko-id frame; bad prints (<= 0 or > 1.5) are missing."""
    raw = json.load(open(os.path.join(ROOT, "llama", "stablecoinprices.json")))
    rec = {}
    for x in raw:
        d = pd.Timestamp(x["date"], unit="s")
        if d < LLAMA_FROM:
            continue
        rec[d.normalize()] = {k: v for k, v in x["prices"].items() if isinstance(v, (int, float))}
    df = pd.DataFrame.from_dict(rec, orient="index").sort_index().astype(float)
    return df.where((df > 0) & (df <= 1.5))


def supply(cid):
    """Circulating tokens (not valued at price) by day, from DefiLlama; empty if none."""
    p = os.path.join(ROOT, "supply", f"{cid}.json")
    if not os.path.exists(p):
        return pd.Series(dtype=float)
    raw = json.load(open(p))
    s = {pd.Timestamp(int(x["date"]), unit="s").normalize(): (x.get("totalCirculating") or {}).get("peggedUSD")
         for x in raw}
    s = pd.Series(s, dtype=float).dropna().sort_index()
    return s[~s.index.duplicated(keep="last")]


def binance_hourly(sym):
    """Binance 1h klines: index = open time (UTC), columns open high low close qvol (quote volume)."""
    frames = []
    for f in sorted(glob.glob(os.path.join(ROOT, "binance", f"{sym}-1h-*.zip"))):
        with zipfile.ZipFile(f) as z:
            txt = z.read(z.namelist()[0]).decode()
        df = pd.read_csv(io.StringIO(txt), header=None)
        if not str(df.iloc[0, 0]).isdigit():
            df = df.iloc[1:].astype(float)
        frames.append(df)
    if not frames:
        return pd.DataFrame(columns=["open", "high", "low", "close", "qvol"], dtype=float)
    df = pd.concat(frames)
    t = df[0].astype("int64")
    t = np.where(t > 10 ** 14, t // 1000, t)        # 2025 on: microseconds
    out = pd.DataFrame({"open": df[1].values, "high": df[2].values, "low": df[3].values, "close": df[4].values,
                        "qvol": df[7].values}, index=pd.to_datetime(t, unit="ms")).astype(float)
    out = out[~out.index.duplicated(keep="last")].sort_index()
    return out[out.qvol > 0]                        # a candle with no volume carries no price (Amendment, 21:00)


def kraken_usdt_midnight():
    """USDT/USD at 00:00 UTC, 2018-2020: Kraken's last USDT/USD trade before 00:00 (within 24 hours)."""
    out = {}
    for f in sorted(glob.glob(os.path.join(ROOT, "kraken", "USDTUSD-*.json"))):
        day = pd.Timestamp(os.path.basename(f)[8:18])
        t0 = day.timestamp()
        tr = [(float(x[2]), float(x[0])) for x in json.load(open(f)) if t0 - 86400 <= float(x[2]) < t0]
        if tr:
            out[day] = max(tr)[1]
    return pd.Series(out, dtype=float).sort_index()


def coinbase_daily(prod):
    """Coinbase daily candles: index = day, columns low high open close volume (open = the price just after 00:00)."""
    p = os.path.join(ROOT, "coinbase", f"{prod}-1d.json")
    rows = json.load(open(p)) if os.path.exists(p) else []
    if not rows:
        return pd.DataFrame(columns=["low", "high", "open", "close", "volume"], dtype=float)
    df = pd.DataFrame(rows, columns=["t", "low", "high", "open", "close", "volume"])
    df.index = pd.to_datetime(df.pop("t"), unit="s")
    df = df.astype(float).sort_index()
    return df[df.volume > 0]


def bitstamp(pair, tag):
    p = os.path.join(ROOT, "bitstamp", f"{pair}-{tag}.json")
    rows = json.load(open(p)) if os.path.exists(p) else []
    if not rows:
        return pd.DataFrame(columns=["open", "high", "low", "close", "volume"], dtype=float)
    df = pd.DataFrame(rows)
    df.index = pd.to_datetime(df.pop("timestamp").astype("int64"), unit="s")
    df = df[["open", "high", "low", "close", "volume"]].astype(float).sort_index()
    return df[df.volume > 0]


def irx_daily_rate():
    """T-bill accrual for each calendar day d: the previous trading day's 13-week yield (^IRX) / 100 / 365."""
    j = json.load(open(os.path.join(ROOT, "yahoo", "IRX.json")))["chart"]["result"][0]
    s = pd.Series(j["indicators"]["quote"][0]["close"], index=pd.to_datetime(j["timestamp"], unit="s").normalize(),
                  dtype=float).dropna()
    s = s[~s.index.duplicated(keep="last")]
    cal = pd.date_range(START - pd.Timedelta(days=10), END + pd.Timedelta(days=400), freq="D")
    prev = s.reindex(cal).ffill().shift(1)              # known by the start of day d: the close before d
    return (prev / 100 / 365).reindex(cal).ffill()


# ---------------------------------------------------------------- the price panel

def usdt_usd_hourly():
    """USDT's dollar price by hour (the open of each hour): Bitstamp USDT/USD, else Binance USDT/USD; NaN if neither."""
    b = bitstamp("usdtusd", "1h")["open"]
    n = binance_hourly("USDTUSD")["open"]
    s = pd.concat([b, n], axis=1).bfill(axis=1).iloc[:, 0] if len(n) else b
    return s.sort_index()


def binance_usd_open(syms, usdt_mid):
    """A coin's dollar price at 00:00 UTC from Binance: the 00:00 1h open against USDT times USDT's dollar price."""
    parts = [binance_hourly(s)["open"] for s in syms]
    parts = [p for p in parts if len(p)]
    if not parts:
        return pd.Series(dtype=float)
    o = pd.concat(parts).sort_index()
    o = o[~o.index.duplicated(keep="first")]
    o = o[o.index.hour == 0]
    o.index = o.index.normalize()
    return (o * usdt_mid.reindex(o.index)).dropna()


def usdt_midnight():
    """USDT/USD at 00:00 UTC: Kraken (2018-2020) else Bitstamp's 00:00 open else Binance USDT/USD else Coinbase's."""
    k = kraken_usdt_midnight()
    h = usdt_usd_hourly()
    h = h[h.index.hour == 0]
    h.index = h.index.normalize()
    c = coinbase_daily("USDT-USD")["open"]
    s = pd.concat([k, h, c], axis=1).reindex(DAYS)
    return s.bfill(axis=1).iloc[:, 0]


def build_panel():
    """Daily price at 00:00 UTC (day x coin id), its source, and the second-source median (for the glitch rules)."""
    coins = coin_list()
    lp = llama_prices()
    umid = usdt_midnight()
    prim = pd.DataFrame(index=DAYS, columns=coins.index, dtype=float)
    src = pd.DataFrame("", index=DAYS, columns=coins.index)
    second = {}
    for cid, row in coins.iterrows():
        ll = lp[row.gecko].reindex(DAYS) if row.gecko in lp.columns else pd.Series(np.nan, index=DAYS)
        bn = binance_usd_open(BINANCE_MAP.get(cid, []), umid).reindex(DAYS)
        if cid == "1":
            bn = kraken_usdt_midnight().reindex(DAYS)
        p = ll.copy()
        use_b = p.isna() & bn.notna()
        p[use_b] = bn[use_b]
        bad = (p <= 0) | (p > 1.5)
        p[bad] = np.nan
        prim[cid] = p
        src.loc[ll.notna() & ~bad, cid] = "llama"
        src.loc[use_b & ~bad, cid] = "binance" if cid != "1" else "kraken"
        # second sources at 00:00: everything except the one used as primary that day
        others = []
        if cid in COINBASE_MAP:
            others.append(coinbase_daily(COINBASE_MAP[cid])["open"].reindex(DAYS))
        if cid in BITSTAMP_MAP:
            others.append(bitstamp(BITSTAMP_MAP[cid], "1d")["open"].reindex(DAYS))
        o = pd.concat(others, axis=1) if others else pd.DataFrame(index=DAYS)
        o["bn"] = bn.where(~use_b)                       # Binance counts as second only when it isn't primary
        o = o.where((o > 0) & (o <= 1.5))
        second[cid] = o.median(axis=1)
    sec = pd.DataFrame(second).reindex(columns=coins.index)
    return coins, prim, src, sec


def supply_panel(coins):
    """Tokens in circulation known on day d = DefiLlama's value of d-1, carried forward at most 7 days."""
    cols = {}
    for cid in coins.index:
        s = supply(cid)
        if len(s):
            cols[cid] = s.reindex(pd.date_range(min(s.index.min(), DAYS[0]), DAYS[-1])).ffill(limit=7)
    sp = pd.DataFrame(cols).reindex(DAYS - pd.Timedelta(days=1))
    sp.index = DAYS
    # DefiLlama's USDT count before Apr 2019 misses the Omni tokens (nearly all of USDT then): USDT counts as
    # notable until its count first reaches 100 million (Amendment, 21:00). 1e9 is a placeholder, not a measurement.
    if "1" in sp.columns:
        first = sp.index[sp["1"] >= NOTABLE].min()
        sp.loc[sp.index < first, "1"] = 1e9
    return sp.reindex(columns=coins.index)


def masks(coins, prim, sec, sp):
    """Entry-eligibility pieces: notable (>= 100M tokens), top-3 by supply, fiat label, entry glitch, exit check."""
    notable = sp >= NOTABLE
    rank = sp.rank(axis=1, ascending=False, method="first")
    top3 = rank <= 3
    fiat = pd.Series(coins.mech == "fiat-backed", index=coins.index)
    glitch = sec >= GLITCH
    prev = prim.ffill(limit=7).shift(1)
    nxt = prim.shift(-1)
    jump = (prim >= EXIT) & (prev < 0.90)
    exit_ok = ~jump | (sec >= GLITCH) | (nxt >= ENTRY)
    return notable, top3, fiat, glitch, exit_ok


# ---------------------------------------------------------------- the rule

def simulate(prim, eligible, glitch, exit_ok, entry=ENTRY, limit=LIMIT, hold=None, cost=1.0, stop_zero=False,
             first=START, last=END):
    """Run the rule coin by coin over days (PLAN sections 3-4). Returns one row per trade."""
    trades = []
    days = prim.index
    n = len(days)
    for cid in prim.columns:
        p = prim[cid].to_numpy()
        if np.all(np.isnan(p)):
            continue
        el = eligible[cid].to_numpy(dtype=bool)
        gl = glitch[cid].to_numpy(dtype=bool)
        ok = exit_ok[cid].to_numpy(dtype=bool)
        valid = np.where(~np.isnan(p))[0]
        last_price_ix = valid[-1]
        armed, i = False, 0
        while i < n:
            pi = p[i]
            if np.isnan(pi):
                i += 1
                continue
            if not armed:
                armed = pi >= EXIT
                i += 1
                continue
            if not (pi < entry and el[i] and not gl[i] and first <= days[i] <= last):
                i += 1
                continue
            # entry on day i
            j, reason = None, None
            horizon = hold if hold is not None else limit
            if hold is None:
                for k in range(i + 1, min(i + limit, n - 1) + 1):
                    if not np.isnan(p[k]) and p[k] >= EXIT and ok[k]:
                        j, reason = k, "back at $0.995"
                        break
            if j is None:
                j = i + horizon
                reason = "time limit" if hold is None else "fixed hold"
                if j > n - 1:
                    j, reason = n - 1, "open"
            # the price on the exit day, or the last one before it
            k = j
            while k > i and np.isnan(p[k]):
                k -= 1
            stopped = k < j and last_price_ix < j
            px = p[k] if k > i else pi
            if stopped:
                reason = "stopped trading"
            gross = buy_cost(pi, cost)
            net = 0.0 if (stopped and stop_zero) else float(sell_net(px, cost))
            trades.append({"coin": cid, "entry": days[i], "exit": days[j], "p_in": pi, "p_out": px,
                           "reason": reason, "days": max(1, j - i), "ret": net / float(gross) - 1})
            armed = False
            i = j + 1
    return pd.DataFrame(trades, columns=["coin", "entry", "exit", "p_in", "p_out", "reason", "days", "ret"])


def add_tbills(tr, rate):
    """T-bill return over each trade's held calendar days [entry, exit), and the excess return."""
    cs = rate.cumsum()
    tb = []
    for e, d in zip(tr["entry"], tr["days"]):
        a = cs.loc[e - pd.Timedelta(days=1)]
        b = cs.loc[e + pd.Timedelta(days=int(d) - 1)]
        tb.append(float(b - a))
    tr = tr.copy()
    tr["tbill"] = tb
    tr["excess"] = tr["ret"] - tr["tbill"]
    return tr


def episodes(entries):
    """Episode number for each entry date: entries within EPISODE_GAP days of the previous one (chained) share one."""
    order = np.argsort(entries.values, kind="stable")
    ep = np.zeros(len(entries), dtype=int)
    cur, prev = 0, None
    for r in order:
        d = entries.iloc[r]
        if prev is not None and (d - prev).days > EPISODE_GAP:
            cur += 1
        ep[r] = cur
        prev = d
    return ep


def boot_p(values, groups, n=100_000, seed=SEED):
    """One-sided episode bootstrap: share of resampled means (events pooled over drawn episodes) at or below 0;
    also the 2.5% and 97.5% points of the resampled mean."""
    values = np.asarray(values, dtype=float)
    g = np.asarray(groups)
    ug = np.unique(g)
    sums = np.array([values[g == u].sum() for u in ug])
    cnts = np.array([(g == u).sum() for u in ug])
    rng = np.random.default_rng(seed)
    means = np.empty(n)
    step = 10_000
    for a in range(0, n, step):
        ix = rng.integers(0, len(ug), size=(min(step, n - a), len(ug)))
        means[a:a + len(ix)] = sums[ix].sum(1) / cnts[ix].sum(1)
    return float((means <= 0).mean()), float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5))
