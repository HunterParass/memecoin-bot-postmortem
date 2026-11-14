"""The free-data path of the old-history backtest (research/history_v2.py, Ideas #400): synthetic files in the
Slinky21 v2 layout go through the curve pass, the pools pass and the build, then the paper system's own ShadowBook
scores them (research/history_backtest.py). No network: the download is replaced by the local file."""

import asyncio
import importlib.util
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

duckdb = pytest.importorskip("duckdb")

RESEARCH = Path(__file__).resolve().parent.parent / "research"
sys.path.insert(0, str(RESEARCH))


def load(name):
    spec = importlib.util.spec_from_file_location(name, RESEARCH / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    sys.modules[name] = mod
    return mod


hb = load("history_backtest")
v2 = load("history_v2")
PUMP_CURVE_K = v2.PUMP_CURVE_K
G = hb.GRAD_PRICE_SOL
DAY = "2026-09-15"


def iso(ts):
    return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%d %H:%M:%S+00")


def write_trades(path, rows):
    c = duckdb.connect()
    c.sql("""CREATE TABLE t (block_time TIMESTAMPTZ, slot BIGINT, tx_index INTEGER, signature VARCHAR,
             payload_hash BLOB, mint VARCHAR, trade_user VARCHAR, is_buy BOOLEAN, sol_amount BIGINT,
             token_amount BIGINT,
             virtual_sol_reserves BIGINT, virtual_token_reserves BIGINT, real_token_reserves BIGINT,
             creator_fee_basis_points INTEGER)""")
    c.executemany("INSERT INTO t VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", rows)
    c.sql(f"COPY t TO '{path.as_posix()}' (FORMAT parquet)")


def write_swaps(path, rows):
    c = duckdb.connect()
    c.sql("""CREATE TABLE s (block_time TIMESTAMPTZ, slot BIGINT, tx_index INTEGER, dex VARCHAR, trader VARCHAR,
             pool VARCHAR, input_mint VARCHAR, output_mint VARCHAR, input_amount BIGINT, output_amount BIGINT,
             input_decimals SMALLINT, output_decimals SMALLINT)""")
    c.executemany("INSERT INTO s VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", rows)
    c.sql(f"COPY s TO '{path.as_posix()}' (FORMAT parquet)")


def world(tmp):
    """Two coins first at 62% at 14:00 and 14:10 UTC, at 86% a minute later and held; GRAD completes 6 minutes after
    its trigger and its pool runs 1.3x to 2x over the next 5 minutes; DEAD sinks to 40% from 3 minutes after its 86%."""
    t0 = hb.utc(DAY) + 14 * 3600
    trades, swaps, n = [], [], 0
    # MAYHpump: a mayhem curve (its constant product 10% off the standard one): the scanner never triggers on it
    for mint, start, grads in (("GRADpump", t0, True), ("DEADpump", t0 + 600, False), ("MAYHpump", t0 + 1200, True)):
        t85, g = start + 60, start + 360
        for s in range(-1200, int(4.5 * 3600), 5):
            ts = start + s
            if grads and ts > g:
                break
            if s < 0:
                px = 0.55 * G
            elif ts < t85:
                px = 0.62 * G
            elif grads:
                px = 0.86 * G + (ts - t85) / (g - t85) * 0.14 * G
            else:
                px = 0.86 * G if ts < t85 + 180 else max(0.40 * G, 0.86 * G - (ts - t85 - 180) / 600 * 0.46 * G)
            n += 1
            done = 0 if grads and ts == g else 10**12
            k = PUMP_CURVE_K * (1.1 if mint == "MAYHpump" else 1.0)
            v_sol = (k * px) ** 0.5                      # a standard curve: v_sol x v_tok = 30 SOL x 1.073B tokens
            trades.append((iso(ts), 300_000_000 + n, 1, f"sig{n}", bytes([n % 250]), mint, "w1", True,
                           500_000_000, int(0.5 / px * 1e6), int(v_sol * 1e9), int(v_sol / px * 1e6), done, 95))
        if grads:
            for s in range(0, 900, 5):
                px = min(2.0, 1.3 + s / 300 * 0.7) * G
                n += 1
                swaps.append((iso(g + s), 300_000_000 + n, 2, "pumpswap", "agent", "POOL1", hb.SOL, mint,
                              int(0.6 * 1e9), int(0.6 / px * 1e6), 9, 6))
    swaps.append((iso(t0), 1, 1, "raydium_amm_v4", "x", "OTHER", hb.SOL, "GRADpump", 10**9, 10**6, 9, 6))
    # Nov 15: dust swaps priced anywhere (a 0.0005 SOL buy of 1 base unit; a big buy of next to no tokens): their
    # prices would make the sale at g+300 a +100,000% trade
    g = t0 + 360
    swaps.append((iso(g + 295), 1, 3, "pumpswap", "dust", "POOL1", hb.SOL, "GRADpump", 500_000, 1, 9, 6))
    swaps.append((iso(g + 296), 1, 4, "pumpswap", "odd", "POOL1", hb.SOL, "GRADpump", 10**9, 10, 9, None))
    write_trades(tmp / "trade_x.parquet", trades)
    write_swaps(tmp / "swap_x.parquet", swaps)
    return t0


def test_the_files_become_scored_buys(tmp_path, monkeypatch):
    t0 = world(tmp_path)
    monkeypatch.setattr(v2, "OUT", tmp_path / "out")
    monkeypatch.setattr(hb, "RAW", tmp_path / "raw")
    (tmp_path / "out").mkdir()
    c = v2.con()
    assert v2.curve_day(c, DAY, [tmp_path / "trade_x.parquet"]) == 3
    coins = {m: (g, round(k, 3)) for m, g, k in c.sql(
        f"SELECT mint, g, k60 FROM '{(tmp_path / 'out/curve' / f'day_{DAY}.parquet').as_posix()}' "
        "WHERE kind = 'c'").fetchall()}
    # the completing buy, read from the curve itself, and each curve's constant product against the standard one
    assert coins == {"GRADpump": (t0 + 360, 1.0), "DEADpump": (None, 1.0), "MAYHpump": (t0 + 1560, 1.1)}

    def fake_download(f):
        local = tmp_path / "dl.parquet"
        shutil.copy(tmp_path / "swap_x.parquet", local)
        return local
    monkeypatch.setattr(v2, "download", fake_download)
    grads = v2.graduated_triggers()
    msg = v2.pools_one({"path": "x/y/swap/swap_20260915T200000.parquet", "first": t0 - 3600, "last": t0 + 7200,
                        "size": 1}, grads)
    assert "362 PumpSwap swaps" in msg and not (tmp_path / "dl.parquet").exists()    # the raydium one isn't kept
    far = v2.pools_one({"path": "x/y/swap/swap_20260920T000000.parquet", "first": t0 + 5 * 86400,
                        "last": t0 + 5.5 * 86400, "size": 1}, grads)
    assert "no graduated trigger" in far

    v2.cmd_build([DAY])
    coins, minutes, seconds = hb.load_days([hb.raw_path(DAY)])
    assert coins["GRADpump"]["g"] == t0 + 360 and any(b[6] for b in minutes["GRADpump"])
    book, store = asyncio.run(hb.replay(coins, minutes, seconds, str(tmp_path / "j.db")))
    scored = hb.scored(book)
    rows = {r["grad"]: r for r in scored}
    store.conn.close()
    assert book.history_counts["not standard"] == 1 and len(scored) == 2     # the mayhem curve is no trigger
    assert 50 < rows[True]["ret"] < 300 and rows[False]["ret"] < -30     # the dust swaps left out


def test_a_day_across_a_hole_between_files_is_skipped():
    lo, d0, _, hi = hb.window(DAY)
    full = [{"first": lo - 60, "last": d0 + 3600}, {"first": d0 + 3610, "last": hi + 60}]
    assert v2.covered(full, lo, hi)[1] is None
    holed = [{"first": lo - 60, "last": d0 + 3600}, {"first": d0 + 7200, "last": hi + 60}]
    assert "hole" in v2.covered(holed, lo, hi)[1]
    assert v2.covered(full[:1], lo, hi)[1] == "outside the data"
    _, why = v2.day_ready(DAY, full, holed)
    assert why.startswith("swaps:")
    assert v2.usable({"last": hb.BLIND_FROM - 1}) and not v2.usable({"last": hb.BLIND_FROM})
