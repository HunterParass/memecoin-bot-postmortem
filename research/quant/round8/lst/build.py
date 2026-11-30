"""Build the hourly table (PLAN.md sections 2-3) from fetch.py's downloads, and check the value series.

  python -I research/quant/round8/lst/build.py --raw <scratch>/r8lst/hist --out <scratch>/r8lst/table/hourly.npz

For each LST: V = Kamino's oracle price of the LST / of SOL at the same daily snapshot (00:00 UTC), linear in time
between snapshots; P = DefiLlama's USD price of the LST / of SOL at the same hour (both within 10 minutes of the
hour). Writes hours (hours since 1970) and, per LST, P and V (NaN where missing). Prints only checks of V (no prices,
no discounts): how well Kamino's JitoSOL value matches Jito's own, and whether each V only rises in small steps (a
pool value) rather than jumping around (a market price).
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))      # -I drops the script's folder; add it back
from common import LSTS  # noqa: E402

T0 = int(dt.datetime(2023, 10, 1, tzinfo=dt.timezone.utc).timestamp()) // 3600
T1 = int(dt.datetime(2026, 11, 30, 23, tzinfo=dt.timezone.utc).timestamp()) // 3600
CLEAN = dt.datetime(2024, 1, 1, tzinfo=dt.timezone.utc).timestamp() / 3600       # amendment, Nov 30 18:58
CLEAN_SOL = dt.datetime(2024, 10, 1, tzinfo=dt.timezone.utc).timestamp() / 3600


def kamino_series(raw: Path, name: str) -> dict[int, float]:
    out = {}
    for f in sorted((raw / "kamino").glob(f"{name}_*.json")):
        for h in json.loads(f.read_text())["history"]:
            px = h["metrics"].get("assetOraclePriceUSD")
            if px is None:
                continue
            t = int(dt.datetime.fromisoformat(h["timestamp"].replace("Z", "+00:00")).timestamp())
            out[t] = float(px)
    return out


def llama_series(raw: Path, name: str) -> dict[int, float]:
    out = {}
    for f in sorted((raw / "llama").glob(f"{name}_*.json")):
        coins = json.loads(f.read_text()).get("coins", {})
        for v in coins.values():
            for p in v["prices"]:
                h = int(round(p["timestamp"] / 3600))
                if abs(p["timestamp"] - h * 3600) <= 600:
                    out[h] = float(p["price"])
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    raw = Path(a.raw)
    hours = np.arange(T0, T1 + 1)
    sol_l = llama_series(raw, "SOL")
    sol_p = np.array([sol_l.get(int(h), np.nan) for h in hours])
    print(f"hours {len(hours)}; DefiLlama SOL present {np.isfinite(sol_p).mean():.1%}")
    # V of JitoSOL: Jito's own pool value (TVL / supply), daily snapshots, linear in time (amendment, Nov 30 18:58)
    j = json.loads((raw / "jito" / "stake_pool_stats.json").read_text())
    jt = np.array([dt.datetime.fromisoformat(x["date"].replace("Z", "+00:00")).timestamp() / 3600 for x in j["tvl"]])
    jv = np.array([x["data"] / 1e9 / y["data"] for x, y in zip(j["tvl"], j["supply"])])
    vj = np.interp(hours, jt, jv, left=np.nan, right=np.nan)
    kj = kamino_series(raw, "JitoSOL")
    arrays = {"hours": hours, "SOLUSD": sol_p}
    checks = {}
    for name, (_, _, res) in LSTS.items():
        if not res:
            continue
        if name == "JitoSOL":
            v_h = vj
            checks[name] = {"source": "Jito stats API", "days": len(jt)}
        else:
            # V_X = (Kamino's X oracle / Kamino's JitoSOL oracle) x V_JitoSOL, at Kamino's daily snapshots
            k = kamino_series(raw, name)
            ts = sorted(t for t in k if t in kj)
            if len(ts) < 30:
                print(f"{name}: only {len(ts)} Kamino days, skipped")
                continue
            vt = np.array(ts, float) / 3600
            rel = np.array([k[t] / kj[t] for t in ts])
            vv = rel * np.interp(vt, jt, jv)
            clean = vt >= CLEAN
            if name in ("mSOL", "bSOL") and clean.any():
                # Oct-Dec 2023 only (the depeg-event study): carried back from the first clean day at JitoSOL's growth
                first = np.argmax(clean)
                vv[~clean] = rel[first] * np.interp(vt[~clean], jt, jv)
            steps = np.diff(rel[clean]) / rel[clean][:-1]
            checks[name] = {"source": "Kamino X/JitoSOL oracle x Jito value", "days": len(ts),
                            "first": dt.datetime.utcfromtimestamp(ts[0]).date().isoformat(),
                            "rel_days_down_gt_1bp_from_2024": float((steps < -1e-4).mean()),
                            "rel_max_daily_move_bps_from_2024": float(np.abs(steps).max() * 1e4)}
            v_h = np.interp(hours, vt, vv, left=np.nan, right=np.nan)
        lp = llama_series(raw, name)
        p_usd = np.array([lp.get(int(h), np.nan) for h in hours])
        p = p_usd / sol_p
        arrays[f"P_{name}"] = p
        arrays[f"V_{name}"] = v_h
        checks[name]["hours_with_P_and_V"] = int(np.isfinite(p * v_h).sum())
    # Kamino's JitoSOL oracle / SOL oracle against Jito's own value, from 2024Q4 (when the two oracles agree)
    ks = kamino_series(raw, "SOL")
    kt = sorted(t for t in kj if t in ks and t / 3600 >= CLEAN_SOL)
    diff = np.array([(kj[t] / ks[t]) / np.interp(t / 3600, jt, jv) - 1 for t in kt]) * 1e4
    checks["kamino_vs_jito_bps_from_2024Q4"] = {"days": len(kt), "median": float(np.median(diff)),
                                               "p95_abs": float(np.percentile(np.abs(diff), 95))}
    print(json.dumps(checks, indent=1))
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(a.out, **arrays)
    with open(Path(__file__).resolve().parent / "value_checks.json", "w") as f:
        json.dump(checks, f, indent=1)
    print(f"wrote {a.out}")


if __name__ == "__main__":
    main()
