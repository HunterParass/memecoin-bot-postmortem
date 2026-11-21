"""Round 3's one-shot scorer (PLAN.md here, "How it would be used: one pre-registered test, scored once"): today's
rule and the frozen candidates on the fresh days (Oct 7 - 16 2026), no refit, scored once.

What it does, in order:
1. Checks every plug-in's frozen file against the SHA-256 it was frozen with (each plug-in carries its own).
2. On a fresh day (from qlab.FRESH_FROM, 2026-10-07): refuses unless QLAB_FINAL_EXAM=1 is set AND TEST.md (next to
   this file) records the same candidates and the same SHA-256 of every file it is about to use (the frozen files,
   the feature and scoring code, the data folder's MANIFESTs), and the fresh pack's files match its MANIFEST.
3. Builds the rule's outcomes the usual way (qlab.build_outcomes, then the look prices: the paper system's own
   replay at the audited costs). A fresh run builds them on every day; a dry run on old days reuses the data
   folder's unless asked (--rebuild-outcomes).
4. Computes the candidates' features causally from the old + fresh days with the research's own code
   (round2/nevergrad/ng_feats.wallet_feats and ng_x2.lookup), the fixed registry ways (each row's R from its own
   trigger day, the looks keyed by (mint, day): round2/audit/fix_reg.py and fix_tape.py), the farmers from the pool
   swaps on block times (qlab.pools(clock="chain")), and applies each frozen candidate with no refit:
   - A: candidate.json's sudden-death score (w_ and x_ features), skip above its frozen threshold;
   - B: A, or the farmers hold more than candidate.json's frozen farm_threshold;
   - (e): sd300_model.json's score (x_ from the last 300 trades), skip above the 70th percentile of today's rule's
     buys' scores in the 7 days before (the run's earlier days, the old ones included).
5. Scores: today's rule as the base (mean a buy, day-resampled 90% interval, no pass line); for each filter the
   lift (kept mean minus all buys' mean) on ret and ret_look, P from 10,000 within-day same-share shuffles (seed 7),
   the day-resampled interval (2,000, seed 7), the lift without the top 1%, the kept mean, the skip share. A
   filter HOLDS when P < 0.05 / k on ret, the lift without the top 1% > 0, and the lift on ret_look has the same
   sign. k = 7: the seven registered candidates (the owner's yes, Nov 21: round 1's four finalists beside A, B and
   (e)). Oct 9 - 16 alone is reported beside it (after pump.fun's Oct 8 change), not judged.
6. Round 1's four frozen finalists as stand-alone rules (the exact entries exam.py scored), each in a process of its
   own, read the way exam.py did: their own mean a trade, the day bootstrap's P(mean <= 0) (2,000, seed 7), without
   the top 1%, median, weeks and days up. A rule HOLDS when P(mean <= 0) < 0.05 / k and its mean without the top 1% is
   above zero; Oct 9 - 16 alone and the +3% goal are reported beside it.
7. Writes one results JSON and prints a short plain report.

  python score_fresh.py --list                                  # the seven plug-ins, their frozen files and hashes
  python score_fresh.py --hashes --data DIR                     # the block to paste into TEST.md
  QLAB_FINAL_EXAM=1 python score_fresh.py --data DIR            # THE ONE RUN (the lead session, after TEST.md)
  python score_fresh.py --data DIR --days 2026-09-22..2026-10-06   # a dry run on old days (plumbing only)
  python score_fresh.py --data DIR --days ... --candidates A,B,e   # a dry run of some of them (k stays 7)

It sets QLAB_DATA and QLAB_HOLDOUT_FROM itself (2026-10-07 for a fresh run, 2099-12-31 for a dry run). Never on or
after 2026-10-17 (the blind).
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import math
import os
import re
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
QUANT = ROOT / "research" / "quant"
NG = QUANT / "round2" / "nevergrad"
TEST_MD = HERE / "TEST.md"

FRESH_FROM = "2026-10-07"      # qlab.FRESH_FROM (checked when qlab loads)
BLIND_DAY = "2026-10-17"       # the blind: no day on or after it, ever
DEFAULT_DAYS = "2026-10-07..2026-10-16"
ALSO_DAYS = "2026-10-09..2026-10-16"     # after pump.fun's Oct 8 change: reported beside, not judged
SHUFFLES, BOOT, SEED, ALPHA, GOAL = 10_000, 2000, 7, 0.05, 3.0
LOOKBACK_S = 7 * 86400.0       # the registries' and the farmers' 7 days; (e)'s rolling cut
LAG_S = 1.0                    # features see trades up to D - 1 s (and registry rows with R < D - 1 s)
N_TAPE = 300                   # (e): the coin's last 300 curve trades
NOGRAD_S = 4 * 3600.0          # a registry coin with no graduation is public as dead at its trigger + 4 h
FARM_WIN_S = 330.0             # B's farmers: a pool sale in g..g + 330 s, the coin's biggest pool buyer left out
Q_E = 0.70                     # (e): the 70th percentile of the previous 7 days' scores
CREATOR_X = ("x_cr_n", "x_cr_grad", "x_cr_seen", "x_cr_pnl", "x_serialcr_held", "x_serialcr_n")   # (e) has none

CANDIDATE = "research/quant/round2/nevergrad/candidate.json"
SD300_MODEL = "research/quant/round2/sd300_model.json"


@dataclass(frozen=True)
class Plugin:
    name: str
    kind: str                            # "filter": skips some of today's buys; "rule": a stand-alone rule
    title: str
    files: tuple                         # ((repository path, the SHA-256 it was frozen with), ...)
    registered: bool = True              # one of the test's k (all seven since the owner's yes, Nov 21)
    agent: str = ""                      # a rule: its folder under research/quant and its key in FINALISTS (the
    finalist: str = ""                   # exact entry exam.py scored)


PLUGINS = {p.name: p for p in (
    Plugin("A", "filter", "r2-nevergrad's sudden-death score (w_ and x_ features, every trigger coin's registry), "
           "skip above its frozen threshold",
           ((CANDIDATE, "89add0886b78f25adac4414feccbf08aab1949bd9b78cabd5e68da2887708b6c"),)),
    Plugin("B", "filter", "A, or the farmers hold more than B's frozen share (candidate.json's combined_rule_B)",
           ((CANDIDATE, "89add0886b78f25adac4414feccbf08aab1949bd9b78cabd5e68da2887708b6c"),)),
    Plugin("e", "filter", "SD300's frozen free-plan score (x_ from the last 300 trades before each look), skip above "
           "the 70th percentile of the previous 7 days' rule buys' scores",
           ((SD300_MODEL, "8b3dd3dac80f952175f964b543cb43b6ac6ec5e1b241712fd8d67ed6546773dd"),)),
    Plugin("late_poll99", "rule", "auditor's late_poll99_tp17_day (the 5-s look at 99%, take-profit 1.7, daytime)",
           (("research/quant/auditor/finalists.py",
             "5fb613f9bdc65908ba78f72c01a7fca7d38824653281f05dba440bb19a263e15"),
            ("research/quant/auditor/aud_late.py",
             "8e8c1a24fcc18611258d11af550f0a94a0d4a0fab03273ff9b0c9cf2eb31a961")),
           agent="auditor", finalist="late_poll99_tp17_day"),
    Plugin("wild_early_gbm", "rule", "strat-wild's wild_early_gbm (a model 120 s after the scanner first sees a coin)",
           (("research/quant/strat-wild/finalists.py",
             "129c62847ebced03bdc535ff91c1a2149da611606927f07b07d355ae1a2cb288"),
            ("research/quant/strat-wild/wild.py",
             "2a6755cd4cd2cb30c5acfe153ab12319dbc6a57e03fdf5771cd100147daea8ce"),
            ("research/quant/strat-wild/models/early_look_gbm.json",
             "e437692ec3ecc9c7f6ebb87e9ed95735c078eaebb31f7c76343453e05616bdc7"),
            ("research/quant/strat-wild/models/early_look_gbm.txt",
             "6e5efb3e05c9117a7054d48f8903c1deb404ae6e9a5836e2ba5376367b67b2eb")),
           agent="strat-wild", finalist="wild_early_gbm"),
    Plugin("instant_pool_pos", "rule", "skipped-coins' instant_pool_pos (instant graduates bought in the pool)",
           (("research/quant/skipped-coins/finalists.py",
             "7a59a9fb768e5760c6634c56a30de326d2d72dc7168d9ff56b329da2df97ab0d"),
            ("research/quant/skipped-coins/model_meta.json",
             "35045946eb2cf7f6c06ddd46a86ddf4203ba3c891764d0e19cf1bbc865e7d83a"),
            ("research/quant/skipped-coins/model_t30.txt",
             "4bce79025b695f286f6802ce75e2c666bbeab96d5469af66c95a4a5f6ab2390c")),
           agent="skipped-coins", finalist="instant_pool_pos"),
    Plugin("pool_scalp23", "rule", "pool-lp's drained-pool scalp (x<=23, 3 s early)",
           (("research/quant/pool-lp/finalists.py",
             "0b0dbb4a9c83947e885353ebaa88e0b07b81370ccaa03a77e63086261cd06d66"),
            ("research/quant/pool-lp/mm.py", "815b345b1acca217fc8e0b42990c79675833442c24e54ec1f3938f0b02bd7513"),
            ("research/quant/pool-lp/poolmodel.py",
             "9d6ca1a8eee5b43740f2fbfa038a576fdd42ff4c3d48d76ec5c79c065d7210a3"),
            ("research/quant/pool-lp/strategies.py",
             "7ffde8cff0c09323dee5ef55b50c29b8536c1f49ae652b23e005c45bb9f108e0"),
            ("research/quant/pool-lp/extract.py",
             "d7dc37d3fe3f0c9b093bae2933906ca00d7a2fc4af8a492786b540743af18fbe")),
           agent="pool-lp", finalist="drained-pool scalp (x<=23, 3 s early)"),
)}
REGISTERED = tuple(n for n, p in PLUGINS.items() if p.registered)
K = len(REGISTERED)                      # the test's k: 0.05 / 7 for every candidate, whichever a run scores
# the code the scores depend on: recorded in TEST.md and checked with the frozen files (the rules add exam.py)
CODE = ("research/quant/round3/fresh-data/score_fresh.py", "research/quant/qlab.py", "research/history_backtest.py",
        "research/quant/round2/nevergrad/ng_feats.py", "research/quant/round2/nevergrad/ng_x2.py",
        "memebot/strategy/sd300.py")
CODE_RULES = ("research/quant/exam.py",)
MANIFESTS = ("MANIFEST.json", "meta/fresh/MANIFEST.json")      # the old pack's, the fresh pack's (combine's layout)


class Refused(RuntimeError):
    """The run is refused: nothing was scored."""


# ---------------------------------------------------------------------------------------------- hashes and the gate

TEXT = {".py", ".json", ".md", ".txt", ".csv"}


def sha256(path: Path) -> str:
    """A file's SHA-256; a text file's with Windows line ends folded to "\\n" (a checkout that converted them is the
    same file), as memebot.strategy.sd300.model_sha256 takes the model's."""
    path = Path(path)
    if path.suffix in TEXT and path.stat().st_size < 64 << 20:
        return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    return sha256_raw(path)


def sha256_raw(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def frozen_check(names, root: Path = ROOT) -> dict:
    """Each plug-in's frozen files against the hashes it carries: {path: sha256}. Raises Refused on a change."""
    out, bad = {}, []
    for n in names:
        for rel, want in PLUGINS[n].files:
            p = root / rel
            if not p.exists():
                bad.append(f"{n}: {rel} is missing")
                continue
            got = sha256(p)
            out[rel] = got
            if want and got != want:
                bad.append(f"{n}: {rel} is {got[:12]}..., frozen as {want[:12]}...")
    if bad:
        raise Refused("a frozen file changed (the candidates are frozen; restore it from git):\n  " + "\n  ".join(bad))
    return out


def needed_hashes(names, data: Path | None, root: Path = ROOT) -> dict:
    """Every file a run of these plug-ins uses, with its SHA-256: the frozen files, the code, the data's MANIFESTs
    ('data:' + its path in the data folder)."""
    out = {}
    for n in names:
        for rel, _ in PLUGINS[n].files:
            out[rel] = sha256(root / rel)
    for rel in CODE + (CODE_RULES if any(PLUGINS[n].kind == "rule" for n in names) else ()):
        out[rel] = sha256(root / rel)
    if data is not None:
        for rel in MANIFESTS:
            if (data / rel).exists():
                out["data:" + rel] = sha256(data / rel)
    return out


def git_commit(root: Path = ROOT) -> str:
    try:
        r = subprocess.run(["git", "-C", str(root), "rev-parse", "HEAD"], capture_output=True, text=True, timeout=20)
        return r.stdout.strip() or "unknown"
    except (OSError, subprocess.SubprocessError):
        return "unknown"


def hashes_block(names, data: Path | None, root: Path = ROOT) -> str:
    h = needed_hashes(names, data, root)
    lines = ["```", f"candidates: {' '.join(names)}", f"k: {K}",
             f"commit: {git_commit(root)}   (for the record; not checked)"]
    lines += [f"{v}  {k}" for k, v in h.items()]
    lines.append("```")
    return "\n".join(lines)


HASH_LINE = re.compile(r"^\s*(?:[-*]\s*)?`?([0-9a-f]{64})`?\s+`?([^\s`]+)`?\s*$")
CAND_LINE = re.compile(r"^\s*(?:[-*]\s*)?candidates:\s*(.+?)\s*$", re.I)
K_LINE = re.compile(r"^\s*(?:[-*]\s*)?k:\s*(\d+)\s*$", re.I)


def parse_test_md(text: str) -> tuple[list[str] | None, dict]:
    """TEST.md's registered candidates and recorded hashes ("<sha256>  <path>" lines, as --hashes prints them)."""
    cands, hashes = None, {}
    for line in text.splitlines():
        m = HASH_LINE.match(line)
        if m:
            hashes[m.group(2)] = m.group(1)
            continue
        m = CAND_LINE.match(line)
        if m and cands is None:
            cands = m.group(1).replace(",", " ").split()
    return cands, hashes


def check_pack(data: Path) -> list[str]:
    """The data folder against its MANIFESTs: the fresh pack's files by SHA-256 (combine puts its meta and README
    under meta/fresh/), the old pack's by size. Problems, or []."""
    bad = []
    fm = data / "meta" / "fresh" / "MANIFEST.json"
    if fm.exists():
        man = json.loads(fm.read_text())
        for rel, info in man.get("files", {}).items():
            top = rel.split("/")[0]
            here = data / rel if top in ("days", "curve", "pools", "wallets") else \
                data / "meta" / "fresh" / ("/".join(rel.split("/")[1:]) if top == "meta" else rel)
            if not here.exists():
                bad.append(f"{rel}: missing")
            elif here.stat().st_size != info.get("size") or sha256_raw(here) != info.get("sha256"):
                bad.append(f"{rel}: not the file the fresh MANIFEST lists")
    om = data / "MANIFEST.json"
    if om.exists():
        for rel, size in json.loads(om.read_text()).get("files", {}).items():
            p = data / rel
            if not p.exists():
                bad.append(f"{rel}: missing")
            elif isinstance(size, int) and p.stat().st_size != size:
                bad.append(f"{rel}: not the size the old MANIFEST lists")
    return bad


def gate(names, data: Path, test_md: Path = TEST_MD, env=None, root: Path = ROOT) -> dict:
    """The one fresh run's lock: QLAB_FINAL_EXAM=1, and TEST.md registering these candidates with the same hashes
    of every file used (the frozen files, the code, both MANIFESTs), and the fresh pack as its MANIFEST lists it.
    Returns the hashes checked; raises Refused (nothing read)."""
    env = os.environ if env is None else env
    if env.get("QLAB_FINAL_EXAM") != "1":
        raise Refused("a fresh day needs QLAB_FINAL_EXAM=1 (the lead session's one run, after TEST.md)")
    if not test_md.exists():
        raise Refused(f"no {test_md.name} next to this file: the test must be registered before any fresh day is "
                      "read (print the hashes to record with --hashes)")
    text = test_md.read_text(encoding="utf-8")
    cands, rec = parse_test_md(text)
    if cands is None or sorted(cands) != sorted(names) or sorted(names) != sorted(REGISTERED):
        raise Refused(f"{test_md.name} registers the candidates {cands}, this run has {list(names)}, the test has "
                      f"{list(REGISTERED)}: the one run scores every registered candidate (k fixed before the run)")
    ks = [int(m.group(1)) for m in map(K_LINE.match, text.splitlines()) if m]
    if ks != [K]:
        raise Refused(f"{test_md.name} records k {ks or 'nowhere'}; the test's k is {K}")
    if not (data / MANIFESTS[1]).exists():
        raise Refused(f"no fresh pack MANIFEST in {data} ({MANIFESTS[1]}): make the folder with fresh_data.py combine")
    need = needed_hashes(names, data, root)
    bad = [f"{k}: {v[:12]}... here, {rec[k][:12] + '...' if k in rec else 'not recorded'} in {test_md.name}"
           for k, v in need.items() if rec.get(k) != v]
    if bad:
        raise Refused(f"{test_md.name}'s hashes don't match what this run would use:\n  " + "\n  ".join(bad))
    probs = check_pack(data)
    if probs:
        raise Refused("the data folder isn't the pack its MANIFESTs describe:\n  " + "\n  ".join(probs[:20]))
    return need


# ---------------------------------------------------------------------------------------------- days and the lab


def day_list(spec: str) -> list[str]:
    """'2026-10-07..2026-10-16' (or 'a:b'), 'a,b,c' or one day."""
    spec = spec.strip()
    for sep in ("..", ":"):
        if sep in spec:
            a, b = (date.fromisoformat(x.strip()) for x in spec.split(sep, 1))
            return [(a + timedelta(n)).isoformat() for n in range((b - a).days + 1)]
    return [date.fromisoformat(x.strip()).isoformat() for x in spec.split(",") if x.strip()]


def open_lab(data: Path, fresh: bool, threads: int = 2):
    """qlab on this data folder: QLAB_DATA and QLAB_HOLDOUT_FROM set first (qlab reads them when it loads)."""
    os.environ["QLAB_DATA"] = str(data)
    os.environ["QLAB_HOLDOUT_FROM"] = FRESH_FROM if fresh else "2099-12-31"
    for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
        os.environ[k] = str(threads)
    for p in (NG, QUANT, ROOT):
        if str(p) not in sys.path:
            sys.path.insert(0, str(p))
    import qlab

    if Path(qlab.DATA).resolve() != Path(data).resolve() or qlab.HOLDOUT_FROM != os.environ["QLAB_HOLDOUT_FROM"]:
        raise Refused("qlab was loaded before this run set its data folder: run score_fresh.py as a script")
    if qlab.FRESH_FROM != FRESH_FROM:
        raise Refused(f"qlab locks the fresh days from {qlab.FRESH_FROM}, this file says {FRESH_FROM}")
    return qlab


def ensure_outcomes(lab, fresh: bool, rebuild: bool, log=print) -> dict:
    """The rule's outcomes the usual way: build_outcomes (the paper system's replay at the audited costs), then the
    look prices. A fresh run builds them on every day (the fresh days have none yet)."""
    import pandas as pd

    t = time.time()
    if fresh:
        before = lab.DATA / "outcomes_discovery.parquet"
        old = pd.read_parquet(before) if before.exists() else None
        log("building the rule's outcomes on every day (the paper system's replay)...")
        out = lab.build_outcomes(which="all")
        n = lab.build_look_prices("all")
        res = {"built": "all", "outcomes": out, "look_prices": n, "seconds": round(time.time() - t)}
        if old is not None:      # the old days' rows, replayed again with the fresh days after them
            new = pd.read_parquet(before)
            k = ["mint", "day", "eligible", "ret"]
            m = old[k].merge(new[k], on=["mint", "day"], how="outer", suffixes=("_0", "_1"), indicator=True)
            same = (m["_merge"] == "both") & (m["eligible_0"] == m["eligible_1"]) & \
                ((m["ret_0"] - m["ret_1"]).abs() < 1e-9)
            res["old_days_rows_changed"] = int((~same).sum())
        return res
    have = all((lab.DATA / f).exists() for f in ("outcomes_discovery.parquet", "look_prices_discovery.parquet"))
    if have and not rebuild:
        return {"built": False, "note": "the data folder's outcomes_discovery / look_prices_discovery were used"}
    log("building the rule's outcomes on the old days (the paper system's replay)...")
    out = lab.build_outcomes(which="discovery")
    n = lab.build_look_prices("discovery")
    return {"built": "discovery", "outcomes": out, "look_prices": n, "seconds": round(time.time() - t)}


# ---------------------------------------------------------------------------------------------- the decisions


def day_file_looks(lab, days: list[str]) -> tuple[dict, list]:
    """Each day file's looks, keyed by (mint, day) (the audit's A4 fix: never a later day's look):
    - last: (mint, day) -> [verdict, time], the day file's last look of the coin, as qlab's coins() reads one day;
    - reg: (mint, day, look time) of the looks that said "bought", the day's first (fix_tape.day_looks)."""
    last, reg = {}, []
    for d in lab.guard(days):
        first = set()
        for r in json.loads(gzip.decompress((lab.DATA / "days" / f"day_{d}.json.gz").read_bytes())):
            if r["kind"] != "c" or not r.get("look"):
                continue
            last[(r["mint"], d)] = r["look"]
            if r["look"][0] == "bought" and r["look"][1] is not None and r["mint"] not in first:
                first.add(r["mint"])
                reg.append((r["mint"], d, float(r["look"][1])))
    return last, reg


def decisions(lab, days: list[str], looks: dict):
    """qlab's coins() rows of these days (the rule's outcome on each buy's own trigger row) with the bot's look keyed
    by (mint, day) and the decision time D recomputed from it (the earlier of the look and the priced entry less the
    fill's 2 s). Returns (frame, how many eligible buys' D moved against qlab's mint-keyed look)."""
    import pandas as pd

    df = lab._coins(lab.guard(days))
    if df.empty:
        return df, 0
    old = pd.to_numeric(df["decision_ts"], errors="coerce")
    lk = [looks.get((m, d)) for m, d in zip(df["mint"], df["day"])]
    df["look"] = [x[0] if x else None for x in lk]
    df["look_ts"] = [x[1] if x else None for x in lk]
    lt = pd.to_numeric(df["look_ts"], errors="coerce")
    df["decision_ts"] = pd.concat([lt, df["entry_ts"] - lab.LATENCY_S], axis=1).min(axis=1)
    df["D"] = df["decision_ts"].where(df["entry_ts"].notna(), lt)
    el = df["eligible"].astype(bool)
    moved = int((((old - df["decision_ts"]).abs() > 1e-6) | (old.isna() != df["decision_ts"].isna()))[el].sum())
    return df, moved


def triggers(lab, days: list[str], c):
    """Every trigger row of these days (mint, day, t60, g), sorted by t60, as coins() has them (no day file read)."""
    import pandas as pd

    fs = lab._files("curve", lab.guard(days))
    if not fs:
        return pd.DataFrame({"mint": [], "day": [], "t60": [], "g": []})
    src = ", ".join(f"'{lab.q(f)}'" for f in fs)
    co = c.sql(f"SELECT mint, ts AS t60, g FROM read_parquet([{src}]) WHERE kind = 'c'").df()
    co["day"] = [lab.day_of(t) for t in co["t60"]]
    return co[co["day"].isin(days)].sort_values("t60", kind="stable").reset_index(drop=True)


# ---------------------------------------------------------------------------------------------- the registries


class Reg:
    """A registry in the shape ng_x2.lookup reads (round2/audit/fix_reg.Reg's arrays): rows sorted by wallet hash."""

    def __init__(self, wh, mc, R, grad, pnl, sold, cr):
        import numpy as np

        self.wh, self.mc = np.asarray(wh, np.int64), np.asarray(mc, np.int32)
        self.R, self.grad = np.asarray(R, float), np.asarray(grad, np.int8)
        pnl = np.asarray(pnl, np.float32)
        self.lp = np.log(np.clip(np.nan_to_num(pnl, nan=1.0), 0.05, 20.0))
        self.haspnl = ~np.isnan(pnl)
        self.sold = np.nan_to_num(np.asarray(sold, np.float32), nan=0.0)
        self.cr = np.asarray(cr, bool)

    def __len__(self):
        return len(self.wh)


def _hash(wallets):
    import numpy as np
    import pandas as pd

    return pd.util.hash_array(np.asarray(wallets, dtype=object)).view(np.int64)


def _finish(r, names, R, grad, cr, G: float):
    """Rows (wallet hash `wh`, coin code `mc` into `names`, sums) -> (Reg, mint -> code), as fix_reg / fix_tape finish
    theirs:
    the pnl marks a graduated holding at G and a non-graduate's at 0; sorted by wallet hash (stable); the coin codes
    in the order they first appear there."""
    import numpy as np
    import pandas as pd

    left = (r["buy_tok"] - r["sell_tok"]).clip(lower=0)
    val = r["sell_sol"] + np.where(grad, left * G, 0.0)
    pnl = np.where(r["buy_sol"] > 0, val / r["buy_sol"].clip(lower=1e-9), np.nan).astype(np.float32)
    sold = np.where(r["buy_tok"] > 0, (r["sell_tok"] / r["buy_tok"].clip(lower=1e-9)).clip(upper=1),
                    np.nan).astype(np.float32)
    order = np.argsort(r["wh"].to_numpy(np.int64), kind="stable")
    old = r["mc"].to_numpy(np.int64)[order]
    seen = pd.unique(old)                                  # the coins in the order they first appear
    remap = np.full(len(names), -1, np.int64)
    remap[seen] = np.arange(len(seen))
    mcode = {names[o]: i for i, o in enumerate(seen)}
    reg = Reg(r["wh"].to_numpy(np.int64)[order], remap[old], np.asarray(R, float)[order],
              np.asarray(grad, np.int8)[order], pnl[order], sold[order], np.asarray(cr, bool)[order])
    return reg, mcode


class _Rows:
    """Registry rows gathered a day at a time as numbers only (a wallet's hash, a coin's code): ~12M rows fit in a
    few hundred MB this way, where the research's frames of strings took several GB."""

    COLS = ("wh", "mc", "day", "first_ts", "buy_sol", "buy_tok", "sell_sol", "sell_tok", "cr")

    def __init__(self):
        self.code: dict = {}
        self.parts: dict = {k: [] for k in self.COLS}

    def add(self, df, day_i: int):
        import numpy as np

        if df.empty:
            return
        u, inv = np.unique(df["mint"].to_numpy(dtype=object), return_inverse=True)
        ids = np.array([self.code.setdefault(m, len(self.code)) for m in u], np.int32)
        p = self.parts
        p["wh"].append(_hash(df["wallet"]))
        p["mc"].append(ids[inv])
        p["day"].append(np.full(len(df), day_i, np.int32))
        for k in ("first_ts", "buy_sol", "buy_tok", "sell_sol", "sell_tok"):
            p[k].append(df[k].to_numpy(float) if k in df else np.full(len(df), np.nan))
        p["cr"].append(df["is_creator"].to_numpy(bool) if "is_creator" in df else np.zeros(len(df), bool))

    def frame(self):
        """One row a (wallet, coin): the first day's (the parts come in day order)."""
        import numpy as np
        import pandas as pd

        if not self.parts["wh"]:
            return pd.DataFrame({k: [] for k in self.COLS})
        r = pd.DataFrame({k: np.concatenate(v) for k, v in self.parts.items()})
        self.parts = {k: [] for k in self.COLS}
        return r.drop_duplicates(["wh", "mc"]).reset_index(drop=True)


def _trigger_at(rows, co, days: list[str]):
    """Each row's own trigger row of that day (co: the trigger rows sorted by t60, the day's first kept), by coin code
    and day: (t60, g), NaN where there is none."""
    import numpy as np
    import pandas as pd

    own = co.drop_duplicates(["mint", "day"])
    di = {d: i for i, d in enumerate(days)}
    mc = own["mint"].map(rows.code)
    ok = mc.notna() & own["day"].isin(di)
    key = mc[ok].astype(np.int64).to_numpy() * 4096 + own.loc[ok, "day"].map(di).to_numpy(np.int64)
    pos = pd.Index(key).get_indexer(rows.r["mc"].to_numpy(np.int64) * 4096 + rows.r["day"].to_numpy(np.int64))
    t60 = np.where(pos >= 0, own.loc[ok, "t60"].to_numpy(float)[pos], np.nan)
    g = np.where(pos >= 0, own.loc[ok, "g"].to_numpy(float)[pos], np.nan)
    return t60, g


def registry_full(lab, days: list[str], co, c, log=print):
    """A's registry, the audit's fixed way (round2/audit/fix_reg.py build_reg, 'fixed'): one (wallet, trigger coin)
    row of every curve trade in the day's wallets file (to 1 h after the trigger), from the first day file the wallet
    appears in for that coin, R from THAT day's trigger row (its g, or its t60 + 4 h), so no row is on record before
    its trades."""
    import numpy as np
    import pandas as pd

    rows = _Rows()
    for i, d in enumerate(days):
        fs = lab._files("wallets", [d])
        if not fs:
            continue
        src = ", ".join(f"'{lab.q(f)}'" for f in fs)
        rows.add(c.sql(f"""
            WITH t AS (SELECT *, first_value(wallet) OVER (PARTITION BY mint ORDER BY ord) AS creator
                       FROM read_parquet([{src}]))
            SELECT mint, wallet, min(ts) AS first_ts,
                   sum(CASE WHEN is_buy THEN sol ELSE 0 END) AS buy_sol,
                   sum(CASE WHEN is_buy THEN tok ELSE 0 END) AS buy_tok,
                   sum(CASE WHEN is_buy THEN 0 ELSE sol END) AS sell_sol,
                   sum(CASE WHEN is_buy THEN 0 ELSE tok END) AS sell_tok,
                   bool_or(wallet = creator) AS is_creator
            FROM t GROUP BY 1, 2""").df(), i)
    rows.r = rows.frame()
    # fix_reg: the coin must have a trigger row (inner merge on its first); R from the row's own day's trigger row,
    # its t60 falling back to the coin's first trigger's
    first = co.drop_duplicates("mint")
    fmc = first["mint"].map(rows.code)
    t60_1 = np.full(len(rows.code), np.nan)
    has = np.zeros(len(rows.code), bool)
    t60_1[fmc.dropna().astype(np.int64).to_numpy()] = first.loc[fmc.notna(), "t60"].to_numpy(float)
    has[fmc.dropna().astype(np.int64).to_numpy()] = True
    r = rows.r
    keep = has[r["mc"].to_numpy(np.int64)]
    t60, g = _trigger_at(rows, co, days)
    t60 = np.where(np.isnan(t60), t60_1[r["mc"].to_numpy(np.int64)], t60)
    r, t60, g = r[keep].reset_index(drop=True), t60[keep], g[keep]
    grad = ~np.isnan(g)
    R = np.where(grad, g, t60 + NOGRAD_S)
    names = pd.Index(list(rows.code))
    reg, mcode = _finish(r, names, R, grad, r["cr"].to_numpy(bool), lab.G)
    log(f"  A's registry: {len(reg):,} rows on {len(mcode):,} coins "
        f"({int((r['first_ts'].to_numpy() > R).sum())} on record before their first trade)")
    return reg, mcode


def registry_tape(lab, days: list[str], reg_looks: list, co, c, log=print):
    """(e)'s registry, the audit's fixed way (round2/audit/fix_tape.py): for every coin whose look said "bought" on a
    day, the last 300 curve trades at or before that look's time - 1 s in that day's wallets file; one (wallet, coin)
    row from the first such day; R = that day's g, or its t60 + 4 h. No creator (a list of the last trades has
    none)."""
    import numpy as np
    import pandas as pd

    lk = pd.DataFrame(reg_looks, columns=["mint", "day", "look_ts"])
    rows = _Rows()
    for i, d in enumerate(days):
        ld = lk[lk["day"] == d]
        fs = lab._files("wallets", [d])
        if ld.empty or not fs:
            continue
        c.register("sf_looks", ld[["mint", "look_ts"]])
        src = ", ".join(f"'{lab.q(f)}'" for f in fs)
        rows.add(c.sql(f"""
            WITH t AS (SELECT w.*, row_number() OVER (PARTITION BY w.mint ORDER BY w.ord DESC) AS rn
                       FROM read_parquet([{src}]) w JOIN sf_looks USING (mint) WHERE w.ts <= sf_looks.look_ts - 1)
            SELECT mint, wallet, sum(CASE WHEN is_buy THEN sol ELSE 0 END) AS buy_sol,
                   sum(CASE WHEN is_buy THEN 0 ELSE sol END) AS sell_sol,
                   sum(CASE WHEN is_buy THEN tok ELSE 0 END) AS buy_tok,
                   sum(CASE WHEN is_buy THEN 0 ELSE tok END) AS sell_tok
            FROM t WHERE rn <= {N_TAPE} GROUP BY 1, 2""").df(), i)
        c.unregister("sf_looks")
    rows.r = rows.frame()
    t60, g = _trigger_at(rows, co, days)
    keep = ~np.isnan(t60)                                  # fix_tape: an inner merge on (mint, day)
    r, t60, g = rows.r[keep].reset_index(drop=True), t60[keep], g[keep]
    grad = ~np.isnan(g)
    R = np.where(grad, g, t60 + NOGRAD_S)
    reg, mcode = _finish(r, pd.Index(list(rows.code)), R, grad, np.zeros(len(r), bool), lab.G)
    log(f"  (e)'s registry: {len(reg):,} rows on {len(mcode):,} looked-at coins")
    return reg, mcode


def farm_facts(lab, co, g_lo: float, g_hi: float, c, log=print):
    """B's farmers (round2/nevergrad/ng_farm.facts, filter-crowd's definition) on block times: wallets that sold into
    a graduated trigger coin's pool between g and g + 330 s, its biggest pool buyer there (the buyback agent) left
    out; one row a (wallet, coin), public at g + 330 s. Coins whose g is in [g_lo, g_hi] (the run's 7 days back).
    Returns (wallet hashes sorted, coin codes, known times, coin -> code)."""
    import numpy as np
    import pandas as pd

    gr = co[co["g"].notna()].sort_values("t60", kind="stable").drop_duplicates("mint")[["mint", "g"]]
    gr = gr[(gr["g"] >= g_lo) & (gr["g"] <= g_hi)]
    gm = dict(zip(gr["mint"], gr["g"].astype(float)))
    parts = []
    ms = sorted(gm)
    for k in range(0, len(ms), 500):                       # a coin's swaps all come in one read: summed there
        pl = lab.pools(ms[k:k + 500], c, clock="chain")
        if len(pl):
            g = pl["mint"].map(gm).to_numpy(float)
            t = pl["ts"].to_numpy(float)
            p = pl.loc[(t >= g) & (t <= g + FARM_WIN_S), ["mint", "wallet", "is_buy", "sol"]]
            b = p["is_buy"].astype(bool).to_numpy()
            p = p.assign(buy_sol=np.where(b, p["sol"], 0.0), sell_sol=np.where(b, 0.0, p["sol"]))
            parts.append(p.groupby(["mint", "wallet"], as_index=False)[["buy_sol", "sell_sol"]].sum())
        del pl
    empty = (np.zeros(0, np.int64), np.zeros(0, np.int64), np.zeros(0), {})
    if not parts:
        return empty
    w = pd.concat(parts, ignore_index=True)
    agent = w.sort_values("buy_sol").groupby("mint").tail(1)[["mint", "wallet"]].assign(agent=True)
    w = w.merge(agent, on=["mint", "wallet"], how="left")
    f = w[(w["sell_sol"] > 0) & w["agent"].isna()].copy()
    if f.empty:
        return empty
    f["wh"] = _hash(f["wallet"])
    f["known"] = f["mint"].map(gm) + FARM_WIN_S
    f = f.sort_values("wh", kind="stable").reset_index(drop=True)
    mc, mu = pd.factorize(f["mint"])
    log(f"  B's farmers: {len(f):,} (wallet, coin) facts on {len(mu):,} graduates (pool swaps on block times)")
    return f["wh"].to_numpy(np.int64), mc.astype(np.int64), f["known"].to_numpy(float), \
        {m: i for i, m in enumerate(mu)}


# ---------------------------------------------------------------------------------------------- the features


def _own(wc):
    """One coin's trades (a wallets frame, in order) -> (wallet hashes, net tokens held, tokens bought, creator 0)."""
    import numpy as np
    import pandas as pd

    code, uniq = pd.factorize(wc["wallet"], sort=False)
    nw = len(uniq)
    isb = wc["is_buy"].to_numpy(bool)
    tok = wc["tok"].to_numpy(float)
    tb = np.bincount(code, tok * isb, nw)
    net = np.clip(tb - np.bincount(code, tok * ~isb, nw), 0, None)
    return _hash(uniq), net, tb, code


def farm_held(fa, wh, net, mint: str, cut: float) -> float:
    """ng_farm.feats' f_farm_held: the share of the tokens held at the decision that sits with wallets having a
    farm fact made public in the 7 days before it (the coin itself left out)."""
    import numpy as np

    held = net.sum()
    if held <= 0:
        return float("nan")
    fwh, fmc, known, mcode = fa
    nw = len(wh)
    lo, hi = np.searchsorted(fwh, wh, "left"), np.searchsorted(fwh, wh, "right")
    cnt = hi - lo
    idx = np.repeat(np.arange(nw), cnt)
    rr = np.repeat(lo, cnt) + (np.arange(int(cnt.sum())) - np.repeat(np.cumsum(cnt) - cnt, cnt))
    ok = (known[rr] < cut) & (known[rr] >= cut - LOOKBACK_S) & (fmc[rr] != mcode.get(mint, -1))
    farm = np.bincount(idx[ok], None, nw) >= 1
    return float(net[farm].sum() / held)


def features(lab, rows, regA, mcA, regE, mcE, fa, c, log=print) -> dict:
    """Each decision's features at D - 1 s: {(mint, day): {"A": {...}, "e": {...}, "f_farm_held": x}}.
    - A: ng_feats.wallet_feats's w_ (every curve trade of the coin so far) and ng_x2.lookup's x_ on A's registry,
      as fix_reg.build_feats feeds it (buyers: tokens bought > 0; the creator: the first trade's wallet), w_stale;
    - e: ng_x2.lookup's x_ on (e)'s registry from the coin's own last 300 trades, as fix_tape.py (no creator);
    - f_farm_held: B's farmer share, from the coin's trades so far (ng_farm.feats)."""
    import ng_feats as F
    import ng_x2 as X

    out = {}
    for d, grp in rows.groupby("day", sort=True):
        wal = lab.wallets(d, sorted(grp["mint"].unique()), c=c)
        by = {m: g for m, g in wal.groupby("mint", sort=False)}
        for r in grp.itertuples():
            cut = float(r.D) - LAG_S
            fA, fE, ff = {}, {}, float("nan")
            w = by.get(r.mint)
            if w is not None:
                fA.update(F.wallet_feats(w, cut, None, r.mint))
                wc = w[w["ts"] <= cut]
                if len(wc):
                    wh, net, tb, code = _own(wc)
                    if net.sum() > 0:
                        fA.update(X.lookup(regA, wh, net, net.sum(), tb > 0, int(code[0]), mcA.get(r.mint, -1), cut))
                    ff = farm_held(fa, wh, net, r.mint, cut)
                    w3 = wc.iloc[-N_TAPE:]
                    wh3, net3, tb3, _ = _own(w3)
                    if len(wh3) and net3.sum() > 0:
                        fE = X.lookup(regE, wh3, net3, net3.sum(), tb3 > 0, 0, mcE.get(r.mint, -1), cut)
                        for k in CREATOR_X:
                            fE.pop(k, None)
            fA["w_stale"] = max(0.0, cut - (float(r.t60) + 3600))
            out[(r.mint, d)] = {"A": fA, "e": fE, "f_farm_held": ff}
        log(f"  features {d}: {len(grp)} decisions")
    return out


def linear_scores(model: dict, feats: list[dict]):
    """The frozen score of each feature dict: x = clip((v - median) / IQR, -3, 3), a missing value (None or NaN) at
    its median; sum(coef * x), no intercept (ng_models._tx @ coef; candidate.json and sd300_model.json alike)."""
    import numpy as np

    names = [f["name"] for f in model["features"]]
    med = np.array([f["median"] for f in model["features"]], float)
    iqr = np.array([f["iqr"] for f in model["features"]], float)
    coef = np.array([f["coef"] for f in model["features"]], float)
    if not feats:
        return np.zeros(0)
    X = np.array([[np.nan if x.get(n) is None else float(x[n]) for n in names] for x in feats], float)
    X = np.where(np.isnan(X), med, X)
    return np.clip((X - med) / iqr, -3, 3) @ coef


def rolling_cuts(D: list[float], scores: list[float], q: float = Q_E, window: float = LOOKBACK_S) -> list:
    """(e)'s cut at each decision: the q-th (numpy's linear) percentile of the scores of the rule's buys with D' in
    [D - 7 d, D) (memebot.strategy.sd300.cut_of): earlier buys only, the run's earlier days (old ones included).
    [(cut or None, how many scores made it)]."""
    import bisect

    from memebot.strategy import sd300 as S

    order = sorted(range(len(D)), key=lambda i: D[i])
    ds = [D[i] for i in order]
    sc = [scores[i] for i in order]
    out = [None] * len(D)
    for i in range(len(D)):
        lo = bisect.bisect_left(ds, D[i] - window)
        hi = bisect.bisect_left(ds, D[i])
        xs = sc[lo:hi]
        out[i] = (S.quantile(xs, q), len(xs))
    return out


# ---------------------------------------------------------------------------------------------- the read


def holds(p: float, wo_top1: float, lift: float, lift_look: float, k: int) -> tuple[bool, list[str]]:
    """PLAN.md's rule: P < 0.05 / k on ret, the lift without the top 1% above zero, the lift on ret_look the same
    sign. (ok, the conditions that failed)."""
    why = []
    if not (p == p and p < ALPHA / k):
        why.append(f"P {p:.4f} is not under 0.05/{k} = {ALPHA / k:.4f}")
    if not (wo_top1 == wo_top1 and wo_top1 > 0):
        why.append(f"the lift without the top 1% is {wo_top1:+.2f}, not above zero")
    if not (lift == lift and lift_look == lift_look and lift * lift_look > 0):
        why.append(f"the lift on ret_look ({lift_look:+.2f}) doesn't have the sign of the lift on ret ({lift:+.2f})")
    return not why, why


def _mean(xs):
    return sum(xs) / len(xs) if xs else float("nan")


def filter_read(rows: list[dict], skip: list[bool], k: int, shuffles: int = SHUFFLES, boot: int = BOOT,
                judged: bool = True) -> dict:
    """One filter's read, SD300's (memebot.strategy.sd300: lift, shuffle_p, boot_lift; the top 1% = the n // 100
    highest), on ret and on ret_look (the rows that have one)."""
    from memebot.strategy import sd300 as S

    out = {"n": len(rows), "days": len({r["day"] for r in rows}), "skipped": int(sum(skip)),
           "skip_share": sum(skip) / len(rows) if rows else float("nan")}
    for col in ("ret", "ret_look"):
        ix = [i for i, r in enumerate(rows) if r.get(col) is not None and r[col] == r[col]]
        x = [float(rows[i][col]) for i in ix]
        s = [bool(skip[i]) for i in ix]
        dd = [rows[i]["day"] for i in ix]
        o = {"n": len(x)}
        if len(x) >= 2:
            real = S.lift(x, s)
            o["lift"] = real
            o["p"] = S.shuffle_p(x, s, dd, real, shuffles, SEED)
            o["lo90"], o["hi90"] = S.boot_lift(x, s, dd, boot, SEED)
            order = sorted(range(len(x)), key=x.__getitem__)
            keep = sorted(order[:len(x) - len(x) // 100])
            o["lift_wo_top1pct"] = S.lift([x[i] for i in keep], [s[i] for i in keep])
            o["kept_mean"] = _mean([v for v, f in zip(x, s) if not f])
            o["all_mean"] = _mean(x)
        out[col] = o
    g = [rows[i].get("grad") for i in range(len(rows))]
    ng_s = [not bool(x) for x, f in zip(g, skip) if f and x is not None]
    ng_k = [not bool(x) for x, f in zip(g, skip) if not f and x is not None]
    out["never_graduated_skipped"] = _mean(ng_s)
    out["never_graduated_kept"] = _mean(ng_k)
    r, lk = out["ret"], out["ret_look"]
    if judged:
        ok, why = holds(r.get("p", float("nan")), r.get("lift_wo_top1pct", float("nan")), r.get("lift", float("nan")),
                        lk.get("lift", float("nan")), k)
        out["holds"], out["why_not"], out["bar"] = ok, why, ALPHA / k
    out["kept_mean_reaches_goal"] = bool(r.get("kept_mean", float("nan")) >= GOAL)
    return out


def rule_holds(p_mean_le_0: float, wo_top1: float, k: int) -> tuple[bool, list[str]]:
    """A stand-alone rule (the owner's yes, Nov 21): the day bootstrap's P(mean <= 0) < 0.05 / k and the mean a trade
    without the top 1% above zero. (ok, the conditions that failed)."""
    why = []
    if not (p_mean_le_0 == p_mean_le_0 and p_mean_le_0 < ALPHA / k):
        why.append(f"P(mean<=0) {p_mean_le_0:.4f} is not under 0.05/{k} = {ALPHA / k:.4f}")
    if not (wo_top1 == wo_top1 and wo_top1 > 0):
        why.append(f"the mean without the top 1% is {wo_top1:+.2f}%, not above zero")
    return not why, why


def rule_read(lab, rows: list[dict], k: int, judged: bool = True) -> dict:
    """A stand-alone rule's read, exam.py's way (qlab.evaluate): its own mean a trade, the day bootstrap's P(mean <=
    0) and 90% interval (2,000 resamples, seed 7), without the top 1%, the median, weeks up; days up beside it."""
    e = lab.evaluate(rows)
    if not e.get("n"):
        return {"n": 0, "holds": False if judged else None, "why_not": ["no trades"] if judged else []}
    by: dict = {}
    for r in rows:
        by.setdefault(r["day"], []).append(float(r["ret"]))
    e["days_up"] = sum(_mean(v) > 0 for v in by.values())
    if judged:
        e["holds"], e["why_not"] = rule_holds(e["p_mean_le_0"], e["mean_wo_top1pct"], k)
        e["bar"] = ALPHA / k
    e["mean_reaches_goal"] = bool(e["mean"] >= GOAL)
    return e


# ---------------------------------------------------------------------------------------------- the rules


def rule_rows_child(name: str, days: list[str], dst: Path) -> int:
    """In a process of its own (two agents' helper modules can share a name, as exam.py found): a frozen finalist's
    trades on the days, through exam.run, and its CONSERVATIVE twin's if it has one."""
    import exam

    p = PLUGINS[name]
    frozen_check([name])
    fn = exam.load_finalists(p.agent)[p.finalist]
    rows, errors = exam.run(fn, days)
    cons = exam.load_finalists(p.agent, "CONSERVATIVE").get(p.finalist)
    out = {"rows": rows, "errors": errors, "most_open": exam.most_open(rows)}
    if cons is not None:
        out["conservative"] = exam.run(cons, days)[0]
    dst.write_text(json.dumps(out, default=str))
    return 0


def rule_rows(name: str, days: list[str], data: Path, fresh: bool, threads: int, log=print) -> dict | None:
    with tempfile.TemporaryDirectory() as tmp:
        dst = Path(tmp) / "rows.json"
        args = [sys.executable, str(Path(__file__).resolve()), "--rule-rows", name, "--rule-days", ",".join(days),
                "--rule-out", str(dst), "--data", str(data), "--threads", str(threads)]
        if fresh:
            args.append("--rule-fresh")
        t = time.time()
        r = subprocess.run(args, cwd=tmp, env=dict(os.environ))
        if r.returncode or not dst.exists():
            log(f"  {name}: its trades didn't come back (exit {r.returncode})")
            return None
        log(f"  {name}: {round(time.time() - t)} s")
        return json.loads(dst.read_text())


# ---------------------------------------------------------------------------------------------- the run


def run(args, log=print) -> dict:
    import numpy as np

    t0 = time.time()
    data = Path(args.data).resolve()
    days = day_list(args.days)
    asked = list(days)
    also = [d for d in day_list(args.also) if d in days] if args.also else []
    names = list(dict.fromkeys(args.candidates))
    for n in names:
        if n not in PLUGINS:
            raise Refused(f"no plug-in {n!r} (--list shows them)")
    if not names:
        raise Refused("no candidate to score")
    if any(d >= BLIND_DAY for d in days):
        raise Refused(f"a day on or after {BLIND_DAY} (the blind): never")
    fresh = any(d >= FRESH_FROM for d in days)
    k = K
    hashes = frozen_check(names)
    if fresh:
        hashes = gate(names, data)
        if out_path(args, days).exists():
            raise Refused(f"{out_path(args, days)} exists: one look only (a rerun after a fix is an amendment in "
                          "research/EXPOSURE_LOG.md, and the first number stays on record)")
    elif os.environ.get("QLAB_FINAL_EXAM") == "1":
        raise Refused("QLAB_FINAL_EXAM=1 is for the one fresh run only: a dry run on old days runs without it")
    lab = open_lab(data, fresh, args.threads)
    have = set(lab.all_days())
    missing = [d for d in days if d not in have]
    days = [d for d in days if d in have]
    also = [d for d in also if d in have]
    if not days:
        raise Refused(f"none of the days asked for is in {data}")
    log(f"{'FRESH RUN' if fresh else 'DRY RUN (old days)'}: {days[0]} .. {days[-1]} ({len(days)} days"
        f"{', missing: ' + ', '.join(missing) if missing else ''}); candidates {' '.join(names)}; k = {k}")
    outcomes = ensure_outcomes(lab, fresh, args.rebuild_outcomes, log)
    upto = [d for d in sorted(have) if d <= days[-1]]                 # never a day after the last one scored
    lab.guard(upto)
    c = lab.con(threads=args.threads, memory_gb=args.memory)
    first_ts = _day_ts(days[0])
    back = [d for d in upto if _day_ts(d) >= first_ts - LOOKBACK_S - 86400]     # (e)'s cut looks 7 days back
    res: dict = {"what": "round 3's one-shot test (research/quant/round3/fresh-data/PLAN.md)",
                 "mode": "fresh" if fresh else "dry run on old days: A, B and (e) were fitted on all 48 old days and "
                 "the four rules were chosen before Sep 14 and scored on Sep 14 - Oct 6 by exam.py, so this is a "
                 "plumbing check only",
                 "days": days, "days_asked": asked, "missing_days": missing, "also_days": also, "candidates": names,
                 "k": k,
                 "bar": ALPHA / k, "shuffles": SHUFFLES, "boot": BOOT, "seed": SEED, "data": str(data),
                 "hashes": hashes, "commit": git_commit(), "started": time.strftime("%Y-%m-%d %H:%M:%S UTC",
                                                                                     time.gmtime(t0)),
                 "outcomes": outcomes}
    filters = [n for n in names if PLUGINS[n].kind == "filter"]
    log("the decisions (the bot's look keyed by (mint, day))...")
    looks, reg_looks = day_file_looks(lab, upto)
    df, moved = decisions(lab, back, looks)
    el = df[df["eligible"].astype(bool)].copy()
    scored = el[el["day"].isin(days)].sort_values("D").reset_index(drop=True)
    res["decisions"] = {"eligible_scored": len(scored), "eligible_lookback": int((~el["day"].isin(days)).sum()),
                        "D_moved_by_the_day_keyed_look": moved}
    base_rows = [{"day": r.day, "ret": float(r.ret), "mint": r.mint} for r in scored.itertuples()]
    base_look = [{"day": r.day, "ret": float(r.ret_look), "mint": r.mint} for r in scored.itertuples()
                 if r.ret_look == r.ret_look]
    res["base"] = lab.evaluate(base_rows)
    res["base_look"] = lab.evaluate(base_look)
    if also:
        res["base_also"] = lab.evaluate([r for r in base_rows if r["day"] in also])
    buys = scored[["mint", "day", "D", "ret", "ret_look", "grad", "entry_ts", "look_ts"]].copy()
    rules = [n for n in names if PLUGINS[n].kind == "rule"]
    if rules:      # first, while this process holds little (the registries come after)
        log("the stand-alone rules, each in a process of its own...")
        res["rules"] = {}
        for n in rules:
            got = rule_rows(n, days, data, fresh, args.threads, log)
            if got is None:
                res["rules"][n] = {"error": "its trades didn't come back", "holds": False, "n": 0}
                continue
            rr = rule_read(lab, got["rows"], k)
            rr.update({"errors": got["errors"], "most_open": got["most_open"]})
            if "conservative" in got:
                rr["conservative"] = rule_read(lab, got["conservative"], k, judged=False)
            if also:
                rr["also"] = rule_read(lab, [r for r in got["rows"] if r["day"] in also], k, judged=False)
            res["rules"][n] = rr
    if filters:
        log("the registries and the farmers (every day up to the last one scored)...")
        co = triggers(lab, upto, c)
        need_reg = {"A", "B"} & set(filters)
        regA, mcA = registry_full(lab, upto, co, c, log) if need_reg else (Reg([], [], [], [], [], [], []), {})
        regE, mcE = registry_tape(lab, upto, reg_looks, co, c, log) if "e" in filters else \
            (Reg([], [], [], [], [], [], []), {})
        fa = farm_facts(lab, co, first_ts - LOOKBACK_S - FARM_WIN_S - 86400, _day_ts(days[-1]) + 86400, c, log) \
            if "B" in filters else (np.zeros(0, np.int64), np.zeros(0, np.int64), np.zeros(0), {})
        pop = el if "e" in filters else scored               # (e)'s cut needs the look-back days' scores
        feats = features(lab, pop, regA, mcA, regE, mcE, fa, c, log)
        key = list(zip(scored["mint"], scored["day"]))
        cand = json.loads((ROOT / CANDIDATE).read_text())
        if need_reg:
            buys["A_score"] = linear_scores(cand, [feats[x]["A"] for x in key])
            buys["A_skip"] = buys["A_score"] > cand["threshold"]
            buys["f_farm_held"] = [feats[x]["f_farm_held"] for x in key]
            buys["B_skip"] = buys["A_skip"] | (buys["f_farm_held"] > cand["combined_rule_B"]["farm_threshold"])
        if "e" in filters:
            from memebot.strategy import sd300 as S

            model = json.loads((ROOT / SD300_MODEL).read_text())
            S.Model(ROOT / SD300_MODEL)                           # its own registered-hash check
            ek = list(zip(el["mint"], el["day"]))
            es = linear_scores(model, [feats[x]["e"] for x in ek])
            sm = S.Model(ROOT / SD300_MODEL)
            gap = max((abs(sm.score(feats[x]["e"]) - v) for x, v in zip(ek[:200], es[:200])), default=0.0)
            cuts = rolling_cuts(el["D"].astype(float).tolist(), es.tolist())
            cm = {x: (v, ct) for x, v, ct in zip(ek, es, cuts)}
            buys["e_score"] = [cm[x][0] for x in key]
            buys["e_cut"] = [cm[x][1][0] for x in key]
            buys["e_cut_n"] = [cm[x][1][1] for x in key]
            buys["e_skip"] = [cu is not None and s > cu for s, cu in zip(buys["e_score"], buys["e_cut"])]
            res["e_scorer_gap"] = gap
        res["filters"] = {}
        for n in filters:
            sel = buys if n != "e" else buys[buys["e_cut"].notna()]
            rows = sel[["mint", "day", "ret", "ret_look", "grad"]].to_dict("records")
            skip = sel[f"{n}_skip"].astype(bool).tolist()
            log(f"scoring {n} ({len(rows)} buys, {SHUFFLES:,} shuffles)...")
            fr = filter_read(rows, skip, k)
            if n == "e":
                fr["no_cut"] = int(buys["e_cut"].isna().sum())
            if also:
                ia = [i for i, r in enumerate(rows) if r["day"] in also]
                fr["also"] = filter_read([rows[i] for i in ia], [skip[i] for i in ia], k, judged=False)
            res["filters"][n] = fr
        if args.rows_out:
            import pandas as pd

            fx = pd.DataFrame([{"mint": m, "day": d, **{f"A:{a}": b for a, b in feats[(m, d)]["A"].items()},
                                **{f"e:{a}": b for a, b in feats[(m, d)]["e"].items()},
                                "f:f_farm_held": feats[(m, d)]["f_farm_held"]} for m, d in feats])
            fx.merge(buys, on=["mint", "day"], how="left").to_parquet(args.rows_out, index=False)
    res["holds"] = {n: bool(res.get("filters", {}).get(n, res.get("rules", {}).get(n, {})).get("holds"))
                    for n in names}
    res["buys"] =json.loads(buys.to_json(orient="records"))
    res["seconds"] = round(time.time() - t0)
    return res


def _day_ts(day: str) -> float:
    from datetime import datetime, timezone

    return datetime.strptime(day, "%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp()


def out_path(args, days: list[str]) -> Path:
    return Path(args.out) if args.out else HERE / f"score_fresh_{days[0]}_{days[-1]}.json"


# ---------------------------------------------------------------------------------------------- the report


def _f(x, fmt="+.2f"):
    return "n/a" if x is None or (isinstance(x, float) and math.isnan(x)) else format(x, fmt)


def report(res: dict) -> str:
    b = res["base"]
    days = res["days"]
    lines = [("FRESH-DATA TEST, scored once" if res["mode"] == "fresh" else
              "DRY RUN on old days (A, B and (e) were fitted on them; the rules were chosen on or scored on them). "
              "A plumbing check only.")
             + f"  {days[0]} .. {days[-1]} ({len(days)} days); k = {res['k']}, bar P < {res['bar']:.4f}"]
    if b.get("n"):
        lines.append(f"Today's rule (the base, no pass line): {b['n']} buys, mean {b['mean']:+.2f}% a buy (90% "
                     f"{b['lo90']:+.2f} to {b['hi90']:+.2f}, whole days resampled), median {b['median']:+.2f}%, "
                     f"without the top 1% {b['mean_wo_top1pct']:+.2f}%, weeks up {b['weeks_up']}/{b['weeks']}; at "
                     f"the look's fill {_f(res.get('base_look', {}).get('mean'))}% a buy")
    for n, fr in res.get("filters", {}).items():
        r, lk = fr["ret"], fr["ret_look"]
        verdict = "HOLDS" if fr.get("holds") else "does not hold (" + "; ".join(fr.get("why_not", [])) + ")"
        lines.append(f"{n}: skips {fr['skip_share']:.0%} of {fr['n']}; lift {_f(r.get('lift'))} points a buy (90% "
                     f"{_f(r.get('lo90'))} to {_f(r.get('hi90'))}), P {_f(r.get('p'), '.4f')}, without the top 1% "
                     f"{_f(r.get('lift_wo_top1pct'))}; at the look's fill {_f(lk.get('lift'))} (P "
                     f"{_f(lk.get('p'), '.4f')}); kept buys {_f(r.get('kept_mean'))}% a buy (goal +3%) -> {verdict}")
    for n, rr in res.get("rules", {}).items():
        if not rr.get("n"):
            lines.append(f"{n} (stand-alone rule): no trades {rr.get('error', '')} -> does not hold")
            continue
        verdict = "HOLDS" if rr.get("holds") else "does not hold (" + "; ".join(rr.get("why_not", [])) + ")"
        lines.append(f"{n} (stand-alone rule): {rr['n']} trades, mean {rr['mean']:+.2f}% a trade (90% "
                     f"{rr['lo90']:+.2f} to {rr['hi90']:+.2f}), P(mean<=0) {rr['p_mean_le_0']:.4f}, without the top "
                     f"1% {rr['mean_wo_top1pct']:+.2f}%, median {rr['median']:+.2f}%, weeks up {rr['weeks_up']}/"
                     f"{rr['weeks']}, days up {rr['days_up']}/{rr['days']} (goal +3%) -> {verdict}"
                     + (f"; {len(rr['errors'])} day(s) failed" if rr.get("errors") else ""))
    if res.get("also_days"):
        a = res["also_days"]
        ba = res.get("base_also", {})
        lines.append(f"Reported beside, not judged: {a[0]} .. {a[-1]} alone: the base {_f(ba.get('mean'))}% a buy "
                     f"({ba.get('n', 0)} buys)")
        for n, fr in res.get("filters", {}).items():
            x = fr.get("also", {}).get("ret", {})
            lines.append(f"  {n}: lift {_f(x.get('lift'))} (90% {_f(x.get('lo90'))} to {_f(x.get('hi90'))}), P "
                         f"{_f(x.get('p'), '.4f')}, kept buys {_f(x.get('kept_mean'))}%")
        for n, rr in res.get("rules", {}).items():
            x = rr.get("also", {})
            lines.append(f"  {n}: {x.get('n', 0)} trades, mean {_f(x.get('mean'))}% (P(mean<=0) "
                         f"{_f(x.get('p_mean_le_0'), '.4f')}), without the top 1% {_f(x.get('mean_wo_top1pct'))}%")
    lines.append("Holds: " + ", ".join(f"{n} {'YES' if v else 'no'}" for n, v in res.get("holds", {}).items()))
    return "\n".join(lines)


def list_plugins() -> str:
    lines = []
    for n, p in PLUGINS.items():
        what = f"; exam.py's entry {p.agent}/{p.finalist!r}" if p.kind == "rule" else ""
        lines.append(f"{n} ({p.kind}{what}): {p.title}")
        for rel, want in p.files:
            got = sha256(ROOT / rel) if (ROOT / rel).exists() else "missing"
            lines.append(f"    {got}  {rel}" + ("" if not want or got == want else f"   (FROZEN AS {want})"))
    lines.append(f"k = {K}: every candidate is judged at 0.05 / {K} = {ALPHA / K:.4f}")
    lines.append("code (recorded in TEST.md and checked with them):")
    for rel in CODE + CODE_RULES:
        lines.append(f"    {sha256(ROOT / rel)}  {rel}")
    return "\n".join(lines)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--data", default=os.environ.get("QLAB_DATA"), help="the combined old + fresh folder (combine)")
    ap.add_argument("--days", default=DEFAULT_DAYS, help=f"the days scored (default {DEFAULT_DAYS})")
    ap.add_argument("--also", default=ALSO_DAYS, help=f"reported beside, not judged (default {ALSO_DAYS})")
    ap.add_argument("--candidates", default=",".join(REGISTERED),
                    help=f"the candidates scored (default: all {K} registered; a dry run may name some, k stays {K})")
    ap.add_argument("--list", action="store_true", help="the plug-ins, their frozen files and hashes")
    ap.add_argument("--hashes", action="store_true", help="the block to record in TEST.md")
    ap.add_argument("--out", help="the results JSON (default: next to this file, score_fresh_<first>_<last>.json)")
    ap.add_argument("--rows-out", help="also each decision's features, scores and flags (parquet)")
    ap.add_argument("--rebuild-outcomes", action="store_true", help="a dry run: rebuild the old days' outcomes")
    ap.add_argument("--threads", type=int, default=2)
    ap.add_argument("--memory", type=float, default=3.0, help="DuckDB's GB")
    ap.add_argument("--rule-rows", help=argparse.SUPPRESS)
    ap.add_argument("--rule-days", help=argparse.SUPPRESS)
    ap.add_argument("--rule-out", help=argparse.SUPPRESS)
    ap.add_argument("--rule-fresh", action="store_true", help=argparse.SUPPRESS)
    a = ap.parse_args(argv)
    a.candidates = [x for x in a.candidates.replace(" ", ",").split(",") if x]
    try:
        if a.rule_rows:
            open_lab(Path(a.data).resolve(), a.rule_fresh, a.threads)
            return rule_rows_child(a.rule_rows, a.rule_days.split(","), Path(a.rule_out))
        if a.list:
            print(list_plugins())
            return 0
        if a.hashes:
            names = list(dict.fromkeys(a.candidates))
            frozen_check(names)
            data = Path(a.data).resolve() if a.data else None
            print(hashes_block(names, data))
            if data is not None:
                probs = check_pack(data)
                print(f"data folder {data}: " + ("its files match its MANIFESTs" if not probs else
                                                 f"{len(probs)} problem(s): " + "; ".join(probs[:5])))
            return 0
        if not a.data:
            raise Refused("--data: the data folder (fresh_data.py combine's output)")
        res = run(a)
    except Refused as e:
        print(f"REFUSED: {e}", file=sys.stderr)
        return 2
    out = out_path(a, res["days_asked"])
    out.write_text(json.dumps(res, indent=1, default=float))
    print(report(res))
    print(f"results: {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
