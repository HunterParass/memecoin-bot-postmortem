"""Experiments on the cached days (prep.py): walk the days in order, the record growing as outcomes become known.

Strategies (each returns qlab rows):
- filt: today's rule's buys (eligible, their real `ret`), kept or skipped on smart/dumb counts at decision_ts
- copy: a new entry when the k-th smart wallet has bought (at or after seen_ts), the bot's exit
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))
import qlab  # noqa: E402
import ct  # noqa: E402
from prep import Cached  # noqa: E402

G = qlab.G


def walk(days, tag="", fn=None):
    """Yields (Day, Record as of that day: all earlier days' events + this day's) for each day."""
    rec = ct.Record()
    for d in days:
        D = Cached(d, tag)
        rec.add(D.events)
        yield D, rec


def coin_features(D, rec, cls):
    """At each eligible buy's decision_ts: counts."""
    b = D.co[D.co.eligible].copy()
    dec = b[["mint", "decision_ts"]].rename(columns={"decision_ts": "T"})
    return b.merge(ct.counts_at(rec, D.buys(), dec, **cls).drop(columns=["T"]), on="mint", how="left")


def copy_entries(D, rec, cls, k=1, max_after_t60=1800.0, max_level=0.97, min_level=0.0, daytime=None,
                 stop_after_t60=3540.0, use_dumb=None):
    """The copy rule on one day: entries (mint, T, entry_px) for coins whose k-th distinct smart buyer bought."""
    st = ct.smart_times(rec, D.buys(), **cls)
    st = st[st.smart]
    if not len(st):
        return []
    out = []
    co1 = D.first
    for m, grp in st.groupby("mint", sort=False):
        if m not in co1.index:
            continue
        r = co1.loc[m]
        if not bool(r["standard"]) or not ct.isnum(r["seen_ts"]):
            continue
        ts = np.sort(grp["ts"].to_numpy(float))
        if len(ts) < k:
            continue
        T = max(ts[k - 1], float(r["seen_ts"]))
        if T > r["t60"] + max_after_t60:
            continue
        g = r["g"]
        if ct.isnum(g) and T + qlab.LATENCY_S >= g:
            continue
        qlab.check_entry(r, T)
        px_now = D.curve_px(m, T)
        if px_now is None or px_now > max_level * G or px_now < min_level * G:
            continue
        fill = D.curve_px(m, T + qlab.LATENCY_S)
        if fill is None:
            continue
        stop = r["t60"] + stop_after_t60
        e = D.exit(m, T + qlab.LATENCY_S, fill, stop_ts=stop)
        if e is None:
            continue
        out.append({"mint": m, "day": D.day, "entry_ts": T + qlab.LATENCY_S, "exit_ts": e[1], "ret": e[0],
                    "how": e[2], "lvl": px_now / G, "graduated": ct.isnum(g)})
    return out


def cap_positions(rows, k=None):
    """At most k open at once (entries in time order; a full book skips). Returns kept rows and the most open."""
    rows = sorted(rows, key=lambda r: r["entry_ts"])
    open_, kept, top = [], [], 0
    for r in rows:
        open_ = [x for x in open_ if x > r["entry_ts"]]
        if k is not None and len(open_) >= k:
            continue
        open_.append(r["exit_ts"])
        kept.append(r)
        top = max(top, len(open_))
    return kept, top


def emulated_baseline(D):
    """Today's rule's eligible buys priced by ct's exit (for an apples-to-apples look at copy's numbers)."""
    out = []
    for r in D.co[D.co.eligible].itertuples():
        e = D.exit(r.mint, r.entry_ts, r.entry_px)
        if e is not None:
            out.append({"mint": r.mint, "day": D.day, "entry_ts": r.entry_ts, "exit_ts": e[1], "ret": e[0]})
    return out
