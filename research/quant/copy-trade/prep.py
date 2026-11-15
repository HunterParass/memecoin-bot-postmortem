"""Research cache: one pickle a discovery day holding what ct.Day loaded (prices, buys, events), so experiments
don't rescan the pool files. `--synthetic` builds fake wallets from the real curve trades (plumbing test only).

  python prep.py [--synthetic] [days...]
"""

import pickle
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))
import qlab  # noqa: E402
import ct  # noqa: E402

CACHE = HERE / "cache"


class SynthLab:
    """qlab with wallets() faked from curve(): 20k wallets (Zipf), plus 40 planted 'insiders' who buy within 60 s of
    the trigger on coins that will graduate (a cheat by design: the pipeline must find them only from their past)."""

    def __init__(self, seed=1):
        self.rng = np.random.default_rng(seed)
        self.insiders = [f"INSIDER{i}" for i in range(40)]

    def __getattr__(self, k):
        return getattr(qlab, k)

    def wallets(self, day, mints=None, c=None):
        cv = qlab.curve(day, c=c)
        co = qlab.day_coins(day).drop_duplicates("mint").set_index("mint")
        cv = cv[cv.ts <= cv.mint.map(co.t60) + 3600].copy()
        n = len(cv)
        ids = np.minimum(self.rng.zipf(1.3, n), 20000)
        cv["wallet"] = ["W%d" % i for i in ids]
        cv["tok"] = cv.sol / cv.px.clip(lower=1e-15)
        rows = []
        for m, r in co.iterrows():
            if ct.isnum(r.g) and r.g - r.t60 < 7200 and self.rng.random() < 0.5:
                for w in self.rng.choice(self.insiders, 3, replace=False):
                    t = r.t60 + self.rng.uniform(0, 60)
                    rows.append({"mint": m, "ts": t, "wallet": w, "is_buy": True, "sol": 0.5, "px": r.px60,
                                 "tok": 0.5 / r.px60, "slot": 0, "tx_index": 0, "ord": -1})
        cv = pd.concat([cv, pd.DataFrame(rows)], ignore_index=True)
        cv["done"], cv["k"], cv["cfee"] = False, 1.0, 0.0
        return cv.sort_values(["mint", "ts"]).reset_index(drop=True)


def prep(day, lab=qlab, tag=""):
    out = CACHE / f"day{tag}_{day}.pkl"
    if out.exists():
        old = pickle.loads(out.read_bytes())
        if len(old["buys"]) or not lab.has_wallets():
            return out
    t = time.time()
    d = ct.Day(lab, day)
    blob = {"co": d.co, "curve": d.curve, "wcurve": d.wcurve, "g": d.g, "pool": d.pool, "events": d.events,
            "buys": d.buys()}
    tmp = out.with_suffix(".tmp")
    tmp.write_bytes(pickle.dumps(blob, protocol=5))
    tmp.replace(out)
    print(day, f"{time.time() - t:.0f}s", len(d.events), "events", len(blob["buys"]), "buys", flush=True)
    return out


class Cached(ct.Day):
    """A ct.Day rebuilt from prep's pickle."""

    def __init__(self, day, tag=""):
        b = pickle.loads((CACHE / f"day{tag}_{day}.pkl").read_bytes())
        self.lab, self.day = qlab, day
        self.co = b["co"]
        self.first = self.co.sort_values("t60").drop_duplicates("mint", keep="first").set_index("mint")
        self.curve, self.wcurve, self.g, self.pool = b["curve"], b["wcurve"], b["g"], b["pool"]
        self.events, self._buys = b["events"], b["buys"]

    def buys(self):
        return self._buys


if __name__ == "__main__":
    args = sys.argv[1:]
    syn = "--synthetic" in args
    args = [a for a in args if a != "--synthetic"]
    lab, tag = (SynthLab(), "_syn") if syn else (qlab, "")
    for d in args or qlab.days("discovery"):
        prep(d, lab, tag)
