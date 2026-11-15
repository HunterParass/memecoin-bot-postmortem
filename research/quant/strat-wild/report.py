"""Every variant strat-wild tried (results/*.json), scored by qlab.report with the total count as `tried`."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wf  # noqa: E402
from wild import qlab  # noqa: E402

extra = int(sys.argv[1]) if len(sys.argv) > 1 else 0     # variants tried outside results/ (counted by hand)
allv = {}
for p in sorted(wf.RES.glob("*.json")):
    for name, v in json.loads(p.read_text()).items():
        allv[f"{p.stem}/{name}"] = v
tried = sum(1 for k in allv if "baseline_" not in k and "reference_" not in k) + extra
print(f"{tried} variants tried")
oos = set(wf.oos_days())
cdf = wf.wild.disc_coins()
base = wf.wild.baseline_rows(cdf, oos)
print(qlab.report("BASELINE (today's rule, the walk-forward days)", base, 1))
print(qlab.report("BASELINE (today's rule, all discovery)", wf.wild.baseline_rows(cdf), 1))
nb = len(base)
for k, v in allv.items():
    line = qlab.report(k, v["rows"], 1 if "baseline_" in k or "reference_" in k else tried)
    print(f"{line}; max open {v['max_open']}; {len(v['rows']) / max(nb, 1):.0%} of the rule's buy count")
