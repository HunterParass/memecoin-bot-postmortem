"""Freeze the code, the event list and the choices before the one scoring run (PLAN.md section 8): writes
frozen.json with file digests (score.py refuses to run if any changed) and the fixed settings."""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402
import score  # noqa: E402
import study  # noqa: E402


def main():
    split = json.load(open(common.HERE + 'split.json'))
    fz = {'digest': score.digest(), 'split_date': split['split_date'], 'variants': study.VARIANTS,
          'benchmarks_in_bar': ['SPY', 'IWM'], 'bar': 'P < 0.01 (0.05 / 5) vs SPY and vs IWM (6-month blocks, larger '
                                                      'of centred and uncentred) and vs the random null (uncentred)',
          'null': {'nearest': study.NNEAR, 'reps': 1000, 'seed': common.SEED},
          'costs': 'PLAN.md section 5', 'amendments': [1, 2, 3, 4],
          'note': 'Nothing was tuned on the fit events; all parameters are from PLAN.md.'}
    json.dump(fz, open(common.HERE + 'frozen.json', 'w'), indent=1)
    print(json.dumps(fz, indent=1))


if __name__ == '__main__':
    main()
