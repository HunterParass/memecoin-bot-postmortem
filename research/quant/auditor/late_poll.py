"""Auditor: strat-pool's candidate decides at the curve trade's own second (a trade stream). The bot's scanner looks
every 5 s and sees the seconds that are over (history_backtest's POLL_S, LOOK_LAG_S). The same rule on the scanner's
clock: buy at the first 5-s look whose last visible trade (ts <= look - 1) is at 0.99-1.01 G on a curve not yet
complete, filled 2 s after the look; exits unchanged (late_curve.py). Day only, tp 1.7 and 1.5."""
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, '/home/user/ClaudeBot/.claude/worktrees/agent-a7e5d21bc4b8c38b4/research/quant')
sys.path.insert(0, str(Path(__file__).resolve().parent))
import qlab  # noqa: E402
import late_curve as L  # noqa: E402

G = qlab.G
OUT = L.OUT


def entries_poll() -> pd.DataFrame:
    p = OUT / 'late_entries_poll.parquet'
    if p.exists():
        return pd.read_parquet(p)
    allc = qlab.coins()
    rows = []
    con = qlab.con()
    for d in qlab.days():
        u = L.universe(allc[allc.day == d])
        tr = qlab.curve(d, list(u.mint), c=con)
        tg = {m: g for m, g in tr.groupby('mint')}
        for r in u.itertuples():
            t = tg.get(r.mint)
            if t is None:
                continue
            ts, px = t.ts.to_numpy(float), t.px.to_numpy(float)
            t0, t1 = r.seen_ts, min(r.t60, r.seen_ts) + 7200.0
            g = None if r.g != r.g else float(r.g)
            m = (ts >= t0) & (ts <= t1) & (px >= 0.99 * G) & (px <= 1.01 * G)
            if not m.any():
                continue
            P = math.ceil((ts[np.flatnonzero(m)[0]] + 1.0) / 5.0) * 5.0
            dec = None
            while P <= t1 + 1e-9:
                if g is not None and P - 1.0 >= g:      # the look sees a completed curve: nothing to buy
                    break
                x = qlab.price_at(ts, px, P - 1.0)
                if x is not None and 0.99 * G <= x <= 1.01 * G:
                    dec = P
                    break
                P += 5.0
            if dec is None:
                continue
            fill = qlab.fill_curve(ts, px, dec, g)
            if fill is None:
                rows.append({'mint': r.mint, 'day': d, 'dec': dec, 'fill': np.nan, 'g': g})
                continue
            end = min(dec + 7200.0, g) if g is not None else dec + 7200.0
            k = np.flatnonzero((ts > dec + 2) & (ts < end) & (px <= 0.8 * fill))
            cx = None
            if len(k):
                p2 = qlab.fill_curve(ts, px, float(ts[k[0]]), g)
                if p2 is not None:
                    cx = ('drop', float(ts[k[0]]) + 2, p2)
            if cx is None and (g is None or g > dec + 7200.0 + 2):
                cx = ('stop', dec + 7202.0, qlab.price_at(ts, px, dec + 7202.0))
            rows.append({'mint': r.mint, 'day': d, 'dec': dec, 'fill': fill, 'g': g,
                         'cx_why': cx[0] if cx else None, 'cx_ts': cx[1] if cx else np.nan,
                         'cx_px': cx[2] if cx else np.nan})
    E = pd.DataFrame(rows)
    E.to_parquet(p, index=False)
    return E


if __name__ == '__main__':
    E = entries_poll()
    P = L.pool_paths(L.entries())
    need = sorted(set(E.loc[E.fill.notna() & E.g.notna() & E.cx_why.isna(), 'mint']) - set(P))
    if need:
        pl = qlab.pools(need)
        for m, g in pl.groupby('mint'):
            g = g.sort_values(['ts', 'slot', 'tx_index'])
            P[m] = (g.ts.to_numpy(float), g.px.to_numpy(float), g.sol.to_numpy(float), g.is_buy.to_numpy(bool))
    day = E[[int(((x + 2) % 86400) // 3600) >= 6 for x in E.dec]]
    print(f"5-s looks: {len(E)} coins seen at 0.99-1.01 G by a look; day {len(day)}, filled {day.fill.notna().sum()}")
    for tp in (1.7, 1.5):
        rows, _ = L.run(E, P, tp, False)
        print(qlab.report(f'5-s look, tp{tp} day', rows, 67))
