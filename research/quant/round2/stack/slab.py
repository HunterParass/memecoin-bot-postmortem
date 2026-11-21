"""r2-stack's lab: qlab with all 48 days unlocked as research data (FILTER_ROUND2.md) and a fast pools().

qlab.pools(mints) scans all 121 pool files (124M swaps) with an IN list: minutes a call. Here pools(mints) reads only
the files whose time range can hold the coins' swaps (from the files' own parquet statistics), with qlab's own
filters, DISTINCT and order (checked equal to qlab.pools: check_pools()).
Everything else is qlab itself.
"""
from __future__ import annotations

import os
import sys
import types
from pathlib import Path

os.environ.setdefault("QLAB_HOLDOUT_FROM", "2099-12-31")
HERE = Path(__file__).resolve().parent
QUANT = HERE.parents[1]
sys.path.insert(0, str(QUANT))
import qlab  # noqa: E402

assert qlab.HOLDOUT_FROM >= "2099", "set QLAB_HOLDOUT_FROM=2099-12-31 before importing qlab"
CACHE = HERE / "cache"


def coins_all():
    """qlab.coins() on all 48 days, cached as parquet (41 s otherwise)."""
    import pandas as pd
    p = CACHE / "coins_all.parquet"
    if p.exists():
        return pd.read_parquet(p)
    df = qlab.coins()
    df.to_parquet(p, index=False)
    return df


_FILES: list = []
_G: dict = {}
MARGIN_S = 3600.0


def _pool_files():
    """Each pool file's ts range, from its parquet statistics (empty files left out)."""
    import json
    if not _FILES:
        p = CACHE / "pool_file_ts.json"
        if not p.exists():
            import pyarrow.parquet as pq
            out = {}
            for f in sorted((qlab.DATA / "pools").glob("*.parquet")):
                md = pq.ParquetFile(f).metadata
                if not md.num_rows:
                    continue
                j = [md.schema.column(i).name for i in range(md.num_columns)].index("ts")
                st = [md.row_group(i).column(j).statistics for i in range(md.num_row_groups)]
                out[f.name] = [min(x.min for x in st), max(x.max for x in st), md.num_rows]
            p.write_text(json.dumps(out))
        for name, (lo, hi, n) in json.loads(p.read_text()).items():
            if n and lo is not None:
                _FILES.append((lo, hi, qlab.DATA / "pools" / name))
    return _FILES


_EMPTY = ["mint", "ts", "slot", "tx_index", "is_buy", "sol", "tok", "px", "wallet"]


def pools(mints, c=None):
    """qlab.pools() reading only the pool files whose ts range meets [min g - 1 h, max g + 900 s + 1 h] of the coins
    asked for (the pool data holds each graduate's swaps g .. g+900 s): the same columns, filters, DISTINCT and order.
    A coin without a graduation reads every file, as qlab does."""
    ms = set(mints)
    if not _G:
        c0 = coins_all()
        _G.update({m: g for m, g in zip(c0["mint"], c0["g"])})
    if ms - set(_G):
        raise qlab.HoldoutLocked("a coin outside the trigger coins")
    if not ms:
        return qlab._empty(_EMPTY)
    gs = [_G[m] for m in ms]
    if any(g != g for g in gs):
        fs = [f for _, _, f in _pool_files()]
    else:
        lo, hi = min(gs) - MARGIN_S, max(gs) + qlab.POOL_AFTER_S + MARGIN_S
        fs = [f for a, b, f in _pool_files() if b >= lo and a <= hi]
    if not fs:
        return qlab._empty(_EMPTY)
    c = c or qlab.con()
    src = ", ".join(f"'{qlab.q(f)}'" for f in fs)
    G = qlab.G
    return qlab._df(c, f"""SELECT DISTINCT mint, ts, slot, tx_index, is_buy, sol, tok, sol / tok AS px, wallet
                      FROM read_parquet([{src}])
                      WHERE sol >= {qlab.MIN_POOL_SOL} AND tok > 0
                        AND sol / tok BETWEEN {qlab.POOL_PX[0] * G!r} AND {qlab.POOL_PX[1] * G!r}{qlab._mints_sql(ms)}
                      ORDER BY mint, ts, slot, tx_index""")


def make_lab():
    """A module that is qlab with pools() replaced (what the survivors' code takes as `lab`)."""
    lab = types.ModuleType("slab_lab")
    lab.__dict__.update({k: v for k, v in qlab.__dict__.items() if not k.startswith("__")})
    lab.pools = pools
    return lab


LAB = make_lab()

def check_pools(n: int = 40, seed: int = 3) -> bool:
    """slab.pools equals qlab.pools (rows and order) on n random graduates spread over the 48 days."""
    import numpy as np
    c = coins_all()
    gm = sorted(set(c.loc[c["g"].notna(), "mint"]))
    pick = list(np.random.default_rng(seed).choice(gm, n, replace=False))
    a = qlab.pools(pick).reset_index(drop=True)
    b = pools(pick).reset_index(drop=True)
    ok = len(a) == len(b) and a.equals(b)
    print(f"check_pools: qlab {len(a)} rows, slab {len(b)} rows, equal {ok}", flush=True)
    return ok


if __name__ == "__main__":
    import time
    t = time.time()
    coins_all()
    print("coins", time.time() - t, flush=True)
    if "check" in sys.argv:
        check_pools()
        print("check", time.time() - t, flush=True)
