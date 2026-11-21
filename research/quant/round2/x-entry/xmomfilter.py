"""x-entry: a lead for the filter round, reported only (one variant, counted): at the look itself, skip the coin if the
curve price the look sees is under 1.03x the price 30 s earlier (the momentum into the look); else buy as today.
The lift (kept buys' mean minus all buys' mean, by fold, stitched over the 8 OOS weeks) on both universes. Writes
out/momfilter.txt."""
import json
from pathlib import Path

import numpy as np

import xpol

HERE = Path(__file__).resolve().parent

if __name__ == "__main__":
    lines = []
    for uni in ("elig", "look", "look:other"):
        ct, st = xpol.load(uni)
        oos = xpol.oos_mask(ct)
        m0 = st[st["k"] == 0].set_index("ci")["mom30"].reindex(ct.index)
        keep = (m0 >= 0.03)[oos]
        ref = ct["ref"][oos]
        wk = ct["week"][oos]
        lift_w = {w: ref[keep & (wk == w)].mean() - ref[wk == w].mean() for w in xpol.FOLDS}
        lift = ref[keep].mean() - ref.mean()
        rng = np.random.default_rng(3)
        days = ct["day"][oos]
        dl = sorted(days.unique())
        by = {d: (ref[days == d].to_numpy(), keep[days == d].to_numpy()) for d in dl}
        bs = []
        for _ in range(2000):
            pick = [by[dl[i]] for i in rng.integers(0, len(dl), len(dl))]
            r = np.concatenate([p[0] for p in pick])
            kk = np.concatenate([p[1] for p in pick])
            bs.append(r[kk].mean() - r.mean())
        lo, hi = np.quantile(bs, [0.05, 0.95])
        lines.append(f"{uni}: kept {keep.mean():.0%} of {len(keep)}, lift {lift:+.2f} (90% {lo:+.2f} to {hi:+.2f}), kept "
                     f"mean {ref[keep].mean():+.2f} vs all {ref.mean():+.2f}, folds up "
                     f"{sum(v > 0 for v in lift_w.values())}/8 " + json.dumps({k: round(v, 2) for k, v in lift_w.items()}))
    txt = "\n".join(lines)
    (HERE / "out" / "momfilter.txt").write_text(txt + "\n")
    print(txt)
