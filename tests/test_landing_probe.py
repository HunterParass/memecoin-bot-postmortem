"""research/landing_probe.py (research/LANDING_OCT26.md): how a landed transaction's fee, compute budget and tips are
read, on hand-made transactions and on the real ones recorded Oct 26 (tests/fixtures/pump_txs_oct26.json)."""

import importlib.util
import json
import struct
from pathlib import Path

import base58

from memebot.constants import PUMP_AMM_PROGRAM, PUMP_PROGRAM

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("landing_probe", ROOT / "research" / "landing_probe.py")
lp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(lp)

ME = "BP8TxUroBDw97JWmc9bfg9bs8PoE6MA71SSihhBNUJR4"
POOL = "HxNaPy1oYA8xkyg2GSSzcF3VwEX5bH6Mo6BLLAHF3Ack"
JITO = sorted(lp.JITO_TIPS)[0]
HELIUS = sorted(lp.HELIUS_TIPS)[0]
APP = "AUdhJFqiTKMVfETJmtvbbpzzV7XUvrUFtQ4g74pkzEH5"


def b58(data: bytes) -> str:
    return base58.b58encode(data).decode()


def transfer(to: int, lamports: int, frm: int = 0) -> dict:
    return {"programIdIndex": 5, "accounts": [frm, to], "data": b58(struct.pack("<IQ", 2, lamports))}


def v0_tx(limit=140_000, price=714_285, fee=None, inner=(), err=None) -> dict:
    keys = [ME, POOL, JITO, HELIUS, APP, lp.SYSTEM, lp.COMPUTE_BUDGET, PUMP_AMM_PROGRAM]
    prio = -(-price * limit // 1_000_000)
    return {
        "version": 0,
        "transaction": {"signatures": ["s"], "message": {
            "accountKeys": keys,
            "header": {"numRequiredSignatures": 1, "numReadonlySignedAccounts": 0, "numReadonlyUnsignedAccounts": 3},
            "instructions": [
                {"programIdIndex": 6, "accounts": [], "data": b58(bytes([2]) + struct.pack("<I", limit))},
                {"programIdIndex": 6, "accounts": [], "data": b58(bytes([3]) + struct.pack("<Q", price))},
                {"programIdIndex": 7, "accounts": [0, 1], "data": b58(b"swap")},
                transfer(2, 5_000)]}},
        "meta": {"fee": fee if fee is not None else 5_000 + prio, "err": err, "computeUnitsConsumed": 101_000,
                 "costUnits": 120_000, "loadedAddresses": {"writable": ["LoadedW"], "readonly": ["LoadedR"]},
                 "innerInstructions": [{"index": 2, "instructions": list(inner)}]},
    }


def test_a_version_0_transaction_s_compute_budget_fee_and_jito_tip():
    tx = v0_tx()
    keys, writable = lp.keys_of(tx)
    assert keys[-2:] == ["LoadedW", "LoadedR"]
    assert writable == {ME, POOL, JITO, HELIUS, APP, "LoadedW"}   # all but the 3 read-only programs, + loaded
    assert lp.compute_budget(tx, keys) == (714_285, 140_000, 100_000)   # 0.0001 SOL at 140k units
    r = lp.tx_row(tx)
    assert r["pumpswap"] and not r["curve"] and not r["failed"] and r["version"] == "0"
    assert r["priority_lamports"] == 100_000 and r["price_micro"] == 714_285 and r["cu_limit"] == 140_000
    assert r["jito_tip"] == 5_000 and r["helius_tip"] == 0 and r["small_out"] == []
    assert r["per_cost_unit_micro"] == int(100_000 * 1e6 / 120_000)


def test_inner_transfers_count_helius_tips_and_small_payments_to_other_accounts():
    tx = v0_tx(inner=[transfer(3, 5_000), transfer(4, 30_000), transfer(4, 2 * lp.SMALL_TRANSFER)])
    r = lp.tx_row(tx)
    assert r["helius_tip"] == 5_000 and r["jito_tip"] == 5_000
    assert r["small_out"] == [(APP, 30_000)]   # a large transfer is a trade, not a tip or an app's fee


def test_a_version_1_transaction_states_its_priority_fee_in_lamports():
    tx = {"version": 1, "transaction": {"signatures": ["s"], "message": {
        "accountKeys": [ME, POOL, PUMP_PROGRAM], "header": {"numRequiredSignatures": 1,
                                                            "numReadonlySignedAccounts": 0,
                                                            "numReadonlyUnsignedAccounts": 1},
        "instructions": [], "transactionConfig": {"computeUnitLimit": 152, "priorityFee": 5_500}}},
        "meta": {"fee": 10_500, "err": {"InstructionError": [0, "Custom"]}, "costUnits": 1_846}}
    keys, _ = lp.keys_of(tx)
    assert lp.compute_budget(tx, keys) == (int(5_500 * 1e6 / 152), 152, 5_500)
    r = lp.tx_row(tx)
    assert r["curve"] and r["failed"] and r["priority_lamports"] == 5_500 and r["version"] == "1"


def test_summaries_and_ranks():
    rows = [lp.tx_row(v0_tx(price=p)) for p in (0, 10, 1_000, 100_000, 714_285)]
    s = lp.summarize(rows, "x")
    assert s["n"] == 5 and s["zero_priority_share"] == 0.2 and s["jito_tip_share"] == 1.0
    assert s["priority_lamports"][50] == 140 and s["price_micro_per_cu"][99] == 714_285
    assert lp.summarize([], "none") == {"label": "none", "n": 0}
    assert lp.pctl([], 50) is None and lp.pctl([3, 1, 2], 50) == 2
    assert lp.rank([1, 2, 3, 4], 2) == 0.5 and lp.rank([], 1) is None


def test_the_recorded_buyback_its_pool_and_its_jito_tip():
    """The BOOST agent's buy of Oct 26: its pool is the coin balance's owner, and it tips Jito 0.0001 SOL."""
    fx = json.loads((ROOT / "tests" / "fixtures" / "pump_txs_oct26.json").read_text())
    tx = fx["buyback"]["tx"]
    agent = lp.keys_of(tx)[0][0]
    pool, mint = lp.pool_of(tx, agent)
    msg = tx["transaction"]["message"]
    assert pool in msg["accountKeys"] and mint and mint != lp.WSOL
    r = lp.tx_row(tx, agent)
    assert r["agent"] and r["pumpswap"] and r["jito_tip"] == 100_000 and r["priority_lamports"] == 2_000
    trade = lp.tx_row(fx["curve_trade"]["tx"])
    assert trade["curve"] and trade["other_relay_tip"] == 1_000_000   # an Astralane tip
    assert lp.tx_row(fx["jupiter_buy"]["tx"])["other_relay_tip"] == 1_000_000   # a Nozomi tip
