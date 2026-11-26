"""Prices for the called coins, from the same public sources the research packs were built from (PLAN.md, the
amendment of Nov 26: the packs keep a pool only for its first 15 minutes, and every call found was posted later).

For each call posted Aug 10 - Oct 16 on a pump.fun coin: its curve trades and PumpSwap swaps in two windows, the post
- 15 min to the post + 61 min, and the 6 h before the post + 24 h (+ 35 s). Each source file that holds a window is
downloaded, queried for its windows' coins and deleted (a remote read of the windows pulled ~70% of a file anyway),
four at a time, each file's rows saved so a stopped run resumes:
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
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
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
WORKERS = 4                           # files read at once (each downloaded, queried with 2 threads, deleted)


def con():
    import duckdb

    c = duckdb.connect()
    c.sql("SET threads TO 2; SET memory_limit = '2GB'; SET preserve_insertion_order = false; "
          "SET enable_progress_bar = false; INSTALL httpfs; LOAD httpfs; SET http_retries = 6; "
          "SET http_timeout = 120000;")
    return c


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


def download(url: str, size: int, dst: Path) -> Path:
    err = ""
    for i in range(4):
        r = subprocess.run(["curl", "-sSLf", "--retry", "5", "--retry-all-errors", "-m", "3600", "-o", str(dst), url],
                           capture_output=True, text=True)
        if r.returncode == 0 and dst.exists() and dst.stat().st_size == size:
            return dst
        err = r.stderr.strip()[:200]
        time.sleep(5 * (i + 1))
    dst.unlink(missing_ok=True)
    raise RuntimeError(f"download failed: {url}: {err}")


SWAP_SLINKY = f"""SELECT DISTINCT s.pool AS key, epoch(s.block_time) AS ts, s.slot, s.tx_index,
       s.input_mint = '{WSOL}' AS is_buy,
       IF(s.input_mint = '{WSOL}', s.input_amount / 1e9, s.output_amount / 1e9) AS sol,
       IF(s.input_mint = '{WSOL}', s.output_amount / pow(10, coalesce(s.output_decimals, 6)),
          s.input_amount / pow(10, coalesce(s.input_decimals, 6))) AS tok, s.trader AS wallet, 'slinky' AS src
FROM read_parquet('{{src}}') s JOIN win w ON s.pool = w.key
WHERE s.dex = 'pumpswap' AND IF(s.input_mint = '{WSOL}', s.output_mint, s.input_mint) = w.coin
  AND (s.input_mint = '{WSOL}' OR s.output_mint = '{WSOL}')
  AND epoch(s.block_time) >= w.lo - 5 AND epoch(s.block_time) <= w.hi + 900
  AND s.block_time < to_timestamp({CUT})"""   # stamped on receipt (up to ~13 min late): the scorer moves them to blocks
CURVE_SLINKY = f"""SELECT DISTINCT ON (s.signature, s.payload_hash) s.mint AS key, epoch(s.block_time) AS ts, s.slot,
       s.tx_index, s.is_buy, s.sol_amount / 1e9 AS sol, s.token_amount / 1e6 AS tok,
       (s.virtual_sol_reserves / 1e9) / (s.virtual_token_reserves / 1e6) AS px, s.trade_user AS wallet,
       'slinky' AS src
FROM read_parquet('{{src}}') s JOIN win w ON s.mint = w.key
WHERE s.virtual_token_reserves > 0 AND epoch(s.block_time) >= w.lo AND epoch(s.block_time) <= w.hi
  AND s.block_time < to_timestamp({CUT})"""
SWAP_FRESH = f"""SELECT DISTINCT e.pool AS key, e.block_time::DOUBLE AS ts, e.slot::BIGINT AS slot,
       e.tx_index::INTEGER AS tx_index, {{buy}} AS is_buy, e.{{sol}} / 1e9 AS sol, e.{{tok}} / 1e6 AS tok,
       e."user" AS wallet, 'fresh' AS src
FROM read_parquet('{{src}}') e JOIN win w ON e.pool = w.key
WHERE e.success AND e.block_time >= w.lo AND e.block_time <= w.hi AND e.block_time < {CUT}"""
CURVE_FRESH = f"""SELECT DISTINCT e.mint AS key, e.block_time::DOUBLE AS ts, e.slot::BIGINT AS slot,
       e.tx_index::INTEGER AS tx_index, e.is_buy, e.sol_amount / 1e9 AS sol, e.token_amount / 1e6 AS tok,
       (e.virtual_sol_reserves / 1e9) / (e.virtual_token_reserves / 1e6) AS px, e."user" AS wallet, 'fresh' AS src
FROM read_parquet('{{src}}') e JOIN win w ON e.mint = w.key
WHERE e.success AND e.virtual_token_reserves > 0 AND e.block_time >= w.lo AND e.block_time <= w.hi
  AND e.block_time < {CUT}"""
FRESH_EV = {"buy": ("true", "user_quote_amount_in", "base_amount_out"),
            "sell": ("false", "user_quote_amount_out", "base_amount_in")}


def jobs(pack: Path, rev: str, reqs: list[dict]) -> list[dict]:
    """One job a source file (a fresh day's buys and sales together): the windows it holds, the queries to run."""
    out = []
    for kind, topic in (("swap", "swap"), ("curve", "trade")):
        rq = [q for q in reqs if q["kind"] == kind and q["key"]]
        for f in slinky_files(pack, topic):
            mine = [q for q in rq if q["lo"] <= f["last"] and q["hi"] >= f["first"] - 900 and q["lo"] < SPLIT]
            if mine:
                out.append({"name": Path(f["path"]).stem, "kind": kind, "win": mine,
                            "files": [(SLINKY + f["path"], int(f["size"]))],
                            "sql": [SWAP_SLINKY if kind == "swap" else CURVE_SLINKY]})
    for day in hb.days_between("2026-10-08", "2026-10-16"):
        fd.day_ok(day)                                   # never Oct 17 on
        d0, d1 = hb.utc(day), hb.utc(day) + hb.DAY
        info = None
        for kind, evs in (("swap", ("buy", "sell")), ("curve", ("trade",))):
            mine = [q for q in reqs if q["kind"] == kind and q["key"] and q["lo"] < d1 and q["hi"] >= d0
                    and q["hi"] >= SPLIT]
            if not mine:
                continue
            info = info or fd.remote_day(rev, day)
            sqls = []
            for ev in evs:
                if ev in FRESH_EV:
                    b, sol, tok = FRESH_EV[ev]
                    sqls.append(SWAP_FRESH.replace("{buy}", b).replace("{sol}", sol).replace("{tok}", tok))
                else:
                    sqls.append(CURVE_FRESH)
            out.append({"name": f"fresh_{kind}_{day}", "kind": kind, "win": mine, "sql": sqls,
                        "files": [(fd.resolve(rev, info["files"][ev]["path"]), info["files"][ev]["size"])
                                  for ev in evs]})
    return out


def run_job(job: dict, out: Path, log) -> str:
    part = out / "parts" / f"{job['name']}.parquet"
    if part.exists():
        return f"{job['name']}: done before"
    part.parent.mkdir(parents=True, exist_ok=True)
    dl = out / "dl"
    dl.mkdir(exist_ok=True)
    t0 = time.time()
    local = []
    try:
        for i, (u, n) in enumerate(job["files"]):
            local.append(download(u, n, dl / f"{job['name']}_{i}.parquet"))
        c = con()
        win = pd.DataFrame([{"key": q["key"], "coin": q.get("coin") or q["key"], "lo": q["lo"], "hi": q["hi"]}
                            for q in job["win"]]).drop_duplicates()
        c.register("win", win)
        df = pd.concat([c.sql(sql.replace("{src}", fd.q(p))).df() for sql, p in zip(job["sql"], local)])
        c.close()
        if len(df):
            assert df["ts"].max() < CUT
        df.to_parquet(part.with_suffix(".part"), index=False)
        os.replace(part.with_suffix(".part"), part)
    except Exception as exc:
        log(f"{job['name']}: FAILED {str(exc)[:300]}")
        raise
    finally:
        for p in local:
            p.unlink(missing_ok=True)
    msg = f"{job['name']}: {len(job['win'])} windows, {len(df):,} rows, {time.time() - t0:.0f} s"
    log(msg)
    return msg


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--calls", required=True)
    ap.add_argument("--pack", required=True, help="the old pack (meta/coverage.json, pools/)")
    ap.add_argument("--fresh", required=True, help="the fresh pack (meta/source.json: the pinned revision)")
    ap.add_argument("--out", required=True)
    ap.add_argument("--plan-only", action="store_true", help="resolve the calls and write the windows, read no price")
    ap.add_argument("--workers", type=int, default=WORKERS, help="files downloaded at once (queries use 2 threads)")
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
    js = jobs(Path(a.pack), rev, reqs)
    log(f"{len(js)} source files to read, {sum(n for j in js for _, n in j['files']) / 1e9:.0f} GB")
    if a.plan_only:
        return 0
    with ThreadPoolExecutor(a.workers) as ex:
        list(ex.map(lambda j: run_job(j, out, log), js))
    for kind in ("swap", "curve"):
        ps = [out / "parts" / f"{j['name']}.parquet" for j in js if j["kind"] == kind]
        df = pd.concat([pd.read_parquet(p) for p in ps]) if ps else pd.DataFrame()
        df.to_parquet(out / f"{kind}.parquet", index=False)
        log(f"{kind}: {len(df):,} rows saved")
    return 0


if __name__ == "__main__":
    sys.exit(main())
