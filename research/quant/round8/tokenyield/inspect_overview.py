"""Look at the holders-revenue overview (fundamentals, no prices): the biggest payers in the last year, by entity.

  python -I inspect_overview.py
"""
import json
import sys
from collections import defaultdict

sys.path.insert(0, __import__("os").path.dirname(__file__))
from common import HERE, SCRATCH  # noqa: E402

hold = json.loads((SCRATCH / "llama_overview/dailyHoldersRevenue.json").read_text())["protocols"]
ents = json.loads((HERE / "entities_mapped.json").read_text())
member = {}
for e in ents:
    for m in e["members"]:
        member[m] = e
tot = defaultdict(float)
for h in hold:
    e = member.get(h["name"])
    if e:
        tot[(e["kind"], e["slug"], e["gecko_id"])] += h.get("total1y") or 0
rows = sorted(tot.items(), key=lambda kv: -kv[1])
print("mapped entities with holders revenue in the last year > 0:", sum(v > 0 for _, v in rows))
for k, v in rows[:60]:
    print(f"{v/1e6:10.1f}M  {k}")
