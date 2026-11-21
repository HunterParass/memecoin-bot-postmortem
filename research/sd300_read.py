"""The read of registered paper test SD300: the free-plan sudden-death filter as a flag on today's buys (registered
Nov 21 on the owner's "1"; frozen in research/PAPER_TEST_SD300_NOV21.md; the code is memebot/strategy/sd300.py).

- BEFORE THE READ IS DUE it prints mechanism only: decisions, buys scored, the share flagged, failed reads and their
  reasons, the record's size, the read's latency, pages and credits. Never a price, a return, or a graduation count
  of the flagged or kept buys (ideas.md section 1, the blinding rule).
- THE READ, once: at 1,500 counted closed rule buys (the first 1,500 closed in buy order, once no earlier counted
  buy is still open; counted = after the 7-day warm-up) or 45 days after counting starts, whichever comes first;
  under 300 at 45 days: INSUFFICIENT, final. The rule buys' results are the shadow book's (ret_pct, at the book's
  costs): the rows test T's read scores.
- GO: P < 0.05 (the share of 10,000 same-share random skips, flags shuffled within each day, seed 7, whose lift
  reaches the real one) AND the lift without the top 1% above zero. Reported with it: the lift's 90% interval (whole
  days resampled, 2,000, seed 7), the kept buys' own mean, the skip share, the never-graduate share among the
  skipped and the kept, the data gaps.
- The verdict and its lines go to sd300_test_verdict.json next to the journal (research/registry.py); later runs
  repeat them and add nothing new. A GO is not real money.

  python research/sd300_read.py                # on the home PC; or `memebot sd300`, or Telegram /research sd300
  python research/sd300_read.py --db copy.db   # a copied journal
"""

from __future__ import annotations

import argparse
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "research"))

import registry  # noqa: E402

from memebot.strategy import sd300 as S  # noqa: E402


def run(db: str, now: float, on: bool = True, shuffles: int = S.SHUFFLES):
    """(the verdict or None before the read is due, the mechanism lines, the read's own lines, the window read)."""
    rows, start, trades, size = S.load(db)
    if start is None:
        return None, S.mechanism_lines(rows, start, now, on=on), [], None
    w = S.window(rows, S.shadow_index(trades), start, now)
    lines = S.mechanism_lines(rows, start, now, w["closed"], size, on=on)
    if not w["due"]:
        return None, lines, [], None
    lines.append(f"  READY: the read is due on {w['how']}")
    verdict, more = S.verdict(w, shuffles)
    return verdict, lines, [f"THE READ of {S.NAME}, on {w['how']}:"] + more, w


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--db", help="the journal (default: config's storage.db_path)")
    ap.add_argument("--config", help="config.yaml (default: the repo's)")
    a = ap.parse_args(argv)
    on = True
    try:
        from memebot.config import load_config

        cfg = load_config(str(registry.config_file(a.config, ROOT / "config.yaml")))
        on = bool(getattr(cfg.paper_tests, S.TEST, False))
        db = a.db or cfg.storage.db_path
    except registry.RegistryError as exc:
        if not a.db:
            print(f"NOT READ: {exc}")
            return 1
        db = a.db
    if not Path(db).exists():
        print(f"no journal at {db}")
        return 1
    record = Path(db).parent / S.VERDICT_FILE
    try:
        with registry.lock(record):
            first = registry.first(record, S.NAME)
            if first:
                rows, start, trades, size = S.load(db)
                print(f"THE {S.NAME} VERDICT (first read, {first.get('run_utc')}, {first.get('buys')} buys): "
                      f"{first['verdict']}")
                print("\n".join(first.get("lines") or []))
                print("It was read once: nothing after it is scored. The test's mechanism since:")
                print("\n".join(S.mechanism_lines(rows, start, time.time(), None, size, on=on)))
                return 0
            verdict, lines, more, w = run(db, time.time(), on)
            print("\n".join(lines + more))
            if verdict is None:
                return 0
            print(f"  VERDICT: {verdict}")
            registry.save(record, S.NAME, {
                "verdict": verdict, "how": w["how"], "buys": len(w["read"]),
                "run_utc": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M"), "lines": more,
                "model_sha256": S.MODEL_SHA256})
            print(f"  written to {record}: later runs repeat it. Send this printout to Claude: the read is logged in "
                  f"research/EXPOSURE_LOG.md the same day.")
    except registry.RegistryError as exc:
        print(f"NOT READ: {exc}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
