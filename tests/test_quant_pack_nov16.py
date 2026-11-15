"""Ideas #404 (Nov 16): research/quant_pack.py takes what history_v2 built from the laptop to the research repo:
the pack (re-encoded, every file under GitHub's limit), the push (a repo of its own, in commits of a bounded size)
and the wallets pass (each trigger coin's curve trades with the wallet)."""

import gzip
import json
import subprocess

import pytest

duckdb = pytest.importorskip("duckdb")

from .test_history_v2_nov14 import DAY, SWAP_FILE, fake_download, hb, load, out, v2, world  # noqa: E402,F401

qp = load("quant_pack")


@pytest.fixture
def built(tmp_path, out, monkeypatch):           # noqa: F811
    t0 = world(tmp_path)
    c = v2.con()
    v2.curve_day(c, DAY, [tmp_path / "trade_x.parquet"])
    c.close()
    fake_download(tmp_path, monkeypatch)
    v2.pools_one({"path": SWAP_FILE, "first": t0 - 3600, "last": t0 + 7200, "size": 1}, v2.graduated_triggers())
    v2.cmd_build([DAY])
    v2.write_json(v2.OUT / "coverage.json", [
        {"path": "x/y/trade/trade_20260929T120000.parquet", "topic": "trade", "size": 1,
         "first": hb.utc(DAY) - 86400, "last": hb.utc(DAY) + 2 * 86400}])
    return t0


def sql(q):
    return duckdb.connect().sql(q).fetchall()


def test_the_pack_holds_what_was_built_each_file_under_the_limit(built, out, monkeypatch, capsys):   # noqa: F811
    stamps = qp.cmd_pack()
    root = qp.quant_dir()
    assert (root / "days" / f"day_{DAY}.json.gz").read_bytes() == hb.raw_path(DAY).read_bytes()
    src = v2.OUT / "curve" / f"day_{DAY}.parquet"
    [curve] = stamps[f"curve/{src.name}"]["files"]
    assert sql(f"SELECT count(*) FROM '{v2.q(root / curve)}'") == sql(f"SELECT count(*) FROM '{v2.q(src)}'")
    assert json.loads((root / "MANIFEST.json").read_text())["files"][curve] == (root / curve).stat().st_size
    assert "Slink21" in (root / "README.md").read_text()
    # again: nothing made; a changed source is made again
    assert qp.cmd_pack() and "0 part(s) made now" in capsys.readouterr().out
    # a day over the limit is written in parts by coin, every row once
    whole = (root / curve).stat().st_size
    monkeypatch.setattr(qp, "MAX_FILE", 0.8 * whole)
    src.touch()
    stamps = qp.cmd_pack()
    parts = stamps[f"curve/{src.name}"]["files"]
    assert len(parts) > 1 and not (root / curve).exists()
    assert all((root / f).stat().st_size <= 0.8 * whole for f in parts)
    got = sql("SELECT count(*), count(DISTINCT mint) FROM read_parquet(["
              + ", ".join(f"'{v2.q(root / f)}'" for f in parts) + "])")
    assert got == sql(f"SELECT count(*), count(DISTINCT mint) FROM '{v2.q(src)}'")
    per = [{r[0] for r in sql(f"SELECT DISTINCT mint FROM '{v2.q(root / f)}'")} for f in parts]
    assert sum(len(s) for s in per) == len(set().union(*per))            # a coin in one part only


def test_the_push_goes_to_a_repo_of_its_own_in_bounded_commits(built, out, tmp_path, monkeypatch, capsys):  # noqa
    qp.cmd_pack()
    bare = tmp_path / "data.git"
    subprocess.run(["git", "init", "-q", "--bare", str(bare)], check=True)
    monkeypatch.setattr(qp, "BATCH", 20_000)
    n = qp.cmd_push(str(bare))
    assert n >= 2 and "Tell Claude it's pushed" in capsys.readouterr().out
    clone = tmp_path / "clone"
    subprocess.run(["git", "clone", "-q", "-b", "main", str(bare), str(clone)], check=True)
    assert gzip.decompress((clone / "days" / f"day_{DAY}.json.gz").read_bytes())
    assert (clone / "MANIFEST.json").exists()
    assert qp.cmd_push(str(bare)) == 0                                    # nothing new: nothing committed
    # a changed file (its status line starts with a space) goes up whole, the first name included
    (qp.quant_dir() / "MANIFEST.json").write_text('{"changed": true}')
    (qp.quant_dir() / "wallets").mkdir(exist_ok=True)
    (qp.quant_dir() / "wallets" / "day_x.parquet").write_bytes(b"x" * 10)
    assert qp.cmd_push(str(bare)) == 1
    subprocess.run(["git", "-C", str(clone), "pull", "-q"], check=True)
    assert "changed" in (clone / "MANIFEST.json").read_text() and (clone / "wallets" / "day_x.parquet").exists()


def test_the_data_repo_is_the_bots_origin_with_data_after_its_name(monkeypatch):
    for origin, want in [("https://github.com/Owner/ClaudeBot.git", "https://github.com/Owner/ClaudeBot-data.git"),
                         ("https://github.com/Owner/ClaudeBot", "https://github.com/Owner/ClaudeBot-data.git"),
                         ("git@github.com:Owner/ClaudeBot.git", "git@github.com:Owner/ClaudeBot-data.git")]:
        monkeypatch.setattr(qp, "git", lambda cwd, *a, o=origin, **k: o)
        assert qp.data_url(None) == want
    assert qp.data_url("file:///x") == "file:///x"
    assert qp.redact("https://user:secret@github.com/a/b.git") == "https://github.com/a/b.git"


def test_the_wallets_pass_keeps_each_trigger_coins_trades_with_the_wallet(built, out, monkeypatch):  # noqa: F811
    t0 = built
    assert qp.cmd_wallets() == 1
    stamps = qp.read_stamps()
    files = stamps[f"wallets/day_{DAY}"]["files"]
    rows = sql("SELECT mint, min(ts), max(ts), count(DISTINCT wallet), bool_or(done) FROM read_parquet(["
               + ", ".join(f"'{v2.q(qp.quant_dir() / f)}'" for f in files) + "]) GROUP BY mint ORDER BY mint")
    by = {r[0]: r[1:] for r in rows}
    # every coin with a trigger row, from its first trade in the window (20 min before its 62%) to 1 h after it
    assert set(by) == {"GRADpump", "DEADpump", "MAYHpump", "INSTpump", "SPIKpump", "FASTpump", "LATEpump", "RACEpump"}
    assert by["GRADpump"][0] == t0 - 1200 and by["GRADpump"][2:] == (1, True)
    assert by["DEADpump"][1] < t0 + 600 + qp.AFTER_TRIGGER_S
    assert qp.cmd_wallets() == 0                                          # made already
