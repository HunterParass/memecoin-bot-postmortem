"""replicator: strat-pool's finalist re-run through its own functions (poolsim/families, its cache), with each trade
labelled by how it ended and the agent wallet strat-pool found, for the comparison."""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE.parent / "strat-pool"))
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import qlab  # noqa: E402
import families as fam  # noqa: E402
import poolsim as ps  # noqa: E402

if __name__ == "__main__":
    rows = []
    for d in qlab.days():
        coins = ps.load_day(d, qlab)
        for c in coins:
            e = ps.eoc_entry(c, 0.99)
            if e is None:
                continue
            dec, ets, epx = e
            if ps.night(ets):
                continue
            ex = ps.position_exit(c, {"kind": "tp", "x": 1.7, "then": fam.AGENT}, ets, epx, dec, curve_drop=0.20)
            if ex is None:
                rows.append({"mint": c["mint"], "day": d, "t_entry_ts": ets, "t_why": "unpriced"})
                continue
            g = c["g"]
            why = "?"
            agent_w, agent_dec = None, None
            if c.get("pts") is not None:
                idx = ps.agent_index(c)
                if len(idx):
                    agent_w = int(c["pwal"][idx[0]])
                    ats = c["pts"][idx]
                    j = int(np.searchsorted(ats, g + 294.0, side="left"))
                    agent_dec = float(ats[j]) if j < len(ats) else None
            if ex["venue"] == "curve":
                why = "time stop" if abs(ex["exit_ts"] - (dec + 7202.0)) < 1e-6 else "stop"
            else:
                sale = ex["exit_ts"] - 2.0
                if agent_dec is not None and abs(sale - agent_dec) < 1e-6 and agent_dec <= g + 306:
                    why = "agent"
                elif abs(sale - (g + 306.0)) < 1e-6:
                    why = "deadline"
                else:
                    why = "take-profit"
            rows.append({"mint": c["mint"], "day": d, "t_entry_ts": ets, "t_entry_px": epx, "t_exit_ts": ex["exit_ts"],
                         "t_exit_px": ex["exit_px"], "t_venue": ex["venue"], "t_why": why,
                         "t_agent_found": agent_w is not None, "t_agent_dec": agent_dec,
                         "t_ret": qlab.net(epx, ex["exit_px"], ex["venue"])})
        print(d, flush=True)
    pd.DataFrame(rows).to_parquet(HERE / "cache" / "theirs_diag.parquet", index=False)
