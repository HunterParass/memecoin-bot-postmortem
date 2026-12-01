"""Turn names, dates and downloads into the study's inputs (PLAN.md sections 2 and 5). No return is computed here.

  python -I prepare.py perpplan     monthly zips to fetch for the event perps (from file names) + spot symbols
  python -I prepare.py entry        perp first day, the entry check, the price check and the pop flag (prices up
                                    to the entry close only) and the tested sets -> events_entry.csv
  python -I prepare.py nullplan     shortnew's null draws for every entry month (seeded) and their monthly zips
"""
import csv
import io
import json
import sys
import zipfile
from collections import Counter, defaultdict
from datetime import date, timedelta

import numpy as np
import pandas as pd

sys.path.insert(0, __import__("os").path.dirname(__file__))
from common import FUNDING_LAST_DAY, HERE, LISTINGS7, POP, SCRATCH, SHORTNEW  # noqa: E402
from events import funding_months, strip_prefix  # noqa: E402

WORK = SCRATCH / "work"
LAST_MONTH = FUNDING_LAST_DAY.strftime("%Y-%m")

# Copied from round8/shortnew/universe.py: bases never used as null coins (stablecoins, fiat, wrapped, gold, indexes)
NOT_A_COIN = {
    "USDC", "BUSD", "TUSD", "USDP", "DAI", "FDUSD", "UST", "USTC", "USDE", "USD1", "RLUSD", "BFUSD", "PYUSD",
    "EUR", "GBP", "AUD", "PAXG", "XAUT", "XAU", "XAG", "WBTC", "WBETH", "BETH", "BNSOL", "STETH", "BTCDOM",
    "DEFI", "FOOTBALL", "BLUEBIRD", "USDS", "FRAX", "AEUR", "EURI", "U", "XUSD", "USDX", "SUSD",
}
MULTIPLIERS = [("", 1), ("1000", 1000), ("1000000", 1_000_000), ("1M", 1_000_000), ("10000", 10_000)]


def perp_base(sym):
    """Copied from round8/shortnew/blinding.py."""
    b = sym[:-4]
    for pre, _ in sorted(MULTIPLIERS, key=lambda x: -len(x[0])):
        if pre and b.startswith(pre) and len(b) > len(pre):
            return b[len(pre):]
    return b


def month_add(d, days):
    return (d + timedelta(days=days)).strftime("%Y-%m")


def months_between(a, b):
    out, y, m = [], int(a[:4]), int(a[5:])
    while f"{y:04d}-{m:02d}" <= b:
        out.append(f"{y:04d}-{m:02d}")
        m += 1
        if m == 13:
            y, m = y + 1, 1
    return out


def base_events():
    return [r for r in csv.DictReader(open(HERE / "events_base.csv", encoding="utf-8"))
            if r["status"] == "ok" and r["period"] in ("context", "score")]


def spot_symbols():
    """The coin's Binance spot USDT pair from round 7's universe.csv (data.binance.vision folder names)."""
    out = {}
    for r in csv.DictReader(open(LISTINGS7 / "universe.csv", encoding="utf-8")):
        if r["venue"] == "binance_spot" and r["symbol"]:
            out[r["event_id"]] = r["symbol"]
    return out


def cmd_perpplan():
    WORK.mkdir(parents=True, exist_ok=True)
    fm = funding_months()
    plan = set()
    for r in base_events():
        p, A = r["perp"], date.fromisoformat(r["A"])
        E = A + timedelta(days=1)
        have = set(fm.get(p, []))
        for m in months_between(month_add(A, -31), min(month_add(A, 62), LAST_MONTH)):
            if m in have:
                plan.add((p, "klines1d", m))
        for m in months_between(E.strftime("%Y-%m"), min(month_add(E, 31), LAST_MONTH)):
            if m in have:
                plan.add((p, "funding", m))
    plan = sorted(plan)
    (WORK / "perpplan.json").write_text(json.dumps([list(x) for x in plan]))
    sp = spot_symbols()
    syms = sorted({sp[r["event_id"]] for r in base_events() if r["event_id"] in sp} | {"BTCUSDT", "SOLUSDT"})
    (WORK / "spot_symbols.txt").write_text("\n".join(syms) + "\n", encoding="utf-8")
    print(len(plan), "files for", len({x[0] for x in plan}), "perps;", len(syms), "spot symbols")


def read_zip_csv(path, names):
    with zipfile.ZipFile(path) as z:
        n = [x for x in z.namelist() if x.endswith(".csv")][0]
        raw = z.read(n).decode()
    first = raw.split("\n", 1)[0]
    header = 0 if any(c.isalpha() for c in first.split(",")[0]) else None
    df = pd.read_csv(io.StringIO(raw), header=header)
    df = df.iloc[:, :len(names)]
    df.columns = names
    return df


KL = ["open_time", "open", "high", "low", "close", "volume", "close_time", "quote_volume"]
FU = ["calc_time", "funding_interval_hours", "last_funding_rate"]


def load_perp(folder, sym):
    """Daily candles (indexed by UTC date) and funding settlements for one perp from its monthly zips.
    Copied from round8/shortnew/prepare.py."""
    kd = []
    for f in sorted(folder.glob(f"{sym}-1d-*.zip")):
        kd.append(read_zip_csv(f, KL))
    if not kd:
        return None, None
    k = pd.concat(kd)
    k["open_time"] = pd.to_numeric(k["open_time"])
    k.loc[k["open_time"] > 1e14, "open_time"] //= 1000  # microsecond timestamps (2025+ files)
    k["day"] = pd.to_datetime(k["open_time"], unit="ms", utc=True).dt.date
    k = k.drop_duplicates("day").set_index("day").sort_index()
    for c in ("open", "high", "low", "close", "quote_volume"):
        k[c] = pd.to_numeric(k[c], errors="coerce")
    fd = []
    for f in sorted(folder.glob(f"{sym}-fundingRate-*.zip")):
        fd.append(read_zip_csv(f, FU))
    fu = None
    if fd:
        fu = pd.concat(fd)
        fu["calc_time"] = pd.to_numeric(fu["calc_time"])
        fu.loc[fu["calc_time"] > 1e14, "calc_time"] //= 1000
        fu["t"] = pd.to_datetime(fu["calc_time"], unit="ms", utc=True)
        fu["rate"] = pd.to_numeric(fu["last_funding_rate"], errors="coerce")
        fu = fu.drop_duplicates("t").sort_values("t")[["t", "rate"]].reset_index(drop=True)
    return k[["open", "high", "low", "close", "quote_volume"]], fu


def load_spot(sym):
    f = SCRATCH / "spot_api" / f"{sym}.json"
    if not f.exists():
        return None
    rows = json.loads(f.read_text())
    if not rows:
        return None
    df = pd.DataFrame([r[:8] for r in rows], columns=KL)
    df["day"] = pd.to_datetime(df["open_time"], unit="ms", utc=True).dt.date
    df = df.set_index("day").sort_index()
    for c in ("open", "high", "low", "close", "quote_volume"):
        df[c] = pd.to_numeric(df[c], errors="coerce")
    return df[["open", "high", "low", "close", "quote_volume"]]


def spot_mult(sym):
    b = sym[:-4]
    for pre, m in sorted(MULTIPLIERS, key=lambda x: -len(x[0])):
        if pre and b.startswith(pre) and len(b) > len(pre):
            return m
    return 1


def first_day_of_run(days, e: date):
    """First day of the last run of daily candles (gaps over 7 days split runs) that starts by e (shortnew's)."""
    start = days[0]
    for a, b in zip(days[:-1], days[1:]):
        if (b - a).days > 7 and b <= e:
            start = b
    return start


def dedupe(rows, key):
    """Within one set: drop an event if the same coin had a kept event 1-30 days earlier (PLAN.md rule 6)."""
    kept, last = [], {}
    for r in sorted(rows, key=lambda x: (x["t_utc"], x["event_id"])):
        A = date.fromisoformat(r["A"])
        prev = last.get(r["coin"])
        if prev is not None and 0 <= (A - prev).days <= 30:
            continue
        last[r["coin"]] = A
        kept.append(r)
    for r in kept:
        r[key] = 1
    return kept


def cmd_entry():
    sp = spot_symbols()
    out, cache = [], {}
    for r in base_events():
        A = date.fromisoformat(r["A"])
        E = A + timedelta(days=1)
        rec = {k: r[k] for k in ("event_id", "exchange", "coin", "kind", "markets", "krw", "t_utc", "A", "E",
                                 "period", "perp", "mult", "shortnew_listing_day")}
        rec.update(perp_first_day="", perp_age_at_entry="", entry_status="", spot="", pop_base="", pop_rise="",
                   pop="", in_upbit=0, in_coinbase=0, in_union=0, in_all=0)
        if r["perp"] not in cache:
            cache[r["perp"]] = load_perp(SCRATCH / "um_event", r["perp"])[0]
        k = cache[r["perp"]]
        if k is None or k.empty:
            rec["entry_status"] = "no perp candles near the event"
            out.append(rec)
            continue
        kk = k[(k.index >= A - timedelta(days=31)) & (k.index <= E)]
        if E not in kk.index:
            rec["entry_status"] = "no perp close on E"
            out.append(rec)
            continue
        P = first_day_of_run(list(kk.index), E)
        rec["perp_first_day"] = P.isoformat()
        rec["perp_age_at_entry"] = (E - P).days + 1
        if P > A:
            rec["entry_status"] = "perp opened after the announcement day"
            out.append(rec)
            continue
        s = sp.get(r["event_id"], "")
        spot = load_spot(s) if s else None
        mult = float(r["mult"]) / spot_mult(s) if s else float(r["mult"])
        status = "ok (no spot to check)"
        if spot is not None and E in spot.index:
            rec["spot"] = s
            ratio = k.loc[E, "close"] / (spot.loc[E, "close"] * mult)
            status = "ok" if abs(ratio - 1) <= 0.10 else f"price check failed ({ratio:.3f})"
        rec["entry_status"] = status
        # test 4's pop flag: last daily close before the announcement (A - 1) -> the entry close (E)
        before = A - timedelta(days=1)
        if before in kk.index and before >= P:
            base, src = kk.loc[before, "close"], "perp"
        elif spot is not None and before in spot.index:
            base, src = spot.loc[before, "close"] * mult, "spot"
        else:
            base, src = None, ""
        if base:
            rise = k.loc[E, "close"] / base - 1
            rec.update(pop_base=src, pop_rise=round(float(rise), 6), pop=int(rise >= POP))
        out.append(rec)
    ok = [r for r in out if r["entry_status"].startswith("ok")]
    for period in ("context", "score"):
        per = [r for r in ok if r["period"] == period]
        indep = [r for r in per if not r["shortnew_listing_day"]]
        dedupe([r for r in indep if r["exchange"] == "upbit"], "in_upbit")
        dedupe([r for r in indep if r["exchange"] == "coinbase"], "in_coinbase")
        dedupe(indep, "in_union")
        dedupe(per, "in_all")
    with open(HERE / "events_entry.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(out[0]))
        w.writeheader()
        w.writerows(out)
    df = pd.DataFrame(out)
    print(df.groupby(["period", "exchange", "entry_status"]).size().to_string())
    okd = df[df.entry_status.str.startswith("ok")]
    print(okd.groupby(["period", "exchange", okd.shortnew_listing_day != ""]).size().to_string())
    for c in ("in_upbit", "in_coinbase", "in_union", "in_all"):
        print(c, okd.groupby("period")[c].sum().to_dict())
    print("pop flag (union):", okd[okd.in_union == 1].groupby(["period", "pop"]).size().to_dict())


def cmd_nullplan():
    """shortnew's null draws (prepare.py nullplan) for every entry month of any set, and their monthly zips."""
    fm = funding_months()
    sn_bl = json.loads((SHORTNEW / "blinding.json").read_text())
    excluded = set(sn_bl["excluded_null_bases"]) | set(sn_bl["not_coins_null"]) | NOT_A_COIN
    listing_day = {}
    for r in csv.DictReader(open(SHORTNEW / "listings.csv", encoding="utf-8")):
        if r["perp"]:
            listing_day[r["perp"]] = date.fromisoformat(r["day"])
    ent = [r for r in csv.DictReader(open(HERE / "events_entry.csv", encoding="utf-8"))
           if r["entry_status"].startswith("ok") and (r["in_all"] == "1" or r["in_union"] == "1")]
    months = sorted({r["E"][:7] for r in ent})
    draws, plan = {}, set()
    for m in months:
        y, mo = int(m[:4]), int(m[5:])
        mi = y * 12 + mo
        first_ok = f"{(mi - 12 - 1) // 12:04d}-{(mi - 12 - 1) % 12 + 1:02d}"  # funding files 12+ months before
        first_ok = max(first_ok, "2020-01")  # funding files only begin in Jan 2020 (shortnew's Amendments)
        mstart = date(y, mo, 1)
        pool = []
        for s, ms in sorted(fm.items()):
            if not s.endswith("USDT") or perp_base(s) in excluded or s in excluded:
                continue
            if not ms or ms[0] > first_ok or m not in ms:
                continue
            ld = listing_day.get(s)
            if ld and (mstart - ld).days < 365:
                continue
            pool.append(s)
        rng = np.random.default_rng(20261130 + mi)
        pick = sorted(rng.choice(pool, size=min(10, len(pool)), replace=False).tolist())
        draws[m] = {"pool_size": len(pool), "coins": pick}
        for s in pick:
            for mm in months_between(m, month_add(date(y, mo, 28), 40)):
                if mm in fm[s] and mm <= LAST_MONTH:
                    plan.add((s, "klines1d", mm))
                    plan.add((s, "funding", mm))
    sn = json.loads((SHORTNEW / "null_draws.json").read_text())
    shared = [m for m in months if m in sn]
    same = [m for m in shared if sn[m]["coins"] == draws[m]["coins"]]
    draws["_check"] = {"months": len(months), "shared_with_shortnew": len(shared), "identical_draws": len(same),
                       "different": [m for m in shared if m not in same]}
    (HERE / "null_draws.json").write_text(json.dumps(draws, indent=1))
    (WORK / "nullplan.json").write_text(json.dumps(sorted(plan)))
    print(len(months), "entry months;", len(plan), "files;", len({p[0] for p in plan}), "coins;",
          json.dumps(draws["_check"]))


if __name__ == "__main__":
    c = sys.argv[1]
    {"perpplan": cmd_perpplan, "entry": cmd_entry, "nullplan": cmd_nullplan}[c]()
    _ = (Counter, defaultdict, strip_prefix)
