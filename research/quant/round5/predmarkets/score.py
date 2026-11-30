"""Score the study (PLAN.md sections 4-8) on one period: calibration tables and the 18 rule variants.

    python -I score.py --period fit  --sample S/sample.csv --hist S/hist/history.jsonl --spreads S/snap/spreads.json \
        --universe S/universe.json --out research/quant/round5/predmarkets/results_fit.json
    python -I score.py --period test ... --choice research/quant/round5/predmarkets/fit_choice.json \
        --out research/quant/round5/predmarkets/results_test.json

The fit run also writes fit_choice.json (each family's variant with the smallest fit P, >= 30 bets). The test run
must be given that file and is meant to run once. Output holds counts and aggregates only, no per-market rows.
"""
import argparse
import csv
import json
import os
import random
import sys
from collections import defaultdict
from datetime import datetime, timezone

import numpy as np
from scipy.stats import beta

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import DAY, HOUR, SEED  # noqa: E402

BUCKETS = [0, .05, .10, .20, .30, .40, .50, .60, .70, .80, .90, .95, 1.0000001]
HS_PRICE = [0, .02, .05, .10, .20, .35, .5000001]
HS_VOL = [0, 1e5, 1e6, float("inf")]
CATS = ["politics", "sports", "crypto", "other"]
ENTRY_BINS = [(0, .10), (.10, .50), (.50, .90), (.90, .95), (.95, .98), (.98, 1.0001)]
NBOOT = 10000
K = 18
BAR = 0.05 / K


def variants():
    v = []
    for h in (7, 1):
        for lev in (0.90, 0.95):
            v.append(dict(family=1, name=f"favourite >= {lev:.2f} at E-{h}d", kind="fav", h=h, lev=lev))
    for h in (30, 7):
        v.append(dict(family=2, name=f"against YES <= 0.05 at E-{h}d", kind="long", h=h, lev=0.05))
    for h in (7, 2):
        for x in (0.10, 0.20):
            v.append(dict(family=3, name=f"drift >= {x * 100:.0f} pts at E-{h}d", kind="drift", h=h, x=x))
    for j in (0.20, 0.30):
        for hold in (6, 24):
            v.append(dict(family=4, name=f"fade jump >= {j * 100:.0f} pts, sell after {hold}h", kind="jump",
                          j=j, hold=hold))
    for c in CATS:
        v.append(dict(family=5, name=f"favourite >= 0.90 at E-7d, {c}", kind="fav", h=7, lev=0.90, cat=c))
    assert len(v) == K
    return v


class Market:
    def __init__(self, row, hist, drop_half=False):
        self.id = row["id"]
        self.E = float(row["E"])
        self.closed = float(row["closed"])
        self.start = float(row["start"]) if row["start"] else None
        self.volume = float(row["volume"])
        self.cat = row["category"]
        self.fee = float(row["fee_rate"])
        self.win_yes = int(row["win_yes"])
        self.week = datetime.fromtimestamp(self.E, tz=timezone.utc).strftime("%G-%V")
        self.year = datetime.fromtimestamp(self.E, tz=timezone.utc).year
        pts = sorted({(int(t), min(max(float(p), 0.0), 1.0)) for t, p in (hist.get("A") or []) + (hist.get("B") or [])})
        if drop_half:  # sensitivity: a mid of exactly 0.500 is usually an empty book's midpoint, not a price
            pts = [x for x in pts if abs(x[1] - 0.5) > 1e-9]
        self.t = np.array([x[0] for x in pts], dtype=float)
        self.p = np.array([x[1] for x in pts], dtype=float)

    def trading(self, t):
        if not len(self.t) or t < self.t[0] or t >= self.closed - HOUR:
            return False
        return self.start is None or t >= self.start

    def price(self, t, fresh=3 * HOUR):
        i = np.searchsorted(self.t, t, side="right") - 1
        if i < 0 or t - self.t[i] > fresh:
            return None
        return float(self.p[i])

    def price_any(self, t):
        i = np.searchsorted(self.t, t, side="right") - 1
        return float(self.p[i]) if i >= 0 else None


class Costs:
    def __init__(self, spreads):
        cells = defaultdict(list)
        price_only = defaultdict(list)
        for m in spreads["markets"]:
            bid, ask = m["bid"], m["ask"]
            if not (0 < bid < ask < 1):
                continue
            mid = (bid + ask) / 2
            pb = self.pbin(min(mid, 1 - mid))
            vb = self.vbin(float(m.get("volume") or 0))
            cells[(pb, vb)].append((ask - bid) / 2)
            price_only[pb].append((ask - bid) / 2)
        self.table = {}
        self.counts = {}
        for pb in range(len(HS_PRICE) - 1):
            for vb in range(len(HS_VOL) - 1):
                xs = cells.get((pb, vb), [])
                base = price_only.get(pb, [])
                use = xs if len(xs) >= 20 else base
                self.table[(pb, vb)] = float(np.median(use)) if use else 0.01
                self.counts[(pb, vb)] = len(xs)

    @staticmethod
    def pbin(x):
        return min(int(np.searchsorted(HS_PRICE, x, side="right")) - 1, len(HS_PRICE) - 2)

    @staticmethod
    def vbin(v):
        return min(int(np.searchsorted(HS_VOL, v, side="right")) - 1, len(HS_VOL) - 2)

    def half(self, mid, volume):
        return self.table[(self.pbin(min(mid, 1 - mid)), self.vbin(volume))]


def buy(m, side_mid, costs, mode):
    """Price paid a share and fee a share for buying at mid side_mid. mode: net, nofee, gross."""
    if mode == "gross":
        return side_mid, 0.0
    q = min(side_mid + costs.half(side_mid, m.volume), 0.999)
    fee = 0.0 if mode == "nofee" else m.fee * q * (1 - q)
    return q, fee


def sell(m, side_mid, costs, mode):
    if mode == "gross":
        return side_mid
    q = max(side_mid - costs.half(side_mid, m.volume), 0.001)
    fee = 0.0 if mode == "nofee" else m.fee * q * (1 - q)
    return q - fee


def settle(m, side, t_entry, side_mid, costs, mode, hold=None):
    """Net return and days locked for buying `side` (1 = YES, 0 = NO) at t_entry; hold hours or to resolution."""
    q, fee = buy(m, side_mid, costs, mode)
    cost = q + fee
    win = m.win_yes if side == 1 else 1 - m.win_yes
    if hold is not None:
        t_exit = t_entry + hold * HOUR
        if m.trading(t_exit):
            p = m.price_any(t_exit)
            mid = p if side == 1 else 1 - p
            return sell(m, mid, costs, mode) / cost - 1, hold / 24.0
    return win / cost - 1, max(m.closed - t_entry, HOUR) / DAY


def signal(m, v):
    """The rule's bet on market m: (side, entry time, side mid, hold hours) or None."""
    k = v["kind"]
    if v.get("cat") and m.cat != v["cat"]:
        return None
    if k in ("fav", "long"):
        t = m.E - v["h"] * DAY
        if not m.trading(t):
            return None
        p = m.price(t)
        if p is None:
            return None
        if k == "fav":
            side = 1 if p >= 0.5 else 0
            mid = p if side else 1 - p
            return (side, t, mid, None) if mid >= v["lev"] else None
        return (0, t, 1 - p, None) if p <= v["lev"] else None
    if k == "drift":
        t = m.E - v["h"] * DAY
        if not m.trading(t):
            return None
        p, p0 = m.price(t), m.price(t - 7 * DAY)
        if p is None or p0 is None:
            return None
        d = p - p0
        if d >= v["x"]:
            side, mid = 1, p
        elif d <= -v["x"]:
            side, mid = 0, 1 - p
        else:
            return None
        return (side, t, mid, None) if 0.10 <= mid <= 0.90 else None
    if k == "jump":
        g = m.E - 14 * DAY + 6 * HOUR
        while g <= m.E - DAY:
            if m.trading(g):
                p = m.price(g)
                if p is not None and 0.10 <= p <= 0.90:
                    past = [m.price(g - h * HOUR) for h in range(1, 7)]
                    past = [x for x in past if x is not None]
                    if past:
                        side = None
                        if p - min(past) >= v["j"]:
                            side = 0
                        elif max(past) - p >= v["j"]:
                            side = 1
                        if side is not None:
                            te = g + HOUR
                            if not m.trading(te):
                                return None
                            pe = m.price(te)
                            if pe is None:
                                return None
                            return (side, te, pe if side else 1 - pe, v["hold"])
            g += HOUR
        return None
    raise ValueError(k)


def null_hours(m, rng, n=20):
    """20 random hours in [E - 14 d, E - 1 d] when market m traded with a price (amended null, PLAN.md 11)."""
    hours = []
    g = m.E - 14 * DAY
    while g <= m.E - DAY:
        if m.trading(g) and m.price(g) is not None:
            hours.append(g)
        g += HOUR
    return rng.choices(hours, k=n) if hours else []


def null_bet(m, v, u, rng):
    """The rule's entry at random hour u, deciding the side only from what is known at u.

    Families 1, 2, 5: the same price filter at u. Families 3, 4: a coin-flip side whose price is 0.10-0.90 at u,
    held like the rule. Returns (side, mid, hold) or None."""
    if v.get("cat") and m.cat != v["cat"]:
        return None
    p = m.price(u)
    k = v["kind"]
    if k == "fav":
        side = 1 if p >= 0.5 else 0
        mid = p if side else 1 - p
        return (side, mid, None) if mid >= v["lev"] else None
    if k == "long":
        return (0, 1 - p, None) if p <= v["lev"] else None
    side = rng.randint(0, 1)
    mid = p if side else 1 - p
    if not 0.10 <= mid <= 0.90:
        return None
    return side, mid, (v["hold"] if k == "jump" else None)


def boot(values, weeks, nboot=NBOOT, seed=SEED, denom=None):
    """Week-cluster bootstrap of mean(values) (or sum(values)/sum(denom)): (P(stat <= 0), 5th, 95th)."""
    values = np.asarray(values, dtype=float)
    keys = sorted(set(weeks))
    idx = {k: i for i, k in enumerate(keys)}
    w = np.array([idx[x] for x in weeks])
    C = len(keys)
    s = np.bincount(w, weights=values, minlength=C)
    d = np.bincount(w, weights=np.asarray(denom, dtype=float), minlength=C) if denom is not None else \
        np.bincount(w, minlength=C).astype(float)
    rng = np.random.default_rng(seed)
    stats = np.empty(nboot)
    for b0 in range(0, nboot, 1000):
        draw = rng.integers(0, C, size=(min(1000, nboot - b0), C))
        stats[b0:b0 + len(draw)] = s[draw].sum(1) / np.maximum(d[draw].sum(1), 1e-12)
    return float((stats <= 0).mean()), float(np.percentile(stats, 5)), float(np.percentile(stats, 95))


def boot_diff(a_r, a_w, b_r, b_w, nboot=NBOOT, seed=SEED):
    """Week-cluster bootstrap of mean(a) - mean(b), weeks resampled jointly: (5th, 95th)."""
    keys = sorted(set(a_w) | set(b_w))
    idx = {k: i for i, k in enumerate(keys)}
    C = len(keys)

    def sums(r, w):
        wi = np.array([idx[x] for x in w])
        return np.bincount(wi, weights=np.asarray(r, float), minlength=C), np.bincount(wi, minlength=C).astype(float)

    sa, na = sums(a_r, a_w)
    sb, nb = sums(b_r, b_w)
    rng = np.random.default_rng(seed)
    stats = np.empty(nboot)
    for b0 in range(0, nboot, 1000):
        d = rng.integers(0, C, size=(min(1000, nboot - b0), C))
        stats[b0:b0 + len(d)] = sa[d].sum(1) / np.maximum(na[d].sum(1), 1) - sb[d].sum(1) / np.maximum(nb[d].sum(1), 1)
    return float(np.percentile(stats, 5)), float(np.percentile(stats, 95))


def summarize(bets, nulls=None):
    if not bets:
        return {"bets": 0}
    r = np.array([b["r"] for b in bets])
    days = np.array([b["days"] for b in bets])
    weeks = [b["week"] for b in bets]
    P, lo, hi = boot(r, weeks)
    _, alo, ahi = boot(r * 365, weeks, denom=days)
    order = np.argsort([b["t"] for b in bets], kind="stable")
    streak = best = 0
    for i in order:
        streak = streak + 1 if r[i] < 0 else 0
        best = max(best, streak)
    wins = r[r > 0]
    out = {"bets": int(len(r)), "mean": float(r.mean()), "lo": lo, "hi": hi, "median": float(np.median(r)),
           "P": P, "win_rate": float((r > 0).mean()), "days_mean": float(days.mean()),
           "per_year": float(365 * r.sum() / days.sum()), "per_year_lo": alo, "per_year_hi": ahi,
           "worst_streak": int(best), "worst_loss": float(r.min()),
           "avg_win": float(wins.mean()) if len(wins) else None,
           "wins_erased_by_worst": float(-r.min() / wins.mean()) if len(wins) and r.min() < 0 else None,
           "gross_mean": float(np.mean([b["r_gross"] for b in bets])),
           "nofee_mean": float(np.mean([b["r_nofee"] for b in bets])),
           "entry_price_mean": float(np.mean([b["mid"] for b in bets])),
           "weeks": len(set(weeks))}
    if all("cost" in b for b in bets):
        # added after the fit run, descriptive: a bootstrap can't see a loss the sample never had, so for bets
        # held to resolution set the share lost (with an exact 95% upper bound) beside the share that breaks even
        lost = int((r <= -0.999).sum())
        out.update(lost=lost, lost_upper95=float(beta.ppf(0.95, lost + 1, len(r) - lost)),
                   breakeven_loss_rate=float(1 - np.mean([b["cost"] for b in bets])))
    if nulls:
        nr = np.array([b["r"] for b in nulls])
        nd = np.array([b["days"] for b in nulls])
        dlo, dhi = boot_diff(r, weeks, nr, [b["week"] for b in nulls])
        out.update(null_bets=int(len(nr)), null_mean=float(nr.mean()), null_per_year=float(365 * nr.sum() / nd.sum()),
                   minus_null=float(r.mean() - nr.mean()), minus_null_lo=dlo, minus_null_hi=dhi)
    return out


def calibration(markets, h):
    rows = []
    for m in markets:
        t = m.E - h * DAY
        if not m.trading(t):
            continue
        p = m.price(t)
        if p is None:
            continue
        rows.append((p, m.win_yes, m.week, m.cat))
    out = {"markets": len(rows)}
    if not rows:
        return out
    ps = np.array([x[0] for x in rows])
    ys = np.array([x[1] for x in rows])
    out["brier"] = float(np.mean((ps - ys) ** 2))
    tab = []
    for lo_, hi_ in zip(BUCKETS[:-1], BUCKETS[1:]):
        sel = [i for i, x in enumerate(rows) if lo_ <= x[0] < hi_]
        if not sel:
            tab.append({"bucket": [lo_, min(hi_, 1.0)], "n": 0})
            continue
        gap = ys[sel] - ps[sel]
        P, glo, ghi = boot(gap, [rows[i][2] for i in sel], nboot=2000)
        tab.append({"bucket": [lo_, min(hi_, 1.0)], "n": len(sel), "price": float(ps[sel].mean()),
                    "share_yes": float(ys[sel].mean()), "gap": float(gap.mean()), "gap_lo": glo, "gap_hi": ghi})
    out["table"] = tab
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--period", choices=["fit", "test"], required=True)
    ap.add_argument("--sample", required=True)
    ap.add_argument("--hist", required=True)
    ap.add_argument("--spreads", required=True)
    ap.add_argument("--universe", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--choice", help="fit_choice.json (required for --period test)")
    ap.add_argument("--drop-half", action="store_true",
                    help="sensitivity (added after the fit run): treat mids of exactly 0.500 as missing")
    a = ap.parse_args()
    if a.period == "test" and not a.choice:
        raise SystemExit("the test run needs --choice from the fit run")
    rows = {r["id"]: r for r in csv.DictReader(open(a.sample)) if r["period"] == a.period}
    markets = []
    for line in open(a.hist):
        h = json.loads(line)
        if h["id"] in rows:
            m = Market(rows[h["id"]], h, a.drop_half)
            if len(m.t):
                markets.append(m)
    costs = Costs(json.load(open(a.spreads)))
    universe = json.load(open(a.universe))
    sample_by_month = defaultdict(int)
    for r in rows.values():
        sample_by_month[r["month"]] += 1
    months = sorted(sample_by_month)
    scale = {mo: universe["by_month"].get(mo, 0) / sample_by_month[mo] for mo in months}
    res = {"period": a.period, "markets_in_sample": len(rows), "markets_with_history": len(markets),
           "months": [months[0], months[-1]] if months else None,
           "by_category": {c: sum(1 for m in markets if m.cat == c) for c in CATS},
           "half_spread_table": {f"{HS_PRICE[pb]:.2f}-{HS_PRICE[pb + 1]:.2f} vol{vb}": [costs.table[(pb, vb)],
                                                                                        costs.counts[(pb, vb)]]
                                 for pb in range(len(HS_PRICE) - 1) for vb in range(len(HS_VOL) - 1)},
           "calibration": {}, "calibration_by_category_7d": {}, "variants": []}
    for h in (30, 7, 1):
        res["calibration"][f"{h}d"] = calibration(markets, h)
    for c in CATS:
        res["calibration_by_category_7d"][c] = calibration([m for m in markets if m.cat == c], 7)
    month_of = {m.id: rows[m.id]["month"] for m in markets}
    rng = random.Random(SEED)
    hours = {m.id: null_hours(m, rng) for m in markets}
    for v in variants():
        bets, nulls = [], []
        for m in markets:
            s = signal(m, v)
            if s is not None:
                side, t, mid, hold = s
                r, days = settle(m, side, t, mid, costs, "net", hold)
                q, fee = buy(m, mid, costs, "net")
                rg, _ = settle(m, side, t, mid, costs, "gross", hold)
                rn, _ = settle(m, side, t, mid, costs, "nofee", hold)
                bets.append({"r": r, "days": days, "r_gross": rg, "r_nofee": rn, "t": t, "week": m.week,
                             "cost": q + fee, "cat": m.cat, "year": m.year, "mid": mid, "month": month_of[m.id]})
            vr = random.Random(f"{SEED}-{v['name']}-{m.id}")
            for u in hours[m.id]:
                nb = null_bet(m, v, u, vr)
                if nb is not None:
                    r, days = settle(m, nb[0], u, nb[1], costs, "net", nb[2])
                    nulls.append({"r": r, "days": days, "week": m.week})
        s = summarize(bets, nulls)
        s.update(family=v["family"], name=v["name"])
        s["by_category"] = {c: summarize([b for b in bets if b["cat"] == c], False) for c in CATS}
        s["by_year"] = {str(y): summarize([b for b in bets if b["year"] == y], False)
                        for y in sorted({b["year"] for b in bets})}
        # added after the plan, descriptive only: where in the price range the result comes from
        s["by_entry_price"] = {f"{lo_:.2f}-{hi_:.2f}": summarize([b for b in bets if lo_ <= b["mid"] < hi_], False)
                               for lo_, hi_ in ENTRY_BINS}
        per_month = defaultdict(float)
        for b in bets:
            per_month[b["month"]] += scale.get(b["month"], 1.0)
        s["universe_bets_per_month"] = float(sum(per_month.values()) / max(len(months), 1))
        res["variants"].append(s)
        print(f"{v['name']:<45} bets {s['bets']:>5}", flush=True)
    if a.period == "fit" and not a.drop_half:
        choice = {}
        for fam in range(1, 6):
            cands = [s for s in res["variants"] if s["family"] == fam and s["bets"] >= 30]
            if cands:
                best = min(cands, key=lambda s: (s["P"], -s["per_year"]))
                choice[str(fam)] = best["name"]
        res["choice"] = choice
        json.dump(choice, open(os.path.join(os.path.dirname(a.out), "fit_choice.json"), "w"), indent=1)
    elif a.period == "test":
        choice = json.load(open(a.choice))
        res["choice"] = choice
        verdict = {}
        for fam, name in choice.items():
            s = next(x for x in res["variants"] if x["name"] == name)
            verdict[fam] = {"name": name, "holds": bool(s["bets"] >= 30 and s["mean"] > 0 and s["P"] < BAR),
                            "P": s["P"], "mean": s["mean"], "bets": s["bets"]}
        res["verdict"] = verdict
    res["bar"] = BAR
    json.dump(res, open(a.out, "w"), indent=1)


if __name__ == "__main__":
    main()
