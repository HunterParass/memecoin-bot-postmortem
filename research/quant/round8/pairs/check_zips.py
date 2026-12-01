"""Data check (no prices read): every downloaded perpetual and funding file is a valid zip or empty (= 404)."""
import os
import sys
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import raw_dir  # noqa: E402

for src in ('binance_perp', 'binance_funding'):
    n = bad = empty = 0
    for root, _, files in os.walk(raw_dir(src)):
        for f in files:
            p = os.path.join(root, f)
            n += 1
            if os.path.getsize(p) == 0:
                empty += 1
                continue
            try:
                zipfile.ZipFile(p).testzip()
            except zipfile.BadZipFile:
                bad += 1
                print('bad', p)
                os.remove(p)
    print(src, 'files', n, 'empty (404)', empty, 'bad (removed)', bad)
