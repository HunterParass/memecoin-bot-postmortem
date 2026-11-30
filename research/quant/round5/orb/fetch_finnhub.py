"""Pull only the SPY/QQQ rows out of mito0o852/OHLCV-1m's monthly parquet files, by HTTP range requests.

Each monthly file has ~26 row groups; inside a row group the rows are grouped by ticker. The ticker column chunk is
tiny, so we read it for every row group, then read only the row groups that hold a wanted ticker.

  python -I fetch_finnhub.py --out DIR --tickers SPY,QQQ --start 2007-01 --end 2026-03   (then QQQQ 2007-01..2011-03)
"""
import argparse
import sys
import time
from pathlib import Path

import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq

sys.path.insert(0, str(Path(__file__).resolve().parent))
from httprange import HTTPRangeFile  # noqa: E402

BASE = "https://huggingface.co/datasets/mito0o852/OHLCV-1m/resolve/main/data/ohlcv_{}.parquet"


def months(a, b):
    y, m = map(int, a.split("-"))
    y2, m2 = map(int, b.split("-"))
    while (y, m) <= (y2, m2):
        yield f"{y:04d}-{m:02d}"
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--tickers", default="SPY,QQQ")
    ap.add_argument("--start", default="2010-01")
    ap.add_argument("--end", default="2026-03")
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    want = a.tickers.split(",")
    total = 0
    for ym in months(a.start, a.end):
        done = out / f"done_{ym}"
        if done.exists():
            continue
        t0 = time.time()
        f = HTTPRangeFile(BASE.format(ym), gap_s=0.3)
        pf = pq.ParquetFile(f)
        md = pf.metadata
        hits = {}
        for i in range(md.num_row_groups):
            tk = pf.read_row_group(i, columns=["ticker"]).column(0)
            for w in want:
                if pc.any(pc.equal(tk, w)).as_py():
                    hits.setdefault(i, []).append(w)
        parts = {w: [] for w in want}
        for i, ws in hits.items():
            t = pf.read_row_group(i)
            for w in ws:
                parts[w].append(t.filter(pc.equal(t.column("ticker"), w)))
        for w in want:
            if parts[w]:
                tt = pa.concat_tables(parts[w])
                pq.write_table(tt, out / f"{w}_{ym}.parquet")
                n = tt.num_rows
            else:
                n = 0
            print(ym, w, "rows", n, flush=True)
        total += f.bytes_fetched
        print(ym, "row groups", md.num_row_groups, "hit", sorted(hits), "MB", round(f.bytes_fetched / 1e6, 1),
              "s", round(time.time() - t0, 1), "total GB", round(total / 1e9, 2), flush=True)
        done.write_text("ok")


if __name__ == "__main__":
    main()
