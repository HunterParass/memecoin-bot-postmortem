"""x-stop: load every day's eligible buys through the calibrated simulator's loader (exits/exitsim.py), cached here."""
import os, sys, pickle
from pathlib import Path
os.environ.setdefault("QLAB_HOLDOUT_FROM", "2099-12-31")
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
sys.path.insert(0, str(HERE.parents[1] / "exits"))
import qlab as lab  # noqa: E402
import exitsim as xs  # noqa: E402

xs.CACHE = HERE / "cache"


def coins():
    return xs.load(lab, lab.days("all"), verbose=False)


if __name__ == "__main__":
    ds = lab.days("all")
    print(len(ds), ds[0], ds[-1], flush=True)
    out = xs.load(lab, ds, verbose=True)
    print("coins", len(out), "graduated", sum(c["g"] is not None for c in out))
