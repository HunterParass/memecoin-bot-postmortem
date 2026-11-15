"""Auditor: strat-pool's candidate "late-curve-99 stop20 tp1.7 day" (A8 eoc 0.99 curve-drop0.20 tp1.7 agent294),
deeper: its own trades against my rebuild coin by coin; 10 random trades by hand from qlab; the TP's fill against the
swaps right after it; 2 slots; duplicates; the failed buys; days.

  python research/quant/auditor/late_audit.py
"""
from __future__ import annotations

import math
import pickle
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, '/home/user/ClaudeBot/.claude/worktrees/agent-a7e5d21bc4b8c38b4/research/quant')
sys.path.insert(0, str(Path(__file__).resolve().parent))
import qlab  # noqa: E402
import late_curve as L  # noqa: E402

G = qlab.G
SP = Path('/home/user/ClaudeBot/.claude/worktrees/agent-a075bc3d6a87c17fb/research/quant/strat-pool/cache/ClaudeBot-data')
TP = 1.7


def night(ts):
    return int((ts % 86400) // 3600) in range(0, 6)


def tp_detail(path, g, fill, tp=TP):
    """The TP's crossing swap, its fill (last swap <= crossing + 2 s) and the swaps after."""
    pts, ppx, psol, pbuy = path
    lo, hi = np.searchsorted(pts, g, 'left'), np.searchsorted(pts, g + 880.0, 'right')
    hit = np.flatnonzero(ppx[lo:hi] >= tp * fill)
    if not len(hit):
        return None
    j = lo + int(hit[0])
    dec = float(pts[j])
    if dec >= g + 300.0:
        return None
    k = int(np.searchsorted(pts, dec + 2.0, 'right')) - 1
    after = (pts > dec + 2.0)
    nxt = np.flatnonzero(after)
    w5 = (pts > dec + 2.0) & (pts <= dec + 7.0)
    w10 = (pts > dec + 2.0) & (pts <= dec + 12.0)
    return {'age': dec - g, 'cross_px': ppx[j] / fill, 'cross_sol': psol[j], 'cross_buy': bool(pbuy[j]),
            'fill_px': ppx[k] / fill, 'fill_is_cross': k == j, 'n_between': k - j,
            'next_px': ppx[nxt[0]] / fill if len(nxt) else np.nan,
            'next_dt': pts[nxt[0]] - dec if len(nxt) else np.nan,
            'med5': np.median(ppx[w5]) / fill if w5.any() else np.nan,
            'min5': ppx[w5].min() / fill if w5.any() else np.nan,
            'med10': np.median(ppx[w10]) / fill if w10.any() else np.nan,
            'px60': qlab.price_at(pts, ppx, dec + 60.0) / fill}


def main():
    E = L.entries()
    P = L.pool_paths(E)
    rows, _ = L.run(E, P, TP, False)
    mine = pd.DataFrame(rows)
    th = pd.DataFrame(pickle.loads((SP / 'trades_A8_eoc_0.99_curve-drop0.20_tp1.7_agent294.pkl').read_bytes()))
    print(qlab.report('theirs (their pickle)', th[['day', 'ret', 'mint']].to_dict('records'), 67))
    print(qlab.report('mine', mine.to_dict('records'), 67))
    m = th.merge(mine, on=['mint', 'day'], how='outer', suffixes=('_t', '_m'), indicator=True)
    print('match:', m['_merge'].value_counts().to_dict())
    b = m[m['_merge'] == 'both']
    d = (b.ret_t - b.ret_m)
    print(f"  both {len(b)}: |diff| < 0.5 pt {np.mean(d.abs() < 0.5):.0%}, < 5 pts {np.mean(d.abs() < 5):.0%}; mean diff {d.mean():+.2f}"
          f" (theirs {b.ret_t.mean():+.2f}, mine {b.ret_m.mean():+.2f}); by my exit: "
          f"{b.assign(d=d).groupby('why').d.agg(['size', 'mean']).round(2).to_dict()}")
    for side, s in (('theirs only', m[m['_merge'] == 'left_only']), ('mine only', m[m['_merge'] == 'right_only'])):
        print(f"  {side}: {len(s)}, mean {s['ret_t' if side.startswith('t') else 'ret_m'].mean():+.2f}")
        for r in s.itertuples():
            e = E[E.mint == r.mint][['day', 'dec', 'fill', 'g', 'cx_why']].to_dict('records')
            print(f"     {r.mint} {r.day} ret {r.ret_t:+.1f}, their entry {r.entry_ts}, exit {r.exit_ts}; mine: {e}")
    dup =th.mint.duplicated(keep=False)
    print(f"duplicate coins in their trades: {dup.sum()} rows ({th[dup].mint.nunique()} coins), mean {th[dup].ret.mean():+.2f}")

    # graduates held into g whose pool data starts after the agent's sale (no price at g+306)
    late = []
    for r in E.itertuples():
        if r.fill != r.fill or isinstance(r.cx_why, str) or night(r.dec + 2):
            continue
        p = P.get(r.mint)
        if p is None or qlab.price_at(p[0], p[1], r.g + 308.0) is None:
            late.append((r.mint, None if p is None else p[0][0] - r.g,
                         None if p is None else float((p[1][p[0] <= r.g + 880] >= 1.7 * r.fill).any())))
    print(f"graduates held into g with no pool price by g+308: {len(late)}; pool data starting at g+"
          f"{[round(x[1]) if x[1] is not None else None for x in late]}; later reach 1.7x: {[x[2] for x in late]}")
    print(f"  in their trades: {th.mint.isin([x[0] for x in late]).sum()} of them, mean "
          f"{th[th.mint.isin([x[0] for x in late])].ret.mean():+.2f}")

    # 10 random trades by hand, from qlab directly
    cdf = qlab.coins().set_index(['mint', 'day'])
    rng = np.random.default_rng(42)
    pick = b.iloc[rng.choice(len(b), 10, replace=False)]
    con = qlab.con()
    print('\n10 trades by hand (decision trade, the fill 2 s later, the exit):')
    for r in pick.itertuples():
        c = cdf.loc[(r.mint, r.day)]
        c = c.iloc[0] if isinstance(c, pd.DataFrame) else c
        t = qlab.curve(r.day, [r.mint], c=con)
        ts, px = t.ts.to_numpy(float), t.px.to_numpy(float)
        i = np.flatnonzero((ts >= c.seen_ts) & (ts <= min(c.t60, c.seen_ts) + 7200) & (px >= 0.99 * G) & (px <= 1.01 * G))[0]
        dec = ts[i]
        k = int(np.searchsorted(ts, dec + 2.0, 'right')) - 1
        g = c.g
        line = (f"  {r.mint[:8]} {r.day} seen {c.seen_ts - c.t60:+.0f}s after t60; first 0.99 trade at t60{dec - c.t60:+.0f}s "
                f"x{px[i] / G:.4f}; fill = trade {k - i} later at x{px[k] / G:.4f} (dec+{ts[k] - dec:.0f}s); g at dec+"
                f"{g - dec:.0f}s" if g == g else '; never graduated')
        ex = ''
        if g == g and r.mint in P and r.why in ('tp', 'sale302'):
            det = tp_detail(P[r.mint], g, px[k])
            if det and r.why == 'tp':
                ex = (f"; TP: crossed at g+{det['age']:.0f}s ({det['cross_px']:.2f}x, a {det['cross_sol']:.2f} SOL "
                      f"{'buy' if det['cross_buy'] else 'sell'}), filled at {det['fill_px']:.2f}x, next swap {det['next_px']:.2f}x")
            else:
                ex = f"; sold at g+302 at {qlab.price_at(P[r.mint][0], P[r.mint][1], g + 302) / px[k]:.2f}x"
        print(line + ex + f"; ret mine {r.ret_m:+.1f}, theirs {r.ret_t:+.1f} ({r.why})")

    # the TP's fill against the swaps after it
    det = []
    for r in E.itertuples():
        if r.fill != r.fill or isinstance(r.cx_why, str) or night(r.dec + 2) or r.mint not in P:
            continue
        x = tp_detail(P[r.mint], r.g, r.fill)
        if x:
            det.append(x)
    D = pd.DataFrame(det)
    print(f"\nTP hits {len(D)} (day): crossing swap a buy {D.cross_buy.mean():.0%}, median {D.cross_sol.median():.2f} SOL; "
          f"median age g+{D.age.median():.0f}s; swaps between the crossing and the fill: median {D.n_between.median():.0f}")
    for c in ('cross_px', 'fill_px', 'next_px', 'med5', 'min5', 'med10', 'px60'):
        print(f"  {c:9s} median {D[c].median():.3f}x the entry, mean {D[c].mean():.3f}; under 1.7x {np.mean(D[c] < 1.7):.0%}")
    print(f"  next swap after the fill comes {D.next_dt.median():.1f} s after the crossing (median)")
    # the aggregate with the TP sold at the next swap after the fill / at the 5 s median
    c = qlab.costs()
    for name, col in (('the next swap after dec+2', 'next_px'), ('the median of dec+2..7', 'med5')):
        alt = []
        for r in E.itertuples():
            if r.fill != r.fill or night(r.dec + 2):
                continue
            if isinstance(r.cx_why, str):
                alt.append({'day': r.day, 'ret': qlab.net(r.fill, r.cx_px, 'curve')})
                continue
            if r.mint not in P:
                continue
            x = tp_detail(P[r.mint], r.g, r.fill)
            if x and x[col] == x[col]:
                alt.append({'day': r.day, 'ret': qlab.net(1.0, x[col], 'amm')})
            else:
                px, _, _ = L.pool_sale(P[r.mint], r.g, r.fill, 99.0)
                if px is not None:
                    alt.append({'day': r.day, 'ret': qlab.net(r.fill, px, 'amm')})
        print(qlab.report(f'mine, TP sold at {name}', alt, 67))

    # 2 slots, failed buys, days
    z = mine.merge(E[['mint', 'day', 'dec']], on=['mint', 'day'])
    ex_ts = []
    for r in z.itertuples():
        e = E[(E.mint == r.mint) & (E.day == r.day)].iloc[0]
        if isinstance(e.cx_why, str):
            ex_ts.append(e.cx_ts)
        elif r.why == 'tp':
            ex_ts.append(e.g + tp_detail(P[r.mint], e.g, e.fill)['age'] + 2)
        else:
            ex_ts.append(e.g + 302)
    z['entry_ts'], z['exit_ts'] = z.dec + 2, ex_ts
    z = z.sort_values('entry_ts')
    taken, open_ = [], []
    for r in z.itertuples():
        open_ = [x for x in open_ if x > r.entry_ts]
        if len(open_) < 2:
            taken.append(r.Index)
            open_.append(r.exit_ts)
    print(qlab.report('mine, 2 slots', z.loc[taken, ['day', 'ret', 'mint']].to_dict('records'), 67))
    att = E[[not night(x + 2) for x in E.dec]]
    print(f"day buy attempts {len(att)}, filled {att.fill.notna().sum()}, failed (curve completed first) "
          f"{att.fill.isna().sum()}: at extra_sell_pct ({c['extra_sell_pct']}% a stake) a failed tx costs "
          f"{att.fill.isna().sum() * c['extra_sell_pct'] / len(mine):+.2f} points a trade")
    by = mine.groupby('day').ret.agg(['size', 'sum']).sort_values('sum', ascending=False)
    print(f"days: best 3 carry {by['sum'].head(3).sum() / 100:+.1f} of {by['sum'].sum() / 100:+.1f} stakes; "
          f"without the best day mean {(by['sum'].sum() - by['sum'].iloc[0]) / (by['size'].sum() - by['size'].iloc[0]):+.2f}%, "
          f"without the best 3 {(by['sum'].sum() - by['sum'].head(3).sum()) / (by['size'].sum() - by['size'].head(3).sum()):+.2f}%")


if __name__ == '__main__':
    main()
