"""x-entry's fixed waits re-run with x-audit's own code: buy at the look + 5 j s (the curve's last trade by that scan
+ 2 s; none if the curve completed first: missed, counted 0), sell by x-audit's own hybrid (agent-timed sale, the 2 h
stop from the fill), paired with the look's own buy (j = 0) on the same coins. Also: the bought coins' lift over all
(the filter round's measure, since a wait misses the coins that complete during it), and the gain by group."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import xa_bar as B  # noqa: E402
import xa_sim as S  # noqa: E402

L, lab = S.L, S.lab


def entry_at(c, d):
    """(fill price, fill time) of a buy decided at d, or None when the curve completed first."""
    t = d + S.LAT
    if c["g"] is not None and t >= c["g"]:
        return None
    p = S.last_at(c["cts"], c["cpx"], t)
    return None if p is None else (p, t)


def ret_after(c, d, **kw):
    f = entry_at(c, d)
    if f is None:
        return "missed"
    cc = dict(c)
    cc["entry_px"], cc["entry_ts"] = f
    r, why, xt = S.hybrid(cc, **kw)
    return None if r is None else r


def main(js=(0, 1, 2, 4, 6, 8, 12, 24), lag_check=True):
    coins = [c for c in L.all_coins() if c["look_ts"] is not None]
    look = {}
    cdf = None
    res = {}
    for j in js:
        rows = []
        for c in coins:
            r = ret_after(c, c["look_ts"] + 5.0 * j)
            rows.append((c, r))
        res[j] = rows
    base = {c["mint"]: r for c, r in res[0] if isinstance(r, float)}
    print(f"look-bought (look_ts set) eligible buys {len(coins)}; the look's own buy priced on {len(base)}")
    ref_rows = [{"mint": m, "day": c["day"], "ret": base[m]} for c, _ in res[0] if (m := c["mint"]) in base]
    for j in js[1:]:
        cand, n_miss, n_unp = [], 0, 0
        grp = {"grad bought": [], "grad missed": [], "never-grad": []}
        for c, r in res[j]:
            m = c["mint"]
            if m not in base:
                continue
            if r == "missed":
                n_miss += 1
                val = 0.0
            elif r is None:
                n_unp += 1
                val = None
            else:
                val = r
            if val is None:
                continue
            cand.append({"mint": m, "day": c["day"], "ret": val})
            k = "never-grad" if c["g"] is None else ("grad missed" if r == "missed" else "grad bought")
            grp[k].append(val - base[m])
        p = B.paired(cand, ref_rows)
        print(B.line(f"wait {j} scans ({5 * j} s)", p, tried=1))
        tot = sum(len(v) for v in grp.values())
        print("   missed", n_miss, "unpriced", n_unp, "| gain by group (sum / all buys): " + ", ".join(
            f"{k} {len(v)}: {sum(v) / tot:+.2f}" for k, v in grp.items()))
        # lift: bought coins' mean (at the new entry) minus all coins' mean at the look, OOS weeks
        oos = [x for x in cand if B.week_of(x["day"]) in B.FOLDS]
        bought = [x["ret"] for x in oos if not (x["ret"] == 0.0)]
        allm = np.mean([base[x["mint"]] for x in oos])
        print(f"   OOS: bought {len(bought)} of {len(oos)}, bought mean {np.mean(bought):+.2f} vs all at the look "
              f"{allm:+.2f}: lift {np.mean(bought) - allm:+.2f}")


def table(js=(0, 1, 2, 3, 4, 5, 6, 8, 12, 24), fill_extra=0.0):
    """({j: {mint: ret, 0.0 when missed, None when unpriced}}, {mint: day}, {mint: the look's own buy's ret}) on
    the buys whose look buy fills and prices. fill_extra: seconds added to every wait's fill (not the look's)."""
    coins = [c for c in L.all_coins() if c["look_ts"] is not None]
    out = {j: {} for j in js}
    day, base = {}, {}
    for c in coins:
        m = c["mint"]
        day[m] = c["day"]
        r0 = ret_after(c, c["look_ts"])
        if not isinstance(r0, float):
            continue
        base[m] = r0
        for j in js:
            r = ret_after(c, c["look_ts"] + 5.0 * j + (fill_extra if j else 0.0))
            out[j][m] = 0.0 if r == "missed" else r
    return out, day, base


def walk(out, day, base, js):
    """Each fold picks the wait with the best mean paired gain on all earlier weeks (from Aug 10), plays it."""
    rows, picks = [], {}
    for w in B.FOLDS:
        best = None
        for j in js:
            d = [out[j][m] - base[m] for m in base if B.week_of(day[m]) < w and out[j][m] is not None]
            v = float(np.mean(d))
            if best is None or v > best[0]:
                best = (v, j)
        picks[w] = best[1]
        rows += [{"mint": m, "day": day[m], "ret": out[best[1]][m]} for m in base
                 if B.week_of(day[m]) == w and out[best[1]][m] is not None]
    return rows, picks


def wf_main():
    js = (1, 2, 3, 4, 5, 6, 8, 12, 24)
    out, day, base = table((0,) + js)
    ref = [{"mint": m, "day": day[m], "ret": r} for m, r in base.items()]
    rows, picks = walk(out, day, base, js)
    print("look-priced buys", len(base), "| picks", picks)
    print(B.line("x-audit WF of the fixed waits (9 variants)", B.paired(rows, ref), tried=9))
    out5, _, _ = table((0,) + js, fill_extra=3.0)
    rows5, p5 = walk(out5, day, base, js)
    print("picks at 5 s", p5)
    print(B.line("same, every wait filled 5 s after its scan (the look's buy at 2 s)", B.paired(rows5, ref), tried=9))


if __name__ == "__main__":
    if sys.argv[1:] == ["wf"]:
        wf_main()
    else:
        main()
