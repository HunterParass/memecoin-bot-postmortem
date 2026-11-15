"""replicator: the numbers for RESULTS.md from cache/decompose.parquet, cache/dif.parquet and cache/theirs.json."""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import qlab  # noqa: E402

pd.set_option("display.width", 250)

if __name__ == "__main__":
    dc = pd.read_parquet(HERE / "cache" / "decompose.parquet")
    fin = dc[dc.reading == "+agent_id=mine"]          # = FINAL (asserted in decompose.py)
    sp = dc[dc.reading == "STRATPOOL"]
    print(qlab.report("FINAL", fin.to_dict("records"), tried=2))
    e = qlab.evaluate(fin.to_dict("records"))
    print("weeks", e["week_means"])
    early = [d for d in qlab.days() if qlab.week_of(d) < "2026-08-24"]
    for name, part in (("earlier half", fin[fin.day.isin(early)]), ("later half", fin[~fin.day.isin(early)])):
        print(qlab.report(f"FINAL {name}", part.to_dict("records"), tried=2))
    print(fin.groupby("why").agg(n=("ret", "size"), mean=("ret", "mean")).round(2).to_dict("index"))
    # FINAL against strat-pool's own rows
    th = json.loads((HERE / "cache" / "theirs.json").read_text())
    theirs = pd.DataFrame(th["finalists"]["late-curve-99 stop20 tp1.7 day"]["disc"])
    m = fin.merge(theirs, on=["mint", "day"], how="outer", indicator=True, suffixes=("", "_t"))
    b = m[m._merge == "both"]
    d = b.ret - b.ret_t
    print("FINAL vs theirs:", m._merge.value_counts().to_dict(), "shared |d|>0.01:", int((d.abs() > 0.01).sum()),
          "sum d (stakes)", round(d.sum() / 100, 2))
    print(m[m._merge != "both"][["mint", "day", "_merge", "ret", "ret_t"]].to_string())
    print(b[(d.abs() > 0.01)].assign(d=d)[["mint", "day", "why", "ret", "ret_t", "d"]].sort_values("d").to_string())
    # BLIND's 68 agent-vs-deadline: the deadline reading or the agent's identity
    dif = pd.read_parquet(HERE / "cache" / "dif.parquet")
    x = dif[(dif.why == "agent") & (dif.t_why == "deadline")].copy()
    x["cause"] = np.where(x.t_agent_found, "deadline (their agent's next buy came after g+306)",
                          "agent identity (their rule found no agent)")
    print(x.groupby("cause").agg(n=("d", "size"), sum_points=("d", "sum"), mean=("d", "mean")).round(2))
