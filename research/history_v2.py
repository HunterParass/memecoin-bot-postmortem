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
"""

from __future__ import annotations

import argparse
import gzip
import json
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
# trade above the graduation price on a standard curve: a curve price over 1.2x it is a non-standard curve's row.
MIN_POOL_SOL = 0.001
POOL_PX = (0.05, 50.0)
CURVE_MAX_X = 1.2
RATE_MB = 15                             # MB/s a download, so the bot's own feeds on the same line keep their room


def stamp_of(path: str) -> float:
    m = re.search(r"_(\d{8}T\d{6})\.parquet$", path)
    return datetime.strptime(m.group(1), "%Y%m%dT%H%M%S").replace(tzinfo=timezone.utc).timestamp()


def listing() -> list[dict]:
    with urllib.request.urlopen(TREE, timeout=120) as r:
        tree = json.loads(r.read().decode())
    return sorted(({"path": x["path"], "size": x.get("size", 0), "topic": x["path"].split("/")[2],
                    "end": stamp_of(x["path"])} for x in tree
                   if x.get("type") == "file" and x["path"].endswith(".parquet")), key=lambda f: f["end"])


def con():
    import duckdb

    c = duckdb.connect()
    c.sql("INSTALL httpfs; LOAD httpfs; SET threads TO 2;")   # the bot shares the PC: two cores at most
    return c


def footer_span(c, url: str) -> tuple[float, float, int]:
    """(first, last block time, rows) from the file's footer statistics alone (no row is read)."""
    rows = c.sql(f"""SELECT stats_min, stats_max, row_group_num_rows FROM parquet_metadata('{url}')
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


def cmd_files() -> list[dict]:
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / "coverage.json"
    known = {f["path"]: f for f in json.loads(path.read_text())} if path.exists() else {}
    c = con()
    out = []
    for f in listing():
        if f["topic"] not in ("trade", "graduate", "swap"):
            continue
        if f["path"] in known:
            out.append(known[f["path"]])
            continue
        if f["end"] - 16 * 3600 >= hb.BLIND_FROM:   # by its name alone it can only hold blinded rows: never opened
            f.update(first=None, last=None, rows=0, refused="blinded")
        else:
            f["first"], f["last"], f["rows"] = footer_span(c, BASE + f["path"])
            if f["last"] >= hb.BLIND_FROM:
                f["refused"] = "reaches the blinded window"
        out.append(f)
        path.write_text(json.dumps(out, indent=0))
    path.write_text(json.dumps(out, indent=0))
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
    path = OUT / "coverage.json"
    if not path.exists():
        raise SystemExit("run `files` first")
    return [f for f in json.loads(path.read_text()) if f["topic"] == topic and usable(f)]


def download(f: dict) -> Path:
    CACHE.mkdir(parents=True, exist_ok=True)
    local = CACHE / Path(f["path"]).name
    for i in range(4):
        cap = ["--limit-rate", f"{RATE_MB}M"] if RATE_MB else []
        r = subprocess.run(["curl", "-sSLf", "-m", "7200", "--retry", "3", *cap, "-o", str(local), BASE + f["path"]],
                           capture_output=True, text=True)
        if r.returncode == 0 and local.exists() and local.stat().st_size == f["size"]:
            return local
        time.sleep(2 ** (i + 1))
    raise RuntimeError(f"download failed: {f['path']}: {r.stderr.strip()[:200]}")


def cmd_grads() -> None:
    c = con()
    urls = ", ".join(f"'{BASE + f['path']}'" for f in files("graduate"))
    c.sql(f"""COPY (SELECT DISTINCT mint, pool, epoch(block_time) AS g FROM read_parquet([{urls}])
                    WHERE block_time < to_timestamp({hb.BLIND_FROM}) ORDER BY g)
              TO '{OUT / "grads.parquet"}' (FORMAT parquet)""")
    n = c.sql(f"SELECT count(*), count(DISTINCT mint) FROM '{OUT / 'grads.parquet'}'").fetchall()[0]
    print(f"grads: {n[0]:,} migrations of {n[1]:,} coins")


def graduated_triggers() -> Path:
    """(mint, g) of every built day's triggers that reached the buy level and graduated: the pools pass's list."""
    out = OUT / "graduated_triggers.parquet"
    con().sql(f"""COPY (SELECT DISTINCT mint, g FROM read_parquet('{(OUT / "curve").as_posix()}/day_*.parquet')
                        WHERE kind = 'c' AND t85 IS NOT NULL AND g IS NOT NULL)
                  TO '{out.as_posix()}' (FORMAT parquet)""")
    return out


def pools_one(f: dict, grads: Path) -> str:
    done = OUT / "pools" / (Path(f["path"]).stem + ".parquet")
    if done.exists():
        return f"{Path(f['path']).name}: already read"
    n_g = con().sql(f"""SELECT count(*) FROM '{grads.as_posix()}'
                         WHERE g >= {f['first'] - POOL_AFTER_S} AND g < {f['last'] + 5}""").fetchall()[0][0]
    if not n_g:   # no graduated trigger in this file's span: nothing to read in it
        done.parent.mkdir(parents=True, exist_ok=True)
        con().sql(f"COPY (SELECT NULL::VARCHAR AS mint LIMIT 0) TO '{done.as_posix()}' (FORMAT parquet)")
        return f"{Path(f['path']).name}: no graduated trigger in its span"
    local = download(f)
    try:
        c = con()
        done.parent.mkdir(parents=True, exist_ok=True)
        tmp = done.with_suffix(".tmp")
        c.sql(f"""COPY (
            SELECT g.mint, epoch(s.block_time) AS ts, s.slot, s.tx_index,
                   s.input_mint = '{SOL}' AS is_buy,
                   IF(s.input_mint = '{SOL}', s.input_amount / 1e9, s.output_amount / 1e9) AS sol,
                   IF(s.input_mint = '{SOL}', s.output_amount / pow(10, coalesce(s.output_decimals, 6)),
                      s.input_amount / pow(10, coalesce(s.input_decimals, 6))) AS tok, s.trader AS wallet, s.pool
            FROM read_parquet('{local.as_posix()}') s
            JOIN '{grads.as_posix()}' g ON g.mint = IF(s.input_mint = '{SOL}', s.output_mint, s.input_mint)
            WHERE s.dex = 'pumpswap' AND (s.input_mint = '{SOL}' OR s.output_mint = '{SOL}')
              AND epoch(s.block_time) >= g.g - 5 AND epoch(s.block_time) < g.g + {POOL_AFTER_S}
              AND s.block_time < to_timestamp({hb.BLIND_FROM})
        ) TO '{tmp.as_posix()}' (FORMAT parquet)""")
        n = c.sql(f"SELECT count(*) FROM read_parquet('{tmp.as_posix()}')").fetchall()[0][0]
        tmp.rename(done)
        return f"{Path(f['path']).name}: {n:,} PumpSwap swaps near migrations"
    finally:
        local.unlink(missing_ok=True)


def cmd_pools() -> None:
    grads = graduated_triggers()
    with ThreadPoolExecutor(WORKERS) as ex:
        for msg in ex.map(lambda f: pools_one(f, grads), files("swap")):
            print(msg, flush=True)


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
    urls = ", ".join(f"'{p.as_posix()}'" for p in local)
    out = OUT / "curve" / f"day_{day}.parquet"
    out.parent.mkdir(parents=True, exist_ok=True)
    c.sql(f"""
CREATE OR REPLACE TEMP TABLE p AS
SELECT DISTINCT ON (signature, payload_hash) epoch(block_time) AS ts, slot, tx_index, mint, trade_user AS wallet,
       is_buy, sol_amount / 1e9 AS sol, token_amount / 1e6 AS tok,
       (virtual_sol_reserves / 1e9) / (virtual_token_reserves / 1e6) AS px, real_token_reserves = 0 AS done,
       (virtual_sol_reserves / 1e9) * (virtual_token_reserves / 1e6) / {PUMP_CURVE_K!r} AS k,
       creator_fee_basis_points AS cfee
FROM read_parquet([{urls}])
WHERE block_time >= to_timestamp({lo}) AND block_time < to_timestamp({hi}) AND virtual_token_reserves > 0
  AND sol_amount > 0 AND token_amount > 0;
CREATE OR REPLACE TEMP TABLE info AS
WITH coins AS (SELECT mint, min(ts) AS created, min(ts) FILTER (WHERE px >= {watch!r}) AS t60 FROM p GROUP BY mint)
SELECT c.mint, c.created, c.t60,
       arg_min(p.px, p.ts * 1e7 + coalesce(p.slot, 0) % 1000000 * 10 + coalesce(p.tx_index, 0) / 1e4)
           FILTER (WHERE p.px >= {watch!r}) AS px60,
       min(p.ts) FILTER (WHERE p.px >= {buy!r} AND p.ts >= c.t60 AND p.ts < c.t60 + {hb.WAIT_S}) AS t85,
       coalesce(sum(p.sol) FILTER (WHERE p.ts >= c.t60 - 300 AND p.ts < c.t60), 0) AS tape_vol,
       count(*) FILTER (WHERE p.ts >= c.t60 - 300 AND p.ts < c.t60) AS tape_n,
       min(p.ts) FILTER (WHERE p.done AND p.ts >= c.t60) AS g,
       -- Nov 15: the scanner's own checks at the trigger: the standard curve (its constant product within 2% of
       -- 30 SOL x 1.073B tokens; mayhem curves move the virtual SOL, other settings differ) and the creator's fee
       arg_min(p.k, p.ts) FILTER (WHERE p.px >= {watch!r}) AS k60,
       arg_min(p.cfee, p.ts) FILTER (WHERE p.px >= {watch!r}) AS cfee60
FROM coins c JOIN p USING (mint)
WHERE c.t60 >= {d0} AND c.t60 < {d1}
GROUP BY c.mint, c.created, c.t60;
COPY (SELECT 'c' AS kind, i.mint, i.t60 AS ts, i.px60 AS px, i.created, i.t85, i.tape_vol, i.tape_n, i.g,
             i.k60, i.cfee60::DOUBLE AS cfee60,
             NULL::BIGINT AS slot, NULL::INTEGER AS tx_index, NULL::DOUBLE AS sol, NULL::BOOLEAN AS is_buy
      FROM info i
      UNION ALL
      SELECT 't', p.mint, p.ts, p.px, NULL, NULL, NULL, NULL, NULL, NULL, NULL, p.slot, p.tx_index, p.sol, p.is_buy
      FROM p JOIN info i USING (mint)
      WHERE i.t85 IS NOT NULL AND p.ts >= i.t60 - 900 AND p.ts < i.t85 + 245 * 60)
TO '{out.as_posix()}' (FORMAT parquet);""")
    return c.sql(f"SELECT count(*) FROM '{out.as_posix()}' WHERE kind = 'c'").fetchall()[0][0]


def hb_cfg():
    from memebot.config import Config

    return Config().strategies.boost


def cmd_curve(days: list[str]) -> None:
    trade, swap = files("trade"), files("swap")
    c = con()
    plan = []
    for day in days:
        try:
            need, why = day_ready(day, trade, swap)
        except (hb.Blinded, ValueError) as exc:
            print(f"{day}: {exc}")
            continue
        if why:
            print(f"{day}: skipped: {why}")
        elif not (OUT / "curve" / f"day_{day}.parquet").exists():
            plan.append((day, need))
    have: dict[str, Path] = {}
    pool = ThreadPoolExecutor(2)
    for i, (day, need) in enumerate(plan):
        # fetch what this day and the next need (two streams), drop what no later day needs
        ahead = {f["path"]: f for d, n in plan[i:i + 2] for f in n}
        futs = {p: pool.submit(download, f) for p, f in ahead.items() if p not in have}
        for p, fut in futs.items():
            have[p] = fut.result()
        t0 = time.time()
        n = curve_day(c, day, [have[f["path"]] for f in need])
        print(f"{day}: {n} triggers from {len(need)} files ({time.time() - t0:.0f} s)", flush=True)
        later = {f["path"] for _, nn in plan[i + 1:] for f in nn}
        for p in [p for p in have if p not in later]:
            have.pop(p).unlink(missing_ok=True)


def cmd_build(days: list[str]) -> None:
    """history_backtest's day rows: 'c' a coin (its graduation from the migrations: the last curve trade before its
    pool), 'm' 1-minute and 's' 1-second bars of the curve and the pool, as its Dune query builds them."""
    c = con()
    hb.RAW.mkdir(parents=True, exist_ok=True)
    pools = OUT / "pools" / "*.parquet"
    for day in days:
        src, dst = OUT / "curve" / f"day_{day}.parquet", hb.raw_path(day)
        if not src.exists() or dst.exists():
            continue
        rows = c.sql(f"""
WITH coin AS (SELECT * FROM '{src.as_posix()}' WHERE kind = 'c'),
curve AS (SELECT mint, ts, slot, tx_index, px, sol, false AS pool FROM '{src.as_posix()}'
           WHERE kind = 't' AND px <= {CURVE_MAX_X * G!r}),
w AS (SELECT mint, ts AS t60, t85, g FROM coin),
pl AS (SELECT p.mint, p.ts, p.slot, p.tx_index, p.sol / p.tok AS px, p.sol, true AS pool
       FROM read_parquet('{pools.as_posix()}', union_by_name = true) p JOIN w ON p.mint = w.mint
       WHERE w.g IS NOT NULL AND w.t85 IS NOT NULL AND p.tok > 0 AND p.sol >= {MIN_POOL_SOL}
         AND p.sol / p.tok BETWEEN {POOL_PX[0] * G!r} AND {POOL_PX[1] * G!r}),
j AS (SELECT x.*, w.t85, w.g FROM (SELECT * FROM curve UNION ALL SELECT * FROM pl) x JOIN w USING (mint)
      WHERE w.t85 IS NOT NULL AND x.ts >= w.t60 - 900 AND x.ts < w.t85 + 245 * 60),
-- Nov 14: the dataset leaves tx_index empty on some rows (thousands a file); a null key made a bar's open or close
-- null. The slot orders them, and its own trades keep their order in it as best the data allows.
k AS (SELECT *, coalesce(slot, 0) * 1000000 + coalesce(tx_index, 0) AS ord FROM j),
mins AS (SELECT 'm' AS kind, mint, floor(ts / 60) * 60 AS ts, pool, arg_min(px, ord) AS o, max(px) AS h,
                min(px) AS l, arg_max(px, ord) AS c, sum(sol) AS vol, count(*) AS n FROM k GROUP BY ALL),
secs AS (SELECT 's' AS kind, mint, floor(ts) AS ts, pool, arg_min(px, ord) AS o, max(px) AS h, min(px) AS l,
                arg_max(px, ord) AS c, sum(sol) AS vol, count(*) AS n FROM k
         WHERE ts >= t85 - {hb.SEC_LEAD_S} AND ts < IF(g IS NOT NULL AND g < t85 + 3600, g + 420, t85 + 900)
         GROUP BY ALL)
SELECT 'c' AS kind, c.mint, c.ts, false AS pool, c.px AS o, NULL::DOUBLE AS h, NULL::DOUBLE AS l, NULL::DOUBLE AS c,
       c.tape_vol AS vol, c.tape_n AS n, c.created, c.t85, c.g, c.k60, c.cfee60
FROM coin c
UNION ALL SELECT kind, mint, ts, pool, o, h, l, c, vol, n, NULL, NULL, NULL, NULL, NULL FROM mins
UNION ALL SELECT kind, mint, ts, pool, o, h, l, c, vol, n, NULL, NULL, NULL, NULL, NULL FROM secs""").fetchall()
        cols = ("kind", "mint", "ts", "pool", "o", "h", "l", "c", "vol", "n", "created", "t85", "g", "k", "cfee")
        out = [dict(zip(cols, r)) for r in rows]
        dst.write_bytes(gzip.compress(json.dumps(out, separators=(",", ":")).encode()))
        print(f"{day}: {sum(r['kind'] == 'c' for r in out)} triggers, {len(out):,} rows", flush=True)


def main(argv: list[str] | None = None) -> int:
    global RATE_MB, WORKERS
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("cmd", choices=("files", "grads", "curve", "pools", "build", "all"))
    ap.add_argument("--from", dest="since", default="2026-08-10")
    ap.add_argument("--to", dest="until", default="2026-10-08")
    ap.add_argument("--rate", type=float, default=RATE_MB,
                    help=f"MB/s a download (default {RATE_MB}; {WORKERS} at once); 0 = no cap")
    ap.add_argument("--workers", type=int, default=WORKERS, help="downloads at once in the pools pass")
    a = ap.parse_args(argv)
    RATE_MB, WORKERS = a.rate, max(1, a.workers)
    days = hb.days_between(a.since, a.until)
    steps = ("files", "curve", "pools", "build") if a.cmd == "all" else (a.cmd,)
    for s in steps:
        print(f"== {s} ({hb.stamp(time.time())} UTC)", flush=True)
        {"files": lambda: cmd_files(), "grads": cmd_grads, "pools": cmd_pools,
         "curve": lambda: cmd_curve(days), "build": lambda: cmd_build(days)}[s]()
    if CACHE.exists() and not any(CACHE.iterdir()):
        shutil.rmtree(CACHE, ignore_errors=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
