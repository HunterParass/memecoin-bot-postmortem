"""Descriptive check of the accounting with real positions (PLAN.md section 8; after the verdict): list main-market
Kamino obligations whose first deposit is JitoSOL (one public-RPC getProgramAccounts call), take the largest, read
their daily history from Kamino's API, and over stretches where the JitoSOL deposited and the SOL borrowed did not
change except by interest, compare the real debt's growth with this study's lenders-based debt index.

  python -I research/quant/round8/multiply/real_positions.py --raw <scratch>/r8multiply/real list
  python -I research/quant/round8/multiply/real_positions.py --raw <scratch>/r8multiply/real fetch --n 30
  python -I research/quant/round8/multiply/real_positions.py --raw <scratch>/r8multiply/real compare
         --daily <scratch>/r8multiply/built/daily.csv --out real_positions.json

Privacy: obligation addresses stay in the scratch folder; only anonymised aggregates are written to the repository.
"""

from __future__ import annotations

import argparse
import base64
import json
import struct
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))      # -I drops the script's folder; add it back
from common import KAMINO, LSTS, MAIN, MAIN_SOL, SOL, Client  # noqa: E402
from solders.pubkey import Pubkey  # noqa: E402

KLEND = "KLend2g3cP87fffoy8q1mQqGKjrxjC8boSyAYavgmjD"
OBLIGATION_SIZE = 3344
DEP0 = 96            # deposits[0].deposit_reserve in an Obligation account
DEP_SIZE = 136       # one ObligationCollateral
BOR0 = DEP0 + 8 * DEP_SIZE + 24   # borrows[0].borrow_reserve (after 8 deposits, a u64 and a u128)


def list_obligations(c: Client, raw: Path) -> None:
    flt = [{"dataSize": OBLIGATION_SIZE}, {"memcmp": {"offset": 32, "bytes": MAIN}},
           {"memcmp": {"offset": DEP0, "bytes": LSTS["JitoSOL"][2]}}]
    r = c.rpc("getProgramAccounts", [KLEND, {"encoding": "base64", "filters": flt,
                                             "dataSlice": {"offset": 0, "length": BOR0 + 32}}])
    if "result" not in r:
        print("getProgramAccounts refused:", str(r.get("error"))[:200])
        return
    rows = []
    for x in r["result"]:
        d = base64.b64decode(x["account"]["data"][0])
        rows.append({"obligation": x["pubkey"], "tag": struct.unpack_from("<Q", d, 8)[0],
                     "jitosol_lamports": struct.unpack_from("<Q", d, DEP0 + 32)[0],
                     "second_deposit": d[DEP0 + DEP_SIZE:DEP0 + DEP_SIZE + 32] != bytes(32),
                     "borrow0_is_sol": str(Pubkey.from_bytes(d[BOR0:BOR0 + 32])) == MAIN_SOL})
    rows.sort(key=lambda z: -z["jitosol_lamports"])
    (raw / "obligations.json").write_text(json.dumps(rows))
    loops = [z for z in rows if z["borrow0_is_sol"] and not z["second_deposit"]]
    print(f"obligations with JitoSOL as first deposit: {len(rows)}; of them JitoSOL-only with SOL debt: "
          f"{len(loops)}; tags among those: {sorted({z['tag'] for z in loops})}")


def fetch(c: Client, raw: Path, n: int) -> None:
    rows = [z for z in json.loads((raw / "obligations.json").read_text())
            if z["tag"] == 1 and z["borrow0_is_sol"] and not z["second_deposit"]][:n]
    for i, o in enumerate(rows):
        f = raw / "hist" / f"loop{i:03d}.json"
        if f.exists():
            continue
        r = c.get(f"{KAMINO}/v2/kamino-market/{MAIN}/obligations/{o['obligation']}/metrics/history",
                  params={"env": "mainnet-beta", "start": "2024-11-01", "end": "2026-12-01"})
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(r.content if r.status_code == 200 else b"{}")
    print("fetched", len(rows))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", required=True)
    ap.add_argument("step", choices=["list", "fetch", "compare"])
    ap.add_argument("--n", type=int, default=30)
    ap.add_argument("--daily")
    ap.add_argument("--out")
    a = ap.parse_args()
    raw = Path(a.raw)
    raw.mkdir(parents=True, exist_ok=True)
    c = Client(gap=1.2, timeout=300)
    if a.step == "list":
        list_obligations(c, raw)
    elif a.step == "fetch":
        fetch(c, raw, a.n)
    else:
        compare(raw, Path(a.daily), Path(a.out))


def ann(x: pd.Series) -> float:
    """Mean daily log growth, as % a year."""
    return round(float(np.expm1(x.mean() * 365) * 100), 3)


def compare(raw: Path, daily: Path, out: Path) -> None:
    """Quiet days: the position held only JitoSOL against only SOL debt on both days, the JitoSOL amount did not
    change (beyond 1e-6 a day: the JitoSOL deposit itself earns a sliver of lending interest) and the debt rose by
    under 1% (interest only). On those days the debt's real growth is compared with
    this study's debt index over the same day, and Kamino's own valuation of the JitoSOL with Jito's pool value."""
    d = pd.read_csv(daily, parse_dates=["date"]).set_index("date")
    idx = d["main_SOL_idx"].shift(1)           # accrued up to 00:00 of each day (as in sim.load)
    idx_apy = d["main_SOL_idxapy"].shift(1)
    rows, lev = [], []
    for f in sorted((raw / "hist").glob("loop*.json")):
        h = json.loads(f.read_text()).get("history", [])
        prev = None
        for x in h:
            day = pd.Timestamp(x["timestamp"][:10])
            dep = [z for z in x.get("deposits", []) if float(z.get("amount", 0)) > 0]
            bor = [z for z in x.get("borrows", []) if float(z.get("amount", 0)) > 0]
            # older rows carry only the mint; in the main market the mint fixes the reserve
            ok = (len(dep) == 1 and dep[0]["mintAddress"] == LSTS["JitoSOL"][0] and len(bor) == 1
                  and bor[0]["mintAddress"] == SOL)
            cur = {"day": day, "coll": float(dep[0]["amount"]), "debt": float(bor[0]["amount"]),
                   "coll_sol": float(x["obligationSolValues"]["collateralValueSol"])} if ok else None
            if cur:
                lev.append(float(x["refreshedStats"]["leverage"]))
            if cur and prev and (day - prev["day"]).days == 1 and abs(cur["coll"] / prev["coll"] - 1) < 1e-6 \
                    and 1 <= cur["debt"] / prev["debt"] < 1.01:
                rows.append({"day": day, "pos": f.stem, "g_real": np.log(cur["debt"] / prev["debt"]),
                             "g_model": np.log(idx[day] / idx[prev["day"]]),
                             "g_stated": np.log(idx_apy[day] / idx_apy[prev["day"]]),
                             "kamino_value_vs_pool_bps":
                                 (cur["coll_sol"] / (cur["coll"] / 1e9) / d["V_JitoSOL"][day] - 1) * 1e4})
            prev = cur
    q = pd.DataFrame(rows).dropna()
    by_m = q.groupby(q["day"].dt.to_period("Q"))
    res = {"positions": int(q["pos"].nunique()), "quiet_position_days": int(len(q)),
           "leverage_of_real_loops": {"median": float(np.median(lev)), "p10": float(np.percentile(lev, 10)),
                                      "p90": float(np.percentile(lev, 90))} if lev else None,
           "all": {"real_debt_growth_pct_a_year": float(np.expm1(q["g_real"].mean() * 365) * 100),
                   "model_pct_a_year": float(np.expm1(q["g_model"].mean() * 365) * 100),
                   "stated_apy_pct_a_year": float(np.expm1(q["g_stated"].mean() * 365) * 100),
                   "kamino_jitosol_value_vs_pool_median_bps": float(q["kamino_value_vs_pool_bps"].median())},
           "by_quarter": {str(k): {"days": int(len(g)), "real": ann(g["g_real"]), "model": ann(g["g_model"]),
                                   "stated": ann(g["g_stated"])} for k, g in by_m}}
    out.write_text(json.dumps(res, indent=1))
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
