"""Build the daily panel, run the data checks, and write the perp download list (PLAN.md sections 2-4).

  python -I prepare.py panel        spot candles -> scratch/derived/panel.npz (close, quote volume, has-candle)
  python -I prepare.py checks       cross-check vs data.binance.vision zips, 20x jumps, gaps -> checks.json
  python -I prepare.py universe     segments, eligibility, top-100 / top-30 masks -> scratch/derived/univ.npz
  python -I prepare.py perplist     perp (symbol, month) list for test 3's scored period (volume ranks only)
  python -I prepare.py perps        perp candles + funding -> scratch/derived/perp.npz

Day index d is the candle opening at DAY0 + d days; its close (the decision close) is 00:00 UTC of the next date.
"""
import csv
import io
import json
import re
import sys
import zipfile
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone

import numpy as np

sys.path.insert(0, __import__("os").path.dirname(__file__))
from common import (  # noqa: E402
    END,
    FIT_END,
    GAP_SPLIT_DAYS,
    HERE,
    MIN_AGE_DAYS,
    MIN_MEDIAN_VOL,
    TOP_LIQUID,
    TOP_N,
    scratch,
)

DAY0 = date(2018, 1, 1)
NDAYS = (END - DAY0).days  # candles opening 2018-01-01 .. 2026-11-30
DAY_MS = 86_400_000
EPOCH0 = int(datetime(2018, 1, 1, tzinfo=timezone.utc).timestamp() * 1000)
JUMP = 20.0
MULTIPLIERS = [("1000000", 1_000_000), ("10000", 10_000), ("1000", 1000), ("1M", 1_000_000), ("", 1)]


def derived():
    d = scratch() / "derived"
    d.mkdir(parents=True, exist_ok=True)
    return d


def to_ms(t):
    t = int(t)
    return t // 1000 if t > 10**14 else t  # data.binance.vision switched to microseconds in 2025


def day_index(open_ms):
    return (to_ms(open_ms) - EPOCH0) // DAY_MS


def read_zip_rows(path):
    b = path.read_bytes()
    if not b:
        return []
    with zipfile.ZipFile(io.BytesIO(b)) as z:
        txt = z.read(z.namelist()[0]).decode()
    rows = []
    for r in csv.reader(io.StringIO(txt)):
        if not r or not r[0].strip().lstrip("-").isdigit():
            continue  # header line
        rows.append(r)
    return rows


def kept():
    rows = json.loads((scratch() / "listing" / "pairs.json").read_text())
    return [r for r in rows if not r["excluded"]]


def cmd_panel():
    pairs = kept()
    syms = [r["symbol"] for r in pairs]
    n = len(syms)
    close = np.full((NDAYS, n), np.nan)
    qvol = np.zeros((NDAYS, n))
    api = scratch() / "api_klines_1d"
    zips = scratch() / "vision_monthly_1d"
    missing = []
    for i, r in enumerate(pairs):
        s = r["symbol"]
        rows = []
        if r["in_api"]:
            p = api / f"{s}.json"
            if not p.exists():
                missing.append(s)
                continue
            rows = json.loads(p.read_text())
        else:
            for m in r["months"]:
                f = zips / f"{s}-1d-{m}.zip"
                if f.exists():
                    rows += read_zip_rows(f)
        for k in rows:
            d = day_index(k[0])
            if 0 <= d < NDAYS:
                close[d, i] = float(k[4])
                qvol[d, i] = float(k[7])
    has = ~np.isnan(close)
    np.savez_compressed(derived() / "panel.npz", close=close, qvol=qvol, has=has)
    (derived() / "coins.json").write_text(json.dumps({"symbols": syms, "bases": [r["base"] for r in pairs]}))
    print("pairs", n, "missing files", len(missing), "candles", int(has.sum()))


def load_panel():
    z = np.load(derived() / "panel.npz")
    c = json.loads((derived() / "coins.json").read_text())
    return z["close"], z["qvol"], z["has"], c["symbols"], c["bases"]


def cmd_checks():
    close, qvol, has, syms, bases = load_panel()
    out = {}
    # 1. cross-check: data.binance.vision monthly zips vs the API panel (close and quote volume)
    cc = scratch() / "vision_crosscheck"
    plan = json.loads((cc / "plan.json").read_text())
    col = {s: i for i, s in enumerate(syms)}
    n_c = n_bad = 0
    for s, m in plan:
        for k in read_zip_rows(cc / f"{s}-1d-{m}.zip"):
            d = day_index(k[0])
            if not (0 <= d < NDAYS):
                continue
            n_c += 1
            a, v = close[d, col[s]], qvol[d, col[s]]
            if not (abs(a - float(k[4])) <= 1e-9 * max(1, abs(a)) and abs(v - float(k[7])) <= 1e-6 * max(1, v)):
                n_bad += 1
    out["crosscheck"] = {"pairs": len(plan), "candles": n_c, "mismatches": n_bad}
    # 2. single-day changes beyond 20x either way (across gaps of up to 7 days): only these moves are read
    jumps = []
    for i, s in enumerate(syms):
        idx = np.flatnonzero(has[:, i])
        if len(idx) < 2:
            continue
        gaps = np.diff(idx)
        ratio = close[idx[1:], i] / close[idx[:-1], i]
        for j in np.flatnonzero(((ratio > JUMP) | (ratio < 1 / JUMP)) & (gaps <= GAP_SPLIT_DAYS)):
            jumps.append({"symbol": s, "day": (DAY0 + timedelta(days=int(idx[j + 1]))).isoformat(),
                          "ratio": float(ratio[j]), "days_without_candle_before": int(gaps[j] - 1),
                          "split": bool(gaps[j] - 1 >= 2)})
    out["jumps_beyond_20x"] = jumps
    # 3. gaps and candle counts
    out["pairs"] = len(syms)
    out["pairs_with_candles"] = int((has.sum(0) > 0).sum())
    out["candles"] = int(has.sum())
    long_gaps = 0
    for i in range(len(syms)):
        idx = np.flatnonzero(has[:, i])
        long_gaps += int((np.diff(idx) > GAP_SPLIT_DAYS + 1).sum()) if len(idx) > 1 else 0
    out["gaps_over_7_days"] = long_gaps
    last = [int(np.flatnonzero(has[:, i])[-1]) for i in range(len(syms)) if has[:, i].any()]
    out["pairs_ending_before_last_day"] = int(sum(x < NDAYS - 1 for x in last))
    (HERE / "checks.json").write_text(json.dumps(out, indent=1))
    print(json.dumps({k: v for k, v in out.items() if k != "jumps_beyond_20x"}), "jumps:", len(jumps),
          "split:", sum(j["split"] for j in jumps))


def segments(has, close, splits):
    """Segment id per (day, coin): a new segment after a gap of more than 7 days or at a split jump."""
    T, n = has.shape
    seg_start = np.full((T, n), -1, int)
    for i in range(n):
        idx = np.flatnonzero(has[:, i])
        if not len(idx):
            continue
        start = idx[0]
        prev = idx[0]
        for d in idx:
            if d - prev > GAP_SPLIT_DAYS + 1 or (i, d) in splits:
                start = d
            seg_start[d, i] = start
            prev = d
        # carry the segment over gap days of up to 7 days (for forward-filled prices)
        last_start = -1
        last_seen = -10**9
        for d in range(T):
            if has[d, i]:
                last_start = seg_start[d, i]
                last_seen = d
            elif d - last_seen <= GAP_SPLIT_DAYS and last_start >= 0:
                seg_start[d, i] = last_start
    return seg_start


def cmd_universe():
    close, qvol, has, syms, bases = load_panel()
    chk = json.loads((HERE / "checks.json").read_text())
    col = {s: i for i, s in enumerate(syms)}
    splits = {(col[j["symbol"]], (date.fromisoformat(j["day"]) - DAY0).days) for j in chk["jumps_beyond_20x"]
              if j["split"]}
    seg = segments(has, close, splits)
    T, n = close.shape
    # prices forward-filled within a segment (gaps of up to 7 days)
    P = np.full((T, n), np.nan)
    for i in range(n):
        last, last_seg = np.nan, -2
        for d in range(T):
            if seg[d, i] < 0:
                continue
            if has[d, i]:
                last, last_seg = close[d, i], seg[d, i]
            P[d, i] = last if last_seg == seg[d, i] else np.nan
    # returns close d -> close d+1, never across a segment boundary (then 0: the position is frozen)
    R = np.zeros((T, n))
    same = (seg[1:] == seg[:-1]) & (seg[1:] >= 0)
    with np.errstate(invalid="ignore", divide="ignore"):
        r = P[1:] / P[:-1] - 1
    R[:-1] = np.where(same & np.isfinite(r), r, 0.0)
    # 30-day median volume (missing days count as 0)
    med = np.zeros((T, n))
    for d in range(T):
        lo = max(0, d - 29)
        med[d] = np.median(np.vstack([qvol[lo:d + 1], np.zeros((30 - (d + 1 - lo), n))]), axis=0)
    age = np.where(seg >= 0, np.arange(T)[:, None] - seg, -1)
    # a price 7 days back in the same segment
    back7 = np.zeros((T, n), bool)
    back7[7:] = (seg[7:] == seg[:-7]) & (seg[:-7] >= 0) & np.isfinite(P[:-7])
    elig = has & (age >= MIN_AGE_DAYS) & back7 & (med >= MIN_MEDIAN_VOL)
    top = np.zeros((T, n), bool)
    top30 = np.zeros((T, n), bool)
    for d in range(T):
        idx = np.flatnonzero(elig[d])
        if not len(idx):
            continue
        order = idx[np.argsort(-med[d, idx], kind="stable")]
        top[d, order[:TOP_N]] = True
        top30[d, order[:TOP_LIQUID]] = True
    np.savez_compressed(derived() / "univ.npz", P=P, R=R, med=med, seg=seg, top=top, top30=top30, has=has)
    sizes = top.sum(1)
    yearly = defaultdict(list)
    for d in range(T):
        yearly[(DAY0 + timedelta(days=d)).year].append(int(sizes[d]))
    print({y: (min(v), int(np.median(v)), max(v)) for y, v in yearly.items()})


def perp_base(sym):
    b = sym[:-4]
    for pre, mult in MULTIPLIERS:
        if pre and b.startswith(pre) and len(b) > len(pre):
            return b[len(pre):], mult
    return b, 1


def funding_months():
    k = json.loads((scratch() / "um_listing" / "funding_keys.json").read_text())
    pat = re.compile(r"fundingRate/([^/]+)/\1-fundingRate-(\d{4}-\d{2})\.zip$")
    out = defaultdict(set)
    for key in k["keys"]:
        m = pat.search(key)
        if m:
            out[m.group(1)].add(m.group(2))
    return out


def cmd_perplist():
    """(perp symbol, month) for every coin in the top 100 at some close of the scored period, for the months it
    is in the top 100 and the month before (volume and age), where a monthly funding file exists."""
    z = np.load(derived() / "univ.npz")
    top = z["top"]
    _, _, _, syms, bases = load_panel()
    fm = funding_months()
    # candidate perps of a spot base: the same name (units 1) or a multiplier prefix (1000X, 1MX, ...)
    by_base = defaultdict(list)
    for s in fm:
        if s.endswith("USDT"):
            by_base[s[:-4]].append((0, s, 1))
            b, mult = perp_base(s)
            if mult != 1:
                by_base[b].append((1, s, mult))
    last_month = max(m for v in fm.values() for m in v)
    d0 = (FIT_END - timedelta(days=1) - DAY0).days
    need = {}
    for d in range(d0, top.shape[0]):
        mon = (DAY0 + timedelta(days=d)).strftime("%Y-%m")
        prev = (DAY0 + timedelta(days=d) - timedelta(days=31)).strftime("%Y-%m")
        for i in np.flatnonzero(top[d]):
            for m in (mon, prev):
                if (bases[i], m) in need:
                    continue
                cands = sorted(c for c in by_base.get(bases[i], []) if m in fm[c[1]])
                if cands:  # one perp per coin and month: the same name first
                    need[(bases[i], m)] = (cands[0][1], cands[0][2])
    plan = sorted([s, m, b, mult] for (b, m), (s, mult) in need.items())
    (scratch() / "listing" / "perp_plan.json").write_text(json.dumps(plan))
    info = {"perp_symbol_months": len(plan), "perp_symbols": len({p[0] for p in plan}),
            "coins": len({p[2] for p in plan}), "with_multiplier": sorted({p[0] for p in plan if p[3] != 1}),
            "last_month_with_funding_files": last_month}
    (HERE / "perp_plan_counts.json").write_text(json.dumps(info, indent=1))
    print(info)


def cmd_perps():
    """Perp closes, quote volumes and funding per day, on the spot panel's coin columns."""
    _, _, _, syms, bases = load_panel()
    col = {b: i for i, b in enumerate(bases)}
    T, n = NDAYS, len(syms)
    close = np.full((T, n), np.nan)
    qvol = np.zeros((T, n))
    fund = np.zeros((T, n))
    nfund = np.zeros((T, n), int)
    plan = json.loads((scratch() / "listing" / "perp_plan.json").read_text())
    kd, fd = scratch() / "um_klines_1d", scratch() / "um_funding"
    chosen = defaultdict(set)  # base -> perp symbols used
    for s, m, b, mult in plan:
        if b not in col:
            continue
        chosen[b].add(s)
        i = col[b]
        f = kd / f"{s}-1d-{m}.zip"
        if f.exists():
            for k in read_zip_rows(f):
                d = day_index(k[0])
                if 0 <= d < T:
                    close[d, i] = float(k[4]) / mult  # price of one coin (1000X perps quote 1,000 coins)
                    qvol[d, i] = float(k[7])
        g = fd / f"{s}-fundingRate-{m}.zip"
        if g.exists():
            for k in read_zip_rows(g):
                tau = round(to_ms(k[0]) / 60000) * 60000  # to the minute (Binance stamps carry a few ms)
                d = -(-(tau - EPOCH0) // DAY_MS) - 2  # funding in (close d, close d+1]
                if 0 <= d < T:
                    fund[d, i] += float(k[2])
                    nfund[d, i] += 1
    has = ~np.isnan(close)
    # which months the archive really had: share of planned kline and funding files that were not empty (404)
    share = {}
    for kind, folder, name in (("klines", kd, "{s}-1d-{m}.zip"), ("funding", fd, "{s}-fundingRate-{m}.zip")):
        tot, ok = defaultdict(int), defaultdict(int)
        for s, m, *_ in plan:
            tot[m] += 1
            f = folder / name.format(s=s, m=m)
            ok[m] += int(f.exists() and f.stat().st_size > 0)
        share[kind] = {m: ok[m] / tot[m] for m in sorted(tot)}
    good = [m for m in share["klines"] if share["klines"][m] >= 0.9 and share["funding"].get(m, 0) >= 0.9]
    info = json.loads((HERE / "perp_plan_counts.json").read_text())
    info["file_share_by_month"] = share
    info["last_month_with_klines_and_funding"] = max(good)
    (HERE / "perp_plan_counts.json").write_text(json.dumps(info, indent=1))
    np.savez_compressed(derived() / "perp.npz", close=close, qvol=qvol, has=has, fund=fund, nfund=nfund)
    (derived() / "perp_symbols.json").write_text(json.dumps({b: sorted(v) for b, v in chosen.items()}))
    print("perp coins", int((has.sum(0) > 0).sum()), "perp candles", int(has.sum()), "funding events", int(nfund.sum()))


if __name__ == "__main__":
    {"panel": cmd_panel, "checks": cmd_checks, "universe": cmd_universe, "perplist": cmd_perplist,
     "perps": cmd_perps}[sys.argv[1]]()
