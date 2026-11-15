"""replicator: the disagreements, classified (cache/compare.parquet + cache/theirs_diag.parquet + the universe)."""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import qlab  # noqa: E402

pd.set_option("display.width", 250)
pd.set_option("display.max_columns", 30)
pd.set_option("display.max_rows", 200)

if __name__ == "__main__":
    m = pd.read_parquet(HERE / "cache" / "compare.parquet")
    td = pd.read_parquet(HERE / "cache" / "theirs_diag.parquet")
    co = qlab.coins()[["mint", "day", "created", "t60", "seen_ts", "cfee60", "seen_px"]].rename(
        columns={"t60": "t60_c", "seen_ts": "seen_ts_c"})
    m = m.merge(td, on=["mint", "day"], how="left").merge(co, on=["mint", "day"], how="left")
    m["age_h"] = (m["seen_ts_c"] - m["created"].fillna(m["t60_c"])) / 3600
    lo = m[m["_merge"] == "left_only"].copy()
    lo["reason"] = np.where(lo["age_h"] > 12, "older than 12 h at seen_ts (strat-pool skips)",
                            np.where(lo["trig_ts"] > np.minimum(lo["t60_c"], lo["seen_ts_c"]) + 7200,
                                     "trigger after t60 + 2 h", "other"))
    print("MINE ONLY by reason:")
    print(lo.groupby("reason").agg(n=("ret", "size"), mean=("ret", "mean"), sum_stakes=("ret", lambda s: s.sum() / 100)))
    print(lo[lo.reason != "older than 12 h at seen_ts (strat-pool skips)"][
        ["mint", "day", "seen_ts_c", "t60_c", "trig_ts", "entry_ts", "g", "why", "ret", "t_why", "age_h"]])
    ro = m[m["_merge"] == "right_only"]
    print("THEIRS ONLY:")
    print(ro[["mint", "day", "entry_ts_t", "exit_ts_t", "ret_t", "t_why", "t_entry_px"]])
    b = m[m["_merge"] == "both"].copy()
    b["d"] = b["ret"] - b["ret_t"]
    dif = b[(b["exit_ts"] - b["exit_ts_t"]).abs() > 1e-6].copy()
    dif["sale_dt_mine"] = dif["exit_ts"] - 2 - dif["g"]
    dif["sale_dt_theirs"] = dif["exit_ts_t"] - 2 - dif["g"]
    dif["agent_dt_theirs"] = dif["t_agent_dec"] - dif["g"]
    print("SHARED, different exit:", len(dif))
    print(pd.crosstab(dif["why"], dif["t_why"]))
    cols = ["mint", "day", "why", "t_why", "sale_dt_mine", "sale_dt_theirs", "agent_dt_theirs", "t_agent_found",
            "ret", "ret_t", "d"]
    print(dif.sort_values("d")[cols].to_string())
    print("shared trades: same exit", int(((b["exit_ts"] - b["exit_ts_t"]).abs() <= 1e-6).sum()),
          "| d over all shared", round(b["d"].mean(), 3), "sum stakes", round(b["d"].sum() / 100, 2))
    print("exit-label crosstab, all shared:")
    print(pd.crosstab(b["why"], b["t_why"]))
    dif.to_parquet(HERE / "cache" / "dif.parquet", index=False)
