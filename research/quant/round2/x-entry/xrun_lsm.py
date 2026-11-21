"""x-entry: the least-squares Monte Carlo entry (xlsm.py), walk-forward, 8 variants (ridge or a small GBM; deadline
1 or 2 min; forced buy or skip at the deadline). Writes out/lsm.txt and cache/lsm_pol.parquet."""
import json
import sys
from pathlib import Path

import pandas as pd

import xlsm
import xpol

HERE = Path(__file__).resolve().parent

if __name__ == "__main__":
    uni = sys.argv[1] if len(sys.argv) > 1 else "elig"
    tag = "" if uni == "elig" else "_" + uni.replace(":", "_")
    ct, st = xpol.load(uni)
    oos = xpol.oos_mask(ct)
    lines, pols = [], {}
    for kind in ("ridge", "gbm"):
        for kh in (12, 24):
            for fb in ("buy", "skip"):
                pol, bought, waits = xlsm.walk(ct, st, k_h=kh, fallback=fb, kind=kind, lam=30.0)
                p = xpol.paired(ct, pol, mask=oos)
                ex = xpol.excess(ct[oos], pd.DataFrame({"pol": pol, "bought": bought})[oos])
                name = f"lsm_{kind}_k{kh}_{fb}"
                pols[name] = pol
                lines.append(xpol.fmt(name, p, f", bought {bought[oos].mean():.0%}, excess {ex:+.2f}"))
                lines.append("    by fold " + json.dumps(p["by_week"]) + "  share not bought at the look " +
                             json.dumps({k: round(v, 2) for k, v in waits.items()}))
                print(lines[-2])
                print(lines[-1], flush=True)
    (HERE / "out" / f"lsm{tag}.txt").write_text("\n".join(lines) + "\n")
    pd.DataFrame(pols).to_parquet(HERE / "cache" / f"lsm_pol{tag}.parquet")
