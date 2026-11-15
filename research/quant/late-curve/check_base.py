"""The base case must be strat-pool's finalist 1, trade for trade."""
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "strat-pool"))
import data  # noqa: E402
import lc  # noqa: E402
import finalists as spf  # noqa: E402
import qlab  # noqa: E402

t = time.time()
coins = data.load()
print(len(coins), "coins", round(time.time() - t), "s")
mine = lc.run(coins, lc.params())
print(qlab.report("base (mine)", mine, 67))
lc.use_cache()
theirs = []
for d in qlab.days("discovery"):
    theirs += spf.FINALISTS["late-curve-99 stop20 tp1.7 day"](qlab, d)
print(qlab.report("strat-pool finalist 1", theirs, 67))
a = {(r["mint"], r["day"]): r for r in mine}
b = {(r["mint"], r["day"]): r for r in theirs}
print("only mine", len(set(a) - set(b)), "only theirs", len(set(b) - set(a)),
      "max |ret diff|", max(abs(a[k]["ret"] - b[k]["ret"]) for k in set(a) & set(b)))
