"""Round 9, flowtest: the six frozen candidate skips (PLAN_TEST.md section 3), one function each.

Each candidate reads only what the bot knew at its own decision D (the first time the rule passed the coin at the
look: the shadow trade's rule_passes[0], the decision paths' anchor). Its inputs, by source:

- the shadow trade's features (kept forever): the trigger's scanner view, holders and creator record, the curve tape
  before the trigger, the bot's graduation model, the crowd in the 180 s before the decision;
- the decision path (journal table decision_paths, kept forever): the "entry" window's per-second prices from 60 s
  before D, read only for seconds before D - 1;
- the raw trades around the decision (journal table decision_raw, pruned after storage.raw_retain_days): the "entry"
  window from 10 s before the bot's order, read only for trades at or before D - 1.

Never read here: any result, `graduated_at`, the decision path's other windows (their presence says how the trade
ended), and every trade after D - 1. A candidate whose inputs weren't recorded returns rec=False: the buy is never
skipped by it and is left out of its pool (read_test.py draws the random skips from the same pool).

Frozen with the commit that adds it, before any post-Oct-17 buy is read. Thresholds: PLAN_TEST.md section 3 says which
were set on research/shadow_oct16.csv (features only, no outcome) and which are fixed by rule. Nothing here is used by
the bot. Standard library only.
"""

from __future__ import annotations

import math

VERSION = 1
SEE_LAG_S = 1.0   # a decision at D sees the trades of the seconds over by then: ts <= D - 1 (filter-tape's rule)
ANCHOR_TOL_S = 0.05

# 1. C5, round 9 score's "harsh hand-made" score, as frozen there (research/quant/round9/score/scores.py, sha256
# 0995c08387fbcaf93e0914a057b234d12f5d1b97b8d771b6ad269caeb1a2bb0b), copied rule for rule. Skip at C5_MAX or below
# (two or more warning signs): fixed by rule. On the pre-blind bot's own daytime buys (Sept 25 - Oct 16) 13.5% scored
# 60 or less.
C5_RULES = (
    ("over 1 h old", lambda f: f.get("age_min") is not None and f["age_min"] > 60.0),
    ("10%+ below its high", lambda f: f.get("below_peak_pct") is not None and f["below_peak_pct"] >= 10.0),
    ("graduation model's bottom third", lambda f: f.get("grad_rank") is not None and f["grad_rank"] < 0.33),
    ("top 10 holders 35%+", lambda f: f.get("holders_top10_pct") is not None and f["holders_top10_pct"] >= 35.0),
    ("creator has a rug on record", lambda f: f.get("creator_rugged_seen") is not None
     and f["creator_rugged_seen"] >= 1.0),
)
C5_MAX = 60.0

# 2. C1, round 9 score's "stable-sign sum" exactly as it was fitted for its out-of-sample week W3 (Oct 9-16): the
# features whose Spearman sign held in W1 and W2 (round9/score/out/results.json, fits.W3.c1_kept), each prepared as
# scores.Prep prepared it on the 780 W1+W2 rule rows (log1p where listed, the training median for a missing value,
# clipped to the training 1st / 99th percentiles, standardised). Recomputed from features only; no outcome was read
# here. Skip at C1_THR or below: the pre-blind bot's own daytime buys' 20th percentile (535 buys).
C1_PREP = {
    "holders_top1_pct": {"sign": -1.0, "log1p": False, "med": 3.417, "lo": 1.2714400000000001, "hi": 71.237,
                         "mu": 6.579758358974362, "sd": 11.595571959480598},
    "holders_top10_pct": {"sign": -1.0, "log1p": False, "med": 23.644, "lo": 7.144120000000001,
                          "hi": 77.94239999999999, "mu": 26.668119435897438, "sd": 13.339789318906272},
    "creator_graduated_seen": {"sign": -1.0, "log1p": True, "med": 0.0, "lo": 0.0, "hi": 1.791759469228055,
                               "mu": 0.10617632385528811, "sd": 0.352257323822005},
    "tape_top1_share": {"sign": -1.0, "log1p": False, "med": 0.082, "lo": 0.012924, "hi": 0.9671279999999998,
                        "mu": 0.12591027692307694, "sd": 0.16224320109061105},
}
C1_THR = -0.4505

# 3. QUIET5, filter-tape's "sellers gone quiet" finalist tape_quiet_5s: no sell trade in the 5 s the decision sees
# (D - 6 < ts <= D - 1). Fixed by rule (filter-tape chose 4-5 s on Aug 10-23 alone; it skipped 27% of day buys then).
QUIET_S = 5.0

# 4. DIV, price-vs-flow divergence: the price climbed from the trigger (first seen under 85%) to the look (85%+),
# while the rate of new buyers fell. R = (distinct buyers in the 180 s before the decision, per second) / (distinct
# buyers in the 5 min before the trigger, per second). Skip when the price rose (frac < DIV_RISE_BELOW) and
# R <= DIV_THR: the pre-blind cut that flags 20% of the bot's own daytime buys with both counts (452 buys).
DIV_RISE_BELOW = 0.85
CROWD_S, TAPE_S = 180.0, 300.0
DIV_THR = 0.5435
CROWD_SLACK_S = 10.0   # the crowd must be read no later than this after D (research/crowd_test.py's OBS_SLACK_S)

# 5. CONC, buyer concentration: the biggest wallet's share of the coins bought (net) by the wallets in the curve
# tape's last ~300 trades before the trigger (tape_top1_share). Skip at CONC_THR or above: the pre-blind bot's own
# daytime buys' 80th percentile (525 buys with a tape).
CONC_THR = 0.1297

# 6. MW, multi-window confirmation at the decision: in how many of the windows 5, 15, 30 and 60 s was the price the
# decision sees (the last trade before D - 1) above the price standing at D - w (the last trade before it)? Ties by
# the mean log change over the four windows. No pre-blind data holds decision paths, so the cut is a rank rule:
# skip the lowest MW_SHARE of each 7-day block's buys with the reading (read_test.py; ties beyond that at random).
MW_WINDOWS = (5, 15, 30, 60)
MW_SHARE = 0.20

CANDIDATES = (
    ("C5", "C5 harsh score 60 or less"),
    ("C1", f"C1 stable-sign sum at or under {C1_THR}"),
    ("QUIET5", "no sell in the 5 s before the decision"),
    ("DIV", f"price up, buyer rate down to {DIV_THR} or less"),
    ("CONC", f"top wallet's tape share {CONC_THR} or more"),
    ("MW", f"fewest windows up of 5/15/30/60 s (lowest {MW_SHARE:.0%} a week)"),
)
RANKED = {"MW": MW_SHARE}


def num(x) -> float | None:
    """A recorded number, or None (missing, text, NaN, inf)."""
    if x is None or isinstance(x, bool):
        return None if x is None else float(x)
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) else None


def decision_time(f: dict) -> float | None:
    """D: the first time the rule passed the coin (validated_at), as the decision paths anchor it."""
    passes = f.get("rule_passes")
    if not isinstance(passes, (list, tuple)) or not passes:
        return None
    return num(passes[0])


def c5_score(f: dict) -> float:
    """100 less 20 for each warning sign (a sign whose reading is missing takes nothing off)."""
    g = {k: num(f.get(k)) for k in ("age_min", "below_peak_pct", "grad_rank", "holders_top10_pct",
                                     "creator_rugged_seen")}
    return 100.0 - 20.0 * sum(1 for _, hit in C5_RULES if hit(g))


def c1_raw(f: dict) -> float:
    """sum of sign x the prepared value over C1's kept features (a missing value takes the training median)."""
    s = 0.0
    for k, p in C1_PREP.items():
        v = num(f.get(k))
        if v is None:
            x = p["med"]
        else:
            x = math.log1p(max(v, 0.0)) if p["log1p"] else v
        x = min(max(x, p["lo"]), p["hi"])
        s += p["sign"] * (x - p["mu"]) / p["sd"]
    return s


def div_ratio(f: dict) -> float | None:
    """R: the buyer rate in the 180 s before the decision over the one in the 5 min before the trigger."""
    crowd, tape = num(f.get("crowd_buyers")), num(f.get("tape_buyers_5m"))
    if crowd is None or tape is None:
        return None
    return (crowd / CROWD_S) / max(tape / TAPE_S, 1.0 / TAPE_S)


def _entry(path) -> dict | None:
    w = (path or {}).get("windows") if isinstance(path, dict) else None
    e = w.get("entry") if isinstance(w, dict) else None
    return e if isinstance(e, dict) else None


def _anchored(rec, d: float) -> bool:
    a = num(rec.get("decided_at")) if isinstance(rec, dict) else None
    return a is not None and abs(a - d) <= ANCHOR_TOL_S


def _pre_read(path, d: float) -> bool:
    """The decision path's entry window was read back past its start (D - 60): every trade before D is in it. Only the
    entry window's own opening price says so (a read goes backwards from the window's end, so a cut-short read loses
    the start first); its 'covered' flag isn't used, since it also speaks for the seconds after D."""
    e = _entry(path)
    return (e is not None and _anchored(path, d) and (num(path.get("v")) or 0) >= 2
            and isinstance(e.get("open"), (list, tuple)) and len(e["open"]) == 2 and (num(e["open"][1]) or 0) > 0)


def price_before(path, d: float, t: float) -> float | None:
    """The price standing just before time t (< D): the last per-second price whose second ended by t, else the
    window's opening price. Path keys are floor(trade ts - D); a key k <= floor(t - D) - 1 holds only trades before t
    when t - D is a whole number of seconds (as here)."""
    e = _entry(path)
    if e is None:
        return None
    cut = math.floor(t - d) - 1
    best = None
    for pt in e.get("path") or []:
        if not isinstance(pt, (list, tuple)) or len(pt) != 2:
            continue
        k, px = num(pt[0]), num(pt[1])
        if k is None or px is None or px <= 0 or k > cut:
            continue
        if best is None or k >= best[0]:
            best = (k, px)
    if best is not None:
        return best[1]
    op = e.get("open")
    return num(op[1]) if isinstance(op, (list, tuple)) and len(op) == 2 and (num(op[1]) or 0) > 0 else None


def mw_key(path, d: float | None) -> tuple[int, float] | None:
    """(windows up of MW_WINDOWS, their mean log change): the price the decision sees against each window's start."""
    if d is None or not _pre_read(path, d):
        return None
    now = price_before(path, d, d - SEE_LAG_S)
    if now is None:
        return None
    up, logs = 0, []
    for w in MW_WINDOWS:
        p = price_before(path, d, d - w)
        if p is None:
            return None
        up += now > p
        logs.append(math.log(now / p))
    return up, sum(logs) / len(logs)


def quiet_sells(path, raw, d: float | None) -> int | None:
    """Sell trades with D - 1 - QUIET_S < ts <= D - 1, from the raw trades around the decision; None unless that
    stretch was read in full (the raw window starts by D - 6 and its read reached its start: its own 'covered' for a
    pump.fun read, the decision path's entry window read past D - 60 for a chain read, v4, from the same span)."""
    if d is None:
        return None
    w = (raw or {}).get("windows") if isinstance(raw, dict) else None
    e = w.get("entry") if isinstance(w, dict) else None
    if not isinstance(e, dict) or not _anchored(raw, d):
        return None
    lo = num(e.get("from"))
    hi = d - SEE_LAG_S
    if lo is None or lo > hi - QUIET_S:
        return None
    whole = e.get("covered") is True or ((num((path or {}).get("v")) or 0) >= 4 and _pre_read(path, d))
    if not whole:
        return None
    n = 0
    for r in e.get("trades") or []:
        if not isinstance(r, (list, tuple)) or len(r) < 5:
            continue
        ts = num(r[2])
        if ts is not None and hi - QUIET_S < ts <= hi and r[3] is not None and not r[3]:   # r[3]: a buy?
            n += 1
    return n


def evaluate(f: dict, path=None, raw=None, check_obs: bool = True) -> dict[str, dict]:
    """Every candidate's reading for one buy: {name: {"rec": recorded?, "skip": skipped? (fixed rules), "key":
    the ranking key (MW), "value": the number read}}. `f` is the shadow trade's features plus "frac" (the trigger's
    first-seen share of graduation). check_obs=False (research/shadow_oct16.csv, which has no crowd_obs_at or
    rule_passes) skips the crowd's timing check."""
    out: dict[str, dict] = {}
    d = decision_time(f)
    c5 = c5_score(f)
    out["C5"] = {"rec": True, "value": c5, "skip": c5 <= C5_MAX}
    c1 = c1_raw(f)
    out["C1"] = {"rec": True, "value": c1, "skip": c1 <= C1_THR}
    q = quiet_sells(path, raw, d)
    out["QUIET5"] = {"rec": q is not None, "value": q, "skip": q == 0}
    r = div_ratio(f)
    frac = num(f.get("frac"))
    obs = num(f.get("crowd_obs_at"))
    timed = (not check_obs) or (d is not None and obs is not None and obs <= d + CROWD_SLACK_S)
    ok = r is not None and frac is not None and timed
    out["DIV"] = {"rec": ok, "value": r if ok else None,
                  "skip": bool(ok and frac < DIV_RISE_BELOW and r <= DIV_THR)}
    t1 = num(f.get("tape_top1_share"))
    out["CONC"] = {"rec": t1 is not None, "value": t1, "skip": t1 is not None and t1 >= CONC_THR}
    k = mw_key(path, d)
    out["MW"] = {"rec": k is not None, "value": k, "key": k, "skip": None}
    for c in out.values():
        if not c["rec"]:
            c["skip"] = False
    return out
