"""Test V: does skipping the busiest coins pay? (registered Nov 12 on the owner's yes; the lead and its look at F:
research/STRATEGY_FAMILIES_NOV12.md, research/strategy_families_nov12.py, Ideas #397)

The lead, from F only (chosen on Sept 25 - Oct 8, scored once on Oct 9-16): skipping the rule's buys whose coin traded
100.6 SOL or more in the 5 minutes before the trigger raised the second half's mean a buy from +6.4% to +16.3% (kept
minus all +9.7 points, p < 0.001). F has been searched many times, so this is the one forward read, on buys nobody has
looked at (the blinded window from Oct 17).

EVERY CHOICE, frozen Nov 12 (the rule as written at 541f563, before the owner's remark of Nov 12 ~18:00 UTC about the
paper bot, logged in EXPOSURE_LOG.md; nothing here comes from that remark):
- DATA: the home PC's journal (config's storage.db_path, or --db), copied first (a consistent sqlite backup).
- POPULATION: the rule's buys the bot's own look could make (memebot/strategy/certify.eligible, as the certification
  counts: daytime only), triggered from START, closed and scored, with tape_vol_5m_sol recorded (pump.fun's trade list
  or, since Nov 6, the chain: either holds only trades before the trigger). A buy's result: the shadow book's ret_pct
  re-netted to the audited costs (SideCosts.realistic), as test C.
- THE RULE: SKIP a buy whose tape_vol_5m_sol >= CUT_SOL (F's first-half top third); KEEP the rest.
- READ ONCE: when the first N_READ such buys in trigger order are all closed, on those; or, if earlier, SETTLE_S
  after MAX_DAYS calendar days from START, on the closed ones (open ones are left out and counted). Under MIN_N then:
  INSUFFICIENT, final. Before the read a run prints counts only, never a result.
- PRIMARY: D = the kept buys' mean minus all buys' mean, points a buy; its one-sided p from PERMS re-draws of the
  kept labels within each UTC day of the buy (seed SEED): p < P_CUT and D > 0: SKIP BUSY PAYS. Else NOT SHOWN.
- VERDICTS: SKIP BUSY PAYS (a shadow skip line first, then the owner decides; nothing changes in trading from V
  alone), NOT SHOWN (nothing changes), INSUFFICIENT.
- REPORTED ONLY, printed only with the verdict: the skipped and kept buys' means, graduation shares and jackpot
  shares, and D split by the tape's source (tape_src: pump.fun's list, the chain).
- POWER (from F's spread): at 800 buys D must reach ~+4.5 points a buy; F's own +9.7 passes ~98% of the time, a true
  +5 about half; nothing passes 5%.
- The verdict goes to busy_test_verdict.json next to the journal (research/registry.py); later runs repeat it first.

  python research/busy_test.py                  # on the home PC; or Telegram /research busy
  python research/busy_test.py --db copy.db     # a copied journal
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

TEST = "V"
VERDICT_FILE = "busy_test_verdict.json"
START = datetime(2026, 10, 17, tzinfo=timezone.utc).timestamp()
CUT_SOL = 100.6
JACKPOT = 100.0
N_READ, MIN_N, MAX_DAYS = 800, 400, 60
DAY = 86400.0
SETTLE_S = 2 * DAY
OBS_FIELD = "tape_vol_5m_sol"
P_CUT, PERMS, SEED = 0.05, 4000, 13


def day_of(ts: float) -> str:
    return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%d")


def volume(t) -> float | None:
    v = t.features.get(OBS_FIELD)
    try:
        return None if v is None else float(v)
    except (TypeError, ValueError):
        return None


def rows_of(trades: list, eligible: list, real, c0) -> list[dict]:
    """The window's eligible buys with a volume, in trigger order: {busy, closed, ret, jack, grad, day, src}."""
    ok = {id(t) for t in eligible}
    out = []
    for t in sorted(trades, key=lambda t: t.ts):
        if id(t) not in ok or t.ts < START:
            continue
        v = volume(t)
        if v is None:
            continue
        row = {"busy": v >= CUT_SOL, "closed": bool(t.closed and t.ret_pct is not None),
               "day": day_of(t.entry_ts or t.ts), "src": t.features.get("tape_src") or "unknown"}
        if row["closed"]:
            grad = t.graduated_at is not None
            ret = real.renet(c0, t.ret_pct, grad) if real is not None and c0 is not None else t.ret_pct
            row.update(ret=ret, jack=ret >= JACKPOT, grad=grad)
        out.append(row)
    return out


def window(rows: list[dict], now: float) -> dict:
    end = START + MAX_DAYS * DAY
    inside = [r for r in rows if r["day"] < day_of(end)]
    first = inside[:N_READ]
    if len(first) == N_READ and all(r["closed"] for r in first):
        return {"due": True, "how": f"the first {N_READ} buys", "rows": first, "open": 0}
    if now >= end + SETTLE_S:
        return {"due": True, "how": f"{MAX_DAYS} days", "rows": [r for r in inside if r["closed"]],
                "open": sum(not r["closed"] for r in inside)}
    return {"due": False, "n": len(inside), "closed": sum(r["closed"] for r in inside),
            "days": max(0.0, (now - START) / DAY)}


def kept_minus_all(ret: np.ndarray, kept: np.ndarray, days: np.ndarray) -> tuple[float, float]:
    d = float(ret[kept].mean() - ret.mean()) if kept.any() else 0.0
    rng = np.random.default_rng(SEED)
    groups = [np.flatnonzero(days == x) for x in np.unique(days)]
    hits = 0
    for _ in range(PERMS):
        k = np.zeros(len(ret), dtype=bool)
        for g in groups:
            n = int(kept[g].sum())
            if n:
                k[rng.choice(g, n, replace=False)] = True
        hits += (float(ret[k].mean() - ret.mean()) if k.any() else 0.0) >= d - 1e-9
    return d, (hits + 1) / (PERMS + 1)


def read(rows: list[dict]) -> tuple[str, list[str]]:
    if len(rows) < MIN_N:
        return "INSUFFICIENT", [f"  {len(rows)} buys, under {MIN_N}: nothing changes"]
    ret = np.array([r["ret"] for r in rows], dtype=float)
    kept = np.array([not r["busy"] for r in rows])
    days = np.array([r["day"] for r in rows])
    d, p = kept_minus_all(ret, kept, days)
    lines = [f"  {len(rows)} buys; skipped {int((~kept).sum())} busy ones (5-minute volume >= {CUT_SOL:g} SOL); kept "
             f"minus all {d:+.2f} points a buy, p {p:.4f} within days (needs < {P_CUT} and above 0)"]
    for lab, m in (("skipped (busy)", ~kept), ("kept", kept)):
        if m.any():
            sub = [r for r, x in zip(rows, m) if x]
            grad, jack = sum(r["grad"] for r in sub) / len(sub), sum(r["jack"] for r in sub) / len(sub)
            lines.append(f"  reported only, {lab}: {int(m.sum())} buys, mean {ret[m].mean():+.1f}% a buy, graduated "
                         f"{grad:.0%}, jackpots {jack:.1%}")
    for src in sorted({r["src"] for r in rows}):
        m = np.array([r["src"] == src for r in rows])
        if m.sum() >= 30 and (kept & m).any():
            lines.append(f"  reported only, tape from {src}: {int(m.sum())} buys, kept minus all "
                         f"{ret[kept & m].mean() - ret[m].mean():+.2f} points a buy")
    return ("SKIP BUSY PAYS" if p < P_CUT and d > 0 else "NOT SHOWN"), lines


def run(d: dict, now: float) -> tuple[str | None, list[str]]:
    rows = rows_of(d["trades"], d["eligible"], d["real"], d["c0"])
    w = window(rows, now)
    if not w["due"]:
        return None, [f"V's window from {day_of(START)} (day {w['days']:.0f} of {MAX_DAYS}): {w['n']} buys with a "
                      f"volume, {w['closed']} closed; it reads at the first {N_READ} all closed or on day {MAX_DAYS}. "
                      "NOT READ YET: no result is shown before the read"]
    verdict, lines = read(w["rows"])
    left = f", {w['open']} still open (left out)" if w.get("open") else ""
    return verdict, [f"V, buys from {day_of(START)}, read on {w['how']} ({len(w['rows'])} buys{left})"] + lines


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
                print(f"THE V VERDICT (first read, {first['run_utc']}, {first['buys']} buys): {first['verdict']}")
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
