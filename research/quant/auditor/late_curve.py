"""Auditor: strat-pool's CANDIDATE, "A7 eoc 0.99 curve-drop0.20 tp1.5 agent294" (+3.74%, P 0.001 for 52 tries), and
its finalists (the same with tp 1.7 by day, tp 1.5 at all hours), rebuilt with my own code from qlab:

- entry: the first curve trade at 0.99-1.01 G from the scanner's first look to t60 + 2 h, decided at that trade,
  filled at the curve 2 s later (none if the curve completes first); no fill in 00-05 UTC (the day variants);
- on the curve: sold 2 s after the first trade 20% under the fill; else the 2 h stop;
- in the pool: sold 2 s after the first swap at tp x the fill (to g+880), else at g+302 (the agent's sale, timed
  without finding the agent).

Then the fill's sensitivity: the TP decided only once its swap's second is over (the bot's 1-s candles), the fill
3 s / 5 s after, and the fill at the lowest swap price in the 2 s after the trigger; how many trades the original
drops for missing pool data; the TP's trigger swaps (size, how often the fill IS the trigger swap).

  python research/quant/auditor/late_curve.py
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, '/home/user/ClaudeBot/.claude/worktrees/agent-a7e5d21bc4b8c38b4/research/quant')
import qlab  # noqa: E402

G = qlab.G
OUT = Path(__file__).resolve().parent / 'cache'


def universe(df):
    created = df['created'].fillna(df['t60'])
    ok = (df['seen_ts'].notna() & df['standard'] & (df['cfee60'].fillna(0) <= 100)
          & ((df['seen_ts'] - created) <= 12 * 3600) & df['t85'].notna())
    return df[ok]


def entries() -> pd.DataFrame:
    p = OUT / 'late_entries.parquet'
    if p.exists():
        return pd.read_parquet(p)
    allc = qlab.coins()
    rows = []
    con = qlab.con()
    for d in qlab.days():
        u = universe(allc[allc.day == d])
        tr = qlab.curve(d, list(u.mint), c=con)
        tg = {m: g for m, g in tr.groupby('mint')}
        for r in u.itertuples():
            t = tg.get(r.mint)
            if t is None:
                continue
            ts, px = t.ts.to_numpy(float), t.px.to_numpy(float)
            t0, t1 = r.seen_ts, min(r.t60, r.seen_ts) + 7200.0
            m = (ts >= t0) & (ts <= t1) & (px >= 0.99 * G) & (px <= 1.01 * G)
            if not m.any():
                continue
            i = int(np.flatnonzero(m)[0])
            dec = float(ts[i])
            g = None if r.g != r.g else float(r.g)
            fill = qlab.fill_curve(ts, px, dec, g)
            if fill is None:
                rows.append({'mint': r.mint, 'day': d, 'dec': dec, 'fill': np.nan, 'g': g})
                continue
            # the curve phase: the 20% drop or the 2 h stop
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
    OUT.mkdir(exist_ok=True)
    E.to_parquet(p, index=False)
    return E


def pool_paths(E: pd.DataFrame) -> dict:
    p = OUT / 'late_pools.pkl'
    if p.exists():
        return pd.read_pickle(p)
    ms = sorted(set(E.loc[E.fill.notna() & E.g.notna() & E.cx_why.isna(), 'mint']))
    out = {}
    con = qlab.con()
    for i in range(0, len(ms), 400):
        pl = qlab.pools(ms[i:i + 400], c=con)
        for m, g in pl.groupby('mint'):
            g = g.sort_values(['ts', 'slot', 'tx_index'])
            out[m] = (g.ts.to_numpy(float), g.px.to_numpy(float), g.sol.to_numpy(float), g.is_buy.to_numpy(bool))
        print(f'  pools {i + 400}/{len(ms)}', flush=True)
    pd.to_pickle(out, p)
    return out


def pool_sale(path, g, fill, tp, mode='orig'):
    """(exit px, why, trigger info) for a coin held into g."""
    pts, ppx, psol, pbuy = path
    lo, hi = np.searchsorted(pts, g, 'left'), np.searchsorted(pts, g + 880.0, 'right')
    hit = np.flatnonzero(ppx[lo:hi] >= tp * fill)
    t302 = g + 302.0
    if len(hit):
        j = lo + int(hit[0])
        dec = float(pts[j])
        if mode == 'second':          # the swap is known once its second is over (1-s candles)
            dec = math.floor(dec) + 1.0
        lat = {'orig': 2.0, 'second': 2.0, 'lat3': 3.0, 'lat5': 5.0, 'low2': 2.0}[mode]
        if dec < g + 300.0:           # a TP decided before the agent's sale (else that sale comes first)
            if mode == 'low2':        # the worst swap price from the trigger to the fill
                w = (pts >= pts[j]) & (pts <= dec + 2.0)
                px = float(ppx[w].min())
            else:
                px = qlab.price_at(pts, ppx, min(dec + lat, g + 900.0))
            is_trigger = not ((pts > pts[j]) & (pts <= dec + lat)).any()
            return px, 'tp', {'trig_sol': float(psol[j]), 'trig_buy': bool(pbuy[j]), 'age': dec - g,
                              'fill_is_trigger': is_trigger}
    px = qlab.price_at(pts, ppx, t302)
    return px, 'sale302', None


def run(E, P, tp, night, mode='orig', drop_missing=True):
    rows, trig = [], []
    for r in E.itertuples():
        if r.fill != r.fill:
            continue
        if not night and int(((r.dec + 2) % 86400) // 3600) in range(0, 6):
            continue
        if isinstance(r.cx_why, str):
            ret = qlab.net(r.fill, r.cx_px, 'curve')
            why = r.cx_why
        else:
            path = P.get(r.mint)
            if path is None:
                if drop_missing:
                    continue
                ret, why = -100.0, 'no pool (counted as a loss)'
            else:
                px, why, info = pool_sale(path, r.g, r.fill, tp, mode)
                if px is None:
                    continue
                ret = qlab.net(r.fill, px, 'amm')
                if info:
                    trig.append(info)
        rows.append({'day': r.day, 'mint': r.mint, 'ret': ret, 'why': why})
    return rows, trig


if __name__ == '__main__':
    E = entries()
    P = pool_paths(E)
    print(f"{len(E)} coins reach 0.99 G; filled {E.fill.notna().sum()}; graduated while held "
          f"{(E.fill.notna() & E.g.notna() & E.cx_why.isna()).sum()}, of them with no pool swaps "
          f"{sum(1 for m in E.loc[E.fill.notna() & E.g.notna() & E.cx_why.isna(), 'mint'] if m not in P)}")
    for tp, night, name in ((1.5, True, 'tp1.5 all hours'), (1.5, False, 'tp1.5 day (the CANDIDATE)'),
                            (1.7, False, 'tp1.7 day'), (99.0, False, 'no TP (agent sale only), day')):
        rows, trig = run(E, P, tp, night)
        print(qlab.report(f'mine {name}', rows, 52))
        if trig:
            t = pd.DataFrame(trig)
            print(f"   TP hits {len(t)}: trigger swap a buy {t.trig_buy.mean():.0%}, median trigger {t.trig_sol.median():.2f} "
                  f"SOL (under 0.05 SOL: {np.mean(t.trig_sol < 0.05):.0%}), median age g+{t.age.median():.0f} s; the fill "
                  f"is the trigger swap itself {t.fill_is_trigger.mean():.0%}")
    for mode in ('second', 'lat3', 'lat5', 'low2'):
        rows, _ = run(E, P, 1.5, False, mode)
        print(qlab.report(f'mine tp1.5 day, fill {mode}', rows, 52))
    rows, _ = run(E, P, 1.5, False, drop_missing=False)
    print(qlab.report('mine tp1.5 day, missing pools counted -100%', rows, 52))
    # the walk-forward halves and the 2-slot cap
    rows, _ = run(E, P, 1.5, False)
    z = pd.DataFrame(rows)
    wk = sorted({qlab.week_of(d) for d in z.day})
    cut = wk[len(wk) // 2]
    for part, sel in (('earlier', z.day.map(qlab.week_of) < cut), ('later', z.day.map(qlab.week_of) >= cut)):
        print(qlab.report(f'mine tp1.5 day, {part} half', z[sel].to_dict('records'), 52))
