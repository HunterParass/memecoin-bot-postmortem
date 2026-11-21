"""(e)'s tape registry spot-checked with my own code: for 12 random eligible buys on 2 days, the coin's own buyers in
its last 300 curve trades at or before D - 1, and the 7-day record from the last 300 trades at or before each
looked-at coin's look_ts - 1 (coins whose look said "bought", the coin itself left out, R = g or t60 + 4 h, strictly
before D - 1). x_known_b (buyers with any row) and x_heavy_b (10+ rows) against their x2_e_tape300 table."""

from __future__ import annotations

import sys
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import bar  # noqa: E402

qlab = bar.qlab
NG = Path("/home/user/ClaudeBot/.claude/worktrees/agent-ad820b8dbe7cc7ab9/research/quant/round2/nevergrad/cache")


def last_n(w, t, n=300):
    w = w[w["ts"] <= t]
    return w.iloc[-n:]


def main(seed=12):
    rng = np.random.default_rng(seed)
    co = qlab.coins("discovery").sort_values("t60")
    co["look_ts"] = pd.to_numeric(co["look_ts"], errors="coerce")
    lk = co[co["look"] == "bought"].drop_duplicates("mint").set_index("mint")
    xt = pd.read_parquet(NG / "x2_e_tape300_0.parquet")
    b = bar.base()
    have = set(bar.qlab.all_days())
    c = qlab.con()
    bad = 0
    for d in ("2026-09-01", "2026-09-24"):
        dd = datetime.strptime(d, "%Y-%m-%d")
        win = [x for x in ((dd - timedelta(days=k)).strftime("%Y-%m-%d") for k in range(9)) if x in have]
        ys = lk[lk["day"].isin(win)]
        wal = qlab.wallets(win, list(ys.index), c=c)
        rows = {}
        for m, g in wal.groupby("mint", sort=False):
            r = ys.loc[m]
            tape = last_n(g[g["day_"] == r["day"]] if "day_" in g else g, float(r["look_ts"]) - 1)
            R = r["g"] if r["g"] == r["g"] else r["t60"] + 4 * 3600
            rows[m] = (R, set(tape["wallet"]))
        sub = b[b["day"] == d]
        for r in sub.iloc[rng.choice(len(sub), 6, replace=False)].itertuples():
            cut = float(r.decision_ts) - 1
            own = last_n(qlab.wallets(d, [r.mint], c=c), cut)
            buyers = set(own.loc[own["is_buy"], "wallet"])
            cnt = {w: 0 for w in buyers}
            for m, (R, ws) in rows.items():
                if m == r.mint or not (cut - 7 * 86400 <= R < cut):
                    continue
                for w in ws & buyers:
                    cnt[w] += 1
            n = np.array(list(cnt.values()))
            mine = ((n >= 1).mean(), (n >= 10).mean())
            th = xt[(xt["mint"] == r.mint) & (xt["day"] == d)][["x_known_b", "x_heavy_b"]].iloc[0].to_numpy()
            ok = np.allclose(mine, th, atol=1e-9)
            bad += not ok
            print(f"  {r.mint[:8]} {d}: x_known_b {mine[0]:.4f}/{th[0]:.4f} x_heavy_b {mine[1]:.4f}/{th[1]:.4f} "
                  f"{'ok' if ok else 'DIFF'}", flush=True)
    print(f"{bad} of 12 differ")


if __name__ == "__main__":
    main()
