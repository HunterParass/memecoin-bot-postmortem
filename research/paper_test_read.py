"""The read of a registered paper test from the quant round: L99 (registered Nov 15 on the owner's "A";
everything is frozen in research/PAPER_TESTS_NOV15.md; the score is memebot/strategy/paper_tests.py's).

- BEFORE THE READ IS DUE it prints mechanism only: decisions, fills, failed fills, open trades, data gaps, timings.
  Never a price, a return or a win count (ideas.md section 1, the blinding rule).
- THE READ, once: at 150 closed trades (the first 150 in buy order, once no earlier buy is still open) or 60 days
  after the test's start, whichever comes first; under 30 closed trades at 60 days: INSUFFICIENT, final.
- GO: the day bootstrap's P(mean <= 0) under 0.05 AND the mean without the top 1% above zero (each failed buy's
  network fee is in the score); it also says whether the mean reaches the owner's +3% a trade. Else NO GO.
- The verdict and the lines printed with it go to l99_test_verdict.json next to the journal
  (research/registry.py); later runs repeat them and add nothing new. A GO is not real money.
- E120 has no read yet: its rule is built and checked, but it isn't running (research/PAPER_TESTS_NOV15.md).

  python research/paper_test_read.py l99                # on the home PC; or `memebot l99`, or Telegram /research l99
  python research/paper_test_read.py l99 --db copy.db   # a copied journal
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

from memebot.strategy import paper_tests as pt  # noqa: E402


def run(test: str, db: str, now: float, on: bool = True) -> tuple[str | None, list[str], list[str], dict | None]:
    """(the verdict or None before the read is due, the mechanism lines, the read's own lines, the window read)."""
    rows, start, notes = pt.load(db, test)
    lines = pt.mechanism_lines(test, rows, start, now, notes, on)
    if start is None:
        return None, lines, [], None
    w = pt.window(rows, start, now)
    if not w["due"]:
        return None, lines, [], None
    verdict, more = pt.verdict(w)
    return verdict, lines, [f"THE READ of {pt.TESTS[test]}, on {w['how']}:"] + more, w


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("test", choices=sorted(pt.TESTS))
    ap.add_argument("--db", help="the journal (default: config's storage.db_path)")
    ap.add_argument("--config", help="config.yaml (default: the repo's)")
    a = ap.parse_args(argv)
    name, on = pt.TESTS[a.test], True
    try:
        from memebot.config import load_config

        cfg = load_config(str(registry.config_file(a.config, ROOT / "config.yaml")))
        on = bool(getattr(cfg.paper_tests, a.test, False))
        db = a.db or cfg.storage.db_path
    except registry.RegistryError as exc:
        if not a.db:
            print(f"NOT READ: {exc}")
            return 1
        db = a.db
    if not Path(db).exists():
        print(f"no journal at {db}")
        return 1
    record = Path(db).parent / pt.VERDICT_FILES[a.test]
    try:
        with registry.lock(record):
            first = registry.first(record, name)
            if first:
                rows, start, notes = pt.load(db, a.test)
                print(f"THE {name} VERDICT (first read, {first.get('run_utc')}, {first.get('trades')} trades): "
                      f"{first['verdict']}")
                print("\n".join(first.get("lines") or []))
                print("It was read once: nothing after it is scored. The test's mechanism since:")
                print("\n".join(pt.mechanism_lines(a.test, rows, start, time.time(), notes, on)))
                return 0
            verdict, lines, more, w = run(a.test, db, time.time(), on)
            print("\n".join(lines + more))
            if verdict is None:
                return 0
            print(f"  VERDICT: {verdict}")
            registry.save(record, name, {
                "verdict": verdict, "how": w["how"], "trades": len(w["read"]),
                "run_utc": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M"), "lines": more})
            print(f"  written to {record}: later runs repeat it. Send this printout to Claude: the read is logged in "
                  f"research/EXPOSURE_LOG.md the same day.")
    except registry.RegistryError as exc:
        print(f"NOT READ: {exc}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
