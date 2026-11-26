"""The level test's per-buy line (#347, AMENDED NOV 26, the owner's yes; research/quant/round3/weakest): beside the
registered points-a-trigger number, each level's per-buy lift against same-share random skips of 85%'s buys. A level
that only buys fewer coins of a losing rule must read "not better than random skips", a level that really buys
better must read "better", the registered number and verdict must not move, and nothing new may print before the
registered read."""

import importlib.util
import random
from pathlib import Path

spec = importlib.util.spec_from_file_location(
    "entry_level_lift", Path(__file__).resolve().parent.parent / "research" / "entry_level_test.py")
etest = importlib.util.module_from_spec(spec)
spec.loader.exec_module(etest)
etest.DRAWS = 400
etest.LIFT_DRAWS = 1000

A87, A90 = "buy at 87.5%", "buy at 90%"
DAY = 86400.0
T0 = etest.NOT_BEFORE + 2 * DAY


def side(ret, ef=0.88, tg=60.0, grad=True):
    return {"ret": ret, "entry_frac": ef, "to_grad_s": tg, "grad": grad}


NONE = {"ret": None}


def window(keep87, n_days=28, per_day=10, seed=3):
    """A losing rule: 30% of 85%'s buys die (-100), the rest make +10 (-23 a buy). 87.5% buys the coins keep87 picks,
    at 85%'s value; 90% is 85% again (no difference)."""
    rng = random.Random(seed)
    days = [etest.day_of(T0 + i * DAY) for i in range(n_days)]
    rows = []
    for d in days:
        for _ in range(per_day):
            dead = rng.random() < 0.3
            v = -100.0 if dead else 10.0
            rows.append((d, {etest.BASE: side(v, ef=0.86), A87: side(v) if keep87(rng, dead) else NONE,
                             A90: side(v, ef=0.91)}))
    return rows, days


def lift_line(lines, level="87.5%"):
    return next(x for x in lines if x.strip().startswith(f"{level}: ") and "per-buy lift" in x)


def test_a_pure_volume_effect_wins_the_registered_number_but_reads_not_better_than_random():
    rows, days = window(lambda rng, dead: rng.random() < 0.5)       # half the buys, at random
    verdict, lines = etest.entry_test(rows, 0, days, [], True)
    assert verdict.startswith("87.5% WINS")                           # the registered number: buying less "wins"
    line = lift_line(lines)
    assert "not better than random skips" in line
    r = etest.per_buy_lift(rows, days, etest._draws(len(days)), A87)
    assert abs(r["lift"]) < 8 and r["p"] >= etest.LIFT_P and r["lo"] < 0 < r["hi"]
    assert any(x.strip().startswith("how to read it: a WINS whose per-buy lift doesn't beat the random skips at "
                                    "p < 0.05 is buying less, not buying better") for x in lines)


def test_a_real_per_buy_edge_reads_better_than_random():
    rows, days = window(lambda rng, dead: not dead)                   # skips exactly the dying coins
    verdict, lines = etest.entry_test(rows, 0, days, [], True)
    assert verdict.startswith("87.5% WINS")
    assert "better than random skips" in lift_line(lines) and "not better" not in lift_line(lines)
    r = etest.per_buy_lift(rows, days, etest._draws(len(days)), A87)
    assert r["mean_level"] == 10.0 and r["lift"] > 20 and r["lo"] > 0
    assert r["p"] == 1 / (1 + etest.LIFT_DRAWS)                       # no random skip did as well


def test_the_registered_number_and_verdict_dont_move(monkeypatch):
    cases = [window(lambda rng, dead: rng.random() < 0.5), window(lambda rng, dead: not dead),
             window(lambda rng, dead: True), window(lambda rng, dead: dead)]
    with_line = [etest.entry_test(r, 0, d, [], True) for r, d in cases]
    monkeypatch.setattr(etest, "lift_lines", lambda *a, **k: [])
    without = [etest.entry_test(r, 0, d, [], True) for r, d in cases]
    for (v1, l1), (v2, l2) in zip(with_line, without):
        assert v1 == v2
        assert [x for x in l1 if x not in l2] == [x for x in l1 if "per-buy lift" in x or "beside the verdict" in x
                                                  or x.strip().startswith("how to read it")]
        assert [x for x in l1 if x in l2] == l2                       # every registered line, in the same order


def test_nothing_new_prints_before_the_registered_read():
    rows, days = window(lambda rng, dead: not dead)
    for v, lines in (etest.entry_test(rows, 0, days[:20], [], False),     # the window not closed
                     etest.entry_test(rows, 30, days, [], True)):          # over 5% unresolved
        assert v == "INSUFFICIENT"
        text = "\n".join(lines)
        assert "per-buy" not in text and "beside the verdict" not in text and "how to read" not in text
        assert "+" not in text                                             # no outcome at all, as before


def test_a_level_that_buys_more_has_no_skip_to_compare_with():
    rows, days = window(lambda rng, dead: True)
    rows = [(d, {**s, etest.BASE: NONE if i % 4 == 0 else s[etest.BASE]}) for i, (d, s) in enumerate(rows)]
    r = etest.per_buy_lift(rows, days, etest._draws(len(days)), A87)
    assert r["n_level"] > r["n_base"] and r["p"] is None
    lines = etest.lift_lines(rows, days, etest._draws(len(days)))
    assert "buys more coins than 85%, so there is no skip to compare with" in lift_line(lines)


def test_the_null_is_seeded_and_handles_thin_days():
    rows, days = window(lambda rng, dead: rng.random() < 0.6)
    # one day where 85% bought nothing and 87.5% bought one coin: drawn from all of 85%'s buys
    rows = [(d, {**s, etest.BASE: NONE}) if d == days[0] else (d, s) for d, s in rows]
    rows.append((days[0], {etest.BASE: NONE, A87: side(5.0), A90: NONE}))
    a = etest.per_buy_lift(rows, days, etest._draws(len(days)), A87)
    b = etest.per_buy_lift(rows, days, etest._draws(len(days)), A87)
    assert a == b and a["p"] is not None and 0 < a["p"] <= 1                 # seed 7: the same p every run
    assert (etest.LIFT_SEED, etest.LIFT_P) == (7, 0.05)
    spec2 = importlib.util.spec_from_file_location("entry_level_lift_fresh", spec.origin)
    fresh = importlib.util.module_from_spec(spec2)
    spec2.loader.exec_module(fresh)
    assert fresh.LIFT_DRAWS == 10_000                                         # 10,000 shuffles as amended


def test_no_counted_buy_at_a_level_says_so():
    rows, days = window(lambda rng, dead: False)
    lines = etest.lift_lines(rows, days, etest._draws(len(days)))
    assert any("87.5%: no counted buys at this level or at 85%: no per-buy lift" in x for x in lines)


def test_the_read_prints_the_line_beside_the_registered_verdict(tmp_path, monkeypatch, capsys):
    from .test_entry_level_test import write_journal

    monkeypatch.setattr(etest, "MIN_TRIGGERS", 60)
    _, cfg = write_journal(tmp_path)
    assert etest.main(["--config", str(cfg)]) == 0                    # what /research levels runs
    out = capsys.readouterr().out
    assert "  VERDICT: 90% WINS" in out and "84 triggers (0 unresolved" in out   # as registered
    # the registered line, then the new one beside it, then the verdict (at the audited costs: +10% / +25% re-costed)
    assert out.index("90% minus 85%: +15.47 points a trigger") < out.index("beside the verdict") < out.index("VERDICT")
    line = next(x for x in out.splitlines() if x.strip().startswith("90%: 84 buys"))
    assert "against 85%'s 84 at +13.44% (100% as many): per-buy lift +15.47" in line
    assert line.endswith("p 0.0010, better than random skips") and "how to read it" in out
