"""Fit period only (Jan 2024 - Nov 2025): how DefiLlama's hourly LST/SOL ratio goes wrong. A real price can't sit far
above the value (anyone can mint at value, fee 0-0.1%), so readings above value + 30 bps are bad prints; and if an
LST's USD price lags SOL's, the measured discount follows SOL's last move.

  python -I research/quant/round8/lst/noise_fit.py --table <scratch>/r8lst/table/hourly.npz
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))      # -I drops the script's folder; add it back
import sim  # noqa: E402
from stage import FIT_HI, FIT_LO  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--table", required=True)
    a = ap.parse_args()
    npz = dict(np.load(a.table))
    m = (npz["hours"] >= FIT_LO) & (npz["hours"] < FIT_HI)
    D = sim.Data(npz, FIT_LO, FIT_HI)
    sol = npz["SOLUSD"][m]
    r1 = np.full(D.n, np.nan)
    r1[1:] = sol[1:] / sol[:-1] - 1
    out = {}
    for n in sim.MAJORS:
        d = D.d[n]
        usd = D.P[n] * sol
        same = np.full(D.n, False)
        same[1:] = np.abs(usd[1:] / usd[:-1] - 1) < 1e-7
        ok = np.isfinite(d) & np.isfinite(r1)
        row = {"hours": int(ok.sum()), "share_premium_gt_30bps": float((d[ok] < -0.003).mean()),
               "share_discount_gt_30bps": float((d[ok] > 0.003).mean()),
               "corr_d_with_sol_last_hour_return": float(np.corrcoef(d[ok], r1[ok])[0, 1]),
               "share_usd_price_unchanged_from_previous_hour": float(same[ok].mean()), "by_sol_move": {}}
        for lo, hi in ((0, 0.005), (0.005, 0.01), (0.01, 0.02), (0.02, 1)):
            b = ok & (np.abs(r1) >= lo) & (np.abs(r1) < hi)
            if b.sum() < 20:
                continue
            row["by_sol_move"][f"{lo * 100:g}-{hi * 100:g}%"] = {
                "hours": int(b.sum()), "sd_bps": float(np.std(d[b]) * 1e4),
                "share_premium_gt_30bps": float((d[b] < -0.003).mean()),
                "share_discount_gt_100bps": float((d[b] > 0.01).mean())}
        out[n] = row
    print(json.dumps(out, indent=1))
    (Path(__file__).resolve().parent / "noise_fit.json").write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
