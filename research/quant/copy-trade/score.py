"""Score the frozen finalists on discovery the way exam.py runs them (fn(qlab, day) per day, in order)."""
import sys, time; sys.path.insert(0, '.')
import qlab, exam
F = exam.load_finalists('copy-trade')
WD = set(p.name[4:14] for p in (qlab.DATA / 'wallets').glob('day_*.parquet'))
TRIED = 86
base = qlab.baseline()
print(qlab.report('baseline', base))
print(qlab.report('baseline (wallet days only)', [r for r in base if r['day'] in WD]))
for name, fn in F.items():
    t = time.time()
    rows, errs = exam.run(fn, qlab.days('discovery'))
    print(qlab.report(name, rows, TRIED), f'| most open {exam.most_open(rows)}, errors {len(errs)}, {time.time()-t:.0f}s')
    print(qlab.report(name + ' (wallet days only)', [r for r in rows if r['day'] in WD], TRIED))
    print('  keep share on wallet days', round(sum(r['day'] in WD for r in rows) / sum(r['day'] in WD for r in base), 2))
