"""The regime study's mechanism builder (HYPOTHESES.md here): every market event the state variables count, from the
combined pack (Aug 10 - Oct 16 2026). No outcome of the rule is read here: no `ret`, no outcome file, no look price.

What it writes (cache/, ignored by git):
- coins.parquet: one row a trigger coin (the curve pass's 'c' rows): mint, day, t60, created, t85, g, std, cfee60,
  seen_ts; rl marks a rule-like coin (standard, 85% within its 2 h, not completed within 15 s of its 85%).
- grads.parquet: one row a rule-like graduate, its pool and crowd facts on the chain's clock (the curve trades' block
  times; round 3's pool-holes): open_x (the first pool swap's price over the graduation price), hold300 (the last
  swap's price at or before g+300 s over the graduation price), alast (the buyback agent's last buy after g, within
  g+900 s), a_n / a_sol (its buys and SOL), pbuy (other wallets' pool buy SOL in g..g+294 s), crowd / crowd_sol (wallets
  that bought the curve at 80%+ of the graduation price in the 10 min before g and sold in the pool in g..g+294 s, and
  that sale's SOL).
- days.json: the loaded days.

The agent: the PDA ["boost_vault", pool] (memebot.data.chain_paths.boost_authority), the buyer its buys name.

  QLAB_FINAL_EXAM=1 .venv/bin/python research/quant/round3/regime/rg_events.py      # ~10 min, 3 threads
"""

from __future__ import annotations

import glob
import json
import os
import sys
import time
from pathlib import Path

os.environ.setdefault("QLAB_DATA", "/home/user/claudebot-combined")
os.environ.setdefault("QLAB_HOLDOUT_FROM", "2099-12-31")
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "research"))
sys.path.insert(0, str(ROOT / "research" / "quant"))

import history_backtest as hb  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import qlab  # noqa: E402

CACHE = HERE / "cache"
BLIND = "2026-10-17"               # never a day on or after it
G = hb.GRAD_PRICE_SOL
RL_WAIT_S = 15.0                   # rule-like: at 85%+ for more than the look's 15 s before completing
SALE_S = 294.0                     # the bot's sale window opens at g+294 s
CROWD_PX, CROWD_WIN_S = 0.8, 600.0  # the last stretch: curve buys at 80%+ of the graduation price, 10 min before g
THREADS = 3


def con():
    return qlab.con(threads=THREADS, memory_gb=3.0)


def loaded_days() -> list[str]:
    ds = qlab.days("all")
    bad = [d for d in ds if d >= BLIND]
    if bad:
        raise RuntimeError(f"{bad[0]}: on or after the blind ({BLIND}); never read")
    return ds


def build_coins(ds: list[str], c) -> pd.DataFrame:
    fs = qlab._files("curve", ds)
    src = ", ".join(f"'{qlab.q(f)}'" for f in fs)
    df = c.sql(f"""SELECT mint, ts AS t60, created, t85, g, k60, cfee60, seen_ts
                   FROM read_parquet([{src}]) WHERE kind = 'c'""").df()
    df["day"] = [qlab.day_of(t) for t in df["t60"]]
    df = df[df["day"].isin(ds)].copy()
    if (df["g"].dropna().map(qlab.day_of) >= BLIND).any():
        raise RuntimeError("a graduation on or after the blind")
    df["std"] = (df["k60"] - 1).abs() <= hb.STANDARD_K_TOL
    df["rl"] = df["std"] & df["t85"].notna() & (df["g"].isna() | (df["g"] - df["t85"] > RL_WAIT_S))
    return df.sort_values("t60").reset_index(drop=True)


def slot_table(ds: list[str], c) -> None:
    """The chain's clock as a table: each slot holding a curve trade, its earliest event time (kept monotone)."""
    s, t = qlab.slot_clock()
    c.register("clock_df", pd.DataFrame({"slot": s.astype(np.int64), "cts": t.astype(float)}))
    c.sql("CREATE OR REPLACE TABLE clock AS SELECT * FROM clock_df ORDER BY slot")
    c.unregister("clock_df")


def crowd_wallets(ds: list[str], tg: pd.DataFrame, c) -> pd.DataFrame:
    """(mint, wallet): the curve's last-stretch buyers of each target graduate."""
    c.register("tg_df", tg[["mint", "g"]])
    out = []
    for d in ds:
        fs = qlab._files("wallets", [d])
        if not fs:
            continue
        src = ", ".join(f"'{qlab.q(f)}'" for f in fs)
        out.append(c.sql(f"""SELECT DISTINCT w.mint, w.wallet FROM read_parquet([{src}]) w JOIN tg_df t USING (mint)
                             WHERE w.is_buy AND w.px >= {CROWD_PX * G!r} AND w.ts BETWEEN t.g - {CROWD_WIN_S} AND t.g
                             """).df())
    c.unregister("tg_df")
    return pd.concat(out).drop_duplicates() if out else pd.DataFrame({"mint": [], "wallet": []})


def pool_rows(tg: pd.DataFrame, cw: pd.DataFrame, c, log=print) -> pd.DataFrame:
    """The targets' pool swaps (dust out, one row a chain swap), flagged agent / crowd, on the chain's clock."""
    from memebot.data.chain_paths import boost_authority

    files = sorted(glob.glob(str(qlab.DATA / "pools" / "*.parquet")))
    c.register("tg_df", tg[["mint", "g"]])
    # each target's pool: the one holding most of its swaps
    pm = []
    for f in files:
        pm.append(c.sql(f"""SELECT p.mint, p.pool, count(*) AS n FROM read_parquet('{qlab.q(f)}') p
                            SEMI JOIN tg_df USING (mint) GROUP BY 1, 2""").df())
    pm = pd.concat(pm).groupby(["mint", "pool"], as_index=False)["n"].sum()
    pm = pm.sort_values("n", ascending=False).drop_duplicates("mint")
    pm["agent"] = [boost_authority(p) for p in pm["pool"]]
    c.register("ag_df", pm[["mint", "pool", "agent"]])
    c.register("cw_df", cw.assign(crowd=True))
    where = f"""p.sol >= {qlab.MIN_POOL_SOL} AND p.tok > 0
                AND p.sol / p.tok BETWEEN {qlab.POOL_PX[0] * G!r} AND {qlab.POOL_PX[1] * G!r}"""
    parts = []
    t0 = time.time()
    for i, f in enumerate(files):
        parts.append(c.sql(f"""SELECT DISTINCT p.mint, p.slot, p.tx_index, p.is_buy, p.sol, p.tok,
                                      p.wallet = a.agent AS is_agent, coalesce(w.crowd, false) AS is_crowd
                               FROM read_parquet('{qlab.q(f)}') p JOIN ag_df a ON a.mint = p.mint AND a.pool = p.pool
                               LEFT JOIN cw_df w ON w.mint = p.mint AND w.wallet = p.wallet
                               WHERE {where} AND p.slot IS NOT NULL""").df())
        if i % 20 == 0:
            log(f"  pool file {i + 1}/{len(files)} ({time.time() - t0:.0f} s)")
    for n in ("tg_df", "ag_df", "cw_df"):
        c.unregister(n)
    df = pd.concat(parts).drop_duplicates(["mint", "slot", "tx_index", "is_buy", "sol", "tok", "is_agent"])
    df["ts"] = qlab.chain_time(df["slot"].to_numpy())
    return df.sort_values(["mint", "slot", "tx_index"]).reset_index(drop=True)


def grad_facts(tg: pd.DataFrame, pr: pd.DataFrame) -> pd.DataFrame:
    gm = dict(zip(tg["mint"], tg["g"]))
    rows = []
    for m, x in pr.groupby("mint", sort=False):
        g = gm[m]
        t = x["ts"].to_numpy(float) - g
        px = (x["sol"] / x["tok"]).to_numpy(float) / G
        buy = x["is_buy"].to_numpy(bool)
        ag = x["is_agent"].to_numpy(bool)
        cr = x["is_crowd"].to_numpy(bool)
        sol = x["sol"].to_numpy(float)
        after = t >= -1.0
        w300 = after & (t <= 300.0)
        wsale = after & (t <= SALE_S)
        agb = ag & buy & after & (t <= 900.0)
        rows.append({
            "mint": m,
            "open_x": float(px[after][0]) if after.any() else np.nan,
            "hold300": float(px[w300][-1]) if w300.any() else np.nan,
            "alast": float(t[agb].max()) if agb.any() else np.nan,
            "a_n": int(agb.sum()), "a_sol": float(sol[agb].sum()),
            "pbuy": float(sol[wsale & buy & ~ag].sum()),
            "crowd_n_sells": int((wsale & ~buy & cr).sum()),
            "crowd_sol": float(sol[wsale & ~buy & cr].sum()),
            "n_swaps_300": int(w300.sum()),
        })
    f = pd.DataFrame(rows)
    # distinct dumping wallets need the wallet: counted from the flagged sales below
    return tg.merge(f, on="mint", how="left")


def crowd_counts(tg: pd.DataFrame, cw: pd.DataFrame, c) -> pd.DataFrame:
    """Distinct last-stretch buyers who sold in the pool in g..g+294 s, a target (one more pass over the pools)."""
    files = sorted(glob.glob(str(qlab.DATA / "pools" / "*.parquet")))
    c.register("tg_df", tg[["mint", "g"]])
    c.register("cw_df", cw)
    parts = []
    for f in files:
        parts.append(c.sql(f"""SELECT DISTINCT p.mint, p.wallet, p.slot FROM read_parquet('{qlab.q(f)}') p
                               JOIN cw_df w ON w.mint = p.mint AND w.wallet = p.wallet
                               WHERE NOT p.is_buy AND p.sol >= {qlab.MIN_POOL_SOL} AND p.slot IS NOT NULL""").df())
    for n in ("tg_df", "cw_df"):
        c.unregister(n)
    df = pd.concat(parts).drop_duplicates()
    df["ts"] = qlab.chain_time(df["slot"].to_numpy())
    df = df.merge(tg[["mint", "g"]], on="mint")
    df = df[(df["ts"] >= df["g"] - 1.0) & (df["ts"] <= df["g"] + SALE_S)]
    n = df.groupby("mint")["wallet"].nunique().rename("crowd").reset_index()
    nb = cw.groupby("mint")["wallet"].nunique().rename("crowd_buyers").reset_index()
    return n.merge(nb, on="mint", how="outer")


def main() -> int:
    if os.environ.get("QLAB_FINAL_EXAM") != "1":
        print("set QLAB_FINAL_EXAM=1 (only to unlock Oct 7 - 16; the fresh test is spent)")
        return 2
    CACHE.mkdir(exist_ok=True)
    t0 = time.time()
    ds = loaded_days()
    c = con()
    co = build_coins(ds, c)
    co.to_parquet(CACHE / "coins.parquet", index=False)
    print(f"{len(co)} trigger rows on {len(ds)} days ({ds[0]} .. {ds[-1]}); rule-like {int(co['rl'].sum())}")
    tg = co[co["rl"] & co["g"].notna()].drop_duplicates("mint")[["mint", "day", "t60", "t85", "g", "created"]]
    print(f"{len(tg)} rule-like graduates")
    cw = crowd_wallets(ds, tg, c)
    print(f"{len(cw)} last-stretch buyer rows ({time.time() - t0:.0f} s)")
    pr = pool_rows(tg, cw, c)
    print(f"{len(pr)} pool swaps of the targets ({time.time() - t0:.0f} s)")
    gf = grad_facts(tg, pr)
    cc = crowd_counts(tg, cw, c)
    gf = gf.merge(cc, on="mint", how="left")
    gf["crowd"] = gf["crowd"].fillna(0)
    gf.to_parquet(CACHE / "grads.parquet", index=False)
    (CACHE / "days.json").write_text(json.dumps(ds))
    print(f"done in {time.time() - t0:.0f} s; agent buys a graduate (median) {gf['a_n'].median():.0f}, "
          f"agent SOL {gf['a_sol'].median():.2f}, last buy {gf['alast'].median():.0f} s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
