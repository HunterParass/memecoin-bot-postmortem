"""Build (and cache) every discovery day's decision samples: python build.py [s85|early|both] [--stop S]"""

import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wild  # noqa: E402
from wild import qlab  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("which", nargs="?", default="both")
ap.add_argument("--stop", type=float, default=wild.STOP_S)
ap.add_argument("--relabel", action="store_true", help="redo the cached days' pool exits (pools landed later)")
a = ap.parse_args()
cdf = wild.disc_coins()
if a.relabel:
    for early in {"s85": [False], "early": [True], "both": [False, True]}[a.which]:
        for d in qlab.days("discovery"):
            if (wild.CACHE / f"{'early' if early else 's85'}_{d}.parquet").exists():
                print(d, "redone, still unpriced:", wild.relabel(d, cdf, early), flush=True)
    raise SystemExit
kinds = {"s85": [False], "early": [True], "both": [False, True]}[a.which]
if True in kinds and not qlab.has_wallets():
    print("no wallets yet: the early universe waits")
    kinds = [k for k in kinds if not k]
for early in kinds:
    t0 = time.time()
    n = 0
    for d in qlab.days("discovery"):
        t = time.time()
        s = wild.day_samples(d, cdf, early=early, stop_s=a.stop)
        n += len(s)
        print(f"{'early' if early else 's85'} {d}: {len(s)} rows, {s['mint'].nunique() if len(s) else 0} coins, "
              f"{time.time() - t:.1f}s", flush=True)
    print(f"done: {n} rows in {time.time() - t0:.0f}s")
