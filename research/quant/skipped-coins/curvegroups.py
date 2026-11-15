"""Curve-side groups: bad first look (std), Mayhem (nonstd). Executable entries with hybrid exits; curve path stats."""
import sys; sys.path.insert(0, '..'); sys.path.insert(0, '.')
import pandas as pd, numpy as np, qlab, sim
df = pd.read_pickle('cache/coins.pkl'); cost = qlab.costs(); G = qlab.G
sel = df[df.seen_ts.notna() & df.t85.notna() & (df.g_badlook | df.g_nonstd)]
c = qlab.con(); out = []
for day, s in sel.groupby('day'):
    cv = qlab.curve(day, s.mint, c=c); pl = qlab.pools(s.mint[s.g.notna()].unique(), c=c)
    cvg = dict(tuple(cv.groupby('mint'))); plg = dict(tuple(pl.groupby('mint')))
    for _, r in s.iterrows():
        cc = cvg.get(r.mint)
        if cc is None: continue
        cts, cpx = cc.ts.values, cc.px.values
        pp = plg.get(r.mint); pts, ppx = (pp.ts.values, pp.px.values) if pp is not None else (np.array([]), np.array([]))
        rec = dict(mint=r.mint, day=day, std=r.standard, past97=r.seen_px > .97 * G, grad=sim.isnum(r.g), seen_frac=r.seen_px / G)
        for h in (60, 600, 3600):
            p = qlab.price_at(cts, cpx, r.seen_ts + h); rec[f'c{h}'] = p / r.seen_px if p else np.nan
        # A: buy at the first look
        e = sim.curve_entry(r, cts, cpx, r.seen_ts)
        if e:
            x = sim.hybrid_exit(e, r.g, pts, ppx, cts, cpx, r.seen_ts + 2, cost)
            if x: rec['retA'] = x[1]; rec['A_exit'] = x[0]; rec['A_entry'] = r.seen_ts + 2
        # B: BOOST-like: first cross 85-97% within 2h of the first look
        d = sim.first_cross(cts, cpx, r.seen_ts, .85 * G, .97 * G)
        if d and d <= r.seen_ts + 7200:
            e = sim.curve_entry(r, cts, cpx, d)
            if e:
                x = sim.hybrid_exit(e, r.g, pts, ppx, cts, cpx, d + 2, cost)
                if x: rec['retB'] = x[1]; rec['B_exit'] = x[0]; rec['B_entry'] = d + 2
        out.append(rec)
o = pd.DataFrame(out); o.to_parquet('cache/curvegroups.parquet')
for key, s in o.groupby(['std', 'past97']):
    print(key, len(s), 'grad', s.grad.mean().round(3), 'c60/600/3600 med', s[['c60','c600','c3600']].median().round(3).tolist(),
          'A', s.retA.count(), s.retA.mean().round(2), s.retA.median().round(2), 'B', s.retB.count(), s.retB.mean().round(2), s.retB.median().round(2))
