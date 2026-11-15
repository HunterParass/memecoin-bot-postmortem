"""The free-data path of the old-history backtest (research/history_v2.py, Ideas #400): synthetic files in the
Slinky21 v2 layout go through the curve pass, the pools pass and the build, then the paper system's own ShadowBook
scores them (research/history_backtest.py). No network: the download is replaced by the local file."""

import asyncio
import gzip
import importlib.util
import json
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
DAY = "2026-09-28"       # inside F's days, so `calibrate` reads it too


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
    c.sql(f"COPY t TO '{v2.q(path)}' (FORMAT parquet)")


def write_swaps(path, rows):
    c = duckdb.connect()
    c.sql("""CREATE TABLE s (block_time TIMESTAMPTZ, slot BIGINT, tx_index INTEGER, dex VARCHAR, trader VARCHAR,
             pool VARCHAR, input_mint VARCHAR, output_mint VARCHAR, input_amount BIGINT, output_amount BIGINT,
             input_decimals SMALLINT, output_decimals SMALLINT)""")
    c.executemany("INSERT INTO s VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", rows)
    c.sql(f"COPY s TO '{v2.q(path)}' (FORMAT parquet)")


def paths(t0):
    """mint -> (its first trade at 62%, [(seconds after it, share of the graduation price)], the completing trade's
    second or None). Every coin trades at 55% (SPIK: 50%) for 20 minutes first."""
    def grid(a, z, x, step=5):
        return [(s, x(s) if callable(x) else x) for s in range(a, z, step)]

    grad = grid(-1200, 0, 0.55) + grid(0, 60, 0.62) + grid(60, 360, lambda s: 0.86 + (s - 60) / 300 * 0.14)
    dead = (grid(-1200, 0, 0.55) + grid(0, 60, 0.62) + grid(60, 240, 0.86)
            + grid(240, int(4.5 * 3600), lambda s: max(0.40, 0.86 - (s - 240) / 600 * 0.46)))
    return {
        # the two the rule buys: GRAD completes 6 minutes after its trigger, DEAD sinks to 40%
        "GRADpump": (t0, grad, 360), "DEADpump": (t0 + 600, dead, None),
        # a mayhem curve (its constant product 10% off the standard one): the scanner never triggers on it
        "MAYHpump": (t0 + 1200, grad, 360),
        # bought to graduation by its first trade (a third of the coins that cross 60% on the real files)
        "INSTpump": (t0 + 2000, [], 0),
        # at 62% for two seconds between two looks, then back: never seen
        "SPIKpump": (t0 + 2400, grid(-1200, 0, 0.5) + [(1, 0.62), (3, 0.5)] + grid(5, 600, 0.5), None),
        # at 86% and graduated 15 s later: the bot's look can't buy it and no candle closes there before
        "FASTpump": (t0 + 3000, grid(-1200, 0, 0.55) + grid(0, 60, 0.62) + grid(60, 75, 0.86), 75),
        # 86% at 14:55:50, graduated 14:56:08: the look at +15 s finds it graduated, the candle rule buys it
        "LATEpump": (t0 + 3240, grid(-1200, 0, 0.55) + grid(0, 110, 0.62) + grid(110, 128, 0.86), 128),
        # the look buys it at 15:00:40; it graduates 5 s into the minute the candle rule buys at the open of
        "RACEpump": (t0 + 3540, grid(-1200, 0, 0.55) + grid(0, 80, 0.62) + grid(80, 125, 0.86), 125),
    }


def world(tmp, day=DAY):
    """The trades and swaps of paths() as two files in the dataset's layout; returns 14:00 UTC of the day."""
    t0 = hb.utc(day) + 14 * 3600
    trades, swaps, n = [], [], 0
    for mint, (start, path, g) in paths(t0).items():
        k = PUMP_CURVE_K * (1.1 if mint == "MAYHpump" else 1.0)
        for s, x in path + ([(g, 1.0)] if g is not None else []):
            n += 1
            px = x * G
            v_sol = (k * px) ** 0.5                      # a standard curve: v_sol x v_tok = 30 SOL x 1.073B tokens
            done = 0 if g is not None and s == g else 10**12
            # the dataset's quirks: sells have no is_buy, some rows no tx_index
            trades.append((iso(start + s), 300_000_000 + n, None if n % 50 == 0 else 1, f"sig{n}", bytes([n % 250]),
                           mint, "w1", True if n % 3 else None, 500_000_000, int(0.5 / px * 1e6), int(v_sol * 1e9),
                           int(v_sol / px * 1e6), done, 95))
        if g is not None:
            for s in range(0, 900, 5):
                px = min(2.0, 1.3 + s / 300 * 0.7) * G
                n += 1
                swaps.append((iso(start + g + s), 300_000_000 + n, 2, "pumpswap", "agent", "POOL1", hb.SOL, mint,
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


@pytest.fixture
def out(tmp_path, monkeypatch):
    """The scripts' folders in a scratch place whose name has a space and a quote (C:\\Users\\you O'Neil\\...)."""
    root = tmp_path / "Mary O'Neil" / "Claude Bot"
    root.mkdir(parents=True)
    monkeypatch.setattr(hb, "OUT", root)
    monkeypatch.setattr(hb, "RAW", root / "raw")
    monkeypatch.setattr(v2, "OUT", root / "v2")
    monkeypatch.setattr(v2, "CACHE", root / "v2" / "cache")
    (root / "v2").mkdir()
    return root


SWAP_FILE = "x/y/swap/swap_20260928T200000.parquet"


def fake_download(tmp_path, monkeypatch, calls=None):
    def get(f):
        if calls is not None:
            calls.append(f["path"])
        local = tmp_path / ("dl_" + Path(f["path"]).name)
        shutil.copy(tmp_path / ("swap_x.parquet" if "/swap/" in f["path"] else "trade_x.parquet"), local)
        return local
    monkeypatch.setattr(v2, "download", get)


def test_the_files_become_scored_buys(tmp_path, out, monkeypatch):
    t0 = world(tmp_path)
    c = v2.con()
    assert v2.curve_day(c, DAY, [tmp_path / "trade_x.parquet"]) == 8
    src = v2.q(out / "v2" / "curve" / f"day_{DAY}.parquet")
    coins = {m: (g, round(k, 3)) for m, g, k in c.sql(
        f"SELECT mint, g, k60 FROM '{src}' WHERE kind = 'c'").fetchall()}
    # the completing buy, read from the curve itself, and each curve's constant product against the standard one
    assert coins == {"GRADpump": (t0 + 360, 1.0), "DEADpump": (None, 1.0), "MAYHpump": (t0 + 1560, 1.1),
                     "INSTpump": (t0 + 2000, 1.0), "SPIKpump": (None, 1.0), "FASTpump": (t0 + 3075, 1.0),
                     "LATEpump": (t0 + 3368, 1.0), "RACEpump": (t0 + 3665, 1.0)}
    # the scanner's first look, in SQL from every trade, is history_backtest.first_look on each second's last price
    seen = {m: (ts, px) for m, ts, px in c.sql(
        f"SELECT mint, seen_ts, seen_px FROM '{src}' WHERE kind = 'c'").fetchall()}
    for mint, (start, path, g) in paths(t0).items():
        closes = sorted({start + s: x * G for s, x in path}.items())
        twin = hb.first_look([r for r in closes if r[0] >= min(ts for ts, px in closes if px >= 0.6 * G)]
                             if closes else [], None if g is None else start + g)
        assert (twin and twin[0]) == seen[mint][0], mint
        assert twin is None or abs(twin[1] / seen[mint][1] - 1) < 1e-6
    assert seen["GRADpump"][0] == t0 + 5 and seen["INSTpump"][0] is None and seen["SPIKpump"][0] is None

    fake_download(tmp_path, monkeypatch)
    grads = v2.graduated_triggers()
    msg = v2.pools_one({"path": SWAP_FILE, "first": t0 - 3600, "last": t0 + 7200, "size": 1}, grads)
    # the six graduated coins' 180 swaps each and the two dust ones; the raydium one isn't kept
    assert "1,082 PumpSwap swaps" in msg and not (tmp_path / "dl_swap_20260928T200000.parquet").exists()
    far = v2.pools_one({"path": "x/y/swap/swap_20261003T000000.parquet", "first": t0 + 5 * 86400,
                        "last": t0 + 5.5 * 86400, "size": 1}, grads)
    assert "no graduated trigger" in far

    v2.cmd_build([DAY])
    rows = json.loads(gzip.decompress(hb.raw_path(DAY).read_bytes()))
    look = {r["mint"]: r["look"] and r["look"][0] for r in rows if r["kind"] == "c"}
    assert look == {"GRADpump": "bought", "DEADpump": "bought", "MAYHpump": "bought", "INSTpump": None,
                    "SPIKpump": None, "FASTpump": "graduated during the 15s wait at 85%",
                    "LATEpump": "graduated during the 15s wait at 85%", "RACEpump": "bought"}
    coins, minutes, seconds = hb.load_days([hb.raw_path(DAY)])
    assert coins["GRADpump"]["g"] == t0 + 360 and any(b[6] for b in minutes["GRADpump"])
    assert all(b[1] is not None and b[4] is not None for bars in minutes.values() for b in bars)
    book, store = asyncio.run(hb.replay(coins, minutes, seconds, str(tmp_path / "j.db")))
    scored, entries = hb.scored(book), hb.scored(book, every_entry=True)
    store.conn.close()
    n = book.history_counts
    # the mayhem curve, the coin bought to graduation at once and the spike between looks are no triggers
    assert (n["crossed"], n["not standard"], n["unseen"], n["race"], n["no pool data"]) == (8, 1, 2, 1, 0)
    # the rule's buys: the bot's own look bought them and live's shadow book would have too
    rows = {r["mint"]: r for r in scored}
    assert set(rows) == {"GRADpump", "DEADpump"}
    assert 50 < rows["GRADpump"]["ret"] < 300 and rows["DEADpump"]["ret"] < -30     # the dust swaps left out
    assert rows["GRADpump"]["grad"] and not rows["DEADpump"]["grad"]
    # every candle entry: those two, the one the look found graduated and the one live mostly misses
    assert {r["mint"] for r in entries} == {"GRADpump", "DEADpump", "LATEpump", "RACEpump"}
    assert {r["mint"]: r["decision"] for r in entries}["RACEpump"] == hb.RACE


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


def listing_for(t0):
    lo, d0, _, hi = hb.window(DAY)
    return [{"path": "x/y/trade/trade_20260929T070000.parquet", "size": 1, "topic": "trade", "end": hi + 60,
             "first": lo - 60, "last": hi + 60, "rows": 1},
            {"path": SWAP_FILE, "size": 1, "topic": "swap", "end": hi + 60, "first": d0 - 60, "last": hi + 60,
             "rows": 1},
            # a file that reaches the blinded window is listed, never used
            {"path": "x/y/trade/trade_20261017T030000.parquet", "size": 1, "topic": "trade",
             "end": hb.BLIND_FROM + 3 * 3600, "first": hb.BLIND_FROM - 9 * 3600, "last": hb.BLIND_FROM + 3 * 3600,
             "rows": 1}]


def test_the_owners_commands_start_to_end_and_again_after_a_stop_nov16(tmp_path, out, monkeypatch, capsys):
    """`history_v2.py all`, stopped in the pools pass, run again; then `calibrate` and `replay`: in a folder with a
    space and a quote in its name, the half files a stopped run leaves ignored, nothing read twice."""
    t0 = world(tmp_path)
    files = listing_for(t0)
    monkeypatch.setattr(v2, "listing", lambda: [{k: f[k] for k in ("path", "size", "topic", "end")} for f in files])
    spans = {v2.BASE + f["path"]: (f["first"], f["last"], f["rows"]) for f in files}
    monkeypatch.setattr(v2, "footer_span", lambda url: spans[url])
    calls: list[str] = []
    fake_download(tmp_path, monkeypatch, calls)
    good = v2.download

    def broken(f):
        if "/swap/" in f["path"]:
            raise RuntimeError("download failed: the line dropped")
        return good(f)
    monkeypatch.setattr(v2, "download", broken)
    with pytest.raises(RuntimeError):
        v2.main(["all", "--from", DAY, "--to", DAY])
    assert (out / "v2" / "curve" / f"day_{DAY}.parquet").exists() and not hb.raw_path(DAY).exists()
    assert [f["path"] for f in v2.files("trade")] == [files[0]["path"]]      # the blinded file is never a source
    # what a stopped run leaves behind: half files, which nothing reads
    (out / "v2" / "curve" / "day_2026-09-29.part").write_bytes(b"half")
    (out / "v2" / "pools").mkdir(exist_ok=True)
    (out / "v2" / "pools" / "swap_20260928T200000.part").write_bytes(b"half")
    hb.RAW.mkdir(exist_ok=True)
    (hb.RAW / f"day_{DAY}.json.gz.part").write_bytes(b"half")
    monkeypatch.setattr(v2, "download", good)
    calls.clear()
    assert v2.main(["all", "--from", DAY, "--to", DAY]) == 0
    assert calls == [SWAP_FILE]                                              # the curve day isn't read again
    said = capsys.readouterr().out
    assert f"{DAY}: 8 coins crossing 60%, 6 seen by a look, 4 the bot's look buys" in said and "WARNING" not in said
    calls.clear()
    assert v2.main(["all", "--from", DAY, "--to", DAY]) == 0 and calls == []  # a third run: all done
    assert f"{DAY}:" not in capsys.readouterr().out
    assert not (out / "v2" / "cache").exists()

    assert hb.main(["calibrate"]) == 0
    said = capsys.readouterr().out
    assert ("1 days fetched, 8 coins crossing 60%, 5 seen in range by the scanner's look (2 never), 2 of the rule's"
            in said)
    assert "2026-09-28      2" in said and "not a standard curve (mayhem, other settings): 1" in said
    assert "of the shadow book's 4 candle entries the look bought 2" in said
    assert "F's triggers on these days: 29; in this data's coins: 0" in said
    assert f"{DAY}              5     29                    4     16" in said
    assert hb.main(["replay"]) == 0
    assert "the rule's buys with those 1 daytime ones kept in: 3 buys" in capsys.readouterr().out
    # a scratch journal a stopped replay left (its write-ahead log too) isn't taken back in
    assert not (out / "scratch_journal.db-wal").exists()


def test_each_step_is_made_again_when_what_it_was_made_from_changed_nov16(tmp_path, out, monkeypatch, capsys):
    t0 = world(tmp_path)
    c = v2.con()
    day = out / "v2" / "curve" / f"day_{DAY}.parquet"
    day.parent.mkdir(parents=True)
    # a curve day from before Nov 16 (no version, no first look): not current, so `curve` reads it again
    c.sql("COPY (SELECT 'c' AS kind, 'OLDpump' AS mint, 1.0 AS ts, 1.0 AS t85, 2.0 AS g) "
          f"TO '{v2.q(day)}' (FORMAT parquet)")
    assert not v2.curve_current(day) and v2.curve_days() == []
    with pytest.raises(SystemExit):
        v2.graduated_triggers()
    v2.cmd_build([DAY])
    assert "older version" in capsys.readouterr().out and not hb.raw_path(DAY).exists()
    assert v2.curve_day(c, DAY, [tmp_path / "trade_x.parquet"]) == 8 and v2.curve_current(day)

    calls: list[str] = []
    fake_download(tmp_path, monkeypatch, calls)
    f = {"path": SWAP_FILE, "first": t0 - 3600, "last": t0 + 7200, "size": 1}
    grads = v2.graduated_triggers()
    assert "PumpSwap swaps" in v2.pools_one(f, grads) and "already read" in v2.pools_one(f, grads)
    assert len(calls) == 1
    # a pool file from before Nov 16 has no fingerprint: taken as it is while it holds its span's graduates
    side = out / "v2" / "pools" / "swap_20260928T200000.json"
    side.unlink()
    assert "already read" in v2.pools_one(f, grads) and len(calls) == 1 and side.exists()
    # the graduated coins changed (a curve day added later): the file is read again
    c.sql(f"""COPY (SELECT * FROM '{v2.q(grads)}' UNION ALL SELECT 'NEWpump', {t0 + 100.0})
              TO '{v2.q(tmp_path / "g2.parquet")}' (FORMAT parquet)""")
    assert "PumpSwap swaps" in v2.pools_one(f, tmp_path / "g2.parquet") and len(calls) == 2
    # ...and one without fingerprint that lacks most of them, too
    side.unlink()
    c.sql(f"""COPY (SELECT * FROM '{v2.q(out / "v2" / "pools" / "swap_20260928T200000.parquet")}'
                    WHERE mint = 'GRADpump') TO '{v2.q(tmp_path / "thin.parquet")}' (FORMAT parquet)""")
    shutil.copy(tmp_path / "thin.parquet", out / "v2" / "pools" / "swap_20260928T200000.parquet")
    assert "PumpSwap swaps" in v2.pools_one(f, grads) and len(calls) == 3

    v2.cmd_build([DAY])
    assert f"{DAY}: 8 coins" in capsys.readouterr().out
    v2.cmd_build([DAY])
    assert capsys.readouterr().out == ""                       # built from the same curve day and pool files
    # the pool files changed: built again
    shutil.copy(tmp_path / "thin.parquet", out / "v2" / "pools" / "swap_20260928T200000.parquet")
    v2.cmd_build([DAY])
    said = capsys.readouterr().out
    assert "5 of 6 graduated coins without a pool swap" in said and "WARNING" in said
    # their sales can't be priced: left out of the read and counted, never sold at the curve's last price
    book, store = asyncio.run(hb.replay(*hb.load_days([hb.raw_path(DAY)]), str(tmp_path / "j.db")))
    assert {r["mint"] for r in hb.scored(book, every_entry=True)} == {"GRADpump", "DEADpump"}
    assert book.history_counts["no pool data"] == 2            # LATE and RACE; FAST was never entered
    store.conn.close()


def test_no_pool_file_at_all_still_builds_nov16(tmp_path, out, capsys):
    world(tmp_path)
    v2.curve_day(v2.con(), DAY, [tmp_path / "trade_x.parquet"])
    v2.cmd_build([DAY])
    assert "no pool file yet" in capsys.readouterr().out and hb.raw_path(DAY).exists()


def test_a_download_is_capped_in_bytes_and_a_finished_one_reused_nov16(tmp_path, out, monkeypatch):
    seen = []

    def run(cmd, **kw):
        seen.append(cmd)
        Path(cmd[cmd.index("-o") + 1]).write_bytes(b"12345")

        class R:
            returncode, stderr = 0, ""
        return R()
    monkeypatch.setattr(v2.subprocess, "run", run)
    monkeypatch.setattr(v2, "RATE_MB", 12.5)
    f = {"path": "a/b/trade/trade_20260901T000000.parquet", "size": 5}
    local = v2.download(f)
    assert local.read_bytes() == b"12345" and seen[0][seen[0].index("--limit-rate") + 1] == "12500000"
    assert v2.download(f) == local and len(seen) == 1          # there already, whole: not fetched again
    monkeypatch.setattr(v2, "RATE_MB", 0.0)
    local.unlink()
    v2.download(f)
    assert "--limit-rate" not in seen[1]
