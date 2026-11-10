"""research/g30_call_study.py (research/G30_CALL_NOV08.md): the pool price from a transaction's token balances, the
g+30 rules and their scoring, the training-set cuts, and the PumpSwap event decoding, on hand-made data."""

import importlib.util
import struct
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("g30_call_study", ROOT / "research" / "g30_call_study.py")
g30 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(g30)

POOL, MINT = "Pool1111111111111111111111111111111111111111", "Mint1111111111111111111111111111111111111111"


def tx_with_balances(pre, post):
    def rows(sol, tok):
        return [{"owner": POOL, "mint": g30.SOL_MINT, "uiTokenAmount": {"uiAmount": sol}},
                {"owner": POOL, "mint": MINT, "uiTokenAmount": {"uiAmount": tok}},
                {"owner": "someone", "mint": MINT, "uiTokenAmount": {"uiAmount": 5.0}}]
    return {"meta": {"preTokenBalances": rows(*pre), "postTokenBalances": rows(*post)}}


def test_pool_reserves_and_price():
    tx = tx_with_balances((67.405855, 206_900_000.0), (70.0, 200_000_000.0))
    assert g30.pool_reserves(tx, POOL, MINT, "pre") == (67.405855, 206_900_000.0)
    assert g30.pool_reserves(tx, POOL, MINT, "post") == (70.0, 200_000_000.0)
    # the pool opens at the nominal graduation price once its 17.58 virtual SOL is counted (one real migration)
    assert abs(g30.price_x((67.405855, 206_900_000.0)) - 1.0) < 0.005
    assert g30.pool_reserves({"meta": {"postTokenBalances": []}}, POOL, MINT, "post") is None
    assert g30.price_x(None) is None


def test_enrich_scores_the_300s_sale_and_the_early_sale():
    open_ = (67.405855, 206_900_000.0)                   # 1.00x
    at30 = (67.405855 + 3 * g30.AGENT_BUY_SOL + 4.0, 190_000_000.0)   # the agent's 3 buys and 4 SOL of others
    at300 = (40.0, 300_000_000.0)                        # a slide
    r = g30.enrich({"res0": open_, "res30": at30, "res300_pre": at300, "n30": 50, "n_agent30": 3, "fill": None})
    assert abs(r["x0"] - 1.0) < 0.005 and r["entry_x"] == g30.FILL_DEFAULT == 0.893
    assert abs(r["net_sol"] - 4.0) < 1e-6
    assert abs(r["x30"] - g30.price_x(at30)) < 1e-12 and abs(r["x300"] - g30.price_x(at300)) < 1e-12
    assert abs(r["ret300"] - (r["x300"] / 0.893 - 1) * 100) < 1e-9
    assert abs(r["gain_sell30"] - (r["x30"] - r["x300"]) / 0.893 * 100) < 1e-9
    assert not r["jack3"] and not r["jack2"]
    assert g30.enrich({"res0": open_, "res30": None, "res300_pre": None, "n30": 0, "fill": 0.9}).get("x300") is None


def mk(x30, x300, n30, net=0.0, entry=0.9):
    """A scored coin: the early sale's gain over the 300 s sale in points of the entry."""
    return {"x30": x30, "x300": x300, "n30": n30, "net_sol": net, "entry_x": entry,
            "gain_sell30": (x30 - x300) / entry * 100, "ret300": (x300 / entry - 1) * 100,
            "jack3": x300 >= 3 * entry, "jack2": x300 >= 2 * entry}


def test_rules_hold_or_sell_as_written():
    cuts = {0.5: 40}
    slider, popper = mk(0.95, 0.80, 20), mk(1.3, 2.9, 80)
    assert not g30.holds(g30.H0, slider, cuts) and g30.holds(g30.H0, popper, cuts)
    assert g30.holds(("and", 1.1, 0.5), popper, cuts) and not g30.holds(("and", 1.1, 0.5), mk(1.3, 2.9, 10), cuts)
    assert g30.holds(("flow", None, 0.5), mk(0.9, 0.5, 40), cuts)
    assert g30.holds(("or", 1.2, 0.5), mk(0.9, 0.5, 40), cuts) and not g30.holds(("or", 1.2, 0.5), slider, cuts)
    assert g30.holds(("net", 2.0, None), mk(1.0, 1.0, 5, net=2.5), cuts)
    assert not g30.holds(("net", 2.0, None), mk(1.0, 1.0, 5, net=1.5), cuts)
    # selling the slider at g+30 gains (0.95 - 0.80) / 0.9 = +16.7 points; a held coin scores 0
    assert abs(g30.points(g30.H0, slider, cuts) - 16.67) < 0.1
    assert g30.points(g30.H0, popper, cuts) == 0.0


def test_quantile_cuts_and_rule_grid():
    rows = [mk(1.0, 1.0, n) for n in range(1, 101)]
    cuts = g30.quantile_cuts(rows)
    assert cuts[0.5] == 51 and cuts[0.33] == 34 and cuts[0.67] == 68
    rs = g30.rules()
    assert g30.H0 in rs and len(rs) == len(set(rs))
    assert len(rs) == 4 + 12 + 3 + 12 + 4
    assert g30.name(g30.H0) == "hold if x30>=1.1"


def amm_payload(buy, tok, sol, pool, user):
    raw = bytearray(184)
    raw[:8] = g30.ms.BUY_EVENT if buy else g30.ms.SELL_EVENT
    struct.pack_into("<Q", raw, 16, int(tok * 1e6))
    struct.pack_into("<Q", raw, 112, int(sol * 1e9))
    from solders.pubkey import Pubkey
    raw[120:152] = bytes(Pubkey.from_string(pool))
    raw[152:184] = bytes(Pubkey.from_string(user))
    return bytes(raw)


def test_amm_trades_and_top_programs():
    import base64
    pool = "pAMMBay6oceH9fJKBRHGP5D4bD4sWpmSwMn52FMfXEA"
    user = "HTVZVEQMBsNanubDPTs3CxDAEGNFQHJY8c1441iy2S5r"
    pay = amm_payload(True, 1_000_000, 0.5, pool, user)
    tx = {"slot": 1, "blockTime": 10, "meta": {"logMessages": ["Program data: " + base64.b64encode(pay).decode()],
                                               "innerInstructions": []},
          "transaction": {"message": {"accountKeys": [user, g30.PUMP_AMM_PROGRAM, g30.PROGRAM_NAMES and
                                                      "BSfD6SHZigAfDWSjzD5Q41jw8LmKwtmjskPH9XW1mrRW"],
                                      "instructions": [{"programIdIndex": 2}, {"programIdIndex": 1}]}}}
    trades = g30.amm_trades(tx)
    assert len(trades) == 1 and trades[0]["buy"] and trades[0]["user"] == user and trades[0]["pool"] == pool
    assert abs(trades[0]["sol"] - 0.5) < 1e-9 and abs(trades[0]["tok"] - 1_000_000) < 1e-6
    keys = g30.keys_of(tx)
    assert g30.top_programs(tx, keys) == ["BSfD6SHZigAfDWSjzD5Q41jw8LmKwtmjskPH9XW1mrRW"]
    # the same event logged twice (log and CPI) counts once
    tx["meta"]["logMessages"].append(tx["meta"]["logMessages"][0])
    assert len(g30.amm_trades(tx)) == 1


def test_f_coins_refuses_nothing_before_the_cut():
    coins = g30.f_coins()
    assert len(coins) > 1000 and all(c["g_export"] < g30.CUT for c in coins)
    assert coins[0]["mint"] != sorted(c["mint"] for c in coins)[0] or len(coins) == 1   # shuffled, seeded
