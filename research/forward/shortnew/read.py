"""SHORTNEW forward read (research/forward/REGISTER.md, section SHORTNEW). Frozen on Dec 1, 2026.

The rule (round8/shortnew test 1, unchanged): for every new Binance spot listing (the coin's first Binance day D is
its USDT pair's first day; not a rename, swap, redenomination or relisting; not a stablecoin, fiat, pegged, wrapped,
staked, leveraged or tokenized-stock token; not a pump.fun token), find its USD-M perpetual (base + USDT, or with a
1000 / 1000000 / 1M / 10000 prefix). P = the first day of the perp's last run of daily candles (gaps over 7 days
split runs) that starts by D + 30. Short at the close of day E = max(D + 1, P + 1) if E <= D + 30, the perp has a
close at E and it is within 10% of the spot close x the multiplier. 1x isolated, cover at the close of E + 7 (or a
wipe-out at the intraday high reaching ~1.9x, or the last close if delisted). Fee 0.05% a side, slippage by volume,
funding at every settlement. Null: the same short on 10 random established perps a month (seeded). T-bills.

  python -I read.py --read 1|2|3|final                 the registered reads (refuse to run before their dates)
  python -I read.py --historical FROM TO [--cutoff C]  validation: listings with D in [FROM, TO], data to C
Options: --raw DIR (downloads; default <scratch>/shortnew_<mode>).

Blinding: listings are found from names only (exchangeInfo, data.binance.vision file names). Every base is checked for
pump.fun (CoinGecko's coin list: any coin with that ticker whose Solana mint ends in "pump", plus shortnew's
blinding.json) BEFORE any price of it is requested; such coins are never downloaded, as listings or as null coins.
Listings first traded from 2026-10-17 to 2026-11-30 are found (dates only) but never priced. Tickers that contain an
AI model's name are masked in all output (fwcommon.safe).

Copied byte for byte from research/quant/round8/shortnew/: common.py, engine.py, prepare.py, study.py, universe.py,
blinding.py, blinding.json, context.py (its listings.csv is read in place: some of its tickers contain words the name
filter masks). exclusions.py holds round6/altmom/universe.py's lists verbatim.
"""
import argparse
import csv
import io
import json
import math
import re
import sys
import zipfile
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
import exclusions as X  # noqa: E402
from blinding import perp_base  # noqa: E402
from context import sized  # noqa: E402
from engine import Perp, short_trade  # noqa: E402
from prepare import load_perp  # noqa: E402
from study import month_boot_p, summarize, uncentred  # noqa: E402
from universe import MULTIPLIERS, NOT_A_COIN  # noqa: E402

import fwcommon as fw  # noqa: E402

WINDOW_START = date(2026, 12, 1)
GAP_START = date(2026, 10, 17)          # listings from here to Nov 30, 2026: never priced (blind gap)
READS = {"1": (date(2027, 11, 30), date(2027, 12, 10)), "2": (date(2028, 11, 30), date(2028, 12, 10)),
         "3": (date(2029, 11, 30), date(2029, 12, 10)), "final": (date(2030, 11, 30), date(2030, 12, 10))}
HOLD = 7
RENAME_GAP = 3                          # an ended pair counts for the rename check only if it stopped 0-3 days before D
ALPHA, ALPHA_EARLY = 0.05, 0.001
SEED = 20261130
S3 = "https://s3-ap-northeast-1.amazonaws.com/data.binance.vision"
VISION = "https://data.binance.vision"
API = "https://data-api.binance.vision/api/v3"
BL = json.loads((HERE / "blinding.json").read_text())
SHORTNEW = HERE.parents[1] / "quant" / "round8" / "shortnew"     # its listings.csv is read there (not copied)
QUOTES = ["USDT", "BUSD", "USDC", "FDUSD", "TUSD", "BTC", "ETH", "BNB", "TRY", "EUR", "BRL", "AUD", "GBP", "RUB",
          "BIDR", "IDRT", "UAH", "NGN", "ZAR", "PAX", "USDS", "BKRW", "DAI", "VAI", "XRP", "TRX", "DOGE", "DOT",
          "JPY", "MXN", "ARS", "COP", "CZK", "PLN", "RON", "UST", "AEUR", "EURI", "USD1", "U", "BVND"]  # altmom


# ---------------------------------------------------------------- small helpers
def s3_list(prefix, delimiter=True, max_keys=None):
    """Keys and common prefixes under a data.binance.vision prefix (names only)."""
    keys, prefs, marker = [], [], ""
    while True:
        q = f"{S3}?prefix={prefix}" + ("&delimiter=/" if delimiter else "") + (f"&marker={marker}" if marker else "")
        if max_keys:
            q += f"&max-keys={max_keys}"
        body = fw.get(q).decode()
        k = re.findall(r"<Key>([^<]+)</Key>", body)
        p = [x for x in re.findall(r"<Prefix>([^<]+)</Prefix>", body)][1:]
        keys += k
        prefs += p
        if max_keys or "<IsTruncated>true</IsTruncated>" not in body:
            return keys, prefs
        nm = re.findall(r"<NextMarker>([^<]+)</NextMarker>", body)
        marker = nm[0] if nm else (k or p)[-1]


def cache(path: Path, fn):
    if path.exists():
        return json.loads(path.read_text())
    v = fn()
    path.write_text(json.dumps(v))
    return v


def ms(d: date) -> int:
    return int(datetime(d.year, d.month, d.day, tzinfo=timezone.utc).timestamp() * 1000)


def month_iter(a: date, b: date):
    m = date(a.year, a.month, 1)
    while m <= b:
        yield m
        m = date(m.year + m.month // 12, m.month % 12 + 1, 1)


def month_end(m: date) -> date:
    return date(m.year + m.month // 12, m.month % 12 + 1, 1) - timedelta(days=1)


def split_symbol(s):
    for q in sorted(QUOTES, key=len, reverse=True):
        if s.endswith(q) and len(s) > len(q):
            return s[: -len(q)], q
    return None, None


# ---------------------------------------------------------------- blinding (names and addresses only)
def pump_tickers(raw: Path):
    """Upper-case tickers of every CoinGecko coin with a Solana mint ending in 'pump' (pump.fun's suffix)."""
    d = fw.newdir(raw, "gecko")
    f = d / "coins_platforms.json"
    if not f.exists():
        f.write_bytes(fw.get("https://api.coingecko.com/api/v3/coins/list?include_platform=true", gap=2.0))
    out = set()
    for c in json.loads(f.read_text()):
        sol = ((c.get("platforms") or {}).get("solana") or "")
        if sol.endswith("pump"):
            out.add((c.get("symbol") or "").upper())
    return out


def is_pump(base, pumps, listing=True):
    """pump.fun (or uncertain: excluded) by name: shortnew's decisions, or any same-ticker coin with a pump mint.
    For null coins, shortnew's hand decisions stand for the bases it checked (its kept_after_check list)."""
    b = base.upper()
    if b in BL["excluded_listings"] or b in BL["excluded_null_bases"] or b == "PUMP":
        return True
    if not listing and b in BL["kept_after_check"]:
        return False
    return b in pumps


# ---------------------------------------------------------------- the listing finder
def rename_match(first_open, last_close):
    """round6/altmom's check, known at entry: the new pair's first price is the ended pair's last price times a
    power of 10 (within 5%). Returns the power, or None."""
    if not (first_open > 0 and last_close > 0):
        return None
    x = math.log10(first_open / last_close)
    return round(x) if abs(x - round(x)) < math.log10(1.05) else None


def entry_day(k, d):
    """shortnew's prepare.cmd_listings: the perp's first day P (the start of its last run of daily candles, gaps
    over 7 days splitting runs, that starts by D + 30), when it opened, and the entry day E (None if too late)."""
    days = list(k.index)
    start = days[0]
    for a, b in zip(days[:-1], days[1:]):
        if (b - a).days > 7 and b <= d + timedelta(days=30):
            start = b
    when = "before" if start < d else "same day" if start == d else (
        "within 30 days" if start <= d + timedelta(days=30) else "later")
    e = max(d + timedelta(days=1), start + timedelta(days=1))
    return start, when, (e if e <= d + timedelta(days=30) else None)


def find_listings(raw: Path, d_from: date, d_to: date, pumps):
    """New Binance spot listings with first day D in [d_from, d_to], with the reason any candidate is left out."""
    ei = cache(raw / "exchangeinfo.json", lambda: json.loads(fw.get(f"{API}/exchangeInfo")))
    ei_map = {x["symbol"]: x for x in ei["symbols"]}
    _, prefs = cache(raw / "s3_spot_daily.json", lambda: s3_list("data/spot/daily/klines/"))
    s3_syms = {p.rstrip("/").split("/")[-1] for p in prefs}
    usdt = sorted({s for s, x in ei_map.items() if x["quoteAsset"] == "USDT"} | {s for s in s3_syms
                                                                                  if s.endswith("USDT")})
    base_of = {s: (ei_map[s]["baseAsset"] if s in ei_map else s[:-4]) for s in usdt}
    bases = set(base_of.values())
    fd_path = raw / "firstdays.json"
    fdays = json.loads(fd_path.read_text()) if fd_path.exists() else {}

    def first_day(sym):
        if sym not in fdays:
            k, _ = s3_list(f"data/spot/daily/klines/{sym}/1d/", delimiter=False, max_keys=1)
            m = re.search(r"-(\d{4}-\d{2}-\d{2})\.zip$", k[0]) if k else None
            fdays[sym] = m.group(1) if m else None
            if len(fdays) % 50 == 0:
                fd_path.write_text(json.dumps(fdays))
        return fdays[sym]

    out = []
    for s in usdt:
        b = base_of[s]
        fd = first_day(s)
        if fd is None or not (d_from.isoformat() <= fd <= d_to.isoformat()):
            continue
        rec = {"symbol": s, "base": b, "day": fd, "reason": ""}
        if is_pump(b, pumps):
            rec["reason"] = "pump.fun (or uncertain) by name: never priced"
        elif b in X.NOTHING_ABOUT or b in X.STABLE_FIAT_PEGGED or b in X.WRAPPED or b in X.TOKENIZED \
                or X.is_leveraged(b, bases):
            rec["reason"] = "not a coin (stable, wrapped, leveraged or tokenized stock)"
        out.append(rec)
    # the coin's first Binance pair: no other pair of the same base traded earlier (names and dates only)
    for rec in out:
        if rec["reason"]:
            continue
        others = [s for s, x in ei_map.items() if x["baseAsset"] == rec["base"] and s != rec["symbol"]]
        others += [s for s in s3_syms if s not in ei_map and s != rec["symbol"] and split_symbol(s)[0] == rec["base"]]
        earlier = [(first_day(s), s) for s in sorted(set(others))]
        earlier = [x for x in earlier if x[0] and x[0] < rec["day"]]
        if earlier:
            rec["reason"] = f"not the coin's first Binance pair ({min(earlier)[1]} from {min(earlier)[0]})"
    fd_path.write_text(json.dumps(fdays))
    # renames and swaps: a USDT pair that ended 0-3 days before D whose last close matches the new first open x 10^k
    todo = [r for r in out if not r["reason"] and r["day"] >= WINDOW_START.isoformat() or
            (not r["reason"] and r["day"] < GAP_START.isoformat())]
    if todo:
        ended = [s for s in usdt if s in ei_map and ei_map[s]["status"] != "TRADING"
                 and not is_pump(base_of[s], pumps)]
        lc_path = raw / "lastcandles.json"
        last = json.loads(lc_path.read_text()) if lc_path.exists() else {}
        for s in ended:
            if s not in last:
                k = json.loads(fw.get(f"{API}/klines?symbol={s}&interval=1d&limit=1", ok404=True) or b"[]")
                last[s] = [datetime.fromtimestamp(k[0][0] / 1000, timezone.utc).date().isoformat(),
                           float(k[0][4])] if k else None
        lc_path.write_text(json.dumps(last))
        for rec in todo:
            d = date.fromisoformat(rec["day"])
            near = [(s, v) for s, v in last.items() if v and s != rec["symbol"]
                    and 0 <= (d - date.fromisoformat(v[0])).days <= RENAME_GAP]
            if not near:
                continue
            k = json.loads(fw.get(f"{API}/klines?symbol={rec['symbol']}&interval=1d&startTime={ms(d)}&limit=1"))
            fo = float(k[0][1]) if k else float("nan")
            for s, (ld, lcl) in near:
                x = rename_match(fo, lcl)
                if x is not None:
                    rec["reason"] = f"rename or swap: {s} ended {ld}, first price matches x10^{x}"
                    break
    for rec in out:
        if not rec["reason"] and GAP_START.isoformat() <= rec["day"] < WINDOW_START.isoformat():
            rec["reason"] = "first traded Oct 17 - Nov 30, 2026 (blind gap): never priced"
    return out, base_of


# ---------------------------------------------------------------- downloads
def perp_symbols(raw: Path):
    _, a = cache(raw / "s3_um_monthly.json", lambda: s3_list("data/futures/um/monthly/klines/"))
    _, b = cache(raw / "s3_um_daily.json", lambda: s3_list("data/futures/um/daily/klines/"))
    return {p.rstrip("/").split("/")[-1] for p in a + b}


def funding_months(raw: Path):
    keys, _ = cache(raw / "s3_funding_keys.json", lambda: s3_list("data/futures/um/monthly/fundingRate/",
                                                                  delimiter=False))
    pat = re.compile(r"fundingRate/([^/]+)/\1-fundingRate-(\d{4}-\d{2})\.zip$")
    out = {}
    for k in keys:
        m = pat.search(k)
        if m:
            out.setdefault(m.group(1), set()).add(m.group(2))
    return {s: sorted(v) for s, v in out.items()}


def fetch_perp(folder: Path, sym: str, a: date, b: date, cutoff: date):
    """1d klines (monthly zips for whole months up to the cutoff, else daily zips) and monthly funding zips."""
    for m in month_iter(a, min(b, cutoff)):
        me = month_end(m)
        f = folder / f"{sym}-1d-{m:%Y-%m}.zip"
        if me <= cutoff and not f.exists() and not (folder / (f.name + ".404")).exists():
            body = fw.get(f"{VISION}/data/futures/um/monthly/klines/{sym}/1d/{f.name}", ok404=True)
            if body is not None:
                f.write_bytes(body)
            else:
                (folder / (f.name + ".404")).write_text("")
        if me > cutoff:                # a month not yet complete at the data end: its daily files
            d = m
            while d <= min(me, cutoff, b):
                g = folder / f"{sym}-1d-{d}.zip"
                if not g.exists() and not (folder / (g.name + ".404")).exists():
                    body = fw.get(f"{VISION}/data/futures/um/daily/klines/{sym}/1d/{g.name}", ok404=True)
                    (g if body is not None else folder / (g.name + ".404")).write_bytes(body or b"")
                d += timedelta(days=1)
        fz = folder / f"{sym}-fundingRate-{m:%Y-%m}.zip"
        if me <= cutoff and m >= date(a.year, a.month, 1) and not fz.exists() \
                and not (folder / (fz.name + ".404")).exists():
            body = fw.get(f"{VISION}/data/futures/um/monthly/fundingRate/{sym}/{fz.name}", ok404=True)
            (fz if body is not None else folder / (fz.name + ".404")).write_bytes(body or b"")


def spot_close(sym: str, d: date):
    k = json.loads(fw.get(f"{API}/klines?symbol={sym}&interval=1d&startTime={ms(d)}&limit=1", ok404=True) or b"[]")
    return float(k[0][4]) if k and k[0][0] == ms(d) else None


def tbill_daily(raw: Path, a: date, b: date):
    """study.tbill_daily (13-week coupon equivalent, last published value, known the day before), on any span."""
    d = fw.fetch_treasury(raw, range(a.year - 1, b.year + 1))
    vals = {}
    for f in sorted(d.glob("bills-*.csv")):
        if f.stat().st_size == 0:
            continue
        df = pd.read_csv(f)
        col = [c for c in df.columns if "13" in c and "COUPON" in c.upper()][0]
        for x, v in zip(pd.to_datetime(df["Date"]).dt.date, pd.to_numeric(df[col], errors="coerce")):
            if v == v:
                vals[x] = v
    s = pd.Series(vals).sort_index()
    idx = [a - timedelta(days=400) + timedelta(days=i) for i in range((b - a).days + 800)]
    s = s.reindex(s.index.union(idx)).ffill().shift(1)
    return s.reindex(idx)


def tbill_return(tb, a: date, b: date):
    if b <= a:
        return 0.0
    days = [a + timedelta(days=i) for i in range(1, (b - a).days + 1)]
    return float(np.nansum(tb.reindex(days).to_numpy()) / 100 / 365)


# ---------------------------------------------------------------- the trades
def entries(raw: Path, listings, cutoff: date, perps):
    """Perp, first day P, entry E and the 10% price check for each kept listing (prepare.cmd_listings's logic)."""
    folder = fw.newdir(raw, "um_listing")
    out = []
    for r in listings:
        if r["reason"]:
            continue
        d = date.fromisoformat(r["day"])
        rec = dict(r, perp="", mult="", perp_first_day="", when="", entry_day="", status="")
        for pre, m in MULTIPLIERS:
            if f"{pre}{r['base']}USDT" in perps:
                rec["perp"], rec["mult"] = f"{pre}{r['base']}USDT", m
                break
        if not rec["perp"]:
            rec["status"] = "no perp"
            out.append(rec)
            continue
        fetch_perp(folder, rec["perp"], d - timedelta(days=31), d + timedelta(days=62), cutoff)
        k, fu = load_perp(folder, rec["perp"])
        k = None if k is None else k[k.index <= cutoff]
        if k is None or k.empty:
            rec["status"] = "no perp within 30 days"
            out.append(rec)
            continue
        start, rec["when"], e = entry_day(k, d)
        rec["perp_first_day"] = start.isoformat()
        if e is None:
            rec["status"] = "no perp within 30 days"
            out.append(rec)
            continue
        rec["entry_day"] = e.isoformat()
        if e not in k.index:
            rec["status"] = "no perp close at entry"
        else:
            sc = spot_close(r["symbol"], e)
            if sc is None:
                rec["status"] = "ok (no spot close at entry to check)"
            else:
                ratio = k.loc[e, "close"] / (sc * float(rec["mult"]))
                rec["status"] = "ok" if abs(ratio - 1) <= 0.10 else f"price check failed ({ratio:.3f})"
        if rec["status"].startswith("ok"):
            rec["_P"] = Perp(k[k.index >= start], fu, start)
        out.append(rec)
    return out


def null_draws(raw: Path, months, fm, listing_day, pumps, cutoff: date):
    """shortnew's prepare.cmd_nullplan: 10 established perps per entry month (seeded); then their downloads."""
    excluded = set(BL["not_coins_null"]) | NOT_A_COIN
    folder = fw.newdir(raw, "um_null")
    draws, objs = {}, {}
    for m in months:
        y, mo = int(m[:4]), int(m[5:])
        mi = y * 12 + mo
        first_ok = f"{(mi - 12 - 1) // 12:04d}-{(mi - 12 - 1) % 12 + 1:02d}"
        first_ok = max(first_ok, "2020-01")
        mstart = date(y, mo, 1)
        pool = []
        for s, mm in sorted(fm.items()):
            b = perp_base(s)
            if not s.endswith("USDT") or b in excluded or s in excluded:
                continue
            if not mm or mm[0] > first_ok or m not in mm:
                continue
            # shortnew's decisions stand for every perp base it checked (all with funding files by Oct 2026);
            # a newer base is out if any same-ticker coin has a pump.fun mint (decided by name, before any price)
            if b.upper() in BL["excluded_null_bases"] or (mm[0] >= "2026-11" and is_pump(b, pumps, listing=False)):
                continue
            ld = listing_day.get(s)
            if ld and (mstart - ld).days < 365:
                continue
            pool.append(s)
        rng = np.random.default_rng(SEED + mi)
        pick = sorted(rng.choice(pool, size=min(10, len(pool)), replace=False).tolist())
        draws[m] = {"pool_size": len(pool), "coins": pick}
        for s in pick:
            fetch_perp(folder, s, mstart, mstart + timedelta(days=27 + 40), cutoff)
    for s in sorted({c for v in draws.values() for c in v["coins"]}):
        k, fu = load_perp(folder, s)
        if k is not None:
            objs[s] = Perp(k[k.index <= cutoff], fu)
    return draws, objs


def run(raw: Path, d_from: date, d_to: date, cutoff: date, early=False):
    pumps = pump_tickers(raw)
    disc_from = min(d_from, GAP_START) if d_from >= GAP_START else d_from
    listings, base_of = find_listings(raw, disc_from, d_to, pumps)
    scope = [r for r in listings if d_from.isoformat() <= r["day"] <= d_to.isoformat()]
    perps = perp_symbols(raw)
    ent = entries(raw, scope, cutoff, perps)
    fm = funding_months(raw)
    listing_day = {}
    for r in csv.DictReader(open(SHORTNEW / "listings.csv", encoding="utf-8")):
        if r["perp"]:
            listing_day[r["perp"]] = date.fromisoformat(r["day"])
    for r in listings:          # newer listings (any reason except "not a coin"), by every perp name they could have
        if r["day"] >= GAP_START.isoformat():
            for pre, _ in MULTIPLIERS:
                listing_day.setdefault(f"{pre}{r['base']}USDT", date.fromisoformat(r["day"]))
    ok = [e for e in ent if e["status"].startswith("ok")
          and date.fromisoformat(e["entry_day"]) + timedelta(days=HOLD) <= cutoff]
    months = sorted({e["entry_day"][:7] for e in ok})
    draws, nobj = null_draws(raw, months, fm, listing_day, pumps, cutoff)
    tb = tbill_daily(raw, d_from - timedelta(days=10), cutoff)
    recs, nulls = [], []
    for e in ok:
        ed = date.fromisoformat(e["entry_day"])
        t = short_trade(e["_P"], ed, HOLD)
        if t is None:
            continue
        t.update({"symbol": e["symbol"], "base": e["base"], "day": e["day"], "entry_day": e["entry_day"],
                  "when": e["when"], "month": e["day"][:7], "tbill": tbill_return(tb, ed, t["exit_day"])})
        recs.append(t)
        row = []
        for c in draws.get(e["entry_day"][:7], {}).get("coins", [])[:10]:
            p = nobj.get(c)
            nt = short_trade(p, ed, HOLD, aged=True) if p else None
            row.append(np.nan if nt is None else nt["ret"])
        nulls.append(row + [np.nan] * (10 - len(row)))
    nulls = np.array(nulls, float).reshape(len(recs), 10)
    n_months = (d_to.year - d_from.year) * 12 + d_to.month - d_from.month + 1
    s = summarize(recs, nulls, n_months, k_tests=1) if recs else {"trades": 0, "passes": False}
    if recs and early:
        s["passes"] = bool(s["mean_minus_tbill"] > 0 and s["P_net_vs_tbill"] < ALPHA_EARLY
                           and s["mean_minus_null"] is not None and s["mean_minus_null"] > 0
                           and s["P_vs_null"] < ALPHA_EARLY
                           and s["uncentred_share_null_paths_at_least_as_good"] < ALPHA_EARLY and s["trades"] >= 30)
    if recs:
        acct = sized(recs, 0.10)
        s["paper_account_10pct_per_short"] = acct
        s["wiped_out_share"] = s["liquidations"] / s["trades"]
        stop = []                      # checked at the interim reads (REGISTER.md); a stop ends the test as a fail
        if s["trades"] >= 60 and s["wiped_out_share"] > 0.10:
            stop.append("more than 10% of shorts wiped out after 60+")
        if acct["end"] < 0.70 * 2000:
            stop.append("paper account (10% a short) down more than 30%")
        if s["trades"] >= 60 and s["mean"] <= 0:
            stop.append("futility: 60+ shorts and a mean return after costs of 0 or less")
        if s["trades"] >= 100 and s["mean_minus_tbill"] <= 0:
            stop.append("futility: 100+ shorts and no gain over T-bills")
        s["stop_rules_hit"] = stop if early else []
        s["stop_rules_would_hit"] = stop
    trades = [{"symbol": fw.safe(t["symbol"]), "day": t["day"], "entry_day": t["entry_day"], "when": t["when"],
               "exit_day": str(t["exit_day"]), "reason": t["reason"], "ret": round(t["ret"], 6),
               "funding": round(t["funding"], 6), "max_x": round(t["max_x"], 6), "tbill": round(t["tbill"], 6),
               "null_mean": (round(float(np.nanmean(n)), 6) if np.isfinite(n).any() else None)}
              for t, n in zip(recs, nulls)]
    lst = [{"symbol": fw.safe(r["symbol"]), "day": r["day"], "reason": r["reason"] or "kept"} for r in listings]
    ents = [{k: (fw.safe(v) if k in ("symbol", "base", "perp") else v) for k, v in e.items() if not k.startswith("_")}
            for e in ent]
    return {"window": [str(d_from), str(d_to)], "data_cutoff": str(cutoff), "summary": s, "trades": trades,
            "listings": lst, "entries": ents, "null_draws": {m: {"pool_size": v["pool_size"],
                                                                 "coins": [fw.safe(c) for c in v["coins"]]}
                                                             for m, v in draws.items()}}


def main():
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--read", choices=list(READS))
    g.add_argument("--historical", nargs=2, metavar=("FROM", "TO"))
    ap.add_argument("--cutoff", help="historical: the last day of data (default: TO + 60 days, before 2026-12-01)")
    ap.add_argument("--raw")
    a = ap.parse_args()
    if a.read:
        end, not_before = READS[a.read]
        fw.guard("forward", end, not_before)
        d_from, d_to, cutoff, mode = WINDOW_START, end, end, f"read{a.read}"
    else:
        d_from, d_to = (date.fromisoformat(x) for x in a.historical)
        cutoff = date.fromisoformat(a.cutoff) if a.cutoff else min(d_to + timedelta(days=60), date(2026, 10, 31))
        fw.guard("historical", max(d_to, cutoff))
        mode = "historical"
    raw = Path(a.raw) if a.raw else fw.newdir(fw.SCRATCH, f"shortnew_{mode}")
    res = run(raw, d_from, d_to, cutoff, early=(a.read in ("1", "2", "3")))
    res["mode"] = mode
    s = res["summary"]
    if s.get("stop_rules_hit"):
        res["verdict"] = "STOPPED: FAIL (" + "; ".join(s["stop_rules_hit"]) + ")"
    else:
        res["verdict"] = "PASS" if s.get("passes") else (
            "FAIL" if mode in ("readfinal", "historical") else "no early claim")
    (raw / "result.json").write_text(json.dumps(res, indent=1, default=str))
    print(json.dumps({"mode": mode, "verdict": res["verdict"], **{k: s.get(k) for k in (
        "trades", "mean", "median", "mean_minus_tbill", "P_net_vs_tbill", "null_mean", "P_vs_null",
        "uncentred_share_null_paths_at_least_as_good", "liquidations", "wiped_out_share")}}, indent=1, default=str))
    _ = (io, zipfile, month_boot_p, uncentred)


if __name__ == "__main__":
    main()
