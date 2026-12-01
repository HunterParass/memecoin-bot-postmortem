"""Turn names, dates and downloads into the study's inputs (PLAN.md sections 2-3, 6).

  python -I prepare.py lists       symbol lists for the downloads (names only)
  python -I prepare.py perpplan    which monthly zips to fetch for the listing perps (from file names)
  python -I prepare.py listings    parse the listing perps and spot: perp first day, entry E, the price check
  python -I prepare.py nullplan    draw the null coins (seeded, from file names) and list their monthly zips
  python -I prepare.py panels      parse every download into parquet panels in the scratch folder
"""
import csv
import io
import json
import sys
import zipfile
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone

import numpy as np
import pandas as pd

sys.path.insert(0, __import__("os").path.dirname(__file__))
from common import FUNDING_LAST_DAY, HERE, SCRATCH  # noqa: E402
from universe import NOT_A_COIN, funding_months  # noqa: E402

BL = json.loads((HERE / "blinding.json").read_text())
WORK = SCRATCH / "work"


def listings(periods=("fit", "score")):
    rows = [r for r in csv.DictReader(open(HERE / "listings.csv", encoding="utf-8")) if r["period"] in periods]
    return [r for r in rows if r["base"] not in BL["excluded_listings"]]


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


def cmd_lists():
    WORK.mkdir(parents=True, exist_ok=True)
    ls = listings()
    perps = sorted({r["perp"] for r in ls if r["perp"]})
    (WORK / "listing_perps.txt").write_text("\n".join(perps) + "\n")
    spot = sorted({r["symbol"].split("~")[0] for r in ls} | {"BTCUSDT", "SOLUSDT"})
    (WORK / "spot_symbols.txt").write_text("\n".join(spot) + "\n", encoding="utf-8")
    slugs = sorted({r["llama_slug"] for r in ls if r["llama_slug"]})
    (WORK / "llama_slugs.txt").write_text("\n".join(slugs) + "\n")
    print(len(ls), "listings;", len(perps), "perps;", len(spot), "spot symbols;", len(slugs), "DefiLlama slugs")


def cmd_perpplan():
    km = json.loads((SCRATCH / "s3_months" / "months.json").read_text())
    fm = funding_months()
    plan = []
    for r in listings():
        p = r["perp"]
        if not p or p not in km:
            continue
        d = date.fromisoformat(r["day"])
        want = months_between(month_add(d, -31), month_add(d, 62))
        kl = set(km[p]["klines1d"])
        if not kl or min(kl) > month_add(d, 31):
            continue  # no perp within 30 days of the listing: not tradable (PLAN.md section 2)
        for m in want:
            if m in kl:
                plan.append([p, "klines1d", m])
            if m in set(fm.get(p, [])) and m <= FUNDING_LAST_DAY.strftime("%Y-%m"):
                plan.append([p, "funding", m])
    plan = [list(x) for x in sorted({tuple(x) for x in plan})]
    (WORK / "perpplan.json").write_text(json.dumps(plan))
    print(len(plan), "files for", len({x[0] for x in plan}), "perps")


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
    """Daily candles (indexed by UTC date) and funding settlements for one perp from its monthly zips."""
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
        x = read_zip_csv(f, FU)
        fd.append(x)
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


def cmd_listings():
    """Perp first day P, entry day, and the 10% price check at entry; writes listings_entry.csv (names, dates and
    a pass/fail flag only: no return is computed here)."""
    folder = SCRATCH / "um_listing"
    out = []
    for r in listings():
        d = date.fromisoformat(r["day"])
        rec = {"symbol": r["symbol"], "base": r["base"], "day": r["day"], "period": r["period"], "perp": r["perp"],
               "mult": r["mult"], "perp_first_day": "", "when": "", "entry_day": "", "status": ""}
        k = None
        if r["perp"]:
            k, _ = load_perp(folder, r["perp"])
        if k is None or k.empty:
            rec["status"] = "no perp within 30 days" if r["perp"] else "no perp"
            rec["when"] = "never" if not r["perp"] else "later"
            out.append(rec)
            continue
        p = k.index.min()
        # the perp's history may predate a listing by years (a reused ticker): take the first day of the last run
        # of consecutive days that covers the entry window
        days = list(k.index)
        start = days[0]
        for a, b in zip(days[:-1], days[1:]):
            if (b - a).days > 7 and b <= d + timedelta(days=30):
                start = b
        p = start
        rec["perp_first_day"] = p.isoformat()
        rec["when"] = "before" if p < d else "same day" if p == d else (
            "within 30 days" if p <= d + timedelta(days=30) else "later")
        e = max(d + timedelta(days=1), p + timedelta(days=1))  # entry at the close of day e
        if e > d + timedelta(days=30):
            rec["status"] = "no perp within 30 days"
            out.append(rec)
            continue
        rec["entry_day"] = e.isoformat()
        sp = load_spot(r["symbol"].split("~")[0])
        if e not in k.index:
            rec["status"] = "no perp close at entry"
        elif sp is None or e not in sp.index:
            rec["status"] = "ok (no spot close at entry to check)"
        else:
            ratio = k.loc[e, "close"] / (sp.loc[e, "close"] * float(r["mult"]))
            rec["status"] = "ok" if abs(ratio - 1) <= 0.10 else f"price check failed ({ratio:.3f})"
        out.append(rec)
    with open(HERE / "listings_entry.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(out[0]))
        w.writeheader()
        w.writerows(out)
    df = pd.DataFrame(out)
    print(df.groupby(["period", "when"]).size())
    print(df.groupby(["period", "status"]).size())


def cmd_nullplan():
    """Draw 10 established perps per entry month (seeded) and list their monthly zips (PLAN.md section 6)."""
    fm = funding_months()
    ent = [r for r in csv.DictReader(open(HERE / "listings_entry.csv", encoding="utf-8"))
           if r["status"].startswith("ok")]
    excluded = set(BL["excluded_null_bases"]) | set(BL["not_coins_null"]) | NOT_A_COIN
    listing_day = {}
    for r in csv.DictReader(open(HERE / "listings.csv", encoding="utf-8")):
        if r["perp"]:
            listing_day[r["perp"]] = date.fromisoformat(r["day"])
    from blinding import perp_base
    months = sorted({r["entry_day"][:7] for r in ent})
    draws, plan = {}, set()
    for m in months:
        y, mo = int(m[:4]), int(m[5:])
        mi = y * 12 + mo
        first_ok = f"{(mi - 12 - 1) // 12:04d}-{(mi - 12 - 1) % 12 + 1:02d}"  # funding files 12+ months before
        first_ok = max(first_ok, "2020-01")  # funding files only begin in Jan 2020 (PLAN.md Amendments)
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
                if mm in fm[s] and mm <= FUNDING_LAST_DAY.strftime("%Y-%m"):
                    plan.add((s, "klines1d", mm))
                    plan.add((s, "funding", mm))
    (HERE / "null_draws.json").write_text(json.dumps(draws, indent=1))
    (WORK / "nullplan.json").write_text(json.dumps(sorted(plan)))
    print(len(months), "entry months;", len(plan), "files;", len({p[0] for p in plan}), "coins;",
          "pool sizes", min(v["pool_size"] for v in draws.values()), "-", max(v["pool_size"] for v in draws.values()))


def cmd_checks():
    """Data mechanics only (no return): missing daily candles and funding months inside each listing's window,
    funding intervals, and odd candles (high below close, zero prices). Writes data_checks.json."""
    ent = [r for r in csv.DictReader(open(HERE / "listings_entry.csv", encoding="utf-8"))
           if r["status"].startswith("ok")]
    out = {"listings_ok": len(ent), "missing_days": {}, "no_funding_in_window": [], "funding_hours": {},
           "bad_candles": {}, "timestamp_units_fixed": 0}
    hours = defaultdict(int)
    for r in ent:
        k, fu = load_perp(SCRATCH / "um_listing", r["perp"])
        e = date.fromisoformat(r["entry_day"])
        last = min(e + timedelta(days=31), FUNDING_LAST_DAY)
        want = [e + timedelta(days=i) for i in range((last - e).days + 1)]
        miss = [d for d in want if d not in k.index and d <= k.index.max()]
        if miss:
            out["missing_days"][r["symbol"]] = [str(d) for d in miss[:5]] + [f"total {len(miss)}"]
        w = k.loc[[d for d in want if d in k.index]]
        bad = int(((w["high"] < w["close"]) | (w["close"] <= 0) | w["close"].isna()).sum())
        if bad:
            out["bad_candles"][r["symbol"]] = bad
        if fu is None or not len(fu[(fu["t"] > pd.Timestamp(e, tz="UTC")) &
                                    (fu["t"] <= pd.Timestamp(last, tz="UTC"))]):
            out["no_funding_in_window"].append(r["symbol"])
        elif fu is not None:
            sub = fu[(fu["t"] > pd.Timestamp(e, tz="UTC")) & (fu["t"] <= pd.Timestamp(last, tz="UTC"))]
            gaps = sub["t"].diff().dt.total_seconds().dropna() / 3600
            for g in gaps.round().astype(int):
                hours[int(g)] += 1
    out["funding_hours"] = dict(sorted(hours.items()))
    (HERE / "data_checks.json").write_text(json.dumps(out, indent=1))
    print(json.dumps({k: (v if not isinstance(v, (dict, list)) or len(v) < 30 else len(v)) for k, v in out.items()},
                     indent=1))


if __name__ == "__main__":
    c = sys.argv[1]
    {"lists": cmd_lists, "perpplan": cmd_perpplan, "listings": cmd_listings, "nullplan": cmd_nullplan,
     "checks": cmd_checks}[c]()
    _ = (datetime, timezone)
