"""What the Oct 22 live paper smoke run found, before the home PC's update."""

from memebot.constants import PUMP_GRADUATION_MCAP_SOL

from .test_boost import NOW
from .test_review_oct21b import engine


class Reader:
    def __init__(self):
        self.asked = []

    async def curve_prices(self, mints):
        self.asked.append(list(mints))
        return {}                                                        # the chain answered without these curves


async def test_another_launchpads_coins_arent_read_on_chain_and_an_empty_answer_waits_a_minute():
    eng, _ = engine()
    eng.pool_prices = r = Reader()
    eng._opp_scan(NOW, "scans")
    mcap = 0.9 * PUMP_GRADUATION_MCAP_SOL
    coins = [{"mint": "PUMP1", "market_cap": mcap, "program": "pump"},
             {"mint": "DBC1", "market_cap": mcap, "program": "meteora_dbc"}]
    await eng._scan_curves(coins, NOW)
    assert r.asked == [["PUMP1"]]                                       # the Meteora coin: never a pump.fun curve
    await eng._scan_curves(coins, NOW + 5)
    assert r.asked == [["PUMP1"]]                                       # read again only after SCAN_CURVE_RETRY_S
    await eng._scan_curves(coins, NOW + 61)
    assert r.asked == [["PUMP1"], ["PUMP1"]] and eng._opp_up["curve_missing"] == 2
