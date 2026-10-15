"""Oct 16: pump.fun put its old coin list behind a browser check (the home PC saw no BOOST triggers for 16 h) and its
coin records stopped carrying the curve's reserves. The scanner reads the "graduating" board, and the curve of each
coin it is about to judge is read on-chain: the standard-curve check and the Mayhem flag come from the chain."""

import base64
import struct

import pytest

from memebot.constants import PUMP_CURVE_K, PUMP_GRADUATION_MCAP_SOL
from memebot.data.pool_price import CurvePrice, decode_curve

from .test_boost import FakeScanApi, boost_engine, coin


def board_row(mint, frac, **kw):
    """A board row: pump.fun's fields, no reserves (as on Oct 16)."""
    c = coin(mint, frac=frac)
    c.pop("virtual_sol_reserves"), c.pop("virtual_token_reserves")
    c.update(program="pump", quote_mint="11111111111111111111111111111111", total_supply=10**15)
    c.update(kw)
    return c


class Chain:
    def __init__(self, curves):
        self.curves, self.asked = curves, []

    async def curve_prices(self, mints):
        self.asked.append(list(mints))
        return {m: self.curves[m] for m in mints if m in self.curves}


def curve_at(frac, mayhem=False, complete=False):
    price = frac * PUMP_GRADUATION_MCAP_SOL / 1e9
    return CurvePrice(price, (PUMP_CURVE_K * price) ** 0.5, complete, 0, mayhem)


async def test_board_rows_become_triggers_once_the_chain_confirms_the_curve():
    eng = boost_engine([10.0] * 20)
    eng.boost_api = FakeScanApi([board_row("A", 0.62), board_row("B", 0.63), board_row("C", 0.66),
                                 board_row("LOW", 0.40)])

    async def scan():
        return eng.boost_api.coins, "board"
    eng.boost_api.scan_coins = scan
    # A: a standard curve; B: the chain doesn't confirm it (another curve, or not readable yet); C: a Mayhem coin
    eng.pool_prices = Chain({"A": curve_at(0.62), "C": curve_at(0.66, mayhem=True)})
    await eng.boost_once()
    got = {t.mint: t for t in eng.shadow.trades if t.mint in ("A", "B", "C", "LOW")}
    assert set(got) == {"A", "C"}
    assert eng.pool_prices.asked[0] == ["A", "B", "C"]               # one request, only coins at the trigger level
    assert got["A"].features["scan_source"] == "board" and not got["A"].features["mayhem"]
    assert got["C"].features["mayhem"]                                  # the flag the board doesn't carry
    # fields the board leaves out read as unknown, not as "no"
    f = got["A"].features
    assert f["twitter"] is None and f["creator_named"] is None and f["replies"] is None
    # B is read again only after a minute (the buys' own price reads aside), then triggers once the chain confirms it
    n = len(eng.pool_prices.asked)
    eng.clock.advance(5)
    await eng.boost_once()
    assert not any("B" in a for a in eng.pool_prices.asked[n:])
    eng.pool_prices.curves["B"] = curve_at(0.63)
    eng.clock.advance(60)
    await eng.boost_once()
    assert ["B"] in eng.pool_prices.asked[n:] and any(t.mint == "B" for t in eng.shadow.trades)


async def test_a_curve_that_completed_is_no_trigger_and_no_reader_falls_back_to_pumpfuns_fields():
    eng = boost_engine([10.0] * 20)
    rows = [board_row("G", 0.9), board_row("P", 0.64), board_row("X", 0.64, total_supply=2 * 10**15)]

    async def scan():
        return rows, "board"
    eng.boost_api.scan_coins = scan
    eng.pool_prices = Chain({"G": curve_at(0.9, complete=True)})
    await eng.boost_once()
    assert not any(t.mint == "G" for t in eng.shadow.trades)
    # no on-chain reader: pump.fun's own program and its 1B supply stand in (a real buy still checks the chain)
    eng = boost_engine([10.0] * 20)
    rows = [board_row("P", 0.64), board_row("X", 0.64, total_supply=2 * 10**15)]
    eng.boost_api.scan_coins = scan
    eng.pool_prices = None
    await eng.boost_once()
    mints = {t.mint for t in eng.shadow.trades}
    assert "P" in mints and "X" not in mints


def test_the_mayhem_flag_is_read_from_the_curve():
    def raw(flag):
        v_sol = 50.0
        v_tok = PUMP_CURVE_K / v_sol
        b = bytearray(166)
        struct.pack_into("<5Q", b, 8, int(v_tok * 1e6), int(v_sol * 1e9), 0, 0, 10**15)
        b[81] = flag
        return base64.b64encode(bytes(b)).decode()
    assert decode_curve(raw(1)).mayhem and not decode_curve(raw(0)).mayhem
    assert decode_curve(raw(0)).price_sol == pytest.approx(50.0 / (PUMP_CURVE_K / 50.0), rel=1e-6)
