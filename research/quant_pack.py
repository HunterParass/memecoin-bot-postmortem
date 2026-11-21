"""Ideas #404 (Nov 16; the owner: "quant the fuck out of these memecoins", A after the old-history read): the
old-history backtest's data, from the laptop that built it to the cloud session, where the research agents work.

  python research\\quant_pack.py all --rate 0   # pack, push, wallets, push again; resumable (finished parts skipped)
  python research\\quant_pack.py pack           # what history_v2 built, re-encoded small (history_backtest/v2/quant/)
  python research\\quant_pack.py push           # that folder to the private repo <owner>/ClaudeBot-data on GitHub
  python research\\quant_pack.py wallets        # every curve trade of each trigger coin, with its wallet (~36 GB read)

Why a repo of its own: the bot fetches every branch of its own repo at each update check (a 15 s timeout), so gigabytes
on a branch there would stall the bot's updates. The owner makes the empty private repo on github.com first; the push
uses this PC's own git login (the one `git pull` uses), and nothing here reads or prints it.

What goes up (all made by history_v2.py from Slinky21/Pumpfun_v2_dataset, CC BY 4.0; README.md in the repo credits it):
- days/: history_backtest's day files as built (the coins, 1-minute and 1-second bars, the looks);
- curve/: each day's triggers ('c' rows) and their curve trades ('t' rows), sorted by coin and time;
- pools/: the PumpSwap swaps 0-15 min after each graduated trigger, with the trader;
- wallets/ (the `wallets` step): every curve trade of each trigger coin from its first trade in the data (up to 13 h
  before the day) to 1 h after its trigger, with the wallet, the tokens and the curve's state;
- meta/: the files' spans, the build stamps, the migrations.
Every file stays under GitHub's 100 MB limit (a bigger day is written in parts by coin) and each push under ~800 MB.

BLINDING: only what history_v2 built is packed (every day cut by history_backtest.window(); the data ends Oct 8), and
the wallets step reads only files whose last trade is before 2026-10-17 (history_v2.usable) and only inside each
day's window.
"""

from __future__ import annotations

import argparse
import math
import os
import re
import shutil
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "research"))

import history_backtest as hb  # noqa: E402
import history_v2 as hv2  # noqa: E402

from memebot.constants import PUMP_CURVE_K  # noqa: E402

PACK_V = 1          # bump when what `pack` writes changes: older parts are made again
WALLETS_V = 1
MAX_FILE = 90e6     # GitHub refuses files over 100 MB
BATCH = 800e6       # bytes a push (GitHub refuses a push over 2 GB)
AFTER_TRIGGER_S = 3600.0   # the wallets step keeps each coin's trades to 1 h after its trigger (the buy is within
                           # the 2 h wait, but 9 in 10 of the rule's buys come in the first minutes)
CREDIT = "Data provided by [Slink21]. Pumpfun Solana Dataset (2026)."


def quant_dir() -> Path:
    return hv2.OUT / "quant"


def q(p) -> str:
    return hv2.q(p)


# ---------------------------------------------------------------- pack


def stamp(path: Path) -> list:
    st = path.stat()
    return [st.st_size, st.st_mtime_ns]


def read_stamps() -> dict:
    return hv2.read_json(quant_dir() / "pack_stamps.json") or {}


def write_stamps(s: dict) -> None:
    hv2.write_json(quant_dir() / "pack_stamps.json", s)


def write_parts(c, select: str, order: str, base: Path) -> list[str]:
    """`select` as zstd parquet at base.parquet, or in parts by coin (base_p0.parquet, ...) when it would be over
    MAX_FILE. Returns the files written, relative to the quant folder."""
    base.parent.mkdir(parents=True, exist_ok=True)
    for old in list(base.parent.glob(base.name + ".parquet")) + list(base.parent.glob(base.name + "_p*.parquet")):
        old.unlink()
    tmp = base.parent / (base.name + ".part")
    opts = "FORMAT parquet, COMPRESSION zstd, COMPRESSION_LEVEL 9"
    c.sql(f"CREATE OR REPLACE TEMP TABLE wp AS {select}")       # read once, even when written in parts
    c.sql(f"COPY (SELECT * FROM wp ORDER BY {order}) TO '{q(tmp)}' ({opts})")
    size = tmp.stat().st_size
    if size <= MAX_FILE:
        dst = base.parent / (base.name + ".parquet")
        os.replace(tmp, dst)
        c.sql("DROP TABLE wp")
        return [dst.relative_to(quant_dir()).as_posix()]
    tmp.unlink()
    n = math.ceil(size / (0.7 * MAX_FILE))
    while True:
        parts = []
        for i in range(n):
            part = base.parent / f"{base.name}_p{i}.part"
            c.sql(f"COPY (SELECT * FROM wp WHERE hash(mint) % {n} = {i} ORDER BY {order}) TO '{q(part)}' ({opts})")
            parts.append(part)
        if max(p.stat().st_size for p in parts) <= MAX_FILE:
            break
        for p in parts:            # coins spread unevenly: twice the parts
            p.unlink()
        if n >= 256:
            raise RuntimeError(f"{base.name}: a single coin's rows are over {MAX_FILE / 1e6:.0f} MB")
        n *= 2
    out = []
    for part in parts:
        dst = part.with_suffix(".parquet")
        os.replace(part, dst)
        out.append(dst.relative_to(quant_dir()).as_posix())
    c.sql("DROP TABLE wp")
    return out


def pack_one(c, key: str, src: Path, make, stamps: dict) -> bool:
    """One source file into the pack, unless the pack already holds it as it is now. True when (re)made."""
    want = {"v": PACK_V, "src": stamp(src)}
    had = stamps.get(key)
    if had and had.get("v") == want["v"] and had.get("src") == want["src"] and all(
            (quant_dir() / f).exists() for f in had.get("files", [])):
        return False
    for f in (had or {}).get("files", []):
        (quant_dir() / f).unlink(missing_ok=True)
    stamps[key] = {**want, "files": make(c, src)}
    write_stamps(stamps)
    return True


def copy_file(dst_rel: str):
    def make(c, src: Path) -> list[str]:
        dst = quant_dir() / dst_rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        tmp = dst.parent / (dst.name + ".part")
        shutil.copyfile(src, tmp)
        os.replace(tmp, dst)
        return [dst_rel]
    return make


def curve_make(c, src: Path) -> list[str]:
    return write_parts(c, f"SELECT * FROM read_parquet('{q(src)}')", "mint, kind, ord NULLS FIRST, ts",
                       quant_dir() / "curve" / src.stem)


def pools_make(c, src: Path) -> list[str]:
    return write_parts(c, f"SELECT * FROM read_parquet('{q(src)}')", "mint, ts, slot, tx_index",
                       quant_dir() / "pools" / src.stem)


def cmd_pack() -> dict:
    root = quant_dir()
    root.mkdir(parents=True, exist_ok=True)
    stamps = read_stamps()
    c = hv2.con()
    made = 0
    days = sorted(hb.RAW.glob("day_*.json.gz"))
    for p in days:
        hb.window(p.name[4:14])            # a day file at or past the blind is refused here, before it's copied
        made += pack_one(c, "days/" + p.name, p, copy_file("days/" + p.name), stamps)
    for p in hv2.curve_days():
        hb.window(p.stem[4:])
        made += pack_one(c, "curve/" + p.name, p, curve_make, stamps)
    for p in sorted((hv2.OUT / "pools").glob("*.parquet")):
        made += pack_one(c, "pools/" + p.name, p, pools_make, stamps)
    for name in ("coverage.json", "grads.parquet", "graduated_triggers.parquet"):
        if (hv2.OUT / name).exists():
            made += pack_one(c, "meta/" + name, hv2.OUT / name, copy_file("meta/" + name), stamps)
    if (hb.RAW / "v2_stamps.json").exists():
        made += pack_one(c, "meta/v2_stamps.json", hb.RAW / "v2_stamps.json", copy_file("meta/v2_stamps.json"),
                         stamps)
    c.close()
    write_manifest(stamps)
    size = sum((root / f).stat().st_size for s in stamps.values() for f in s["files"] if (root / f).exists())
    print(f"pack: {len(days)} day files, {len(hv2.curve_days())} curve days, "
          f"{len(list((hv2.OUT / 'pools').glob('*.parquet')))} pool files; {made} part(s) made now; "
          f"{size / 1e6:,.0f} MB in all ({root})", flush=True)
    return stamps


def write_manifest(stamps: dict) -> None:
    root = quant_dir()
    files = sorted({f for s in stamps.values() for f in s["files"] if (root / f).exists()})
    man = {"pack_v": PACK_V, "wallets_v": WALLETS_V, "curve_v": hv2.CURVE_V, "build_v": hv2.BUILD_V,
           "code": code_commit(), "made": time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime()),
           "files": {f: (root / f).stat().st_size for f in files}}
    hv2.write_json(root / "MANIFEST.json", man)
    (root / "README.md").write_text(README, encoding="utf-8")
    (root / ".gitattributes").write_text("* -text\n", encoding="utf-8")


def code_commit() -> str:
    try:
        return subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True,
                              timeout=10).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return ""


README = f"""# memebot research data (old history, Aug 9 - Oct 8 2026)

{CREDIT} Licence: CC BY 4.0 (https://huggingface.co/datasets/Slinky21/Pumpfun_v2_dataset).

Made by research/quant_pack.py in the memebot repo from what research/history_v2.py built. Private research data;
the bot itself never reads this repo.

- days/day_*.json.gz: research/history_backtest.py's day files (load_days reads them).
- curve/day_*.parquet: kind 'c' a trigger coin (t60, px60, created, t85, g, k60, cfee60, seen_ts...), kind 't' its curve
  trades (ts, slot, tx_index, sol, is_buy, px, ord) from 15 min before its trigger to 245 min after its first 85%.
- pools/*.parquet: PumpSwap swaps 0-15 min after each graduated trigger (mint, ts, slot, tx_index, is_buy, sol, tok,
  wallet, pool).
- wallets/day_*.parquet: every curve trade of each trigger coin in the day's window up to 1 h after its trigger, with
  the wallet (mint, ts, slot, tx_index, ord, wallet, is_buy, sol, tok, px, done, k, cfee).
- meta/: the source files' spans (coverage.json), the build stamps, the migrations (grads.parquet).
- A name ending _p0, _p1, ... is one day in parts (split by coin to stay under GitHub's 100 MB a file).
"""


# ---------------------------------------------------------------- push


def git(cwd: Path, *args: str, timeout: float = 3600.0, strip: bool = True) -> str:
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0") if os.environ.get("QUANT_PACK_NO_PROMPT") else None
    r = subprocess.run(["git", "-c", "core.autocrlf=false", "-c", "core.safecrlf=false", *args], cwd=cwd,
                       capture_output=True, text=True, timeout=timeout, env=env)
    if r.returncode != 0:
        msg = (r.stderr or r.stdout).strip()
        raise RuntimeError(f"git {args[0]} failed: {msg[-600:]}")
    return r.stdout.strip() if strip else r.stdout


def data_url(given: str | None) -> str:
    """The data repo: --to, else this checkout's origin with -data after the repo's name."""
    if given:
        return given
    url = git(ROOT, "remote", "get-url", "origin")
    m = re.match(r"^(.*[/:])([^/:]+?)(\.git)?/*$", url)
    if not m:
        raise SystemExit("can't tell the data repo from this checkout's origin; give it with --to")
    return f"{m.group(1)}{m.group(2)}-data.git"


def cmd_push(to: str | None, branch: str = "main") -> int:
    """The quant folder as a git repo of its own, pushed in commits of at most BATCH bytes. Returns commits pushed.
    `branch`: research/fresh_data.py's one-shot days go to a branch of their own, never over main's old history."""
    root = quant_dir()
    if not (root / "MANIFEST.json").exists():
        raise SystemExit("nothing packed yet: run `pack` first")
    url = data_url(to)
    if not (root / ".git").exists():
        git(root, "init", "-q")
        git(root, "symbolic-ref", "HEAD", "refs/heads/main")
    ident = ["-c", "user.name=memebot quant pack", "-c", "user.email=quant-pack@localhost"]
    # what changed since the last commit, smallest first so the metadata goes up in the first push
    # unstripped: a modified file's entry starts with a space (" M MANIFEST.json"), and stripping it cut the
    # first letter of the first name (the laptop's second push, Nov 15: "pathspec 'ANIFEST.json'")
    status = git(root, "status", "--porcelain", "--untracked-files=all", "-z", strip=False)
    changed = sorted({e[3:] for e in status.split("\0") if len(e) > 3},
                     key=lambda f: ((root / f).stat().st_size if (root / f).exists() else 0, f))
    changed = [f for f in changed if not f.endswith(".part") and not f.startswith("cache/")]
    batches, cur, size = [], [], 0.0
    for f in changed:
        s = (root / f).stat().st_size if (root / f).exists() else 0
        if cur and size + s > BATCH:
            batches.append(cur)
            cur, size = [], 0.0
        cur.append(f)
        size += s
    if cur:
        batches.append(cur)
    pushed = 0
    for i, b in enumerate(batches):
        for j in range(0, len(b), 200):
            git(root, "add", "-A", "--", *b[j:j + 200])
        mb = sum((root / f).stat().st_size for f in b if (root / f).exists()) / 1e6
        git(root, *ident, "commit", "-q", "-m", f"quant pack: {len(b)} file(s), {mb:,.0f} MB")
        print(f"push {i + 1} of {len(batches)}: {len(b)} file(s), {mb:,.0f} MB ...", flush=True)
        push(root, url, branch)
        pushed += 1
    if not batches:
        push(root, url, branch)  # a stopped run's last commit that never went up
    print(f"pushed to {redact(url)} ({pushed} new commit(s)). Tell Claude it's pushed.", flush=True)
    return pushed


def push(root: Path, url: str, branch: str = "main") -> None:
    for i in range(4):
        try:
            # --force: the branch holds only this pack, and a fresh pack after a wipe starts a new history
            git(root, "push", "--force", "-q", url, f"HEAD:refs/heads/{branch}")
            return
        except RuntimeError as exc:
            text = str(exc)
            if "not found" in text.lower():
                raise SystemExit(f"GitHub has no repo at {redact(url)} (or this PC's login can't see it): make it "
                                 "on github.com first (private, empty), then run this again") from exc
            if i == 3:
                raise
            print(f"  push failed, trying again: {text[-200:]}", flush=True)
            time.sleep(2 ** (i + 2))


def redact(url: str) -> str:
    """A URL without any user:password@ part, for printing."""
    return re.sub(r"//[^/@]*@", "//", url)


# ---------------------------------------------------------------- wallets


def wallet_day(c, day: str, curve: Path, local: list[Path]) -> list[str]:
    lo, d0, d1, hi = hb.window(day)
    urls = ", ".join(f"'{q(p)}'" for p in local)
    px = "(virtual_sol_reserves / 1e9) / (virtual_token_reserves / 1e6)"
    c.sql(f"""CREATE OR REPLACE TEMP TABLE coins AS
              SELECT mint, ts AS t60, least(ts + {AFTER_TRIGGER_S}, {hi}) AS until FROM read_parquet('{q(curve)}')
              WHERE kind = 'c'""")
    select = f"""
        SELECT DISTINCT ON (signature, payload_hash) r.mint, epoch(r.block_time) AS ts, r.slot, r.tx_index,
               (CAST(epoch(r.block_time) - {lo} AS BIGINT) * 100000 + coalesce(r.slot, 0) % 100000) * 10000
                   + coalesce(r.tx_index, 0) AS ord,
               r.trade_user AS wallet, coalesce(r.is_buy, false) AS is_buy, r.sol_amount / 1e9 AS sol,
               r.token_amount / 1e6 AS tok, {px} AS px, coalesce(r.real_token_reserves = 0, false) AS done,
               (virtual_sol_reserves / 1e9) * (virtual_token_reserves / 1e6) / {PUMP_CURVE_K!r} AS k,
               r.creator_fee_basis_points AS cfee, {WALLETS_V} AS v
        FROM read_parquet([{urls}]) r JOIN coins c USING (mint)
        WHERE r.block_time >= to_timestamp({lo}) AND r.block_time < to_timestamp({hi})
          AND r.block_time < to_timestamp({hb.BLIND_FROM}) AND epoch(r.block_time) < c.until
          AND r.virtual_token_reserves > 0 AND r.sol_amount > 0 AND r.token_amount > 0"""
    return write_parts(c, select, "mint, ord, ts", quant_dir() / "wallets" / f"day_{day}")


def cmd_wallets() -> int:
    trade = hv2.files("trade")
    stamps = read_stamps()
    plan = []
    for p in hv2.curve_days():
        day = p.stem[4:]
        key = f"wallets/day_{day}"
        want = {"v": WALLETS_V, "src": stamp(p)}
        had = stamps.get(key)
        if had and had.get("v") == want["v"] and had.get("src") == want["src"] and all(
                (quant_dir() / f).exists() for f in had.get("files", [])):
            continue
        lo, _, _, hi = hb.window(day)
        need, why = hv2.covered(trade, lo, hi)
        if why:
            print(f"{day}: wallets skipped: {why}", flush=True)
            continue
        plan.append((day, p, need, key, want))
    have: dict[str, Path] = {}
    pool = ThreadPoolExecutor(2)
    done = 0
    try:
        for i, (day, p, need, key, want) in enumerate(plan):
            ahead = {f["path"]: f for _, _, n, _, _ in plan[i:i + 2] for f in n}
            futs = {path: pool.submit(hv2.download, f) for path, f in ahead.items() if path not in have}
            for path, fut in futs.items():
                have[path] = fut.result()
            t0 = time.time()
            c = hv2.con()
            for f in stamps.get(key, {}).get("files", []):
                (quant_dir() / f).unlink(missing_ok=True)
            files = wallet_day(c, day, p, [have[f["path"]] for f in need])
            n = c.sql("SELECT count(*), count(DISTINCT wallet) FROM read_parquet(["
                      + ", ".join(f"'{q(quant_dir() / f)}'" for f in files) + "])").fetchall()[0]
            c.close()
            stamps[key] = {**want, "files": files}
            write_stamps(stamps)
            done += 1
            print(f"{day}: wallets {n[0]:,} trades by {n[1]:,} wallets ({time.time() - t0:.0f} s)", flush=True)
            later = {f["path"] for _, _, nn, _, _ in plan[i + 1:] for f in nn}
            for path in [x for x in have if x not in later]:
                have.pop(path).unlink(missing_ok=True)
    finally:
        pool.shutdown(wait=True, cancel_futures=True)
        hv2.clear_cache()
    write_manifest(stamps)
    return done


# ---------------------------------------------------------------- main


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("cmd", choices=["pack", "push", "wallets", "all"])
    ap.add_argument("--to", help="the data repo's git URL (default: this checkout's origin with -data)")
    ap.add_argument("--rate", type=float, default=None,
                    help="wallets: MB/s a download (default history_v2's 15; 0 = no cap)")
    ap.add_argument("--threads", type=int, default=4, help="DuckDB's cores (default 4)")
    ap.add_argument("--memory", type=float, default=None, help="DuckDB's GB (default history_v2's 4)")
    a = ap.parse_args(argv)
    hv2.THREADS = a.threads
    if a.memory:
        hv2.MEMORY_GB = a.memory
    if a.rate is not None:
        hv2.RATE_MB = a.rate
    if a.cmd in ("pack", "all"):
        cmd_pack()
    if a.cmd in ("push", "all"):
        cmd_push(a.to)
    if a.cmd in ("wallets", "all"):
        n = cmd_wallets()
        print(f"wallets: {n} day(s) made now", flush=True)
        if a.cmd == "all":
            cmd_push(a.to)
    return 0


if __name__ == "__main__":
    sys.exit(main())
