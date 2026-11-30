"""Step 3: build the daily panel (close, quote volume, first-day open) and the new-listing candidates.

  python -I prepare.py panel        # SCRATCH/work/{close,qvol,open}.parquet, pairs.json, data_checks.json
  python -I prepare.py candidates   # SCRATCH/work/listing_candidates.json (+ rename flags to review by name/date)
  python -I prepare.py crosscheck   # API vs data.binance.vision zips, candle for candle

The panel step prints counts only (pairs, days, delisted pairs, gaps), never a price or return.
"""
import io
import json
import sys
import zipfile
from datetime import date, datetime, timezone

import numpy as np
import pandas as pd

sys.path.insert(0, __import__("os").path.dirname(__file__))
from common import BLIND_FIRST_DAY, HERE, SCRATCH  # noqa: E402
from fetch_klines import universe  # noqa: E402

WORK = SCRATCH / "work"
LAST_DAY = pd.Timestamp("2026-11-29")
COLS = ["open_time", "open", "high", "low", "close", "volume", "close_time", "qvol", "trades", "tbb", "tbq", "ign"]
QUOTES = ["USDT", "BUSD", "USDC", "FDUSD", "TUSD", "BTC", "ETH", "BNB", "TRY", "EUR", "BRL", "AUD", "GBP", "RUB",
          "BIDR", "IDRT", "UAH", "NGN", "ZAR", "PAX", "USDS", "BKRW", "DAI", "VAI", "XRP", "TRX", "DOGE", "DOT",
          "JPY", "MXN", "ARS", "COP", "CZK", "PLN", "RON", "UST", "AEUR", "EURI", "USD1", "U", "BVND"]


def to_ms(t):
    t = int(t)
    return t // 1000 if t > 10**14 else t  # data.binance.vision switched spot timestamps to microseconds in 2025


def frame(rows):
    df = pd.DataFrame(rows, columns=COLS)
    df["day"] = pd.to_datetime(df["open_time"].map(to_ms), unit="ms").dt.normalize()
    for c in ("open", "close", "qvol"):
        df[c] = df[c].astype(float)
    df = df[df["day"] <= LAST_DAY].drop_duplicates("day").sort_values("day")
    return df[["day", "open", "close", "qvol"]]


def read_zip_rows(path):
    b = path.read_bytes()
    if not b:
        return []
    with zipfile.ZipFile(io.BytesIO(b)) as z:
        txt = z.read(z.namelist()[0]).decode()
    rows = [ln.split(",") for ln in txt.strip().splitlines() if ln and ln[0].isdigit()]
    return rows


def load_symbol(r):
    if r["in_api"]:
        p = SCRATCH / "api_klines_1d" / f"{r['symbol']}.json"
        return frame(json.loads(p.read_text())) if p.exists() else None
    d = SCRATCH / "vision_monthly_1d" / r["symbol"]
    rows = []
    for p in sorted(d.glob("*.zip")):
        rows += read_zip_rows(p)
    return frame(rows) if rows else None


def cmd_panel():
    rows, _ = universe()
    keep = [r for r in rows if not r["excluded"]]
    rf = HERE / "renames.json"
    splits = json.loads(rf.read_text()).get("redenominations", {}) if rf.exists() else {}
    closes, vols, opens, pairs, empty = {}, {}, {}, {}, []
    for r in keep:
        df = load_symbol(r)
        if df is None or df.empty:
            empty.append(r["symbol"])
            continue
        s = r["symbol"]
        if df["day"].iloc[0].strftime("%Y-%m-%d") >= BLIND_FIRST_DAY:  # belt and braces: never kept
            continue
        # a confirmed same-symbol redenomination splits the history: the part before it becomes "SYM~date"
        segs, rest = [], df
        for x in sorted(splits.get(s, [])):
            segs.append((f"{s}~{x}", rest[rest["day"] < pd.Timestamp(x)]))
            rest = rest[rest["day"] >= pd.Timestamp(x)]
        segs.append((s, rest))
        for i, (name, seg) in enumerate(segs):
            closes[name] = seg.set_index("day")["close"]
            vols[name] = seg.set_index("day")["qvol"]
            opens[name] = seg.set_index("day")["open"]
            gaps = seg["day"].diff().dt.days.fillna(1)
            pairs[name] = {"base": r["base"], "symbol": s, "segment": i,
                           "first": seg["day"].iloc[0].strftime("%Y-%m-%d"),
                           "last": seg["day"].iloc[-1].strftime("%Y-%m-%d"), "status": r["status"],
                           "in_api": r["in_api"], "in_s3": r["in_s3"], "n_days": int(len(seg)),
                           "gaps_over_7d": [d.strftime("%Y-%m-%d") for d, g in zip(seg["day"], gaps) if g > 8]}
    WORK.mkdir(parents=True, exist_ok=True)
    idx = pd.date_range("2017-07-01", LAST_DAY, freq="D")
    pd.DataFrame(closes).reindex(idx).to_parquet(WORK / "close.parquet")
    pd.DataFrame(vols).reindex(idx).to_parquet(WORK / "qvol.parquet")
    pd.DataFrame(opens).reindex(idx).to_parquet(WORK / "open.parquet")
    (WORK / "pairs.json").write_text(json.dumps(pairs, indent=0))
    delisted = [s for s, p in pairs.items() if p["last"] < "2026-11-29"]
    checks = {"kept_pairs_with_data": len(pairs), "kept_pairs_without_data": empty,
              "delisted_before_2026_11_29": len(delisted),
              "delisted_by_year": pd.Series([pairs[s]["last"][:4] for s in delisted]).value_counts().sort_index()
              .to_dict(),
              "pairs_with_gaps_over_7d": {s: p["gaps_over_7d"] for s, p in pairs.items() if p["gaps_over_7d"]},
              "only_in_api": sorted(s for s, p in pairs.items() if not p["in_s3"]),
              "only_in_s3": sorted(s for s, p in pairs.items() if not p["in_api"])}
    (WORK / "data_checks.json").write_text(json.dumps(checks, indent=1))
    print(json.dumps({k: (v if not isinstance(v, (list, dict)) or len(v) < 40 else len(v)) for k, v in
                      checks.items()}, indent=1))


def cmd_jumps():
    """Data check for same-symbol redenominations: every close-to-close change beyond 20x either way (across gaps of
    up to 7 days). Prints symbol, date, days apart, the ratio's distance from a power of 10. Reads only these days."""
    C = pd.read_parquet(WORK / "close.parquet")
    out = []
    for s in C.columns:
        x = C[s].dropna()
        if len(x) < 2:
            continue
        gap = x.index.to_series().diff().dt.days.values[1:]
        r = (x.values[1:] / x.values[:-1])
        for d, g, q in zip(x.index[1:], gap, r):
            if g <= 8 and (q > 20 or q < 1 / 20):
                lg = np.log10(q)
                out.append({"symbol": s, "day": d.strftime("%Y-%m-%d"), "days_apart": int(g),
                            "log10_ratio": round(float(lg), 3), "near_power_of_10": bool(abs(lg - round(lg)) < 0.03)})
    (WORK / "jumps.json").write_text(json.dumps(out, indent=0))
    for o in out:
        print(o)


def split_symbol(s):
    for q in sorted(QUOTES, key=len, reverse=True):
        if s.endswith(q) and len(s) > len(q):
            return s[: -len(q)], q
    return None, None


def cmd_candidates():
    pairs = json.loads((WORK / "pairs.json").read_text())
    fd = json.loads((SCRATCH / "api_firstdays" / "firstdays.json").read_text())
    other_first = {}
    for s, v in fd.items():
        if s.startswith("_") or not v.get("first"):
            continue
        other_first.setdefault(v["base"], []).append((v["first"], s))
    # S3-only symbols (not in exchangeInfo): base by suffix, first month from the S3 listing is not stored for
    # non-USDT pairs, so they are flagged by name for review instead
    s3_only = [s for s in fd.get("_s3_only", []) if not s.endswith("USDT")]
    s3_only_bases = {}
    for s in s3_only:
        b, q = split_symbol(s)
        if b:
            s3_only_bases.setdefault(b, []).append(s)
    cands, notnew = [], []
    for s, p in pairs.items():
        d = p["first"]
        if not ("2018-01-01" <= d <= "2026-10-16") or p.get("segment", 0) > 0:
            continue
        earlier = [x for x in other_first.get(p["base"], []) if x[0] < d]
        row = {"symbol": s, "api_symbol": p.get("symbol", s), "base": p["base"], "first_day": d,
               "in_api": p["in_api"],
               "s3_only_other_pairs": s3_only_bases.get(p["base"], [])}
        if earlier:
            row["earlier_pair"] = min(earlier)
            notnew.append(row)
        else:
            cands.append(row)
    # rename flags (names and dates only): an older USDT pair that stopped within 30 days of the new pair's start
    lasts = [(p["last"], s, p["base"]) for s, p in pairs.items()]
    for c in cands:
        d0 = date.fromisoformat(c["first_day"])
        c["ended_near"] = [s for last, s, b in lasts if s != c["symbol"] and
                           abs((date.fromisoformat(last) - d0).days) <= 30 and last < "2026-11-29"]
    # the one price check the plan allows (known at entry): new first price / old last price near a power of 10?
    C = pd.read_parquet(WORK / "close.parquet")
    O = pd.read_parquet(WORK / "open.parquet")  # noqa: E741
    for c in cands:
        fo = float(O[c["symbol"]].dropna().iloc[0])
        c["ratio_check"] = {}
        for old in c["ended_near"]:
            lc = float(C[old].dropna().iloc[-1])
            x = np.log10(fo / lc) if lc > 0 and fo > 0 else np.nan
            c["ratio_check"][old] = bool(abs(x - round(x)) < np.log10(1.05)) if not np.isnan(x) else None
    WORK.mkdir(parents=True, exist_ok=True)
    (WORK / "listing_candidates.json").write_text(json.dumps(cands, indent=0))
    (WORK / "listing_notnew.json").write_text(json.dumps(notnew, indent=0))
    print("candidates:", len(cands), " not the coin's first Binance pair:", len(notnew))
    for c in cands:
        if c["ended_near"] or c["s3_only_other_pairs"]:
            print(c["first_day"], c["symbol"], "ended near:",
                  " ".join(f"{o}{'(price matches)' if c['ratio_check'].get(o) else ''}" for o in c["ended_near"]),
                  "| s3-only:", " ".join(c["s3_only_other_pairs"]))


def cmd_firsthour():
    """The first 1-hour candle of each listing candidate (entry 'about an hour after trading opens')."""
    cands = json.loads((WORK / "listing_candidates.json").read_text())
    out, missing = {}, []
    for c in cands:
        s, D = c["symbol"], c["first_day"]
        a = c.get("api_symbol", s)
        p = SCRATCH / "api_klines_1h" / f"{a}.json"
        if p.exists():
            rows = json.loads(p.read_text())
        else:
            rows = []
            for z in (SCRATCH / "vision_monthly_1h" / a).glob("*.zip"):
                rows += read_zip_rows(z)
        rows = sorted(rows, key=lambda r: to_ms(r[0]))
        rows = [r for r in rows if datetime.fromtimestamp(to_ms(r[0]) / 1000, timezone.utc).date().isoformat() == D]
        if not rows:
            missing.append(s)
            continue
        r = rows[0]
        t = to_ms(r[0])
        out[s] = {"open_time": datetime.fromtimestamp(t / 1000, timezone.utc).strftime("%Y-%m-%d %H:%M"),
                  "close_time": datetime.fromtimestamp((t + 3_600_000) / 1000, timezone.utc)
                  .strftime("%Y-%m-%d %H:%M"), "open": float(r[1]), "close": float(r[4])}
    (WORK / "first_hour.json").write_text(json.dumps(out))
    print("first hour found:", len(out), " missing:", len(missing), missing[:20])


def cmd_crosscheck():
    picks = json.loads((SCRATCH / "vision_crosscheck" / "picks.json").read_text())
    out = {}
    for s in picks:
        api = frame(json.loads((SCRATCH / "api_klines_1d" / f"{s}.json").read_text())).set_index("day")
        rows = []
        for p in (SCRATCH / "vision_crosscheck" / s).glob("*.zip"):
            rows += read_zip_rows(p)
        z = frame(rows).set_index("day")
        j = z.join(api.add_suffix("_api"), how="left")
        out[s] = {"days": int(len(z)), "missing_in_api": int(j["close_api"].isna().sum()),
                  "close_mismatch": int((~np.isclose(j["close"], j["close_api"], rtol=1e-9)).sum()),
                  "open_mismatch": int((~np.isclose(j["open"], j["open_api"], rtol=1e-9)).sum()),
                  "qvol_mismatch": int((~np.isclose(j["qvol"], j["qvol_api"], rtol=1e-6)).sum())}
    (HERE / "crosscheck.json").write_text(json.dumps(out, indent=1))
    tot = {k: sum(v[k] for v in out.values()) for k in next(iter(out.values()))}
    print(tot)


if __name__ == "__main__":
    {"panel": cmd_panel, "candidates": cmd_candidates, "crosscheck": cmd_crosscheck,
     "firsthour": cmd_firsthour, "jumps": cmd_jumps}[sys.argv[1]]()
