"""Round 4, mood: the data, once (PLAN.md, "Data and blinding"). The stability study's own builders, unchanged, into
this folder's cache (md_common.use_stability).

  python md_data.py outcomes   # the mirror, the rule's outcomes + look prices on the 58 days (~6 min)
  python md_data.py features   # the population, labels, A / (e) / farmer features, frozen scores (~15 min, ~3 GB)
  python md_data.py adopt      # the registered fresh run's own scores and flags on Oct 7 - 16 (as the stability study)
  python md_data.py wf         # st_wf.py: the walk-forward scores ((e)_wf, the old days' reference line)
  python md_data.py buys       # cache/buys.parquet: the eligible buys with D, the outcome's known time, the flags

Nothing in this file computes a mood: buys.parquet holds the per-buy columns the mood scripts read.
"""
from __future__ import annotations

import sys

import md_common as S

S.use_stability()


def buys():
    """The eligible buys, one row each: day, period, week, mint, D (decision), exit_ts, known_ts (PLAN.md: the
    outcome is known at the shadow book's sale, exit_ts, + 60 s), ret, ret_look, grad, the (e) flag and score (the
    live rule's rolling 7-day 70th-percentile cut; the registered run's on the fresh days), A's frozen flag, and the
    old days' walk-forward (e) flag where st_wf.py has one."""
    import numpy as np
    import pandas as pd

    pop = pd.read_parquet(S.CACHE / "pop.parquet")
    assert "e_skip_mine" in pop, "run `md_data.py adopt` first"
    el = pop[pop["eligible"]].copy()
    S.check_days(el["day"])
    cols = ["mint", "day", "period", "week", "D", "entry_ts", "exit_ts", "g", "grad", "ret", "ret_look",
            "e_score", "e_cut", "e_cut_n", "e_skip", "A_score", "A_skip", "fast", "dead"]
    b = el[cols].copy()
    # the old walk-forward (st_wf.py (i), the research's own tables: Aug 17 - Oct 5, out of sample), a reference only
    w = pd.read_parquet(S.CACHE / "wf_i.parquet", columns=["mint", "day", "e_wf_score", "e_wf_skip", "A_wf_skip"])
    b = b.merge(w, on=["mint", "day"], how="left")
    b["known_ts"] = b["exit_ts"] + 60.0
    b = b.sort_values("D").reset_index(drop=True)
    late = b["known_ts"] >= S.BLIND_TS
    print(f"{len(b)} eligible buys ({(b['period'] == 'old').sum()} old, {(b['period'] == 'fresh').sum()} fresh); "
          f"no exit_ts: {int(b['exit_ts'].isna().sum())}; outcome known at or after Oct 17 00:00: {int(late.sum())}; "
          f"no (e) cut: {int(b['e_cut'].isna().sum())}")
    b.to_parquet(S.CACHE / "buys.parquet", index=False)


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "buys":
        buys()
    elif cmd == "wf":
        import st_wf
        st_wf.main()
    else:
        import st_data
        {"outcomes": st_data.outcomes, "features": st_data.features, "check": st_data.check,
         "adopt": st_data.adopt}[cmd]()
