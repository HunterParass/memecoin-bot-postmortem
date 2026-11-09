"""Test W: does the last few days' jackpot pattern pay over the next two? (registered Nov 9 on the owner's yes;
the idea and its look at F: research/week_pattern_check_nov09.py, Ideas #390)

The owner's idea: the crowd's link to the jackpots flips from week to week (research/JACKPOT_PREDICTOR_NOV08.md), so
learn the pattern early in the week and use it late in the week. On F (5 tries, Oct 2-14) it made nothing (kept
+9.5% a buy, all +9.5%); its one full Mon-Wed -> Thu-Fri week made +45% against +31%. This is the forward read.

EVERY CHOICE, frozen Nov 9, before any outcome in its window was read (EXPOSURE_LOG.md, tests):
- DATA: the home PC's journal (config's storage.db_path, or --db), copied first (a consistent sqlite backup).
- POPULATION: the rule's buys the bot's own look could make (memebot/strategy/certify.eligible, as the
  certification counts: daytime only), scored and closed. A buy's day is its buy's UTC day; its result the shadow
  book's ret_pct re-netted to the audited costs (SideCosts.realistic); a JACKPOT is +100% or more.
- WINDOW: buys from START (Oct 30 00:00 UTC, the chain era: the trigger finder and the tape from the chain since
  then). Already recorded, never read: no BOOST outcome from Oct 17 on has been looked at (EXPOSURE_LOG.md).
- THE RULE, in BLOCKS: learning days d-3..d-1, use days d and d+1, d = START + 3 days, then every 2 days. Learn on
  the learning days' buys that closed before day d began (what the bot would have known). For each feature in
  FEATURES recorded on 80%+ of them: the cut is their median, the gap the jackpot rate above the cut minus at or
  below it (8+ buys each side, else skipped). The feature with the biggest gap either way is the block's pattern
  (ties: the first in FEATURES); its side with more jackpots is the good side. Use days: KEEP a buy on the good side
  or without that feature; SKIP the rest.
- READ ONCE: when the first N_READ use-day buys of the window are all closed, on those; or, if earlier, SETTLE_S
  after MAX_DAYS calendar days from START, on the window's closed use-day buys (open ones are left out and
  counted). Fewer than MIN_N then: INSUFFICIENT, final. Before the read a run prints counts only, never a result.
- PRIMARY, two versions, each at P_CUT (0.025: the 5% split between them), PATTERN PAYS if either passes:
  (1) ROLLING: D = the kept use-day buys' mean minus all use-day buys' mean, in points a buy; its one-sided p from
  PERMS random re-draws of the same number of kept buys WITHIN each block (seed SEED), the share with D at least the
  real one. (2) THE OWNER'S: each ISO week's pattern learned the same way on its Mon-Wed buys that closed before
  Thursday began, used on its Thu-Fri buys; D and p the same, the draws within each week. Both on the read's buys.
  Within-block draws keep each block's days and size, so busy or lucky days can't fake it (REVIEW15's lesson for C).
  A pattern that flips at the week's turn is half caught by (1) and wholly by (2); one that lasts a few days
  whatever the calendar, the other way round.
- VERDICTS: PATTERN PAYS (build a shadow skip line, then decide; nothing changes in trading from W alone), NOT SHOWN
  (nothing changes), INSUFFICIENT (above).
- REPORTED ONLY, printed only with the verdict: the jackpot rates kept and skipped, each block's pattern and its D.
- POWER (from F's spread: a random half of 601 buys kept had D within about +-6 points 90% of the time): (1) at
  2,000 use-day buys must reach ~+4 points a buy; a true +5 passes ~70% of the time, +8 ~98%. (2) on the ~550
  Thu-Fri buys among them must reach ~+7.5; a true +8 ~55%, +14 (F's one week) ~96%. With nothing there, 5% in all.
  ~45-60 such buys a day: the read is early to mid December.
- The verdict goes to week_pattern_verdict.json next to the journal (research/registry.py); later runs repeat it.

  python research/week_pattern_test.py                  # on the home PC; or Telegram /research pattern
  python research/week_pattern_test.py --db copy.db     # a copied journal
"""

from __future__ import annotations

import argparse
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "research"))

import registry  # noqa: E402

TEST = "W"
VERDICT_FILE = "week_pattern_verdict.json"
START = datetime(2026, 10, 30, tzinfo=timezone.utc).timestamp()
DAY = 86400.0
LEARN_DAYS, USE_DAYS = 3, 2
JACKPOT = 100.0
COVER, MIN_SIDE = 0.80, 8
N_READ, MIN_N, MAX_DAYS = 2000, 600, 75
SETTLE_S = 2 * DAY
P_CUT, PERMS, SEED = 0.025, 4000, 7   # each of the two versions
# frozen copies of research/jackpot_predictor_study.py's RAW, DERIVED and breadth names (Nov 8), so a later edit there
# can't move this test
FEATURES = (
    "frac", "minutes_to_buy", "age_min", "below_peak_pct", "replies", "hour",
    "tape_buyers", "tape_buyers_5m", "tape_n_trades", "tape_avg_buy_sol", "tape_big_buy_5m_sol",
    "tape_vol_1m_sol", "tape_vol_5m_sol", "tape_net_5m_sol", "tape_sell_share", "tape_flipper_share",
    "tape_top1_share", "tape_top10_share", "tape_churn_per_wallet", "tape_buy_count_share_5m",
    "holders_creator_pct", "holders_top1_pct", "holders_top10_pct", "holders_program_pct",
    "creator_launches_seen", "creator_graduated_seen", "creator_rugged_seen",
    "climb_buyers", "climb_avg_buy", "climb_s", "climb_top1_pct", "climb_bundle", "climb_sell_pct",
    "held_buy_level_s", "insider_watch_pct", "grad_p",
    "tape_vol_1m_over_5m", "tape_net_over_vol_5m", "tape_buyers_5m_share", "tape_trades_per_buyer",
    "tape_vol_5m_per_buyer", "creator_grad_rate", "age_per_tape_buyer")


def num(x) -> float | None:
    if isinstance(x, bool):
        return float(x)
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return None if np.isnan(v) else v


def day_of(ts: float) -> str:
    return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%d")


def features(t) -> dict:
    """The trade's frozen features: its own record plus the ratios research/jackpot_predictor_study.py derives."""
    raw = {k: num(t.features.get(k)) for k in FEATURES}
    raw["frac"] = num(t.frac)
    raw["minutes_to_buy"] = (t.entry_ts - t.ts) / 60 if t.entry_ts else 0.0
    v1, v5, n5, b, b5, tr = (raw[k] for k in ("tape_vol_1m_sol", "tape_vol_5m_sol", "tape_net_5m_sol",
                                              "tape_buyers", "tape_buyers_5m", "tape_n_trades"))
    raw["tape_vol_1m_over_5m"] = v1 / v5 if v1 is not None and v5 else None
    raw["tape_net_over_vol_5m"] = n5 / v5 if n5 is not None and v5 else None
    raw["tape_buyers_5m_share"] = b5 / b if b5 is not None and b else None
    raw["tape_trades_per_buyer"] = tr / b if tr is not None and b else None
    raw["tape_vol_5m_per_buyer"] = v5 / b if v5 is not None and b else None
    la, gr = raw["creator_launches_seen"], raw["creator_graduated_seen"]
    raw["creator_grad_rate"] = gr / la if la and gr is not None else None
    raw["age_per_tape_buyer"] = raw["age_min"] / b if raw["age_min"] is not None and b else None
    return raw


def rows_of(trades: list, eligible: list, real, c0) -> list[dict]:
    """The window's eligible buys in buy order: {buy, day, closed, exit, ret, jack, f}."""
    ok = {id(t) for t in eligible}
    out = []
    for t in trades:
        buy = t.entry_ts or t.ts
        if id(t) not in ok or buy < START:
            continue
        closed = bool(t.closed and t.ret_pct is not None)
        ret = None
        if closed:
            grad = t.graduated_at is not None
            ret = real.renet(c0, t.ret_pct, grad) if real is not None and c0 is not None else t.ret_pct
        out.append({"buy": buy, "day": day_of(buy), "closed": closed, "exit": t.exit_ts, "ret": ret,
                    "jack": ret is not None and ret >= JACKPOT, "f": features(t)})
    return sorted(out, key=lambda r: r["buy"])


def pattern(learn: list[dict]) -> tuple[str, float, bool] | None:
    """(feature, cut, keep_above) from the learning buys, or None when no feature has enough buys on both sides."""
    best = None
    for k in FEATURES:
        xs = [(r["f"].get(k), r["jack"]) for r in learn]
        have = [(x, j) for x, j in xs if x is not None]
        if not learn or len(have) < COVER * len(learn):
            continue
        cut = float(np.median([x for x, _ in have]))
        above = [j for x, j in have if x > cut]
        below = [j for x, j in have if x <= cut]
        if len(above) < MIN_SIDE or len(below) < MIN_SIDE:
            continue
        gap = float(np.mean(above)) - float(np.mean(below))
        if best is None or abs(gap) > abs(best[1]):
            best = (k, gap, cut)
    if best is None:
        return None
    k, gap, cut = best
    return k, cut, gap > 0


def keep(r: dict, pat: tuple[str, float, bool] | None) -> bool:
    if pat is None:
        return True
    k, cut, above = pat
    x = r["f"].get(k)
    return x is None or (x > cut) == above


def blocks(rows: list[dict], end: float) -> list[dict]:
    """Each block: its use days, the pattern learned before them, and its use-day buys (closed or not)."""
    out = []
    d = START + LEARN_DAYS * DAY
    while d < end:
        learn = [r for r in rows if d - LEARN_DAYS * DAY <= r["buy"] < d and r["closed"] and r["exit"] is not None
                 and r["exit"] < d]
        use = [r for r in rows if d <= r["buy"] < d + USE_DAYS * DAY]
        pat = pattern(learn)
        out.append({"from": day_of(d), "pattern": pat, "learned_on": len(learn),
                    "use": [dict(r, keep=keep(r, pat)) for r in use]})
        d += USE_DAYS * DAY
    return out


def window(rows: list[dict], now: float) -> dict:
    """The use-day buys the read takes, and whether it is due."""
    end = START + MAX_DAYS * DAY
    bl = blocks(rows, end)
    use = [(i, r) for i, b in enumerate(bl) for r in b["use"] if r["buy"] < end]
    first = use[:N_READ]
    if len(first) == N_READ and all(r["closed"] for _, r in first):
        return {"due": True, "how": f"the first {N_READ} use-day buys", "use": first, "blocks": bl, "open": 0}
    if now >= end + SETTLE_S:
        return {"due": True, "how": f"{MAX_DAYS} days", "use": [(i, r) for i, r in use if r["closed"]],
                "blocks": bl, "open": sum(not r["closed"] for _, r in use)}
    return {"due": False, "use_n": len(use), "closed": sum(r["closed"] for _, r in use),
            "days": max(0.0, (now - START) / DAY)}


def kept_minus_all(ret: np.ndarray, kept: np.ndarray, blk: np.ndarray) -> tuple[float, float]:
    """(D, its one-sided p from PERMS re-draws of each block's kept count within the block, seed SEED)."""
    d = float(ret[kept].mean() - ret.mean()) if kept.any() else 0.0
    rng = np.random.default_rng(SEED)
    groups = [np.flatnonzero(blk == b) for b in np.unique(blk)]
    hits = 0
    for _ in range(PERMS):
        k = np.zeros(len(ret), dtype=bool)
        for g in groups:
            n = int(kept[g].sum())
            if n:
                k[rng.choice(g, n, replace=False)] = True
        hits += (float(ret[k].mean() - ret.mean()) if k.any() else 0.0) >= d - 1e-9
    return d, (hits + 1) / (PERMS + 1)


def read(use: list[tuple[int, dict]], bl: list[dict]) -> tuple[str, list[str]]:
    if len(use) < MIN_N:
        return "INSUFFICIENT", [f"  {len(use)} use-day buys, under {MIN_N}: nothing changes"]
    ret = np.array([r["ret"] for _, r in use], dtype=float)
    kept = np.array([r["keep"] for _, r in use])
    jack = np.array([r["jack"] for _, r in use], dtype=float)
    blk = np.array([i for i, _ in use])
    d, p = kept_minus_all(ret, kept, blk)
    od, op, oline = owners_version(use)
    lines = [f"  {len(use)} use-day buys in {len(np.unique(blk))} blocks; (1) ROLLING: kept {int(kept.sum())}, kept "
             f"minus all {d:+.2f} points a buy (kept {ret[kept].mean():+.1f}%, all {ret.mean():+.1f}%), p {p:.4f} "
             f"within blocks (needs < {P_CUT})", oline,
             f"  reported only: jackpots kept {jack[kept].mean():.1%}, skipped "
             f"{(jack[~kept].mean() if (~kept).any() else float('nan')):.1%}"]
    for i, b in enumerate(bl):
        m = blk == i
        if not m.any():
            continue
        pat = b["pattern"]
        what = "no pattern (all kept)" if pat is None else f"{pat[0]} {'>' if pat[2] else '<='} {pat[1]:.4g}"
        km = m & kept
        lines.append(f"  reported only: block from {b['from']} (learned on {b['learned_on']}): {what}; "
                     f"{int(m.sum())} buys, kept {int(km.sum())}, kept minus all "
                     f"{(ret[km].mean() - ret[m].mean()) if km.any() else 0.0:+.1f}")
    passed = [name for name, dd, pp in (("rolling", d, p), ("the owner's", od, op)) if pp < P_CUT and dd > 0]
    return ("PATTERN PAYS" if passed else "NOT SHOWN"), lines + (
        [f"  passed: {' and '.join(passed)}"] if passed else [])


def owners_version(use: list[tuple[int, dict]]) -> tuple[float, float, str]:
    """(2), the owner's: learn on each ISO week's Mon-Wed buys closed before Thursday began, use on its Thu-Fri buys.
    (D, p, its line)."""
    rows = [r for _, r in use]
    weeks: dict[tuple, list] = {}
    for r in rows:
        y, w, _ = datetime.fromtimestamp(r["buy"], tz=timezone.utc).isocalendar()
        weeks.setdefault((y, w), []).append(r)
    ret, kept, blk = [], [], []
    for wk, rs in enumerate(weeks.values()):
        wd = [datetime.fromtimestamp(r["buy"], tz=timezone.utc).weekday() for r in rs]
        thu = min((r["buy"] for r, x in zip(rs, wd) if x >= 3), default=None)
        if thu is None:
            continue
        thu0 = datetime.fromtimestamp(thu, tz=timezone.utc).replace(hour=0, minute=0, second=0).timestamp()
        learn = [r for r, x in zip(rs, wd) if x <= 2 and r["exit"] is not None and r["exit"] < thu0]
        pat = pattern(learn)
        for r, x in zip(rs, wd):
            if x in (3, 4):
                ret.append(r["ret"])
                kept.append(keep(r, pat))
                blk.append(wk)
    if not ret:
        return 0.0, 1.0, "  (2) THE OWNER'S, Mon-Wed -> Thu-Fri: no Thu-Fri buys in the read"
    r_, k_ = np.array(ret, dtype=float), np.array(kept)
    d, p = kept_minus_all(r_, k_, np.array(blk))
    return d, p, (f"  (2) THE OWNER'S, Mon-Wed -> Thu-Fri: {len(ret)} Thu-Fri buys in {len(set(blk))} weeks, kept "
                  f"{int(k_.sum())}, kept minus all {d:+.2f} points a buy, p {p:.4f} within weeks (needs < {P_CUT})")


def run(d: dict, now: float) -> tuple[str | None, list[str]]:
    rows = rows_of(d["trades"], d["eligible"], d["real"], d["c0"])
    w = window(rows, now)
    desc = f"buys from {day_of(START)}"
    if not w["due"]:
        return None, [f"W's window from {day_of(START)} (day {w['days']:.0f} of {MAX_DAYS}): {w['use_n']} use-day "
                      f"buys, {w['closed']} closed; it reads at {N_READ} closed or on day {MAX_DAYS}. NOT READ YET: "
                      "no result is shown before the read"]
    verdict, lines = read(w["use"], w["blocks"])
    left = f", {w['open']} still open (left out)" if w.get("open") else ""
    return verdict, [f"W, {desc}, read on {w['how']} ({len(w['use'])} buys{left})"] + lines


def main(argv: list[str] | None = None) -> int:
    from crowd_test import load  # the same consistent journal copy and the certification's eligible buys

    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--db", help="the journal (default: config's storage.db_path)")
    ap.add_argument("--config", help="config.yaml (default: the repo's)")
    a = ap.parse_args(argv)
    db = a.db
    if not db:
        from memebot.config import load_config
        try:
            db = load_config(str(registry.config_file(a.config, ROOT / "config.yaml"))).storage.db_path
        except registry.RegistryError as exc:
            print(f"NOT READ: {exc}")
            return 1
    if not Path(db).exists():
        print(f"no journal at {db}")
        return 1
    record = Path(db).resolve().parent / VERDICT_FILE
    try:
        with registry.lock(record):
            first = registry.first(record, TEST)
            if first:
                print(f"THE W VERDICT (first read, {first['run_utc']}, {first['buys']} buys): {first['verdict']}")
                print("The numbers below are after the verdict: reported only.\n")
            verdict, lines = run(load(db, a.config), time.time())
            print("\n".join(lines))
            if verdict is None:
                return 0
            print(f"  VERDICT: {verdict}" + (" (after the verdict: not a decision)" if first else ""))
            if not first:
                n = int(lines[1].split()[0]) if len(lines) > 1 else 0
                registry.save(record, TEST, {"verdict": verdict, "window": f"buys from {day_of(START)}", "buys": n,
                                             "run_utc": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M")})
                print(f"  written to {record}: later runs repeat it")
    except registry.RegistryError as exc:
        print(f"NOT READ: {exc}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
