"""Fit period only (PLAN.md 6): choose each test's hold H and kept patterns; write fit.json and frozen.json.

Every series is cut at the fit period's end (crypto 2024-01-01, SPY/QQQ 2016-01-01) before anything is computed.
Usage: R9CANDLES_RAW=<folder> python -I fit.py
"""
import json
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402
import engine as E  # noqa: E402
import study as S  # noqa: E402

FIT_REPS = 200
TALIB_SHA256 = {  # TA-Lib C sources read Dec 1, 2026 (branch main)
    "ta_CDL3BLACKCROWS.c": "84e208aaf18386c7dcbcf95d6400d1074a9ba4182e1bf70ff3d02218e31a921d",
    "ta_CDL3WHITESOLDIERS.c": "57825192044867b3d9f803da5ceabe2b7694834cc29bce527344fc850c27cb5b",
    "ta_CDLDARKCLOUDCOVER.c": "c62ceb76400e377757f363dc07c19c76a5261a1e6758628916b87f1a8f2a0f11",
    "ta_CDLDOJI.c": "7de5f57dde41c81930c54f22e36ab3f08155e361a85a7879b0a60070cdcca7b3",
    "ta_CDLENGULFING.c": "37d343d71f0df570cedf325b1462ff5258b3b157590068cb3c1158b9a21573ba",
    "ta_CDLEVENINGSTAR.c": "b0753025d4c44e29fd66b079777b314f63f4bbee5de1ec8aac4ce6a34a4fd32a",
    "ta_CDLHAMMER.c": "b27b0ed217dc3892af062102d863acd1ab30d8dba83296eb6123d7b55a9a27a4",
    "ta_CDLHANGINGMAN.c": "6d8c5b332d71f0b6cb03fb627fcc0f9d3e73c8af9ad0e6d58e85b9ef274e3d2a",
    "ta_CDLHARAMI.c": "7c379009cdee339409dbc056c070679bd183c5593a8b9c135eeac173178af957",
    "ta_CDLINVERTEDHAMMER.c": "2604239abd9ddd749f18a637c88f1ea91906cfc793ad6179f6bfbc4efc1d4fb4",
    "ta_CDLMORNINGSTAR.c": "9362e5ae2ac70a5eb2a5e0f20fb3a69f405dbb2f2d2165bb2364b87822a4aae8",
    "ta_CDLPIERCING.c": "979a621e596d188b1b76cf2c628450ee05c5fbb5dd5c120ff4d7f01d65a88bfe",
    "ta_CDLSHOOTINGSTAR.c": "40b68636ae9697f9656c0e5f006cff5da86f235bd686acf3dda19c938ea8f028",
    "ta_global.c": "1f6a5fe562f07d437b80d8970d12110b0b03c48833f66523aed98ebebd0e7869",
    "ta_utility.h": "255a606b0501e82057caa216b86a36165e2bb20fc7a339c792236af86003b3a1",
}


def main():
    t0 = time.time()
    fit, frozen = {"tables": {}, "tests": {}}, {"tests": {}}
    markets = {}
    for name, test in S.TESTS.items():
        mk = test["market"]
        if mk not in markets:
            m = S.build(mk, until="fit")
            sl, times, nlive = S.setup(m, "fit")
            tab = E.pattern_table(m, sl, times)
            markets[mk] = (m, sl, times, tab)
            fit["tables"][mk] = {"slots": len(sl), "bars": len(times), "patterns": tab}
            print(mk, "slots", len(sl), "bars", len(times), f"{time.time() - t0:.0f}s", flush=True)
        m, sl, times, tab = markets[mk]
        rng = np.random.default_rng(C.SEED)
        cands = {}
        for H in E.HOLDS:
            kept = [p for p in test["candidates"]
                    if tab[H][p].get("n", 0) >= S.MIN_SIGNALS and tab[H][p]["excess"] > 0]
            if not kept:
                cands[H] = {"kept": [], "score": None}
                continue
            ev = S.evaluate(m, sl, times, kept, test["rule"], H, FIT_REPS, rng)
            cands[H] = {"kept": kept, "D_hold": ev["D_hold"], "D_rand": ev["D_rand"],
                        "score": min(ev["D_hold"], ev["D_rand"]), "check_own_vs_run": ev["check_own_vs_run"]}
            print(f"  {name} H={H} kept={len(kept)} D_hold={ev['D_hold']:+.5f} D_rand={ev['D_rand']:+.5f}",
                  flush=True)
        scored = {H: c for H, c in cands.items() if c["score"] is not None}
        if scored:
            best = max(scored, key=lambda h: (scored[h]["score"], -h))
            frozen["tests"][name] = {**{k: test[k] for k in ("market", "rule", "label")}, "H": best,
                                     "patterns": scored[best]["kept"]}
        else:
            frozen["tests"][name] = {**{k: test[k] for k in ("market", "rule", "label")}, "H": None,
                                     "patterns": []}
        fit["tests"][name] = cands
    frozen.update({"seed": C.SEED, "alpha": S.ALPHA, "k": S.K_TESTS, "reps": 10000, "block_days": 20,
                   "code_sha256": S.code_hash(), "talib_sha256": TALIB_SHA256,
                   "universe_sha256": __import__("hashlib").sha256(
                       open(os.path.join(C.HERE, "universe.json"), "rb").read()).hexdigest()})
    json.dump(S.jsonable(fit), open(os.path.join(C.HERE, "fit.json"), "w"), indent=1)
    json.dump(S.jsonable(frozen), open(os.path.join(C.HERE, "frozen.json"), "w"), indent=1)
    for n, t in frozen["tests"].items():
        print(n, t["label"], "H =", t["H"], "patterns:", ", ".join(t["patterns"]))
    print(f"done in {time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()
