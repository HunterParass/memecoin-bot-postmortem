"""Stage 2 (research only): the pool swaps (qlab.pools) of every coin stage 1 bought that graduated, cached."""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import pandas as pd  # noqa: E402
import qlab  # noqa: E402

if __name__ == "__main__":
    e = pd.read_parquet(HERE / "cache" / "entries.parquet")
    b = e[e["fill_px"].notna() & e["g"].notna()]
    ms = sorted(set(b["mint"]))
    print(len(ms), "mints", flush=True)
    c = qlab.con()
    parts = []
    for i in range(0, len(ms), 700):
        p = qlab.pools(ms[i:i + 700], c=c)
        print(i, len(p), flush=True)
        parts.append(p)
    pd.concat(parts).to_parquet(HERE / "cache" / "pools.parquet", index=False)
