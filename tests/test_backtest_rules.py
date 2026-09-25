"""Backtest rules added in research round 3, the compare table, and wall-aware exits on candles."""

from memebot.backtest.candles import (
    FlushReversalRule,
    MigrationRule,
    PoolHistory,
    _simulate_trade,
    compare_rules,
    load_dir,
)
from memebot.cli import main
from memebot.config import Config, ExitConfig
from memebot.risk.costs import CostModel

from .test_backtest import candles_from_closes

START = 1_790_000_000


def test_migration_rule_timing_and_data_requirements():
    # buyers from the start: the only difference between the two rules is how long they wait
    c = candles_from_closes([0.8 * 1.03 ** i for i in range(60)], vol=1_000)
    ph = PoolHistory("p", "p", None, START, 100_000, c)
    early, late = MigrationRule(min_minutes=4), MigrationRule(min_minutes=7)
    assert early.prepare(ph) and late.prepare(ph)
    first_early = next(i for i in range(len(c)) if early.signal(c, i))
    first_late = next(i for i in range(len(c)) if late.signal(c, i))
    assert (c[first_early][0] + 60 - START) / 60 < 7 <= (c[first_late][0] + 60 - START) / 60
    late_data = PoolHistory("q", "q", None, START - 3600, 100_000, c)       # candles start an hour after opening
    assert not MigrationRule().prepare(late_data)
    collapsing = candles_from_closes([1.0] + [1.0 * 0.9 ** i for i in range(1, 40)], vol=1_000)
    rule = MigrationRule(min_minutes=4)
    rule.prepare(PoolHistory("r", "r", None, START, 100_000, collapsing))
    assert not any(rule.signal(collapsing, i) for i in range(len(collapsing)))



def test_migration_rule_drop_from_first_filter_is_optional():
    # dumps 70% after graduation, then recovers: the replay's best trades looked like this
    closes = [1.0, 0.6, 0.3] + [0.3 * 1.15 ** i for i in range(1, 30)]
    c = candles_from_closes(closes, vol=1_000)
    ph = PoolHistory("v", "v", None, START, 100_000, c)
    default, strict = MigrationRule(), MigrationRule(max_drop_from_first_pct=60)
    assert default.prepare(ph) and strict.prepare(ph)
    assert any(default.signal(c, i) for i in range(len(c)))
    assert not any(strict.signal(c, i) for i in range(len(c)))

def flush_candles(spike_volume=True, recover=0.45):
    closes = [1.0 + 0.002 * (i % 3) for i in range(40)]
    c = candles_from_closes(closes, vol=1_000)
    t = c[-1][0]
    vol = 20_000 if spike_volume else 1_000
    lows = [0.85, 0.65, 0.55]
    prev = c[-1][4]
    for k, low in enumerate(lows):                     # three red flush candles
        t += 60
        c.append([t, prev, prev, low * 0.98, low, vol])
        prev = low
    t += 60
    bottom = min(x[3] for x in c[-3:])
    close = bottom + recover * (1.004 - bottom)
    c.append([t, prev, close, prev * 0.99, close, 5_000])  # green recovery candle
    return c


def test_flush_reversal_rule():
    rule = FlushReversalRule()
    c = flush_candles()
    assert rule.signal(c, len(c) - 1)
    assert not rule.signal(flush_candles(spike_volume=False), len(c) - 1)   # no forced selling
    assert not rule.signal(flush_candles(recover=0.1), len(c) - 1)          # no bounce yet
    assert not rule.signal(flush_candles(recover=0.95), len(c) - 1)         # already fully back


def test_take_profits_below_walls_on_candles():
    # entry at $52k market cap (1B supply); high reaches 1.92x ($100k) but never 2x
    p0 = 0.000052
    closes = [p0] * 3 + [p0 * (1 + 0.1 * i) for i in range(1, 10)] + [p0 * 1.8] * 20
    c = candles_from_closes(closes)
    for row in c:
        row[2] = min(row[2], p0 * 1.92)
    costs = CostModel(Config().execution)
    plain = _simulate_trade(c, 1, ExitConfig(), costs, 0.1, 117.0, 500_000, "migration")
    walls = _simulate_trade(c, 1, ExitConfig(front_run_walls=True), costs, 0.1, 117.0, 500_000, "migration")
    assert "take profit 1" not in plain.exit_reason
    assert walls.pnl_sol > plain.pnl_sol          # banked half near the wall instead of riding it back


def test_compare_rules_table(tmp_path):
    PoolHistory("f", "f", None, None, 300_000, flush_candles() + candles_from_closes([0.8] * 60)).save(tmp_path / "f.json")
    closes = [1.0, 0.9, 0.8, 0.75, 0.72, 0.7] + [0.7 * 1.02 ** i for i in range(1, 120)]
    PoolHistory("m", "m", None, START, 100_000, candles_from_closes(closes, vol=1_000)).save(tmp_path / "m.json")
    rows = compare_rules(load_dir(tmp_path), Config())
    names = [r.name for r in rows]
    assert names == ["momentum", "base", "migration (min 4)", "migration (min 7)", "flush", "survivor (min 20)",
                     "macd (viral 86%)"]
    assert next(r for r in rows if r.name == "flush").trades >= 1
    assert next(r for r in rows if r.name == "migration (min 7)").trades >= 1
    assert main(["backtest", "--dir", str(tmp_path), "--compare", "--front-run-walls"]) == 0
    assert main(["backtest", "--dir", str(tmp_path), "--rule", "flush"]) == 0
    assert main(["backtest", "--dir", str(tmp_path), "--rule", "macd"]) == 0
    assert main(["backtest", "--dir", str(tmp_path), "--rule", "migration", "--min-minutes", "4"]) == 0


def test_survivor_rule_needs_an_intact_first_20_minutes():
    from memebot.backtest.candles import SurvivorRule

    steady = candles_from_closes([1.0 + 0.01 * i for i in range(60)], vol=1_000)
    dipped = candles_from_closes([1.0, 0.7] + [0.8 + 0.01 * i for i in range(58)], vol=1_000)
    for c, expect in ((steady, True), (dipped, False)):
        rule = SurvivorRule()
        assert rule.prepare(PoolHistory("p", "p", None, START, 100_000, c))
        hits = [i for i in range(len(c)) if rule.signal(c, i)]
        assert bool(hits) is expect
        if hits:
            assert hits == [19]                     # exactly once, at minute 20


def test_macd_rule_needs_a_cross_below_zero_in_an_uptrend():
    from memebot.backtest.candles import MacdRule

    # long steady uptrend (above the 200 average), a dip that turns MACD negative, then the turn up
    closes = [1.0 * 1.002 ** i for i in range(260)]
    closes += [closes[-1] * 0.995 ** k for k in range(1, 16)]
    closes += [closes[-1] * 1.004 ** k for k in range(1, 20)]
    c = candles_from_closes(closes, vol=1_000)
    ph = PoolHistory("m", "m", None, START, 100_000, c)
    rule = MacdRule()
    assert rule.prepare(ph)
    hits = [i for i in range(len(c)) if rule.signal(c, i)]
    assert hits and all(i > 260 for i in hits)                     # only after the dip turns up
    assert all(rule._macd[i] < 0 for i in hits)
    down = candles_from_closes([1.0 * 0.998 ** i for i in range(300)], vol=1_000)
    rule.prepare(PoolHistory("d", "d", None, START, 100_000, down))
    assert not any(rule.signal(down, i) for i in range(len(down)))  # below the 200 average: never
