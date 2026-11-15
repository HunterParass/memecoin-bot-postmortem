"""replicator: from strat-pool's readings (STRATPOOL, rebuilt in finalists.py: it gives strat-pool's 1727 trades) to
the frozen finalist's (FINAL), one reading at a time, cumulative and alone; plus the trade-by-trade check of the
rebuild against strat-pool's own rows (cache/theirs.json)."""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))
import pandas as pd  # noqa: E402
import qlab  # noqa: E402
import finalists as F  # noqa: E402

STEPS = [("late_tp", False), ("judged_once", True), ("window_from", "seen"), ("night_by", "trigger"),
         ("agent_id", "mine")]
# and from FINAL back to the blind build's readings
BACK = [("deadline", False), ("stop_completed", "pool"), ("stop_past_time_stop", True), ("age12", False)]

if __name__ == "__main__":
    readings = {"STRATPOOL": dict(F.STRATPOOL)}
    cur = dict(F.STRATPOOL)
    for k, v in STEPS:
        cur = {**cur, k: v}
        readings[f"+{k}={v}"] = dict(cur)
        readings[f"STRATPOOL with only {k}={v}"] = {**F.STRATPOOL, k: v}
    assert cur == F.FINAL, (cur, F.FINAL)
    cur = dict(F.FINAL)
    for k, v in BACK:
        cur = {**cur, k: v}
        readings[f"FINAL +{k}={v}"] = dict(cur)
        readings[f"FINAL with only {k}={v}"] = {**F.FINAL, k: v}
    assert cur == F.BLIND, (cur, F.BLIND)
    pools = pd.read_parquet(HERE / "cache" / "pools.parquet")
    rows = {k: [] for k in readings}
    c = qlab.con()
    for d in qlab.days():
        co = qlab.day_coins(d)
        w = co[co["standard"] & co["seen_ts"].notna()]
        cv = qlab.curve(d, list(w["mint"]), c=c)
        prev = F.earlier_mints(qlab, d)
        for k, rd in readings.items():
            rows[k] += F.late_curve_trades(qlab, d, coins=co, curve=cv, pools=pools, prev_mints=prev, diag=True,
                                           reading=rd)
        print(d, flush=True)
    out = {}
    for k, r in rows.items():
        df = pd.DataFrame(r)
        ok = df[df["ret"].notna()]
        out[k] = ok
        e = qlab.evaluate(ok.to_dict("records"))
        print(f"{k:45s} n {e['n']:5d} mean {e['mean']:+.2f} (90% {e['lo90']:+.2f} to {e['hi90']:+.2f}) median "
              f"{e['median']:+.2f} wo1% {e['mean_wo_top1pct']:+.2f} stakes {e['sum_stakes']:+.1f} weeks "
              f"{e['weeks_up']}/{e['weeks']}")
    pd.concat([v.assign(reading=k) for k, v in out.items()]).to_parquet(HERE / "cache" / "decompose.parquet",
                                                                       index=False)
    th = json.loads((HERE / "cache" / "theirs.json").read_text())
    theirs = pd.DataFrame(th["finalists"]["late-curve-99 stop20 tp1.7 day"]["disc"])
    sp = out["STRATPOOL"]
    m = sp.merge(theirs, on=["mint", "day"], how="outer", indicator=True, suffixes=("", "_t"))
    both = m[m["_merge"] == "both"]
    print("rebuild vs strat-pool's own rows:", m["_merge"].value_counts().to_dict(),
          "max |d ret|", float((both["ret"] - both["ret_t"]).abs().max()),
          "max |d entry|", float((both["entry_ts"] - both["entry_ts_t"]).abs().max()),
          "max |d exit|", float((both["exit_ts"] - both["exit_ts_t"]).abs().max()))
