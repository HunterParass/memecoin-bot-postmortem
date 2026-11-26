"""Read remote parquet footers only (schema, rows, and a column's min/max): no row is read.

Round 4, more history (Nov 26). Used to date files before any is downloaded, so a file on or after the blind
(2026-10-17) is never opened.

  python -I footers.py URL [URL ...] [--col block_time]
"""

from __future__ import annotations

import argparse

import duckdb


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("urls", nargs="+")
    ap.add_argument("--col", default=None, help="a column whose min/max to print per file")
    ap.add_argument("--schema", action="store_true")
    a = ap.parse_args()
    c = duckdb.connect()
    c.execute("SET threads TO 1"); c.execute("LOAD httpfs")
    for u in a.urls:
        rows = c.execute(f"SELECT sum(row_group_num_rows) FROM (SELECT DISTINCT row_group_id, row_group_num_rows "
                     f"FROM parquet_metadata('{u}'))").fetchone()[0]
        print(f"== {u.rsplit('/', 1)[-1]}  rows={rows}")
        if a.schema:
            for name, typ, conv in c.execute(f"SELECT name, type, converted_type FROM parquet_schema('{u}')").fetchall():
                print(f"   {name}: {typ} {conv or ''}")
        if a.col:
            lo, hi = c.execute(f"SELECT min(stats_min), max(stats_max) FROM parquet_metadata('{u}') "
                           f"WHERE path_in_schema = '{a.col}'").fetchone()
            print(f"   {a.col}: {lo} .. {hi}")


if __name__ == "__main__":
    main()
