"""Freeze the scripts before the scored years are computed (PLAN.md section 8): SHA-256 of every script that
decides a scored number, written to frozen.json (committed before run.py score)."""
import datetime as dt
import hashlib
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__)) + '/'
FILES = ['engine.py', 'study.py', 'run.py', 'common.py', 'crypto_rules.py', 'prepare_stocks.py', 'prepare_crypto.py',
         'fetch_crypto.py', 'ticker_review.csv', 'adjust_flags.csv']


def main():
    out = {'frozen_at_utc': dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%d %H:%M'),
           'sha256': {f: hashlib.sha256(open(HERE + f, 'rb').read()).hexdigest() for f in FILES}}
    json.dump(out, open(HERE + 'frozen.json', 'w'), indent=1)
    print(json.dumps(out, indent=1))


if __name__ == '__main__':
    main()
