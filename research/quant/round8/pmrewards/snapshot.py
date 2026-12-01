"""Part L: live order books of every reward market in the frame, competition inside the reward band, and the
upper bound for a $700 / $2,000 account.

Usage:
  python -I snapshot.py books   --frame <listing>/frame.json --out <empty scratch folder>
  python -I snapshot.py metrics --frame <listing>/frame.json --books <books folder> --out <repo>/live_<tag>.json
"""

import argparse
import heapq
import json
import math
import os
import statistics as st
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import CLOB, http, load, save  # noqa: E402

C_SCALE = 3.0
FRACS = (0.25, 0.5, 0.75)  # the three distances of PLAN section 7, as a share of the max spread
ACCOUNTS = (700, 2000)


def tokens_of(m):
    toks = m.get("tokens") or []
    return [t.get("token_id") for t in toks if t.get("token_id")]


def books(frame, out):
    os.makedirs(out, exist_ok=True)
    allt = []
    for m in frame:
        allt += tokens_of(m)
    got = {}
    t0 = time.time()
    for i in range(0, len(allt), 100):
        chunk = allt[i:i + 100]
        r = http(CLOB + "/books", body=[{"token_id": t} for t in chunk]) or []
        for b in r:
            got[b.get("asset_id")] = {"bids": b.get("bids"), "asks": b.get("asks"), "timestamp": b.get("timestamp"),
                                      "tick_size": b.get("tick_size"), "min_order_size": b.get("min_order_size")}
        if i % 2000 == 0:
            print("books", i, len(allt), round(time.time() - t0), flush=True)
    save(os.path.join(out, "books.json"), {"fetched_at": time.time(), "books": got})
    print("books saved", len(got), flush=True)


def levels(side):
    return [(float(x["price"]), float(x["size"])) for x in (side or [])]


def mirrored(yb, nb, tol=1e-9):
    """True when the YES book is the NO book seen from the other side."""
    a = sorted((round(p, 4), round(s, 2)) for p, s in levels(yb["bids"]))
    b = sorted((round(1 - p, 4), round(s, 2)) for p, s in levels(nb["asks"]))
    return a == b and len(a) > 0


def sides(m, bk, use_mirror):
    t = tokens_of(m)
    if len(t) < 2 or t[0] not in bk or t[1] not in bk:
        return None
    yb, nb = bk[t[0]], bk[t[1]]
    buy = levels(yb["bids"])
    sell = levels(yb["asks"])
    if not use_mirror:
        buy += [(1 - p, s) for p, s in levels(nb["asks"])]
        sell += [(1 - p, s) for p, s in levels(nb["bids"])]
    buy.sort(key=lambda x: -x[0])
    sell.sort(key=lambda x: x[0])
    return buy, sell


def adj_best(lv, need):
    cum = 0.0
    for p, s in lv:
        cum += s
        if cum >= need:
            return p
    return None


def score(v, s):
    """S(v, s) with v and s in cents."""
    return ((v - s) / v) ** 2 if 0 <= s < v else 0.0


def qmin(q1, q2, mid):
    if 0.10 <= mid <= 0.90:
        return max(min(q1, q2), max(q1, q2) / C_SCALE)
    return min(q1, q2)


def round_tick(x, tick, up):
    k = x / tick
    n = math.floor(k + 0.5) if not up else math.ceil(k - 0.5)
    return round(n * tick, 6)


def my_quote(mid, v, tick, frac):
    """Bid and ask at distance frac*v from mid, rounded to the tick as in PLAN section 6; per-share Q and capital."""
    d = frac * v / 100.0
    bid = round_tick(mid - d, tick, up=False)
    ask = round_tick(mid + d, tick, up=True)
    if bid >= mid:
        bid = round(bid - tick, 6)
    if ask <= mid:
        ask = round(ask + tick, 6)
    sb = score(v, (mid - bid) * 100) if bid > 0 else 0.0
    sa = score(v, (ask - mid) * 100) if ask < 1 else 0.0
    q = qmin(sb, sa, mid)
    cap = (bid if bid > 0 else 0) + (1 - ask if ask < 1 else 0)
    return q, cap, bid, ask


def market_metrics(m, bk, use_mirror):
    sd = sides(m, bk, use_mirror)
    if sd is None:
        return None
    buy, sell = sd
    ms = float(m.get("min_size") or 0)
    v = float(m.get("max_spread") or 0)
    tick = float(m.get("tick") or 0.01)
    bb = adj_best(buy, ms)
    ba = adj_best(sell, ms)
    out = {"condition_id": m["condition_id"], "rate": m["rate"], "min_size": ms, "v": v, "tick": tick,
           "raw_bid": buy[0][0] if buy else None, "raw_ask": sell[0][0] if sell else None,
           "adj_bid": bb, "adj_ask": ba}
    if bb is None or ba is None or v <= 0:
        out["thin"] = True
        return out
    mid = (bb + ba) / 2
    out["mid"] = mid
    out["thin"] = (ba - bb) * 100 > 2 * v
    q1 = q2 = q1o = q2o = 0.0
    dep = 0.0
    for p, s in buy:
        sc = score(v, (mid - p) * 100)
        if sc > 0:
            q1 += sc * s
            dep += p * s
            if s >= ms:
                q1o += sc * s
    for p, s in sell:
        sc = score(v, (p - mid) * 100)
        if sc > 0:
            q2 += sc * s
            dep += (1 - p) * s
            if s >= ms:
                q2o += sc * s
    out.update({"q1": q1, "q2": q2, "q_central": min(q1, q2), "q_optimistic": max(q1o, q2o) / C_SCALE,
                "band_depth_usd": dep, "raw_spread_c": (sell[0][0] - buy[0][0]) * 100 if buy and sell else None})
    for f in FRACS:
        q, cap, bid, ask = my_quote(mid, v, tick, f)
        out[f"q_ps_{f}"] = q
        out[f"cap_ps_{f}"] = cap
    return out


def allocate(rows, budget, frac, which):
    """Greedy: first unit = min size, then 10% steps, to the highest extra reward per extra dollar."""
    alloc = {}
    heap = []

    def reward(r, shares):
        qm = shares * r[f"q_ps_{frac}"]
        qo = r[which]
        return r["rate"] * qm / (qm + qo) if qm + qo > 0 else 0.0

    def push(i):
        r = rows[i]
        sh = alloc.get(i, 0.0)
        step = r["min_size"] if sh == 0 else 0.1 * r["min_size"]
        cost = step * r[f"cap_ps_{frac}"]
        if cost <= 0:
            return
        gain = reward(r, sh + step) - reward(r, sh)
        if gain > 0:
            heapq.heappush(heap, (-gain / cost, i, step, cost))

    for i, r in enumerate(rows):
        if r[f"q_ps_{frac}"] > 0 and r["min_size"] > 0:
            push(i)
    left = budget
    while heap:
        _, i, step, cost = heapq.heappop(heap)
        if cost > left:
            continue
        left -= cost
        alloc[i] = alloc.get(i, 0.0) + step
        push(i)
    total = sum(reward(rows[i], sh) for i, sh in alloc.items())
    used = budget - left
    per = sorted(((reward(rows[i], sh), rows[i]["condition_id"], sh) for i, sh in alloc.items()), reverse=True)
    return {"per_day": total if total >= 1 else 0.0, "per_day_before_1usd_rule": total, "used": used,
            "markets": len(alloc), "top5_share": sum(x[0] for x in per[:5]) / total if total else 0,
            "top": [{"condition_id": c, "shares": round(sh, 1), "per_day": round(rw, 3)} for rw, c, sh in per[:10]],
            "all": [{"condition_id": c, "shares": sh, "per_day": rw} for rw, c, sh in per]}


def metrics(frame, bpath, out):
    data = load(os.path.join(bpath, "books.json"))
    bk = data["books"]
    # mirror check on the first 20 markets with both books non-empty
    checks = []
    for m in frame:
        t = tokens_of(m)
        if len(t) >= 2 and t[0] in bk and t[1] in bk and bk[t[0]]["bids"] and bk[t[1]]["asks"]:
            checks.append(mirrored(bk[t[0]], bk[t[1]]))
        if len(checks) >= 20:
            break
    use_mirror = len(checks) > 0 and all(checks)
    print("mirror check", sum(checks), "of", len(checks), "-> use YES book alone:", use_mirror, flush=True)
    rows = []
    for m in frame:
        r = market_metrics(m, bk, use_mirror)
        if r is not None:
            rows.append(r)
    ok = [r for r in rows if not r["thin"]]
    res = {"fetched_at_utc": time.strftime("%Y-%m-%d %H:%M", time.gmtime(data["fetched_at"])),
           "mirror_checks": [sum(checks), len(checks)], "use_yes_book_only": use_mirror,
           "frame_markets": len(frame), "with_books": len(rows), "not_thin": len(ok),
           "pool_total_per_day": sum(m["rate"] for m in frame),
           "pool_not_thin_per_day": sum(r["rate"] for r in ok)}
    rates = sorted((m["rate"] for m in frame), reverse=True)
    tot = sum(rates)
    res["pool_top10_share"] = sum(rates[:10]) / tot
    res["pool_top50_share"] = sum(rates[:50]) / tot
    res["rate_percentiles"] = {q: rates[int(len(rates) * (1 - q / 100))] if rates else None for q in (50, 90, 99)}
    res["markets_rate_ge"] = {x: sum(1 for r in rates if r >= x) for x in (1, 10, 100, 1000)}
    sp = [r["raw_spread_c"] for r in ok if r.get("raw_spread_c") is not None]
    res["raw_spread_cents_median"] = st.median(sp) if sp else None
    res["band_depth_usd_median"] = st.median([r["band_depth_usd"] for r in ok]) if ok else None
    # reward per unit of others' score: dollars a day a share-equivalent of perfect quote would get if tiny
    ypq = sorted(r["rate"] / r["q_central"] for r in ok if r["q_central"] > 0)
    res["rate_per_q_central_median"] = st.median(ypq) if ypq else None
    res["upper_bound"] = {}
    for which in ("q_central", "q_optimistic"):
        for f in FRACS:
            for budget in ACCOUNTS:
                a = allocate(ok, budget, f, which)
                a.pop("all")
                res["upper_bound"][f"{which}|{f}|{budget}"] = a
    # sensitivity: thin markets in (their midpoint is not trusted)
    thin_in = [r for r in rows if r.get("mid") is not None and "q1" in r]
    for budget in ACCOUNTS:
        a = allocate(thin_in, budget, 0.5, "q_central")
        a.pop("all")
        res["upper_bound"][f"q_central|0.5|{budget}|thin_in"] = a
    save(out, res)
    per = os.path.splitext(out)[0] + "_markets.json"
    save(per, rows)
    print(json.dumps({k: v for k, v in res.items() if k != "upper_bound"}, indent=1))
    for k, v in res["upper_bound"].items():
        print(k, round(v["per_day"], 2), "used", round(v["used"]), "markets", v["markets"],
              "top5", round(v["top5_share"], 2))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["books", "metrics"])
    ap.add_argument("--frame", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--books")
    a = ap.parse_args()
    frame = load(a.frame)
    if a.cmd == "books":
        books(frame, a.out)
    else:
        metrics(frame, a.books, a.out)


if __name__ == "__main__":
    main()
