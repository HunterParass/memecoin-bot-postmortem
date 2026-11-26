"""Round 4, stability: the sources, row by row (PLAN.md, Q4 item 4). Already-read data present in both packs.

1. Coins that triggered on Oct 5 or 6 (old pack, Slinky21) and again on Oct 7 or 8 (fresh pack, streppy): their wallet
   trades up to the old trigger + 1 h, in both packs.
2. Graduates whose pool swaps are in both packs' pool files (the old files run to Oct 8 03:30): matched swaps, the
   clock offset, B's farmer facts from each, and whether qlab.pools(clock="chain") holds such a swap twice.
3. Oct 6 rebuilt from the fresh pack's source: its Oct 5 and Oct 6 curve trade events (downloaded, sha256-checked
   against the source's own record, never opened for any other day), laid out as the fresh pack's own steps do
   (fresh_data.adapt_trade, then quant_pack.wallet_day's selection), against the old pack's Oct 6 wallets file, row by
   row; then A's w_ features at every Oct 6 eligible decision from each source, and the frozen A score with the x_
   features held at the stored (old) values.

  python -I st_src.py <folder with ev-trade_2026-10-05.parquet and ev-trade_2026-10-06.parquet>
Writes out/q4_sources.md and cache/src_*.parquet.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import st_common as S  # noqa: E402

SHA = {"2026-10-05": "215f635a4bfa1afacc13ae47d105eef322c3ce0299bcbbede018af3aa1018011",   # the source's LFS oid
       "2026-10-06": "03bbf6e0f5d509791d3e59fbd302c776c9d9c6f1a806b6b83918c404a674798c"}   # = meta/fresh/source.json
KEY = ["mint", "slot", "tx_index", "wallet", "is_buy", "lam", "utok"]


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def keyed(df):
    import numpy as np

    d = df.copy()
    d["lam"] = np.round(d["sol"].to_numpy(float) * 1e9).astype(np.int64)
    d["utok"] = np.round(d["tok"].to_numpy(float) * 1e6).astype(np.int64)
    d["tx_index"] = d["tx_index"].fillna(-1).astype(np.int64)
    d["slot"] = d["slot"].fillna(-1).astype(np.int64)
    d["is_buy"] = d["is_buy"].astype(bool)
    return d


def match(a, b, key=KEY):
    """Rows matched with multiplicity: sum over keys of min(count in a, count in b)."""
    ca = keyed(a).groupby(key).size().rename("na")
    cb = keyed(b).groupby(key).size().rename("nb")
    m = ca.to_frame().join(cb, how="outer").fillna(0)
    return int(len(a)), int(len(b)), int(m.min(axis=1).sum())


def part1(q, c, L):
    import pandas as pd

    def trig(days):
        fs = q._files("curve", days)
        src = ", ".join(f"'{q.q(f)}'" for f in fs)
        t = c.sql(f"SELECT mint, ts AS t60 FROM read_parquet([{src}]) WHERE kind = 'c'").df()
        t["day"] = [q.day_of(x) for x in t["t60"]]
        return t[t["day"].isin(days)]

    old, new = trig(["2026-10-05", "2026-10-06"]), trig(["2026-10-07", "2026-10-08"])
    both = sorted(set(old["mint"]) & set(new["mint"]))
    rows = []
    tot = [0, 0, 0]
    for od in ("2026-10-05", "2026-10-06"):
        ms = sorted(set(old.loc[old["day"] == od, "mint"]) & set(both))
        if not ms:
            continue
        wo = q.wallets(od, ms, c=c)
        for nd in ("2026-10-07", "2026-10-08"):
            ms2 = sorted(set(ms) & set(new.loc[new["day"] == nd, "mint"]))
            if not ms2:
                continue
            wn = q.wallets(nd, ms2, c=c)
            import history_backtest as hb

            lo_new = hb.window(nd)[0]
            lo_old = hb.window(od)[0]
            for m in ms2:
                t60 = float(old.loc[(old["mint"] == m) & (old["day"] == od), "t60"].min())
                a = wo[(wo["mint"] == m) & (wo["ts"] >= max(lo_old, lo_new)) & (wo["ts"] < t60 + 3600)]
                b = wn[(wn["mint"] == m) & (wn["ts"] >= max(lo_old, lo_new)) & (wn["ts"] < t60 + 3600)]
                na, nb, nm = match(a, b)
                rows.append({"mint": m, "old_day": od, "new_day": nd, "old": na, "new": nb, "matched": nm})
                tot = [tot[0] + na, tot[1] + nb, tot[2] + nm]
    df = pd.DataFrame(rows)
    df.to_parquet(S.CACHE / "src_multiday.parquet", index=False)
    L += ["## 1. Coins in both packs (triggered Oct 5 - 6 in the old, again Oct 7 - 8 in the fresh)", "",
          f"- {len(both)} coins; their wallet trades from the later window start to the old trigger + 1 h: old pack "
          f"{tot[0]:,} rows, fresh pack {tot[1]:,}, matched on (slot, tx index, wallet, side, SOL, tokens) "
          f"{tot[2]:,} ({100 * tot[2] / max(tot[0], 1):.2f}% of the old, {100 * tot[2] / max(tot[1], 1):.2f}% of "
          f"the fresh).",
          f"- (coin, old day, fresh day) pairs with every row matched: "
          f"{int(((df['matched'] == df['old']) & (df['old'] == df['new'])).sum()) if len(df) else 0} of {len(df)}.", ""]


def part2(q, c, L):
    import numpy as np
    import pandas as pd

    pf = sorted((q.DATA / "pools").glob("*.parquet"))
    oldf = [p for p in pf if "T" in p.stem.split("_")[1]]
    newf = [p for p in pf if p not in oldf]
    oldf = [p for p in oldf if p.stem.split("_")[1][:8] >= "20261006"]
    src_o = ", ".join(f"'{q.q(p)}'" for p in oldf)
    src_n = ", ".join(f"'{q.q(p)}'" for p in newf if "2026-10-07" in p.name or "2026-10-08" in p.name)
    mo = set(c.sql(f"SELECT DISTINCT mint FROM read_parquet([{src_o}])").df()["mint"])
    mn = set(c.sql(f"SELECT DISTINCT mint FROM read_parquet([{src_n}])").df()["mint"])
    both = sorted(mo & mn)
    co = q.coins("all")
    g = co[co["g"].notna()].drop_duplicates("mint").set_index("mint")["g"]
    both = [m for m in both if m in g.index]
    L += ["## 2. Pool swaps in both packs (old files to Oct 8 03:30, fresh files Oct 7 - 8)", ""]
    if not both:
        L += ["- no graduate has swaps in both packs' files.", ""]
        return
    c.register("bm", pd.DataFrame({"mint": both, "g": [float(g[m]) for m in both]}))
    where = (f"sol >= {q.MIN_POOL_SOL} AND tok > 0 AND sol / tok BETWEEN {q.POOL_PX[0] * q.G!r} AND "
             f"{q.POOL_PX[1] * q.G!r}")
    a = c.sql(f"""SELECT DISTINCT p.mint, p.ts, p.slot, p.tx_index, p.is_buy, p.sol, p.tok, p.wallet, bm.g
                  FROM read_parquet([{src_o}]) p JOIN bm USING (mint) WHERE {where}""").df()
    b = c.sql(f"""SELECT DISTINCT p.mint, p.ts, p.slot, p.tx_index, p.is_buy, p.sol, p.tok, p.wallet, bm.g
                  FROM read_parquet([{src_n}]) p JOIN bm USING (mint) WHERE {where}""").df()
    # the window both packs cover: from g to g + 900 on the fresh (block) clock, and the old files' end
    end_old = float(a["ts"].max())
    a = a[(a["ts"] >= a["g"] - 5) & (a["ts"] <= a["g"] + 900) & (a["ts"] <= end_old - 60)]
    b = b[(b["ts"] >= b["g"] - 5) & (b["ts"] <= b["g"] + 900) & (b["ts"] <= end_old - 60)]
    k = ["mint", "slot", "wallet", "is_buy", "utok"]
    na, nb, nm = match(a, b, k)
    ka, kb = keyed(a), keyed(b)
    j = ka.merge(kb, on=k, suffixes=("_o", "_n"))
    dt = (j["ts_o"] - j["ts_n"]).to_numpy(float)
    same_sol = float((np.abs(j["sol_o"] - j["sol_n"]) <= 1e-9).mean()) if len(j) else float("nan")
    # does the combined folder's chain-clock read hold a matched swap twice?
    pl = q.pools(both, c, clock="chain")
    dup = pl.groupby(["mint", "slot", "tx_index", "wallet", "is_buy"]).size()
    # B's farmer facts (g .. g + 330, the biggest pool buyer left out) from each pack
    def facts(p):
        p = p[(p["ts"] >= p["g"]) & (p["ts"] <= p["g"] + 330)]
        p = p.assign(bs=np.where(p["is_buy"], p["sol"], 0.0), ss=np.where(p["is_buy"], 0.0, p["sol"]))
        w = p.groupby(["mint", "wallet"], as_index=False)[["bs", "ss"]].sum()
        ag = w.sort_values("bs").groupby("mint").tail(1)[["mint", "wallet"]].assign(ag=1)
        w = w.merge(ag, on=["mint", "wallet"], how="left")
        return set(map(tuple, w.loc[(w["ss"] > 0) & w["ag"].isna(), ["mint", "wallet"]].to_numpy()))
    fo, fn = facts(a.assign(g=a["g"])), facts(b)
    L += [f"- {len(both)} graduates (Oct 6 - 7) have swaps in both. In g .. g + 900 s, up to the old files' end: old "
          f"{na:,} swaps, fresh {nb:,}, matched on (slot, wallet, side, tokens) {nm:,} ({100 * nm / max(na, 1):.2f}% "
          f"of the old, {100 * nm / max(nb, 1):.2f}% of the fresh); same SOL on {100 * same_sol:.2f}% of matched.",
          f"- The old pack's clock minus the block's (matched swaps): median {np.median(dt):+.2f} s, 90th percentile "
          f"{np.quantile(dt, 0.9):+.2f} s, largest {dt.max():+.1f} s.",
          f"- qlab.pools(clock='chain') over the combined folder: {len(pl):,} rows for these coins; (slot, tx, wallet, "
          f"side) keys held more than once: {int((dup > 1).sum()):,}.",
          f"- B's farmer facts (wallet, coin) on these coins: old pack {len(fo):,}, fresh {len(fn):,}, in both "
          f"{len(fo & fn):,}.", ""]


def _eq(a_, b_):
    na_, nb_ = a_ is None or a_ != a_, b_ is None or b_ != b_
    if na_ or nb_:
        return na_ and nb_
    return abs(float(a_) - float(b_)) <= 1e-9 * max(1.0, abs(float(a_)))


def part3(q, c, L, folder: Path):
    import numpy as np
    import pandas as pd

    import history_backtest as hb
    import ng_feats as F
    from memebot.constants import PUMP_CURVE_K

    files = {d: folder / f"ev-trade_{d}.parquet" for d in SHA}
    L += ["## 3. Oct 6 rebuilt from the fresh pack's source (streppy's Oct 5 - 6 curve trade events)", ""]
    for d, p in files.items():
        if not p.exists() or sha256(p) != SHA[d]:
            L += [f"- {p.name}: missing or not the source's file: the check is not done.", ""]
            return
    day = "2026-10-06"
    lo, d0, d1, hi = hb.window(day)
    cut_hi = d1                                   # the download ends at Oct 7 00:00: compare before it only
    cf = q._files("curve", [day])
    srcc = ", ".join(f"'{q.q(f)}'" for f in cf)
    c.sql(f"""CREATE OR REPLACE TEMP TABLE coins AS SELECT mint, ts AS t60, least(ts + 3600, {hi}) AS until
              FROM read_parquet([{srcc}]) WHERE kind = 'c'""")
    srcs = ", ".join(f"'{q.q(files[x])}'" for x in sorted(files))
    px = "(virtual_sol_reserves / 1e9) / (virtual_token_reserves / 1e6)"
    # fresh_data.adapt_trade (landed rows; the payload key from ix_index:inner_index:log_index), then
    # quant_pack.wallet_day's selection, in one query
    new = c.sql(f"""
        WITH r AS (SELECT block_time::DOUBLE AS bt, slot::BIGINT AS slot, tx_index::INTEGER AS tx_index, signature,
                          printf('%d:%d:%d', coalesce(ix_index, -1), coalesce(inner_index, -1),
                                 coalesce(log_index, -1)) AS payload_hash,
                          mint, "user" AS wallet, is_buy, sol_amount::BIGINT AS sol_amount,
                          token_amount::BIGINT AS token_amount, virtual_sol_reserves::BIGINT AS virtual_sol_reserves,
                          virtual_token_reserves::BIGINT AS virtual_token_reserves,
                          real_token_reserves::BIGINT AS real_token_reserves,
                          creator_fee_basis_points::INTEGER AS cfee
                   FROM read_parquet([{srcs}]) WHERE success)
        SELECT DISTINCT ON (signature, payload_hash) r.mint, r.bt AS ts, r.slot, r.tx_index,
               (CAST(r.bt - {lo} AS BIGINT) * 100000 + coalesce(r.slot, 0) % 100000) * 10000
                   + coalesce(r.tx_index, 0) AS ord,
               r.wallet, coalesce(r.is_buy, false) AS is_buy, r.sol_amount / 1e9 AS sol, r.token_amount / 1e6 AS tok,
               {px} AS px, coalesce(r.real_token_reserves = 0, false) AS done,
               (virtual_sol_reserves / 1e9) * (virtual_token_reserves / 1e6) / {PUMP_CURVE_K!r} AS k, r.cfee
        FROM r JOIN coins c USING (mint)
        WHERE r.bt >= {lo} AND r.bt < {hi} AND r.bt < c.until AND r.bt < {cut_hi}
          AND r.virtual_token_reserves > 0 AND r.sol_amount > 0 AND r.token_amount > 0""").df()
    old = q.wallets(day, c=c)
    old = old[old["ts"] < cut_hi]
    na, nb, nm = match(old, new)
    _, _, nm2 = match(old, new, [k for k in KEY if k != "tx_index"])
    notx = int(old["tx_index"].isna().sum())
    # the same rows' other fields (price, ord, done, k, creator fee) where matched one to one
    ko, kn = keyed(old), keyed(new)
    j = ko.drop_duplicates(KEY, keep=False).merge(kn.drop_duplicates(KEY, keep=False), on=KEY, suffixes=("_o", "_n"))
    same = {f: float((np.abs(j[f + "_o"].astype(float) - j[f + "_n"].astype(float)) <= tol).mean())
            for f, tol in (("ts", 0.0), ("ord", 0.0), ("px", 1e-15), ("k", 1e-9), ("cfee", 0.0))}
    same["done"] = float((j["done_o"].astype(bool) == j["done_n"].astype(bool)).mean())
    L += [f"- Oct 6's trigger coins, their trades from 13 h before the day to the trigger + 1 h (before Oct 7 00:00): "
          f"old pack {na:,} rows, rebuilt from the fresh source {nb:,}, matched on (slot, tx index, wallet, side, SOL, "
          f"tokens) {nm:,} ({100 * nm / max(na, 1):.3f}% of the old, {100 * nm / max(nb, 1):.3f}% of the new); "
          f"without the transaction index in the key {nm2:,} ({100 * nm2 / max(na, 1):.3f}% of the old; the old "
          f"source has {notx} rows with no transaction index).",
          "- On the rows matched one to one (" + f"{len(j):,}" + "), the other fields equal: "
          + ", ".join(f"{k} {100 * v:.3f}%" for k, v in same.items()) + ".", ""]
    # A's w_ features at every Oct 6 eligible decision, from each source (the same order rule on both sides)
    pop = pd.read_parquet(S.CACHE / "pop.parquet")
    dec = pop[(pop["day"] == day) & pop["eligible"] & (pop["D"] - 1 < cut_hi)]
    cand = json.loads((S.QUANT / "round2/nevergrad/candidate.json").read_text())
    sf = S.score_fresh()
    order = ["ord", "slot", "tx_index", "wallet", "is_buy", "sol", "tok"]
    ob = {m: g.sort_values(order, kind="stable") for m, g in old.groupby("mint")}
    nbm = {m: g.sort_values(order, kind="stable") for m, g in new.groupby("mint")}
    rows = []
    for r in dec.itertuples():
        cut = float(r.D) - 1.0
        fo = F.wallet_feats(ob[r.mint], cut, None, r.mint) if r.mint in ob else {}
        fn = F.wallet_feats(nbm[r.mint], cut, None, r.mint) if r.mint in nbm else {}
        rows.append({"mint": r.mint, "fo": fo, "fn": fn})
    wcols = [f["name"] for f in cand["features"] if f["name"].startswith("w_") and f["name"] != "w_stale"]
    eq = {w: 0 for w in wcols}
    n = len(rows)
    for rr in rows:
        for w in wcols:
            a_, b_ = rr["fo"].get(w), rr["fn"].get(w)
            if (a_ is None or a_ != a_) and (b_ is None or b_ != b_):
                eq[w] += 1
            elif a_ is not None and b_ is not None and abs(float(a_) - float(b_)) <= 1e-9 * max(1.0, abs(float(a_))):
                eq[w] += 1
    # the frozen A score with these w_ and the stored x_ (and w_stale)
    base = dec.reset_index(drop=True)
    def feats_with(i, w):
        d = {k[2:]: base.at[i, k] for k in base.columns if k.startswith("A:x_") or k == "A:w_stale"}
        d.update({k: v for k, v in w.items() if k.startswith("w_")})
        return d
    so = sf.linear_scores(cand, [feats_with(i, rr["fo"]) for i, rr in enumerate(rows)])
    sn = sf.linear_scores(cand, [feats_with(i, rr["fn"]) for i, rr in enumerate(rows)])
    st = base["A_score"].to_numpy(float)
    thr = cand["threshold"]
    worst = sorted(eq.items(), key=lambda kv: kv[1])[:5]
    ndiff = sum(any(not _eq(rr["fo"].get(w), rr["fn"].get(w)) for w in wcols) for rr in rows)
    L += [f"- A's {len(wcols)} w_ features at the {n} Oct 6 eligible decisions (D - 1 s before Oct 7 00:00), each source "
          f"read in the same order: every column equal on at least {min(eq.values())} of {n} decisions "
          f"({sum(v == n for v in eq.values())} columns on all {n}); decisions with any w_ feature different: {ndiff}. "
          f"The least equal: " + ", ".join(f"{k} {v}/{n}" for k, v in worst) + ".",
          f"- The frozen A score (x_ and w_stale held at the stored values): old source vs fresh source largest gap "
          f"{np.max(np.abs(so - sn)):.3g}, skip flags agree on {int(((so > thr) == (sn > thr)).sum())} of {n}; the "
          f"old source in this order vs the stored score (qlab's order within a transaction): largest gap "
          f"{np.max(np.abs(so - st)):.3g}, flags agree on {int(((so > thr) == (st > thr)).sum())} of {n}.", ""]
    pd.DataFrame({"mint": base["mint"], "A_old_src": so, "A_new_src": sn, "A_stored": st}).to_parquet(
        S.CACHE / "src_oct06_scores.parquet", index=False)


def main():
    folder = Path(sys.argv[1]).resolve()
    q = S.lab()
    c = q.con(threads=2, memory_gb=2.5)
    L = ["# Q4: the sources, row by row (already-read data in both packs)", ""]
    part1(q, c, L)
    part2(q, c, L)
    part3(q, c, L, folder)
    (S.OUT / "q4_sources.md").write_text("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
