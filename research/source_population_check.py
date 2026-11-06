"""Are the coins the bot triggers on since pump.fun blocked it the same kind of coins the edge was measured on?
(Nov 6: the owner asked whether something is wrong. MECHANISM ONLY: no result is read or printed.)

Since Oct 30 the home PC finds BOOST's coins on-chain (data/curve_feed.py, strategies.boost.scan_source=fallback):
pump.fun's board answers 403. research/ONCHAIN_DISCOVERY_OCT26.md section 3 lists how the chain's triggers can differ
from the board's: first seen earlier (at 60%), an age it often can't read (the 12 h age check then passes), a high it
only knows since it saw the coin (the below-peak check then passes), and coins the board never listed. The edge
(F, research/shadow_oct16.csv, Oct 2-16) was measured on the board's triggers only.

This compares the two populations on what they ARE, never on how they did: triggers and rule buys a day, the share
first seen under 62%, the share of unknown age and over 12 h old, the share read 0% below its high, and Mayhem coins.
It reads only these fields (ts, frac, the trigger features age_min, below_peak_pct, mayhem, scan_source, and the
decision's class): never a return, an exit, a sale's reason or whether a coin graduated.

  python research/source_population_check.py                        # the journal in config.yaml, from Oct 31
  python research/source_population_check.py --db data\\boost.db --since 2026-10-31
"""

from __future__ import annotations

import argparse
import csv
import json
import sqlite3
import statistics as st
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
F_CSV = ROOT / "research" / "shadow_oct16.csv"
F_START, F_END = "2026-10-02", "2026-10-17"   # F as the edge was measured: Oct 2-16
OLD_MIN = 12 * 60          # strategies.boost.max_age_hours (12): the board's triggers are never older
EARLY_FRAC = 0.62          # first seen within 2 points of the 60% trigger level


def _num(x) -> float | None:
    try:
        return None if x in (None, "", "None") else float(x)
    except (TypeError, ValueError):
        return None


def summary(rows: list[dict]) -> dict:
    """rows: {day, frac, age_min, below, mayhem, bought}. Counts and shares only."""
    if not rows:
        return {}
    days = Counter(r["day"] for r in rows)
    buys = Counter(r["day"] for r in rows if r["bought"])
    n = len(rows)
    ages = [r["age_min"] for r in rows]
    known = [a for a in ages if a is not None]
    below = [r["below"] for r in rows if r["below"] is not None]
    fracs = [r["frac"] for r in rows if r["frac"] is not None]
    return {"days": len(days), "triggers": n, "a_day": st.median(days.values()),
            "buys_a_day": st.median([buys.get(d, 0) for d in days]),
            "early": sum(f < EARLY_FRAC for f in fracs) / len(fracs) if fracs else None,
            "frac_median": st.median(fracs) if fracs else None,
            "age_unknown": (n - len(known)) / n, "age_over_12h": sum(a > OLD_MIN for a in known) / n,
            "below_zero": sum(b <= 0.0 for b in below) / len(below) if below else None,
            "below_median": st.median(below) if below else None,
            "mayhem": sum(bool(r["mayhem"]) for r in rows) / n}


def from_f(path: Path = F_CSV) -> list[dict]:
    out = []
    with open(path, newline="", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            if not F_START <= r["time_utc"] < F_END:
                continue
            out.append({"day": r["time_utc"][:10], "frac": _num(r.get("frac")), "age_min": _num(r.get("age_min")),
                        "below": _num(r.get("below_peak_pct")), "mayhem": r.get("mayhem") in ("True", "1", "true"),
                        "bought": r.get("bought_by_rule") in ("True", "1", "true")})
    return out


def from_journal(db: str, since: float) -> dict[str, list[dict]]:
    """{scan_source: rows} for the triggers from `since`, read-only."""
    from memebot.strategy.boost import decision_class

    con = sqlite3.connect(Path(db).resolve().as_uri() + "?mode=ro", uri=True)
    try:
        rows = con.execute("SELECT ts, data FROM shadow_trades WHERE ts >= ? ORDER BY ts", (since,)).fetchall()
    finally:
        con.close()
    out: dict[str, list[dict]] = {}
    for ts, data in rows:
        d = json.loads(data)
        f = d.get("features") or {}
        src = f.get("scan_source") or "unknown"
        out.setdefault(src, []).append({
            "day": datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%d"), "frac": _num(d.get("frac")),
            "age_min": _num(f.get("age_min")), "below": _num(f.get("below_peak_pct")), "mayhem": f.get("mayhem"),
            "bought": decision_class(d.get("decision")) in ("bought", "account")})
    return out


def table(pops: dict[str, dict]) -> list[str]:
    def pct(x):
        return "-" if x is None else f"{x:.0%}"

    def num(x, f="{:.0f}"):
        return "-" if x is None else f.format(x)
    lines = [f"{'':34}" + "".join(f"{k:>24}" for k in pops)]
    for label, key, fmt in [("days", "days", num), ("triggers", "triggers", num),
                            ("triggers a day (median)", "a_day", num), ("rule buys a day (median)", "buys_a_day", num),
                            ("first seen under 62%", "early", pct),
                            ("first seen at (median % of grad.)", "frac_median", lambda x: num(x and x * 100)),
                            ("age unknown", "age_unknown", pct), ("over 12 h old", "age_over_12h", pct),
                            ("read 0% below its high", "below_zero", pct),
                            ("below its high (median %)", "below_median", num), ("Mayhem", "mayhem", pct)]:
        lines.append(f"{label:34}" + "".join(f"{fmt(p.get(key)) if p else '-':>24}" for p in pops.values()))
    return lines


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--db", help="the journal (default: config.yaml's storage.db_path)")
    ap.add_argument("--config", default=str(ROOT / "config.yaml"))
    ap.add_argument("--since", default="2026-10-31", help="first UTC day to read (default: the day after the switch)")
    a = ap.parse_args(argv)
    db = a.db
    if not db:
        from memebot.config import load_config
        db = load_config(a.config).storage.db_path
    since = datetime.strptime(a.since, "%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp()
    pops = {"F (board)": summary(from_f())}
    for src, rows in sorted(from_journal(db, since).items()):
        pops[f"since {a.since[5:]} ({src})"] = summary(rows)
    print("BOOST triggers: the board's (F, Oct 2-16, where the edge was measured) against the journal's since "
          f"{a.since}, by how each was found. Counts and shares only: no result is read.")
    print("\n".join(table(pops)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
