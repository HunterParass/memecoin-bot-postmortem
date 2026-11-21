"""x-hazard: the insider alarm on F (research/shadow_oct16.csv, Sep 25 - Oct 16, the bot's own live-recorded paths;
already read, allowed). The bot ran #179's alarm in watch mode: alarm_at_s / alarm_px_frac (the top holders at the
buy sold 10% of their bags: when, at what price as a share of the buy) and alarm120_* (the same, from 2 min after
the buy). Selling there, against today's result on the same buys. Output: out_f.txt."""

from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[4]
f = pd.read_csv(ROOT / "research" / "shadow_oct16.csv", low_memory=False)
print("rows", len(f))
cols = ["traded", "closed", "ret_pct", "policy_ret_pct", "graduated", "bought_by_rule", "decision", "alarm_at_s",
        "alarm_px_frac", "alarm120_at_s", "alarm120_px_frac", "insider_watch_pct", "price_5s_after_buy_frac",
        "minutes_to_graduation", "minutes_to_buy"]
print(f[cols].describe(include="all").T[["count", "unique", "top", "mean", "50%"]].to_string())
b = f[(f["traded"] == True) & (f["closed"] == True)].copy()  # noqa: E712
b["ret"] = pd.to_numeric(b["policy_ret_pct"], errors="coerce").fillna(pd.to_numeric(b["ret_pct"], errors="coerce"))
b["grad"] = b["graduated"].astype(str).str.lower().isin(["true", "1", "yes"])
print("closed trades", len(b), "graduated", b["grad"].mean().round(3), "mean ret", b["ret"].mean().round(2))
cost_rt = 1 - (1 - 0.0137) * (1 - 0.0137) + 0.0031   # a curve round trip at the audited costs (qlab.costs)
for col_at, col_px, name in (("alarm_at_s", "alarm_px_frac", "alarm (10% of the top bags sold)"),
                             ("alarm120_at_s", "alarm120_px_frac", "alarm from 120 s")):
    at = pd.to_numeric(b[col_at], errors="coerce")
    px = pd.to_numeric(b[col_px], errors="coerce")
    fired = at.notna() & px.notna()
    sale = (px * (1 - 0.0137) * (1 - 0.0137) - 0.0031 - 1) * 100
    gain = np.where(fired, sale - b["ret"], 0.0)
    ng = ~b["grad"]
    print(f"\n{name}: watched {b[col_at].notna().sum() if False else len(b)}, fired {fired.sum()} "
          f"(never-grads {int((fired & ng).sum())}/{int(ng.sum())}, graduates {int((fired & ~ng).sum())}/"
          f"{int((~ng).sum())})")
    print(f"  paired gain a buy {np.nanmean(gain):+.2f}; on never-grads caught {np.nanmean(gain[fired & ng]):+.1f} "
          f"each, on graduates sold {np.nanmean(gain[fired & ~ng]):+.1f} each; "
          f"alarm price median {px[fired].median():.2f} (never-grads {px[fired & ng].median():.2f}, "
          f"graduates {px[fired & ~ng].median():.2f}); seconds after the buy median {at[fired].median():.0f}")
