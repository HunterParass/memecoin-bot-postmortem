"""Prices for the called coins, from the same public sources the research packs were built from (PLAN.md, the
amendment of Nov 26: the packs keep a pool only for its first 15 minutes, and every call found was posted later).

For each call posted Aug 10 - Oct 16 on a pump.fun coin: its curve trades and PumpSwap swaps in two windows, the post
- 15 min to the post + 61 min, and the 6 h before the post + 24 h (+ 35 s), read remotely and filtered by the coin's
pool or mint and the window's time (row groups outside are skipped):
- Aug 10 - Oct 7: Slinky21/Pumpfun_v2_dataset (CC BY 4.0): `swap` (dex 'pumpswap') and `trade`;
- Oct 8 - 16: streppy/solana-pump-open (MIT), the fresh pack's pinned revision: PumpSwap buy/sell events and pump.fun
  trade events.
Mechanism rows only (times, amounts, wallets); the scorer turns them into prices.

BLINDING: no window reaches 2026-10-17 00:00 UTC (each is cut there), no streppy day folder from Oct 17 on is listed
or opened (fresh_data.day_ok), and every query also filters block_time < the cut.

  python research/quant/round3/calls/fetch_prices.py --calls SCRATCH/calls.csv --pack /home/user/claudebot-data \\
      --fresh /home/user/claudebot-data-fresh --out SCRATCH/prices
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "research"))
sys.path.insert(0, str(ROOT))

import fresh_data as fd  # noqa: E402
import history_backtest as hb  # noqa: E402

CUT = hb.BLIND_FROM
assert CUT == datetime(2026, 10, 17, tzinfo=timezone.utc).timestamp()
WINDOW_FROM = datetime(2026, 8, 10, tzinfo=timezone.utc).timestamp()
SPLIT = datetime(2026, 10, 8, tzinfo=timezone.utc).timestamp()     # Slinky21 before, streppy from
SLINKY = "https://huggingface.co/datasets/Slinky21/Pumpfun_v2_dataset/resolve/main/"
WSOL = hb.SOL
PUMP = "6EF8rrecthR5Dkzon8Nwu78hRvfCKubJ14M5uBEwF6P"
MAX_ADDR = 3
W1 = (-900.0, 3660.0)                 # the post - 15 min to + 61 min
W2 = (86400.0 - 6 * 3600.0, 86400.0 + 35.0)   # the 6 h before + 24 h (a dead coin trades rarely)


def con():
    import duckdb

    c = duckdb.connect()
    c.sql("SET threads TO 2; SET memory_limit = '2GB'; SET preserve_insertion_order = false; "
          "SET enable_progress_bar = false; INSTALL httpfs; LOAD httpfs; SET http_retries = 6; "
          "SET http_timeout = 120000;")
    return c


def sl(xs) -> str:
    return ", ".join("'" + str(x).replace("'", "''") + "'" for x in sorted(set(xs)))


def calls_before_cut(path: Path) -> pd.DataFrame:
    """First mentions before the cut (the window's, and earlier ones so a coin called before Aug 10 is a repeat)."""
    calls = pd.read_csv(path)
    calls = calls[(~calls["repeat"]) & (calls["n_mints_in_post"] <= MAX_ADDR)]
    return calls[calls["ts"] < CUT].sort_values(["ts", "pos_in_post"]).reset_index(drop=True)   # BLINDING


def slinky_files(pack: Path, topic: str) -> list[dict]:
    cov = json.loads((pack / "meta" / "coverage.json").read_text())
    return sorted((f for f in cov if f["topic"] == topic and f.get("first") and f["last"] < CUT
                   and not f.get("refused")), key=lambda f: f["first"])


def graduations(c, pack: Path, fresh_rev: str) -> pd.DataFrame:
    """Every migration Aug 10 - Oct 16: mint, pool, g (the old source's graduate files; the fresh source's days)."""
    urls = ", ".join(f"'{SLINKY + f['path']}'" for f in slinky_files(pack, "graduate"))
    old = c.sql(f"""SELECT DISTINCT mint, pool, epoch(block_time) AS g FROM read_parquet([{urls}])
                    WHERE block_time < to_timestamp({CUT})""").df()
    parts = [old]
    for day in hb.days_between("2026-10-07", "2026-10-16"):
        fd.day_ok(day)
        url = fd.resolve(fresh_rev, f"daily/dt={day}/{fd.SRC['migr']}")
        parts.append(c.sql(f"""SELECT DISTINCT mint, pool, block_time::DOUBLE AS g FROM read_parquet('{url}')
                               WHERE success AND block_time < {CUT}""").df())
    g = pd.concat(parts).sort_values("g").drop_duplicates("mint", keep="first")
    return g.reset_index(drop=True)


def curve_pda(mint: str):
    from solders.pubkey import Pubkey

    try:
        return str(Pubkey.find_program_address([b"bonding-curve", bytes(Pubkey.from_string(mint))],
                                               Pubkey.from_string(PUMP))[0])
    except ValueError:
        return None


def resolve(calls: pd.DataFrame, grads: pd.DataFrame, pack_pools: dict) -> pd.DataFrame:
    by_mint = dict(zip(grads["mint"], zip(grads["pool"], grads["g"])))
    by_pool = {p: m for m, p in zip(grads["mint"], grads["pool"])}
    by_pool.update({p: m for p, m in pack_pools.items() if p not in by_pool})
    pdas = {curve_pda(m): m for m in set(grads["mint"]) | {a for a in calls["mint"] if a.endswith("pump")}}
    out = []
    for a in calls["mint"]:
        if a in by_mint or a.endswith("pump"):
            m, how = a, "mint"
        elif a in by_pool:
            m, how = by_pool[a], "pool"
        elif a in pdas:
            m, how = pdas[a], "curve"
        else:
            m, how = a, "unknown"         # perhaps a coin of another launchpad or a pair elsewhere: trades checked
        pool, g = by_mint.get(m, (None, None))
        out.append({"coin": m, "matched_as": how, "pool": pool, "g": g})
    return pd.concat([calls, pd.DataFrame(out)], axis=1)


def windows(calls: pd.DataFrame) -> list[dict]:
    """(kind, key, lo, hi, call) requests: curve trades before g, pool swaps from g; each cut at the blind."""
    req = []
    for r in calls.itertuples():
        for tag, (a, b) in (("w1", W1), ("w2", W2)):
            lo, hi = r.ts + a, min(r.ts + b, CUT - 1)
            if lo >= hi:
                continue
            g = r.g if r.g == r.g and r.g is not None else None
            if g is None or lo < g:
                req.append({"kind": "curve", "key": r.coin, "lo": lo, "hi": min(hi, g) if g else hi, "tag": tag})
            if g is not None and hi > g:
                req.append({"kind": "swap", "key": r.pool, "coin": r.coin, "lo": max(lo, g - 5), "hi": hi,
                            "tag": tag})
    return req


def fetch_slinky(c, files: list[dict], reqs: list[dict], kind: str, log) -> pd.DataFrame:
    out = []
    for f in files:
        mine = [q for q in reqs if q["lo"] <= f["last"] and q["hi"] >= f["first"] and q["lo"] < SPLIT]
        if not mine:
            continue
        lo = max(min(q["lo"] for q in mine), f["first"]) - 2
        hi = min(max(q["hi"] for q in mine), f["last"], SPLIT) + 2
        keys = sl(q["key"] for q in mine)
        coins = sl(q.get("coin") or q["key"] for q in mine)
        url = SLINKY + f["path"]
        t0 = time.time()
        if kind == "swap":
            df = c.sql(f"""SELECT pool AS key, epoch(block_time) AS ts, slot, tx_index, input_mint = '{WSOL}' AS is_buy,
                                  IF(input_mint = '{WSOL}', input_amount / 1e9, output_amount / 1e9) AS sol,
                                  IF(input_mint = '{WSOL}', output_amount / pow(10, coalesce(output_decimals, 6)),
                                     input_amount / pow(10, coalesce(input_decimals, 6))) AS tok, trader AS wallet
                           FROM read_parquet('{url}')
                           WHERE pool IN ({keys}) AND dex = 'pumpswap'
                             AND ((input_mint = '{WSOL}' AND output_mint IN ({coins}))
                                  OR (output_mint = '{WSOL}' AND input_mint IN ({coins})))
                             AND block_time >= to_timestamp({lo}) AND block_time <= to_timestamp({hi})
                             AND block_time < to_timestamp({CUT})""").df()
        else:
            df = c.sql(f"""SELECT mint AS key, epoch(block_time) AS ts, slot, tx_index, is_buy, sol_amount / 1e9 AS sol,
                                  token_amount / 1e6 AS tok,
                                  (virtual_sol_reserves / 1e9) / (virtual_token_reserves / 1e6) AS px,
                                  trade_user AS wallet, signature, payload_hash
                           FROM read_parquet('{url}')
                           WHERE mint IN ({keys}) AND virtual_token_reserves > 0
                             AND block_time >= to_timestamp({lo}) AND block_time <= to_timestamp({hi})
                             AND block_time < to_timestamp({CUT})""").df()
            df = df.drop_duplicates(["signature", "payload_hash"]).drop(columns=["signature", "payload_hash"])
        df["src"] = "slinky"
        out.append(df)
        log(f"{kind} {Path(f['path']).name}: {len(mine)} windows, {len(df):,} rows, {time.time() - t0:.0f} s")
    return pd.concat(out) if out else pd.DataFrame()


def fetch_fresh(c, rev: str, reqs: list[dict], kind: str, log) -> pd.DataFrame:
    out = []
    for day in hb.days_between("2026-10-08", "2026-10-16"):
        fd.day_ok(day)                                   # never Oct 17 on
        d0, d1 = hb.utc(day), hb.utc(day) + hb.DAY
        mine = [q for q in reqs if q["lo"] < d1 and q["hi"] >= d0 and q["hi"] >= SPLIT]
        if not mine:
            continue
        lo, hi = max(min(q["lo"] for q in mine), d0, SPLIT) - 2, min(max(q["hi"] for q in mine), d1) + 2
        keys = sl(q["key"] for q in mine)
        t0 = time.time()
        if kind == "swap":
            legs = []
            for ev, sol_col, tok_col, buy in (("buy", "user_quote_amount_in", "base_amount_out", True),
                                              ("sell", "user_quote_amount_out", "base_amount_in", False)):
                url = fd.resolve(rev, f"daily/dt={day}/{fd.SRC[ev]}")
                legs.append(f"""SELECT pool AS key, block_time::DOUBLE AS ts, slot::BIGINT AS slot,
                                       tx_index::INTEGER AS tx_index, {buy} AS is_buy, {sol_col} / 1e9 AS sol,
                                       {tok_col} / 1e6 AS tok, "user" AS wallet
                                FROM read_parquet('{url}')
                                WHERE success AND pool IN ({keys}) AND block_time >= {lo} AND block_time <= {hi}
                                  AND block_time < {CUT}""")
            df = c.sql(" UNION ALL ".join(legs)).df()
        else:
            url = fd.resolve(rev, f"daily/dt={day}/{fd.SRC['trade']}")
            df = c.sql(f"""SELECT mint AS key, block_time::DOUBLE AS ts, slot::BIGINT AS slot,
                                  tx_index::INTEGER AS tx_index, is_buy, sol_amount / 1e9 AS sol,
                                  token_amount / 1e6 AS tok,
                                  (virtual_sol_reserves / 1e9) / (virtual_token_reserves / 1e6) AS px,
                                  "user" AS wallet
                           FROM read_parquet('{url}')
                           WHERE success AND mint IN ({keys}) AND virtual_token_reserves > 0
                             AND block_time >= {lo} AND block_time <= {hi} AND block_time < {CUT}""").df()
        df["src"] = "fresh"
        out.append(df)
        log(f"{kind} {day}: {len(mine)} windows, {len(df):,} rows, {time.time() - t0:.0f} s")
    return pd.concat(out) if out else pd.DataFrame()


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--calls", required=True)
    ap.add_argument("--pack", required=True, help="the old pack (meta/coverage.json, pools/)")
    ap.add_argument("--fresh", required=True, help="the fresh pack (meta/source.json: the pinned revision)")
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    logf = open(out / "fetch.log", "a")

    def log(msg):
        line = f"{time.strftime('%H:%M:%S')} {msg}"
        print(line, flush=True)
        logf.write(line + "\n")
        logf.flush()

    rev = json.loads((Path(a.fresh) / "meta" / "source.json").read_text())["revision"]
    c = con()
    calls = calls_before_cut(Path(a.calls))
    gp = out / "grads.parquet"
    if not gp.exists():
        graduations(c, Path(a.pack), rev).to_parquet(gp, index=False)
    grads = pd.read_parquet(gp)
    pp = c.sql(f"""SELECT DISTINCT pool, mint FROM read_parquet('{fd.q(Path(a.pack) / "pools")}/*.parquet')
                   WHERE pool IS NOT NULL""").df()
    calls = resolve(calls, grads, dict(zip(pp["pool"], pp["mint"])))
    # one call a coin a channel: a post naming a coin's pool and mint, or a coin named again by another address
    n0 = len(calls)
    calls = calls.drop_duplicates(["channel", "coin"], keep="first")
    calls = calls[calls["ts"] >= WINDOW_FROM].reset_index(drop=True)
    log(f"{len(calls)} calls in the window ({n0 - len(calls)} same-coin mentions or earlier calls dropped)")
    calls.to_parquet(out / "calls_resolved.parquet", index=False)
    log(f"resolved: {calls['matched_as'].value_counts().to_dict()}; graduated {calls['g'].notna().sum()}")
    reqs = windows(calls)
    pd.DataFrame(reqs).to_parquet(out / "requests.parquet", index=False)
    for kind in ("swap", "curve"):
        p = out / f"{kind}.parquet"
        if p.exists():
            continue
        rq = [q for q in reqs if q["kind"] == kind and q["key"]]
        topic = "swap" if kind == "swap" else "trade"
        parts = [fetch_slinky(c, slinky_files(Path(a.pack), topic), rq, kind, log), fetch_fresh(c, rev, rq, kind, log)]
        df = pd.concat([x for x in parts if len(x)]) if any(len(x) for x in parts) else pd.DataFrame()
        if len(df):
            assert df["ts"].max() < CUT
        df.to_parquet(p, index=False)
        log(f"{kind}: {len(df):,} rows saved")
    return 0


if __name__ == "__main__":
    sys.exit(main())
