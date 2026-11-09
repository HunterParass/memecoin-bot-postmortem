"""Test C: does an organic crowd at the buy predict BOOST's jackpots? (registered Nov 7 on the owner's yes; the lead
and its proposal: research/RETAIL_BEHAVIOUR_NOV06.md, sections 4.3-4.4; Ideas #368)

The lead, from F only (research/retail_crowd_screen.py, chosen after looking): rule buys meeting 0 / 1 / 2 / 3 of three
crowd signs hit +100% or more 2.5% / 5.8% / 9.3% / 15.0% of the time. This is the one forward read of it.

EVERY CHOICE, frozen Nov 7, before any buy of its window exists:
- DATA: the home PC's journal (config's storage.db_path, or --db), copied first (a consistent sqlite backup).
- THE SCORE: how many of tape_buyers > 140, crowd_buyers > 52 and farm_share <= 3.67 hold (F's medians, frozen):
  tape_buyers from the curve's trades before the trigger (pump.fun's list or, since Nov 6, the chain: either holds
  nothing after the trigger), crowd_buyers and farm_share from the 180 s before the buy (crowd_at_buy). A buy without
  all three isn't scored. KNOWN LIMIT: farm_share counts a wallet as a farmer from the journal's whole late-buyer
  history, which grows (it isn't pruned): more farmers are found as it grows, so fewer buys meet that sign later. The
  cut stays F's. (REVIEW15: the drift can raise the registered z test's false alarms, not just lower its power: a
  trend in the score plus any trend in the jackpot rate reads as an effect. C1 below makes the test robust to it.)
- POPULATION: the rule's buys the bot's own look could make (memebot/strategy/certify.eligible, as the certification
  counts: daytime only, since it applies the rule's skips, the night skip among them), closed, with crowd_obs_at no
  later than OBS_SLACK_S after the buy. A buy's result:
  the shadow book's ret_pct (the fixed sale, as research/tail_study.py) re-netted to the audited costs
  (SideCosts.realistic); a JACKPOT is +100% or more.
- WINDOW: triggers from START, the first UTC midnight after the newest trigger T and M (research/
  nevergrad_entry_study.py) were read on, so no buy is in both tests (the proposal's cleaner option: T1 and M read
  tape_buyers too). Until T and M are read, C hasn't started.
- READ ONCE: when the first N_READ scored buys of the window are all closed, on those; or, if earlier, SETTLE_S after
  MAX_DAYS calendar days from START, on the window's closed scored buys (open ones are left out and counted). Fewer
  than MIN_N then: INSUFFICIENT, final, nothing changes. Before the read a run prints counts only, never a result.
- PRIMARY, both must hold: a one-sided Cochran-Armitage trend test of jackpots on the score, z > Z_CUT (p < 0.05),
  AND the 3-of-3 minus 0-of-3 jackpot rate's 90% bootstrap interval (DRAWS resamples within each group, SEED) above 0.
- VERDICTS: CROWD PREDICTS (both hold: build a shadow sizing line, then decide; nothing changes in trading from C
  alone), NOT SHOWN (anything else: nothing changes), INSUFFICIENT (above).
- REPORTED ONLY, printed only with the verdict: the mean a buy by score, the graduation share by score, jackpots
  among graduates by score, and what skipping 0 of 3 would have made.
- POWER (retail_crowd_screen.py --power): passes 3.2-3.6% of the time with no effect; at half of F's effect 47% /
  72% / 87% at 400 / 800 / 1,200 scored buys. ~8-9 weeks to 1,200 if the recorder answers on half the buys.
- AMENDED Nov 9, before C started (T and M unread; REVIEW15 C1, research/REVIEW15_STATS_NOV08.md section 2.1, the
  owner's yes; EXPOSURE_LOG.md, Amendments): the trend test's p comes from PERMS permutations of the scores WITHIN
  each UTC day of the buy (seed SEED), one-sided, and must be under P_CUT (0.05), in place of the normal z > Z_CUT.
  Buys share days: on F the score's day-to-day share of variance is 8.7%, and a day factor moving both the score and
  the jackpot rate made the registered z test pass 40-80% of the time with no effect inside a day; the within-day
  permutation keeps it at 2.5-4.2%. Power at half of F's effect: 87% / 75% / 58% at 1,200 / 900 / 600 (against 88% /
  78% / 60%). The AND with the gap's interval stays. z is still printed.
- The verdict goes to crowd_test_verdict.json next to the journal (research/registry.py); later runs repeat it first
  and print their own numbers as "after the verdict".

  python research/crowd_test.py                  # on the home PC; or Telegram /research crowd
  python research/crowd_test.py --db copy.db     # a copied journal
"""

from __future__ import annotations

import argparse
import math
import shutil
import sqlite3
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "research"))

import registry  # noqa: E402

TEST = "C"
VERDICT_FILE = "crowd_test_verdict.json"
ENTITIES_FILE = "entities_verdict.json"      # where T's and M's first decisive reads are kept
CUTS = {"tape_buyers": (">", 140.0), "crowd_buyers": (">", 52.0), "farm_share": ("<=", 3.67)}
JACKPOT = 100.0
N_READ, MIN_N, MAX_DAYS = 1200, 400, 60
DAY, SETTLE_S, OBS_SLACK_S = 86400.0, 86400.0, 10.0
Z_CUT, DRAWS, SEED = 1.645, 4000, 7
P_CUT, PERMS = 0.05, 4000   # C1 (Nov 9): the within-day permutation p replaces z > Z_CUT


def day_of(ts: float) -> str:
    return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%d")


def score(f: dict) -> int | None:
    """How many of the three signs hold; None unless all three were recorded."""
    n = 0
    for k, (op, cut) in CUTS.items():
        v = f.get(k)
        if v is None or (isinstance(v, float) and math.isnan(v)):
            return None
        n += (v > cut) if op == ">" else (v <= cut)
    return n


def start_after(entities: dict) -> float | None:
    """START: the first UTC midnight after the newest trigger T and M were read on; None until both are read."""
    ends = []
    for test in ("T", "M"):
        e = entities.get(test)
        if not e or not e.get("window"):
            return None
        ends.append(datetime.strptime(str(e["window"][1])[:10], "%Y-%m-%d").replace(tzinfo=timezone.utc))
    return max(ends).timestamp() + DAY


def window(trades: list, eligible: list, start: float, now: float, real, c0) -> dict:
    """The window's scored buys in trigger order, and what the read waits for. Each row: score, ret, jackpot, grad."""
    ok = {id(t) for t in eligible}
    rows, open_n, late_obs = [], 0, 0
    end = start + MAX_DAYS * DAY
    for t in sorted(trades, key=lambda t: t.ts):
        if id(t) not in ok or not start <= t.ts < end:
            continue
        s = score(t.features)
        if s is None:
            continue
        buy = t.entry_ts or t.ts
        obs = t.features.get("crowd_obs_at")
        if obs is None or obs > buy + OBS_SLACK_S:
            late_obs += 1
            continue
        if not t.closed or t.ret_pct is None:
            rows.append({"score": s, "closed": False})
            open_n += 1
            continue
        grad = t.graduated_at is not None
        ret = real.renet(c0, t.ret_pct, grad) if real is not None and c0 is not None else t.ret_pct
        rows.append({"score": s, "closed": True, "ret": ret, "jack": ret >= JACKPOT, "grad": grad,
                     "day": day_of(buy)})
    first = rows[:N_READ]
    if len(first) == N_READ and all(r["closed"] for r in first):
        return {"due": True, "how": f"the first {N_READ} scored buys", "rows": first, "open": 0,
                "late_obs": late_obs}
    if now >= end + SETTLE_S:
        closed = [r for r in rows if r["closed"]]
        return {"due": True, "how": f"{MAX_DAYS} days", "rows": closed, "open": open_n, "late_obs": late_obs}
    return {"due": False, "scored": len(rows), "closed": sum(r["closed"] for r in rows), "open": open_n,
            "late_obs": late_obs, "days": max(0.0, (now - start) / DAY)}


def trend_z(s: np.ndarray, j: np.ndarray) -> float:
    """Cochran-Armitage trend statistic: higher score, more jackpots (as retail_crowd_screen.py)."""
    p = j.mean()
    if p in (0.0, 1.0):
        return 0.0
    t = s - s.mean()
    return float((t * j).sum() / math.sqrt(p * (1 - p) * (t ** 2).sum()))


def perm_p(s: np.ndarray, j: np.ndarray, days: np.ndarray) -> float:
    """C1: the one-sided p of the trend from PERMS shuffles of the scores within each day (seed SEED). The z's
    denominator doesn't change under a shuffle, so the statistic is the sum of score x jackpot."""
    rng = np.random.default_rng(SEED)
    groups = [np.flatnonzero(days == d) for d in np.unique(days)]
    seen = float((s * j).sum())
    hits = 0
    for _ in range(PERMS):
        sp = s.copy()
        for g in groups:
            sp[g] = s[rng.permutation(g)]
        hits += float((sp * j).sum()) >= seen - 1e-9
    return (hits + 1) / (PERMS + 1)


def read(rows: list[dict]) -> tuple[str, list[str]]:
    """The verdict on the window's closed scored buys, and its lines."""
    if len(rows) < MIN_N:
        return "INSUFFICIENT", [f"  {len(rows)} scored buys, under {MIN_N}: nothing changes"]
    s = np.array([r["score"] for r in rows], dtype=float)
    j = np.array([r["jack"] for r in rows], dtype=float)
    z = trend_z(s, j)
    p = perm_p(s, j, np.array([r["day"] for r in rows]))
    top, bot = j[s == 3], j[s == 0]
    rng = np.random.default_rng(SEED)
    if top.size and bot.size:
        gaps = [rng.choice(top, top.size).mean() - rng.choice(bot, bot.size).mean() for _ in range(DRAWS)]
        lo, hi = np.percentile(gaps, [5, 95])
        gap = top.mean() - bot.mean()
    else:
        lo = hi = gap = float("nan")
    ok = p < P_CUT and lo > 0
    lines = [f"  {len(rows)} scored buys; trend p {p:.4f} within days (needs < {P_CUT}; z {z:+.2f}); 3 of 3 minus "
             f"0 of 3 jackpot rate "
             f"{gap:+.3f} [90% {lo:+.3f}, {hi:+.3f}] (needs the interval above 0)"]
    for k in range(4):
        m = s == k
        if not m.any():
            lines.append(f"  {k} of 3: no buys")
            continue
        g = m & np.array([r["grad"] for r in rows])
        ret = np.array([r["ret"] for r in rows])
        lines.append(f"  {k} of 3: {int(m.sum())} buys, jackpots {j[m].mean():.1%}; reported only: mean "
                     f"{ret[m].mean():+.1f}% a buy, graduated {g.sum() / m.sum():.1%}, jackpots among graduates "
                     f"{(j[g].mean() if g.any() else float('nan')):.1%}")
    ret = np.array([r["ret"] for r in rows])
    lines.append(f"  reported only: skipping 0 of 3 would have made {np.where(s > 0, ret, 0.0).mean():+.2f}% a buy "
                 f"against {ret.mean():+.2f}%")
    return ("CROWD PREDICTS" if ok else "NOT SHOWN"), lines


def load(db: str, config: str | None) -> dict:
    """The shadow book's trades and the eligible ones, from a consistent copy of the journal."""
    from memebot.cli import boost_book
    from memebot.config import load_config
    from memebot.portfolio.store import Store
    from memebot.strategy.certify import eligible

    cfg = load_config(config or str(ROOT / "config.yaml"))
    tmp = Path(tempfile.mkdtemp()) / "journal.db"
    src = sqlite3.connect(Path(db).resolve().as_uri() + "?mode=ro", uri=True)
    dst = sqlite3.connect(str(tmp))
    src.backup(dst)
    src.close()
    dst.close()
    try:
        store = Store(str(tmp))
        book = boost_book(cfg, store, api=None)
        trades = book.all_trades()
        out = {"trades": trades, "eligible": eligible(book, trades), "real": book.realistic_costs, "c0": book.costs}
        store.conn.close()
    finally:
        shutil.rmtree(tmp.parent, ignore_errors=True)
    return out


def run(d: dict, entities: dict, first: dict | None, now: float) -> tuple[str | None, list[str], str | None]:
    """(the verdict or None while not due, the lines to print, the window's description)."""
    start = start_after(entities)
    if start is None:
        return None, ["C HASN'T STARTED: it starts the first UTC midnight after T and M are read (/research "
                      "entities), so no buy is in both tests"], None
    w = window(d["trades"], d["eligible"], start, now, d["real"], d["c0"])
    desc = f"triggers from {day_of(start)}"
    left = f"; left out: {w['late_obs']} with the crowd read after the buy" + (
        f", {w['open']} still open" if w.get("open") else "")
    if not w["due"]:
        return None, [f"C's window from {day_of(start)} (day {w['days']:.0f} of {MAX_DAYS}): {w['scored']} scored "
                      f"buys, {w['closed']} closed; it reads at {N_READ} closed or on day {MAX_DAYS}{left}. "
                      "NOT READ YET: no result is shown before the read"], desc
    verdict, lines = read(w["rows"])
    return verdict, [f"C, {desc}, read on {w['how']} ({len(w['rows'])} buys){left}"] + lines, desc


def main(argv: list[str] | None = None) -> int:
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
    folder = Path(db).resolve().parent
    record = folder / VERDICT_FILE
    try:
        with registry.lock(record):
            first = registry.first(record, TEST)
            if first:
                print(f"THE C VERDICT (first read, {first['run_utc']}, {first['window']}, {first['buys']} buys): "
                      f"{first['verdict']}")
                print("The numbers below are after the verdict: reported only.\n")
            entities = registry.read(folder / ENTITIES_FILE)
            d = load(db, a.config)
            verdict, lines, desc = run(d, entities, first, time.time())
            print("\n".join(lines))
            if verdict is None:
                return 0
            print(f"  VERDICT: {verdict}" + (" (after the verdict: not a decision)" if first else ""))
            if not first:
                n = int(lines[1].split()[0])     # read()'s first line opens with the buy count
                registry.save(record, TEST, {"verdict": verdict, "window": desc, "buys": n,
                                             "run_utc": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M")})
                print(f"  written to {record}: later runs repeat it")
    except registry.RegistryError as exc:
        print(f"NOT READ: {exc}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
