"""Kalshi cross-check (PLAN.md section 9): calibration and the 5 fit-chosen variants on real bid and ask.

    python -I score_kalshi.py --candles S/kalshi/candles.jsonl --choice fit_choice.json --out results_kalshi.json

A market's anchor E is its close_time. An hour's quote is the last candle at or before it (Kalshi sends candles
only for some hours), if within --fresh hours; its mid is (bid + ask) / 2 when the ask is above the bid by at most
10 cents (a missing bid counts as 0). Buying YES pays the ask, NO pays 1 - bid; selling the reverse; Kalshi's taker
fee 0.07 x q x (1 - q) a contract on each trade, none at settlement. Aggregates only.
"""
import argparse
import json
import os
import sys
from collections import Counter
from datetime import datetime, timezone

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import score  # noqa: E402
from common import DAY, FIT_END, HOUR, STUDY_END, STUDY_START  # noqa: E402

KFEE = 0.07


def kts(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()


class KMarket:
    def __init__(self, rec, fresh):
        m = rec["meta"]
        self.id = m["ticker"]
        self.E = kts(m["close_time"])
        self.closed = self.E
        self.start = kts(m["open_time"])
        self.volume = float(m.get("volume_fp") or 0)
        self.cat = m["group"]
        self.win_yes = int(m["result"] == "yes")
        self.week = datetime.fromtimestamp(self.E, tz=timezone.utc).strftime("%G-%V")
        self.year = datetime.fromtimestamp(self.E, tz=timezone.utc).year
        self.fresh = fresh * HOUR
        t, bid, ask = [], [], []
        for row in sorted(rec["candles"], key=lambda r: r[0] or 0):
            ts_, b, a_ = row[0], row[1], row[2]
            if ts_ is None or a_ is None:
                continue
            b = float(b) if b is not None else 0.0
            a_ = float(a_)
            t.append(float(ts_))
            bid.append(b)
            ask.append(a_)
        self.t, self.bid, self.ask = np.array(t), np.array(bid), np.array(ask)

    def _i(self, t, fresh=True):
        i = np.searchsorted(self.t, t, side="right") - 1
        if i < 0 or (fresh and t - self.t[i] > self.fresh):
            return None
        return i

    def quote(self, t, fresh=True):
        i = self._i(t, fresh)
        if i is None:
            return None
        b, a_ = self.bid[i], self.ask[i]
        if not (0 <= b < a_ <= 1) or a_ - b > 0.10:
            return None
        return b, a_

    def trading(self, t):
        return len(self.t) > 0 and t >= self.t[0] and t >= self.start and t < self.closed - HOUR

    def price(self, t, fresh=None):
        q = self.quote(t)
        return None if q is None else (q[0] + q[1]) / 2

    def price_any(self, t):
        q = self.quote(t, fresh=False)
        return None if q is None else (q[0] + q[1]) / 2


def buyable(m, side, t):
    """Kalshi shows an ask of 1.00 when nobody sells YES and a bid of 0 when nobody buys it (so nobody sells NO
    below 1.00): no trade then. Added after the first Kalshi run, which had counted those as 0% bets."""
    b, a_ = m.quote(t)
    return a_ < 0.995 if side == 1 else b > 0.005


def ksettle(m, side, t, mid, mode, hold=None):
    b, a_ = m.quote(t)
    if mode == "gross":
        q, fee = mid, 0.0
    else:
        q = a_ if side == 1 else 1 - b
        fee = KFEE * q * (1 - q)
    cost = q + fee
    win = m.win_yes if side == 1 else 1 - m.win_yes
    if hold is not None:
        te = t + hold * HOUR
        if m.trading(te):
            qq = m.quote(te, fresh=False)
            if qq is not None:
                eb, ea = qq
                if mode == "gross":
                    out = (eb + ea) / 2 if side == 1 else 1 - (eb + ea) / 2
                else:
                    s = eb if side == 1 else 1 - ea
                    out = s - KFEE * s * (1 - s)
                return out / cost - 1, hold / 24.0
    return win / cost - 1, max(m.closed - t, HOUR) / DAY


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--candles", required=True)
    ap.add_argument("--choice", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--fresh", type=float, default=24)
    a = ap.parse_args()
    choice = json.load(open(a.choice))
    allv = {v["name"]: v for v in score.variants()}
    chosen = [allv[name] for _, name in sorted(choice.items())]
    markets = {"fit": [], "test": []}
    gaps = []
    for line in open(a.candles):
        rec = json.loads(line)
        m = KMarket(rec, a.fresh)
        if not len(m.t) or not (STUDY_START <= m.E < STUDY_END):
            continue
        gaps += list(np.diff(m.t) / HOUR)
        markets["fit" if m.E < FIT_END else "test"].append(m)
    res = {"fresh_hours": a.fresh, "candle_gap_hours_median": float(np.median(gaps)) if gaps else None,
           "candle_gap_hours_p90": float(np.percentile(gaps, 90)) if gaps else None, "periods": {}}
    for per, ms in markets.items():
        out = {"markets": len(ms), "by_category": Counter(m.cat for m in ms), "calibration": {}, "variants": [],
               "years": sorted({m.year for m in ms})}
        for h in (30, 7, 1):
            out["calibration"][f"{h}d"] = score.calibration(ms, h)
        spreads = []
        for m in ms:
            t = m.E - 7 * DAY
            if m.trading(t):
                q = m.quote(t)
                if q is not None:
                    spreads.append((min((q[0] + q[1]) / 2, 1 - (q[0] + q[1]) / 2), (q[1] - q[0]) / 2))
        bins = score.HS_PRICE
        out["half_spread_7d"] = {f"{bins[i]:.2f}-{bins[i + 1]:.2f}": [
            float(np.median([s for x, s in spreads if bins[i] <= x < bins[i + 1]]))
            if any(bins[i] <= x < bins[i + 1] for x, _ in spreads) else None,
            sum(1 for x, _ in spreads if bins[i] <= x < bins[i + 1])] for i in range(len(bins) - 1)}
        for v in chosen:
            bets = []
            for m in ms:
                s = score.signal(m, v)
                if s is None:
                    continue
                side, t, mid, hold = s
                if m.quote(t) is None or not buyable(m, side, t):
                    continue
                r, days = ksettle(m, side, t, mid, "net", hold)
                rg, _ = ksettle(m, side, t, mid, "gross", hold)
                bets.append({"r": r, "days": days, "r_gross": rg, "r_nofee": rg, "t": t, "week": m.week,
                             "cat": m.cat, "year": m.year, "mid": mid})
            s = score.summarize(bets)
            s.pop("nofee_mean", None)
            s.update(family=v["family"], name=v["name"])
            s["by_category"] = {c: score.summarize([b for b in bets if b["cat"] == c]) for c in score.CATS}
            out["variants"].append(s)
        res["periods"][per] = out
    json.dump(res, open(a.out, "w"), indent=1)
    print({p: res["periods"][p]["markets"] for p in res["periods"]})


if __name__ == "__main__":
    main()
