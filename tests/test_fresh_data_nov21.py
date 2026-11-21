"""Round 3 (Nov 21): research/fresh_data.py makes the fresh test days (Oct 7 - 16) in qlab's format from
streppy/solana-pump-open's daily event files. Synthetic files in that dataset's layout for two days (the look back and
the last test day, Oct 16) go through the adapters, history_v2's own curve, pools and build steps and quant_pack's
pack and wallets steps; the pack must have the old pack's schema, nothing at or after the cut, no coin that could
graduate after it, and sha256s that match; qlab must keep the days locked. No network: the source is a local folder
read through curl's file:// URLs."""

import gzip
import hashlib
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

duckdb = pytest.importorskip("duckdb")
pytest.importorskip("pandas")

from .test_history_v2_nov14 import hb, load, out, v2  # noqa: E402,F401

qp = load("quant_pack")
fd = load("fresh_data")
QUANT = Path(__file__).resolve().parent.parent / "research" / "quant"
sys.path.insert(0, str(QUANT))
spec = importlib.util.spec_from_file_location("qlab", QUANT / "qlab.py")
qlab = importlib.util.module_from_spec(spec)
spec.loader.exec_module(qlab)

G = hb.GRAD_PRICE_SOL
K = v2.PUMP_CURVE_K
D15, D16 = "2026-10-15", "2026-10-16"
T15, T16 = hb.utc(D15), hb.utc(D16)
CUT = hb.BLIND_FROM
WSOL = hb.SOL
# the old pack's columns and types (ClaudeBot-data, Nov 21)
CURVE_COLS = [("kind", "VARCHAR"), ("mint", "VARCHAR"), ("ts", "DOUBLE"), ("px", "DOUBLE"), ("created", "DOUBLE"),
              ("t85", "DOUBLE"), ("tape_vol", "DOUBLE"), ("tape_n", "BIGINT"), ("g", "DOUBLE"), ("k60", "DOUBLE"),
              ("cfee60", "DOUBLE"), ("seen_ts", "DOUBLE"), ("seen_px", "DOUBLE"), ("seen_high", "DOUBLE"),
              ("v", "INTEGER"), ("slot", "BIGINT"), ("tx_index", "INTEGER"), ("sol", "DOUBLE"),
              ("is_buy", "BOOLEAN"), ("ord", "BIGINT")]
WALLET_COLS = [("mint", "VARCHAR"), ("ts", "DOUBLE"), ("slot", "BIGINT"), ("tx_index", "INTEGER"), ("ord", "BIGINT"),
               ("wallet", "VARCHAR"), ("is_buy", "BOOLEAN"), ("sol", "DOUBLE"), ("tok", "DOUBLE"), ("px", "DOUBLE"),
               ("done", "BOOLEAN"), ("k", "DOUBLE"), ("cfee", "INTEGER"), ("v", "INTEGER")]
POOL_COLS = [("mint", "VARCHAR"), ("ts", "DOUBLE"), ("slot", "BIGINT"), ("tx_index", "INTEGER"),
             ("is_buy", "BOOLEAN"), ("sol", "DOUBLE"), ("tok", "DOUBLE"), ("wallet", "VARCHAR"), ("pool", "VARCHAR")]

# as in the real files (Nov 21): log_index is empty on every row; (ix_index, inner_index) place an event in its
# transaction
TRADE = """slot UBIGINT, block_time BIGINT, tx_index UINTEGER, signature VARCHAR, success BOOLEAN, ix_index UINTEGER,
    inner_index UINTEGER, log_index UINTEGER, mint VARCHAR, sol_amount UBIGINT, token_amount UBIGINT, is_buy BOOLEAN,
    "user" VARCHAR, virtual_sol_reserves UBIGINT, virtual_token_reserves UBIGINT, real_token_reserves UBIGINT,
    creator_fee_basis_points UBIGINT, mayhem_mode BOOLEAN, quote_mint VARCHAR"""
MIGR = """slot UBIGINT, block_time BIGINT, tx_index UINTEGER, signature VARCHAR, success BOOLEAN, "user" VARCHAR,
    mint VARCHAR, pool VARCHAR, quote_mint VARCHAR"""
POOLS = """slot UBIGINT, block_time BIGINT, tx_index UINTEGER, success BOOLEAN, base_mint VARCHAR, quote_mint VARCHAR,
    base_mint_decimals UTINYINT, quote_mint_decimals UTINYINT, pool VARCHAR"""
POST = """slot UBIGINT, block_time BIGINT, tx_index UINTEGER, ix_index UINTEGER, inner_index UINTEGER,
    success BOOLEAN, mint VARCHAR,
    "user" VARCHAR, base_out UBIGINT, quote_in UBIGINT, quote_mint VARCHAR"""
BUY = """slot UBIGINT, block_time BIGINT, tx_index UINTEGER, ix_index UINTEGER, inner_index UINTEGER,
    success BOOLEAN, pool VARCHAR,
    "user" VARCHAR, base_amount_out UBIGINT, user_quote_amount_in UBIGINT, quote_amount_in UBIGINT"""
SELL = """slot UBIGINT, block_time BIGINT, tx_index UINTEGER, ix_index UINTEGER, inner_index UINTEGER,
    success BOOLEAN, pool VARCHAR,
    "user" VARCHAR, base_amount_in UBIGINT, user_quote_amount_out UBIGINT, quote_amount_out UBIGINT"""


def write(path, cols, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    c = duckdb.connect()
    c.sql(f"CREATE TABLE t ({cols})")
    if rows:
        c.executemany(f"INSERT INTO t VALUES ({', '.join('?' * len(rows[0]))})", rows)
    c.sql(f"COPY t TO '{v2.q(path)}' (FORMAT parquet)")


def grid(a, z, x, step=5):
    return [(s, x(s) if callable(x) else x) for s in range(a, z, step)]


def coins():
    """mint -> (its first trade at 62%, [(seconds after it, share of the graduation price)], completing second)."""
    up = lambda s: 0.86 + (s - 60) / 300 * 0.14          # noqa: E731
    return {
        # the two the rule can buy: GRAD completes 6 min after its trigger, DEAD sinks to 40%
        "GRADpump": (T16 + 14 * 3600, grid(-1200, 0, 0.55) + grid(0, 60, 0.62) + grid(60, 360, up), 360),
        "DEADpump": (T16 + 14 * 3600 + 600, grid(-1200, 0, 0.55) + grid(0, 60, 0.62) + grid(60, 240, 0.86)
                     + grid(240, 16200, lambda s: max(0.40, 0.86 - (s - 240) / 600 * 0.46), 60), None),
        # graduates at 23:50, 10 min before the cut: its pool's 15 minutes would run past it
        "LATEpump": (T16 + 17.5 * 3600, grid(-1200, 0, 0.55) + grid(0, 60, 0.62) + grid(60, 22800, 0.88, 300), 22800),
        # still on its curve and trading at 23:25: it could graduate after the cut
        "ALIVpump": (T16 + 17 * 3600 + 2400, grid(-1200, 0, 0.55) + grid(0, 60, 0.62) + grid(60, 240, 0.86)
                     + grid(240, 20700, 0.60, 300), None),
    }


def curve_row(n, ts, mint, x, done=False, user="w1", buy=True, sol=0.5):
    px = x * G
    v_sol = (K * px) ** 0.5
    return (300_000_000 + n, int(ts), 1 + n % 7, f"sig{n}", True, 2, 0, None, mint, int(sol * 1e9), int(sol / px * 1e6),
            buy, user, int(v_sol * 1e9), int(v_sol / px * 1e6), 0 if done else 10**12, 95, False,
            fd.NATIVE_SOL)


def world(mirror):
    """The source's files for Oct 15 (the look back) and Oct 16 under mirror/daily/dt=<day>/."""
    n = 0
    trades = {D15: [], D16: []}
    for day, t0 in ((D15, T15), (D16, T16)):
        for s in range(0, 86400, 60):                  # a coin at 10% all day: no hole in the trades
            n += 1
            trades[day].append(curve_row(n, t0 + s, "FILLpump", 0.10))
    n += 1
    trades[D16].append(curve_row(n, CUT, "FILLpump", 0.10))   # at the cut: never kept
    grads = {}
    for mint, (start, path, g) in coins().items():
        for s, x in path + ([(g, 1.0)] if g is not None else []):
            n += 1
            trades[D16].append(curve_row(n, start + s, mint, x, done=g is not None and s == g,
                                         user=f"u{n % 5}", buy=bool(n % 3)))
        if g is not None:
            grads[mint] = start + g
    # a second trade in the same transaction as GRAD's first one (same slot, index and signature): it must be kept
    first = next(r for r in trades[D16] if r[8] == "GRADpump")
    trades[D16].append(first[:6] + (1,) + first[7:12] + ("twin",) + first[13:])
    migr = [(1, int(ts) + 1, 1, f"m{m}", True, "x", m, f"POOL_{m}", fd.NATIVE_SOL) for m, ts in grads.items()]
    pools = [(1, int(ts) + 1, 1, True, m, WSOL, 6, 9, f"POOL_{m}") for m, ts in grads.items()]
    pools.append((1, int(grads["GRADpump"]) + 60, 2, True, WSOL, "GRADpump", 9, 6, "REVPOOL"))   # WSOL as its base
    buys, sells, post = [], [], []
    for s in range(0, 86400, 60):                      # another pool trading all day: no hole in the swaps
        n += 1
        buys.append((n, int(T16 + s), 3, 0, 1, True, "FILLPOOL", "f", 10**6, 10**8, 10**8))
        sells.append((n, int(T16 + s + 30), 3, 0, 1, True, "FILLPOOL", "f", 10**6, 10**8, 10**8))
    for m, g in grads.items():
        post.append((1, int(g), 5, 3, 9, True, m, "over", int(0.05 / (1.2 * G) * 1e6), int(0.05e9), fd.NATIVE_SOL))
        for s in range(0, 900, 5):
            px = min(2.0, 1.3 + s / 300 * 0.7) * G
            n += 1
            if int(g + s) >= CUT:
                continue
            # the user's side (user_quote_amount_in) is the old data's SOL; the pool's own is 1% less
            buys.append((n, int(g + s), 2, 0, 1, True, f"POOL_{m}", "agent", int(0.6 / px * 1e6), int(0.6e9),
                         int(0.594e9)))
            if s % 30 == 0:
                sells.append((n, int(g + s), 4, 0, 1, True, f"POOL_{m}", "seller", int(0.3 / px * 1e6), int(0.3e9),
                              int(0.303e9)))
    g = grads["GRADpump"]
    # the reversed pool: a buy event there takes WSOL and pays the coin (a sale of the coin)
    buys.append((n + 1, int(g + 120), 6, 0, 1, True, "REVPOOL", "rev", int(0.2e9), int(0.2 / (1.5 * G) * 1e6), 1))
    sells.append((n + 2, int(g + 130), 6, 0, 1, True, "REVPOOL", "rev", int(0.1e9), int(0.1 / (1.5 * G) * 1e6), 1))
    buys.append((n + 3, int(g + 140), 6, 0, 1, False, "POOL_GRADpump", "failed", 1, 1, 1))    # failed: left out
    for day in (D15, D16):
        base = mirror / "daily" / f"dt={day}"
        write(base / fd.SRC["trade"], TRADE, trades[day])
        write(base / fd.SRC["migr"], MIGR, migr if day == D16 else [])
        write(base / fd.SRC["pools"], POOLS, pools if day == D16 else [])
        if day == D16:
            write(base / fd.SRC["post"], POST, post)
            write(base / fd.SRC["buy"], BUY, buys)
            write(base / fd.SRC["sell"], SELL, sells)
    return grads


def remote(mirror):
    def day(rev, d):
        fd.day_ok(d)
        base = mirror / "daily" / f"dt={d}"
        files = {}
        for key, rel in fd.SRC.items():
            p = base / rel
            if p.exists():
                files[key] = {"path": f"daily/dt={d}/{rel}", "size": p.stat().st_size,
                              "sha256": hashlib.sha256(p.read_bytes()).hexdigest()}
        t0 = hb.utc(d)
        return {"files": files, "rows": {},
                "checklist": {"first_block_time": t0, "last_block_time": t0 + 86399, "missing_parent_links": 0},
                "sizes": {rel: (base / rel).stat().st_size for rel in fd.SRC.values() if (base / rel).exists()}}
    return day


def fake_revision(state):
    state.setdefault("repo", fd.REPO)
    state.setdefault("pinned", "now")
    return state.setdefault("revision", "testrev")


@pytest.fixture
def fresh(tmp_path, out, monkeypatch):      # noqa: F811
    mirror = tmp_path / "mirror"
    grads = world(mirror)
    monkeypatch.setattr(fd, "FRESH", out / "fresh")
    monkeypatch.setattr(fd, "TEST_DAYS", [D16])
    monkeypatch.setattr(fd, "LOOKBACK_DAY", D15)
    monkeypatch.setattr(fd, "remote_day", remote(mirror))
    monkeypatch.setattr(fd, "revision", fake_revision)
    monkeypatch.setattr(fd, "resolve", lambda rev, path: (mirror / path).as_uri())
    monkeypatch.setattr(v2, "download", v2.download)          # build() replaces it: put it back after the test
    monkeypatch.setattr(qlab, "_ALLOWED", {})
    monkeypatch.delenv("QLAB_FINAL_EXAM", raising=False)
    fd.cmd_files(False)
    fd.cmd_fetch(False)
    fd.cmd_build()
    man = fd.cmd_pack()
    return {"grads": grads, "man": man, "quant": qp.quant_dir(), "mirror": mirror}


def sql(q):
    return duckdb.connect().sql(q).fetchall()


def files(folder, pattern="*.parquet"):
    return "[" + ", ".join(f"'{v2.q(p)}'" for p in sorted(folder.glob(pattern))) + "]"


def test_a_blinded_day_is_never_touched():
    for day in ("2026-10-17", "2026-11-19"):
        with pytest.raises(hb.Blinded):
            fd.day_ok(day)
    with pytest.raises(ValueError):
        fd.day_ok("2026-10-01")
    assert fd.day_ok("2026-10-16") == "2026-10-16"
    assert max(fd.plan(False)) == "2026-10-16" and min(fd.plan(False)) == "2026-10-06"
    assert max(fd.plan(True)) == "2026-10-07" and min(fd.plan(True)) == "2026-10-05"
    assert fd.TEST_DAYS[0] == "2026-10-07" and fd.TEST_DAYS[-1] == "2026-10-16" and len(fd.TEST_DAYS) == 10


def test_the_pack_is_in_the_old_packs_format(fresh):
    root = fresh["quant"]
    for sub, name in (("days", f"day_{D16}.json.gz"), ("curve", f"day_{D16}.parquet"),
                      ("wallets", f"day_{D16}.parquet"), ("pools", f"swap_{D16}.parquet")):
        assert (root / sub / name).exists(), sub
    assert [tuple(r[:2]) for r in sql(f"DESCRIBE SELECT * FROM '{v2.q(root / 'curve' / f'day_{D16}.parquet')}'")] \
        == CURVE_COLS
    assert [tuple(r[:2]) for r in sql(f"DESCRIBE SELECT * FROM '{v2.q(root / 'wallets' / f'day_{D16}.parquet')}'")] \
        == WALLET_COLS
    assert [tuple(r[:2]) for r in sql(f"DESCRIBE SELECT * FROM '{v2.q(root / 'pools' / f'swap_{D16}.parquet')}'")] \
        == POOL_COLS
    rows = json.loads(gzip.decompress((root / "days" / f"day_{D16}.json.gz").read_bytes()))
    c = {r["mint"]: r for r in rows if r["kind"] == "c"}
    assert set(c) == {"GRADpump", "DEADpump"}
    assert c["GRADpump"]["g"] == pytest.approx(fresh["grads"]["GRADpump"]) and c["DEADpump"]["g"] is None
    assert c["GRADpump"]["created"] == pytest.approx(T16 + 14 * 3600 - 1200)
    assert c["GRADpump"]["look"][0] == "bought"
    # every file's sha256 in the manifest; the source pinned; the licence carried
    man = json.loads((root / "MANIFEST.json").read_text())
    for rel, f in man["files"].items():
        assert hashlib.sha256((root / rel).read_bytes()).hexdigest() == f["sha256"], rel
    assert man["source"]["revision"] == "testrev" and man["days"] == [D16]
    assert "MIT License" in (root / "README.md").read_text() and "streppy" in (root / "README.md").read_text()
    assert man["excluded"] == {"graduated in the 15 min before the cut": 1,
                               "on its curve and trading in the 2 h before the cut": 1}


def test_nothing_at_or_after_the_cut_and_no_coin_that_could_graduate_after_it(fresh):
    root = fresh["quant"]
    assert fd.last_ts(root) < CUT
    for sub in ("curve", "pools", "wallets"):
        got = {r[0] for r in sql(f"SELECT DISTINCT mint FROM read_parquet({files(root / sub)})")}
        assert not got & {"LATEpump", "ALIVpump"}, sub
    ex = dict(sql(f"SELECT mint, why FROM '{v2.q(root / 'meta' / 'excluded.parquet')}'"))
    assert set(ex) == {"LATEpump", "ALIVpump"}
    # the adapters themselves stop before the cut (the row at 00:00:00 is gone)
    assert sql(f"SELECT max(epoch(block_time)) FROM '{v2.q(fd.adapt_dir() / f'trade_{D16}.parquet')}'")[0][0] < CUT


def test_the_pool_swaps_are_the_old_datas_reading(fresh):
    root = fresh["quant"]
    g = fresh["grads"]["GRADpump"]
    pl = sql(f"""SELECT pool, is_buy, sol, tok, wallet, ts FROM '{v2.q(root / 'pools' / f'swap_{D16}.parquet')}'
                 WHERE mint = 'GRADpump' ORDER BY ts, slot, tx_index""")
    agent = [r for r in pl if r[4] == "agent"]
    assert len(agent) == 180 and all(r[2] == pytest.approx(0.6) for r in agent)       # user_quote_amount_in
    assert all(r[2] == pytest.approx(0.3) and not r[1] for r in pl if r[4] == "seller")  # user_quote_amount_out
    rev = [r for r in pl if r[0] == "REVPOOL"]
    assert [(r[1], round(r[2], 6)) for r in rev] == [(False, 0.2), (True, 0.1)]   # the WSOL-base pool: reversed
    over = [r for r in pl if r[4] == "over"]
    assert len(over) == 1 and over[0][1] and over[0][5] == pytest.approx(g)     # the overflow buy, the pool's first
    assert not any(r[4] in ("failed", "f") for r in pl)
    w = sql(f"SELECT count(*), count(DISTINCT wallet) FROM '{v2.q(root / 'wallets' / f'day_{D16}.parquet')}' "
            "WHERE mint = 'GRADpump'")[0]
    assert w[0] > 50 and w[1] == 6                     # u0-u4 and the twin trade of one transaction


def test_qlab_keeps_the_fresh_days_locked_and_reads_them_at_the_exam(fresh, monkeypatch, tmp_path):
    monkeypatch.setattr(qlab, "DATA", fresh["quant"])
    monkeypatch.setattr(qlab, "HOLDOUT_FROM", "2099-12-31")      # round 2's setting: every old day is discovery
    assert qlab.split_of("2026-10-06") == "discovery" and qlab.split_of(D16) == "holdout"
    assert qlab.days("discovery") == []
    for f in (lambda: qlab.days("all"), lambda: qlab.curve(D16), lambda: qlab.wallets([D16]),
              lambda: qlab.day_coins(D16), lambda: qlab.build_outcomes()):
        with pytest.raises(qlab.HoldoutLocked):
            f()
    monkeypatch.setenv("QLAB_FINAL_EXAM", "1")
    df = qlab.coins("all")
    assert set(df["mint"]) == {"GRADpump", "DEADpump"}
    assert not qlab.curve(D16, ["GRADpump"]).empty and not qlab.wallets([D16], ["DEADpump"]).empty
    assert len(qlab.pools(["GRADpump"])) >= 180
    got = qlab.build_outcomes(out_dir=tmp_path)
    assert got["holdout"] >= 1 and got["discovery"] == 0       # the fresh rows go to the locked file


def test_the_check_reads_two_builds_of_the_same_day_as_the_same(fresh, monkeypatch):
    root = fresh["quant"]
    monkeypatch.setattr(fd, "CHECK_DAY", D16)
    got = fd.compare(root, root / "curve", root / "pools", root / "wallets", root / "days" / f"day_{D16}.json.gz")
    assert got["same"] and got["coins"]["both"] == 2 and got["looks"]["same_decision"] == 2
    assert got["pool_swaps"]["matched"] == got["pool_swaps"]["old"] > 0


def test_a_download_must_be_the_datasets_own_bytes(tmp_path, monkeypatch):
    src = tmp_path / "a.bin"
    src.write_bytes(b"x" * 100)
    sha = hashlib.sha256(src.read_bytes()).hexdigest()
    dst = fd.fetch_file(src.as_uri(), 100, sha, tmp_path / "out" / "a.bin")
    assert dst.read_bytes() == src.read_bytes()
    monkeypatch.setattr(fd.time, "sleep", lambda s: None)
    with pytest.raises(RuntimeError, match="sha256"):
        fd.fetch_file(src.as_uri(), 100, "0" * 64, tmp_path / "out" / "b.bin")
    assert not (tmp_path / "out" / "b.bin").exists()


def test_the_push_goes_to_its_own_branch_never_main(fresh, tmp_path, capsys):
    bare = tmp_path / "data.git"
    subprocess.run(["git", "init", "-q", "--bare", str(bare)], check=True)
    assert fd.cmd_push(str(bare)) >= 1
    heads = subprocess.run(["git", "-C", str(bare), "for-each-ref", "--format=%(refname)"], capture_output=True,
                           text=True, check=True).stdout.split()
    assert heads == [f"refs/heads/{fd.BRANCH}"]


def test_combine_puts_both_packs_in_one_folder_and_changes_neither(fresh, tmp_path):
    old = tmp_path / "old"
    (old / "days").mkdir(parents=True)
    (old / "days" / "day_2026-10-06.json.gz").write_bytes(gzip.compress(b"[]"))
    (old / "costs.json").write_text("{}")
    (old / "MANIFEST.json").write_text("{}")
    dst = tmp_path / "both"
    assert fd.cmd_combine(old, fresh["quant"], dst) > 5
    assert (dst / "days" / "day_2026-10-06.json.gz").exists() and (dst / "days" / f"day_{D16}.json.gz").exists()
    assert (dst / "meta" / "fresh" / "MANIFEST.json").exists() and (dst / "MANIFEST.json").read_text() == "{}"
    assert not (dst / "costs.json").is_symlink()          # qlab rewrites it: a copy, so the old pack's stays
    (dst / "costs.json").write_text('{"x": 1}')
    assert (old / "costs.json").read_text() == "{}"


def test_replace_retries_a_windows_access_denied(tmp_path, monkeypatch):
    """Nov 21, the laptop: the pack stopped on "[WinError 5] Access is denied" replacing pack_stamps.json (an
    antivirus or the indexer holding the file just written). The replace now retries for a few seconds."""
    import history_backtest as hb

    real, calls = hb.os.replace, []

    def flaky(src, dst):
        calls.append(dst)
        if len(calls) < 3:
            raise PermissionError(5, "Access is denied")
        real(src, dst)
    monkeypatch.setattr(hb.os, "replace", flaky)
    monkeypatch.setattr(hb.time, "sleep", lambda s: None)
    dst = tmp_path / "pack_stamps.json"
    hb.write_whole(dst, b"{}")
    assert dst.read_bytes() == b"{}" and len(calls) == 3 and not (tmp_path / "pack_stamps.json.part").exists()

    def never(src, dst):
        raise PermissionError(5, "Access is denied")
    monkeypatch.setattr(hb.os, "replace", never)
    try:
        hb.write_whole(dst, b"x")
    except PermissionError:
        pass
    else:
        raise AssertionError("a file held for good still fails, after the retries")
