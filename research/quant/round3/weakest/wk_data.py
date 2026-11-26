"""The weakest-link study (Nov 26): the data, once. 58 pre-blind days, Aug 10 - Oct 16 2026 (the old pack and the
spent fresh pack, combined by research/fresh_data.py combine).

The universe is every TRIGGER the live scanner judges (not the look's buys, not the shadow book's eligible buys): an
entry-rule change decides which coins are bought, so the universe must not depend on today's entry rule.
- the scanner's first look found the coin at 60%+ (seen_ts), and its checks pass: not past 97%, not 15%+ under its
  high, a standard curve, a creator fee of 1% or less, 12 h old or less, the mint's first trigger day;
- daytime: the trigger's UTC hour is 6 or later (strategies.boost.skip_hours_utc skips triggers at 00-05);
- one row a mint.

For each such coin: its curve trades (qlab.curve), each second's last curve price from t60 on (what history_v2 fed
the look), and for graduates the PumpSwap swaps g .. g+900 s on the CHAIN clock (round 3's pool-holes) with the
buyback agent's buys flagged causally (exitsim.agent_flags). Cached a day at a time in cache/ (git-ignored).

Environment: QLAB_DATA=<the combined folder>, QLAB_HOLDOUT_FROM=2099-12-31, QLAB_FINAL_EXAM=1 (the last only to
unlock Oct 7 - 16, which are spent; the data holds nothing after Oct 16 and LAST_DAY refuses anything later).
"""

from __future__ import annotations

import math
import os
import pickle
import sys
from pathlib import Path

import numpy as np

os.environ.setdefault("QLAB_HOLDOUT_FROM", "2099-12-31")
HERE = Path(__file__).resolve().parent
QUANT = HERE.parents[1]
sys.path.insert(0, str(QUANT))
sys.path.insert(0, str(QUANT / "exits"))

import exitsim as xs  # noqa: E402
import qlab  # noqa: E402

CACHE = HERE / "cache"
V = 2
LAST_DAY = "2026-10-16"      # blinding: nothing on or after Oct 17 is ever read (the data stops before it too)
FRESH_FROM = "2026-10-07"
CURVE_MAX_X = 1.2            # history_v2's curve-row filter for the look's closes


def isnan(x) -> bool:
    return x is None or (isinstance(x, float) and math.isnan(x))


def check_days(ds) -> list[str]:
    ds = sorted(set(ds))
    if ds and ds[-1] > LAST_DAY:
        raise RuntimeError(f"{ds[-1]}: past {LAST_DAY} (the blind starts Oct 17)")
    return ds


def coins_all():
    import pandas as pd

    f = CACHE / f"coins_v{V}.parquet"
    if f.exists():
        return pd.read_parquet(f)
    df = qlab.coins("all")
    check_days(df["day"].unique())
    CACHE.mkdir(exist_ok=True)
    df.to_parquet(f)
    return df


def universe(cdf=None):
    """The trigger universe (module docstring): one row a mint."""
    import pandas as pd

    df = (cdf if cdf is not None else coins_all()).copy()
    df = df[df["seen_ts"].notna()].copy()
    df["look_ts"] = pd.to_numeric(df["look_ts"], errors="coerce")
    G = qlab.G
    first_day = df[df["standard"]].groupby("mint")["day"].min()
    age = df["seen_ts"] - df["created"].fillna(df["t60"])
    skip = ((df["seen_px"] > 0.97 * G) | ((1 - df["seen_px"] / df["seen_high"]) > 0.15) | ~df["standard"]
            | (df["cfee60"].fillna(0) > 100) | (age > 12 * 3600) | (df["mint"].map(first_day) < df["day"]))
    df = df[~skip].sort_values("t60").drop_duplicates("mint")
    df["hour"] = ((df["seen_ts"] // 3600) % 24).astype(int)
    df = df[df["hour"] >= 6].copy()
    df["week"] = [qlab.week_of(d) for d in df["day"]]
    df["period"] = np.where(df["day"] >= FRESH_FROM, "fresh", "old")
    check_days(df["day"].unique())
    return df.reset_index(drop=True)


POOL_KEEP_S = 400.0     # the sale is over by g+308 s (the agent-timed sale's deadline and its fill); +30 s studied


def build_pools(u) -> Path:
    """One pass over every pool file: the swaps of the universe's graduates (dust left out as qlab.pools does), one
    row a chain swap (qlab.pools(clock='chain')'s grouping), each at its block's time (qlab.chain_time), kept from
    g-5 to g+POOL_KEEP_S on that clock. Wallets are kept as a hash (the agent's flag only compares them). Streamed
    to parquet by DuckDB: a pandas frame of every swap with its wallet string doesn't fit beside the other agents."""
    import pandas as pd

    f = CACHE / f"pools_chain_v{V}.parquet"
    if f.exists():
        return f
    gr = u[u["g"].notna() & u["t85"].notna()][["mint", "g"]].drop_duplicates("mint")
    fs = sorted((qlab.DATA / "pools").glob("*.parquet"))
    CACHE.mkdir(exist_ok=True)
    raw = CACHE / f"pools_raw_v{V}.parquet"
    c = qlab.con(threads=2, memory_gb=3.0)
    c.register("gm", gr)
    src = ", ".join(f"'{qlab.q(p)}'" for p in fs)
    G = qlab.G
    # the receive stamps run up to ~13 min late (pool-holes): a wide first cut on them, the real one on the chain's
    c.sql(f"""COPY (SELECT p.mint, min(p.ts) AS ts_recv, p.slot, p.tx_index, p.is_buy, p.sol, p.tok,
                           p.sol / p.tok AS px, hash(p.wallet) AS wh
                    FROM read_parquet([{src}], union_by_name = true) p JOIN gm USING (mint)
                    WHERE p.sol >= {qlab.MIN_POOL_SOL} AND p.tok > 0
                      AND p.sol / p.tok BETWEEN {qlab.POOL_PX[0] * G!r} AND {qlab.POOL_PX[1] * G!r}
                      AND p.ts BETWEEN gm.g - 60 AND gm.g + {POOL_KEEP_S + 1200.0!r}
                    GROUP BY p.mint, p.slot, p.tx_index, p.is_buy, p.sol, p.tok, p.wallet)
              TO '{qlab.q(raw)}' (FORMAT parquet)""")
    c.close()
    df = pd.read_parquet(raw)
    df["ts"] = qlab.chain_time(df["slot"].to_numpy()) if len(df) else []
    df = df.merge(gr, on="mint")
    df = df[(df["ts"] >= df["g"] - 5) & (df["ts"] <= df["g"] + POOL_KEEP_S)].drop(columns=["g"])
    df = df.sort_values(["mint", "slot", "tx_index"], na_position="last").reset_index(drop=True)
    df.to_parquet(f, index=False)
    raw.unlink()
    return f


def build_day(day: str, u, pools_by, c=None) -> list[dict]:
    f = CACHE / f"wday_{day}_v{V}.pkl"
    if f.exists():
        return pickle.loads(f.read_bytes())
    import pandas as pd

    check_days([day])
    e = u[(u["day"] == day) & u["t85"].notna()]
    out = []
    if len(e):
        cv = qlab.curve(day, list(e["mint"]), c)
        cvg = dict(tuple(cv.groupby("mint"))) if len(cv) else {}
        for r in e.itertuples(index=False):
            g = None if isnan(r.g) else float(r.g)
            coin = {"mint": r.mint, "day": day, "week": r.week, "period": r.period, "t60": float(r.t60),
                    "seen_ts": float(r.seen_ts), "seen_px": float(r.seen_px), "t85": float(r.t85), "g": g,
                    "look": r.look, "look_ts": None if isnan(r.look_ts) else float(r.look_ts)}
            cc = cvg.get(r.mint)
            if cc is None or not len(cc):
                coin["cts"] = coin["cpx"] = coin["csol"] = np.zeros(0)
                coin["cbuy"] = np.zeros(0, bool)
                coin["closes"] = []
            else:
                coin["cts"] = cc["ts"].to_numpy(float)
                coin["cpx"] = cc["px"].to_numpy(float)
                coin["csol"] = cc["sol"].to_numpy(float)
                coin["cbuy"] = cc["is_buy"].to_numpy(bool)
                k = cc[(cc["px"] <= CURVE_MAX_X * qlab.G) & (cc["ts"] >= r.t60)].copy()
                k["sec"] = np.floor(k["ts"])
                last = k.sort_values("ord").groupby("sec", sort=True)["px"].last()
                coin["closes"] = list(zip(last.index.to_numpy(float).tolist(), last.to_numpy(float).tolist()))
            coin["curve_end"] = coin["t85"] + xs.CURVE_AFTER_T85_S
            pp = pools_by.get(r.mint) if g is not None else None
            if pp is not None and len(pp):
                pp = pp[(pp["ts"] >= g) & (pp["ts"] <= g + xs.POOL_END)]
            if pp is not None and len(pp):
                ts = pp["ts"].to_numpy(float)
                wal = pp["wh"].to_numpy()
                buy = pp["is_buy"].fillna(False).to_numpy(bool)
                sol = pp["sol"].to_numpy(float)
                coin["pts"], coin["ppx"], coin["pbuy"], coin["psol"] = ts, pp["px"].to_numpy(float), buy, sol
                fl, sp, ag = xs.agent_flags(ts, wal, buy, sol, g)
                coin["pagent"], coin["pspent"] = fl, sp
                coin["pisagent"] = (wal == ag) if ag is not None else np.zeros(len(ts), bool)
            else:
                coin["pts"] = coin["ppx"] = coin["psol"] = coin["pspent"] = np.zeros(0)
                coin["pbuy"] = coin["pagent"] = coin["pisagent"] = np.zeros(0, bool)
            out.append(coin)
    f.write_bytes(pickle.dumps(out))
    _ = pd  # pandas is needed by the groupbys above
    return out


def load(days=None, verbose: bool = False) -> list[dict]:
    """Every universe coin that reached 85% (the others can't be bought at any level tried here)."""
    import pandas as pd

    CACHE.mkdir(exist_ok=True)
    u = universe()
    ds = check_days(days or sorted(u["day"].unique()))
    need = [d for d in ds if not (CACHE / f"wday_{d}_v{V}.pkl").exists()]
    pools_by = {}
    if need:
        pl = pd.read_parquet(build_pools(u))
        pools_by = dict(tuple(pl.groupby("mint")))
    c = qlab.con()
    out = []
    for d in ds:
        out += build_day(d, u, pools_by, c)
        if verbose:
            print(d, len(out), flush=True)
    return out


if __name__ == "__main__":
    u = universe()
    print(len(u), "triggers in the universe;", int(u["t85"].notna().sum()), "reached 85%")
    print(u.groupby("period").size().to_dict())
    print(u["look"].value_counts().to_dict())
    cs = load(verbose=True)
    print(len(cs), "coins cached")
