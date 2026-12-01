"""Round 9, flowtest: the self-tests of features.py and read_test.py (PLAN_TEST.md section 8).

1. Each formula on hand-made inputs, including that nothing after D - 1 and no outcome field moves any reading.
2. The formulas on research/shadow_oct16.csv (pre-blind; features only, no result column is opened): the frozen
   thresholds' skip shares, and C1 against round 9 score's own scores.py (when scikit-learn is there to import it).
3. The statistics on synthetic numbers: the random-skip null's false alarms, a planted effect, Holm, the rank rule.
4. The whole read on a small fake journal built in a scratch folder (R9FT_SCRATCH, else a fresh temporary folder):
   it refuses before the read date, without REGISTERED and before test 3's verdict; it prints only verdict lines; a
   planted effect passes, the others don't; the verdict is kept and repeated.

Never touches a real journal. Deterministic; ~15 s on one core.

  python -I research/quant/round9/flowtest/selftest.py
"""

from __future__ import annotations

import contextlib
import csv
import io
import json
import math
import os
import sys
import tempfile
from dataclasses import asdict
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "research"))
sys.path.insert(0, str(HERE))

import features as F  # noqa: E402
import read_test as R  # noqa: E402

CHECKS: list[str] = []


def check(cond: bool, what: str) -> None:
    if not cond:
        raise AssertionError(what)
    CHECKS.append(what)


# 1. formulas ---------------------------------------------------------------------------------------------------------

D0 = 1_800_000_000.0   # a decision time on a whole second


def path_rec(d: float, points: list, open_px: float | None = 0.80, v: int = 4, covered: bool = True) -> dict:
    return {"v": v, "src": "chain", "anchor": "validated_at", "decided_at": d, "passes": [d],
            "graduated_at": d + 400.0,
            "windows": {"entry": {"from": d - 60, "to": d + 900, "covered": covered, "trades": len(points),
                                  "open": None if open_px is None else [-61.0, open_px], "path": points},
                        "graduation": {"from": d + 380, "to": d + 820, "covered": True, "path": [[400, 1.5]]}}}


def raw_rec(d: float, trades: list, frm: float | None = None, covered: bool = True) -> dict:
    return {"v": 4, "decided_at": d, "windows": {"entry": {"from": d - 10 if frm is None else frm, "to": d + 60,
                                                           "covered": covered, "trades": trades}}}


def trade(ts: float, buy: bool, sol: float = 0.5) -> list:
    return [1, 0, ts, buy, sol, 1000.0, 1e-7, 1e-7, "pump", "w", "tx"]


def test_formulas() -> None:
    f = {"age_min": 61, "below_peak_pct": 9.9, "grad_rank": 0.5, "holders_top10_pct": 20, "creator_rugged_seen": 0}
    check(F.c5_score(f) == 80, "C5: over 1 h old takes 20")
    check(F.c5_score({**f, "below_peak_pct": 10.0, "grad_rank": 0.32}) == 40, "C5: three signs take 60")
    check(F.c5_score({}) == 100, "C5: missing readings take nothing")
    check(F.c5_score({**f, "holders_top10_pct": 35.0}) == 60, "C5: top 10 at 35% counts")
    base = F.c1_raw({})
    check(abs(base - sum(p["sign"] * (min(max(p["med"], p["lo"]), p["hi"]) - p["mu"]) / p["sd"]
                         for p in F.C1_PREP.values())) < 1e-12, "C1: missing readings take the training medians")
    check(F.c1_raw({"tape_top1_share": 0.5}) < base, "C1: a heavier top wallet scores lower")
    check(F.c1_raw({"creator_graduated_seen": 10}) == F.c1_raw({"creator_graduated_seen": 1e9}),
          "C1: clipped at the training 99th percentile")
    # QUIET5: the 5 s the decision sees are (D - 6, D - 1]
    d = D0
    sells = [trade(d - 6.0, False), trade(d - 5.5, False), trade(d - 1.0, False), trade(d - 0.5, False),
             trade(d + 3, False)]
    raw = raw_rec(d, sells)
    check(F.quiet_sells(path_rec(d, []), raw, d) == 2, "QUIET5: counts sells at D - 5.5 and D - 1 only")
    check(F.quiet_sells(path_rec(d, []), raw_rec(d, [trade(d - 3, True), trade(d + 1, False)]), d) == 0,
          "QUIET5: a buy, and a sell after D - 1, leave it quiet")
    check(F.quiet_sells(path_rec(d, []), raw_rec(d, [], frm=d - 5.0), d) is None,
          "QUIET5: a raw window starting after D - 6 isn't a reading")
    check(F.quiet_sells(path_rec(d, [], v=3), raw_rec(d, [], covered=False), d) is None,
          "QUIET5: an uncovered pump.fun read isn't a reading")
    check(F.quiet_sells(path_rec(d, [], v=4), raw_rec(d, [], covered=False), d) == 0,
          "QUIET5: a chain read whose entry window reached D - 60 is whole")
    check(F.quiet_sells(path_rec(d, [], v=4, open_px=None), raw_rec(d, [], covered=False), d) is None,
          "QUIET5: ...and one that didn't isn't")
    check(F.quiet_sells(path_rec(d, []), raw_rec(d + 1, []), d) is None, "QUIET5: another anchor isn't a reading")
    # MW: the price the decision sees (key <= -2) against each window's start (key <= -w - 1, else the open)
    pts = [[-50, 0.82], [-20, 0.84], [-10, 0.86], [-3, 0.87], [-1, 0.95], [5, 1.2]]
    k = F.mw_key(path_rec(d, pts), d)
    want = sum(math.log(0.87 / p) for p in (0.86, 0.84, 0.82, 0.80)) / 4
    check(k is not None and k[0] == 4 and abs(k[1] - want) < 1e-12, "MW: four windows up, the -1 s trade unseen")
    k2 = F.mw_key(path_rec(d, [[-50, 0.9], [-20, 0.84], [-6, 0.88], [-3, 0.83]]), d)
    check(k2 is not None and k2[0] == 1, "MW: down against 5 s (0.88 at -6), 15 s and 30 s, up against 60 s")
    check(F.mw_key(path_rec(d, pts, open_px=None), d) is None, "MW: no opening price, no reading")
    check(F.mw_key(path_rec(d, pts, v=1), d) is None, "MW: a version-1 path isn't anchored at the pass")
    check(F.price_before(path_rec(d, [[-6, 0.9]]), d, d - 5) == 0.9 and F.price_before(
        path_rec(d, [[-5, 0.9]]), d, d - 5) == 0.80, "MW: a trade in the second from D - 5 is after D - 5")
    # DIV and CONC
    g = {"crowd_buyers": 30, "tape_buyers_5m": 100, "frac": 0.70, "rule_passes": [d], "crowd_obs_at": d}
    check(abs(F.div_ratio(g) - 0.5) < 1e-12, "DIV: (30/180) / (100/300) = 0.5")
    r = F.evaluate(g)
    check(r["DIV"]["rec"] and r["DIV"]["skip"], "DIV: price up, rate halved: skipped")
    check(not F.evaluate({**g, "frac": 0.86})["DIV"]["skip"], "DIV: first seen at 85%+: no price rise, kept")
    check(not F.evaluate({**g, "crowd_obs_at": d + 11})["DIV"]["rec"], "DIV: a crowd read 11 s late isn't a reading")
    check(not F.evaluate({**g, "tape_buyers_5m": 0})["DIV"]["skip"], "DIV: no buyers before the trigger: rate rose")
    check(F.evaluate({"tape_top1_share": F.CONC_THR})["CONC"]["skip"]
          and not F.evaluate({"tape_top1_share": F.CONC_THR - 1e-4})["CONC"]["skip"], "CONC: the cut is inclusive")
    check(not F.evaluate({})["CONC"]["rec"] and not F.evaluate({})["CONC"]["skip"], "CONC: no tape, no reading")
    # nothing after D - 1 and no outcome field moves a reading
    full = {"age_min": 70, "below_peak_pct": 4, "grad_rank": 0.2, "holders_top10_pct": 30, "creator_rugged_seen": 0,
            "holders_top1_pct": 9, "creator_graduated_seen": 1, "tape_top1_share": 0.2, **g}
    p1, r1 = path_rec(d, pts), raw_rec(d, sells + [trade(d + 20, True)])
    a = F.evaluate(full, p1, r1)
    p2 = json.loads(json.dumps(p1))
    p2["graduated_at"] = None
    p2["windows"].pop("graduation")
    p2["windows"]["stop"] = {"path": [[7200, 0.1]]}
    p2["windows"]["entry"]["path"] = [x for x in pts if x[0] <= -2] + [[-1, 0.2], [0, 5.0], [30, 0.01]]
    p2["windows"]["entry"]["to"] = d + 15
    p2["windows"]["entry"]["trades"] = 999
    p2["windows"]["entry"]["covered"] = False
    r2 = raw_rec(d, [x for x in sells if x[2] <= d - 1] + [trade(d - 0.2, False), trade(d + 2, False)])
    b = F.evaluate({**full, "graduated": False, "ret_pct": -90.0, "policy_ret_pct": -90.0}, p2, r2)
    check(json.dumps(a, sort_keys=True, default=str) == json.dumps(b, sort_keys=True, default=str),
          "no reading moves with the trades after D - 1, the other windows or any outcome field")


# 2. the pre-blind export (features only) -----------------------------------------------------------------------------

def present(v) -> bool:
    return (v or "").strip() not in ("", "None", "nan")


def csv_rows() -> list[dict]:
    """The bot's own daytime closed rule buys of research/shadow_oct16.csv (round 9 score's population B, daytime):
    only feature columns are parsed; a result is only checked for being there."""
    from memebot.strategy.boost import decision_class

    keys = ("age_min", "below_peak_pct", "grad_rank", "holders_top10_pct", "creator_rugged_seen", "holders_top1_pct",
            "creator_graduated_seen", "tape_top1_share", "crowd_buyers", "tape_buyers_5m")
    out = []
    with (ROOT / "research/shadow_oct16.csv").open(encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            if r["time_utc"] >= "2026-10-17":
                raise SystemExit("a trigger on or after 2026-10-17 in the export: never read")
            if r.get("bought_by_rule") != "True" or r.get("closed") != "True" or int(float(r["hour"])) < 6:
                continue
            if decision_class(r.get("decision")) not in ("bought", "account"):
                continue
            if not (present(r.get("policy_ret_pct")) or present(r.get("ret_pct"))):
                continue
            f = {k: (1.0 if r.get(k) == "True" else 0.0 if r.get(k) == "False" else F.num(r.get(k))) for k in keys}
            f["frac"] = F.num(r["frac"])
            out.append(f)
    return out


def test_export() -> None:
    rows = csv_rows()
    check(len(rows) == 535, "the export: 535 of the bot's own daytime buys, as round 9 score")
    ev = [F.evaluate(f, check_obs=False) for f in rows]
    share = {c: (sum(e[c]["skip"] for e in ev), sum(e[c]["rec"] for e in ev)) for c in ("C5", "C1", "DIV", "CONC")}
    check(share["C5"] == (72, 535), "the export: C5 60 or less on 72 of 535 (13.5%)")
    check(share["C1"][1] == 535 and abs(share["C1"][0] / 535 - 0.20) < 0.005, "the export: C1 skips 20%")
    check(share["DIV"][1] == 452 and abs(share["DIV"][0] / 452 - 0.20) < 0.005, "the export: DIV skips 20% of 452")
    check(share["CONC"][1] == 525 and abs(share["CONC"][0] / 525 - 0.20) < 0.005, "the export: CONC skips 20% of 525")
    try:
        sys.path.insert(0, str(ROOT / "research/quant/round9/score"))
        import scores as S
    except ImportError:
        CHECKS.append("(C1 against scores.py skipped: scikit-learn isn't installed)")
        return
    kept = json.loads((ROOT / "research/quant/round9/score/out/results.json").read_text())["fits"]["W3"]["c1_kept"]
    check(kept == {k: p["sign"] for k, p in F.C1_PREP.items()}, "C1: the kept features are round 9's W3 fold's")
    train = []
    with (ROOT / "research/shadow_oct16.csv").open(encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            if (r["time_utc"][:10] < "2026-10-09" and r.get("bought_by_rule") == "True" and r.get("closed") == "True"
                    and (present(r.get("policy_ret_pct")) or present(r.get("ret_pct")))):
                train.append(S.parse(r))
    check(len(train) == 780, "C1: round 9's W1 + W2 training rows (780)")
    c1 = S.C1StableSum()
    c1.prep, c1.kept = S.Prep().fit(train), kept
    full = [S.parse({k: ("" if v is None else str(v)) for k, v in f.items()}) for f in rows]
    diff = np.abs(c1.raw(full) - np.array([F.c1_raw(f) for f in rows])).max()
    check(diff < 1e-9, f"C1: features.py matches scores.py's C1 on all 535 ({diff:.1e})")


# 3. the statistics ---------------------------------------------------------------------------------------------------

def synth_rows(rng, n_days: int = 60, per_day: int = 25, effect: float = 0.0, share: float = 0.2) -> tuple:
    days, blocks, res, skip = [], [], [], []
    for dd in range(n_days):
        for _ in range(per_day):
            s = rng.random() < share
            x = float(rng.standard_t(3) * 40 + 5) - (effect if s else 0.0)
            days.append(f"d{dd:03d}")
            blocks.append(dd // 7)
            res.append(x)
            skip.append(s)
    return np.array(res), np.array(days), np.array(blocks), np.array(skip)


def test_statistics() -> None:
    old = R.DRAWS
    R.DRAWS = 1000
    try:
        rng = np.random.default_rng(5)
        ps = [R.judge(*synth_rows(rng), rng)["p"] for _ in range(300)]
        fa = float(np.mean(np.array(ps) < 0.05))
        check(0.02 <= fa <= 0.09, f"the null: a skip with no effect reads P < 0.05 {fa:.1%} of the time")
        o = R.judge(*synth_rows(rng, effect=25.0), rng)
        check(o["p"] < 0.01 and o["lift"] > 3 and o["pos"] >= 0.75 * o["counted"],
              f"the null: a planted 25-point skip reads P {o['p']:.4f}, lift {o['lift']:+.1f}")
        res, days, blocks, skip = synth_rows(rng)
        o = R.judge(res, days, blocks, skip, rng)
        check(abs(o["lift"] - (res[~skip].sum() - sum(
            res[days == x].sum() * (1 - skip[days == x].mean()) for x in np.unique(days))) / len(res)) < 0.5,
            "the null: its mean is the exact expectation (within the draws' noise)")
    finally:
        R.DRAWS = old
    h = R.holm({"a": 0.001, "b": 0.01, "c": 0.04, "d": 0.5, "e": 0.003, "f": 0.02})
    check(abs(h["a"] - 0.006) < 1e-12 and abs(h["e"] - 0.015) < 1e-12 and abs(h["b"] - 0.04) < 1e-12
          and abs(h["f"] - 0.06) < 1e-12 and abs(h["c"] - 0.08) < 1e-12 and h["d"] == 0.5, "Holm's adjusted P's")
    keys = [(i % 5, float(i)) for i in range(103)]
    m = R.rank_skips(keys, np.array([0] * 50 + [1] * 53), 0.2, np.random.default_rng(1))
    check(m[:50].sum() == 10 and m[50:].sum() == 11 and all(keys[i][0] == 0 for i in np.flatnonzero(m)),
          "MW's rank rule: the lowest 20% of each block, by windows up")


# 4. the whole read on a fake journal ----------------------------------------------------------------------------------

def build_journal(folder: Path, seed: int = 11) -> tuple[Path, dict]:
    """A small journal: ~1,700 of the bot's own buys from Oct 17 to Jan 28 (and a few outside it, at night, open or
    on void days), each with the readings the candidates use. CONC's skipped coins lose 30 points more; nothing else
    carries an effect."""
    from memebot.cli import boost_book
    from memebot.config import load_config
    from memebot.portfolio.store import Store
    from memebot.strategy.boost import ShadowTrade

    folder.mkdir(parents=True, exist_ok=True)
    db = folder / "memebot.db"
    cfg_path = folder / "config.yaml"
    cfg_path.write_text(f"storage:\n  db_path: {db}\nstrategies:\n  boost:\n    skip_hours_utc: [0, 1, 2, 3, 4, 5]\n",
                        encoding="utf-8")
    cfg = load_config(str(cfg_path))
    store = Store(str(db))
    key = boost_book(cfg, store, api=None).policy_key
    rng = np.random.default_rng(seed)
    rows, n = [], 0
    stats = {"conc_skip": 0, "window": 0}
    start = R.WINDOW_FROM - 3 * 86400
    for day in range(110):
        for j in range(18):
            n += 1
            hour = 6 + (j * 17) % 18 if j else 3      # one night buy a day (the night skip leaves it out)
            ts = start + day * 86400 + hour * 3600 + j * 60 + float(rng.integers(0, 40))
            d = ts + 120.0
            d = float(round(d, 1))
            t1 = float(rng.choice([0.05, 0.08, 0.10, 0.2, 0.3], p=[0.3, 0.3, 0.2, 0.1, 0.1]))
            conc = t1 >= F.CONC_THR
            res = float(rng.standard_t(3) * 40 + 4) - (30.0 if conc else 0.0)
            feats = {"age_min": float(rng.uniform(1, 90)), "below_peak_pct": float(rng.uniform(0, 14)),
                     "grad_rank": float(rng.random()), "holders_top10_pct": float(rng.uniform(15, 45)),
                     "creator_rugged_seen": 0, "holders_top1_pct": float(rng.uniform(2, 20)),
                     "creator_graduated_seen": int(rng.integers(0, 2)), "tape_top1_share": t1,
                     "tape_buyers_5m": int(rng.integers(20, 250)), "crowd_buyers": int(rng.integers(10, 95)),
                     "crowd_obs_at": d - 0.4, "rule_check": "pass", "rule_passes": [d], "tape_n_trades": 300}
            t = ShadowTrade(f"mint{n:05d}", f"S{n}", ts, 1e-7, float(rng.uniform(0.6, 0.9)), ts - 600, True,
                            exit_ts=d + 600, ret_pct=res, reason="sold into BOOST", graduated_at=d + 300,
                            features=feats, decision="bought", entry_ts=d + 2, entry_price=1e-7,
                            policy_ret_pct=res, policy_key=key, policy_src="ticks")
            if n % 97 == 0:                             # still unscored: left out and counted
                t.ret_pct, t.policy_ret_pct, t.exit_ts = None, None, None
            rows.append(asdict(t))
            if j % 3:                                   # two in three have a decision path and raw trades
                pts, px = [], 0.85
                for s in range(-60, 30, 3):
                    px *= float(np.exp(rng.normal(0, 0.01)))
                    pts.append([s, round(px, 5)])
                store.decision_path_put(t.mint, d, path_rec(d, pts, open_px=0.84))
                tr = [trade(float(x), bool(rng.random() < 0.6)) for x in np.sort(rng.uniform(d - 9, d + 60, 25))]
                store.decision_raw_put(t.mint, d, raw_rec(d, [[*r[:2], float(np.floor(r[2])), *r[3:]] for r in tr]))
            if R.WINDOW_FROM <= d + 2 < R.WINDOW_TO and hour >= 6:
                stats["window"] += 1
                stats["conc_skip"] += conc
    store.shadow_upsert(rows)
    # certification test 3: its archived ledger (void Nov 21-26, then Nov 27-28 still unresolved, Nov 29 clean)
    days = [{"day": f"2026-11-{x}", "n": 5, "s": 0.0, "capped": 0, "unresolved": 1 if x < 29 else 0, "violations": 0}
            for x in range(21, 30)]
    store.kv_set("certify_ledger_3", {"j": 3, "start": R._utc(2026, 10, 31), "policy": "5875f66c", "days": days})
    store.conn.close()
    return cfg_path, stats


def run_main(args: list[str], now: float, registered: Path) -> tuple[int, str]:
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = R.main(args, now=now, registered=registered)
    return code, buf.getvalue()


def test_read(scratch: Path) -> None:
    folder = scratch / "journal"
    cfg, stats = build_journal(folder)
    reg = scratch / "REGISTERED"
    later = R._utc(2027, 2, 1)
    code, out = run_main(["--config", str(cfg)], R.READ_FROM - 60, reg)
    check(code == 1 and "NOT READ" in out and "read date" in out and len(out.splitlines()) == 1,
          "the read: refused before 2027-01-30")
    code, out = run_main(["--config", str(cfg)], later, reg)
    check(code == 1 and "not registered" in out, "the read: refused without REGISTERED")
    reg.write_text("selftest\n", encoding="utf-8")
    code, out = run_main(["--config", str(cfg)], later, reg)
    check(code == 1 and "test 3" in out and "isn't recorded" in out, "the read: refused before test 3's verdict")
    (folder / R.LIFETIME_FILE).write_text(json.dumps({"tests": [
        {"j": 3, "start": R._utc(2026, 10, 31), "policy": "5875f66c", "final": {"go_at_end": False}}]}),
        encoding="utf-8")
    code, out = run_main(["--config", str(cfg)], later, reg)
    lines = out.splitlines()
    check(code == 0, "the read: runs once everything is there")
    check("mean" not in out.lower() and all(s.startswith(("FLOWTEST", "  ")) for s in lines),
          "the read: only verdict lines, no mean anywhere")
    first = lines[0]
    void = [f"2026-11-{x}" for x in range(21, 29)]
    check(f"left out: {sum(1 for _ in void) * 17} on void days (the certification's)" in first,
          f"the read: the certification's void days (Nov 21-28) left out: {first}")
    calls = {s.split()[0]: s.rsplit("-> ", 1)[1] for s in lines[1:7]}
    check(calls["CONC"] == "PASS", f"the read: the planted effect passes: {lines[5]}")
    check(all(calls[c].startswith("NO") for c in ("C5", "QUIET5", "DIV", "MW")),
          "the read: candidates with no effect don't pass")
    check("FLOWTEST VERDICT:" in lines[7] and "passed" in lines[7], "the read: one verdict line")
    for s in lines[1:7]:
        check(s.count("->") == 1, f"the read: each candidate line carries its call ({s.split()[0]})")
    rec = json.loads((folder / R.VERDICT_FILE).read_text())
    check(rec["FLOW"]["calls"]["CONC"] == "PASS", "the read: the verdict is kept next to the journal")
    code, out2 = run_main(["--config", str(cfg)], later, reg)
    check(code == 0 and out2.startswith("THE FLOWTEST VERDICT (first read") and "after the verdict" in out2,
          "the read: a second run repeats the first verdict")


def main() -> int:
    check(R.sha256(HERE / "features.py") == R.FEATURES_SHA256, "features.py is the frozen one (its SHA-256)")
    test_formulas()
    test_export()
    test_statistics()
    base = os.environ.get("R9FT_SCRATCH")
    scratch = Path(base) / "selftest" if base else Path(tempfile.mkdtemp(prefix="flowtest-selftest-"))
    if scratch.exists():
        import shutil

        shutil.rmtree(scratch)
    scratch.mkdir(parents=True)
    crlf = scratch / "features_crlf.py"
    crlf.write_bytes((HERE / "features.py").read_bytes().replace(b"\n", b"\r\n"))
    check(crlf.read_bytes() != (HERE / "features.py").read_bytes() and R.sha256(crlf) == R.FEATURES_SHA256,
          "the hash reads a Windows (CRLF) checkout of features.py as the frozen file")
    test_read(scratch)
    for c in CHECKS:
        print(f"  ok  {c}")
    print(f"selftest: {len(CHECKS)} checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
