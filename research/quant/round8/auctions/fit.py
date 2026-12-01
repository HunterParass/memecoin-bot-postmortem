"""Fit years only (Jan 2, 2003 - Dec 31, 2018; PLAN.md section 6): the event-day paths first, then each test's grid,
then the frozen choices. Writes fit_results.json, frozen.json and FIT.md. Reads no scored-period return."""
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402
import engine as E  # noqa: E402

LO, HI = common.FIT


def window_sums(a, terms, x, lo, hi):
    """Per auction: the 5 days up to and including the auction day (-4..0) and the 5 days after (+1..+5), in bp."""
    idx = a[a.term.isin(terms) & (a.auction_date >= pd.Timestamp(lo)) & (a.auction_date <= pd.Timestamp(hi))].idx
    v = x.to_numpy()
    ok = [i for i in idx if i >= 4 and i + 5 < len(v) and np.isfinite(v[i - 4:i + 6]).all()]
    pre = np.array([v[i - 4:i + 1].sum() for i in ok]) * 1e4
    post = np.array([v[i + 1:i + 6].sum() for i in ok]) * 1e4

    def ms(w):
        return dict(mean_bp=float(w.mean()), se_bp=float(w.std(ddof=1) / np.sqrt(len(w))),
                    t=float(w.mean() / (w.std(ddof=1) / np.sqrt(len(w)))))
    return dict(n=int(len(pre)), pre_minus4_to_0=ms(pre), post_1_to_5=ms(post), post_minus_pre=ms(post - pre))


def paths(a, r, curve, lo, hi):
    fit = (r.index >= pd.Timestamp(lo)) & (r.index <= pd.Timestamp(hi))
    xi = (r.IEF - r.BILL).where(fit)
    xt = (r.TLT - r.BILL).where(fit)
    out = {}
    specs = [('IEF around 10-year auctions', [10], xi), ('TLT around 20/30-year auctions', [20, 30], xt),
             ('IEF around every counted auction', [2, 3, 5, 7, 10, 20, 30], xi)]
    specs += [(f'IEF around {k}-year auctions', [k], xi) for k in (2, 3, 5, 7, 30)]
    for name, terms, x in specs:
        out[name] = dict(by_day=E.event_path(a, terms, x, lo, hi), windows=window_sums(a, terms, x, lo, hi))
    for name, terms, col in [('10-year yield around 10-year auctions', [10], '10 Yr'),
                             ('30-year yield around 30-year auctions', [30], '30 Yr')]:
        y = curve[col]
        y = y[(y.index >= pd.Timestamp(lo)) & (y.index <= pd.Timestamp(hi))]
        out[name] = dict(by_day=E.yield_path(a, terms, y, lo, hi))
    return out


def main():
    r, cal = E.panel()
    a = E.auction_positions(cal, common.load_auctions())
    curve = common.load_curve()
    res = dict(period=[LO, HI], paths=paths(a, r, curve, LO, HI), grid={})
    frozen = {}
    for t in E.GRID:
        rows = []
        for prm in E.GRID[t]:
            o = E.evaluate(t, prm, a, r, cal, LO, HI, common.COST, 0, 0, with_null=False)
            o.pop('yearly')
            rows.append(o)
        res['grid'][t] = rows
        best = max(rows, key=lambda o: o['growth'])
        near = [o for o in rows if o['growth'] >= best['growth'] - 1e-4]
        dflt = [o for o in near if o['prm'] == E.DEFAULT[t]]
        if dflt:
            pick = dflt[0]
        else:
            pick = sorted(near, key=lambda o: tuple(o['prm'].get(k, 0) for k in ('N', 'M', 'h')))[0]
        frozen[t] = dict(name=E.NAMES[t], fund=E.FUND[t], auctions=E.SETS[t], prm=pick['prm'],
                         fit_growth=pick['growth'], default=E.DEFAULT[t])
    with open(common.HERE + 'fit_results.json', 'w') as f:
        json.dump(res, f, indent=1)
    with open(common.HERE + 'frozen.json', 'w') as f:
        json.dump(dict(frozen=frozen, cost=common.COST, score=list(common.SCORE), seed=common.SEED, draws=10000),
                  f, indent=1)
    write_md(res, frozen)


def write_md(res, frozen):
    L = ['# Fit years only (Jan 2, 2003 - Dec 31, 2018): event paths, grid and frozen choices', '',
         'Written by `fit.py` before `score.py` existed. "Excess" is the fund\'s total return minus the T-bill '
         'return, in bp (0.01%). Day 0 is the auction day (its return runs from the previous close to the close after '
         'the 1:00 pm auction). s.e. = standard error.', '']
    L += ['## 1. Average excess return by event day', '']
    keys = [k for k in res['paths'] if 'yield' not in k]
    L.append('| Day | ' + ' | '.join(keys) + ' |')
    L.append('|---|' + '---|' * len(keys))
    for j in range(-5, 6):
        cells = []
        for k in keys:
            d = res['paths'][k]['by_day'][j]
            cells.append(f"{d['mean_bp']:+.1f} ({d['se_bp']:.1f})")
        L.append(f'| {j:+d} | ' + ' | '.join(cells) + ' |')
    L.append('| n | ' + ' | '.join(str(res['paths'][k]['by_day'][0]['n']) for k in keys) + ' |')
    L += ['', '## 2. Five days before (days -4 to 0) and after (+1 to +5), per auction', '',
          '| Series | Auctions | Before: mean (s.e.) | After: mean (s.e.) | After minus before (t) |',
          '|---|---|---|---|---|']
    for k in keys:
        w = res['paths'][k]['windows']
        L.append(f"| {k} | {w['n']} | {w['pre_minus4_to_0']['mean_bp']:+.1f} ({w['pre_minus4_to_0']['se_bp']:.1f}) | "
                 f"{w['post_1_to_5']['mean_bp']:+.1f} ({w['post_1_to_5']['se_bp']:.1f}) | "
                 f"{w['post_minus_pre']['mean_bp']:+.1f} (t = {w['post_minus_pre']['t']:.2f}) |")
    L += ['', '## 3. Yield change Y(k) - Y(0), bp (like the paper\'s Table II)', '']
    yk = [k for k in res['paths'] if 'yield' in k]
    L.append('| Day | ' + ' | '.join(yk) + ' |')
    L.append('|---|' + '---|' * len(yk))
    for j in range(-5, 6):
        cells = [f"{res['paths'][k]['by_day'][j]['mean_bp']:+.2f} ({res['paths'][k]['by_day'][j]['se_bp']:.2f})"
                 for k in yk]
        L.append(f'| {j:+d} | ' + ' | '.join(cells) + ' |')
    L += ['', '## 4. Grid (fit years, main cost 2 bp a switch)', '',
          '| Test | Setting | Net growth a year | Yearly return | Fund | T-bills | Time in fund | Switches a year |',
          '|---|---|---|---|---|---|---|---|']
    for t, rows in res['grid'].items():
        for o in rows:
            mark = ' **(chosen)**' if o['prm'] == frozen[t]['prm'] else ''
            L.append(f"| {t} | {o['prm']}{mark} | {o['growth']*100:.2f}% | {o['cagr']*100:.2f}% | "
                     f"{o['cagr_fund']*100:.2f}% | {o['cagr_bill']*100:.2f}% | {o['share_in']*100:.0f}% | "
                     f"{o['switches_per_year']:.0f} |")
    L += ['', '## 5. Frozen choices', '']
    for t, fz in frozen.items():
        L.append(f"- **{t}** ({fz['name']}): {fz['prm']} (paper default {fz['default']}).")
    with open(common.HERE + 'FIT.md', 'w') as f:
        f.write('\n'.join(L) + '\n')


if __name__ == '__main__':
    main()
