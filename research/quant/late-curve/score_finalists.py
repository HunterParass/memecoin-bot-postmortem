"""The finalists' report lines on discovery, through finalists.py as the exam calls it. `fresh`: also rebuild two
days from qlab with no cache and compare the trades."""
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import data  # noqa: E402
import finalists as fin  # noqa: E402
import lc  # noqa: E402
import qlab  # noqa: E402

# this folder's variants (65 in search.REG, the 2 levels scored after that freeze in mech.py, 69 in
# search_poll.REG), strat-pool's 67 (the rule this one started from was chosen among those) and the auditor's 1
TRIED = 65 + 2 + 69 + 67 + 1

days = qlab.days("discovery")
print(qlab.report("BASELINE today's rule (eligible)", qlab.baseline(), 1))
got = {}
for name, fn in {**fin.REFERENCE, **fin.FINALISTS}.items():
    rows = [t for d in days for t in fn(qlab, d)]
    got[name] = rows
    print(qlab.report(name, rows, TRIED))
    a, b = data.halves(rows)
    print(qlab.report("   Aug 10-30", a, TRIED))
    print(qlab.report("   Aug 31 - Sep 13", b, TRIED))
    print("   weeks", qlab.evaluate(rows)["week_means"], "most open", lc.concurrency(rows),
          "2 at most:", round(lc.mean(lc.cap_positions(rows, 2)), 2))

if sys.argv[1:] == ["fresh"]:
    with tempfile.TemporaryDirectory() as tmp:
        lc.use_cache(Path(tmp))
        for d in ("2026-08-19", "2026-09-10"):
            for name, fn in fin.FINALISTS.items():
                new = {(t["mint"], round(t["entry_ts"], 3)): t["ret"] for t in fn(qlab, d)}
                old = {(t["mint"], round(t["entry_ts"], 3)): t["ret"] for t in got[name] if t["day"] == d}
                same = set(new) == set(old) and all(abs(new[k] - old[k]) < 1e-9 for k in new)
                print(f"fresh build {d} {name}: {len(new)} trades, the same as the cache: {same}")
