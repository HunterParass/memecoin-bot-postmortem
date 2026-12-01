"""Part H: resting bid and ask on the fixed set, filled only when trades print through (queue last), marked at
trade-confirmed prices, rewards modelled from today's pools and competition (PLAN sections 6-8).

Usage:
  python -I backtest.py --set set.csv --trades <trades folder> --live live_1_markets.json --tbill <bills csv>
         --period fit|test --out results_<period>.json [--sens optimistic|cfgstart|queuefirst]
Only the requested period's numbers are computed into the output (the simulation itself runs over the whole window,
because inventory carries over from one day to the next).
"""

import argparse
import csv
import datetime as dt
import json
import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import load  # noqa: E402

W0 = int(dt.datetime(2026, 11, 1, tzinfo=dt.timezone.utc).timestamp())
W1 = int(dt.datetime(2026, 12, 1, tzinfo=dt.timezone.utc).timestamp())
TEST0 = int(dt.datetime(2026, 11, 21, tzinfo=dt.timezone.utc).timestamp())
DAY = 86400
REF_WINDOW = 3600
REPOST = 60
CAP = 3
C_SCALE = 3.0
VARIANTS = {"V1": 0.25, "V2": 0.5, "V3": 0.75}
SEED = 20261201
N_BOOT = 10000
N_NULL = 1000


def score(v, s):
    return ((v - s) / v) ** 2 if 0 <= s < v else 0.0


def qmin(q1, q2, mid):
    if 0.10 <= mid <= 0.90:
        return max(min(q1, q2), max(q1, q2) / C_SCALE)
    return min(q1, q2)


def round_tick(x, tick, up):
    k = x / tick
    n = math.floor(k + 0.5) if not up else math.ceil(k - 0.5)
    return round(n * tick, 6)


def quotes(r, v, tick, frac):
    d = frac * v / 100.0
    bid = round_tick(r - d, tick, up=False)
    ask = round_tick(r + d, tick, up=True)
    if bid >= r:
        bid = round(bid - tick, 6)
    if ask <= r:
        ask = round(ask + tick, 6)
    return (bid if bid > 0 else None), (ask if ask < 1 else None)


def load_prints(path, token_yes):
    j = load(path)
    rows = j["trades"]
    out = []
    for x in reversed(rows):  # oldest first
        p = float(x["price"])
        s = float(x["size"])
        buy = x["side"] == "BUY"
        # the v2 feed leaves `asset` empty; `outcome_index` 0 is the first outcome (YES, tokens[0])
        is_yes = (x["asset"] == token_yes) if x.get("asset") else (x.get("outcome_index") == 0)
        if not is_yes:
            p = 1 - p
            buy = not buy
        out.append((int(x["timestamp"]), p, buy, s, x.get("transaction_hash")))
    out.sort(key=lambda z: z[0])
    start = W0
    if j.get("capped") and j.get("oldest"):
        start = (int(j["oldest"]) // DAY + 1) * DAY
        out = [z for z in out if z[0] >= start]
    return out, start, bool(j.get("capped"))


def simulate(m, prints, start, frac, q_o, rate, queue_first=False, reward_from=None, end=W1):
    """One market, one variant, over [start, end). Returns per-day records and the list of fills."""
    v, tick, S = m["v"], m["tick"], m["S"]
    days = list(range(start, end, DAY))
    nd = len(days)
    cash = 0.0
    x = 0.0
    lb = ls = None  # (ts, price) of the last taker buy / sell
    cool = {"bid": -1, "ask": -1}
    fills = []  # (day index, ts, side +1 buy / -1 sell, price, spread captured)
    rew_min = np.zeros(nd)  # sum of minute shares a day
    quoted_min = np.zeros(nd, dtype=int)
    rec_cash = np.zeros(nd)
    rec_x = np.zeros(nd)
    marks = np.full(nd, np.nan)
    spread_cap = np.zeros(nd)
    nfill = np.zeros(nd, dtype=int)
    day_prints = [[] for _ in range(nd)]

    def ref(t):
        if lb is None or ls is None or lb[0] < t - REF_WINDOW or ls[0] < t - REF_WINDOW:
            return None
        return (lb[1] + ls[1]) / 2

    def active(t, r):
        bid, ask = quotes(r, v, tick, frac)
        b_on = bid is not None and cool["bid"] <= t and x <= (CAP - 1) * S + 1e-9
        a_on = ask is not None and cool["ask"] <= t and x >= -(CAP - 1) * S - 1e-9
        return bid, ask, b_on, a_on

    gi = 0
    n = len(prints)
    minute = start
    while minute < end or gi < n:
        # process every print group strictly before the next minute mark
        while gi < n and (prints[gi][0] < minute or minute >= end):
            t = prints[gi][0]
            grp = []
            while gi < n and prints[gi][0] == t:
                grp.append(prints[gi])
                gi += 1
            di = (t - start) // DAY
            if di < 0 or di >= nd:
                for z in grp:
                    if z[2]:
                        lb = (z[0], z[1])
                    else:
                        ls = (z[0], z[1])
                continue
            r = ref(t)
            if r is not None:
                bid, ask, b_on, a_on = active(t, r)
                for (_, p, buy, _, tx) in grp:
                    if not buy and b_on and (p < bid - 1e-9 or (queue_first and p <= bid + 1e-9)):
                        cash -= S * bid
                        x += S
                        cool["bid"] = t + REPOST
                        b_on = False
                        fills.append((di, t, +1, bid))
                        spread_cap[di] += S * (r - bid)
                        nfill[di] += 1
                    elif buy and a_on and (p > ask + 1e-9 or (queue_first and p >= ask - 1e-9)):
                        cash += S * ask
                        x -= S
                        cool["ask"] = t + REPOST
                        a_on = False
                        fills.append((di, t, -1, ask))
                        spread_cap[di] += S * (ask - r)
                        nfill[di] += 1
            for z in grp:
                if z[2]:
                    lb = (z[0], z[1])
                else:
                    ls = (z[0], z[1])
                day_prints[di].append(z[1])
                marks[di] = z[1]
        # a day ends once every print before its last moment has been processed
        if minute > start and (minute - start) % DAY == 0:
            k = (minute - start) // DAY - 1
            rec_cash[k] = cash
            rec_x[k] = x
        if minute >= end:
            break
        # reward sample at this minute mark
        di = (minute - start) // DAY
        r = ref(minute)
        if r is not None:
            bid, ask, b_on, a_on = active(minute, r)
            sb = score(v, (r - bid) * 100) if b_on else 0.0
            sa = score(v, (ask - r) * 100) if a_on else 0.0
            qm = S * qmin(sb, sa, r)
            if qm > 0:
                quoted_min[di] += 1
                if q_o is not None and (reward_from is None or minute >= reward_from):
                    rew_min[di] += qm / (qm + q_o)
        minute += 60
    rec_cash[nd - 1] = cash  # the last (possibly partial) day
    rec_x[nd - 1] = x
    # marks: carry the previous day's last print
    last = np.nan
    for k in range(nd):
        if np.isnan(marks[k]):
            marks[k] = last
        last = marks[k]
    first = next((k for k in range(nd) if not np.isnan(marks[k])), None)
    if first is not None:
        marks[:first] = marks[first]
    else:
        marks[:] = 0.5  # no print at all: nothing was filled, the mark is irrelevant
    value = rec_cash + rec_x * marks
    pnl = np.diff(np.concatenate([[0.0], value]))
    reward = rate * rew_min / 1440.0
    return {"days": days, "pnl": pnl, "reward": reward, "spread": spread_cap, "nfill": nfill,
            "quoted_min": quoted_min, "marks": marks, "x": rec_x, "fills": fills, "day_prints": day_prints}


def null_draws(sim, S, rng, n_draws):
    """Random entry: each fill replaced by a coin-flip buy/sell of the same size at a random print of the same day,
    same inventory cap, same marks. Returns a (draws x days) array of trading P&L."""
    nd = len(sim["days"])
    cash = np.zeros(n_draws)
    x = np.zeros(n_draws)
    out_val = np.zeros((n_draws, nd))
    fills = sim["fills"]
    fi = 0
    marks = sim["marks"]
    for k in range(nd):
        pr = np.asarray(sim["day_prints"][k]) if sim["day_prints"][k] else None
        while fi < len(fills) and fills[fi][0] == k:
            if pr is not None:
                p = pr[rng.integers(0, len(pr), n_draws)]
                d = np.where(rng.random(n_draws) < 0.5, 1.0, -1.0)
                ok = np.abs(x + d * S) <= CAP * S + 1e-9
                cash -= np.where(ok, d * S * p, 0.0)
                x += np.where(ok, d * S, 0.0)
            fi += 1
        out_val[:, k] = cash + x * marks[k]
    return np.diff(np.concatenate([np.zeros((n_draws, 1)), out_val], axis=1), axis=1)


def load_tbill(path):
    rates = {}
    with open(path) as f:
        for r in csv.DictReader(f):
            try:
                d = dt.datetime.strptime(r["Date"], "%m/%d/%Y").date()
                rates[d] = float(r["13 WEEKS BANK DISCOUNT"]) / 100.0
            except (ValueError, KeyError):
                continue
    return rates


def tbill_day(rates, day_ts):
    d = dt.datetime.fromtimestamp(day_ts, dt.timezone.utc).date()
    ks = [k for k in rates if k <= d]
    return rates[max(ks)] if ks else float("nan")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--set", required=True)
    ap.add_argument("--trades", required=True)
    ap.add_argument("--live", required=True)
    ap.add_argument("--tbill", required=True)
    ap.add_argument("--period", choices=["fit", "test"], required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--sens", choices=["none", "optimistic", "cfgstart", "queuefirst", "allday"], default="none")
    ap.add_argument("--no-null", action="store_true")
    a = ap.parse_args()
    live = {r["condition_id"]: r for r in load(a.live)}
    rates_tb = load_tbill(a.tbill)
    with open(a.set) as f:
        mkts = list(csv.DictReader(f))
    rng = np.random.default_rng(SEED)
    res = {"period": a.period, "sens": a.sens, "variants": {}}
    per_market_info = []
    sims = {}
    for m in mkts:
        cid = m["condition_id"]
        path = os.path.join(a.trades, cid + ".json")
        if not os.path.exists(path):
            continue
        prints, start, capped = load_prints(path, m["token_yes"])
        lv = live.get(cid) or {}
        which = "q_optimistic" if a.sens == "optimistic" else "q_central"
        q_o = lv.get(which)
        mm = {"v": float(m["max_spread"]), "tick": float(m["tick"] or 0.01), "S": float(m["min_size"])}
        rf = None
        if a.sens == "cfgstart":
            rf = int(dt.datetime.fromisoformat(m["cfg_start"]).replace(tzinfo=dt.timezone.utc).timestamp())
        for vn, frac in VARIANTS.items():
            sim = simulate(mm, prints, start, frac, q_o, float(m["rate"]), queue_first=(a.sens == "queuefirst"),
                           reward_from=rf)
            if a.sens == "allday":
                # rewards as if the quote rested every minute at the share it had while trade-confirmed
                qm = sim["quoted_min"].astype(float)
                share = np.where(qm > 0, sim["reward"] * 1440.0 / np.maximum(qm, 1), np.nan)
                avg = np.nanmean(share) if np.isfinite(share).any() else 0.0
                sim["reward"] = np.where(qm > 0, share, avg)
            sims[(cid, vn)] = (sim, mm["S"])
        per_market_info.append({"condition_id": cid, "prints": len(prints), "start": start, "capped": capped,
                                "q_o_known": q_o is not None})
    res["markets"] = len(per_market_info)
    res["markets_capped"] = sum(1 for x in per_market_info if x["capped"])
    res["markets_without_competition_read"] = sum(1 for x in per_market_info if not x["q_o_known"])
    res["prints_total"] = sum(x["prints"] for x in per_market_info)
    for vn in VARIANTS:
        net, K, tb, tr, rw, sp, nf, qmin_ = [], [], [], [], [], [], [], []
        null_tot = np.zeros(N_NULL)
        for info in per_market_info:
            sim, S = sims[(info["condition_id"], vn)]
            days = np.array(sim["days"])
            sel = (days >= TEST0) if a.period == "test" else (days < TEST0)
            if not sel.any():
                continue
            for k in np.nonzero(sel)[0]:
                net.append(sim["pnl"][k] + sim["reward"][k])
                tr.append(sim["pnl"][k])
                rw.append(sim["reward"][k])
                sp.append(sim["spread"][k])
                nf.append(sim["nfill"][k])
                qmin_.append(sim["quoted_min"][k])
                K.append(4 * S)
                tb.append(tbill_day(rates_tb, int(days[k])) / 365.0)
            if not a.no_null:
                nd = null_draws(sim, S, rng, N_NULL)
                null_tot += nd[:, sel].sum(axis=1) + sim["reward"][sel].sum()
        net, K, tb = np.array(net), np.array(K), np.array(tb)
        R = net.sum() / K.sum()
        T = float((tb * K).sum() / K.sum())
        E = R - T
        idx = rng.integers(0, len(net), (N_BOOT, len(net)))
        Eb = net[idx].sum(axis=1) / K[idx].sum(axis=1) - T
        tot = float(net.sum())
        v = {"market_days": int(len(net)), "capital_sum": float(K.sum()), "net_total": tot,
             "trading_total": float(np.sum(tr)), "reward_total": float(np.sum(rw)),
             "spread_captured": float(np.sum(sp)),
             "adverse_and_inventory": float(np.sum(tr) - np.sum(sp)), "fills": int(np.sum(nf)),
             "fills_per_market_day": float(np.mean(nf)), "quoted_share_of_minutes": float(np.mean(qmin_) / 1440),
             "R_per_dollar_day": float(R), "T_per_dollar_day": T, "E_per_dollar_day": float(E),
             "E_a_year": float(E * 365), "R_a_year": float(R * 365),
             "E_90": [float(np.percentile(Eb, 5)), float(np.percentile(Eb, 95))],
             "P": float(np.mean(Eb <= 0)),
             "reward_per_dollar_day": float(np.sum(rw) / K.sum()),
             "trading_per_dollar_day": float(np.sum(tr) / K.sum())}
        if not a.no_null:
            v["null_mean_total"] = float(null_tot.mean())
            v["null_uncentred_position"] = float(np.mean(null_tot >= tot))
            v["null_90"] = [float(np.percentile(null_tot, 5)), float(np.percentile(null_tot, 95))]
        v["passes"] = bool(E > 0 and v["P"] < 0.05 / 3 and v.get("null_uncentred_position", 1) < 0.05 / 3)
        res["variants"][vn] = v
    with open(a.out, "w") as f:
        json.dump(res, f, indent=1)
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
