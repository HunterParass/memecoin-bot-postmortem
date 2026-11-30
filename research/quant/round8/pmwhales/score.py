"""Score the copied bets for one period (PLAN.md sections 4-8). Run on the fit period first, then once on the test.

    python -I score.py --work <build folder> --markets <markets.jsonl> --prices <prices.jsonl> \
        --pnl <pnl.jsonl> --tbill <DTB3.csv> --period fit|test [--null-prices <null_prices.jsonl>]

Writes results_<period>.json and TABLES_<period>.md next to this script; on the fit period also fit_choice.json
(T5's category). The test run refuses to start without fit_choice.json.
"""
import argparse
import csv
import json
import os
import random
import sys
import time
from collections import defaultdict

import numpy as np
from scipy.stats import spearmanr

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)  # -I drops the script's folder; ours is trusted
import common  # noqa: E402
from fetch_prices import ts as iso_ts  # noqa: E402
from select_wallets import load_pnl, value_at  # noqa: E402

DELAYS = {"1m": 60, "1h": 3600}
B = 10000
DATA_END = common.utc(2026, 11, 30)  # when the market file was read (about); unresolved money counts locked to here


def mid_after(pts, target, slack=600):
    for t, p in pts:
        if t >= target:
            return (t, p) if t <= target + slack else None
    return None


def mid_before(pts, target):
    best = None
    for t, p in pts:
        if t <= target:
            best = (t, p)
        else:
            break
    return best


def market_info(m):
    toks = json.loads(m["clobTokenIds"]) if m.get("clobTokenIds") else []
    try:
        prices = [float(x) for x in json.loads(m["outcomePrices"])]
    except (TypeError, ValueError):
        prices = None
    return toks, prices


def build_copies(rows, mk, prices, period):
    """One record per (signal, delay): prices, payouts, costs and returns; void reasons counted."""
    pts_by = {}
    for line in prices:
        pts_by[line["key"]] = sorted(line["pts"])
    out, void = [], defaultdict(int)
    for r in rows:
        if r["period"] != period:
            continue
        m = mk.get(r["condition_id"])
        if m is None:
            void["no market record"] += 1
            continue
        toks, pr = market_info(m)
        if r["token_id"] not in toks or pr is None or len(pr) != 2 or len(toks) != 2:
            void["not a two-outcome market"] += 1
            continue
        j = toks.index(r["token_id"])
        tags = m.get("tags") or []
        rate = common.fee_rate(tags, m.get("question"))
        cat = common.category(tags)
        vol = float(m.get("volumeNum") or 0)
        closed = bool(m.get("closed"))
        ct = iso_ts(m.get("closedTime"))
        if closed:
            pay = [round(p) if abs(p - round(p)) <= 0.01 else p for p in pr]
            exit_t = ct or DATA_END
        else:
            pay = None
            exit_t = DATA_END
        pts = pts_by.get(f"{r['token_id']}|{r['t']}")
        t = int(r["t"])
        if pts is None:
            void["no price request"] += 1
            continue
        pre = mid_before(pts, t - 60)
        for dname, dsec in DELAYS.items():
            base = {"set": r["set"], "D": int(r["D"]), "wallet": r["wallet"], "cond": r["condition_id"],
                    "token": r["token_id"], "t": t, "delay": dname, "cat": cat, "rate": rate, "vol": vol,
                    "whale_price": float(r["whale_price"]), "whale_usd": float(r["whale_usd"]),
                    "resolved": closed}
            if closed and ct and ct <= t + dsec:
                void[f"{dname}: market closed before the copy"] += 1
                continue
            q = mid_after(pts, t + dsec)
            if q is None:
                void[f"{dname}: no price within 10 minutes"] += 1
                continue
            mid = q[1]
            if mid < 0.02 or mid > 0.98:
                void[f"{dname}: mid outside 0.02-0.98"] += 1
                continue
            if closed:
                payout, payout_o = pay[j], pay[1 - j]
            else:  # valued at today's price, less the half-spread and the fee of selling
                now = pr[j]
                payout = max(now - common.half_spread(now, vol), 0) * (1 - rate * (1 - now))
                now_o = pr[1 - j]
                payout_o = max(now_o - common.half_spread(now_o, vol), 0) * (1 - rate * (1 - now_o))
            rec = dict(base, mid=mid, pre_mid=pre[1] if pre else None, payout=payout, payout_o=payout_o,
                       lock_days=max(exit_t - (t + dsec), 3600) / common.DAY,
                       entry=t + dsec, exit=exit_t)
            rec["net"] = common.net_return(payout, mid, rate, vol)
            rec["net_o"] = common.net_return(payout_o, 1 - mid, rate, vol)
            rec["gross"] = payout / mid - 1
            rec["nofee"] = common.net_return(payout, mid, rate, vol, fees=False)
            rec["spread2"] = common.net_return(payout, mid, rate, vol, spread_mult=2.0)
            rec["whale_gross"] = (payout / rec["whale_price"] - 1) if rec["whale_price"] > 0 else None
            out.append(rec)
    return out, dict(void)


def week(t):
    return int((t - 345600) // (7 * common.DAY))  # weeks starting Monday 00:00 UTC


def boot(vals, weeks, rng, b=B):
    """Centred week-block bootstrap P (mean <= 0 under H0) and a 90% interval of the mean."""
    vals = np.asarray(vals, float)
    if len(vals) < 2:
        return None, (None, None)
    obs = vals.mean()
    uw, inv = np.unique(weeks, return_inverse=True)
    s = np.bincount(inv, weights=vals)
    n = np.bincount(inv)
    s0 = np.bincount(inv, weights=vals - obs)
    k = len(uw)
    idx = rng.integers(0, k, size=(b, k))
    ns = n[idx].sum(1)
    means = s[idx].sum(1) / ns
    means0 = s0[idx].sum(1) / ns
    p = float(((means0 >= obs).sum() + 1) / (b + 1))
    return p, (float(np.percentile(means, 5)), float(np.percentile(means, 95)))


def side_null(recs, rng, b=B):
    """Random-side null: flip every copy in a market to the other outcome with probability 1/2."""
    if not recs:
        return None, None
    cond = [r["cond"] for r in recs]
    uc, inv = np.unique(cond, return_inverse=True)
    net = np.array([r["net"] for r in recs])
    delta = np.bincount(inv, weights=np.array([r["net_o"] - r["net"] for r in recs]), minlength=len(uc))
    n, obs = len(net), net.mean()
    draws = []
    for start in range(0, b, 1000):
        f = rng.integers(0, 2, size=(min(1000, b - start), len(uc)))
        draws.append((net.sum() + f @ delta) / n)
    draws = np.concatenate(draws)
    return float(draws.mean()), float((draws >= obs - 1e-12).mean())


def tbill_rate(path):
    """Daily 3-month T-bill rates (percent a year) by UTC day number."""
    out = {}
    for row in csv.reader(open(path)):
        try:
            d = int(time.mktime(time.strptime(row[0], "%Y-%m-%d")) // common.DAY)
            out[d] = float(row[1])
        except (ValueError, IndexError):
            continue
    return out


def tbill_over(tb, a, b):
    days = [d for d in range(int(a // common.DAY), int(b // common.DAY) + 1) if d in tb]
    return float(np.mean([tb[d] for d in days])) / 100 if days else None


def summarise(recs, rng, tb, with_null=True):
    if not recs:
        return {"n": 0}
    net = np.array([r["net"] for r in recs])
    wk = np.array([week(r["t"]) for r in recs])
    p, ci = boot(net, wk, rng)
    lock = np.array([r["lock_days"] for r in recs])
    out = {"n": len(recs), "markets": len({r["cond"] for r in recs}), "wallets": len({r["wallet"] for r in recs}),
           "weeks": len(set(wk.tolist())), "net": float(net.mean()), "ci90": ci, "p": p,
           "median": float(np.median(net)), "won": float(np.mean([r["payout"] > 0.5 for r in recs])),
           "gross": float(np.mean([r["gross"] for r in recs])), "nofee": float(np.mean([r["nofee"] for r in recs])),
           "spread2": float(np.mean([r["spread2"] for r in recs])),
           "lock_days": float(np.median(lock)), "mean_lock_days": float(lock.mean()),
           "per_dollar_year": float(net.sum() / (lock / 365).sum()),
           "unresolved": int(sum(not r["resolved"] for r in recs)),
           "avg_mid": float(np.mean([r["mid"] for r in recs]))}
    wg = [r["whale_gross"] for r in recs if r["whale_gross"] is not None]
    out["whale_gross"] = float(np.mean(wg)) if wg else None
    out["tbill"] = tbill_over(tb, min(r["entry"] for r in recs), max(r["exit"] for r in recs)) if tb else None
    if with_null:
        out["null_mean"], out["null_pos"] = side_null(recs, rng)
        d = np.array([(r["net"] - r["net_o"]) / 2 for r in recs])
        out["vs_null_p"], out["vs_null_ci90"] = boot(d, wk, rng)
        out["vs_null"] = float(d.mean())
    return out


def account(recs, start=2000.0, stake=40.0):
    """Put `stake` into each copy in time order while cash allows; money comes back at the exit."""
    cash, events, taken, skipped = start, [], 0, 0
    pending = []
    for r in sorted(recs, key=lambda x: x["entry"]):
        pending.sort()
        while pending and pending[0][0] <= r["entry"]:
            cash += pending.pop(0)[1]
        if cash < stake:
            skipped += 1
            continue
        cash -= stake
        taken += 1
        pending.append((r["exit"], stake * (1 + r["net"])))
        events.append(start - cash)
    final = cash + sum(v for _, v in pending)
    return {"start": start, "stake": stake, "copies": taken, "skipped": skipped, "end": round(final, 2),
            "pnl": round(final - start, 2), "max_locked": round(max(events) if events else 0, 2)}


def persistence(work, pnl, period):
    sel = json.load(open(os.path.join(work, "selections.json")))
    pools = json.load(open(os.path.join(work, "pools.json")))
    rows = []
    for d in common.SELECTION_DATES:
        g = time.gmtime(d)
        y, m = (g.tm_year, g.tm_mon + 3) if g.tm_mon <= 9 else (g.tm_year + 1, g.tm_mon - 9)
        e = common.utc(y, m)  # three months after D
        if common.period(d) != period:
            continue
        limit = common.TEST_START if period == "fit" else DATA_END
        if e > limit:
            continue
        before, after = {}, {}
        for w in pools[str(d)]:
            s = pnl.get(w)
            if s is None:
                continue
            a0, a1 = value_at(s, d - 2 * common.DAY, 1), value_at(s, e - 2 * common.DAY, 1)
            v0, v1 = value_at(s, d - 2 * common.DAY, 3), value_at(s, e - 2 * common.DAY, 3)
            if a0 is None or a1 is None:
                continue
            before[w], after[w] = a0, (a1 - a0, (v1 or 0) - (v0 or 0))
        ws = list(before)
        if len(ws) < 50:
            continue
        x = np.array([before[w] for w in ws])
        y = np.array([after[w][0] for w in ws])
        rho = spearmanr(x, y).correlation
        rank_next = {w: k for k, w in enumerate(sorted(ws, key=lambda w: -after[w][0]))}
        top_a = [w for w, *_ in sel[str(d)]["A"] if w in after]
        top_b = [r[0] for r in sel[str(d)]["B"] if r[0] in after]
        rows.append({
            "D": d, "pool": len(ws), "spearman": float(rho),
            "A_in_next_top20": float(np.mean([rank_next[w] < 20 for w in top_a])) if top_a else None,
            "A_in_next_top100": float(np.mean([rank_next[w] < 100 for w in top_a])) if top_a else None,
            "A_next_positive": float(np.mean([after[w][0] > 0 for w in top_a])) if top_a else None,
            "A_next_profit_median": float(np.median([after[w][0] for w in top_a])) if top_a else None,
            "B_next_positive": float(np.mean([after[w][0] > 0 for w in top_b])) if top_b else None,
            "B_next_per_dollar": float(sum(after[w][0] for w in top_b) / max(sum(after[w][1] for w in top_b), 1))
            if top_b else None,
            "pool_next_positive": float(np.mean(y > 0)), "pool_next_profit_median": float(np.median(y)),
            "chance_top20": 20 / len(ws), "chance_top100": 100 / len(ws)})
    return rows


def pct(x, nd=1):
    return "-" if x is None else f"{100 * x:+.{nd}f}%"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", required=True)
    ap.add_argument("--markets", required=True)
    ap.add_argument("--prices", required=True)
    ap.add_argument("--pnl", required=True)
    ap.add_argument("--tbill")
    ap.add_argument("--null-prices")
    ap.add_argument("--period", choices=("fit", "test"), required=True)
    a = ap.parse_args()
    choice_fn = os.path.join(HERE, "fit_choice.json")
    if a.period == "test" and not os.path.exists(choice_fn):
        sys.exit("score the fit period first (fit_choice.json is missing)")
    rng = np.random.default_rng(common.SEED)
    rows = list(csv.DictReader(open(os.path.join(a.work, "signals.csv"))))
    mk = {m["conditionId"]: m for m in map(json.loads, open(a.markets))}
    copies, void = build_copies(rows, mk, map(json.loads, open(a.prices)), a.period)
    tb = tbill_rate(a.tbill) if a.tbill else {}
    res = {"period": a.period, "void": void, "signals": defaultdict(int)}
    for r in rows:
        if r["period"] == a.period:
            res["signals"][r["set"]] += 1

    def pick(st, delay, cat=None):
        return [c for c in copies if c["set"] == st and c["delay"] == delay and (cat is None or c["cat"] == cat)]

    if a.period == "fit":
        s = {c: summarise(pick("A", "1m", c), rng, tb, with_null=False)["net"] for c in ("sports", "nonsports")}
        t5 = "sports" if s["sports"] >= s["nonsports"] else "nonsports"
        json.dump({"T5_category": t5, "fit_net_by_category": s}, open(choice_fn, "w"), indent=1)
    t5 = json.load(open(choice_fn))["T5_category"]
    tests = {"T1": ("A", "1m", None), "T2": ("A", "1h", None), "T3": ("B", "1m", None), "T4": ("AL", "1m", None),
             "T5": ("A", "1m", t5)}
    res["tests"] = {k: summarise(pick(*v), rng, tb) for k, v in tests.items()}
    res["T5_category"] = t5
    other = "nonsports" if t5 == "sports" else "sports"
    res["shown"] = {f"A 1m {other}": summarise(pick("A", "1m", other), rng, tb),
                    "B 1h": summarise(pick("B", "1h"), rng, tb), "AL 1h": summarise(pick("AL", "1h"), rng, tb),
                    f"A 1h {t5}": summarise(pick("A", "1h", t5), rng, tb),
                    f"A 1h {other}": summarise(pick("A", "1h", other), rng, tb)}
    for k, v in res["tests"].items():
        v["passes"] = bool(v.get("n", 0) >= 100 and v["net"] > 0 and v["p"] < 0.01 and v["null_pos"] < 0.01)
    # edge decay on the same copies: whale's own price, 1 minute, 1 hour (gross, no costs)
    decay = {}
    for st in ("A", "B", "AL"):
        both = defaultdict(dict)
        for c in copies:
            if c["set"] == st:
                both[(c["wallet"], c["token"], c["t"])][c["delay"]] = c
        pairs = [v for v in both.values() if len(v) == 2 and v["1m"]["whale_gross"] is not None]
        if pairs:
            decay[st] = {"n": len(pairs), "whale": float(np.mean([v["1m"]["whale_gross"] for v in pairs])),
                         "1m": float(np.mean([v["1m"]["gross"] for v in pairs])),
                         "1h": float(np.mean([v["1h"]["gross"] for v in pairs])),
                         "whale_price": float(np.mean([v["1m"]["whale_price"] for v in pairs])),
                         "mid_1m": float(np.mean([v["1m"]["mid"] for v in pairs])),
                         "mid_1h": float(np.mean([v["1h"]["mid"] for v in pairs])),
                         "pre_mid": float(np.mean([v["1m"]["pre_mid"] for v in pairs if v["1m"]["pre_mid"]])),
                         "net_1m": float(np.mean([v["1m"]["net"] for v in pairs])),
                         "net_1h": float(np.mean([v["1h"]["net"] for v in pairs]))}
    res["decay"] = decay
    # the wallets with the most copies (set A, 1 minute)
    byw = defaultdict(list)
    for c in pick("A", "1m"):
        byw[c["wallet"]].append(c)
    res["top_wallets"] = [{"wallet": common.short(w), "n": len(v), "net": float(np.mean([c["net"] for c in v])),
                           "gross": float(np.mean([c["gross"] for c in v])),
                           "whale_gross": float(np.mean([c["whale_gross"] for c in v if c["whale_gross"] is not None])),
                           "won": float(np.mean([c["payout"] > 0.5 for c in v]))}
                          for w, v in sorted(byw.items(), key=lambda kv: -len(kv[1]))[:10]]
    # by year, by price group (set A, 1 minute)
    res["by_year"] = {}
    for c in pick("A", "1m"):
        res["by_year"].setdefault(time.gmtime(c["t"]).tm_year, []).append(c["net"])
    res["by_year"] = {y: {"n": len(v), "net": float(np.mean(v))} for y, v in sorted(res["by_year"].items())}
    groups = [(0.02, 0.2), (0.2, 0.4), (0.4, 0.6), (0.6, 0.8), (0.8, 0.98)]
    res["by_price"] = {}
    for lo, hi in groups:
        v = [c for c in pick("A", "1m") if lo <= c["mid"] < hi or (hi == 0.98 and c["mid"] == 0.98)]
        res["by_price"][f"{lo:.2f}-{hi:.2f}"] = {"n": len(v), "net": float(np.mean([c["net"] for c in v])) if v
                                                  else None, "won": float(np.mean([c["payout"] > 0.5 for c in v]))
                                                  if v else None, "avg_mid": float(np.mean([c["mid"] for c in v]))
                                                  if v else None}
    # capacity and a small account
    for k, (st, dl, cat) in tests.items():
        recs = pick(st, dl, cat)
        if recs:
            months = len({time.strftime("%Y-%m", time.gmtime(r["t"])) for r in recs})
            res["tests"][k]["per_month"] = len(recs) / max(months, 1)
            res["tests"][k]["account_2000"] = account(recs, 2000.0, 40.0)
            res["tests"][k]["account_700"] = account(recs, 700.0, 14.0)
    # random-time null (test period only)
    if a.null_prices and a.period == "test":
        nl = {x["key"]: x for x in map(json.loads, open(a.null_prices))}
        rt = defaultdict(list)
        for r in rows:
            if r["period"] != "test":
                continue
            key = f"{r['set']}|{r['wallet']}|{r['token_id']}|{r['t']}"
            x, m = nl.get(key), mk.get(r["condition_id"])
            if x is None or m is None:
                continue
            toks, pr = market_info(m)
            if r["token_id"] not in toks or pr is None or len(pr) != 2:
                continue
            q = mid_after(sorted(x["pts"]), x["t"])
            if q is None or not 0.02 <= q[1] <= 0.98:
                continue
            j = toks.index(r["token_id"])
            flip = random.Random(f"{common.SEED}|side|{key}").random() < 0.5
            jj, mid = (1 - j, 1 - q[1]) if flip else (j, q[1])
            tags = m.get("tags") or []
            rate, vol = common.fee_rate(tags, m.get("question")), float(m.get("volumeNum") or 0)
            if m.get("closed"):
                payout = round(pr[jj]) if abs(pr[jj] - round(pr[jj])) <= 0.01 else pr[jj]
            else:
                now = pr[jj]
                payout = max(now - common.half_spread(now, vol), 0) * (1 - rate * (1 - now))
            rt[r["set"]].append(common.net_return(payout, mid, rate, vol))
        res["random_time"] = {k: {"n": len(v), "net": float(np.mean(v))} for k, v in rt.items()}
    res["persistence"] = persistence(a.work, load_pnl(a.pnl), a.period)
    res["signals"] = dict(res["signals"])
    json.dump(res, open(os.path.join(HERE, f"results_{a.period}.json"), "w"), indent=1, default=float)
    write_tables(res, a.period)


def write_tables(res, period):
    L = [f"# Tables, {period} period", ""]
    L += ["Signals by set: " + ", ".join(f"{k} {v}" for k, v in res["signals"].items()),
          "", "Void copies (counted, not scored): " + ", ".join(f"{k}: {v}" for k, v in sorted(res["void"].items())),
          "", f"T5's category (chosen on the fit period): {res['T5_category']}", ""]
    L += ["## The five tests (net return a copy, after half-spread and fee, held to resolution)", "",
          "| Test | Copies | Markets | Wallets | Weeks | Net a copy (90%) | P | Random side | Uncentred pos. | "
          "Copy - null | Won | Gross | No fee | 2x spread | Days locked (median) | A year on locked $ | T-bill | "
          "Passes |", "|" + "---|" * 18]
    for k, v in list(res["tests"].items()) + list(res["shown"].items()):
        if not v.get("n"):
            L.append(f"| {k} | 0 |" + " - |" * 16)
            continue
        L.append(f"| {k} | {v['n']} | {v['markets']} | {v['wallets']} | {v['weeks']} | {pct(v['net'])} "
                 f"({pct(v['ci90'][0])} to {pct(v['ci90'][1])}) | {v['p']:.4f} | {pct(v.get('null_mean'))} | "
                 f"{v.get('null_pos', float('nan')):.4f} | {pct(v.get('vs_null'))} | {100 * v['won']:.0f}% | "
                 f"{pct(v['gross'])} | {pct(v['nofee'])} | {pct(v['spread2'])} | {v['lock_days']:.1f} | "
                 f"{pct(v['per_dollar_year'], 0)} | {pct(v['tbill'])} | {v.get('passes', '-')} |")
    L += ["", "## How much of the edge is left (same copies; gross, no costs)", "",
          "| Set | Copies | At the whale's price | At 1 minute | At 1 hour | Whale's price | Mid before | Mid 1m | "
          "Mid 1h | Net 1m | Net 1h |", "|" + "---|" * 11]
    for k, v in res["decay"].items():
        L.append(f"| {k} | {v['n']} | {pct(v['whale'])} | {pct(v['1m'])} | {pct(v['1h'])} | {v['whale_price']:.3f} | "
                 f"{v['pre_mid']:.3f} | {v['mid_1m']:.3f} | {v['mid_1h']:.3f} | {pct(v['net_1m'])} | "
                 f"{pct(v['net_1h'])} |")
    L += ["", "## Wallets with the most copies (set A, 1 minute)", "",
          "| Wallet | Copies | Net | Gross | At the whale's price | Won |", "|---|---|---|---|---|---|"]
    for v in res["top_wallets"]:
        L.append(f"| {v['wallet']} | {v['n']} | {pct(v['net'])} | {pct(v['gross'])} | {pct(v['whale_gross'])} | "
                 f"{100 * v['won']:.0f}% |")
    L += ["", "## Set A, 1 minute, by year and by price", ""]
    L += [f"- {y}: {v['n']} copies, net {pct(v['net'])}" for y, v in res["by_year"].items()]
    L += ["", "| Mid at copy | Copies | Avg mid | Won | Net |", "|---|---|---|---|---|"]
    for g, v in res["by_price"].items():
        if v["n"]:
            L.append(f"| {g} | {v['n']} | {v['avg_mid']:.3f} | {100 * v['won']:.0f}% | {pct(v['net'])} |")
    L += ["", "## Capacity and a small account", "",
          "| Test | Copies a month | $2,000 at $40 a copy: P&L (copies, skipped, most locked) | "
          "$700 at $14: P&L |", "|---|---|---|---|"]
    for k, v in res["tests"].items():
        if v.get("account_2000"):
            x, y = v["account_2000"], v["account_700"]
            L.append(f"| {k} | {v['per_month']:.0f} | ${x['pnl']:+,.0f} ({x['copies']}, {x['skipped']}, "
                     f"${x['max_locked']:,.0f}) | ${y['pnl']:+,.0f} |")
    if res.get("random_time"):
        L += ["", "## Random side at a random time in the same markets (test period, shown only)", ""]
        L += [f"- set {k}: {v['n']} bets, net {pct(v['net'])} a bet" for k, v in res["random_time"].items()]
    L += ["", "## Persistence: do top wallets stay top? (next 3 months' realised profit, within the pool)", "",
          "| D | Pool | Spearman (profit to D vs next 3 months) | Top 20 still top 20 | chance | Top 20 in top "
          "100 | chance | Top 20 positive next | pool positive | Top 20 median next $ | pool median next $ | "
          "Rule B positive next | Rule B next profit per $ |", "|" + "---|" * 13]
    for v in res["persistence"]:
        L.append(f"| {time.strftime('%Y-%m', time.gmtime(v['D']))} | {v['pool']} | {v['spearman']:+.2f} | "
                 f"{pct(v['A_in_next_top20'], 0)} | {pct(v['chance_top20'], 0)} | {pct(v['A_in_next_top100'], 0)} | "
                 f"{pct(v['chance_top100'], 0)} | {pct(v['A_next_positive'], 0)} | {pct(v['pool_next_positive'], 0)} "
                 f"| {v['A_next_profit_median']:,.0f} | {v['pool_next_profit_median']:,.0f} | "
                 f"{pct(v['B_next_positive'], 0)} | {pct(v['B_next_per_dollar'], 2)} |")
    open(os.path.join(HERE, f"TABLES_{period}.md"), "w").write("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
