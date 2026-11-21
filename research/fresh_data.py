"""Ten fresh days for a one-shot test (round 3, Nov 21): Oct 7 - 16 2026 in qlab's format, made on the laptop.

The source: streppy/solana-pump-open on Hugging Face (MIT licence, free, no account): pump.fun's and PumpSwap's own
on-chain events, one folder a UTC day, Oct 5 on. Checked against the old data's source (Slinky21) on Oct 6, Nov 21, in
a 90-minute slice: its curve trades are Slinky21's row for row (45,538 of 45,549; price, tokens, curve state, creator
fee, wallet and second all equal; the 11 left are rows Slinky21 had without a transaction index), and its PumpSwap
events hold Slinky21's pool swaps (all but 7 of 190,716), where Slinky21's SOL is the user's side of the event
(user_quote_amount_in for a buy, user_quote_amount_out for a sale). One difference: Slinky21's swap times are its own
clock, a median 1.1 s (0.6 - 2.0 s) after the block's; these are the block's time, in whole seconds.

How: each day's files are downloaded, checked against the dataset's own sha256, turned into files in Slinky21's layout
(the adapters, research/history_backtest/fresh/adapt/) and deleted. Then research/history_v2.py's own curve, pools and
build steps and research/quant_pack.py's pack and wallets steps make the days exactly as they made the old ones, into
research/history_backtest/fresh/test/v2/quant/ (days/, curve/, pools/, wallets/, meta/), with a MANIFEST of sha256s.

  python research\\fresh_data.py all --rate 0 --threads 6   # files, fetch, build, pack, check; resumable (~65 GB read)
  python research\\fresh_data.py check                      # Oct 6 rebuilt from this source against the old Oct 6
  python research\\fresh_data.py push                       # the pack to the data repo's branch fresh-oct07-16
  python research/fresh_data.py combine --old DIR --fresh DIR --out DIR   # (the lead) one folder for the scoring run

BLINDING (history_backtest.BLIND_FROM, 2026-10-17 00:00 UTC): no day folder on or after Oct 17 is listed, fetched or
opened (day_ok); every row kept is before the cut; a day's triggers stop 6.25 h before it (history_backtest.window).
A coin that graduates in the 15 minutes before the cut (its pool would run past it), or is still on its curve and
trading in the ALIVE_S before it (it could graduate after it), is left out of every file (exclusions()). A coin that
went quiet earlier and graduates after the cut can't be told without opening blinded data; its rule trade was over
before the cut, as in the old data.

These days are a one-shot test: qlab locks them (qlab.FRESH_FROM) like the old holdout. `check` reads Oct 5 - 7 for
the calibration day and prints agreement rates only (no trade result).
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
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "research"))

import history_backtest as hb  # noqa: E402
import history_v2 as hv2  # noqa: E402
import quant_pack as qp  # noqa: E402

REPO = "streppy/solana-pump-open"
HF = "https://huggingface.co"
CREDIT = ("Source: streppy/solana-pump-open on Hugging Face "
          "(https://huggingface.co/datasets/streppy/solana-pump-open), MIT licence; decoded pump.fun and PumpSwap "
          "events, re-laid out (and filtered) by research/fresh_data.py.")
MIT = """MIT License (the source dataset's licence)

Copyright (c) the author of streppy/solana-pump-open

Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated
documentation files (the "Software"), to deal in the Software without restriction, including without limitation the
rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, and to permit
persons to whom the Software is furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all copies or substantial portions of the
Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE
WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR
COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR
OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.
"""
CUT = hb.BLIND_FROM
BLIND_DAY = hb.day_of(CUT)                     # 2026-10-17: never listed, fetched or opened
TEST_DAYS = hb.days_between("2026-10-07", "2026-10-16")
LOOKBACK_DAY = "2026-10-06"                    # the first test day's 13 h look back for each coin's first trade
CHECK_DAY, CHECK_LOOKBACK = "2026-10-06", "2026-10-05"   # the calibration day (in the old data) and its look back
FIRST_SOURCE_DAY = CHECK_LOOKBACK
FRESH = hb.OUT / "fresh"                       # research/history_backtest/fresh (not committed: .gitignore)
BRANCH = "fresh-oct07-16"                      # the data repo's branch for this pack (never main)
ADAPT_V = 1                                    # bump when an adapter's content changes: they are made again
ALIVE_S = 2 * 3600.0                           # on its curve and trading this close to the cut: left out
EDGE_S = 60.0                                  # swaps kept from this long before a migration to this long past +15 min
WSOL = hb.SOL
NATIVE_SOL = "11111111111111111111111111111111"   # what pump.fun's events name as the quote of a SOL curve
# the source's files a day (paths under daily/dt=<day>/); `post` (pump.fun's overflow buy) exists from Oct 8 16:33
SRC = {"trade": "pumpfun/ev-trade_event.parquet", "migr": "pumpfun/ev-complete_pump_amm_migration_event.parquet",
       "post": "pumpfun/ev-post_complete_buy_event.parquet", "pools": "pumpswap/ev-create_pool_event.parquet",
       "buy": "pumpswap/ev-buy_event.parquet", "sell": "pumpswap/ev-sell_event.parquet"}
OPTIONAL = {"post"}
SMALL = ("migr", "post", "pools")
FULL = ("trade",) + SMALL + ("buy", "sell")
RATE_MB = hv2.RATE_MB
WORKERS = 2
REF_DEFAULT = (hb.OUT / "v2" / "quant", ROOT.parent / "ClaudeBot-data", Path("/home/user/ClaudeBot-data"))


# ---------------------------------------------------------------- the days this may touch


def day_ok(day: str) -> str:
    """A source day this may touch: Oct 5 - 16. The blind starts Oct 17: such a folder is never listed or opened."""
    hb.utc(day)
    if day >= BLIND_DAY:
        raise hb.Blinded(f"{day}: on or after the blind ({BLIND_DAY}): never listed, fetched or opened")
    if day < FIRST_SOURCE_DAY:
        raise ValueError(f"{day}: before the days this reads ({FIRST_SOURCE_DAY} on)")
    return day


def plan(check: bool) -> dict[str, tuple[str, ...]]:
    """day -> the source files it needs. The test: Oct 6's trades (the look back) and Oct 7 - 16 whole; the check:
    Oct 5's trades, Oct 6 whole and Oct 7 (its coins' last hours)."""
    if check:
        return {CHECK_LOOKBACK: ("trade",) + SMALL, CHECK_DAY: FULL, TEST_DAYS[0]: FULL}
    return {LOOKBACK_DAY: ("trade",) + SMALL, **{d: FULL for d in TEST_DAYS}}


# ---------------------------------------------------------------- the source's listing


def http_json(url: str):
    with urllib.request.urlopen(url, timeout=120) as r:
        return json.loads(r.read().decode()), r.headers


def source_path() -> Path:
    return FRESH / "source.json"


def read_source() -> dict:
    return hv2.read_json(source_path()) or {}


def revision(state: dict) -> str:
    """The dataset's commit, pinned at the first run (the dataset still grows: every later download is that version)."""
    if not state.get("revision"):
        info, _ = http_json(f"{HF}/api/datasets/{REPO}/revision/main")
        state.update(repo=REPO, revision=info["sha"], pinned=time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime()))
    return state["revision"]


def tree(rev: str, sub: str) -> list[dict]:
    url = f"{HF}/api/datasets/{REPO}/tree/{rev}/{urllib.parse.quote(sub, safe='/=')}"
    out = []
    while url:
        page, headers = http_json(url)
        out += page
        url = None
        for part in (headers.get("Link") or "").split(","):
            if 'rel="next"' in part:
                url = part.split(";")[0].strip().strip("<>")
    return out


def resolve(rev: str, path: str) -> str:
    return f"{HF}/datasets/{REPO}/resolve/{rev}/{urllib.parse.quote(path, safe='/=')}"


def remote_day(rev: str, day: str) -> dict:
    """A day's files (path, size, sha256 from the dataset's own LFS record) and its checklist (files.json)."""
    day_ok(day)
    base = f"daily/dt={day}"
    listed = {x["path"]: x for sub in ("pumpfun", "pumpswap") for x in tree(rev, f"{base}/{sub}")
              if x.get("type") == "file"}
    with urllib.request.urlopen(resolve(rev, f"{base}/files.json"), timeout=120) as r:
        checklist = json.loads(r.read().decode())
    files = {}
    for key, rel in SRC.items():
        x = listed.get(f"{base}/{rel}")
        if x is None:
            continue
        files[key] = {"path": f"{base}/{rel}", "size": int(x["size"]), "sha256": (x.get("lfs") or {}).get("oid")}
    return {"files": files, "checklist": {k: v for k, v in checklist.items() if k != "files"},
            "rows": {f["path"]: f.get("rows") for f in checklist.get("files", [])},
            "sizes": {f["path"]: f.get("size_bytes") for f in checklist.get("files", [])}}


def day_problems(day: str, info: dict, keys) -> list[str]:
    """Why a day can't be used: not the whole UTC day, a broken slot chain, a file missing or of another size."""
    d0 = hb.utc(day)
    cl, out = info["checklist"], []
    if not (cl.get("first_block_time", 1e18) <= d0 + 2 and cl.get("last_block_time", 0) >= d0 + hb.DAY - 3):
        out.append(f"its blocks run {cl.get('first_block_time')} - {cl.get('last_block_time')}, not the whole day")
    if cl.get("missing_parent_links") != 0:
        out.append(f"missing_parent_links = {cl.get('missing_parent_links')}")
    for key in keys:
        f = info["files"].get(key)
        if f is None:
            if key not in OPTIONAL:
                out.append(f"no {SRC[key]}")
            continue
        if not f["sha256"]:
            out.append(f"{SRC[key]}: no sha256 in the listing")
        rel = f["path"].split("/", 2)[2]
        if info["sizes"].get(rel) not in (None, f["size"]):
            out.append(f"{SRC[key]}: {f['size']:,} bytes listed, {info['sizes'][rel]:,} in files.json")
    return out


def cmd_files(check: bool) -> dict:
    FRESH.mkdir(parents=True, exist_ok=True)
    state = read_source()
    rev = revision(state)
    days = state.setdefault("days", {})
    bad = []
    for day, keys in plan(check).items():
        day_ok(day)
        if day not in days:
            days[day] = remote_day(rev, day)
            hv2.write_json(source_path(), state)
        info = days[day]
        why = day_problems(day, info, keys)
        size = sum(info["files"][k]["size"] for k in keys if k in info["files"])
        print(f"{day}: {len(keys)} files, {size / 1e9:.2f} GB" + (f"; CAN'T USE: {'; '.join(why)}" if why else ""),
              flush=True)
        bad += why
    hv2.write_json(source_path(), state)
    if bad:
        raise SystemExit("a day isn't whole in the source (above): tell Claude")
    print(f"source {REPO} at {rev[:12]} (pinned {state['pinned']})")
    return state


# ---------------------------------------------------------------- downloads


def sha256_of(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 22), b""):
            h.update(block)
    return h.hexdigest()


def fetch_file(url: str, size: int, sha: str, dst: Path) -> Path:
    """One file, whole and the dataset's own bytes (its sha256), or an error. A finished one is reused."""
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.exists() and dst.stat().st_size == size and sha256_of(dst) == sha:
        return dst
    tmp = dst.with_name(dst.name + ".part")
    err = ""
    for i in range(4):
        cap = ["--limit-rate", str(int(RATE_MB * 1e6))] if RATE_MB and RATE_MB > 0 else []
        try:
            r = subprocess.run(["curl", "-sSLf", "-m", "7200", "--retry", "3", *cap, "-o", str(tmp), url],
                               capture_output=True, text=True)
        except OSError as exc:
            raise RuntimeError(f"curl isn't on this PC's PATH ({exc}): Windows 10 and later ship it") from exc
        if r.returncode == 0 and tmp.exists() and tmp.stat().st_size == size:
            if sha256_of(tmp) == sha:
                os.replace(tmp, dst)
                return dst
            err = "its sha256 isn't the dataset's"
        else:
            err = r.stderr.strip()[:200] or f"{tmp.stat().st_size if tmp.exists() else 0:,} of {size:,} bytes"
        time.sleep(2 ** (i + 1))
    tmp.unlink(missing_ok=True)
    raise RuntimeError(f"download failed: {url}: {err}")


# ---------------------------------------------------------------- adapters (Slinky21's layout)


def adapt_dir() -> Path:
    return FRESH / "adapt"


def raw_dir(day: str) -> Path:
    return FRESH / "raw" / day


def q(p) -> str:
    return hv2.q(p)


def stamp_path(kind: str, day: str) -> Path:
    return adapt_dir() / f"{kind}_{day}.json"


def adapted(kind: str, day: str, src: dict) -> bool:
    st = hv2.read_json(stamp_path(kind, day))
    return (bool(st) and st.get("v") == ADAPT_V and st.get("src") == src
            and (adapt_dir() / f"{kind}_{day}.parquet").exists())


def day_bounds(day: str) -> tuple[float, float]:
    d0 = hb.utc(day)
    return d0, min(d0 + hb.DAY, CUT)


def span_of(c, srcs: list[Path], d0: float, d1: float) -> dict:
    """first/last block time and the longest stretch without a row (the day's edges included) of source files."""
    files = ", ".join(f"'{q(p)}'" for p in srcs)
    r = c.sql(f"""WITH s AS (SELECT DISTINCT block_time AS t FROM read_parquet([{files}], union_by_name = true)
                             WHERE block_time >= {d0} AND block_time < {d1}),
                  g AS (SELECT t, t - lag(t) OVER (ORDER BY t) AS gap FROM s)
                  SELECT min(t), max(t), coalesce(max(gap), 0) FROM g""").fetchall()[0]
    if r[0] is None:
        return {"first": None, "last": None, "max_gap": hb.DAY}
    return {"first": float(r[0]), "last": float(r[1]),
            "max_gap": float(max(r[2], r[0] - d0, d1 - 1 - r[1]))}


def adapt_trade(c, day: str, src: Path, dst: Path) -> dict:
    """pump.fun's trade events as Slinky21's `trade` rows (history_v2 and quant_pack read these columns), plus the
    curve's Mayhem flag and quote. Kept: landed rows of the day before the cut. An event's place in its transaction
    is (ix_index, inner_index): always filled and one a row (log_index is empty on every row, Nov 21), so the payload
    key keeps several trades of one transaction apart for history_v2's de-duplication."""
    d0, d1 = day_bounds(day)
    tmp = dst.with_name(dst.name + ".part")
    c.sql(f"""COPY (
        SELECT to_timestamp(block_time) AS block_time, slot::BIGINT AS slot, tx_index::INTEGER AS tx_index, signature,
               encode(printf('%d:%d:%d', coalesce(ix_index, -1), coalesce(inner_index, -1),
                             coalesce(log_index, -1))) AS payload_hash,
               mint, "user" AS trade_user, is_buy, sol_amount::BIGINT AS sol_amount,
               token_amount::BIGINT AS token_amount, virtual_sol_reserves::BIGINT AS virtual_sol_reserves,
               virtual_token_reserves::BIGINT AS virtual_token_reserves,
               real_token_reserves::BIGINT AS real_token_reserves,
               creator_fee_basis_points::INTEGER AS creator_fee_basis_points, mayhem_mode, quote_mint
        FROM read_parquet('{q(src)}')
        WHERE success AND block_time >= {d0} AND block_time < {d1} AND block_time < {CUT}
        ORDER BY block_time, slot, tx_index, ix_index, inner_index
    ) TO '{q(tmp)}' (FORMAT parquet, COMPRESSION zstd)""")
    os.replace(tmp, dst)
    span = span_of(c, [src], d0, d1)
    span["rows"] = c.sql(f"SELECT count(*) FROM '{q(dst)}'").fetchall()[0][0]
    return span


def adapt_small(c, day: str, key: str, src: Path, dst: Path) -> dict:
    """The day's migrations (mint, pool, time), SOL pools (which side is the coin) and pump.fun's overflow buys."""
    sel = {
        "migr": f"""SELECT DISTINCT mint, pool, block_time::DOUBLE AS ts, slot::BIGINT AS slot,
                           tx_index::INTEGER AS tx_index, quote_mint FROM read_parquet('{q(src)}')
                    WHERE success AND block_time < {CUT}""",
        "pools": f"""SELECT DISTINCT pool, IF(quote_mint = '{WSOL}', base_mint, quote_mint) AS coin,
                            quote_mint = '{WSOL}' AS coin_is_base,
                            IF(quote_mint = '{WSOL}', base_mint_decimals, quote_mint_decimals)::SMALLINT AS coin_dec,
                            block_time::DOUBLE AS ts
                     FROM read_parquet('{q(src)}')
                     WHERE success AND block_time < {CUT} AND base_mint <> quote_mint
                       AND (quote_mint = '{WSOL}' OR base_mint = '{WSOL}')""",
        "post": f"""SELECT block_time, slot::BIGINT AS slot, tx_index::INTEGER AS tx_index, ix_index, inner_index, mint,
                           "user", base_out::BIGINT AS base_out, quote_in::BIGINT AS quote_in, quote_mint
                    FROM read_parquet('{q(src)}') WHERE success AND block_time < {CUT}"""}[key]
    tmp = dst.with_name(dst.name + ".part")
    c.sql(f"COPY ({sel}) TO '{q(tmp)}' (FORMAT parquet)")
    os.replace(tmp, dst)
    return {"rows": c.sql(f"SELECT count(*) FROM '{q(dst)}'").fetchall()[0][0]}


def adapt_swaps(c, day: str, buy: Path, sell: Path, dst: Path) -> dict:
    """PumpSwap's buy and sell events of the SOL pools of every coin that migrated in or just before the day, from
    EDGE_S before its migration to 15 min + EDGE_S after it, as Slinky21's `swap` rows (history_v2's pools step keeps
    the graduated triggers' first 15 minutes of them). A buy event: the user takes the pool's base and pays its quote;
    a sale: the reverse. Slinky21's SOL is the user's side (user_quote_amount_in / user_quote_amount_out, Oct 6)."""
    d0, d1 = day_bounds(day)
    prev = hb.day_of(d0 - hb.DAY)
    migr = [adapt_dir() / f"migr_{d}.parquet" for d in (prev, day)]
    migr = [p for p in migr if p.exists()]
    pools = sorted(p for p in adapt_dir().glob("pools_*.parquet") if p.stem[6:] <= day)
    post = adapt_dir() / f"post_{day}.parquet"
    if not migr or not pools:
        raise RuntimeError(f"{day}: the migrations and pools of {prev} and {day} come first")
    msrc = ", ".join(f"'{q(p)}'" for p in migr)
    psrc = ", ".join(f"'{q(p)}'" for p in pools)
    after = hv2.POOL_AFTER_S + EDGE_S
    c.sql(f"""
CREATE OR REPLACE TEMP TABLE mig AS SELECT mint, min(ts) AS mts, arg_min(pool, ts) AS pool
FROM read_parquet([{msrc}]) GROUP BY mint HAVING min(ts) >= {d0 - after} AND min(ts) < {d1};
CREATE OR REPLACE TEMP TABLE pm AS SELECT DISTINCT p.pool, p.coin, p.coin_is_base, coalesce(p.coin_dec, 6) AS coin_dec,
       m.mts FROM read_parquet([{psrc}]) p JOIN mig m ON m.mint = p.coin;""")
    win = (f"e.success AND e.block_time >= pm.mts - {EDGE_S} AND e.block_time < pm.mts + {after} "
           f"AND e.block_time >= {d0} AND e.block_time < {d1} AND e.block_time < {CUT}")
    head = ("to_timestamp(e.block_time) AS block_time, e.slot::BIGINT AS slot, e.tx_index::INTEGER AS tx_index, "
            "'pumpswap' AS dex, e.\"user\" AS trader, e.pool")
    legs = [f"""SELECT {head}, IF(pm.coin_is_base, '{WSOL}', pm.coin) AS input_mint,
                       IF(pm.coin_is_base, pm.coin, '{WSOL}') AS output_mint,
                       e.user_quote_amount_in::BIGINT AS input_amount, e.base_amount_out::BIGINT AS output_amount,
                       IF(pm.coin_is_base, 9, pm.coin_dec)::SMALLINT AS input_decimals,
                       IF(pm.coin_is_base, pm.coin_dec, 9)::SMALLINT AS output_decimals, e.ix_index, e.inner_index
                FROM read_parquet('{q(buy)}') e JOIN pm USING (pool) WHERE {win}""",
            f"""SELECT {head}, IF(pm.coin_is_base, pm.coin, '{WSOL}') AS input_mint,
                       IF(pm.coin_is_base, '{WSOL}', pm.coin) AS output_mint,
                       e.base_amount_in::BIGINT AS input_amount, e.user_quote_amount_out::BIGINT AS output_amount,
                       IF(pm.coin_is_base, pm.coin_dec, 9)::SMALLINT AS input_decimals,
                       IF(pm.coin_is_base, 9, pm.coin_dec)::SMALLINT AS output_decimals, e.ix_index, e.inner_index
                FROM read_parquet('{q(sell)}') e JOIN pm USING (pool) WHERE {win}"""]
    if post.exists():
        # pump.fun's overflow buy (from Oct 8 16:33): the completing buy goes on into the new pool in the same
        # transaction; it is that pool's first trade and has no buy event of its own
        legs.append(f"""SELECT to_timestamp(e.block_time), e.slot, e.tx_index, 'pumpswap', e."user", m.pool,
                               '{WSOL}', e.mint, e.quote_in, e.base_out, 9::SMALLINT, 6::SMALLINT, e.ix_index,
                               e.inner_index
                        FROM '{q(post)}' e JOIN mig m USING (mint)
                        WHERE (e.quote_mint IN ('{NATIVE_SOL}', '{WSOL}') OR e.quote_mint IS NULL)
                          AND e.block_time >= {d0} AND e.block_time < {d1} AND e.block_time < {CUT}""")
    tmp = dst.with_name(dst.name + ".part")
    c.sql(f"""COPY (SELECT block_time, slot, tx_index, dex, trader, pool, input_mint, output_mint, input_amount,
                           output_amount, input_decimals, output_decimals
                    FROM ({' UNION ALL '.join(legs)}) ORDER BY block_time, slot, tx_index, ix_index, inner_index)
              TO '{q(tmp)}' (FORMAT parquet, COMPRESSION zstd)""")
    os.replace(tmp, dst)
    span = span_of(c, [buy, sell], d0, d1)
    span["rows"] = c.sql(f"SELECT count(*) FROM '{q(dst)}'").fetchall()[0][0]
    span["coins"] = c.sql("SELECT count(DISTINCT coin) FROM pm").fetchall()[0][0]
    return span


def cmd_fetch(check: bool, keep_raw: bool = False) -> None:
    """Each day of the plan: its files downloaded (the next day's while this one is turned), checked, adapted and
    deleted. A day already adapted from the same source files is skipped."""
    state = read_source()
    if not state.get("days"):
        raise SystemExit("run `files` first")
    rev = state["revision"]
    adapt_dir().mkdir(parents=True, exist_ok=True)
    days = list(plan(check).items())

    def todo(day, keys):
        info = state["days"][day]["files"]
        out = []
        kinds = {"trade": ("trade",), "small": SMALL, "swap": ("buy", "sell")}
        for kind, ks in kinds.items():
            ks = [k for k in ks if k in keys and k in info]
            if not ks:
                continue
            src = {k: info[k]["sha256"] for k in ks}
            if kind == "small":
                if all(adapted(k, day, {k: src[k]}) for k in ks):
                    continue
            elif adapted(kind, day, src):
                continue
            out += ks
        return out

    def get(day, keys):
        info = state["days"][day]["files"]
        with ThreadPoolExecutor(WORKERS) as ex:
            futs = {k: ex.submit(fetch_file, resolve(rev, info[k]["path"]), info[k]["size"], info[k]["sha256"],
                                 raw_dir(day) / Path(info[k]["path"]).name) for k in keys}
            return {k: f.result() for k, f in futs.items()}

    pool = ThreadPoolExecutor(1)        # the next day's downloads while this day is turned
    try:
        nxt = None
        for i, (day, keys) in enumerate(days):
            need = todo(day, keys)
            if not need:
                print(f"{day}: already adapted", flush=True)
                continue
            fut = nxt if nxt is not None and nxt[0] == day else (day, pool.submit(get, day, need))
            local = fut[1].result()
            later = next(((d, k) for d, k in days[i + 1:] if todo(d, k)), None)
            nxt = (later[0], pool.submit(get, later[0], todo(*later))) if later else None
            t0 = time.time()
            adapt_day(day, local, state)
            if not keep_raw:
                shutil.rmtree(raw_dir(day), ignore_errors=True)
            print(f"{day}: adapted ({time.time() - t0:.0f} s)", flush=True)
    finally:
        pool.shutdown(wait=True, cancel_futures=True)


def adapt_day(day: str, local: dict[str, Path], state: dict) -> None:
    info = state["days"][day]["files"]
    c = hv2.con()
    try:
        for key in SMALL:
            if key in local:
                dst = adapt_dir() / f"{key}_{day}.parquet"
                st = adapt_small(c, day, key, local[key], dst)
                hv2.write_json(stamp_path(key, day), {"v": ADAPT_V, "src": {key: info[key]["sha256"]}, **st})
        if "trade" in local:
            st = adapt_trade(c, day, local["trade"], adapt_dir() / f"trade_{day}.parquet")
            hv2.write_json(stamp_path("trade", day), {"v": ADAPT_V, "src": {"trade": info["trade"]["sha256"]}, **st})
            print(f"{day}: {st['rows']:,} curve trades, longest stretch without one {st['max_gap']:.0f} s", flush=True)
        if "buy" in local and "sell" in local:
            st = adapt_swaps(c, day, local["buy"], local["sell"], adapt_dir() / f"swap_{day}.parquet")
            src = {k: info[k]["sha256"] for k in ("buy", "sell")}
            hv2.write_json(stamp_path("swap", day), {"v": ADAPT_V, "src": src, **st})
            print(f"{day}: {st['rows']:,} PumpSwap swaps near {st['coins']:,} migrations", flush=True)
    finally:
        c.close()


# ---------------------------------------------------------------- the build (history_v2's own steps)


def configure(root: Path) -> None:
    """history_v2 and quant_pack write under `root` (their own folders stay as they are)."""
    hv2.OUT = root / "v2"
    hv2.CACHE = hv2.OUT / "cache"
    hb.RAW = root / "raw"
    hv2.OUT.mkdir(parents=True, exist_ok=True)


def coverage(days: list[str]) -> list[dict]:
    """The adapters as history_v2's coverage.json entries; the span is the source file's (a swap adapter is
    filtered, its source covers the day). A day with a stretch over MAX_GAP_S without a row is refused."""
    out = []
    for day in days:
        for kind, topic in (("trade", "trade"), ("swap", "swap")):
            st = hv2.read_json(stamp_path(kind, day))
            p = adapt_dir() / f"{kind}_{day}.parquet"
            if not st or not p.exists() or st.get("first") is None:
                continue
            f = {"path": f"adapt/{p.name}", "size": p.stat().st_size, "topic": topic, "first": st["first"],
                 "last": st["last"], "end": st["last"], "rows": st["rows"], "max_gap": st["max_gap"]}
            if st["max_gap"] > hv2.MAX_GAP_S:
                f["refused"] = f"a {st['max_gap']:.0f} s stretch without a row"
                f["last"] = None               # history_v2.usable() then leaves it out
                print(f"{day}: {kind} refused: {f['refused']}", flush=True)
            out.append(f)
    return out


def exclusions(days: list[str]) -> Path:
    """The coins left out of every file (see the docstring): of the coins that reach the watch level anywhere in the
    data, those that graduate in the POOL_AFTER_S before the cut, or are still on the curve and trading in the ALIVE_S
    before it. From the last test day's trades only (all before the cut)."""
    out = FRESH / "test" / "excluded.parquet"
    out.parent.mkdir(parents=True, exist_ok=True)
    last = adapt_dir() / f"trade_{TEST_DAYS[-1]}.parquet"
    srcs = [adapt_dir() / f"trade_{d}.parquet" for d in days if (adapt_dir() / f"trade_{d}.parquet").exists()]
    if not last.exists():
        raise SystemExit(f"no trades of {TEST_DAYS[-1]} adapted yet: run `fetch` first")
    watch = hv2.hb_cfg().entry_frac * hb.GRAD_PRICE_SOL
    c = hv2.con()
    px = "(virtual_sol_reserves / 1e9) / (virtual_token_reserves / 1e6)"
    c.sql(f"""
CREATE TEMP TABLE hi AS SELECT DISTINCT mint FROM read_parquet([{", ".join(f"'{q(p)}'" for p in srcs)}])
WHERE virtual_token_reserves > 0 AND {px} >= {watch!r};
CREATE TEMP TABLE t AS SELECT mint, epoch(block_time) AS ts, coalesce(real_token_reserves = 0, false) AS done
FROM '{q(last)}' WHERE block_time < to_timestamp({CUT}) AND mint IN (SELECT mint FROM hi);
COPY (SELECT DISTINCT mint, 'graduated in the 15 min before the cut' AS why FROM t
      WHERE done AND ts >= {CUT - hv2.POOL_AFTER_S}
      UNION ALL
      SELECT mint, 'on its curve and trading in the {ALIVE_S / 3600:g} h before the cut' FROM t GROUP BY mint
      HAVING max(ts) >= {CUT - ALIVE_S} AND NOT bool_or(done)
      ORDER BY 1) TO '{q(out)}' (FORMAT parquet)""")
    c.close()
    return out


def serve(f: dict, excluded: Path | None) -> Path:
    """history_v2's download() for an adapter: a copy in its cache (its steps delete what they were given), without
    the excluded coins."""
    src = FRESH / f["path"]
    hv2.CACHE.mkdir(parents=True, exist_ok=True)
    dst = hv2.CACHE / src.name
    dst.unlink(missing_ok=True)
    if excluded is None:
        try:
            os.link(src, dst)
        except OSError:
            shutil.copyfile(src, dst)
        return dst
    coin = "mint" if f["topic"] == "trade" else f"IF(input_mint = '{WSOL}', output_mint, input_mint)"
    c = hv2.con()
    tmp = dst.with_name(dst.name + ".part")
    c.sql(f"""COPY (SELECT * FROM '{q(src)}' WHERE {coin} NOT IN (SELECT mint FROM '{q(excluded)}'))
              TO '{q(tmp)}' (FORMAT parquet, COMPRESSION zstd)""")
    c.close()
    os.replace(tmp, dst)
    return dst


def build(root: Path, days: list[str], cover_days: list[str], excluded: Path | None) -> None:
    configure(root)
    hv2.write_json(hv2.OUT / "coverage.json", coverage(cover_days))
    hv2.download = lambda f: serve(f, excluded)
    print(f"== curve ({hb.stamp(time.time())} UTC)", flush=True)
    hv2.cmd_curve(days)
    print(f"== pools ({hb.stamp(time.time())} UTC)", flush=True)
    hv2.cmd_pools()
    print(f"== build ({hb.stamp(time.time())} UTC)", flush=True)
    hv2.cmd_build(days)


def cmd_build() -> None:
    days = list(plan(False))
    excluded = exclusions(days)
    n = duckdb_rows(f"SELECT why, count(*) FROM '{q(excluded)}' GROUP BY 1 ORDER BY 1")
    print("left out (blinding edge): " + ("; ".join(f"{k} {v}" for k, v in n) or "none"), flush=True)
    build(FRESH / "test", TEST_DAYS, days, excluded)


def duckdb_rows(sql: str) -> list[tuple]:
    c = hv2.con()
    try:
        return c.sql(sql).fetchall()
    finally:
        c.close()


# ---------------------------------------------------------------- the pack


README = f"""# memebot fresh test data (Oct 7 - 16 2026): a one-shot test, locked

{CREDIT}

Made by research/fresh_data.py in the memebot repo, in the layout of the old data (research/quant_pack.py):
days/, curve/, pools/, wallets/, meta/ (see that repo's README). qlab locks these days (qlab.FRESH_FROM): they are read
once, by the lead session, for the pre-registered test in research/quant/round3/fresh-data/PLAN.md.

- Pool swap times are the block's (whole seconds); the old data's were its source's clock (a median 1.1 s later).
- From Oct 8 16:33 pump.fun's overflow buy (the completing buy's pool leg) is each new pool's first swap.
- Left out (blinding edge, meta/excluded.parquet): coins that graduate in the 15 min before 2026-10-17 00:00 UTC, or
  are still on their curve and trading in the 2 h before it. No row is at or after the cut.
- MANIFEST.json: every file's size and sha256, the source's revision and each source file's sha256.

{MIT}"""


def write_manifest(quant: Path) -> dict:
    state = read_source()
    excl = FRESH / "test" / "excluded.parquet"
    meta = quant / "meta"
    meta.mkdir(parents=True, exist_ok=True)
    if excl.exists():
        shutil.copyfile(excl, meta / "excluded.parquet")
    hv2.write_json(meta / "source.json", {k: v for k, v in state.items() if k != "days"}
                   | {"days": {d: v["files"] for d, v in state.get("days", {}).items() if d in plan(False)}})
    (quant / "README.md").write_text(README, encoding="utf-8")
    files = sorted(p for p in quant.rglob("*") if p.is_file() and ".git" not in p.relative_to(quant).parts
                   and p.name != "MANIFEST.json" and not p.name.endswith(".part"))
    why = duckdb_rows(f"SELECT why, count(*) FROM '{q(excl)}' GROUP BY 1 ORDER BY 1") if excl.exists() else []
    man = {"what": "fresh one-shot test data, Oct 7 - 16 2026 (locked in qlab: FRESH_FROM)",
           "source": {"repo": state.get("repo"), "revision": state.get("revision"), "licence": "MIT"},
           "days": TEST_DAYS, "cut": hb.stamp(CUT) + " UTC", "last_trigger": hb.stamp(hb.LAST_TRIGGER) + " UTC",
           "excluded": dict(why), "pack_v": qp.PACK_V, "wallets_v": qp.WALLETS_V, "curve_v": hv2.CURVE_V,
           "build_v": hv2.BUILD_V, "adapt_v": ADAPT_V, "code": qp.code_commit(),
           "made": time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime()),
           "files": {p.relative_to(quant).as_posix(): {"size": p.stat().st_size, "sha256": sha256_of(p)}
                     for p in files}}
    hv2.write_json(quant / "MANIFEST.json", man)
    return man


def cmd_pack() -> dict:
    configure(FRESH / "test")
    excluded = FRESH / "test" / "excluded.parquet"
    hv2.download = lambda f: serve(f, excluded if excluded.exists() else None)
    qp.cmd_pack()
    n = qp.cmd_wallets()
    print(f"wallets: {n} day(s) made now", flush=True)
    man = write_manifest(qp.quant_dir())
    if last_ts(qp.quant_dir()) >= CUT:
        raise SystemExit("a row at or after the cut is in the pack: don't push it; tell Claude")
    print(f"pack: {len(man['files'])} files, {sum(f['size'] for f in man['files'].values()) / 1e6:,.0f} MB "
          f"({qp.quant_dir()})", flush=True)
    return man


def last_ts(quant: Path) -> float:
    """The latest row time in the pack's curve, pools and wallets files (all before the cut, or the pack is refused)."""
    fs = [p for sub in ("curve", "pools", "wallets") for p in sorted((quant / sub).glob("*.parquet"))]
    if not fs:
        return 0.0
    src = ", ".join(f"'{q(p)}'" for p in fs)
    return duckdb_rows(f"SELECT max(ts) FROM read_parquet([{src}], union_by_name = true)")[0][0] or 0.0


def cmd_push(to: str | None) -> int:
    configure(FRESH / "test")
    if not (qp.quant_dir() / "MANIFEST.json").exists():
        raise SystemExit("nothing packed yet: run `all` first")
    return qp.cmd_push(to, branch=BRANCH)


# ---------------------------------------------------------------- the calibration day


def find_ref(given: str | None) -> Path:
    for p in ([Path(given)] if given else list(REF_DEFAULT)):
        if (p / "curve").exists() and list((p / "curve").glob(f"day_{CHECK_DAY}*.parquet")):
            return p
    raise SystemExit(f"no old {CHECK_DAY} to check against: give the old pack's folder with --ref")


def cmd_check(ref_given: str | None) -> dict:
    """Oct 6 rebuilt from this source, compared with the old data's Oct 6 (Slinky21): the triggers, their fields, the
    curve trades, the wallets, the pool swaps and the bot's looks. Agreement rates only."""
    ref = find_ref(ref_given)
    days = list(plan(True))
    build(FRESH / "check", [CHECK_DAY], days, None)
    hv2.download = lambda f: serve(f, None)
    qp.cmd_wallets()
    new = FRESH / "check" / "v2"
    out = compare(ref, new / "curve", new / "pools", qp.quant_dir() / "wallets", hb.raw_path(CHECK_DAY))
    hv2.write_json(FRESH / "check" / "check.json", out)
    return out


def compare(ref: Path, curve: Path, pools: Path, wallets: Path, dayfile: Path) -> dict:
    def files(folder: Path, pattern: str) -> str:
        fs = sorted(folder.glob(pattern))
        if not fs:
            raise SystemExit(f"nothing at {folder / pattern}")
        return "[" + ", ".join(f"'{q(p)}'" for p in fs) + "]"

    d = CHECK_DAY
    c = hv2.con()
    c.sql(f"""
CREATE TABLE rc AS SELECT * FROM read_parquet({files(ref / 'curve', f'day_{d}*.parquet')}) WHERE kind = 'c';
CREATE TABLE nc AS SELECT * FROM read_parquet({files(curve, f'day_{d}*.parquet')}) WHERE kind = 'c';
CREATE TABLE rt AS SELECT mint, count(*) AS n FROM read_parquet({files(ref / 'curve', f'day_{d}*.parquet')})
                   WHERE kind = 't' GROUP BY 1;
CREATE TABLE nt AS SELECT mint, count(*) AS n FROM read_parquet({files(curve, f'day_{d}*.parquet')})
                   WHERE kind = 't' GROUP BY 1;
CREATE TABLE rw AS SELECT * FROM read_parquet({files(ref / 'wallets', f'day_{d}*.parquet')});
CREATE TABLE nw AS SELECT * FROM read_parquet({files(wallets, f'day_{d}*.parquet')});""")
    fields = {"t60": ("ts", 0.5), "px60": ("px", 1e-12), "created": ("created", 0.5), "t85": ("t85", 0.5),
              "g": ("g", 0.5), "k60": ("k60", 1e-6), "cfee60": ("cfee60", 0.0), "seen_ts": ("seen_ts", 0.5)}
    both = c.sql("SELECT count(*) FROM rc JOIN nc USING (mint)").fetchall()[0][0]
    out = {"ref": str(ref), "coins": {"old": c.sql("SELECT count(*) FROM rc").fetchall()[0][0],
                                      "new": c.sql("SELECT count(*) FROM nc").fetchall()[0][0], "both": both}}
    eq = {}
    for name, (col, tol) in fields.items():
        expr = f"(r.{col} IS NULL AND n.{col} IS NULL) OR abs(r.{col} - n.{col}) <= {tol!r}"
        eq[name] = c.sql(f"SELECT count(*) FILTER (WHERE {expr}) FROM rc r JOIN nc n USING (mint)").fetchall()[0][0]
    out["fields_equal"] = eq
    out["curve_trades"] = dict(zip(("coins_same_count", "old_rows", "new_rows"), c.sql(
        "SELECT count(*) FILTER (WHERE r.n = n.n), sum(r.n), sum(n.n) FROM rt r JOIN nt n USING (mint)").fetchall()[0]))
    out["wallet_rows"] = dict(zip(("old", "new", "matched"), c.sql("""
        SELECT (SELECT count(*) FROM rw WHERE mint IN (SELECT mint FROM nc)),
               (SELECT count(*) FROM nw WHERE mint IN (SELECT mint FROM rc)),
               (SELECT count(*) FROM rw r JOIN nw n ON r.mint = n.mint AND r.slot = n.slot AND r.wallet = n.wallet
                AND round(r.sol * 1e9) = round(n.sol * 1e9) AND abs(r.px - n.px) <= 1e-12)""").fetchall()[0]))
    # the old pool files are named by their source file's end (swap_<yyyymmddThhmmss>): those near the day
    lo, hi = hb.utc(d) - hb.DAY, hb.utc(d) + 3 * hb.DAY
    rp = [p for p in sorted((ref / "pools").glob("*.parquet"))
          if not re.search(r"_\d{8}T\d{6}(_p\d+)?\.parquet$", p.name)
          or lo <= hv2.stamp_of(re.sub(r"_p\d+\.parquet$", ".parquet", p.name)) < hi]
    if rp and list(pools.glob("*.parquet")):
        c.sql(f"""
CREATE TABLE g AS SELECT mint, r.g FROM rc r JOIN nc n USING (mint) WHERE r.g IS NOT NULL AND r.t85 IS NOT NULL;
CREATE TABLE rp AS SELECT DISTINCT p.* FROM read_parquet([{", ".join(f"'{q(p)}'" for p in rp)}], union_by_name = true) p
    JOIN g USING (mint) WHERE p.ts >= g.g - 5 AND p.ts < g.g + 900;
CREATE TABLE np AS SELECT DISTINCT p.* FROM read_parquet({files(pools, '*.parquet')}, union_by_name = true) p
    JOIN g USING (mint) WHERE p.ts >= g.g - 5 AND p.ts < g.g + 900;""")
        out["pool_swaps"] = dict(zip(("old", "new", "matched", "price_equal", "old_minus_new_s_median"), c.sql("""
            WITH m AS (SELECT r.sol / r.tok AS a, n.sol / n.tok AS b, r.ts - n.ts AS dt FROM rp r JOIN np n
                       ON r.mint = n.mint AND r.slot = n.slot AND r.wallet = n.wallet
                       AND round(r.tok * 1e6) = round(n.tok * 1e6) AND r.is_buy = n.is_buy)
            SELECT (SELECT count(*) FROM rp), (SELECT count(*) FROM np), count(*),
                   count(*) FILTER (WHERE abs(a / b - 1) <= 1e-9), median(dt) FROM m""").fetchall()[0]))
    rlook = looks_of(ref / "days" / f"day_{d}.json.gz")
    nlook = looks_of(dayfile)
    common = set(rlook) & set(nlook)
    out["looks"] = {"both": len(common), "same_decision": sum(rlook[m] == nlook[m] for m in common)}
    c.close()
    print_check(out)
    return out


def looks_of(path: Path) -> dict:
    if not path.exists():
        return {}
    rows = json.loads(gzip.decompress(path.read_bytes()))
    return {r["mint"]: (r.get("look") or [None])[0] for r in rows if r["kind"] == "c"}


def print_check(out: dict) -> None:
    def pct(a, b):
        return f"{100.0 * a / b:.2f}%" if b else "-"

    co = out["coins"]
    print(f"CHECK {CHECK_DAY} (this source vs the old data; agreement only, no results)")
    print(f"  trigger coins: old {co['old']:,}, new {co['new']:,}, both {co['both']:,} "
          f"({pct(co['both'], max(co['old'], co['new']))})")
    print("  fields equal on both: " + ", ".join(f"{k} {pct(v, co['both'])}" for k, v in out["fields_equal"].items()))
    ct = out["curve_trades"]
    print(f"  curve trades: same count on {pct(ct['coins_same_count'] or 0, co['both'])} of coins; rows old "
          f"{ct['old_rows'] or 0:,} new {ct['new_rows'] or 0:,}")
    w = out["wallet_rows"]
    print(f"  wallet rows: old {w['old']:,}, new {w['new']:,}, matched {pct(w['matched'], w['old'])} of old")
    if "pool_swaps" in out:
        p = out["pool_swaps"]
        lag = p["old_minus_new_s_median"] or 0
        print(f"  pool swaps: old {p['old']:,}, new {p['new']:,}, matched {pct(p['matched'], p['old'])} of old, "
              f"same price {pct(p['price_equal'], p['matched'])}, the old clock {lag:+.2f} s")
    lk = out["looks"]
    print(f"  the bot's look: same decision on {pct(lk['same_decision'], lk['both'])} of {lk['both']:,} coins")
    ok = co["both"] >= 0.99 * max(co["old"], co["new"], 1) and all(
        v >= 0.99 * co["both"] for v in out["fields_equal"].values()) and w["matched"] >= 0.99 * max(w["old"], 1)
    print("  VERDICT: " + ("the same data" if ok else "NOT the same: tell Claude before using the fresh days"))
    out["same"] = ok


# ---------------------------------------------------------------- the scoring folder (the lead)


def cmd_combine(old: Path, fresh: Path, out: Path) -> int:
    """One folder qlab can read for the scoring run: the old pack and the fresh pack side by side. Data files are
    linked (nothing of either is changed); the old root's small files are copied (qlab rewrites some); the fresh
    pack's meta, MANIFEST and README go under meta/fresh/."""
    if out.exists() and any(out.iterdir()):
        raise SystemExit(f"{out} isn't empty")
    n = 0

    def put(src: Path, rel: str, copy: bool = False) -> None:
        nonlocal n
        dst = out / rel
        if dst.exists():
            raise SystemExit(f"{rel} is in both packs")
        dst.parent.mkdir(parents=True, exist_ok=True)
        if copy:
            shutil.copyfile(src, dst)
        else:
            try:
                os.symlink(src.resolve(), dst)
            except OSError:
                shutil.copyfile(src, dst)
        n += 1

    for p in sorted(old.rglob("*")):
        rel = p.relative_to(old)
        if p.is_file() and ".git" not in rel.parts:
            put(p, rel.as_posix(), copy=len(rel.parts) == 1)
    for p in sorted(fresh.rglob("*")):
        rel = p.relative_to(fresh)
        if not p.is_file() or ".git" in rel.parts:
            continue
        top = rel.parts[0]
        if top in ("days", "curve", "pools", "wallets"):
            day = next((x for x in TEST_DAYS if x in p.name), None)
            if top != "pools" and day is None:
                raise SystemExit(f"{rel}: not a fresh test day")
            put(p, rel.as_posix())
        elif top == "meta":
            put(p, "meta/fresh/" + "/".join(rel.parts[1:]))
        elif len(rel.parts) == 1 and p.suffix in (".json", ".md"):
            put(p, f"meta/fresh/{p.name}", copy=True)
    print(f"combine: {n} files in {out}")
    return n


# ---------------------------------------------------------------- main


def main(argv: list[str] | None = None) -> int:
    global RATE_MB
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("cmd", choices=("files", "fetch", "build", "pack", "check", "all", "push", "combine"))
    ap.add_argument("--rate", type=float, default=RATE_MB, help=f"MB/s a download (default {RATE_MB}; 0 = no cap)")
    ap.add_argument("--threads", type=int, default=hv2.THREADS, help="DuckDB's cores (default 2; 6 on a spare laptop)")
    ap.add_argument("--memory", type=float, default=hv2.MEMORY_GB, help="DuckDB's GB (default 4)")
    ap.add_argument("--keep-raw", action="store_true", help="keep the downloaded source files")
    ap.add_argument("--ref", help="check: the old pack's folder (default: history_backtest/v2/quant or ClaudeBot-data)")
    ap.add_argument("--to", help="push: the data repo's git URL (default: this checkout's origin with -data)")
    ap.add_argument("--old", help="combine: the old pack")
    ap.add_argument("--fresh", help="combine: the fresh pack")
    ap.add_argument("--out", help="combine: the folder to make")
    a = ap.parse_args(argv)
    RATE_MB = a.rate
    hv2.THREADS, hv2.MEMORY_GB = max(1, a.threads), max(1, int(a.memory))
    if a.cmd == "combine":
        if not (a.old and a.fresh and a.out):
            raise SystemExit("combine needs --old, --fresh and --out")
        cmd_combine(Path(a.old), Path(a.fresh), Path(a.out))
        return 0
    if a.cmd == "push":
        cmd_push(a.to)
        return 0
    steps = {"all": ("files", "fetch", "build", "pack", "check")}.get(a.cmd, (a.cmd,))
    for s in steps:
        print(f"== {s} ({hb.stamp(time.time())} UTC)", flush=True)
        if s == "files":
            cmd_files(False)
        elif s == "fetch":
            cmd_fetch(False, a.keep_raw)
        elif s == "build":
            cmd_build()
        elif s == "pack":
            cmd_pack()
        elif s == "check":
            cmd_files(True)
            cmd_fetch(True, a.keep_raw)
            cmd_check(a.ref)
    if a.cmd == "all":
        print("Done. Send Claude the CHECK lines above (agreement rates only), then run: "
              "python research\\fresh_data.py push", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
