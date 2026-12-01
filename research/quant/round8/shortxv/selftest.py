"""Checks on made-up prices (no download needed): round8/shortnew/selftest.py checks 1-12 unchanged, plus this
study's helpers (venue fee and margin, sizing, bootstrap, name filter). Usage: python -I selftest.py"""
import sys
from datetime import date, timedelta

import numpy as np
import pandas as pd

sys.path.insert(0, __import__("os").path.dirname(__file__))
from common import MMR, PERP_FEE  # noqa: E402
from engine import Perp, run_basket, short_trade, ts, week_slice  # noqa: E402

D0 = date(2024, 1, 1)


def perp(closes, highs=None, opens=None, vol=200e6, funding=None, first=None):
    days = [D0 + timedelta(days=i) for i in range(len(closes))]
    c = np.array(closes, float)
    k = pd.DataFrame({"open": opens if opens is not None else np.r_[c[0], c[:-1]],
                      "high": highs if highs is not None else c, "low": c, "close": c,
                      "quote_volume": vol}, index=days)
    fu = None
    if funding is not None:
        t = [ts(D0) + pd.Timedelta(hours=8 * i) for i in range(len(closes) * 3)]
        fu = pd.DataFrame({"t": t, "rate": funding})
    return Perp(k, fu, first or days[0] - timedelta(days=400))


def close(a, b, tol=1e-9):
    assert abs(a - b) < tol, (a, b)


def main():
    cost = PERP_FEE + 0.0002  # >= $100M volume, an old perp
    # 1. flat price: lose only the costs
    r = short_trade(perp([100] * 20), D0 + timedelta(days=1), 7)
    close(r["ret"], -2 * cost)
    # 2. price falls 10%: gain 10% minus costs (exit cost on the smaller notional)
    r = short_trade(perp([100, 100] + [90] * 18), D0 + timedelta(days=1), 7)
    close(r["ret"], 1 - 0.9 - cost - cost * 0.9)
    # 3. 2x leverage doubles it
    r2 = short_trade(perp([100, 100] + [90] * 18), D0 + timedelta(days=1), 7, lev=2)
    close(r2["ret"], 2 * (1 - 0.9 - cost - cost * 0.9))
    # 4. an intraday spike to 1.95x liquidates a 1x short even if the close comes back
    h = [100] * 20
    h[4] = 195
    r = short_trade(perp([100] * 20, highs=h), D0 + timedelta(days=1), 7)
    assert r["liquidated"] and r["ret"] == -1.0
    # 5. a spike to 1.85x does not (x_liq ~ 1.905), but does at 2x (x_liq ~ 1.43)
    h[4] = 185
    assert not short_trade(perp([100] * 20, highs=h), D0 + timedelta(days=1), 7)["liquidated"]
    assert short_trade(perp([100] * 20, highs=h), D0 + timedelta(days=1), 7, lev=2)["liquidated"]
    # 6. the +50% stop fills at 1.5 (forced slippage 2x bucket, floor 0.25%)
    r = short_trade(perp([100] * 20, highs=h), D0 + timedelta(days=1), 7, stop=1.5)
    assert r["reason"] == "stop"
    close(r["ret"], 1 - 1.5 - cost - (PERP_FEE + 0.0025) * 1.5)
    # 7. a gap open above the stop fills at the open
    o = [100.0] * 20
    o[4], h[4] = 170, 175
    r = short_trade(perp([100] * 20, highs=h, opens=o), D0 + timedelta(days=1), 7, stop=1.5)
    assert r["reason"] == "stop (gap)"
    close(r["ret"], 1 - 1.7 - cost - (PERP_FEE + 0.0025) * 1.7)
    # 8. funding: +0.01% every 8 hours, flat price, 7 days -> the short receives 21 settlements
    r = short_trade(perp([100] * 20, funding=[0.0001] * 60), D0 + timedelta(days=1), 7)
    close(r["funding"], 21 * 0.0001)
    close(r["ret"], 21 * 0.0001 - 2 * cost)
    # 9. negative funding is paid and moves the liquidation level down
    r = short_trade(perp([100] * 20, funding=[-0.02] * 60), D0 + timedelta(days=1), 7)
    assert r["funding"] < 0
    # 10. a perp in its first days pays twice the slippage (floor 0.10%)
    young = perp([100] * 20, first=D0)
    r = short_trade(young, D0 + timedelta(days=1), 7)
    close(r["c_in"], PERP_FEE + 0.0010)
    # 11. delisting: forced exit at the last close
    r = short_trade(perp([100, 100, 95, 90]), D0 + timedelta(days=1), 7)
    assert r["reason"] == "delisted"
    close(r["x_exit"], 0.9)
    # 12. basket: one member, price -10% over a week, liquidation of a second member loses its slice
    p_a = perp([100] * 7 + [90] * 13)
    p_b = perp([100] * 20, highs=[100] * 9 + [300] + [100] * 10)
    mon = D0 + timedelta(days=7)  # entry at the close of day 6 (price 100)
    sa, sb = week_slice(p_a, mon, True), week_slice(p_b, mon, True)
    assert sb["liq"] and not sa["liq"]
    rets, counts = run_basket(1, [["a", "b"]], {("a", 0): sa, ("b", 0): sb})
    expect = (1 - 2 * 0.5 * sa["cost"] + 0.5 * (1 - 0.9) - 0.5 - 0.5 * 0.9 * sa["cost"]) - 1
    close(rets[0], expect, 1e-9)
    assert counts[0] == 2
    # 13. venue fee and margin: study.run_trade sets the engine's fee and MMR for one trade and restores them
    import hashlib

    import common
    import engine
    from study import block_boot_p, run_trade, sized_paths
    p = perp([100, 100] + [90] * 18)
    r_hl = run_trade(p, D0 + timedelta(days=1), 7, "hl", 0.05)
    close(r_hl["ret"], 1 - 0.9 - (0.00045 + 0.0002) * 1.9)
    assert engine.PERP_FEE == PERP_FEE and engine.MMR == MMR
    h = [100] * 20
    h[4] = 175  # x_liq at MMR 1/6 (Hyperliquid max leverage 3) is ~1.71: wiped out; at 5% (~1.90) not
    assert run_trade(perp([100] * 20, highs=h), D0 + timedelta(days=1), 7, "hl", 1 / 6)["liquidated"]
    assert not run_trade(perp([100] * 20, highs=h), D0 + timedelta(days=1), 7, "hl", 0.05)["liquidated"]
    # 14. the 10%-a-short account: two overlapping shorts, +10% and -100%; both margins are 200
    recs = [{"entry_day": "2024-01-01", "exit_day": D0 + timedelta(days=7)},
            {"entry_day": "2024-01-03", "exit_day": D0 + timedelta(days=5)}]
    E, eq_m, months, mdd = sized_paths(recs, np.array([[0.10, -1.0]]))
    close(E[0], 2000 - 200 + 0.1 * 200)
    # 15. the block bootstrap: a clearly positive monthly series has a tiny P
    assert block_boot_p(np.random.default_rng(3).normal(0.05, 0.01, 40)) < 0.001
    # 16. the name filter works on substrings, case and punctuation (with a made-up word added for the test)
    common._BLOCK.add(hashlib.sha256(b"zzqx").hexdigest()[:16])
    assert common.name_blocked("aZZQx-USDT") and not common.name_blocked("PEPE") and common.clean("zzqx1") != "zzqx1"
    assert common.norm_key("hl", "kPEPE") == ("PEPE", 1000) and common.norm_key("binance", "1000SATS") == ("SATS", 1000)
    assert common.norm_key("binance", "1INCH") == ("1INCH", 1) and common.norm_key("hl", "kaito") == ("KAITO", 1)
    print("selftest ok; MMR", MMR)


if __name__ == "__main__":
    main()
