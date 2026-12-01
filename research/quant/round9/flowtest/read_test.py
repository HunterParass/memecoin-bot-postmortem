"""Round 9, flowtest: the one read of six frozen order-flow skips on the bot's own buys since Oct 17 (PLAN_TEST.md).

Frozen Dec 1 2026, before any buy of its window was read. Every choice is in PLAN_TEST.md and in features.py (the six
candidates; its SHA-256 is checked below). In short:

- WHEN: not before READ_FROM (2027-01-30 00:00 UTC), and only once the lifetime record next to the journal
  (certify_tests.json) holds certification test 3's final verdict. Only with this folder's REGISTERED file, which
  nobody creates until the owner says yes.
- POPULATION: the certification's own buys (memebot/strategy/certify.eligible: the rule's buys the bot's look would
  make with a free account, daytime), entry day from WINDOW_FROM to WINDOW_TO (exclusive; test 3's end), closed with
  their final score (certify.final_result, points of a stake), the certification's void days left out
  (certify.void_days of test 3's ledger; without it, the void and its longest extension, Nov 21 - Dec 3).
- EACH CANDIDATE'S POOL: those buys with its readings recorded (features.evaluate's "rec").
- THE MEASURE: points a trigger = the kept buys' summed results over the pool's buys (a skipped buy counts 0).
- THE NULL: on each UTC day, a random skip of as many of the pool's buys as the candidate skipped that day (DRAWS
  draws, seed SEED). Lift = the candidate's points a trigger minus the null's mean; P = (1 + draws at least as good)
  / (1 + DRAWS).
- PASS: P < ALPHA (0.05 / 6) AND Holm-adjusted P < 0.05 over the six (implied by the first) AND the lift above 0 in at
  least WEEK_SHARE of the 7-day blocks from WINDOW_FROM with WEEK_MIN_BUYS+ pool buys and a skip (at least MIN_WEEKS of
  them) AND a skip share from SHARE_RANGE AND a pool of MIN_POOL+ buys.
- PRINTS only the verdict lines: per candidate its pool, skip share, lift, P, the weeks' signs and PASS/NO; never a
  mean result. The verdict goes to flowtest_verdict.json next to the journal (research/registry.py); later runs
  repeat it first.

  python research/quant/round9/flowtest/read_test.py --config config.yaml     # on the home PC, after the read date
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sqlite3
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "research"))
sys.path.insert(0, str(HERE))

import features as F  # noqa: E402
import registry  # noqa: E402

TEST = "FLOW"
VERDICT_FILE = "flowtest_verdict.json"
FEATURES_SHA256 = "680c0de940d8b376a26f06e8e82b9f9dea5908ce38d52cf6713d96eed86abd26"
DAY = 86400.0


def _utc(y: int, m: int, d: int) -> float:
    return datetime(y, m, d, tzinfo=timezone.utc).timestamp()


READ_FROM = _utc(2027, 1, 30)
WINDOW_FROM, WINDOW_TO = _utc(2026, 10, 17), _utc(2027, 1, 29)
CERT_TEST = 3
LIFETIME_FILE = "certify_tests.json"
FALLBACK_VOID = tuple(f"2026-11-{d}" for d in range(21, 31)) + ("2026-12-01", "2026-12-02", "2026-12-03")
DRAWS, SEED = 20000, 2027
ALPHA, FAMILY = 0.05 / 6, 0.05
WEEK_MIN_BUYS, WEEK_SHARE, MIN_WEEKS = 30, 0.75, 6
MIN_POOL = 500
SHARE_RANGE = (0.05, 0.50)
MEANING_PASS = ("worth a registered forward paper test of that skip (nothing changes in trading from this read "
                "alone; any change is the owner's call after test 3)")
MEANING_NONE = ("no order-flow skip beat a random skip: every buy keeps its score of 100 and this line of research "
                "stops")


def day_of(ts: float) -> str:
    return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%d")


def block_of(ts: float) -> int:
    """The 7-day block from WINDOW_FROM (0 = Oct 17-23)."""
    return int((ts - WINDOW_FROM) // (7 * DAY))


def sha256(path: Path) -> str:
    """The file's SHA-256 with Windows line endings read as "\\n" (git on the home PC checks files out with CRLF):
    the hash of the file as committed."""
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def refusal(now: float, registered: Path) -> str | None:
    """Why the read can't run yet (nothing about any buy is read before these pass), or None."""
    if now < READ_FROM:
        return (f"the read date is {day_of(READ_FROM)} or later, and only once certification test {CERT_TEST}'s "
                f"verdict is recorded: nothing is read before")
    if not registered.exists():
        return f"not registered ({registered} is missing; it is created only on the owner's yes)"
    if sha256(HERE / "features.py") != FEATURES_SHA256:
        return "features.py isn't the frozen one (its SHA-256 changed): nothing is read"
    return None


def test3_final(folder: Path) -> bool:
    """Certification test 3's final verdict is in the lifetime record next to the journal (or its backup). Only its
    presence is checked; nothing in it is read or shown."""
    for f in (folder / LIFETIME_FILE, (folder / LIFETIME_FILE).with_suffix(".bak")):
        try:
            tests = json.loads(f.read_text(encoding="utf-8")).get("tests")
        except (OSError, ValueError, AttributeError):
            continue
        if isinstance(tests, list) and any(isinstance(x, dict) and x.get("j") == CERT_TEST
                                           and isinstance(x.get("final"), dict) for x in tests):
            return True
    return False


def void_days(store) -> tuple[set[str], str]:
    """The certification's void days of test 3 (its archived ledger, or the running one while it is test 3's), read
    by the certification's own rule; the void with its longest extension if neither is there."""
    from memebot.strategy.certify import LEDGER_KEY
    from memebot.strategy.certify import void_days as cert_void

    for key in (f"{LEDGER_KEY}_{CERT_TEST}", LEDGER_KEY):
        led = store.kv_get(key)
        if isinstance(led, dict) and led.get("j") == CERT_TEST:
            return set(cert_void(led)), "the certification's"
    return set(FALLBACK_VOID), "Nov 21 - Dec 3 (test 3's ledger not found)"


def load(db: str, config: str | None) -> dict:
    """From a consistent copy of the journal: the window's buys as the certification counts them, each with its day,
    block, result and every candidate's reading."""
    from memebot.cli import boost_book
    from memebot.config import load_config
    from memebot.portfolio.store import Store
    from memebot.strategy.certify import eligible, final_result, scoring_pending

    cfg = load_config(config or str(ROOT / "config.yaml"))
    tmp = Path(tempfile.mkdtemp()) / "journal.db"
    src = sqlite3.connect(Path(db).resolve().as_uri() + "?mode=ro", uri=True)
    dst = sqlite3.connect(str(tmp))
    src.backup(dst)
    src.close()
    dst.close()
    try:
        store = Store(str(tmp))
        book = boost_book(cfg, store, api=None)
        void, how = void_days(store)
        rows, open_n, void_n = [], 0, 0
        for t in sorted(eligible(book, book.all_trades()), key=lambda t: t.entry_ts or t.ts):
            start = t.entry_ts or t.ts
            if not WINDOW_FROM <= start < WINDOW_TO:
                continue
            if day_of(start) in void:
                void_n += 1
                continue
            if not t.closed or t.exit_ts is None or scoring_pending(book, t):
                open_n += 1
                continue
            res = F.num(final_result(book, t))
            if res is None:
                open_n += 1
                continue
            f = dict(t.features or {})
            f["frac"] = t.frac
            read = F.evaluate(f, store.decision_path_get(t.mint), store.decision_raw_get(t.mint))
            rows.append({"day": day_of(start), "block": block_of(start), "res": res, "read": read})
        store.conn.close()
    finally:
        shutil.rmtree(tmp.parent, ignore_errors=True)
    return {"rows": rows, "open": open_n, "void_n": void_n, "void": sorted(void), "void_how": how}


def rank_skips(keys: list, blocks: np.ndarray, share: float, rng) -> np.ndarray:
    """The lowest `share` of each block by key (round(share x n) of them), ties at random."""
    out = np.zeros(len(keys), dtype=bool)
    tie = rng.random(len(keys))
    for b in np.unique(blocks):
        idx = np.flatnonzero(blocks == b)
        k = int(round(share * len(idx)))
        if k == 0:
            continue
        order = sorted(idx, key=lambda i: (keys[i][0], keys[i][1], tie[i]))
        out[order[:k]] = True
    return out


def judge(res: np.ndarray, days: np.ndarray, blocks: np.ndarray, skip: np.ndarray, rng) -> dict:
    """The candidate's skip against DRAWS random skips of the same count on each day: lift, P, the weeks' signs."""
    n = len(res)
    kept = float(res[~skip].sum())
    null_skipped = np.zeros(DRAWS)
    gap_day: dict[str, float] = {}
    for d in np.unique(days):
        idx = np.flatnonzero(days == d)
        k, m = int(skip[idx].sum()), len(idx)
        s = float(res[idx].sum())
        gap_day[d] = float(res[idx][~skip[idx]].sum()) - s * (m - k) / m   # exact: a random skip's expected kept sum
        if k == 0:
            continue
        if k == m:
            null_skipped += s
            continue
        pick = np.argpartition(rng.random((DRAWS, m)), k - 1, axis=1)[:, :k]
        null_skipped += res[idx][pick].sum(axis=1)
    null_kept = float(res.sum()) - null_skipped
    p = (1 + int(np.sum(null_kept >= kept - 1e-9))) / (1 + DRAWS)
    signs, pos, counted = [], 0, 0
    for b in range(block_of(WINDOW_TO - 1) + 1):
        sel = blocks == b
        if sel.sum() < WEEK_MIN_BUYS or not skip[sel].any():
            signs.append(".")
            continue
        g = sum(gap_day[d] for d in np.unique(days[sel]))
        counted += 1
        pos += g > 0
        signs.append("+" if g > 0 else "-")
    return {"n": n, "share": float(skip.mean()) if n else 0.0,
            "lift": (kept - float(null_kept.mean())) / n if n else 0.0,
            "p": p, "signs": "".join(signs), "pos": pos, "counted": counted}


def holm(ps: dict[str, float]) -> dict[str, float]:
    """Holm-adjusted P's over the family."""
    order = sorted(ps, key=lambda c: ps[c])
    out, run = {}, 0.0
    for i, c in enumerate(order):
        run = max(run, min(1.0, (len(order) - i) * ps[c]))
        out[c] = run
    return out


def run(rows: list[dict]) -> tuple[str, list[str], dict[str, str]]:
    """(the overall verdict, the lines to print, each candidate's call)."""
    out: dict[str, dict] = {}
    for ci, (name, _) in enumerate(F.CANDIDATES):
        pool = [r for r in rows if r["read"][name]["rec"]]
        if len(pool) < 2:
            out[name] = {"n": len(pool), "share": 0.0, "lift": 0.0, "p": 1.0, "signs": "", "pos": 0, "counted": 0}
            continue
        res = np.array([r["res"] for r in pool], dtype=float)
        days = np.array([r["day"] for r in pool])
        blocks = np.array([r["block"] for r in pool])
        if name in F.RANKED:
            skip = rank_skips([r["read"][name]["key"] for r in pool], blocks, F.RANKED[name],
                              np.random.default_rng([SEED, ci, 1]))
        else:
            skip = np.array([bool(r["read"][name]["skip"]) for r in pool])
        out[name] = judge(res, days, blocks, skip, np.random.default_rng([SEED, ci]))
    adj = holm({c: out[c]["p"] for c in out})
    lines, calls = [], {}
    for name, desc in F.CANDIDATES:
        o = out[name]
        why = []
        if o["n"] < MIN_POOL:
            why.append(f"under {MIN_POOL} buys")
        if not SHARE_RANGE[0] <= o["share"] <= SHARE_RANGE[1]:
            why.append("skip share out of range")
        if o["p"] >= ALPHA or adj[name] >= FAMILY:
            why.append("P")
        if o["counted"] < MIN_WEEKS or o["pos"] < WEEK_SHARE * o["counted"]:
            why.append("weeks")
        calls[name] = "PASS" if not why else "NO"
        lines.append(f"  {name} ({desc}): {o['n']} buys with the reading, skipped {o['share']:.0%}; lift "
                     f"{o['lift']:+.2f} points a trigger vs a random skip of the same size on the same days, P "
                     f"{o['p']:.5f} (needs < {ALPHA:.5f}), Holm {adj[name]:.5f}; weeks up {o['pos']} of "
                     f"{o['counted']} (needs {WEEK_SHARE:.0%}, {MIN_WEEKS}+): {o['signs']} -> "
                     + ("PASS" if not why else f"NO ({', '.join(why)})"))
    passed = [c for c in calls if calls[c] == "PASS"]
    verdict = f"{len(passed)} of {len(calls)} passed" + (f" ({', '.join(passed)})" if passed else "")
    lines.append(f"  FLOWTEST VERDICT: {verdict} -> " + (MEANING_PASS if passed else MEANING_NONE))
    return verdict, lines, calls


def main(argv: list[str] | None = None, now: float | None = None, registered: Path | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--db", help="the journal (default: config's storage.db_path)")
    ap.add_argument("--config", help="config.yaml (default: the repo's)")
    a = ap.parse_args(argv)
    why = refusal(time.time() if now is None else now, HERE / "REGISTERED" if registered is None else registered)
    if why:
        print(f"FLOWTEST NOT READ: {why}")
        return 1
    db = a.db
    if not db:
        from memebot.config import load_config
        try:
            db = load_config(str(registry.config_file(a.config, ROOT / "config.yaml"))).storage.db_path
        except registry.RegistryError as exc:
            print(f"FLOWTEST NOT READ: {exc}")
            return 1
    if not Path(db).exists():
        print(f"FLOWTEST NOT READ: no journal at {db}")
        return 1
    folder = Path(db).resolve().parent
    if not test3_final(folder):
        print(f"FLOWTEST NOT READ: certification test {CERT_TEST}'s verdict isn't recorded yet ({LIFETIME_FILE} "
              f"next to the journal): it reads after that")
        return 1
    record = folder / VERDICT_FILE
    try:
        with registry.lock(record):
            first = registry.first(record, TEST)
            if first:
                print(f"THE FLOWTEST VERDICT (first read, {first['run_utc']}, {first['buys']} buys): "
                      f"{first['verdict']}")
                print("The lines below are after the verdict: reported only.\n")
            d = load(db, a.config)
            verdict, lines, calls = run(d["rows"])
            window = f"entry days {day_of(WINDOW_FROM)} to {day_of(WINDOW_TO - 1)}"
            print(f"FLOWTEST (round 9), the bot's own daytime buys as the certification counts them, {window}: "
                  f"{len(d['rows'])} buys; left out: {d['void_n']} on void days ({d['void_how']}), {d['open']} "
                  f"without a final score")
            print("\n".join(lines))
            if first:
                print("  (after the verdict: not a decision)")
            else:
                registry.save(record, TEST, {"verdict": verdict, "calls": calls, "window": window,
                                             "buys": len(d["rows"]),
                                             "run_utc": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M")})
                print(f"  verdict written to {record}: later runs repeat it")
    except registry.RegistryError as exc:
        print(f"FLOWTEST NOT READ: {exc}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
