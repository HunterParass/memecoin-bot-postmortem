"""x-entry: the two leads that survive on the LOOK universe, taken apart and stressed (on the look universe, both
parts, all with the look's own fill as the reference under the same stress):
  confirm  after the look, buy at the first 5-s scan within 30 s whose 30-s momentum is +3% or more; else skip;
  level96  after the look, buy at the first 5-s scan within 60 s that sees 96% or more; else skip.
For each: which scan it buys at, where the gain comes from (the skipped coins vs the bought ones), the same-share
random-skip test, the fill stresses (a slower buy, the dearest trade of the fill window). Writes out/lead.txt."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

import xlookbuild
import xpol
import xsim
import xstress

HERE = Path(__file__).resolve().parent


def main():
    ct, st = xpol.load("look")
    oos = xpol.oos_mask(ct)
    k = st["k"].to_numpy()
    rules = {"confirm": ((st["mom30"].to_numpy() >= 0.03) & (k >= 1), 6, "skip"),
             "level96": (st["x"].to_numpy() >= 0.96, 12, "skip")}
    coins = xlookbuild.look_coins()
    lines = [f"look universe: {len(ct)} coins priced at the look; OOS {oos.sum()}"]
    for name, (cond, kh, fb) in rules.items():
        r = xpol.run_policy(ct, st, cond, kh, fb)
        lines.append(f"\n## {name}")
        for part, m in (("look", oos), ("look:elig", oos & ct["elig"]), ("look:other", oos & ~ct["elig"])):
            p = xpol.paired(ct, r["pol"], mask=m)
            lines.append("  " + xpol.fmt(part, p, f", bought {r['bought'][m].mean():.0%}") + "  folds " +
                         json.dumps(list(p["by_week"].values())))
        ro = r[oos]
        cto = ct[oos]
        lines.append(f"  chosen scan (OOS): " + json.dumps(ro["k"].value_counts(dropna=False).sort_index()
                                                         .rename(lambda x: str(x)).to_dict()))
        b = ro["bought"]
        lines.append(f"  bought {b.sum()}: today's mean on them {cto['ref'][b].mean():+.2f}, theirs "
                     f"{ro['pol'][b].mean():+.2f}; not bought {(~b).sum()}: today's mean on them "
                     f"{cto['ref'][~b].mean():+.2f} (graduated {cto['grad'][~b].mean():.0%}, against "
                     f"{cto['grad'][b].mean():.0%} of the bought)")
        lines.append(f"  excess over a same-share random skip {xpol.excess(cto, ro):+.2f}; random-skip p "
                     f"{xpol.shuffle_p(cto, ro, n=2000):.4f}")
        # fill stresses: the same chosen scans, the fill moved
        chosen = r["k"].where(r["bought"] | r["missed"].fillna(False).astype(bool))
        for title, fn in (("buy 3 s after the decision", lambda c, p: xsim.ret_at(c, p + 1.0)),
                          ("buy 5 s after the decision", lambda c, p: xsim.ret_at(c, p + 3.0)),
                          ("the dearest trade of the fill window", xstress.ret_dear)):
            pol, ref = {}, {}
            for ci in ct.index[oos]:
                c = coins[ci]
                r0 = fn(c, c["look_ts"])
                ref[ci] = 0.0 if r0 == "missed" else (np.nan if r0 is None else r0[0])
                kk = chosen.get(ci)
                if kk is None or np.isnan(kk):
                    pol[ci] = 0.0
                    continue
                r1 = fn(c, c["look_ts"] + 5.0 * kk)
                pol[ci] = 0.0 if r1 == "missed" else (np.nan if r1 is None else r1[0])
            pol, ref = pd.Series(pol), pd.Series(ref)
            m = pol.notna() & ref.notna()
            p = xpol.paired(ct.loc[m.index[m]], pol[m], ref=ref[m])
            lines.append("  " + xpol.fmt(title, p) + "  folds " + json.dumps(list(p["by_week"].values())))
        print("\n".join(lines[-8:]), flush=True)
    (HERE / "out" / "lead.txt").write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    sys.exit(main())
