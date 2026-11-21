"""r2-live: are on_f.py's lifts on F jackpot luck? The same skips scored on the result clipped at +200%, and on the
graduation rate (kept minus all, points), which no jackpot moves. Reads on_f.py's tables from $R2LIVE_CACHE.

    python on_f_robust.py      writes out/on_f_robust.txt
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import live_parity as L  # noqa: E402
from on_f import SURV  # noqa: E402


def main() -> list[str]:
    out = []
    st = pd.read_csv(L.CACHE / "stack_flags.csv")
    st["ret_c"] = st["ret"].clip(upper=200.0)
    st["gr"] = st["grad"].astype(float) * 100
    for name, sub in (("the data's eligible buys, all 48 days", st),
                      ("the data's eligible buys, Aug 10 - Sep 24", st[st["day"] < "2026-09-25"]),
                      ("the data's eligible buys, the overlap Sep 25 - Oct 6", st[st["day"] >= "2026-09-25"])):
        out.append(f"{name}: {len(sub)}")
        for k, lab in SURV.items():
            keep = ~sub[k].to_numpy(bool)
            a, c, g = (L.lift(sub, keep, col, boot=1000) for col in ("ret", "ret_c", "gr"))
            out.append(f"  {lab}: lift {a['lift']:+.2f}; clipped at +200% {c['lift']:+.2f} ({c['lo90']:+.2f} to "
                       f"{c['hi90']:+.2f}); graduation rate kept minus all {g['lift']:+.1f} points ({g['lo90']:+.1f} "
                       f"to {g['hi90']:+.1f})")
    for which in ("rule", "look"):
        mt = pd.read_csv(L.CACHE / f"on_f_{which}.csv")
        mt["ret_c"] = mt["ret"].clip(upper=200.0)
        mt["gr"] = mt["grad"].astype(str).isin(["True", "1", "1.0"]).astype(float) * 100
        mt["s_gr"] = mt["s_grad"].astype(float) * 100
        out.append(f"F's {which} buys on the overlap that are also the data's eligible buys: {len(mt)}; F graduated "
                   f"{mt['gr'].mean():.0f}%, the data {mt['s_gr'].mean():.0f}% (agree "
                   f"{np.mean(mt['gr'] == mt['s_gr']):.0%})")
        for k, lab in SURV.items():
            keep = ~mt["s_" + k].to_numpy(bool)
            c, g = L.lift(mt, keep, "ret_c", boot=1000), L.lift(mt, keep, "gr", boot=1000)
            out.append(f"  {lab}: F clipped at +200% {c['lift']:+.2f} ({c['lo90']:+.2f} to {c['hi90']:+.2f}); F's "
                       f"graduation rate kept minus all {g['lift']:+.1f} points ({g['lo90']:+.1f} to {g['hi90']:+.1f})")
    return out


if __name__ == "__main__":
    text = "\n".join(main()) + "\n"
    (HERE / "out" / "on_f_robust.txt").write_text(text)
    print(text)
