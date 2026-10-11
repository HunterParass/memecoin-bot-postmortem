"""Can the bot tell the coins that will never graduate apart AT THE BUY? (Oct 11, after #306)

The laggard study (research/laggard_exit_study.py, #306) found that no exit rule saves the never-graduates: they lose
most of their value in the first minutes, looking just like the late graduates that include our best trades. What
could help is not buying them. A never-graduate costs ~70-90% of the stake and is ~10-15% of the buys, so on its own it
costs ~8-12 points a trade, more than the whole edge. Twenty-odd entry signals were tested on Jul-Sep history and came
out at chance (#83, #104, #105, #180, #183, #185, #197, #198, #205, #256, #275); the leads that looked real were left
"recording" for our own shadow book to judge (#172, #185, #198, #203, #208, #285). This reads them on our own data.

DATA
  S  research/shadow_oct2.csv, the home PC's shadow book Sept 25 - Oct 2: the buys the rule made (bought_by_rule) and
     closed, 169, of which 16 never graduated. Features as the bot recorded them at the trigger. Result: ret_pct, the
     book's own result after its (conservative) costs. Holder data covers 134 buys (10 never-graduates), the trigger
     tape 165 (15); climb_* and crowd_* started Sept 30 and cover no never-graduate here.
  W  the live watches Oct 6-11 (research/nongrad_study.py; research/stop_loss_study.watches()): 55 buys, each coin
     once, 9 never graduated; the bot's own climb features (memebot.strategy.boost.climb_features) and the hour.
     Result: the paper bot's exit on 1-second prices, minus a realistic 4.6-point round trip (research/COSTS.md).
  O  October graduates the rule buys with their climbs (research/skip_oct_study.py): graduates only, so only the
     cost side of a skip (what the flagged graduates make). Same costs as W.
  F  LATER: a fresh export of the home PC's shadow book (`memebot export-shadow`), buys after S's last one (Oct 2,
     02:09 UTC). The real test: `python research/nevergrad_entry_study.py --fresh shadow_oct11.csv`.

PRE-REGISTERED LEADS (written before any result below; direction and cut from the earlier finding, never from S, W or F)
  L1 tape_top1_share >= 0.08    the top wallet holds 8%+ of the tokens bought so far (#172: 71% graduated vs 100%)
  L2 tape_sell_share top third  more of the volume so far was selling (#179's entry flags)
  L3 holders_top1_pct top third the biggest holder on chain, top third of S's own values (#172, on-chain version)
  L4 hour 00-05 UTC             night (#285: graduation share 78% vs 86% on the watches)
  L5 climb_top1_pct >= 40       one wallet did 40%+ of the climb's buying (#198)
  L6 climb_start_sol >= 20      a one-buy launch: one 20+ SOL buy did most of the climb (#208)
  L7 climb_avg_buy < 0.3        a climb of small buys (#203; Jul-Sep said worse, October's graduates said better)
  L8 climb_buyers top third     a crowded climb (#185: 40+ buyers in the last 30 s went with worse trades)
  "Top third" cuts come from each set's own values, labels unseen. Each lead is read where its feature exists: L1-L3 on
  S, L4 on S and W, L5-L8 on W (and their cost on O).

TESTS
  never-graduate share, flagged vs the rest: one-sided Fisher exact p (flagged worse)
  skip value: points a trade over ALL buys if the flagged coins are skipped = -(sum of the flagged results) / buys,
  with a bootstrap 90% interval (buys resampled). Positive = skipping them would have made money.
  Exploratory, S only: every other numeric feature with 8+ never-graduates covered, two-sided AUC for never
  graduating, permutation p (4,000 shuffles), Benjamini-Hochberg at q 0.10 across them. Anything that survives is a
  new lead for F, not a finding.
VERDICT RULES (fixed now)
  screen (S/W)  a lead passes if Fisher p < 0.05 AND its skip value > 0 on every set it is read on
  F             a lead becomes a shadow-variant skip only if, on F alone, Fisher p < 0.05 / 8 (Bonferroni across the
                eight leads) AND the skip value's 90% interval is above 0; "plausible, keep measuring" if p < 0.05
                and the skip value > 0. F is read once; no cut is re-tuned on it.
ADDED AFTER THE S/W RUN, BEFORE F EXISTS (a lead from S, so F is its test)
  V90  the shadow book's own "buy at 90%" variant against the rule, on the same triggers: total points per day (sum
       of each one's results), its never-graduate share, and a day-block bootstrap 90% interval of the mean daily
       difference (variant - rule). On S it bought 106 coins (6% never graduated) for +24.2 a trade, the rule 169 (9%)
       for +14.9: the same total (+2,565 vs +2,518 points) from fewer buys. October's replay pointed the other way
       (#247: buys under 90% made more, mostly because the sale is tied to the graduation price). On F: "worth a paper
       switch" only if the interval is above 0; otherwise the rule stays at 85%.
POWER: with 9-16 never-graduates a set, only a lead that flags most of them while flagging few graduates can pass. A
fail here means "not big", not "nothing".

  python research/nevergrad_entry_study.py [--fresh path/to/export.csv]

RESULTS (Oct 11, S and W; F not yet)
  What the never-graduates cost: S 16 of 169 buys (9%) averaged -82 after costs, so a perfect filter would add +7.8
  points a trade (the rule made +14.9); W 9 of 55 (16%), -72, +11.8 points. The biggest single lever, if visible.
  Pre-registered leads: none passes. Never-graduate share flagged vs the rest, and the skip value:
    L1 top wallet 8%+ of the tape          S  10% vs 8%    p 0.38   skip +1.0 [-5.1, +7.3]
    L2 selling share, top third            S   9% vs 9%    p 0.60   skip -0.2
    L3 biggest on-chain holder, top third  S   9% vs 7%    p 0.45   skip -9.8 (the flagged coins made +29 a trade)
    L4 night 00-05 UTC                     S  12% vs 7%    p 0.17   skip -0.3;  W 21% vs 14%, p 0.37, skip +4.7
                                           [+0.8, +9.1]: the same way on both, not enough on either (#285 measures it)
    L5 one-wallet climb                    W  13% vs 18%   p 0.78   (wrong way)
    L6 one-buy launch                      W  no such buy in the watches
    L7 small-buy climb                     W   0% vs 22%   (0 of 14 never graduated, +49 a trade: the skip, off since
                                           Oct 8, would have cost 12.6 points a trade; October's graduates agree)
    L8 crowded climb                       W  11% vs 19%   (wrong way: crowded climbs did better)
  Exploratory, S, 26 features: the smallest permutation p is 0.14 (flipper share, AUC 0.39), what 26 coin flips give;
  nothing near BH. The holder and tape numbers in S are read at the TRIGGER (median 2.4 min before the buy, 10% over
  27 min), not at the buy; the at-buy climb and crowd numbers exist only from Sept 30, so F is where they count.
  S's variant table (the bot's own side-by-side rules on the same triggers): "buy at 90%" bought 106 coins, 6% never
  graduated, +24.2 a trade, against the rule's 169, 9%, +14.9: the same total (+6 points a day [-131, +168]). That's V90.
ANSWER (so far): no. At the trigger and at the buy, the coins that won't graduate look like the ones that will on
  every number we record, as the Jul-Sep studies found and the dumper census explained (#218: the dumpers look like
  ordinary farmers until they sell). Nothing to build. F, the home PC's shadow book since Oct 2 (~2-3x the
  never-graduates, with the at-buy numbers), is the real test of the same eight leads and V90:
    memebot export-shadow shadow_oct11.csv     (on the home PC; then send the file or commit it under research/)
    python research/nevergrad_entry_study.py --fresh research/shadow_oct11.csv
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import random
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import stop_loss_study as sl  # noqa: E402

S_CSV = ROOT / "research/shadow_oct2.csv"
S_LAST = "2026-10-02 02:09:17"
COST_PTS = 4.6          # realistic round trip, points (research/COSTS.md), for W and O (S carries the book's own)
LEADS = ("L1", "L2", "L3", "L4", "L5", "L6", "L7", "L8")


def num(x):
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) else None


# ---- the sets --------------------------------------------------------------------------------------------------------

def shadow_rows(path: Path, after: str | None = None) -> list[dict]:
    """Closed buys the rule made, one per row: {ng, ret (points, after the book's costs), feats}."""
    out = []
    for r in csv.DictReader(open(path, encoding="utf-8-sig")):
        if r.get("bought_by_rule") != "True" or r.get("closed") != "True" or num(r.get("ret_pct")) is None:
            continue
        if after and r["time_utc"] <= after:
            continue
        feats = {k: v for k, v in r.items() if not k.startswith("variant")}
        out.append({"ng": r["graduated"] != "True", "ret": num(r["ret_pct"]), "f": feats, "t": r["time_utc"]})
    return out


def watch_rows() -> list[dict]:
    """W: the live watches' buys with the bot's climb features, result after a realistic round trip."""
    trades = sl.watches()
    rep = [json.loads(x) for x in open(ROOT / "data/nongrad/replay.jsonl")]
    by_fill = {(r["fill_ts"], r["fill"]): r for r in rep if r.get("why") == "bought" and r.get("fill_ts")}
    out = []
    for t in trades:
        r = by_fill.get((t["fill_t"], t["entry"]))
        if r is None:
            continue
        d = json.loads((Path(r["watch"]) / "coins" / f"{r['mint']}.json").read_text())
        climb = d.get("climb") or {}
        f = {k: climb.get(k) for k in ("climb_seen", "climb_top1_pct", "climb_start_sol", "climb_avg_buy",
                                        "climb_buyers", "climb_bundle", "climb_s", "climb_sell_pct")}
        f["hour"] = int(t["fill_t"] // 3600 % 24)
        out.append({"ng": not t["grad"], "ret": t["ret"] * 100 - COST_PTS, "f": f, "sym": t["sym"]})
    return out


def october_rows() -> list[dict]:
    """O: October graduates the rule buys, with their climbs (graduates only: the cost side of a skip)."""
    import skip_oct_study as so

    out = []
    for c, r in so.bought():
        p = so.OUT / f"{c.mint}.json"
        if not p.exists():
            continue
        climb = json.loads(p.read_text()).get("climb") or {}
        if not climb.get("climb_seen"):
            continue
        out.append({"ng": False, "ret": (r["ret"] - 1) * 100 - COST_PTS, "f": climb})
    return out


# ---- the leads ---------------------------------------------------------------------------------------------------------

def third_cut(rows, key):
    vals = sorted(v for v in (num(r["f"].get(key)) for r in rows) if v is not None)
    return vals[int(len(vals) * 2 / 3)] if len(vals) >= 6 else None


def lead_flag(name: str, rows: list[dict]):
    """(feature, description, flag(row) -> True/False/None) for a lead on a set; cuts from the set's own values."""
    if name == "L1":
        return "tape_top1_share >= 0.08", lambda r: _ge(r, "tape_top1_share", 0.08)
    if name == "L2":
        cut = third_cut(rows, "tape_sell_share")
        return f"tape_sell_share >= {cut} (top third)", lambda r: _ge(r, "tape_sell_share", cut)
    if name == "L3":
        cut = third_cut(rows, "holders_top1_pct")
        return f"holders_top1_pct >= {cut} (top third)", lambda r: _ge(r, "holders_top1_pct", cut)
    if name == "L4":
        return "hour 00-05 UTC", lambda r: None if num(r["f"].get("hour")) is None else num(r["f"]["hour"]) < 6
    if name == "L5":
        return "climb_top1_pct >= 40", lambda r: _ge(r, "climb_top1_pct", 40, climb=True)
    if name == "L6":
        return "climb_start_sol >= 20", lambda r: _ge(r, "climb_start_sol", 20, climb=True)
    if name == "L7":
        return "climb_avg_buy < 0.3", lambda r: (None if _climb_missing(r, "climb_avg_buy")
                                                 else num(r["f"]["climb_avg_buy"]) < 0.3)
    if name == "L8":
        cut = third_cut([r for r in rows if not _climb_missing(r, "climb_buyers")], "climb_buyers")
        return f"climb_buyers >= {cut} (top third)", lambda r: _ge(r, "climb_buyers", cut, climb=True)
    raise KeyError(name)


def _climb_missing(r, key):
    seen = r["f"].get("climb_seen")
    return seen in (False, "False", None, "") or num(r["f"].get(key)) is None


def _ge(r, key, cut, climb=False):
    if cut is None or (climb and _climb_missing(r, key)):
        return None
    v = num(r["f"].get(key))
    return None if v is None else v >= cut


# ---- statistics --------------------------------------------------------------------------------------------------------

def fisher_greater(a, b, c, d):
    """One-sided Fisher p that the flagged group (a never-graduates of a+b) has the higher share (c of c+d the rest)."""
    n1, k, n = a + b, a + c, a + b + c + d
    total = math.comb(n, k)
    return sum(math.comb(n1, x) * math.comb(n - n1, k - x) for x in range(a, min(n1, k) + 1)) / total


def skip_value(rows, flags):
    return -sum(r["ret"] for r, f in zip(rows, flags) if f) / len(rows)


def boot_ci(rows, flags, n=4000, seed=7):
    rng = random.Random(seed)
    pairs = list(zip(rows, flags))
    vals = sorted(skip_value(*zip(*[rng.choice(pairs) for _ in pairs])) for _ in range(n))
    return vals[int(0.05 * n)], vals[int(0.95 * n)]


def auc(pos, neg):
    """P(a never-graduate's value > a graduate's), ties half."""
    if not pos or not neg:
        return None
    s = 0.0
    for p in pos:
        for q in neg:
            s += 1.0 if p > q else 0.5 if p == q else 0.0
    return s / (len(pos) * len(neg))


def read_lead(name, rows, label):
    desc, flag = lead_flag(name, rows)
    use = [(r, flag(r)) for r in rows]
    use = [(r, f) for r, f in use if f is not None]
    if len(use) < 10:
        return None
    rs, fs = [r for r, _ in use], [f for _, f in use]
    a = sum(r["ng"] and f for r, f in use)
    b = sum((not r["ng"]) and f for r, f in use)
    c = sum(r["ng"] and not f for r, f in use)
    d = sum((not r["ng"]) and not f for r, f in use)
    p = fisher_greater(a, b, c, d)
    v = skip_value(rs, fs)
    lo, hi = boot_ci(rs, fs)
    fl = [r["ret"] for r, f in use if f]
    print(f"  {name} {label:2s} {desc:38s} flagged {a + b:3d} of {len(use):3d}: never graduated {a}/{a + b}"
          f" ({a / max(1, a + b):.0%}) vs {c}/{c + d} ({c / max(1, c + d):.0%})  Fisher p {p:.3f}"
          f"  flagged avg {st.mean(fl) if fl else float('nan'):+.1f}  skip value {v:+.1f} [{lo:+.1f}, {hi:+.1f}]")
    return {"p": p, "v": v, "lo": lo, "hi": hi, "n": len(use), "a": a, "b": b}


def exploratory(rows, label, min_ng=8, shuffles=4000, seed=11):
    rng = random.Random(seed)
    skip = {"frac", "minutes_to_graduation", "tick_ret_pct", "ret_pct", "creator", "mint", "symbol", "time_utc"}
    keys = [k for k in rows[0]["f"] if k not in skip]
    res = []
    for k in keys:
        pts = [(num(r["f"].get(k)), r["ng"]) for r in rows]
        pts = [(x, y) for x, y in pts if x is not None]
        if sum(y for _, y in pts) < min_ng or len({x for x, _ in pts}) < 3:
            continue
        xs, ys = [x for x, _ in pts], [y for _, y in pts]
        a0 = auc([x for x, y in pts if y], [x for x, y in pts if not y])
        dev = abs(a0 - 0.5)
        hits = 0
        for _ in range(shuffles):
            sh = ys[:]
            rng.shuffle(sh)
            if abs(auc([x for x, y in zip(xs, sh) if y], [x for x, y in zip(xs, sh) if not y]) - 0.5) >= dev - 1e-12:
                hits += 1
        res.append((k, a0, (hits + 1) / (shuffles + 1), len(pts), sum(ys)))
    res.sort(key=lambda x: x[2])
    m = len(res)
    print(f"\n== exploratory, {label}: {m} features with {min_ng}+ never-graduates covered (AUC > 0.5: higher values"
          f" go with never graduating; BH q 0.10)")
    passed = []
    for i, (k, a0, p, n, npos) in enumerate(res, 1):
        bh = p <= 0.10 * i / m
        passed.append(bh)
        print(f"  {k:26s} AUC {a0:.2f}  perm p {p:.3f}  n {n} ({npos} never)  {'BH: survives' if bh else ''}")
    keep = [res[i][0] for i in range(m) if any(passed[i:])] if any(passed) else []
    return keep


V90 = "variant: buy at 90%"


def variant_vs_rule(path: Path, after: str | None, label: str, n=4000, seed=5) -> None:
    """V90: the 90% variant's daily total against the rule's, with a day-block bootstrap of the mean difference."""
    from collections import defaultdict

    days = defaultdict(lambda: [0.0, 0.0, 0, 0, 0, 0])   # rule sum, variant sum, rule n, variant n, rule ng, var ng
    for r in csv.DictReader(open(path, encoding="utf-8-sig")):
        if after and r["time_utc"] <= after:
            continue
        d = days[r["time_utc"][:10]]
        if r.get("bought_by_rule") == "True" and r.get("closed") == "True" and num(r.get("ret_pct")) is not None:
            d[0] += num(r["ret_pct"])
            d[2] += 1
            d[4] += r["graduated"] != "True"
        v = num(r.get(V90))
        if v is not None:
            d[1] += v
            d[3] += 1
            d[5] += r["graduated"] != "True"
    keys = sorted(k for k, d in days.items() if d[2] or d[3])
    if len(keys) < 3:
        print(f"  V90 {label}: fewer than 3 days")
        return
    diffs = [days[k][1] - days[k][0] for k in keys]
    rng = random.Random(seed)
    boot = sorted(st.mean(rng.choice(diffs) for _ in diffs) for _ in range(n))
    lo, hi = boot[int(0.05 * n)], boot[int(0.95 * n)]
    rn, vn = sum(days[k][2] for k in keys), sum(days[k][3] for k in keys)
    rs, vs = sum(days[k][0] for k in keys), sum(days[k][1] for k in keys)
    print(f"  V90 {label}: {len(keys)} days; rule {rn} buys avg {rs / max(1, rn):+.1f} sum {rs:+.0f}, never graduated"
          f" {sum(days[k][4] for k in keys) / max(1, rn):.0%}; buy at 90% {vn} buys avg {vs / max(1, vn):+.1f} sum"
          f" {vs:+.0f}, never graduated {sum(days[k][5] for k in keys) / max(1, vn):.0%}; daily difference"
          f" {st.mean(diffs):+.0f} points [{lo:+.0f}, {hi:+.0f}]"
          + ("" if label != "F" else f"  -> {'WORTH A PAPER SWITCH' if lo > 0 else 'no: keep 85%'}"))


def decomposition(rows, label):
    n = len(rows)
    ng = [r for r in rows if r["ng"]]
    gr = [r for r in rows if not r["ng"]]
    print(f"  {label}: {n} buys, {len(ng)} never graduated ({len(ng) / n:.0%}), avg {st.mean(r['ret'] for r in rows):+.1f}"
          f" a trade after costs; never-graduates avg {st.mean(r['ret'] for r in ng):+.1f}, graduates"
          f" {st.mean(r['ret'] for r in gr):+.1f}; a perfect never-graduate filter would add"
          f" {-sum(r['ret'] for r in ng) / n:+.1f} points a trade")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--fresh", help="a newer `memebot export-shadow` CSV: the out-of-sample test F")
    args = ap.parse_args()
    S = shadow_rows(S_CSV)
    W = watch_rows()
    O = october_rows()
    print("== what the never-graduates cost")
    decomposition(S, "S")
    decomposition(W, "W")
    print(f"  O: {len(O)} graduates with climbs, avg {st.mean(r['ret'] for r in O):+.1f} a trade after costs")
    print("\n== pre-registered leads (screen: Fisher p < 0.05 and skip value > 0 on every set read)")
    sets = {"L1": [("S", S)], "L2": [("S", S)], "L3": [("S", S)], "L4": [("S", S), ("W", W)],
            "L5": [("W", W)], "L6": [("W", W)], "L7": [("W", W)], "L8": [("W", W)]}
    verdict = {}
    for name in LEADS:
        reads = [read_lead(name, rows, lab) for lab, rows in sets[name]]
        if name in ("L5", "L6", "L7", "L8"):
            desc, flag = lead_flag(name, O)
            fl = [r["ret"] for r in O if flag(r)]
            rest = [r["ret"] for r in O if flag(r) is False]
            if fl and rest:
                print(f"     O  cost side on graduates: flagged {len(fl)} avg {st.mean(fl):+.1f} vs rest {len(rest)}"
                      f" avg {st.mean(rest):+.1f} (skipping them gives up {sum(fl) / (len(fl) + len(rest)):+.1f}"
                      f" points a graduate)")
        ok = [x for x in reads if x]
        verdict[name] = bool(ok) and all(x["p"] < 0.05 and x["v"] > 0 for x in ok)
    print("  screen passed: " + (", ".join(k for k, v in verdict.items() if v) or "none"))
    exploratory(S, "S")
    print("\n== V90 (the lead from S's variant table; S is where it was found)")
    variant_vs_rule(S_CSV, None, "S")
    if args.fresh:
        F = shadow_rows(Path(args.fresh), after=S_LAST)
        print(f"\n== F: the fresh export, buys after {S_LAST} UTC")
        decomposition(F, "F")
        for name in LEADS:
            x = read_lead(name, F, "F")
            if not x:
                print(f"  {name} F  not enough rows with the feature")
                continue
            call = ("ADOPT AS A SHADOW SKIP" if x["p"] < 0.05 / len(LEADS) and x["lo"] > 0
                    else "plausible, keep measuring" if x["p"] < 0.05 and x["v"] > 0 else "no")
            print(f"     -> {call}")
        variant_vs_rule(Path(args.fresh), S_LAST, "F")


if __name__ == "__main__":
    main()
