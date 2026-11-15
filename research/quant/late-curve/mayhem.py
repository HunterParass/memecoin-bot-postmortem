"""Mayhem / non-standard curves: the universe (poolsim.scanner_universe, as the bot's scanner) already leaves them
out, so "excluded" is how every line here is scored. This counts what is left out, and scores the 5-s look WITH
them (their curve's graduation price differs, so the 99% level is taken on the standard price: a rough view)."""
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import lc  # noqa: E402
import qlab  # noqa: E402

df = qlab.coins()
r85 = df[df["t85"].notna() & df["seen_ts"].notna()]
ns = r85[~r85["standard"].astype(bool)]
fee = r85[r85["cfee60"].fillna(0) > 100]
print(f"trigger coins that reached 85%: {len(r85)}; non-standard curve (Mayhem): {len(ns)} ({len(ns) / len(r85):.1%}), "
      f"graduated {ns['g'].notna().mean():.1%} (standard: {r85[r85['standard'].astype(bool)]['g'].notna().mean():.1%}); "
      f"creator fee over 1%: {len(fee)}")
print("k60 of the non-standard:", np.round(np.percentile(ns["k60"], [5, 25, 50, 75, 95]), 3))
