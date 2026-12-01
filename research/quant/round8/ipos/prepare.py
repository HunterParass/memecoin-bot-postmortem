"""Build the price panel: SPY's trading days from Jan 2009 x every downloaded symbol (split-adjusted closes).

Usage: python -I prepare.py   -> <scratch>/work/panel.npz and data checks in prep_checks.json (no returns here)

Rules from the plan: a stock missing on a day keeps its last close; a single-day move of more than 10x up or down
ends the earlier part of that series (prices before it are dropped). Moves above +-50% are listed for inspection.
"""
import csv
import glob
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script's folder
from common import HERE, dump_json, raw  # noqa: E402

START = 20090102


def main():
    spy = np.load(raw("charts", "SPY.npz"))
    cal = spy["date"][spy["date"] >= START]
    T = len(cal)
    files = sorted(glob.glob(raw("charts", "*.npz")))
    syms = [os.path.basename(f)[:-4] for f in files]
    N = len(syms)
    close = np.full((T, N), np.nan, dtype=np.float32)
    first = np.zeros(N, dtype=np.int32)
    last = np.zeros(N, dtype=np.int32)
    open1 = np.full(N, np.nan)  # the open on the series' first day (day 1 for an IPO)
    stitched, big, spikes, kept10x = [], [], [], []
    # amendment 7: in the matched IPOs' own series a 10x day is kept as real (trial failures, pump-and-dump
    # collapses, squeezes); the cut rule stays for the seasoned pool
    ipo_syms = {r["msym"] for r in csv.DictReader(open(os.path.join(HERE, "matched.csv"))) if r["match"] == "matched"}
    off_cal = 0
    for j, f in enumerate(files):
        z = np.load(f)
        d, c, o, v = z["date"], z["close"], z["open"], z["volume"]
        # amendment 7: days with no shares traded carry placeholder prices (often stale or wild): dropped, so the
        # last traded close is carried instead
        ok = np.isfinite(c) & (c > 0) & (v > 0)
        d, c, o = d[ok], c[ok], o[ok]
        if len(d) == 0:
            continue
        # a lone 10x spike that reverts the next day is a bad print: that day is dropped
        while True:
            r = c[1:] / c[:-1]
            jump = np.abs(np.log(r)) > np.log(10)
            spike = np.where(jump[:-1] & (np.abs(np.log(r[1:])) > np.log(5)) & (np.sign(np.log(r[:-1])) !=
                                                                             np.sign(np.log(r[1:]))))[0]
            if not len(spike):
                break
            k = spike[0] + 1
            spikes.append([syms[j], int(d[k])])
            d, c, o = np.delete(d, k), np.delete(c, k), np.delete(o, k)
        r = c[1:] / c[:-1]
        cut = np.where((r > 10) | (r < 0.1))[0]
        if len(cut) and syms[j] in ipo_syms:
            kept10x.append([syms[j], int(d[cut[-1]]), int(d[cut[-1] + 1])])
        elif len(cut):
            k = cut[-1] + 1
            stitched.append([syms[j], int(d[k - 1]), int(d[k])])
            d, c, o = d[k:], c[k:], o[k:]
        r = c[1:] / c[:-1]
        for i in np.where((r > 1.5) | (r < 0.5))[0]:
            big.append([syms[j], int(d[i + 1]), round(float(r[i] - 1), 3)])
        first[j], last[j] = d[0], d[-1]
        open1[j] = o[0]
        idx = np.searchsorted(cal, d)
        hit = (idx < T) & (cal[np.minimum(idx, T - 1)] == d)
        off_cal += int((~hit & (d >= START)).sum())
        col = np.full(T, np.nan, dtype=np.float32)
        col[idx[hit]] = c[hit]
        # carry the last close forward from the first day in the panel to the end
        v = np.isfinite(col)
        if v.any():
            pos = np.where(v, np.arange(T), 0)
            np.maximum.accumulate(pos, out=pos)
            filled = col[pos]
            filled[: np.argmax(v)] = np.nan
            close[:, j] = filled
    os.makedirs(raw("work"), exist_ok=True)
    np.savez(raw("work", "panel.npz"), close=close, cal=cal, syms=np.array(syms), first=first, last=last,
             open1=open1)
    chk = {"days": T, "first_day": int(cal[0]), "last_day": int(cal[-1]), "symbols": N,
           "stitched_10x": stitched, "spikes_dropped": spikes, "ipo_10x_kept": kept10x, "moves_over_50pct": len(big),
           "moves_over_50pct_sample": big[:60],
           "closes_on_days_spy_did_not_trade": off_cal}
    dump_json(chk, os.path.join(HERE, "prep_checks.json"))
    print({k: v for k, v in chk.items() if not isinstance(v, list)}, "stitched", len(stitched))


if __name__ == "__main__":
    main()
