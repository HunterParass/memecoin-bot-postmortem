"""copy-trade's frozen finalists (BRIEF.md section 5). Each fn(lab, day) returns the day's trades.

Both are FILTERS on today's rule: they keep or skip the rule's eligible buys (their real `ret`) by who had bought
the coin by decision_ts, judged by each buyer's wallet record.

How they stay honest on any day, through qlab alone:
- The wallet record is rebuilt from qlab, day by day in order: every data day before `day` (lab.all_days()), then
  `day` itself. A (wallet, coin) counts in the record only once the coin's outcome was known (known_ts < the
  decision): g+900 s if it graduated within 2 h, else t60+2 h. See ct.py.
- The skip cut is a quantile of the same feature over the eligible buys of the previous 3 days that had wallet data:
  nothing from `day` or later, nothing fitted. The thresholds below are frozen (RESULTS.md).
- Buyers counted only from curve buys with ts <= decision_ts.
- A day without wallet data (the laptop's upload holds only some days): the signal is absent, the rule's buys are
  kept as they are (the baseline that day).

Positions: a filter only removes buys, so it never holds more than the rule itself.
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import ct  # noqa: E402

CLS = dict(nmin=10, smart_mlr=0.1, dumb_mlr=-0.5)   # "known" = 10+ settled coins; "smart" = mean log ratio > 0.1
REF_DAYS = 3

_S = {"rec": ct.Record(), "done": [], "feat": {}, "lab": None}


def _has_wallets(lab, d):
    return any((lab.DATA / "wallets").glob(f"day_{d}.parquet")) or any((lab.DATA / "wallets").glob(f"day_{d}_p*.parquet"))


def _features(lab, D, rec):
    b = D.co[D.co.eligible]
    if not len(b):
        return b.assign(nbuy=0, smart=0, known=0, kh=0.0, sh=0.0)
    dec = b[["mint", "decision_ts"]].rename(columns={"decision_ts": "T"})
    f = b.merge(ct.counts_at(rec, D.buys(), dec, **CLS).drop(columns=["T"]), on="mint", how="left")
    f["kh"] = f["known"] / f["nbuy"].clip(lower=1)
    f["sh"] = f["smart"] / f["nbuy"].clip(lower=1)
    return f


def _advance(lab, day):
    """Process every data day up to and including `day`, in order (the record and each day's features)."""
    if _S["lab"] is not lab:
        _S.update(rec=ct.Record(), done=[], feat={}, lab=lab)
    todo = [d for d in lab.all_days() if d <= day and d not in _S["done"]]
    if _S["done"] and todo and todo[0] < _S["done"][-1]:          # asked out of order: start again
        _S.update(rec=ct.Record(), done=[], feat={})
        todo = [d for d in lab.all_days() if d <= day]
    for d in todo:
        if not _has_wallets(lab, d):
            _S["done"].append(d)
            continue
        D = ct.Day(lab, d)
        ev = D.events
        if len(ev):
            ev = ev[["wallet", "known_ts", "ratio", "pnl_sol", "grad2h"]].copy()
            ev["ratio"] = ev["ratio"].astype(float)
            ev["pnl_sol"] = ev["pnl_sol"].astype(float)
            ev["grad2h"] = ev["grad2h"].astype(bool)
        # this day's features see the record before the day plus its own settled coins (known_ts < decision)
        rec = ct.Record(_S["rec"].ev)
        rec.add(ev)
        _S["feat"][d] = _features(lab, D, rec)
        _S["rec"] = rec
        _S["done"].append(d)
        del D


def _filter(lab, day, feat, q):
    _advance(lab, day)
    b = lab.day_coins(day)
    b = b[b["eligible"]]
    if day not in _S["feat"]:                                     # no wallet data that day: the rule as it is
        keep = b
    else:
        ref_days = [d for d in sorted(_S["feat"]) if d < day][-REF_DAYS:]
        if len(ref_days) < REF_DAYS:
            keep = b
        else:
            ref = np.concatenate([_S["feat"][d][feat].to_numpy(float) for d in ref_days])
            cut = float(np.quantile(ref, q)) if len(ref) else -np.inf
            f = _S["feat"][day]
            keep = f[f[feat].to_numpy(float) >= cut]
    return [{"mint": r.mint, "day": day, "entry_ts": float(r.entry_ts), "exit_ts": float(r.exit_ts),
             "ret": float(r.ret), "size": 1.0} for r in keep.itertuples()]


def known_share_q25(lab, day):
    """Skip the rule's buy when the share of its buyers (by decision_ts) with 10+ settled coins on record is under
    the 25th percentile of the last 3 wallet-days' buys: coins bought mostly by wallets with no history."""
    return _filter(lab, day, "kh", 0.25)


def smart_share_q50(lab, day):
    """Skip the rule's buy when the share of its buyers that are smart (10+ settled coins, mean log P&L ratio over
    0.1) is under the median of the last 3 wallet-days' buys."""
    return _filter(lab, day, "sh", 0.50)


FINALISTS = {"known_share_q25": known_share_q25, "smart_share_q50": smart_share_q50}
