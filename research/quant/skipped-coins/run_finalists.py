"""Runs each finalist on every discovery day through qlab (in-sample for the frozen model), prints report lines and
the most positions held at once; then stress tests: opening reserve 70/100 SOL, 2 s more latency on both legs."""
import sys, json; sys.path.insert(0, '..'); sys.path.insert(0, '.')
import pandas as pd, numpy as np, qlab, finalists as F
TRIED = 72
def maxpos(tr):
    ev = sorted([(t['entry_ts'], 1) for t in tr] + [(t['exit_ts'], -1) for t in tr])
    cur = best = 0
    for _, e in ev:
        cur += e; best = max(best, cur)
    return best
res = {}
for name, fn in F.FINALISTS.items():
    tr = [t for d in qlab.days('discovery') for t in fn(qlab, d)]
    res[name] = tr
    print(qlab.report(name + ' (in-sample, frozen model)', tr, tried=TRIED), '| max positions', maxpos(tr))
    e = qlab.evaluate(tr); print('   weeks', e['week_means'])
json.dump({k: v for k, v in res.items()}, open('cache/finalist_trades.json', 'w'))
# stress
for label, x0, lat in [('X0=70', 70.0, 2.0), ('X0=100', 100.0, 2.0), ('latency 4 s', 85.0, 4.0)]:
    F.X0_SOL = x0; qlab_lat = qlab.LATENCY_S; qlab.LATENCY_S = lat
    tr = [t for d in qlab.days('discovery') for t in F.FINALISTS['instant_pool_top20'](qlab, d)]
    print(qlab.report(f'top20 stress {label}', tr, tried=TRIED))
    qlab.LATENCY_S = qlab_lat; F.X0_SOL = 85.0
