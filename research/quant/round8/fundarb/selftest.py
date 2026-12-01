"""Engine checks on made-up data (no downloaded data is read). python -I selftest.py"""
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script dir
from engine import BASE, Coin, block_bootstrap, random_schedules, rule_schedule, run, spells

DAYS = pd.date_range("2024-01-01", periods=40, freq="D")


def synth(price=100.0, hl_f=0.0, bn_f=0.0, spike=None):
    p = pd.DataFrame(index=DAYS)
    p.index.name = "day"
    for v in ("hl", "bn"):
        p[f"{v}_close"] = price
        p[f"{v}_high"] = price
        p[f"{v}_low"] = price
    p["hl_fund"], p["bn_fund"] = hl_f, bn_f
    p["hl_n"], p["bn_cover_h"] = 24, 24.0
    p["bn_mark_high"] = np.nan
    p["bn_mark_low"] = np.nan
    if spike:
        for col, day, val in spike:
            p.loc[DAYS[day], col] = val
    return p


def one(panel, direction, prm=None, name="BTC", mm=(0.02, 0.02)):
    c = Coin(name, panel, DAYS[0], DAYS[-1], *mm)
    tgt = [np.full((1, len(DAYS)), direction, np.int8)]
    return run([c], tgt, {**BASE, **(prm or {})}, track=True)


def main():
    C, xf, xp = BASE["C"], BASE["xfer_fixed"], BASE["xfer_pct"]
    start_end = 2 * xf + xp * C  # in and out: $1 + 0.05% of the half moved, each way
    # 1. flat prices, no funding, flat schedule: only the two transfers are paid
    r = one(synth(), 0)
    assert abs(r["equity"][0, -1] - (C - start_end)) < 0.2, r["equity"][0, -1]
    # 2. costs of one round trip: 2 legs x 2 sides x (fee + slippage) on notional ~ C (2x on each half)
    r = one(synth(), 1)
    rt = C * 2 * (BASE["fee_hl"] + BASE["fee_bn"] + 2 * 0.0002)
    assert abs((C - start_end - r["equity"][0, -1]) - rt) < 0.5, (C - r["equity"][0, -1], rt)
    assert r["opens"][0] == 1
    # 3. funding sign: HL pays shorts 0.1% a day more; short HL (s=+1) earns ~0.1% x notional a day; s=-1 loses it
    up = one(synth(hl_f=0.001), 1)["equity"][0, -1]
    dn = one(synth(hl_f=0.001), -1)["equity"][0, -1]
    flat = one(synth(), 1)["equity"][0, -1]
    days = len(DAYS) - 1
    assert abs((up - flat) - C * 0.001 * days) < 1.0, (up - flat)
    assert abs((flat - dn) - C * 0.001 * days) < 1.0, (flat - dn)
    # the BN side: BN funding positive hurts s=+1 (long BN pays)
    b = one(synth(bn_f=0.001), 1)["equity"][0, -1]
    assert abs((flat - b) - C * 0.001 * days) < 1.0
    # 4. liquidation: s=+1 is short on HL; an HL intraday high of +60% wipes a 2x short (mm 2%)
    r = one(synth(spike=[("hl_high", 10, 160.0)]), 1)
    liq = [e for e in r["events"] if e[0] == "liquidation"]
    assert r["liq"][0] == 1 and liq[0][4] == "HL", r["events"][-3:]
    # ...and +40% does not (buffer ~ (0.5 + 1)/(1.02) - 1 = 47% at 2x), but the closest call is recorded
    r = one(synth(spike=[("hl_high", 10, 140.0)]), 1)
    assert r["liq"][0] == 0 and 0.04 < r["minbuf"][0] < 0.07, r["minbuf"]
    # a BN low of -60% liquidates the BN long; with a mark-price low of -10% it does not
    r = one(synth(spike=[("bn_low", 12, 40.0)]), 1)
    assert r["liq"][0] == 1
    r = one(synth(spike=[("bn_low", 12, 40.0), ("bn_mark_low", 12, 90.0), ("bn_mark_high", 12, 100.0)]), 1)
    assert r["liq"][0] == 0
    # 5. rebalance: a +20% move (both venues) pushes the HL short's leverage above 3 -> reset + one transfer
    p = synth()
    for col in ("hl_close", "bn_close", "hl_high", "bn_high", "hl_low", "bn_low"):
        p.loc[DAYS[15]:, col] = 120.0
    r = one(p, 1)
    assert r["rebal"][0] == 1 and r["n_xfer"][0] == 3 and r["liq"][0] == 0, (r["rebal"], r["n_xfer"])
    # 6. idle money earning T-bills (sensitivity)
    tb = np.full(len(DAYS), 0.05 / 365)
    c = Coin("BTC", synth(), DAYS[0], DAYS[-1], 0.02, 0.02)
    r = run([c], [np.zeros((1, len(DAYS)), np.int8)], {**BASE, "idle_tbill": True}, tbill=tb)
    assert r["equity"][0, -1] > C - start_end + C * 0.05 / 365 * (days - 1)
    # 7. rule hysteresis and spells
    G = np.array([np.nan, 12, 8, 6, 4, -3, -12, -11, -4, 0, 11])
    sch = rule_schedule(G, 10, 5)
    assert list(sch) == [0, 1, 1, 1, 0, 0, -1, -1, 0, 0, 1], list(sch)
    starts_on, on, off = spells([0, 1, 1, -1, -1, 0, 0, 1])
    assert (starts_on, on, off) == (False, [2, 2, 1], [1, 0, 2]), (starts_on, on, off)
    rng = np.random.default_rng(1)
    seq = np.array([0, 0, 1, 1, 1, 0, -1, -1, 0, 0, 0, 1, 0])
    rs = random_schedules(seq, np.linspace(-5, 5, len(seq)), 500, rng)
    assert ((rs != 0).sum(1) == (seq != 0).sum()).all()
    # 8. two coins whose transfers go opposite ways net out (no transfer cost beyond the start/end)
    up_p, dn_p = synth(), synth()
    for col in ("hl_close", "bn_close", "hl_high", "bn_high", "hl_low", "bn_low"):
        up_p.loc[DAYS[15]:, col] = 120.0
        dn_p.loc[DAYS[15]:, col] = 120.0
    cs = [Coin("BTC", up_p, DAYS[0], DAYS[-1], 0.02, 0.02), Coin("ETH", dn_p, DAYS[0], DAYS[-1], 0.02, 0.02)]
    tg = [np.full((1, len(DAYS)), 1, np.int8), np.full((1, len(DAYS)), -1, np.int8)]
    r = run(cs, tg, BASE)
    assert r["rebal"][0] == 2 and r["n_xfer"][0] == 2, (r["rebal"], r["n_xfer"])
    # 8b. an idle slot's money absorbs the re-split: the BTC rebalance needs no transfer, and money is conserved
    cs = [Coin("BTC", up_p, DAYS[0], DAYS[-1], 0.02, 0.02), Coin("ETH", synth(), DAYS[0], DAYS[-1], 0.02, 0.02)]
    tg = [np.full((1, len(DAYS)), 1, np.int8), np.zeros((1, len(DAYS)), np.int8)]
    r = run(cs, tg, BASE, slot_track=True)
    assert r["rebal"][0] == 1 and r["n_xfer"][0] == 2, (r["rebal"], r["n_xfer"])
    # no funding and equal prices on both venues: only the two transfers and BTC's trading costs are lost
    assert C - 10 < r["equity"][0, -1] < C - 3, r["equity"][0, -1]
    # 9. bootstrap
    p, share = block_bootstrap(np.random.default_rng(2).normal(0.001, 0.001, 60))
    assert p < 0.01 and share < 0.01
    p, share = block_bootstrap(np.random.default_rng(3).normal(0.0, 0.001, 60))
    assert 0.02 < p < 0.98
    print("selftest: all checks passed")


if __name__ == "__main__":
    main()
