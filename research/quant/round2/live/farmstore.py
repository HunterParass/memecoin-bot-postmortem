"""r2-live: the bot's own live farmer measure (`farm_share`, boost.py crowd_at_buy) rebuilt on all 48 days of the old
history, to see whether the one live feature that agrees with F also holds where the survivors were found.

The live definition, followed exactly:
- At a look, take the latest 100 curve trades before it. The late buyers are the wallets that bought in its last
  180 s, with their SOL.
- Each late buyer's count is how many OTHER coins the bot's store saw it as a late buyer of, before now.
- farm_share is the SOL share of the late buyers with a count of 3 or more, in %.
- The store holds the late buyers of every coin the bot looked at.

Here the store is every emulated look of the data (the whole market, ~556 a day), or a 1-in-10 sample of them, near
the live bot's ~58 looks a day. Scored on the eligible buys at their look (a look past the wallets table's hour after
the trigger has no feature, and is kept).

    python farmstore.py        writes out/farmstore.txt
"""

from __future__ import annotations

import bisect
import hashlib
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import live_parity as L  # noqa: E402

qlab = L.qlab


def sampled(mint: str, k: int = 10) -> bool:
    return int(hashlib.sha256(mint.encode()).hexdigest()[:8], 16) % k == 0


def main() -> list[str]:
    stores = {"all looks": {}, "1 in 10 looks": {}}   # wallet -> sorted look times
    rows = []
    c = qlab.con()
    for d in qlab.all_days():
        co = qlab.day_coins(d)
        co = co[pd.to_numeric(co["look_ts"], errors="coerce").notna()].drop_duplicates("mint")
        if not len(co):
            continue
        w = qlab.wallets(d, mints=list(co["mint"]), c=c)
        wby = {m: g for m, g in w.groupby("mint", sort=False)}
        looks = []
        for _, r in co.iterrows():
            g = wby.get(r["mint"])
            now = float(r["look_ts"])
            if g is None or now > float(r["t60"]) + 3600.0:
                continue
            x = g[g["ts"] < now].tail(100)
            x = x[(x["ts"] >= now - 180.0) & x["is_buy"].astype(bool)]
            late = x.groupby("wallet")["sol"].sum()
            looks.append((now, r, late))
        looks.sort(key=lambda z: z[0])
        for now, r, late in looks:
            if bool(r["eligible"]) and pd.notna(r["ret"]):
                x = {"day": d, "mint": r["mint"], "ret": r["ret"], "ret_look": r.get("ret_look"),
                     "grad": float(bool(r["grad"])) * 100 if pd.notna(r.get("grad")) else np.nan,
                     "buyers": len(late)}
                vol = float(late.sum()) or 1e-9
                for name, st in stores.items():
                    seen = {wl: bisect.bisect_left(st.get(wl, []), now) for wl in late.index}
                    x[f"farm {name}"] = float(sum(v for wl, v in late.items() if seen[wl] >= 3) / vol * 100)
                    x[f"known {name}"] = sum(1 for wl in late.index if seen[wl] >= 2) / max(len(late), 1)
                rows.append(x)
            for name, st in stores.items():
                if name == "all looks" or sampled(r["mint"]):
                    for wl in late.index:
                        bisect.insort(st.setdefault(wl, []), now)
    df = pd.DataFrame(rows)
    df.to_csv(L.CACHE / "farmstore.csv", index=False)
    df["ret_c"] = df["ret"].clip(upper=200.0)
    out = [f"The old history's eligible buys with a look inside the wallets table: {len(df)}"]
    for name in stores:
        v = df[f"farm {name}"].to_numpy(float)
        out.append(f"  farm_share, store of {name}: median {np.median(v):.1f}%, p80 {np.quantile(v, .8):.1f}% (F's "
                   f"live: median 4.2, p80 16.7)")
        for lab, sub in (("all 48 days", df), ("Aug 10 - Sep 24", df[df["day"] < "2026-09-25"]),
                         ("Sep 25 - Oct 6", df[df["day"] >= "2026-09-25"])):
            vv = sub[f"farm {name}"].to_numpy(float)
            thr = np.quantile(vv, 0.8)
            keep = ~(vv > thr)
            a, cl, g = (L.lift(sub, keep, col, boot=1000) for col in ("ret", "ret_c", "grad"))
            out.append(f"    skip its top fifth, {lab} ({len(sub)} buys): lift {a['lift']:+.2f} ({a['lo90']:+.2f} to "
                       f"{a['hi90']:+.2f}); clipped {cl['lift']:+.2f} ({cl['lo90']:+.2f} to {cl['hi90']:+.2f}); "
                       f"graduation {g['lift']:+.1f} points ({g['lo90']:+.1f} to {g['hi90']:+.1f})")
        k = df[f"known {name}"].to_numpy(float)
        keep = ~(k < np.quantile(k, 0.25))
        out.append("    " + L.lift_line(f"skip the bottom quarter of crowd_known's share, store of {name}",
                                        L.lift(df, keep, "ret", boot=1000)))
    return out


if __name__ == "__main__":
    L.CACHE.mkdir(parents=True, exist_ok=True)
    text = "\n".join(main()) + "\n"
    (HERE / "out" / "farmstore.txt").write_text(text)
    print(text)
