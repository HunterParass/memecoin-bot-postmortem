"""replicator: my blind build against strat-pool's finalist, trade by trade (discovery). Reads cache/trades_BLIND.parquet
(run.py --reading BLIND) and cache/theirs.json (theirs.py)."""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import pandas as pd  # noqa: E402
import qlab  # noqa: E402

pd.set_option("display.width", 250)
pd.set_option("display.max_columns", 30)
pd.set_option("display.max_rows", 200)

NAME = "late-curve-99 stop20 tp1.7 day"

if __name__ == "__main__":
    mine = pd.read_parquet(HERE / "cache" / "trades_BLIND.parquet")
    mine = mine[mine["ret"].notna()]                 # rows run.py marks unpriced
    th = json.loads((HERE / "cache" / "theirs.json").read_text())
    theirs = pd.DataFrame(th["finalists"][NAME]["disc"])
    print(qlab.report("theirs", theirs.to_dict("records")))
    print(qlab.report("mine", mine.to_dict("records")))
    m = mine.merge(theirs[["mint", "day", "entry_ts", "exit_ts", "ret"]], on=["mint", "day"], how="outer",
                   suffixes=("", "_t"), indicator=True)
    print(m["_merge"].value_counts().to_dict())
    both = m[m["_merge"] == "both"].copy()
    both["d"] = both["ret"] - both["ret_t"]
    both["d_entry"] = both["entry_ts"] - both["entry_ts_t"]
    both["d_exit"] = both["exit_ts"] - both["exit_ts_t"]
    print("shared: same entry", (both.d_entry.abs() < 1e-6).sum(), "same exit", (both.d_exit.abs() < 1e-6).sum(),
          "|d ret|>0.01", (both.d.abs() > 0.01).sum(), "|d|>1", (both.d.abs() > 1).sum())
    print("shared mean diff", both.d.mean(), "sum", both.d.sum() / 100)
    print(both[both.d.abs() > 0.01].groupby("why").agg(n=("d", "size"), sum_d=("d", "sum")))
    m.to_parquet(HERE / "cache" / "compare.parquet", index=False)
