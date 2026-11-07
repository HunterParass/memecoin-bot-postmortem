"""research/mev_probe.py (research/MEV_SNIPERS_NOV06.md): the multi-slot sandwich rule, the victims' table, what
lands around a buyback purchase, and the Jupiter slippage a transaction shows, on hand-made trades."""

import importlib.util
import struct
from pathlib import Path

import base58

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("mev_probe", ROOT / "research" / "mev_probe.py")
mp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mp)


def t(slot, idx, user, buy, sol, tok, v_sol=105.0, agent=False, kind="curve"):
    row = {"kind": kind, "slot": slot, "idx": idx, "n": 0, "user": user, "buy": buy, "sol": int(sol * 1e9),
           "net": int(sol * 1e9 / 1.0125), "tok": int(tok), "v_sol": int(v_sol * 1e9), "sig": f"{slot}-{idx}",
           "t": slot * 0.2, "agent": agent, "apps": [], "jito": 0, "prio": 0, "helius": 0, "other_tip": 0,
           "headroom": 0.08}
    if kind == "pool":
        row.update(pool_sol=int(85e9), gross=int(sol * 1e9 / 1.0125))
    return row


def wide():
    return [t(100, 5, "bot", True, 2.0, 1_000_000, v_sol=107.0),     # opens
            t(101, 9, "us", True, 0.1, 49_000),                      # a victim two blocks on, worse price
            t(102, 3, "other", False, 0.3, 140_000),                 # a sale in between isn't a victim of a buy
            t(103, 2, "bot", False, 2.05, 1_000_000)]                # closes 3 slots later, same tokens


def test_a_wide_sandwich_across_slots_is_found():
    sw = mp.find_wide(wide())
    assert len(sw) == 1
    s = sw[0]
    assert s["bot"] == "bot" and s["buy_side"] and s["gap"] == 3
    assert [v["user"] for v in s["victims"]] == ["us"]
    assert abs(s["profit"] - 0.05) < 1e-9
    assert 0.03 < s["impact"] < 0.04          # 2 SOL on ~105 SOL of virtual SOL moves the price ~3.8%
    assert mp.is_core(s)


def test_no_victim_or_too_far_apart_or_other_tokens_is_no_sandwich():
    alone = [t(100, 5, "bot", True, 2.0, 1_000_000), t(103, 2, "bot", False, 2.05, 1_000_000)]
    assert mp.find_wide(alone) == []
    far = wide()
    far[3] = t(100 + mp.WIDE_SLOTS + 1, 2, "bot", False, 2.05, 1_000_000)
    assert mp.find_wide(far) == []
    other = wide()
    other[3] = t(103, 2, "bot", False, 1.0, 500_000)                 # sold half: not a round trip
    assert mp.find_wide(other) == []


def test_dust_and_losing_round_trips_are_not_core():
    dust = [t(100, 5, "vb", True, 0.004, 2_000), t(101, 1, "x", True, 0.003, 1_400),
            t(104, 2, "vb", False, 0.0045, 2_000)]
    sw = mp.find_wide(dust)
    assert len(sw) == 1 and not mp.is_core(sw[0])                   # a volume bot's dust, not a sandwich bot
    losing = wide()
    losing[3] = t(103, 2, "bot", False, 1.9, 1_000_000)
    assert not mp.is_core(mp.find_wide(losing)[0])


def test_victim_rates_count_by_size_and_leave_out_legs_and_the_agent():
    trades = wide() + [t(104, 1, "big", True, 0.7, 300_000), t(104, 2, "agent", True, 0.6, 250_000, agent=True)]
    rates = mp.victim_rates(trades, mp.find_wide(trades), True, 0, 1e9)
    assert rates["0.1-0.2"]["n"] == 1 and rates["0.1-0.2"]["victims"] == 1
    assert rates["0.5-1"]["n"] == 1 and rates["0.5-1"]["victims"] == 0    # after the close: not a victim
    assert sum(b["n"] for b in rates.values()) == 2                      # the bot's own buy and the agent left out
    done = mp.finish(rates)
    assert done["0.1-0.2"]["expected_loss_pts"] > 3.0                     # one victim of one trade at ~3.8%


def test_what_lands_around_an_agent_buy():
    a = t(200, 50, "agent", True, 0.6, 250_000, agent=True, kind="pool")
    trades = [t(199, 3, "pre", True, 0.2, 90_000, kind="pool"), a,
              t(200, 51, "fast", False, 0.4, 170_000, kind="pool"),      # same block, right behind it
              t(202, 7, "pre", False, 0.21, 90_000, kind="pool"),        # the pre-buyer sells after it
              t(206, 1, "slow", False, 0.3, 120_000, kind="pool")]
    for x in trades:
        x["pool"] = "P"
    rows = mp.agent_rows(trades, last_slot=300, t0=200 * 0.2 - 300)      # the buy at ~300 s: a read neighbourhood
    assert len(rows) == 1
    r = rows[0]
    assert r["complete"] and r["same_after_sells"] == 1 and r["first_sell_gap"] == 0
    assert abs(r["sell_sol"][0] - 0.4) < 1e-9 and abs(r["sell_sol"][2] - 0.61) < 1e-9
    assert abs(r["sell_sol"][10] - 0.91) < 1e-9
    assert [f["user"] for f in r["front_runs"]] == ["pre"]


def test_jupiter_slippage_is_read_from_the_route():
    keys = [mp.JUPITER_V6]
    v2 = mp._disc("route_v2") + struct.pack("<QQH", 10**8, 5 * 10**9, 800) + bytes(12)
    tx = {"transaction": {"message": {"instructions": [{"programIdIndex": 0,
                                                         "data": base58.b58encode(v2).decode()}]}}, "meta": {}}
    assert mp.jupiter_slippage(tx, keys) == 800
    v1 = mp._disc("route") + bytes(20) + struct.pack("<QQHB", 10**8, 5 * 10**9, 1000, 0)
    tx["transaction"]["message"]["instructions"][0]["data"] = base58.b58encode(v1).decode()
    assert mp.jupiter_slippage(tx, keys) == 1000
