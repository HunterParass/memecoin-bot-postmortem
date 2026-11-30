"""Fit, then score (PLAN.md sections 5-8).

  python -I research/quant/round8/lst/stage.py --table <scratch>/r8lst/table/hourly.npz --stage fit
      reads only Oct 2023 - Nov 30 2025; picks each variant's threshold; writes fit_results.json and frozen.json
  python -I research/quant/round8/lst/stage.py --table ... --stage score --raw <scratch>/r8lst/hist
      needs frozen.json committed; reads Dec 1 2025 - Nov 29 2026 once; writes score_results.json
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import subprocess
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))      # -I drops the script's folder; add it back
import sim  # noqa: E402


def hour(y, m, d) -> int:
    return int(dt.datetime(y, m, d, tzinfo=dt.timezone.utc).timestamp()) // 3600


EARLY = hour(2023, 10, 1)        # the depeg-event study's start (V approximate before Jan 2024)
FIT_LO, FIT_HI = hour(2024, 1, 1), hour(2025, 12, 1)
SCORE_LO, SCORE_HI = hour(2025, 12, 1), hour(2026, 11, 30)       # 364 days = 52 weeks
ALL = ("JitoSOL", "mSOL", "jupSOL", "bSOL", "dSOL", "hSOL", "vSOL", "bnSOL", "JSOL", "pSOL", "bbSOL", "dfdvSOL")


def day_str(day0_h: int, k: int) -> str:
    return dt.datetime.fromtimestamp((day0_h + 24 * k) * 3600, dt.timezone.utc).date().isoformat()


def summarize(D: sim.Data, res: dict) -> dict:
    tr = res["trades"]
    wk = sim.weekly(res["val"])
    weeks_with = len({(t["e"]) // 168 for t in tr})
    return {"trades": len(tr), "weeks_with_trades": weeks_with, "total_jitosol_units": res["total"],
            "by_lst": {x: sum(1 for t in tr if t["x"] == x) for x in sim.MAJORS if any(t["x"] == x for t in tr)},
            "mean_trade_bps": float(np.mean([t["r"] for t in tr]) * 1e4) if tr and "r" in tr[0] else None,
            "weeks": len(wk), "losing_trades": sum(1 for t in tr if t.get("r", 0) < 0)}


def fit(npz: dict) -> None:
    D = sim.Data(npz, FIT_LO, FIT_HI)
    out = {"period": "2024-01-01 to 2025-11-30", "hours": D.n, "dropped_by_filter": D.dropped,
           "describe": sim.describe(D, ALL),
           "describe_unfiltered": sim.describe(sim.Data(npz, FIT_LO, FIT_HI, clean=False), ALL), "grid": {}}
    frozen = {"written_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M"), "thresholds": {}}
    for v in (1, 2, 3):
        rows = []
        for thr in sim.GRID[v]:
            res = sim.run(D, v, thr)
            s = summarize(D, res)
            s["thr"] = thr
            rows.append(s)
            print(f"variant {v} thr {thr * 100:.2f}%: {s['trades']} trades in {s['weeks_with_trades']} weeks, "
                  f"total {s['total_jitosol_units'] * 1e4:+.1f} bps of the money", flush=True)
        best = max(rows, key=lambda r: (round(r["total_jitosol_units"], 12), r["thr"]))
        frozen["thresholds"][str(v)] = best["thr"]
        out["grid"][str(v)] = rows
    E = sim.Data(npz, EARLY, FIT_HI)
    ev = sim.events(E, ALL, EARLY)
    for e in ev:
        e["first_day"], e["last_day"] = day_str(EARLY, e["first_day"]), day_str(EARLY, e["last_day"])
    out["events"] = ev
    raw_ev = sim.events(sim.Data(npz, EARLY, FIT_HI, clean=False), ALL, EARLY)
    for e in raw_ev:
        e["first_day"], e["last_day"] = day_str(EARLY, e["first_day"]), day_str(EARLY, e["last_day"])
    out["events_unfiltered"] = raw_ev
    (HERE / "fit_results.json").write_text(json.dumps(out, indent=1))
    (HERE / "frozen.json").write_text(json.dumps(frozen, indent=1))
    print("frozen:", frozen)
    print(f"events (fit period, daily median >= 2%): {len(ev)}")
    for e in ev:
        print("  ", e)


def score(npz: dict, raw: Path) -> None:
    fz = HERE / "frozen.json"
    log = subprocess.run(["git", "-C", str(HERE), "log", "-1", "--format=%h %ci", "--", "frozen.json"],
                         capture_output=True, text=True).stdout.strip()
    if not log:
        sys.exit("frozen.json is not committed: commit it before scoring")
    frozen = json.loads(fz.read_text())
    print(f"frozen.json committed in {log}: {frozen['thresholds']}")
    D = sim.Data(npz, SCORE_LO, SCORE_HI)
    out = {"period": "2025-12-01 to 2026-11-29", "hours": D.n, "frozen": frozen, "frozen_commit": log,
           "dropped_by_filter": D.dropped, "describe": sim.describe(D, ALL),
           "describe_unfiltered": sim.describe(sim.Data(npz, SCORE_LO, SCORE_HI, clean=False), ALL), "variants": {}}
    vj0, vj1 = D.V["JitoSOL"][0], D.V["JitoSOL"][-1]
    for v in (1, 2, 3):
        thr = frozen["thresholds"][str(v)]
        res = sim.run(D, v, thr)
        s = summarize(D, res)
        wk = sim.weekly(res["val"])
        s["thr"] = thr
        s["P"] = sim.boot_p(wk)
        null = sim.random_null(D, v, res)
        s["random_null_share_ge_actual"] = float(np.mean(null >= res["total"])) if res["trades"] else None
        s["random_null_median_bps"] = float(np.median(null) * 1e4)
        s["extra_sol_on_10"] = float(10 * vj1 / vj0 * res["total"])
        s["passes"] = bool(res["total"] > 0 and s["P"] < 0.01 and s["weeks_with_trades"] >= 4
                           and s["random_null_share_ge_actual"] is not None
                           and s["random_null_share_ge_actual"] <= 0.05)
        s["trade_list"] = [{"lst": t["x"], "from": t.get("frm", "JitoSOL"),
                            "fill_utc": dt.datetime.fromtimestamp(int(D.h[t["e"]]) * 3600, dt.timezone.utc)
                            .strftime("%Y-%m-%d %H:00"), "rel_discount_at_fill_bps": round(t["rel_at_fill"] * 1e4, 1),
                            "return_bps": round(t["r"] * 1e4, 1) if "r" in t else None} for t in res["trades"]]
        out["variants"][str(v)] = s
        print(f"variant {v} (thr {thr * 100:.2f}%): {s['trades']} trades in {s['weeks_with_trades']} weeks, total "
              f"{res['total'] * 1e4:+.1f} bps = {s['extra_sol_on_10']:+.4f} SOL on 10 SOL; P = {s['P']:.3f}; random "
              f"runs >= actual: {s['random_null_share_ge_actual']}; passes: {s['passes']}", flush=True)
    # after the verdict (deciding nothing): the same frozen rules at 25 bps a swap leg
    keep = sim.C
    sim.C = 0.0025
    out["after_verdict_25bps_a_leg"] = {str(v): sim.run(D, v, frozen["thresholds"][str(v)])["total"]
                                       for v in (1, 2, 3)}
    sim.C = keep
    ev = sim.events(D, ALL, SCORE_LO)
    for e in ev:
        e["first_day"], e["last_day"] = day_str(SCORE_LO, e["first_day"]), day_str(SCORE_LO, e["last_day"])
    out["events"] = ev
    raw_ev = sim.events(sim.Data(npz, SCORE_LO, SCORE_HI, clean=False), ALL, SCORE_LO)
    for e in raw_ev:
        e["first_day"], e["last_day"] = day_str(SCORE_LO, e["first_day"]), day_str(SCORE_LO, e["last_day"])
    out["events_unfiltered"] = raw_ev
    out["passive_vs_jitosol_bps"] = {x: sim.hold_value(D, x) * 1e4 for x in ("mSOL", "jupSOL", "bSOL")}
    out["plain_sol_vs_jitosol_bps"] = float((vj0 / vj1 - 1) * 1e4)
    out["jitosol_growth_bps"] = float((vj1 / vj0 - 1) * 1e4)
    # dollars: Binance daily closes on the first and last scored day
    px = {}
    for sym in ("SOLUSDT", "BTCUSDT"):
        k = json.loads((raw / "binance" / f"{sym}_1d.json").read_text())
        closes = {dt.datetime.fromtimestamp(r[0] / 1000, dt.timezone.utc).date().isoformat(): float(r[4]) for r in k}
        px[sym] = {"2025-11-30": closes.get("2025-11-30"), "2026-11-29": closes.get("2026-11-29")}
    out["prices_usdt"] = px
    (HERE / "score_results.json").write_text(json.dumps(out, indent=1, default=float))
    print(json.dumps({k: out[k] for k in ("passive_vs_jitosol_bps", "plain_sol_vs_jitosol_bps", "jitosol_growth_bps",
                                          "after_verdict_25bps_a_leg", "prices_usdt")}, indent=1))
    print(f"events (score year): {len(ev)}")
    for e in ev:
        print("  ", e)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--table", required=True)
    ap.add_argument("--stage", choices=("fit", "score"), required=True)
    ap.add_argument("--raw")
    a = ap.parse_args()
    npz = dict(np.load(a.table))
    if a.stage == "fit":
        fit(npz)
    else:
        score(npz, Path(a.raw))


if __name__ == "__main__":
    main()
