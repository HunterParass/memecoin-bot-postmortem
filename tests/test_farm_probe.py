"""research/farm_probe.py (research/FARMED_COINS_NOV08.md): the farmed/organic rule, the daily table, a farm
cycle's summary, the price helpers and their blinding guard, on hand-made rows."""

import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("farm_probe", ROOT / "research" / "farm_probe.py")
fp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fp)

POOL, MINT = "Pool1111111111111111111111111111111111111111", "Mint1111111111111111111111111111111111111111"
T0, S0 = 1792000000, 1000             # before the cutoff (Oct 14)
B = fp.BOOST_SOL * 1e9


def pool_trade(user, buy, sol, tok, pool_sol, pool_tok, dq=None):
    return {"kind": "pool", "buy": buy, "user": user, "sol": int(sol * 1e9), "tok": int(tok), "pool_sol": int(pool_sol
            * 1e9), "pool_tok": int(pool_tok), "gross": int(sol * 1e9), "pool_dq": int((dq if dq is not None else sol)
            * 1e9), "pool": POOL}


def curve_trade(user, sol, tok):
    return {"kind": "curve", "buy": True, "user": user, "sol": int(sol * 1e9), "net": int(sol * 1e9), "tok": tok,
            "v_sol": 0, "mint": MINT}


def tx(slot, idx, signer, trades, t=None, pump_ix=(), pool_create=False, tok_left=None, tok_moves=None, jito=0):
    return {"slot": slot, "idx": idx, "t": T0 + (slot - S0) * 0.4 if t is None else t, "signer": signer, "agent": False,
            "failed": False, "trades": trades, "pump_ix": list(pump_ix), "pool_create": pool_create, "jito": jito,
            "tok_left": tok_left, "tok_moves": tok_moves or {}}


def cycle(t0=T0):
    """A farm: the creator makes the coin, two wallets buy the curve (86 SOL) in one block, the creator migrates it,
    wallet C buys 58 SOL of the pool in the next transaction; the agent buys 29 times; the farm sells after buy 20
    and after the last buy."""
    curve = {"c1": tx(S0, 1, "CRE", [curve_trade("CRE", 0.05, 1_000)], t=t0, pump_ix=("create_v2", "buy")),
             "c2": tx(S0, 2, "A", [curve_trade("A", 43.0, 400_000_000), curve_trade("B", 43.0, 393_000_000)], t=t0,
                      pump_ix=("buy",)),
             "mig": tx(S0, 3, "CRE", [], t=t0, pump_ix=("migrate",), pool_create=True, jito=100_000)}
    early = {"e1": tx(S0, 4, "C", [pool_trade("C", True, 58.0, 75_000_000, 85.0, 206_900_000)], t=t0)}
    agent_buys = [{"sig": f"ag{k}", "slot": S0 + 5 + 56 * k, "idx": 10, "t": t0 + 1 + 11.3 * k, "ok": True}
                  for k in range(29)]
    sell1 = tx(S0 + 5 + 56 * 20 + 2, 50, "A", [pool_trade("A", False, 40.0, 400_000_000, 150.0, 130_000_000, dq=39.5)],
               t=t0 + 1 + 11.3 * 20 + 0.5, tok_left=0, tok_moves={"A": -400_000_000})
    sell2 = tx(S0 + 5 + 56 * 28 + 3, 50, "B", [pool_trade("B", False, 60.0, 393_000_000, 120.0, 530_000_000, dq=59.0)],
               t=t0 + 1 + 11.3 * 28 + 0.6, tok_left=0, tok_moves={"B": -393_000_000})
    sell3 = tx(S0 + 5 + 56 * 28 + 4, 51, "C", [pool_trade("C", False, 20.0, 75_000_000, 61.0, 923_000_000, dq=19.5)],
               t=t0 + 1 + 11.3 * 28 + 0.8, tok_left=0, tok_moves={"C": -75_000_000})
    wallets = {"A": {"txs": {"c2": curve["c2"], "s1": sell1}, "funder": {"from": "FUND"}},
               "B": {"txs": {"c2": curve["c2"], "s2": sell2}, "funder": {"from": "FUND"}},
               "C": {"txs": {"e1": early["e1"], "s3": sell3}, "funder": {"from": "FUND"}},
               "CRE": {"txs": {"c1": curve["c1"]}, "funder": {"from": "FUND2"}}}
    agent_txs = {"first": {"trades": [pool_trade("AG", True, 0.6, 1, 143.0, 131_900_000)]},
                 "t300": {"trades": [pool_trade("AG", True, 0.6, 1, 158.0, 120_000_000)]}}
    return {"mint": MINT, "pool": POOL, "t0": t0, "s0": S0, "i0": 3, "day": fp.day_of(t0), "creator": "CRE",
            "migration": {"sig": "mig", "signer": "CRE", "jito": 100_000, "idx": 3}, "curve_txs": curve,
            "early_txs": early, "agent_buys": agent_buys, "pool_sigs_n": 500, "pool_ok_n": 400, "wallets": wallets,
            "pre_cutoff": t0 < fp.CUTOFF, "agent_txs": agent_txs}


def test_farmed_is_a_short_curve_history_and_the_daily_table_counts_boost_sol():
    assert fp.classify({"kind": "sol", "curve_sigs": 12}) == "farmed"
    assert fp.classify({"kind": "sol", "curve_sigs": 1000}) == "organic"
    assert fp.classify({"kind": "not_sol"}) == "not_sol"
    day = fp.day_of(T0)
    idx = [{"t": T0 + k, "ok": True} for k in range(290)]                  # 290 agent buys ~ 10 pools
    cen = [{"day": day, "kind": "sol", "curve_sigs": 10}] * 3 + [{"day": day, "kind": "sol", "curve_sigs": 2000}] * 3
    row = fp.daily_table(idx, cen)[0]
    assert row["pools"] == 10.0 and row["farmed"] == 3 and row["share"] == 0.5
    assert row["farmed_pools"] == 5.0 and abs(row["farm_sol"] - 5 * fp.BOOST_SOL) < 0.1
    assert row["lo"] < 0.5 < row["hi"]


def test_farm_wallets_are_curve_buyers_big_early_pool_buyers_and_the_creator():
    c = cycle()
    early = dict(c["early_txs"])
    early["sniper"] = tx(S0 + 1, 7, "SNI", [pool_trade("SNI", True, 0.5, 100, 143.0, 131_900_000)])
    ws = fp.farm_wallets(c["curve_txs"], early, POOL, "CRE")
    assert ws == ["C", "A", "B", "CRE"]                 # biggest SOL first; a 0.5 SOL sniper isn't the farm


def test_cycle_summary_reads_sol_in_sells_against_agent_buys_and_net_flow():
    s = fp.cycle_summary(cycle())
    assert s["curve_in_sol"] == pytest.approx(86.05) and s["pool_in_sol"] == 58.0 and s["pool_in_slot"] == 0
    assert s["wallets"] == 4 and s["curve_buy_slots"] == 1 and s["mig_after_curve_slots"] == 0
    assert s["agent_buys"] == 29 and s["sells"] == 3 and s["sold_sol"] == 120.0
    assert s["net_sol"] == pytest.approx(120.0 - 86.05 - 58.0)
    assert s["first_sell_k"] == 21 and s["last_sell_k"] == 29      # after the 21st buy; after the last
    assert s["sells_before_last_agent"] == 1 and s["sold_before_last_agent_sol"] == 40.0
    assert s["sold_before_300_sol"] == 40.0
    assert s["sold_tok_share"] == pytest.approx(1.0, abs=1e-5) and s["left_tok_share"] == 0   # the creator kept 1,000
    assert s["funders"] == ["FUND", "FUND2"] and s["migration_by_creator"] and s["transfers_out"] == 0


def test_agent_count_before_orders_by_slot_then_place_in_block():
    buys = [{"slot": 10, "idx": 5}, {"slot": 20, "idx": 5}]
    assert fp.agent_count_before(buys, 10, 4) == 0
    assert fp.agent_count_before(buys, 10, 6) == 1
    assert fp.agent_count_before(buys, 25, 0) == 2


def test_prices_use_the_virtual_boost_sol_and_refuse_coins_after_the_cutoff():
    t = pool_trade("C", True, 58.0, 75_000_000, 85.0, 206_900_000)
    assert fp.price(t) == pytest.approx((85e9 + B) / 206_900_000)
    assert fp.price_after(t) == pytest.approx((143e9 + B) / 131_900_000)
    p = fp.prices(cycle())
    assert p["entry_over_grad"] == pytest.approx(fp.price_after(t) / fp.price(t) - 1)
    assert p["ret_first"] == pytest.approx(0.0)              # the agent's first buy sees the price the farm left
    assert p["ret_t300"] == pytest.approx(((158e9 + B) / 120_000_000) / fp.price_after(t) - 1)
    assert "farm_avg_sell" in p and p["farm_sell_over_entry"] < 0
    with pytest.raises(ValueError, match="blinding"):
        fp.prices(cycle(t0=fp.CUTOFF))
    with pytest.raises(ValueError, match="blinding"):
        fp.prices(cycle(t0=fp.CUTOFF + 86400 * 20))


def test_operators_cluster_coins_by_shared_funders_creators_or_wallets():
    a, b, c = cycle(), cycle(), cycle()
    b["mint"], c["mint"] = "M2", "M3"
    b["creator"], c["creator"] = "CRE2", "CRE3"
    b["wallets"] = {"X": {"txs": {}, "funder": {"from": "FUND"}}}       # shares A's funder
    c["wallets"] = {"Y": {"txs": {}, "funder": {"from": "OTHER"}}}      # nothing in common
    sums = [fp.cycle_summary(x) for x in (a, b, c)]
    ops = fp.operators(sums, [a, b, c])
    assert ops["coins"] == 3 and ops["clusters"] == [2, 1]
    assert ops["funders_shared"] == {"FUND"[:8]: 2}


def test_mean_ci_and_wilson():
    m = fp.mean_ci([0.1, 0.2, 0.3])
    assert m["n"] == 3 and m["mean"] == pytest.approx(0.2) and m["lo"] < 0.2 < m["hi"] and m["positive"] == 3
    lo, hi = fp.wilson(21, 39)
    assert 0.38 < lo < 0.40 and 0.68 < hi < 0.70
