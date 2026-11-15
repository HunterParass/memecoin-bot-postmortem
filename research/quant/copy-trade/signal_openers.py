"""At each graduated coin's g+30: its openers' records from earlier settled coins (as-of join on known_ts)."""
import sys
from pathlib import Path
import numpy as np, pandas as pd
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import qlab  # noqa

CACHE = HERE / "cache"

def build():
    c = qlab.con(memory_gb=3)
    c.sql(f"CREATE VIEW ev AS SELECT * FROM read_parquet('{CACHE}/openers.parquet')")
    c.sql("""CREATE TABLE cum AS SELECT wallet, known_ts,
               count(*) OVER w AS n, sum(ln(greatest(ratio,1e-3))) OVER w AS slr,
               sum(CASE WHEN ratio > 1.03 THEN 1 ELSE 0 END) OVER w AS nwin
             FROM ev WINDOW w AS (PARTITION BY wallet ORDER BY known_ts ROWS UNBOUNDED PRECEDING)""")
    df = c.sql("""SELECT e.mint, e.wallet, e.g, e.first_dt, e.buy_sol, coalesce(c.n,0) n, coalesce(c.slr,0) slr,
                         coalesce(c.nwin,0) nwin
                  FROM ev e ASOF LEFT JOIN cum c ON e.wallet = c.wallet AND e.g + 30 > c.known_ts""").df()
    df.to_parquet(CACHE / "openers_asof.parquet", index=False)
    return df

if __name__ == "__main__":
    d = build(); print(len(d)); print(d.n.describe())
