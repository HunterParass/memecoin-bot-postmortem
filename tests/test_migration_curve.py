"""Post-graduation price curves (the data that checks the 7-minute BOOST wait)."""

from memebot.analysis.migration_curve import MigrationCurveRecorder, cheapest_minute, curve_summary
from memebot.cli import main
from memebot.data.pumpportal import PumpMigration
from memebot.portfolio.store import Store

from .conftest import make_snapshot
from .test_engine import make_engine

T0 = 1_790_000_000.0


class CurveMarket:
    """Price rises during the BOOST window, then falls back until minute 8, then recovers."""

    def __init__(self):
        self.now = T0
        self.down = False

    async def snapshots(self, mints, enrich=True):
        if self.down:
            return {}
        minute = int((self.now - T0) // 60)
        shape = 1.0 + (0.03 * minute if minute <= 5 else 0.15 - 0.06 * min(minute - 5, 3) + 0.01 * max(0, minute - 8))
        return {m: make_snapshot(m, now=self.now, price_usd=shape * (1 + 0.001 * i)) for i, m in enumerate(mints)}


async def test_recorder_builds_the_curve_and_finds_the_cheapest_minute(tmp_path):
    store = Store(str(tmp_path / "j.db"))
    rec = MigrationCurveRecorder(store, minutes=15)
    market = CurveMarket()
    for i in range(25):
        rec.on_migration(f"G{i}", T0)
    for minute in range(0, 17):
        market.now = T0 + minute * 60 + 5
        await rec.update(market, market.now)
    assert not rec.tracked                                # done after 15 minutes
    points = curve_summary(store)
    by_min = {p.minute: p for p in points}
    assert by_min[5].median_pct > 10 and by_min[8].median_pct < by_min[5].median_pct
    assert cheapest_minute(points).minute == 8
    store.close()
    assert main(["migration-curve", "--db", str(tmp_path / "j.db")]) == 0


async def test_recorder_skips_outages_and_caps_tracking():
    store = Store(":memory:")
    rec = MigrationCurveRecorder(store, max_tracked=2)
    for m in ("A", "B", "C"):
        rec.on_migration(m, T0)
    assert set(rec.tracked) == {"A", "B"}
    market = CurveMarket()
    market.down = True
    market.now = T0 + 65
    assert await rec.update(market, market.now) == 0 and not rec.recorded["A"]   # retried, not gapped
    market.down = False
    assert await rec.update(market, market.now) == 2


async def test_engine_records_graduations_it_sees():
    eng, market, clock = make_engine()
    await eng.on_pump_event(PumpMigration(mint="GRAD", signature="s", pool="pump-amm", ts=clock.now()))
    clock.advance(65)
    assert await eng.record_migration_curves_once() == 1
    assert eng.store.query("SELECT COUNT(*) n FROM migration_curves")[0]["n"] == 1
