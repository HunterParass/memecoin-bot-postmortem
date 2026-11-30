"""Data checks before any return (prices and timestamps only; PLAN.md section 1). Writes checks.json.

Usage: python -I checks.py
"""
import json
import os
import sys
from collections import Counter

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script dir
from common import COINS, HERE, N_BAR, T0, raw_dir, read_zip_csv, to_ms

STEP = pd.Timedelta(minutes=30)


def series_checks(z):
    close, opn = z["close"], z["open"]
    have = np.isfinite(close)
    first = int(np.argmax(have))
    t = T0 + pd.to_timedelta(np.arange(N_BAR) * 30, unit="min")
    miss = ~have
    miss[:first] = False
    yr = t.year.to_numpy()
    per_year = {int(y): int(miss[yr == y].sum()) for y in np.unique(yr[first:])}
    # longest run of missing bars
    runs, cur, best, best_at = [], 0, 0, None
    for i in np.flatnonzero(miss):
        cur = cur + 1 if runs and runs[-1] == i - 1 else 1
        runs.append(i)
        if cur > best:
            best, best_at = cur, i - cur + 1
    prev = pd.Series(close).shift(1).to_numpy()
    jump = np.abs(opn / prev - 1)
    big = np.isfinite(jump) & (jump > 0.02)
    return {
        "first_bar": str(t[first]), "bars": int(have.sum()), "missing_by_year": per_year,
        "longest_gap_bars": best, "longest_gap_start": str(t[best_at]) if best_at is not None else None,
        "open_vs_prev_close_over_2pct": int(big.sum()),
        "open_jumps_at": [str(x) for x in t[big][:10]],
    }


def funding_checks(sym):
    d = raw_dir("funding")
    times = []
    for f in sorted(d.glob(f"{sym}-fundingRate-*.zip")):
        df = read_zip_csv(f, names=["calc_time", "funding_interval_hours", "last_funding_rate"])
        times.append(to_ms(df.iloc[:, 0]))
    ms = np.sort(np.concatenate(times))
    ts = pd.to_datetime(ms, unit="ms")
    hm = Counter(f"{h:02d}:{m:02d}" for h, m in zip(ts.hour, ts.minute))
    off = (ms % 1_800_000)  # ms past the last half-hour boundary
    inside = ts[(off > 60_000) & (off < 1_800_000 - 60_000)]
    # inside a momentum window: 23:30-24:00 UTC, or 15:30-16:00 New York time (strictly inside, > 60 s)
    utc_win = ts[(ts.hour == 23) & (ts.minute >= 30) & (off > 60_000)]
    ny = ts.tz_localize("UTC").tz_convert("America/New_York")
    ny_win = ts[(ny.hour == 15) & (ny.minute >= 30) & (off > 60_000)]
    gaps = np.diff(ms) / 3_600_000
    return {
        "settlements": int(len(ms)), "first": str(ts[0]), "last": str(ts[-1]),
        "clock_times_seen": dict(sorted(hm.items())),
        "intervals_hours_seen": {f"{k:g}": int(v) for k, v in Counter(np.round(gaps, 2)).most_common(8)},
        "not_on_a_half_hour_boundary": [str(x) for x in inside[:20]], "n_not_on_boundary": int(len(inside)),
        "inside_utc_momentum_window": int(len(utc_win)), "inside_us_momentum_window": int(len(ny_win)),
    }


def main():
    arr = raw_dir("arrays")
    out = {}
    for c in COINS:
        s = c + "USDT"
        zs = {k: np.load(arr / f"{s}_{k}.npz") for k in ("spot", "perp")}
        for k, z in zs.items():
            out[f"{s} {k}"] = series_checks(z)
            print(s, k, out[f"{s} {k}"]["first_bar"], out[f"{s} {k}"]["missing_by_year"],
                  out[f"{s} {k}"]["longest_gap_bars"], flush=True)
        a, b = zs["spot"]["close"], zs["perp"]["close"]
        g = np.abs(b / a - 1)
        ok = np.isfinite(g)
        out[f"{s} perp_vs_spot"] = {"bars_compared": int(ok.sum()), "over_2pct": int((g[ok] > 0.02).sum()),
                                    "median_gap_pct": float(np.median(g[ok]) * 100)}
        out[f"{s} funding"] = funding_checks(s)
        print(s, "funding", {k: v for k, v in out[f"{s} funding"].items() if k != "not_on_a_half_hour_boundary"})
    (HERE / "checks.json").write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
