"""The old-history backtest's free data (Ideas #400, Nov 14; the owner: "go v2").

Slinky21/Pumpfun_v2_dataset on Hugging Face (CC BY 4.0, "Data provided by [Slink21]. Pumpfun Solana Dataset (2026)."):
pump.fun's own trade events with the curve's virtual reserves (`trade`), each migration with its pool (`graduate`),
and every DEX swap, PumpSwap's included (`swap`), Aug 9 13:36 - Oct 8 03:30 UTC in files of ~12 h, each stamped with
its END time. This turns them into research/history_backtest.py's day files (the same rows its Dune query returns),
so `history_backtest.py replay` and `calibrate` score them with the paper system's own ShadowBook.

Nothing is kept but what the backtest needs: each file is downloaded to a scratch folder, read with DuckDB, and
deleted. The curve's price is the bot's own, (virtual SOL / virtual tokens) after each trade; the pool's is each
swap's SOL over its tokens, as in the Dune version.

BLINDING: a file is used only if its last trade is before 2026-10-17 00:00 UTC (from its footer, before any row is
read), and every day is cut by history_backtest.window(). The dataset ends Oct 8 today; the guard holds if it grows.

  python research/history_v2.py files     # every file's span and rows (footers only): coverage.json
  python research/history_v2.py curve     # the triggers and their curve trades, a day at a time (~36 GB read)
  python research/history_v2.py pools     # PumpSwap swaps of the graduated triggers, 0-15 min after (~277 GB read)
  python research/history_v2.py build     # the day files for history_backtest.py (raw/day_*.json.gz)
  python research/history_v2.py all       # the four in order; resumable (finished files and days are skipped)

A coin's graduation is its curve's completing buy (real token reserves reach 0), read from the curve itself: the
dataset's migration files have holes (the longest 28.7 h). A day whose span crosses a hole between trade or swap
files (over MAX_GAP_S) is skipped and said so.

Nov 16: every step knows what it was made with. A curve day from an older version of this file is read again, a pool
file is read again when the graduated coins in its span changed, and a day file is built again when its curve day, the
pool files or the build changed: after an update, `all` redoes what the update touched and nothing else. Every output
is written whole or not at all (a stopped run left half files that the next run took for finished ones).
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "research"))

import history_backtest as hb  # noqa: E402

from memebot.constants import PUMP_CURVE_K  # noqa: E402

REPO = "Slinky21/Pumpfun_v2_dataset"
BASE = f"https://huggingface.co/datasets/{REPO}/resolve/main/"
TREE = f"https://huggingface.co/api/datasets/{REPO}/tree/main/p01_2026-08_to_2026-11?recursive=true"
OUT = hb.OUT / "v2"                      # small outputs (not committed: .gitignore)
CACHE = OUT / "cache"                    # one file at a time per worker, deleted after use
SOL = hb.SOL
POOL_AFTER_S = 900.0                     # pool swaps kept from the migration to 15 min after it
MAX_GAP_S = 120.0                        # a day is used only if its span has no gap between files over this
WORKERS = 3
G = hb.GRAD_PRICE_SOL
# Nov 15 (the laptop's first run: means of +900% a buy over a +0.5% median): a pool price is a swap's SOL over its
# tokens, so a dust swap gives any price at all. Kept: swaps of 0.001 SOL+ priced within 0.05x-50x the graduation
# price (the buyback lifts a pool ~1.5-3x in its first minutes; a 50x in 15 minutes is a broken row). The curve can't
# trade above the graduation price on a standard curve (Nov 16, two real files: 734 of 734 completed at exactly 1.00x):
# a curve price over 1.2x it is a non-standard curve's row.
MIN_POOL_SOL = 0.001
POOL_PX = (0.05, 50.0)
CURVE_MAX_X = 1.2
RATE_MB = 15                             # MB/s a download, so the bot's own feeds on the same line keep their room
MEMORY_GB = 4                            # DuckDB's working memory (it spills to the scratch folder past it)
THREADS = 2                              # DuckDB's cores: 2 where the bot shares the PC; more on a spare laptop
# Bump when what a step writes changes: older outputs are then made again (see the docstring).
CURVE_V = 2     # 2 (Nov 16): the scanner's first look from every trade (seen_*), trades ordered without rounding
BUILD_V = 2     # 2 (Nov 16): the scanner's look and the bot's own look at the buy level on each coin's row
POOL_COLS = ("mint VARCHAR, ts DOUBLE, slot BIGINT, tx_index INTEGER, is_buy BOOLEAN, sol DOUBLE, tok DOUBLE, "
             "wallet VARCHAR, pool VARCHAR")


def stamp_of(path: str) -> float:
    m = re.search(r"_(\d{8}T\d{6})\.parquet$", path)
    return datetime.strptime(m.group(1), "%Y%m%dT%H%M%S").replace(tzinfo=timezone.utc).timestamp()


def listing() -> list[dict]:
    with urllib.request.urlopen(TREE, timeout=120) as r:
        tree = json.loads(r.read().decode())
    return sorted(({"path": x["path"], "size": x.get("size", 0), "topic": x["path"].split("/")[2],
                    "end": stamp_of(x["path"])} for x in tree
                   if x.get("type") == "file" and x["path"].endswith(".parquet")), key=lambda f: f["end"])


def q(path) -> str:
    """A path inside a SQL string: forward slashes (Windows too), a quote in a folder's name doubled."""
    return Path(path).as_posix().replace("'", "''")


def con(net: bool = False, memory_gb: float | None = None):
    import duckdb

    c = duckdb.connect()
    # the bot shares the PC: two cores by default (--threads), a few GB (past that DuckDB works from the scratch
    # folder instead)
    tmp = CACHE / "duckdb_tmp"
    tmp.mkdir(parents=True, exist_ok=True)
    c.sql(f"SET threads TO {THREADS}; SET memory_limit = '{memory_gb or MEMORY_GB:g}GB'; "
          f"SET temp_directory = '{q(tmp)}'; "
          "SET preserve_insertion_order = false;")
    if net:
        c.sql("INSTALL httpfs; LOAD httpfs;")
    return c


_NET: list = []


def footer_span(url: str) -> tuple[float, float, int]:
    """(first, last block time, rows) from the file's footer statistics alone (no row is read)."""
    if not _NET:
        _NET.append(con(net=True))
    rows = _NET[0].sql(f"""SELECT stats_min, stats_max, row_group_num_rows FROM parquet_metadata('{url}')
                     WHERE path_in_schema = 'block_time'""").fetchall()
    lo = min(_ts(r[0]) for r in rows)
    hi = max(_ts(r[1]) for r in rows)
    return lo, hi, sum(int(r[2]) for r in rows)


def _ts(s: str) -> float:
    s = str(s).replace(" ", "T")
    s = s if re.search(r"[+-]\d\d(:?\d\d)?$", s) else s + "+00:00"
    return datetime.fromisoformat(s).timestamp()


def usable(f: dict) -> bool:
    return f.get("last") is not None and f["last"] < hb.BLIND_FROM


def write_json(path: Path, obj) -> None:
    hb.write_whole(path, json.dumps(obj, indent=0).encode())


def read_json(path: Path):
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return None


def cmd_files() -> list[dict]:
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / "coverage.json"
    known = {f["path"]: f for f in read_json(path) or []}
    out = []
    for f in listing():
        if f["topic"] not in ("trade", "graduate", "swap"):
            continue
        if f["path"] in known and known[f["path"]].get("size") == f["size"]:
            out.append(known[f["path"]])
            continue
        if f["end"] - 16 * 3600 >= hb.BLIND_FROM:   # by its name alone it can only hold blinded rows: never opened
            f.update(first=None, last=None, rows=0, refused="blinded")
        else:
            f["first"], f["last"], f["rows"] = footer_span(BASE + f["path"])
            if f["last"] >= hb.BLIND_FROM:
                f["refused"] = "reaches the blinded window"
        out.append(f)
        if len(out) % 20 == 0:
            write_json(path, out)
    write_json(path, out)
    for topic in ("trade", "graduate", "swap"):
        fs = [f for f in out if f["topic"] == topic and usable(f)]
        if fs:
            gaps = [(b["first"] - a["last"]) for a, b in zip(fs, fs[1:]) if b["first"] - a["last"] > MAX_GAP_S]
            print(f"{topic}: {len(fs)} files, {hb.stamp(fs[0]['first'])} to {hb.stamp(fs[-1]['last'])}, "
                  f"{sum(f['rows'] for f in fs):,} rows, {sum(f['size'] for f in fs) / 1e9:.1f} GB; gaps over "
                  f"{MAX_GAP_S:g} s between files: {len(gaps)}"
                  + (f" (longest {max(gaps) / 3600:.1f} h)" if gaps else ""))
    return out


def files(topic: str) -> list[dict]:
    known = read_json(OUT / "coverage.json")
    if known is None:
        raise SystemExit("run `files` first")
    return sorted((f for f in known if f["topic"] == topic and usable(f)), key=lambda f: f["first"])


def download(f: dict) -> Path:
    CACHE.mkdir(parents=True, exist_ok=True)
    local = CACHE / Path(f["path"]).name
    if local.exists() and local.stat().st_size == f["size"]:
        return local                                  # a stopped run's finished download
    err = ""
    for i in range(4):
        # in bytes: curl before 8.x doesn't take "15.0M"
        cap = ["--limit-rate", str(int(RATE_MB * 1e6))] if RATE_MB and RATE_MB > 0 else []
        try:
            r = subprocess.run(["curl", "-sSLf", "-m", "7200", "--retry", "3", *cap, "-o", str(local),
                                BASE + f["path"]], capture_output=True, text=True)
        except OSError as exc:
            raise RuntimeError(f"curl isn't on this PC's PATH ({exc}): Windows 10 and later ship it") from exc
        if r.returncode == 0 and local.exists() and local.stat().st_size == f["size"]:
            return local
        err = r.stderr.strip()[:200]
        time.sleep(2 ** (i + 1))
    local.unlink(missing_ok=True)
    raise RuntimeError(f"download failed: {f['path']}: {err}")


def clear_cache() -> None:
    shutil.rmtree(CACHE, ignore_errors=True)


def cmd_grads() -> None:
    c = con(net=True)
    urls = ", ".join(f"'{BASE + f['path']}'" for f in files("graduate"))
    c.sql(f"""COPY (SELECT DISTINCT mint, pool, epoch(block_time) AS g FROM read_parquet([{urls}])
                    WHERE block_time < to_timestamp({hb.BLIND_FROM}) ORDER BY g)
              TO '{q(OUT / "grads.parquet")}' (FORMAT parquet)""")
    n = c.sql(f"SELECT count(*), count(DISTINCT mint) FROM '{q(OUT / 'grads.parquet')}'").fetchall()[0]
    print(f"grads: {n[0]:,} migrations of {n[1]:,} coins")


def curve_days() -> list[Path]:
    """The curve days of this version (an older version's are made again by `curve`, never read)."""
    return [p for p in sorted((OUT / "curve").glob("day_*.parquet")) if curve_current(p)]


def curve_current(path: Path) -> bool:
    if not path.exists():
        return False
    try:
        return con().sql(f"SELECT max(v) FROM '{q(path)}' WHERE kind = 'c'").fetchall()[0][0] in (CURVE_V, None)
    except Exception:   # no such column (an older version), or a file a stopped run left half written
        return False


def graduated_triggers() -> Path:
    """(mint, g) of every built day's triggers that reached the buy level and graduated: the pools pass's list."""
    out = OUT / "graduated_triggers.parquet"
    days = curve_days()
    if not days:
        raise SystemExit("no curve day yet: run `curve` first")
    src = ", ".join(f"'{q(p)}'" for p in days)
    tmp = out.with_suffix(".part")
    con().sql(f"""COPY (SELECT DISTINCT mint, g FROM read_parquet([{src}])
                        WHERE kind = 'c' AND t85 IS NOT NULL AND g IS NOT NULL ORDER BY g, mint)
                  TO '{q(tmp)}' (FORMAT parquet)""")
    os.replace(tmp, out)
    return out


def pools_one(f: dict, grads: Path) -> str:
    """One swap file's PumpSwap swaps 0-15 min after each graduated trigger. Skipped when it was already read for
    the same graduated coins (the sidecar .json holds their fingerprint): a day added to the curve pass later, or a
    changed trigger, reads its swap files again instead of leaving its graduates without a pool."""
    name = Path(f["path"]).name
    done = OUT / "pools" / (Path(f["path"]).stem + ".parquet")
    side = done.with_suffix(".json")
    done.parent.mkdir(parents=True, exist_ok=True)
    c = con(memory_gb=max(1.0, MEMORY_GB / 2))   # WORKERS of these at once
    span = c.sql(f"""SELECT mint, g FROM '{q(grads)}' WHERE g >= {f['first'] - POOL_AFTER_S} AND g < {f['last'] + 5}
                     ORDER BY g, mint""").fetchall()
    fp = hashlib.sha1(repr([(m, round(g, 3)) for m, g in span]).encode()).hexdigest()
    had = read_json(side) if done.exists() else None
    if had is not None and had.get("fp") == fp:
        return f"{name}: already read"
    tmp = done.with_suffix(".part")
    if not span:   # no graduated trigger in this file's span: nothing to read in it
        c.sql(f"CREATE OR REPLACE TEMP TABLE none ({POOL_COLS}); COPY none TO '{q(tmp)}' (FORMAT parquet)")
        c.close()
        os.replace(tmp, done)
        write_json(side, {"fp": fp, "coins": 0, "swaps": 0})
        return f"{name}: no graduated trigger in its span"
    if done.exists() and had is None and pool_file_holds(c, done, span, f):
        # read before this file kept fingerprints, and it holds these coins' pools: taken as it is
        write_json(side, {"fp": fp, "coins": len(span), "from": "an earlier version"})
        return f"{name}: already read"
    local = download(f)
    try:
        c.sql(f"""COPY (
            SELECT g.mint, epoch(s.block_time) AS ts, s.slot, s.tx_index,
                   s.input_mint = '{SOL}' AS is_buy,
                   IF(s.input_mint = '{SOL}', s.input_amount / 1e9, s.output_amount / 1e9) AS sol,
                   IF(s.input_mint = '{SOL}', s.output_amount / pow(10, coalesce(s.output_decimals, 6)),
                      s.input_amount / pow(10, coalesce(s.input_decimals, 6))) AS tok, s.trader AS wallet, s.pool
            FROM read_parquet('{q(local)}') s
            JOIN '{q(grads)}' g ON g.mint = IF(s.input_mint = '{SOL}', s.output_mint, s.input_mint)
            WHERE s.dex = 'pumpswap' AND (s.input_mint = '{SOL}' OR s.output_mint = '{SOL}')
              AND epoch(s.block_time) >= g.g - 5 AND epoch(s.block_time) < g.g + {POOL_AFTER_S}
              AND s.block_time < to_timestamp({hb.BLIND_FROM})
        ) TO '{q(tmp)}' (FORMAT parquet)""")
        n = c.sql(f"SELECT count(*) FROM read_parquet('{q(tmp)}')").fetchall()[0][0]
        c.close()
        os.replace(tmp, done)
        write_json(side, {"fp": fp, "coins": len(span), "swaps": n})
        return f"{name}: {n:,} PumpSwap swaps near migrations"
    finally:
        local.unlink(missing_ok=True)


def pool_file_holds(c, done: Path, span: list, f: dict) -> bool:
    """Whether a pool file read by an earlier version (no fingerprint) holds the pools of the graduated triggers its
    span has now: at least 4 in 5 of those that graduated well inside the span have a swap in it."""
    inside = {m for m, g in span if f["first"] + 5 <= g < f["last"] - POOL_AFTER_S}
    try:
        have = {r[0] for r in c.sql(f"SELECT DISTINCT mint FROM '{q(done)}'").fetchall()}
    except Exception:
        return False
    if not inside:
        return bool(have)
    return len(inside & have) >= 0.8 * len(inside)


def cmd_pools() -> None:
    grads = graduated_triggers()
    try:
        with ThreadPoolExecutor(WORKERS) as ex:
            for msg in ex.map(lambda f: pools_one(f, grads), files("swap")):
                print(msg, flush=True)
    finally:
        clear_cache()


def covered(fs: list[dict], lo: float, hi: float) -> tuple[list[dict], str | None]:
    """The files [lo, hi) needs, and why they don't cover it (a hole between files, or past the data's end)."""
    need = [f for f in fs if f["last"] >= lo and f["first"] < hi]
    if not need or need[0]["first"] > lo + MAX_GAP_S or need[-1]["last"] < hi - MAX_GAP_S:
        return need, "outside the data"
    for a, b in zip(need, need[1:]):
        if b["first"] - a["last"] > MAX_GAP_S:
            return need, f"a {(b['first'] - a['last']) / 3600:.1f} h hole between files"
    return need, None


def day_ready(day: str, trade_files: list[dict], swap_files: list[dict]) -> tuple[list[dict], str | None]:
    """The trade files a day's span needs, and why it can't be built: the trades' span, and the swaps' from the
    day's start to its last sale."""
    lo, d0, _, hi = hb.window(day)
    need, why = covered(trade_files, lo, hi)
    if why:
        return need, f"trades: {why}"
    _, why = covered(swap_files, d0, hi)
    return need, f"swaps: {why}" if why else None


def curve_day(c, day: str, local: list[Path]) -> int:
    """The day's triggers (first trade at 60%+ of graduation) and their curve trades in the hold's window."""
    lo, d0, d1, hi = hb.window(day)
    boost = hb_cfg()
    watch, buy = boost.entry_frac * hb.GRAD_PRICE_SOL, (boost.buy_frac or boost.entry_frac) * hb.GRAD_PRICE_SOL
    urls = ", ".join(f"'{q(p)}'" for p in local)
    out = OUT / "curve" / f"day_{day}.parquet"
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix(".part")
    span = (f"block_time >= to_timestamp({lo}) AND block_time < to_timestamp({hi}) AND virtual_token_reserves > 0 "
            "AND sol_amount > 0 AND token_amount > 0")
    px = "(virtual_sol_reserves / 1e9) / (virtual_token_reserves / 1e6)"
    c.sql(f"""
-- only the coins with a trade at the watch level on the day: a few percent of the coins (Nov 16: every coin's trades
-- in memory was 3 GB for 24 h of files)
CREATE OR REPLACE TEMP TABLE cand AS
SELECT DISTINCT mint FROM read_parquet([{urls}])
WHERE {span} AND block_time >= to_timestamp({d0}) AND block_time < to_timestamp({d1}) AND {px} >= {watch!r};
-- `ord`: a trade's place in time, exact (Nov 16: the old key, a float past 2^53, lost the place in the block). The
-- dataset leaves tx_index empty on some rows (~300 a file): they sort first in their slot.
CREATE OR REPLACE TEMP TABLE p AS
SELECT DISTINCT ON (signature, payload_hash) epoch(block_time) AS ts, slot, tx_index, mint, trade_user AS wallet,
       is_buy, sol_amount / 1e9 AS sol, token_amount / 1e6 AS tok, {px} AS px,
       coalesce(real_token_reserves = 0, false) AS done,
       (virtual_sol_reserves / 1e9) * (virtual_token_reserves / 1e6) / {PUMP_CURVE_K!r} AS k,
       creator_fee_basis_points AS cfee,
       (CAST(epoch(block_time) - {lo} AS BIGINT) * 100000 + coalesce(slot, 0) % 100000) * 10000
           + coalesce(tx_index, 0) AS ord
FROM read_parquet([{urls}])
WHERE {span} AND mint IN (SELECT mint FROM cand);
CREATE OR REPLACE TEMP TABLE info AS
WITH coins AS (SELECT mint, min(ts) AS created, min(ts) FILTER (WHERE px >= {watch!r}) AS t60 FROM p GROUP BY mint)
SELECT c.mint, c.created, c.t60,
       arg_min(p.px, p.ord) FILTER (WHERE p.px >= {watch!r}) AS px60,
       min(p.ts) FILTER (WHERE p.px >= {buy!r} AND p.ts >= c.t60 AND p.ts < c.t60 + {hb.WAIT_S}) AS t85,
       coalesce(sum(p.sol) FILTER (WHERE p.ts >= c.t60 - 300 AND p.ts < c.t60), 0) AS tape_vol,
       count(*) FILTER (WHERE p.ts >= c.t60 - 300 AND p.ts < c.t60) AS tape_n,
       min(p.ts) FILTER (WHERE p.done AND p.ts >= c.t60) AS g,
       -- Nov 15: the scanner's own checks at the trigger: the standard curve (its constant product within 2% of
       -- 30 SOL x 1.073B tokens; mayhem curves and coins quoted in another asset are 1.2x-66x off) and the
       -- creator's fee
       arg_min(p.k, p.ord) FILTER (WHERE p.px >= {watch!r}) AS k60,
       arg_min(p.cfee, p.ord) FILTER (WHERE p.px >= {watch!r}) AS cfee60
FROM coins c JOIN p USING (mint)
WHERE c.t60 >= {d0} AND c.t60 < {d1}
GROUP BY c.mint, c.created, c.t60;
-- Nov 16: the scanner's first look that finds the coin at the watch level, from every trade (history_backtest's
-- first_look is its twin): a look every POLL_S sees the seconds that are over; the last trade before a look is what
-- it sees; a coin that has completed its curve isn't seen. With the coin's high since its first trade at the level.
CREATE OR REPLACE TEMP TABLE sight AS
WITH r AS (SELECT p.mint, p.ts, p.px, p.done, i.g, lead(p.ts) OVER w AS nxt,
                  max(p.px) OVER (w ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS high
           FROM p JOIN info i USING (mint) WHERE p.ts >= i.t60
           WINDOW w AS (PARTITION BY p.mint ORDER BY p.ord)),
s AS (SELECT *, ceil((ts + {hb.LOOK_LAG_S}) / {hb.POLL_S}) * {hb.POLL_S} AS look FROM r
      WHERE px >= {watch!r} AND NOT done)
-- (the completing buy's own second is never seen: events of one transaction share a place in the block, so a trade
-- of that second can sort after the completing one)
SELECT mint, min(look) AS seen_ts, arg_min(px, look) AS seen_px, arg_min(high, look) AS seen_high
FROM s WHERE (nxt IS NULL OR nxt + {hb.LOOK_LAG_S} > look) AND (g IS NULL OR (ts < g AND g + {hb.LOOK_LAG_S} > look))
GROUP BY mint;
COPY (SELECT 'c' AS kind, i.mint, i.t60 AS ts, i.px60 AS px, i.created, i.t85, i.tape_vol, i.tape_n, i.g,
             i.k60, i.cfee60::DOUBLE AS cfee60, s.seen_ts, s.seen_px, s.seen_high, {CURVE_V} AS v,
             NULL::BIGINT AS slot, NULL::INTEGER AS tx_index, NULL::DOUBLE AS sol, NULL::BOOLEAN AS is_buy,
             NULL::BIGINT AS ord
      FROM info i LEFT JOIN sight s USING (mint)
      UNION ALL
      SELECT 't', p.mint, p.ts, p.px, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, {CURVE_V},
             p.slot, p.tx_index, p.sol, p.is_buy, p.ord
      FROM p JOIN info i USING (mint)
      WHERE i.t85 IS NOT NULL AND p.ts >= i.t60 - 900 AND p.ts < i.t85 + 245 * 60)
TO '{q(tmp)}' (FORMAT parquet);""")
    n = c.sql(f"SELECT count(*) FROM read_parquet('{q(tmp)}') WHERE kind = 'c'").fetchall()[0][0]
    os.replace(tmp, out)
    return n


def hb_cfg():
    from memebot.config import Config

    return Config().strategies.boost


def cmd_curve(days: list[str]) -> None:
    trade, swap = files("trade"), files("swap")
    plan = []
    for day in days:
        try:
            need, why = day_ready(day, trade, swap)
        except (hb.Blinded, ValueError) as exc:
            print(f"{day}: {exc}")
            continue
        if why:
            print(f"{day}: skipped: {why}")
        elif not curve_current(OUT / "curve" / f"day_{day}.parquet"):
            plan.append((day, need))
    have: dict[str, Path] = {}
    pool = ThreadPoolExecutor(2)
    try:
        for i, (day, need) in enumerate(plan):
            # fetch what this day and the next need (two streams), drop what no later day needs
            ahead = {f["path"]: f for d, n in plan[i:i + 2] for f in n}
            futs = {p: pool.submit(download, f) for p, f in ahead.items() if p not in have}
            for p, fut in futs.items():
                have[p] = fut.result()
            t0 = time.time()
            c = con()   # a connection a day: nothing of the day before stays in memory
            n = curve_day(c, day, [have[f["path"]] for f in need])
            c.close()
            print(f"{day}: {n} triggers from {len(need)} files ({time.time() - t0:.0f} s)", flush=True)
            later = {f["path"] for _, nn in plan[i + 1:] for f in nn}
            for p in [p for p in have if p not in later]:
                have.pop(p).unlink(missing_ok=True)
    finally:
        pool.shutdown(wait=True, cancel_futures=True)
        clear_cache()


def looks(closes: list[tuple], coins: dict[str, dict], boost) -> dict[str, list]:
    """The bot's own look at the buy level for each coin the scanner triggers on: mint -> [decision, time]
    (history_backtest.look). `closes`: (mint, second, last curve price in it), in order."""
    by: dict[str, list] = {}
    for m, ts, px in closes:
        by.setdefault(m, []).append((ts, px))
    out = {}
    buy = boost.buy_frac or boost.entry_frac
    for m, c in coins.items():
        if c["seen_ts"] is None:
            continue
        if c["t85"] is None:
            out[m] = [f"never reached {buy:.0%}", None]
            continue
        g = c["g"]
        d, at = hb.look([x for x in by.get(m, []) if g is None or x[0] < g], c["seen_ts"], g, buy, boost.max_buy_frac,
                        boost.buy_check_s, boost.buy_wait_minutes * 60)
        out[m] = [d, at]
    return out


def build_stamp(src: Path, pools: list[Path]) -> dict:
    """What a day file was built from: this build, its curve day and the pool files as they are now."""
    st = src.stat()
    return {"build": BUILD_V, "curve": [st.st_size, st.st_mtime_ns],
            "pools": [len(pools), sum(p.stat().st_size for p in pools), max((p.stat().st_mtime_ns for p in pools),
                                                                            default=0)]}


def cmd_build(days: list[str]) -> None:
    """history_backtest's day rows: 'c' a coin (its graduation from the curve's completing buy), 'm' 1-minute and 's'
    1-second bars of the curve and the pool, as its Dune query builds them. A day is built again when its curve day,
    the pool files or this build changed since (stamps.json)."""
    c = con()
    hb.RAW.mkdir(parents=True, exist_ok=True)
    boost = hb_cfg()
    pool_files = sorted((OUT / "pools").glob("*.parquet"))
    if pool_files:
        pl_src = "read_parquet([" + ", ".join(f"'{q(p)}'" for p in pool_files) + "], union_by_name = true)"
    else:
        print("no pool file yet (run `pools`): graduated coins have no sale price and are left out of the read")
        c.sql(f"CREATE OR REPLACE TEMP TABLE no_pools ({POOL_COLS})")
        pl_src = "no_pools"
    stamps_path = hb.RAW / "v2_stamps.json"
    stamps = read_json(stamps_path) or {}
    bare = [0, 0]
    for day in days:
        src, dst = OUT / "curve" / f"day_{day}.parquet", hb.raw_path(day)
        if not src.exists():
            continue
        if not curve_current(src):
            print(f"{day}: its curve day is from an older version: run `curve` (or `all`) first")
            continue
        stamp = build_stamp(src, pool_files)
        if dst.exists() and stamps.get(day) == stamp:
            continue
        c.sql(f"""
CREATE OR REPLACE TEMP TABLE coin AS SELECT * FROM '{q(src)}' WHERE kind = 'c';
CREATE OR REPLACE TEMP TABLE curve AS
SELECT mint, ts, ord, px, sol, false AS pool FROM '{q(src)}' WHERE kind = 't' AND px <= {CURVE_MAX_X * G!r};
-- Nov 14: the dataset leaves tx_index empty on some rows (thousands a file); a null key made a bar's open or close
-- null. The slot orders them, and its own trades keep their order in it as best the data allows.
CREATE OR REPLACE TEMP TABLE pl AS
SELECT p.mint, p.ts, coalesce(p.slot, 0) * 10000 + coalesce(p.tx_index, 0) AS ord, p.sol / p.tok AS px, p.sol,
       true AS pool
FROM {pl_src} p JOIN coin w ON p.mint = w.mint
WHERE w.g IS NOT NULL AND w.t85 IS NOT NULL AND p.tok > 0 AND p.sol >= {MIN_POOL_SOL}
  AND p.sol / p.tok BETWEEN {POOL_PX[0] * G!r} AND {POOL_PX[1] * G!r};
CREATE OR REPLACE TEMP TABLE k AS
SELECT x.*, w.t85, w.g FROM (SELECT * FROM curve UNION ALL SELECT * FROM pl) x JOIN coin w USING (mint)
WHERE w.t85 IS NOT NULL AND x.ts >= w.ts - 900 AND x.ts < w.t85 + 245 * 60;""")
        rows = c.sql(f"""
WITH mins AS (SELECT 'm' AS kind, mint, floor(ts / 60) * 60 AS ts, pool, arg_min(px, ord) AS o, max(px) AS h,
                     min(px) AS l, arg_max(px, ord) AS c, sum(sol) AS vol, count(*) AS n FROM k GROUP BY ALL),
secs AS (SELECT 's' AS kind, mint, floor(ts) AS ts, pool, arg_min(px, ord) AS o, max(px) AS h, min(px) AS l,
                arg_max(px, ord) AS c, sum(sol) AS vol, count(*) AS n FROM k
         WHERE ts >= t85 - {hb.SEC_LEAD_S} AND ts < IF(g IS NOT NULL AND g < t85 + 3600, g + 420, t85 + 900)
         GROUP BY ALL)
SELECT 'c' AS kind, c.mint, c.ts, false AS pool, c.px AS o, NULL::DOUBLE AS h, NULL::DOUBLE AS l, NULL::DOUBLE AS c,
       c.tape_vol AS vol, c.tape_n AS n, c.created, c.t85, c.g, c.k60, c.cfee60, c.seen_ts, c.seen_px, c.seen_high
FROM coin c
UNION ALL SELECT kind, mint, ts, pool, o, h, l, c, vol, n, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL FROM mins
UNION ALL SELECT kind, mint, ts, pool, o, h, l, c, vol, n, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL FROM secs
""").fetchall()
        cols = ("kind", "mint", "ts", "pool", "o", "h", "l", "c", "vol", "n", "created", "t85", "g", "k", "cfee",
                "seen_ts", "seen_px", "seen_high")
        out = [dict(zip(cols, r)) for r in rows]
        coins = {r["mint"]: r for r in out if r["kind"] == "c"}
        # the bot's look, from each second's last curve price since the coin's first trade at the watch level
        closes = c.sql("""SELECT k.mint, floor(k.ts) AS ts, arg_max(k.px, k.ord) FROM k JOIN coin w USING (mint)
                          WHERE NOT k.pool AND k.ts >= w.ts GROUP BY ALL ORDER BY 1, 2""").fetchall()
        decided = looks(closes, coins, boost)
        with_pool = {r[0] for r in c.sql("SELECT DISTINCT mint FROM pl").fetchall()}
        for m, r in coins.items():
            r["seen"] = None if r["seen_ts"] is None else [r["seen_ts"], r["seen_px"], r["seen_high"]]
            r["look"] = decided.get(m)
        for r in out:
            for key in ("seen_ts", "seen_px", "seen_high"):
                r.pop(key, None)
            if r["kind"] != "c":
                for key in ("created", "t85", "g", "k", "cfee"):
                    del r[key]
        grads = [m for m, r in coins.items() if r["g"] is not None and r["t85"] is not None]
        no_pool = sum(m not in with_pool for m in grads)
        bare[0] += no_pool
        bare[1] += len(grads)
        hb.write_whole(dst, gzip.compress(json.dumps(out, separators=(",", ":")).encode()))
        stamps[day] = stamp
        write_json(stamps_path, stamps)
        print(f"{day}: {len(coins)} coins crossing 60%, {sum(r['seen'] is not None for r in coins.values())} seen "
              f"by a look, {sum(bool(r['look']) and r['look'][0] == 'bought' for r in coins.values())} the bot's "
              f"look buys, {len(out):,} rows" + (f"; {no_pool} of {len(grads)} graduated coins without a pool swap"
                                                if no_pool else ""), flush=True)
    if bare[1] and bare[0] > 0.1 * bare[1]:
        print(f"WARNING: {bare[0]:,} of {bare[1]:,} graduated coins have no pool swap in the pool files: run `pools` "
              f"again (it reads again what the curve pass changed), then `build`. They are left out of the read.")


def main(argv: list[str] | None = None) -> int:
    global RATE_MB, WORKERS, MEMORY_GB, THREADS
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("cmd", choices=("files", "grads", "curve", "pools", "build", "all"))
    ap.add_argument("--from", dest="since", default="2026-08-10")
    ap.add_argument("--to", dest="until", default="2026-10-08")
    ap.add_argument("--rate", type=float, default=RATE_MB,
                    help=f"MB/s a download (default {RATE_MB}; {WORKERS} at once); 0 = no cap")
    ap.add_argument("--workers", type=int, default=WORKERS, help="downloads at once in the pools pass")
    ap.add_argument("--memory", type=float, default=MEMORY_GB, help=f"GB DuckDB may hold (default {MEMORY_GB})")
    ap.add_argument("--threads", type=int, default=THREADS,
                    help=f"cores DuckDB may use (default {THREADS}: the bot's PC; more on a machine without the bot)")
    a = ap.parse_args(argv)
    RATE_MB, WORKERS, MEMORY_GB, THREADS = a.rate, max(1, a.workers), max(1, int(a.memory)), max(1, a.threads)
    days = hb.days_between(a.since, a.until)
    steps = ("files", "curve", "pools", "build") if a.cmd == "all" else (a.cmd,)
    for s in steps:
        print(f"== {s} ({hb.stamp(time.time())} UTC)", flush=True)
        {"files": lambda: cmd_files(), "grads": cmd_grads, "pools": cmd_pools,
         "curve": lambda: cmd_curve(days), "build": lambda: cmd_build(days)}[s]()
    clear_cache()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
