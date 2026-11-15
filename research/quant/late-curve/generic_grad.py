"""Context for the fills our own buy would complete: what ANY graduate of the universe pays a holder who got the
curve's last tokens at the graduation price (entry = G at g; the pool's 1.7x take-profit, else the agent sale)."""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import data  # noqa: E402
import lc  # noqa: E402
import qlab  # noqa: E402

coins = data.load()
p = lc.params()
rows = []
for c in coins:
    g = c["g"]
    if g is None or c.get("pts") is None or not len(c["pts"]) or int((g % 86400) // 3600) in lc.NIGHT:
        continue
    legs, kind = lc._pool_legs(c, p, g, lc.G, 2.0)
    if legs is None:
        continue
    px = sum(s * x for s, x, _, _ in legs)
    rows.append({"day": c["day"], "mint": c["mint"], "ret": qlab.net(lc.G, px, "amm")})
a, b = data.halves(rows)
print(qlab.report("every graduate, bought at the graduation price at g", rows, 1))
print("Aug 10-30", round(lc.mean(a), 2), "Aug 31 - Sep 13", round(lc.mean(b), 2))
