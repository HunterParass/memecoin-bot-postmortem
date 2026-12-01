"""Debug helper for real_positions.py: how the daily amounts of one saved loop history move (no address printed).

  python -I research/quant/round8/multiply/inspect_real.py <scratch>/r8multiply/real/hist/loop000.json
"""

from __future__ import annotations

import json
import sys

h = json.load(open(sys.argv[1]))["history"]
prev = None
for x in h[-12:]:
    dep = [(z["mintAddress"][:4], z["amount"]) for z in x["deposits"]]
    bor = [(z["mintAddress"][:4], z["amount"]) for z in x["borrows"]]
    print(x["timestamp"][:10], dep, bor, x["refreshedStats"]["leverage"][:6] if isinstance(
        x["refreshedStats"]["leverage"], str) else x["refreshedStats"]["leverage"])
