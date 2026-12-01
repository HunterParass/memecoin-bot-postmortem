"""Step 5: the daily panel. Reads the raw downloads, applies the price-level check, splits pair histories at gaps
and redenominations, and writes SCRATCH/work/panel.npz plus checks.json (counts and the check's verdicts).

  python -I prepare.py
No portfolio return is computed here: the check compares price levels on 3 dates per token.
"""
import json
import sys
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone

import numpy as np

sys.path.insert(0, __import__("os").path.dirname(__file__))
from common import HERE, SCRATCH  # noqa: E402

D0 = date(2019, 1, 1)
D1 = date(2026, 11, 30)  # last daily candle used
NDAY = (D1 - D0).days + 1
EXCLUDED_FROM_SUPPLY = {"burned"}


def di(d):
    return (d - D0).days


def day_of(ts):
    return datetime.fromtimestamp(int(ts), tz=timezone.utc).date()


def load(p, default=None):
    try:
        return json.loads((SCRATCH / p).read_text())
    except (OSError, ValueError):
        return default


def klines(pair):
    rows = load(f"binance_klines/{pair}.json", []) or []
    close = np.full(NDAY, np.nan)
    vol = np.zeros(NDAY)
    for r in rows:
        d = datetime.fromtimestamp(int(r[0]) / 1000, tz=timezone.utc).date()
        if D0 <= d <= D1:
            close[di(d)] = float(r[4])
            vol[di(d)] = float(r[7])
    return close, vol


def segments(close):
    """Segment id per day (NaN-free days only): a new segment after a gap of > 7 days or a > 20x jump.
    Also the first day of the last segment that a > 20x jump started (-1 if none; Amendment A2)."""
    seg = np.full(NDAY, -1)
    s, last_i, last_c, redenom = -1, None, None, -1
    for i in np.where(~np.isnan(close))[0]:
        c = close[i]
        if last_i is not None and (c / last_c > 20 or last_c / c > 20):
            redenom = int(i)
        if last_i is None or i - last_i > 8 or c / last_c > 20 or last_c / c > 20:
            s += 1
        seg[i] = s
        last_i, last_c = i, c
    return seg, redenom


def supply_series(d):
    label_cat = {}
    for cat, labels in (d.get("categories") or {}).items():
        for lab in labels:
            label_cat[lab] = cat
    per = []
    for sec in (d.get("documentedData") or {}).get("data", []) or []:
        if label_cat.get(sec.get("label")) in EXCLUDED_FROM_SUPPLY:
            continue
        pts = {}
        for p in sec.get("data", []) or []:
            try:
                pts[day_of(p["timestamp"])] = float(p.get("unlocked") or 0.0)
            except (KeyError, TypeError, ValueError):
                continue
        if pts:
            per.append(pts)
    out = np.full(NDAY, np.nan)
    if not per:
        return out, None
    days = sorted(set().union(*[set(p) for p in per]))
    last = [0.0] * len(per)
    first = None
    for dd in days:
        for i, p in enumerate(per):
            if dd in p:
                last[i] = p[dd]
        if dd > D1:
            break
        if first is None:
            first = dd
        if dd >= D0:
            out[di(dd)] = sum(last)
        elif dd < D0:
            out[0] = sum(last)
    # forward-fill between documented points (the schedule is piecewise; values are known in advance)
    for i in range(1, NDAY):
        if np.isnan(out[i]) and not np.isnan(out[i - 1]):
            out[i] = out[i - 1]
    return out, first


def pick_emissions(t):
    """If several files carry the same CoinGecko id, the one with the earliest data (then by name)."""
    ems = [e for e in t["emissions"] if e["first"]]
    return sorted(ems, key=lambda e: (e["first"], e["slug"]))[0] if ems else None


def llama_daily(t, dt):
    arr = np.zeros(NDAY)
    have = np.zeros(NDAY, dtype=bool)
    for ent in t["entities"]:
        slug = ent.split(":", 1)[1]
        d = load(f"llama_summary/{slug}__{dt}.json", {}) or {}
        for ts, v in d.get("totalDataChart") or []:
            dd = day_of(ts)
            if D0 <= dd <= D1:
                try:
                    arr[di(dd)] += float(v or 0.0)
                    have[di(dd)] = True
                except (TypeError, ValueError):
                    continue
    return arr, have


def price_check(t, close):
    """Same coin if at least 2 of 3 DefiLlama prices agree with Binance's close within 10%."""
    d = load(f"llama_coins/{t['gecko_id']}.json", {}) or {}
    resp = (d.get("resp") or {}).get("coins", {}).get(f"coingecko:{t['gecko_id']}", {})
    pts = resp.get("prices") or []
    agree, gaps = 0, []
    for p in pts:
        dd = day_of(p["timestamp"]) - timedelta(days=1)  # the price near 00:00 UTC is the previous day's close
        if not (D0 <= dd <= D1) or np.isnan(close[di(dd)]) or not p.get("price"):
            continue
        g = abs(close[di(dd)] / p["price"] - 1)
        gaps.append(g)
        agree += g <= 0.10
    return bool(agree >= 2), (float(np.median(gaps)) if gaps else None), len(pts)


def main():
    toks = [t for t in json.loads((HERE / "tokens.json").read_text()) if not t["excluded"] and t["emissions"]]
    checks = {"price_check": {}, "dropped": {}, "splits": {}}
    by_pair = defaultdict(list)
    for t in toks:
        close, vol = klines(t["pair"])
        ok, gap, n = price_check(t, close)
        checks["price_check"][t["gecko_id"]] = {"pair": t["pair"], "ok": ok, "median_gap": gap, "n_prices": n}
        if ok:
            by_pair[t["pair"]].append((gap, t))
        else:
            checks["dropped"][t["gecko_id"]] = "failed the price-level check" if n else "no DefiLlama price"
    final = []
    for pair, lst in by_pair.items():
        lst.sort(key=lambda x: x[0])
        final.append(lst[0][1])
        for _, t in lst[1:]:
            checks["dropped"][t["gecko_id"]] = f"same pair as {lst[0][1]['gecko_id']} (larger gap)"
    final.sort(key=lambda t: t["pair"])
    n = len(final)
    C = np.full((n, NDAY), np.nan)
    V = np.zeros((n, NDAY))
    SEG = np.full((n, NDAY), -1)
    HR = np.zeros((n, NDAY))
    FEE_HAVE = np.zeros((n, NDAY), dtype=bool)
    SUP = np.full((n, NDAY), np.nan)
    MAXS = np.full(n, np.nan)
    REDENOM = np.full(n, -1)
    meta = []
    for i, t in enumerate(final):
        C[i], V[i] = klines(t["pair"])
        SEG[i], REDENOM[i] = segments(C[i])
        nseg = int(SEG[i].max()) + 1
        if nseg > 1:
            checks["splits"][t["pair"]] = {"splits": nseg - 1, "redenomination_from": str(D0 + timedelta(
                days=int(REDENOM[i]))) if REDENOM[i] >= 0 else None}
        HR[i], _ = llama_daily(t, "dailyHoldersRevenue")
        _, fh = llama_daily(t, "dailyFees")
        _, hh = llama_daily(t, "dailyHoldersRevenue")
        FEE_HAVE[i] = fh | hh
        em = pick_emissions(t)
        if em:
            d = load(f"llama_emissions/{em['slug']}.json", {}) or {}
            SUP[i], _ = supply_series(d)
            ms = (d.get("supplyMetrics") or {}).get("maxSupply") or (d.get("metadata") or {}).get("total")
            MAXS[i] = float(ms) if ms else np.nan
        meta.append({"gecko_id": t["gecko_id"], "symbol": t["symbol"], "pair": t["pair"],
                     "emissions": em["slug"] if em else None, "entities": t["entities"]})
    # Amendment A1: DefiLlama's modelled supply on the last day against CoinGecko's circulating supply today; a
    # token whose model is off by more than 2x either way is dropped (unverifiable ones are kept)
    now = load("coingecko_supply/supply_now.json")
    keep = np.ones(n, dtype=bool)
    checks["supply_check"] = {}
    if now is not None:
        for i, m in enumerate(meta):
            circ = (now.get(m["gecko_id"]) or {}).get("circulating_supply") or 0.0
            model = SUP[i, -1] if SUP[i, -1] == SUP[i, -1] else 0.0
            ratio = model / circ if circ > 0 and model > 0 else None
            checks["supply_check"][m["symbol"]] = round(ratio, 3) if ratio else None
            if ratio is not None and not (0.5 <= ratio <= 2.0):
                keep[i] = False
                checks["dropped"][m["gecko_id"]] = f"supply model off: {ratio:.3g}x CoinGecko's circulating supply"
    else:
        print("WARNING: no CoinGecko supply file: the supply check (Amendment A1) was not applied")
    C, V, SEG, HR, FEE_HAVE, SUP, MAXS, REDENOM = (a[keep] for a in (C, V, SEG, HR, FEE_HAVE, SUP, MAXS, REDENOM))
    meta = [m for m, k in zip(meta, keep) if k]
    n = len(meta)
    bc, bv = klines("BTCUSDT")
    sc, sv = klines("SOLUSDT")
    work = SCRATCH / "work"
    work.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(work / "panel.npz", C=C, V=V, SEG=SEG, HR=HR, FEE_HAVE=FEE_HAVE, SUP=SUP, MAXS=MAXS,
                        REDENOM=REDENOM, BTC=bc, SOL=sc)
    (work / "meta.json").write_text(json.dumps({"tokens": meta, "d0": str(D0), "d1": str(D1)}))
    checks["n_kept"] = n
    checks["n_with_supply"] = int(np.sum(np.any(~np.isnan(SUP), axis=1)))
    checks["n_dropped"] = len(checks["dropped"])
    (HERE / "checks.json").write_text(json.dumps(checks, indent=1))
    print("tokens kept:", n, " with supply file:", checks["n_with_supply"], " dropped:", len(checks["dropped"]),
          " pairs split:", len(checks["splits"]))


if __name__ == "__main__":
    main()
