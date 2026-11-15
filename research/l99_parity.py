"""L99's parity check (research/PAPER_TESTS_NOV15.md, "Parity first"): the bot's own decision and exit code
(memebot/strategy/late_curve.py: `judge` and `Held`) fed the old history's curve and pool trades, against the
auditor's frozen rule (research/quant/auditor/aud_late.py) on the same days.

The replay stands in for the live driver only: it shows the rule what the bot would see and when.
- A look every 5 s (the scanner's clock) sees a curve's last trade of the seconds that are over (ts <= look - 1 s),
  as the feed's last state is; a completed curve shows as complete.
- A fill is the curve's (or the pool's) price LATENCY_S after its decision; a curve that completed by then fails it.
- After the fill the rule gets every curve trade, then every pool swap, in order, and the clock.
- The universe is the rule's own (late_curve.py): a coin is looked at from the scanner's first sight (seen_ts) to
  `window_end` (2 h after its trigger), and bought only on a state that came after first sight (here: a trade at
  99% the first-sight look hadn't seen); the checks that need no price (standard curve, fee, age) are the
  auditor's own `universe`.

  QLAB_DATA=/path/to/ClaudeBot-data python research/l99_parity.py            # every discovery day
  QLAB_DATA=... python research/l99_parity.py 2026-08-21 2026-08-22         # some days
  QLAB_DATA=... python research/l99_parity.py --spec                        # counts only, see below

--spec: a comparison only. The spec's first wording was wider than the rule the exam scored ("every curve the feed
shows", "the first look whose latest state is at 99%"): a buy at the very look that first sees a coin, and no 2 h
limit after the trigger. It was corrected to the research rule before L99 started (EXPOSURE_LOG, Nov 15); this
prints how many discovery coins the wider wording would have moved: counts, no results.

tests/test_l99_paper_nov15.py runs it (when QLAB_DATA is set) and holds it to TOL.
"""

from __future__ import annotations

import importlib.util
import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from memebot.strategy import late_curve as lc  # noqa: E402
from memebot.strategy import paper_tests as pt  # noqa: E402

POLL_S, LAG_S = 5.0, 1.0
TOL_TS, TOL_RET = 1e-6, 1e-9          # entries and exits to the microsecond, returns to 1e-9 points


def labs():
    """(qlab, the auditor's engine), loaded by path: neither is a package."""
    qdir = ROOT / "research" / "quant"
    if str(qdir) not in sys.path:
        sys.path.insert(0, str(qdir))
    import qlab

    name = "auditor_aud_late"
    if name not in sys.modules:
        spec = importlib.util.spec_from_file_location(name, qdir / "auditor" / "aud_late.py")
        mod = importlib.util.module_from_spec(spec)
        sys.modules[name] = mod
        spec.loader.exec_module(mod)
    return qlab, sys.modules[name]


def price_at(ts, px, t: float):
    i = int(np.searchsorted(ts, t, side="right")) - 1
    return None if i < 0 else float(px[i])


def replay_coin(ts, px, g: float | None, pool, t0: float, t1: float, latency: float = pt.LATENCY_S,
                spec: bool = False) -> dict | None:
    """One coin through the live rule. ts, px: its curve trades in order; pool: (ts, px) of its swaps or None;
    looks from t0 to t1. Returns None (never judged, gone or a night skip), {"failed": True}, or the trade.
    spec: the look at t0 itself judges what it sees (the registered rule; the research needed a later trade)."""
    lo, hi = lc.X_LO * pt.G, lc.X_HI * pt.G
    look = verdict = None
    first = np.flatnonzero((ts >= t0) & (ts <= t1) & (px >= lo) & (px <= hi))
    if spec:
        seen = price_at(ts, px, t0 - LAG_S)
        if seen is not None and lo <= seen <= hi:
            first = np.concatenate([[int(np.searchsorted(ts, t0 - LAG_S, side="right")) - 1], first])
    for k in first:
        at = max(t0, math.ceil((float(ts[k]) + LAG_S) / POLL_S) * POLL_S)   # the first look that sees this trade
        if at > t1 + 1e-9 or (look is not None and at <= look):
            continue
        look = at
        complete = g is not None and look - LAG_S >= g
        verdict = lc.judge(price_at(ts, px, look - LAG_S), complete, look, latency)
        if verdict is not None:
            break
    if verdict != "buy":
        return None
    t = look + latency
    if g is not None and t >= g:                # the fill's read finds the curve complete
        return {"failed": True, "look": look}
    rec = {"mint": "", "ts": look, "look_at": look, "status": pt.OPEN, "fill_at": t, "fill_px": price_at(ts, px, t)}
    h = lc.Held(rec, latency)

    def curve_sale(sale) -> None:
        at = sale[1] + latency
        if g is not None and at >= g:
            h.curve_fill(sale, None, True, at)
            h.g = h.rec["g"] = g                # the live feed stamps the completion's own time
        else:
            h.curve_fill(sale, price_at(ts, px, at), False, at)

    end = min(look + lc.WAIT_S, g) if g is not None else look + lc.WAIT_S
    for k in np.flatnonzero((ts > h.fill_at) & (ts < end)):
        sale = h.curve(float(px[k]), float(ts[k]))
        if sale is not None:
            curve_sale(sale)
            break
    if h.open and h.phase == "curve":
        if g is not None and g <= look + lc.WAIT_S:
            h.graduated(g)
        else:
            sale = h.clock(look + lc.WAIT_S)
            curve_sale(sale)
    if h.open and h.phase == "pool":
        pts, ppx = pool if pool is not None else (np.zeros(0), np.zeros(0))
        a, b = np.searchsorted(pts, h.g, "left"), np.searchsorted(pts, h.g + lc.TP_BEFORE_S, "left")
        sale = None
        for k in range(a, b):
            sale = h.pool(float(ppx[k]), float(pts[k]))
            if sale is not None:
                at = h.tp_fill_at(sale[1])
                break
        if sale is None:
            sale = h.clock(h.g + lc.SALE_S - latency)
            at = sale[1] + latency
        h.pool_fill(sale, price_at(pts, ppx, at), at)
    return h.rec


def day_rows(lab, eng, day: str, spec: bool = False) -> tuple[list[dict], int]:
    """(the day's trades through the live rule, its failed buys): the auditor's day_trades, row for row."""
    co = lab.day_coins(day)
    if co is None or not len(co):
        return [], 0
    u = eng.universe(co[co["day"] == day])
    if not len(u):
        return [], 0
    c = lab.con()
    cv = lab.curve(day, list(u["mint"]), c=c)
    by = {m: t for m, t in cv.groupby("mint", sort=False)} if len(cv) else {}
    grads = [r.mint for r in u.itertuples() if r.mint in by and r.g == r.g]
    pl = lab.pools(grads, c=c) if grads else None
    pools = {m: t.sort_values(["ts", "slot", "tx_index"]) for m, t in pl.groupby("mint", sort=False)} \
        if pl is not None and len(pl) else {}
    rows, failed = [], 0
    for r in u.itertuples():
        t = by.get(r.mint)
        if t is None:
            continue
        g = None if r.g != r.g else float(r.g)
        p = pools.get(r.mint)
        pool = None if p is None else (p["ts"].to_numpy(float), p["px"].to_numpy(float))
        t0, t1 = float(r.seen_ts), lc.window_end(float(r.t60), float(r.seen_ts))
        rec = replay_coin(t["ts"].to_numpy(float), t["px"].to_numpy(float), g, pool, t0,
                          math.inf if spec else t1, spec=spec)
        if rec is None:
            continue
        if rec.get("failed"):
            failed += 1
            continue
        if rec["status"] != pt.CLOSED:        # an unpriced graduate: left out, as the finalist leaves it
            continue
        rows.append({"mint": r.mint, "day": day, "entry_ts": rec["fill_at"], "exit_ts": rec["exit_at"],
                     "ret": rec["ret"], "why": rec["exit_reason"], "size": 1.0})
    return rows, failed


def compare(days: list[str] | None = None) -> dict:
    """The live rule against the auditor's on `days` (default: every discovery day)."""
    lab, eng = labs()
    out = {"ref": 0, "live": 0, "matched": 0, "max_ts_gap": 0.0, "max_ret_gap": 0.0, "missing": [], "extra": [],
           "why_differs": 0, "live_rows": []}
    for day in days or lab.days():
        ref = {r["mint"]: r for r in eng.day_trades(lab, day)}
        live, _ = day_rows(lab, eng, day)
        out["live_rows"] += live
        out["ref"] += len(ref)
        out["live"] += len(live)
        for r in live:
            x = ref.pop(r["mint"], None)
            if x is None:
                out["extra"].append((day, r["mint"]))
                continue
            gap_t = max(abs(r["entry_ts"] - x["entry_ts"]), abs(r["exit_ts"] - x["exit_ts"]))
            gap_r = abs(r["ret"] - x["ret"])
            out["max_ts_gap"], out["max_ret_gap"] = max(out["max_ts_gap"], gap_t), max(out["max_ret_gap"], gap_r)
            out["why_differs"] += r["why"] != x["why"]
            out["matched"] += gap_t <= TOL_TS and gap_r <= TOL_RET
        out["missing"] += [(day, m) for m in ref]
    return out


def spec_counts(days: list[str] | None = None) -> dict:
    """How many discovery buys the spec's first, wider wording would have added or moved: counts only."""
    lab, eng = labs()
    out = {"research": 0, "spec": 0, "same": 0, "earlier_look": 0, "new": 0, "gone": 0}
    for day in days or lab.days():
        a = {r["mint"]: r for r in day_rows(lab, eng, day)[0]}
        b = {r["mint"]: r for r in day_rows(lab, eng, day, spec=True)[0]}
        out["research"] += len(a)
        out["spec"] += len(b)
        out["same"] += sum(1 for m in a if m in b and a[m]["entry_ts"] == b[m]["entry_ts"])
        out["earlier_look"] += sum(1 for m in a if m in b and a[m]["entry_ts"] != b[m]["entry_ts"])
        out["new"] += sum(1 for m in b if m not in a)
        out["gone"] += sum(1 for m in a if m not in b)
    return out


def main(argv: list[str] | None = None) -> int:
    argv = list(argv if argv is not None else sys.argv[1:])
    if "--spec" in argv:
        argv.remove("--spec")
        c = spec_counts(argv or None)
        print(f"L99, the spec's first (wider) wording on discovery (counts only): {c['spec']} buys against the rule's "
              f"{c['research']}: {c['same']} the same, {c['earlier_look']} bought at an earlier look, {c['new']} new, "
              f"{c['gone']} no longer bought (judged once, at a look that didn't buy)")
        return 0
    r = compare(argv or None)
    print(f"L99 parity: the live rule reproduces {r['matched']} of the auditor's {r['ref']} trades (entries and exits "
          f"within {TOL_TS:g} s, returns within {TOL_RET:g} points); live made {r['live']}; largest gaps "
          f"{r['max_ts_gap']:.3g} s and {r['max_ret_gap']:.3g} points; missing {len(r['missing'])}, extra "
          f"{len(r['extra'])}, sale reasons that differ {r['why_differs']}")
    return 0 if r["matched"] == r["ref"] == r["live"] else 1


if __name__ == "__main__":
    sys.exit(main())
