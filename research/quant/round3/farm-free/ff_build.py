"""farm-free: the raw pieces every registry is built from, cached once (old history only).

- looks: every look that said "bought", keyed by (mint, day) from each day file (r2-audit's A4 fix), with that day's
  trigger row (t60, g, standard).
- list300: at each look, its last 300 curve trades at or before look_ts - 1, summed by wallet (SD300's list; also
  (e)'s registry rows, as r2-audit's fix_tape.py builds them).
- crowd: at each look, the crowd read's late buyers: the latest 100 curve trades the `finalized` read returns (ts at
  or before look_ts - 13 s), the wallets that bought in its last 180 s (boost.crowd_at_buy; store.late_buyers_put).
- poolfacts: every looked-at coin that graduated, each wallet's pool buys and sells in g..g+330 s and its sells in
  the decision-path recorder's two windows (g+28..g+44, g+292..g+322), with the trade counts each read would see.
- hold: at each decision row (r2-nevergrad's 7,123), every wallet's net tokens from the coin's curve trades at or
  before D - 1 (all holders, and so the top 19), and the same from its last 300 trades (the (e) coin list).

python ff_build.py [looks|lists|pools|hold|all]"""

from __future__ import annotations

import gzip
import json
import pickle
import sys

import ff_common as C
import numpy as np
import pandas as pd

qlab = C.qlab


def looks() -> pd.DataFrame:
    p = C.CACHE / "looks.parquet"
    if p.exists():
        return pd.read_parquet(p)
    rows = []
    for d in qlab.days("discovery"):
        for r in json.loads(gzip.decompress((qlab.DATA / "days" / f"day_{d}.json.gz").read_bytes())):
            if r["kind"] == "c" and r.get("look") and r["look"][0] == "bought" and r["look"][1] is not None:
                rows.append({"mint": r["mint"], "day": d, "look_ts": float(r["look"][1])})
    lk = pd.DataFrame(rows).drop_duplicates(["mint", "day"])
    co = qlab.coins("discovery").sort_values("t60").drop_duplicates(["mint", "day"])
    lk = lk.merge(co[["mint", "day", "t60", "g", "standard"]], on=["mint", "day"], how="inner")
    lk = lk.sort_values(["day", "mint"]).reset_index(drop=True)
    lk.to_parquet(p, index=False)
    return lk


def lists() -> None:
    lk = looks()
    c = qlab.con()
    l3, cr = [], []
    for d in qlab.days("discovery"):
        ld = lk[lk["day"] == d][["mint", "look_ts"]]
        if ld.empty:
            continue
        c.register("ld", ld)
        src = ", ".join(f"'{qlab.q(f)}'" for f in qlab._files("wallets", [d]))
        l3.append(c.sql(f"""
            WITH t AS (SELECT w.mint, w.wallet, w.is_buy, w.sol, w.tok,
                              row_number() OVER (PARTITION BY w.mint ORDER BY w.ord DESC) AS rn
                       FROM read_parquet([{src}]) w JOIN ld USING (mint) WHERE w.ts <= ld.look_ts - 1)
            SELECT mint, wallet, sum(CASE WHEN is_buy THEN sol ELSE 0 END) AS buy_sol,
                   sum(CASE WHEN is_buy THEN 0 ELSE sol END) AS sell_sol,
                   sum(CASE WHEN is_buy THEN tok ELSE 0 END) AS buy_tok,
                   sum(CASE WHEN is_buy THEN 0 ELSE tok END) AS sell_tok
            FROM t WHERE rn <= {C.LIST_N} GROUP BY 1, 2""").df().assign(day=d))
        cr.append(c.sql(f"""
            WITH t AS (SELECT w.mint, w.wallet, coalesce(w.is_buy, false) AS is_buy, w.ts, ld.look_ts,
                              row_number() OVER (PARTITION BY w.mint ORDER BY w.ord DESC) AS rn
                       FROM read_parquet([{src}]) w JOIN ld USING (mint)
                       WHERE w.ts <= ld.look_ts - {C.FINALIZED_LAG})
            SELECT DISTINCT mint, wallet FROM t
            WHERE rn <= {C.CROWD_N} AND is_buy AND ts >= look_ts - {C.CROWD_BACK}""").df().assign(day=d))
        c.unregister("ld")
        print(d, len(l3[-1]), len(cr[-1]), flush=True)
    for name, parts in (("list300", l3), ("crowd", cr)):
        df = pd.concat(parts, ignore_index=True)
        df["wh"] = C.wallet_hash(df["wallet"])
        df.drop(columns="wallet").to_parquet(C.CACHE / f"{name}.parquet", index=False)
        print(name, "rows", len(df), flush=True)


def pools() -> None:
    lk = looks()
    gr = lk[lk["g"].notna()].groupby("mint", as_index=False)["g"].min()
    c = qlab.con(threads=2, memory_gb=3.0)
    c.sql(f"SET temp_directory = '{qlab.q(C.CACHE / 'duck_tmp')}'")
    c.register("gr", gr)
    src = ", ".join(f"'{qlab.q(f)}'" for f in sorted((qlab.DATA / "pools").glob("*.parquet")))
    (a1, z1), (a2, z2) = C.V4_WINDOWS
    win = f"((s.ts - s.g BETWEEN {a1} AND {z1}) OR (s.ts - s.g BETWEEN {a2} AND {z2}))"
    # the swap files overlap in time: DISTINCT drops a swap seen twice (as qlab.pools does)
    df = c.sql(f"""
        WITH s AS (SELECT DISTINCT p.mint, p.ts, p.slot, p.tx_index, p.is_buy, p.sol, p.tok, p.wallet, gr.g
                   FROM read_parquet([{src}]) p JOIN gr USING (mint)
                   WHERE p.sol >= {qlab.MIN_POOL_SOL} AND p.tok > 0 AND p.ts >= gr.g AND p.ts <= gr.g + {C.WIN})
        SELECT s.mint, s.wallet, sum(CASE WHEN s.is_buy THEN s.sol ELSE 0 END) AS buy_sol,
               sum(CASE WHEN s.is_buy THEN 0 ELSE s.sol END) AS sell_sol,
               sum(CASE WHEN NOT s.is_buy AND {win} THEN s.sol ELSE 0 END) AS sell_win,
               count(*) AS n_full, sum(CASE WHEN {win} THEN 1 ELSE 0 END) AS n_win
        FROM s GROUP BY 1, 2""").df()
    df["wh"] = C.wallet_hash(df["wallet"])
    agent = df.sort_values("buy_sol").groupby("mint").tail(1)[["mint", "wh"]].assign(agent=True)
    df = df.drop(columns="wallet").merge(agent, on=["mint", "wh"], how="left")
    df["agent"] = df["agent"].astype("boolean").fillna(False).astype(bool)
    df.to_parquet(C.CACHE / "poolfacts.parquet", index=False)
    print("pool rows", len(df), "coins", df["mint"].nunique(), "of graduated looked-at coins", len(gr), flush=True)


def hold() -> None:
    """Per decision row: (wh, net, tb) over all the coin's trades to D - 1, and over its last 300."""
    rows = C.base_rows()
    c = qlab.con()
    out: dict = {}
    for d, grp in rows.groupby("day"):
        wal = qlab.wallets(d, list(grp["mint"].unique()), c=c)
        by = {m: g for m, g in wal.groupby("mint", sort=False)}
        for r in grp.itertuples():
            w = by.get(r.mint)
            rec = {"all": None, "l300": None}
            if w is not None:
                w = w[w["ts"] <= float(r.D) - 1]
                for k, ww in (("all", w), ("l300", w.iloc[-C.LIST_N:])):
                    if not len(ww):
                        continue
                    code, uniq = pd.factorize(ww["wallet"], sort=False)
                    nw = len(uniq)
                    isb = ww["is_buy"].astype("boolean").fillna(False).to_numpy(bool)
                    tok = ww["tok"].to_numpy(float)
                    tb = np.bincount(code, tok * isb, nw)
                    net = np.clip(tb - np.bincount(code, tok * ~isb, nw), 0, None)
                    rec[k] = (C.wallet_hash(uniq), net, tb)
            out[r.Index] = rec
        print(d, flush=True)
    (C.CACHE / "hold.pkl").write_bytes(pickle.dumps(out, protocol=pickle.HIGHEST_PROTOCOL))


if __name__ == "__main__":
    what = sys.argv[1] if len(sys.argv) > 1 else "all"
    if what in ("looks", "all"):
        lk = looks()
        print("looks", len(lk), "days", lk["day"].nunique(), "a day", round(len(lk) / lk["day"].nunique(), 1),
              "graduated", round(lk["g"].notna().mean(), 3), "standard", round(lk["standard"].mean(), 3))
    if what in ("lists", "all"):
        lists()
    if what in ("pools", "all"):
        pools()
    if what in ("hold", "all"):
        hold()
