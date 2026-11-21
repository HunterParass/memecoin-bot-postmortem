"""Round 3's one-shot scorer (research/quant/round3/fresh-data/score_fresh.py): the lock on the fresh days, the read's
statistics, the "holds" rule, (e)'s rolling cut, and the whole pipeline on a tiny synthetic data folder (old days
only: nothing here opens real data).

- The refusal: a fresh day needs QLAB_FINAL_EXAM=1 AND a TEST.md recording the same candidates and the same hashes
  of every file used (the frozen files, the code, the data's MANIFESTs), and the fresh pack as its MANIFEST lists it.
- The shuffle P: within-day same-share shuffles of the skip flags (SD300's read), checked against an exact
  enumeration of every within-day arrangement on a small case.
- "Holds": P < 0.05 / k on ret, the lift without the top 1% above zero, the same sign on ret_look.
- The rolling cut: only the buys of the 7 days before D (none later, none older).
- The pipeline: the decisions, A's and (e)'s registries, the farmers, the features (causal: a trade after D - 1 s or a
  registry row made public after it changes nothing), the scores and the read."""

import argparse
import gzip
import hashlib
import importlib.util
import itertools
import json
import random
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

pytest.importorskip("duckdb")
pd = pytest.importorskip("pandas")
np = pytest.importorskip("numpy")

ROOT = Path(__file__).resolve().parent.parent
QUANT = ROOT / "research" / "quant"
SF_PATH = QUANT / "round3" / "fresh-data" / "score_fresh.py"
for p in (QUANT / "round2" / "nevergrad", QUANT, ROOT):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod                                   # a dataclass looks its module up while it loads
    spec.loader.exec_module(mod)
    return mod


sf = _load("score_fresh_nov21", SF_PATH)
NAMES = list(sf.REGISTERED)


# ---------------------------------------------------------------------------------------------- the refusal


def _fresh_pack(tmp_path):
    """A combined folder's shape: the old MANIFEST (sizes) and the fresh one (sha256s) under meta/fresh/."""
    d = tmp_path / "data"
    (d / "days").mkdir(parents=True)
    (d / "meta" / "fresh").mkdir(parents=True)
    old = d / "days" / "day_2026-10-06.json.gz"
    old.write_bytes(gzip.compress(b"[]"))
    new = d / "days" / "day_2026-10-08.json.gz"
    new.write_bytes(gzip.compress(b"[1]"))
    (d / "MANIFEST.json").write_text(json.dumps({"files": {"days/day_2026-10-06.json.gz": old.stat().st_size}}))
    (d / "meta" / "fresh" / "MANIFEST.json").write_text(json.dumps({"files": {"days/day_2026-10-08.json.gz": {
        "size": new.stat().st_size, "sha256": hashlib.sha256(new.read_bytes()).hexdigest()}}}))
    return d


def test_a_fresh_day_is_refused_without_the_final_exam_flag(tmp_path, monkeypatch):
    d = _fresh_pack(tmp_path)
    with pytest.raises(sf.Refused, match="QLAB_FINAL_EXAM=1"):
        sf.gate(NAMES, d, test_md=tmp_path / "TEST.md", env={})
    # the command line refuses before any data is read (no qlab, no outcomes)
    monkeypatch.delenv("QLAB_FINAL_EXAM", raising=False)
    monkeypatch.setattr(sf, "open_lab", lambda *a, **k: pytest.fail("the data was opened"))
    assert sf.main(["--data", str(d), "--days", "2026-10-08"]) == 2
    assert sf.main(["--data", str(d), "--days", "2026-10-16..2026-10-17"]) == 2      # the blind: never


def test_a_fresh_day_is_refused_without_TEST_md(tmp_path):
    d = _fresh_pack(tmp_path)
    with pytest.raises(sf.Refused, match="no TEST.md"):
        sf.gate(NAMES, d, test_md=tmp_path / "TEST.md", env={"QLAB_FINAL_EXAM": "1"})


def test_a_hash_mismatch_is_refused_and_the_recorded_block_passes(tmp_path):
    d = _fresh_pack(tmp_path)
    tm = tmp_path / "TEST.md"
    env = {"QLAB_FINAL_EXAM": "1"}
    block = sf.hashes_block(NAMES, d)
    tm.write_text("# the test\n\n" + block + "\n")
    ok = sf.gate(NAMES, d, test_md=tm, env=env)
    assert ok["research/quant/round2/nevergrad/candidate.json"] == sf.PLUGINS["A"].files[0][1]
    assert "data:meta/fresh/MANIFEST.json" in ok and "data:MANIFEST.json" in ok
    # one recorded hash differs (a candidate file changed after TEST.md)
    want = sf.PLUGINS["e"].files[0][1]
    tm.write_text(block.replace(want, "0" * 64))
    with pytest.raises(sf.Refused, match="sd300_model.json"):
        sf.gate(NAMES, d, test_md=tm, env=env)
    # the data folder's MANIFEST is not the recorded one
    tm.write_text(block)
    (d / "meta" / "fresh" / "MANIFEST.json").write_text(
        (d / "meta" / "fresh" / "MANIFEST.json").read_text() + " ")
    with pytest.raises(sf.Refused, match="MANIFEST"):
        sf.gate(NAMES, d, test_md=tm, env=env)
    # a fresh file that isn't the one its MANIFEST lists
    d2 = _fresh_pack(tmp_path / "again")
    tm.write_text(sf.hashes_block(NAMES, d2))
    (d2 / "days" / "day_2026-10-08.json.gz").write_bytes(gzip.compress(b"[2]"))
    with pytest.raises(sf.Refused, match="not the file the fresh MANIFEST lists"):
        sf.gate(NAMES, d2, test_md=tm, env=env)
    # a different set of candidates than registered: k would move; the one run scores all seven
    tm.write_text(sf.hashes_block(NAMES, d))
    with pytest.raises(sf.Refused, match="registers the candidates"):
        sf.gate(["A", "B", "e"], d, test_md=tm, env=env)
    tm.write_text(sf.hashes_block(["A", "B", "e"], d))
    with pytest.raises(sf.Refused, match="registers the candidates"):
        sf.gate(["A", "B", "e"], d, test_md=tm, env=env)
    tm.write_text(sf.hashes_block(NAMES, d).replace("k: 7", "k: 3"))
    with pytest.raises(sf.Refused, match="records k"):
        sf.gate(NAMES, d, test_md=tm, env=env)
    # the rules' files and exam.py are among the hashes checked
    assert "research/quant/exam.py" in ok and "research/quant/pool-lp/strategies.py" in ok


def test_each_plugin_checks_its_frozen_file(tmp_path):
    for n, p in sf.PLUGINS.items():
        for rel, want in p.files:
            assert want and len(want) == 64, (n, rel)
    assert sf.frozen_check(NAMES)                                            # the repository's own copies
    root = tmp_path / "root"
    for rel in (sf.CANDIDATE, sf.SD300_MODEL):
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / rel, root / rel)
    assert sf.frozen_check(["A", "e"], root=root)
    # a CRLF checkout is the same file
    (root / sf.SD300_MODEL).write_bytes((ROOT / sf.SD300_MODEL).read_bytes().replace(b"\n", b"\r\n"))
    assert sf.frozen_check(["e"], root=root)
    (root / sf.CANDIDATE).write_text((ROOT / sf.CANDIDATE).read_text().replace("0.9339", "0.9338"))
    with pytest.raises(sf.Refused, match="candidate.json"):
        sf.frozen_check(["B"], root=root)
    assert NAMES == ["A", "B", "e", "late_poll99", "wild_early_gbm", "instant_pool_pos", "pool_scalp23"]
    assert sf.K == 7 and "k: 7" in sf.hashes_block(NAMES, None)
    assert "candidates: A B e late_poll99 wild_early_gbm instant_pool_pos pool_scalp23" in sf.hashes_block(NAMES, None)
    # the rules are the exact entries exam.py scored
    assert {p.finalist for p in sf.PLUGINS.values() if p.kind == "rule"} == {
        "late_poll99_tp17_day", "wild_early_gbm", "instant_pool_pos", "drained-pool scalp (x<=23, 3 s early)"}
    a = sf.list_plugins()
    assert all(n in a for n in NAMES) and all(h in a for p in sf.PLUGINS.values() for _, h in p.files)
    assert sf.parse_test_md("- candidates: A, B, e\n`" + "a" * 64 + "`  x/y.py\n") == (["A", "B", "e"],
                                                                                    {"x/y.py": "a" * 64})


def test_a_dry_run_refuses_the_final_exam_flag(tmp_path, monkeypatch):
    monkeypatch.setenv("QLAB_FINAL_EXAM", "1")
    monkeypatch.setattr(sf, "open_lab", lambda *a, **k: pytest.fail("the data was opened"))
    assert sf.main(["--data", str(tmp_path), "--days", "2026-09-22..2026-10-06"]) == 2


# ---------------------------------------------------------------------------------------------- the read


def test_the_shuffle_p_against_every_within_day_arrangement():
    rows = [{"day": "d1", "ret": v} for v in (10.0, -20.0, 5.0, 0.0)] + \
           [{"day": "d2", "ret": v} for v in (3.0, -1.0, -30.0, 2.0, 8.0)]
    skip = [False, True, False, False, False, False, True, True, False]
    rets = [r["ret"] for r in rows]

    def lift(s):
        kept = [x for x, f in zip(rets, s) if not f]
        return sum(kept) / len(kept) - sum(rets) / len(rets)

    real = lift(skip)
    hits = tot = 0
    for a in range(4):                                       # day 1: one of 4 skipped; day 2: two of 5
        for b in itertools.combinations(range(5), 2):
            s = [i == a for i in range(4)] + [i in b for i in range(5)]
            hits += lift(s) >= real - 1e-12
            tot += 1
    exact = hits / tot
    fr = sf.filter_read(rows, skip, k=3)
    assert abs(fr["ret"]["lift"] - real) < 1e-12
    assert abs(fr["ret"]["p"] - exact) < 0.012               # 10,000 shuffles: sd ~0.003
    assert fr["skip_share"] == pytest.approx(3 / 9)
    # same share within each day: a day whose buys are all skipped, beside one with none, can't move
    rows2 = [{"day": "d1", "ret": v} for v in (-5.0, -6.0)] + [{"day": "d2", "ret": v} for v in (4.0, 9.0)]
    fr2 = sf.filter_read(rows2, [True, True, False, False], k=3)
    assert fr2["ret"]["lift"] > 0 and fr2["ret"]["p"] == 1.0
    # seed 7: the same answer twice
    assert sf.filter_read(rows, skip, k=3)["ret"]["p"] == fr["ret"]["p"]


def test_the_read_of_a_good_filter_on_ret_and_ret_look():
    rng = random.Random(3)
    rows, skip = [], []
    for d in range(10):
        for i in range(40):
            bad = i % 4 == 0
            r = rng.gauss(-40 if bad else 2, 10)
            rows.append({"day": f"2026-10-{d + 7:02d}", "ret": r, "ret_look": r - 0.5 if i % 13 else float("nan"),
                         "grad": not bad})
            skip.append(bad)
    fr = sf.filter_read(rows, skip, k=3)
    assert fr["ret"]["p"] < 0.001 and fr["ret"]["lift"] > 5 and fr["ret"]["lo90"] > 0
    assert fr["ret_look"]["n"] < fr["ret"]["n"]               # the rows without a look price are left out there
    assert fr["holds"] and not fr["why_not"]
    assert fr["never_graduated_skipped"] == 1.0 and fr["never_graduated_kept"] == 0.0
    assert fr["ret"]["kept_mean"] == pytest.approx(np.mean([r["ret"] for r, s in zip(rows, skip) if not s]))
    # the top 1%: the n // 100 highest left out
    x = sorted(r["ret"] for r in rows)[:-4]
    kept = [r["ret"] for r, s in zip(rows, skip) if not s and r["ret"] <= x[-1]]
    assert fr["ret"]["lift_wo_top1pct"] == pytest.approx(np.mean(kept) - np.mean(x))


def test_the_holds_rule():
    k = sf.K                                                  # 7: three filters and four stand-alone rules
    assert sf.holds(0.007, 1.0, 4.0, 3.0, k) == (True, [])
    ok, why = sf.holds(0.0072, 1.0, 4.0, 3.0, k)             # under 0.05 / 3, but not under 0.05 / 7
    assert not ok and "0.05/7" in why[0]
    assert sf.holds(0.0072, 1.0, 4.0, 3.0, 3)[0]
    ok, why = sf.holds(0.001, -0.1, 4.0, 3.0, k)             # carried by the top 1%
    assert not ok and "top 1%" in why[0]
    ok, why = sf.holds(0.001, 1.0, 4.0, -0.2, k)             # the other sign at the look's fill
    assert not ok and "ret_look" in why[0]
    assert not sf.holds(float("nan"), 1.0, 4.0, 3.0, k)[0]
    assert not sf.holds(0.001, 1.0, 4.0, float("nan"), k)[0]
    # a stand-alone rule: P(mean <= 0) under 0.05 / 7 and the mean without the top 1% above zero
    assert sf.rule_holds(0.005, 0.2, k) == (True, [])
    assert not sf.rule_holds(0.01, 0.2, k)[0] and "0.05/7" in sf.rule_holds(0.01, 0.2, k)[1][0]
    assert not sf.rule_holds(0.001, -0.5, k)[0] and "top 1%" in sf.rule_holds(0.001, -0.5, k)[1][0]
    assert not sf.rule_holds(float("nan"), 1.0, k)[0]


def test_a_rules_read(monkeypatch):
    """exam.py's read through qlab.evaluate: P(mean <= 0) from 2,000 whole-day resamples (seed 7)."""
    q = _load("qlab_score_fresh_eval", QUANT / "qlab.py")
    rng = random.Random(2)
    good = [{"day": f"2026-10-{7 + d:02d}", "ret": rng.gauss(6, 4), "mint": f"m{d}{i}"} for d in range(10)
            for i in range(30)]
    r = sf.rule_read(q, good, sf.K)
    assert r["holds"] and r["p_mean_le_0"] == 0.0 and r["n"] == 300 and r["days_up"] == r["days"] == 10
    assert r["mean_reaches_goal"] and r["bar"] == pytest.approx(0.05 / 7)
    # a jackpot-led mean: positive, but not without its top 1%
    jack = [{"day": f"2026-10-{7 + d:02d}", "ret": -2.0, "mint": f"j{d}{i}"} for d in range(10) for i in range(30)]
    jack[5]["ret"] = jack[150]["ret"] = 2000.0
    r = sf.rule_read(q, jack, sf.K)
    assert r["mean"] > 0 and r["mean_wo_top1pct"] < 0 and not r["holds"]
    assert sf.rule_read(q, [], sf.K) == {"n": 0, "holds": False, "why_not": ["no trades"]}


def test_the_rolling_cut_uses_only_the_seven_days_before():
    rng = random.Random(5)
    day = 86400.0
    D = [rng.uniform(0, 20 * day) for _ in range(300)]
    s = [rng.gauss(0, 1) for _ in D]
    cuts = sf.rolling_cuts(D, s)
    for i in range(len(D)):
        prev = [s[j] for j in range(len(D)) if D[i] - 7 * day <= D[j] < D[i]]
        c, n = cuts[i]
        assert n == len(prev)
        assert (c is None and not prev) or abs(c - float(np.quantile(prev, 0.7))) < 1e-12
    first = min(range(len(D)), key=D.__getitem__)
    assert cuts[first] == (None, 0)
    # a later score, or one older than 7 days, never moves a cut
    i = max(range(len(D)), key=lambda j: (D[j] < 12 * day, D[j]))
    s2 = [v + (100.0 if (D[j] > D[i] or D[j] < D[i] - 7 * day) else 0.0) for j, v in enumerate(s)]
    assert sf.rolling_cuts(D, s2)[i] == cuts[i]
    # the cut is the earlier buys', so a buy can't lower its own bar
    s3 = list(s)
    s3[i] += 50.0
    assert sf.rolling_cuts(D, s3)[i] == cuts[i]


def test_the_linear_score_is_the_research_one():
    m = json.loads((ROOT / sf.SD300_MODEL).read_text())
    from memebot.strategy import sd300 as S

    model = S.Model(ROOT / sf.SD300_MODEL)
    rng = random.Random(1)
    feats = [{f["name"]: (None if rng.random() < 0.2 else rng.gauss(f["median"], f["iqr"] * 2))
              for f in m["features"]} for _ in range(50)] + [{}]
    got = sf.linear_scores(m, feats)
    for x, v in zip(feats, got):
        assert abs(model.score(x) - v) < 1e-9
    assert got[-1] == 0.0                                      # every feature at its median


def test_day_list():
    assert sf.day_list("2026-10-07..2026-10-16")[::9] == ["2026-10-07", "2026-10-16"]
    assert len(sf.day_list("2026-10-07:2026-10-16")) == 10
    assert sf.day_list("2026-10-09,2026-10-07") == ["2026-10-09", "2026-10-07"]


# ---------------------------------------------------------------------------------------------- a tiny data folder

DAYS = [f"2026-09-{d:02d}" for d in range(1, 11)]
S0 = 444_000_000


def _ts(day):
    return datetime.strptime(day, "%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp()


def _make(d, G):
    """Ten old days, six trigger coins a day: five whose look said "bought" and the book bought (eligible: the first
    of a day priced after the look, the others before it), and one the rule didn't buy. Even coins graduate 1,200 s
    after their trigger, odd ones never; their wallets come from one pool of 25, so the registries fill; each
    graduate's pool has the buyback agent and sellers (farmers)."""
    T0 = _ts(DAYS[0])

    def slot(t):
        return S0 + int(round((t - T0) / 0.4))

    rng = random.Random(11)
    curve, wal, pools, outs, lps = [], [], [], [], []
    for i, day in enumerate(DAYS):
        files = []
        for j in range(6):
            m = f"C{i}x{j}pump"
            created = _ts(day) + 3600 * (2 + 3 * j)
            t60 = created + 600
            look = t60 + 300
            g = t60 + 1200 if j % 2 == 0 else None
            curve.append({"kind": "c", "mint": m, "ts": t60, "px": 0.6 * G, "created": created, "t85": t60 + 200,
                          "g": g, "tape_vol": 1.0, "tape_n": 1, "k60": 1.0, "cfee60": 95, "seen_ts": t60 + 5,
                          "seen_px": 0.6 * G, "seen_high": 0.6 * G, "slot": None, "tx_index": None, "ord": None,
                          "sol": None, "is_buy": None, "day": day})
            end = g if g is not None else t60 + 3600
            t, o = created, 0
            while t < end:
                px = G * min(0.99, 0.3 + 0.7 * (t - created) / (end - created + 1))
                buy = rng.random() < (0.8 if t < look else 0.5)
                w = f"W{rng.randrange(25)}" if o else f"CR{i}{j}"
                sol = rng.uniform(0.1, 2.0)
                s = slot(t)
                curve.append({"kind": "t", "mint": m, "ts": float(int(t)), "px": px, "slot": s, "tx_index": 1,
                              "ord": s * 10, "sol": sol, "is_buy": buy, "day": day})
                wal.append({"mint": m, "ts": float(int(t)), "slot": s, "tx_index": 1, "ord": s * 10, "wallet": w,
                            "is_buy": buy, "sol": sol, "tok": sol / px, "px": px, "done": False, "k": 1.0,
                            "cfee": 95, "day": day})
                t += rng.uniform(5, 40)
                o += 1
            if g is not None:
                for k in range(40):
                    tt = g + 1 + 8 * k
                    who, buy = ("AGENT", True) if k % 2 == 0 else (f"W{(i + k) % 25}", False)
                    pools.append({"mint": m, "ts": tt + 1.0, "slot": slot(tt), "tx_index": 2, "is_buy": buy,
                                  "sol": 0.62, "tok": 0.62 / (1.2 * G), "wallet": who, "pool": "P" + m})
            files.append({"kind": "c", "mint": m, "look": ["bought" if j < 5 else "late", look]})
            if j == 5:                                       # a trigger coin the rule didn't buy
                continue
            entry = look + (5 if j == 0 else 1)
            outs.append({"mint": m, "day": day, "bought": True, "decision": "bought", "eligible": True,
                         "ret": rng.gauss(10 if g else -30, 5), "ret_fixed": 0.0, "reason": "x",
                         "entry_ts": entry, "entry_px": 0.9 * G, "exit_ts": entry + 600, "grad": g is not None})
            lps.append({"mint": m, "day": day, "look_px": 0.91 * G})
        (d / "days").mkdir(parents=True, exist_ok=True)
        (d / "days" / f"day_{day}.json.gz").write_bytes(gzip.compress(json.dumps(files).encode()))
    cv = pd.DataFrame(curve)
    wl = pd.DataFrame(wal)
    for sub, df in (("curve", cv), ("wallets", wl)):
        (d / sub).mkdir(exist_ok=True)
        for day, x in df.groupby("day"):
            x.drop(columns=["day"]).to_parquet(d / sub / f"day_{day}.parquet", index=False)
    (d / "pools").mkdir(exist_ok=True)
    pd.DataFrame(pools).to_parquet(d / "pools" / "swap_20260901T000000.parquet", index=False)
    pd.DataFrame(outs).to_parquet(d / "outcomes_discovery.parquet", index=False)
    pd.DataFrame(lps).to_parquet(d / "look_prices_discovery.parquet", index=False)


@pytest.fixture
def lab(tmp_path, monkeypatch):
    d = tmp_path / "data"
    monkeypatch.setenv("QLAB_DATA", str(d))
    monkeypatch.setenv("QLAB_HOLDOUT_FROM", "2099-12-31")
    monkeypatch.delenv("QLAB_FINAL_EXAM", raising=False)
    for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
        monkeypatch.setenv(k, "1")
    q = _load("qlab_score_fresh_test", QUANT / "qlab.py")
    monkeypatch.setitem(sys.modules, "qlab", q)                # what score_fresh and the research modules import
    _make(d, q.G)
    return q


def _args(d, **kw):
    a = argparse.Namespace(data=str(d), days="2026-09-08..2026-09-10", also="2026-09-10..2026-09-10",
                           candidates=["A", "B", "e"], rows_out=None, rebuild_outcomes=False, threads=1,
                           memory=1.0, out=None)
    for k, v in kw.items():
        setattr(a, k, v)
    return a


def test_the_pipeline_on_a_tiny_data_folder(lab, tmp_path):
    """The three filters end to end (the rules need the real data: the dry run on the old days covers them)."""
    res = sf.run(_args(lab.DATA, rows_out=str(tmp_path / "rows.parquet")), log=lambda *a, **k: None)
    assert res["mode"].startswith("dry run") and res["k"] == 7 and res["days"] == DAYS[7:]
    assert res["bar"] == pytest.approx(0.05 / 7)
    assert res["outcomes"]["built"] is False                    # the folder's own outcomes, not rebuilt
    assert res["decisions"]["eligible_scored"] == 15 and res["decisions"]["eligible_lookback"] > 0
    assert res["base"]["n"] == 15 and set(res["holds"]) == {"A", "B", "e"}
    for n in ("A", "B", "e"):
        fr = res["filters"][n]
        assert fr["n"] == 15 and 0 <= fr["skip_share"] <= 1 and "holds" in fr and "also" in fr
        assert fr["ret"]["n"] == 15 and fr["ret_look"]["n"] == 15
    b = pd.DataFrame(res["buys"])
    assert (b["e_cut_n"] > 0).all()                             # the look-back days fed every cut
    assert ((b["B_skip"]) >= (b["A_skip"])).all()               # B is A or the farmers
    rows = pd.read_parquet(tmp_path / "rows.parquet")
    assert rows["A:x_known_b"].notna().any() and rows["e:x_known_b"].notna().any()
    assert (rows["f:f_farm_held"].dropna() > 0).any()           # the pool sellers are farmers on later coins
    assert "e:x_cr_n" not in rows                               # (e) has no creator
    assert sf.report(res).startswith("DRY RUN")


def test_the_features_are_causal(lab, tmp_path):
    """A trade after D - 1 s, or a registry coin whose outcome is public only after D - 1 s, changes nothing."""
    ds = lab.days("discovery")
    c = lab.con(threads=1, memory_gb=1)
    looks, reg_looks = sf.day_file_looks(lab, ds)
    df, moved = sf.decisions(lab, ds, looks)
    assert moved == 0
    co = sf.triggers(lab, ds, c)
    log = lambda *a, **k: None   # noqa: E731
    regA, mcA = sf.registry_full(lab, ds, co, c, log)
    regE, mcE = sf.registry_tape(lab, ds, reg_looks, co, c, log)
    fa = sf.farm_facts(lab, co, 0, 1e12, c, log)
    el = df[df["eligible"]]
    one = el[el["day"] == DAYS[8]].head(2)
    f0 = sf.features(lab, one, regA, mcA, regE, mcE, fa, c, log)
    # the registry's rows: none on record before its own R
    assert len(regA) and len(regE) and (regA.R > 0).all()
    # trades after the decision, added to the wallets file, change no feature
    p = lab.DATA / "wallets" / f"day_{DAYS[8]}.parquet"
    w = pd.read_parquet(p)
    late = []
    for r in one.itertuples():
        for k in range(30):
            late.append({**w[w["mint"] == r.mint].iloc[-1].to_dict(), "ts": float(r.D) - 0.5 + k, "wallet": f"W{k}",
                         "ord": 10**12 + k, "is_buy": True, "tok": 1e9})
    pd.concat([w, pd.DataFrame(late)]).sort_values(["mint", "ord"]).to_parquet(p, index=False)
    f1 = sf.features(lab, one, regA, mcA, regE, mcE, fa, c, log)

    def same(a, b):
        return a.keys() == b.keys() and all((x != x and y != y) or x == y for x, y in zip(a.values(), b.values()))

    for k in f0:
        assert same(f0[k]["A"], f1[k]["A"]) and same(f0[k]["e"], f1[k]["e"])
        assert f0[k]["f_farm_held"] == f1[k]["f_farm_held"] or (f0[k]["f_farm_held"] != f0[k]["f_farm_held"])
    # a registry row is seen only once its coin's outcome is public (R < D - 1 s), and only for 7 days
    r = one.iloc[0]
    cut = float(r.D) - 1
    vis = (regA.R < cut) & (regA.R >= cut - 7 * 86400)
    assert vis.any() and (~vis).any()
    import ng_x2 as X

    wc = pd.read_parquet(p)
    wc = wc[(wc["mint"] == r.mint) & (wc["ts"] <= cut)].sort_values("ord")
    wh, net, tb, code = sf._own(wc)
    base = X.lookup(regA, wh, net, net.sum(), tb > 0, int(code[0]), mcA.get(r.mint, -1), cut)
    shifted = sf.Reg(regA.wh, regA.mc, np.where(vis, cut + 10, regA.R), regA.grad, np.zeros(len(regA)), regA.sold,
                     regA.cr)
    nothing = X.lookup(shifted, wh, net, net.sum(), tb > 0, int(code[0]), mcA.get(r.mint, -1), cut)
    assert base["x_known_b"] > 0 and nothing["x_known_b"] == 0.0


def test_the_look_is_keyed_by_mint_and_day(lab):
    """A coin that triggers again on a later day keeps its own day's look (the audit's A4): qlab's coins() would take
    the later one."""
    m = "C7x0pump"
    p = lab.DATA / "days" / f"day_{DAYS[9]}.json.gz"
    rows = json.loads(gzip.decompress(p.read_bytes()))
    rows.append({"kind": "c", "mint": m, "look": ["bought", _ts(DAYS[9]) + 50.0]})
    p.write_bytes(gzip.compress(json.dumps(rows).encode()))
    looks, _ = sf.day_file_looks(lab, DAYS)
    df, moved = sf.decisions(lab, DAYS, looks)
    r = df[(df["mint"] == m) & (df["day"] == DAYS[7])].iloc[0]
    assert looks[(m, DAYS[9])][1] == _ts(DAYS[9]) + 50.0
    assert r["look_ts"] < _ts(DAYS[8]) and r["D"] == r["look_ts"] < r["entry_ts"] - 2.0
    assert moved == 1                          # qlab's mint-keyed look would have put D at the entry's - 2 s
