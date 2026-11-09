"""research/sale_landing_probe.py (research/SALE_LANDING_NOV08.md): the pure parts, on hand-made data: the agent's
rhythm and its prediction error, the pool's reaction histogram, the price path after a buy and its points, the
block rows, the websocket table."""

import base64
import importlib.util
import struct
from pathlib import Path

import base58

from memebot.constants import PUMP_AMM_PROGRAM

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("sale_landing_probe", ROOT / "research" / "sale_landing_probe.py")
sp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sp)

POOL = "HxNaPy1oYA8xkyg2GSSzcF3VwEX5bH6Mo6BLLAHF3Ack"
USER = "BP8TxUroBDw97JWmc9bfg9bs8PoE6MA71SSihhBNUJR4"


def buys(slots, t0=1_000, idx=100):
    return [{"sig": f"s{i}", "slot": s, "t": t0 + round((s - slots[0]) * 0.2126), "idx": idx}
            for i, s in enumerate(slots)]


def test_gap_stats_measures_the_rhythm_and_predicts_the_next_slot_from_the_median_gap():
    g = sp.gap_stats(buys([100, 152, 204, 257, 309, 361]))
    assert g["gaps"] == [52, 52, 53, 52, 52] and g["gap_median"] == 52
    # from the fourth buy on: 257 predicted at 204 + 52 -> +1; 309 at 257 + 52 -> 0; 361 at 309 + 52 -> 0
    assert g["pred_err"] == [1, 0, 0]
    assert abs(g["ms_per_slot"] - 212.6) < 5
    assert sp.gap_stats(buys([1, 2, 3])) == {}


def sig(slot, idx, err=None):
    return {"slot": slot, "transactionIndex": idx, "err": err, "signature": f"{slot}-{idx}"}


def test_slot_hist_counts_the_pool_s_transactions_by_offset_and_splits_the_agent_s_own_slot():
    pool = [sig(s, 1) for s in range(80, 400)]                     # one successful pool tx a slot
    pool += [sig(200, 0), sig(200, 7), sig(201, 3), sig(201, 4), sig(150, 2, err={"x": 1})]   # extras, one failed
    h = sp.slot_hist(pool, [{"slot": 200, "idx": 5}, {"slot": 300, "idx": 5}])
    assert h["buys"] == 2
    # offset 0: slot 200 (idx 0, 1, 7) + slot 300 (idx 1); offset +1: slot 201 (1, 3, 4) + slot 301 (1)
    assert h["counts"]["-3"] == 2 and h["counts"]["0"] == 4 and h["counts"]["1"] == 4
    assert h["same_before"] == 3 and h["same_after"] == 1      # idx 0, 1 (and 300's 1) before idx 5; idx 7 after
    assert sp.slot_hist(pool, [{"slot": 85, "idx": 1}])["buys"] == 0   # offset -10 not covered


def ev(buy, pb, pq, tok=1_000_000, sol=10**8, pool=POOL, user=USER):
    raw = bytearray(200)
    raw[:8] = sp.ms.BUY_EVENT if buy else sp.ms.SELL_EVENT
    struct.pack_into("<Q", raw, 16, tok)
    struct.pack_into("<Q", raw, 48, pb)
    struct.pack_into("<Q", raw, 56, pq)
    struct.pack_into("<Q", raw, 64, sol)
    struct.pack_into("<Q", raw, 112, sol)
    raw[120:152] = base58.b58decode(pool)
    raw[152:184] = base58.b58decode(user)
    return bytes(raw)


def tx_with_events(events, keys=(USER, POOL, PUMP_AMM_PROGRAM), fee=7_000, err=None, version=0):
    return {"version": version, "slot": 1,
            "transaction": {"signatures": ["x"], "message": {"accountKeys": list(keys), "header": {
                "numRequiredSignatures": 1, "numReadonlySignedAccounts": 0, "numReadonlyUnsignedAccounts": 1},
                "instructions": [{"programIdIndex": 2, "accounts": [0, 1], "data": base58.b58encode(b"s").decode()}]}},
            "meta": {"fee": fee, "err": err, "computeUnitsConsumed": 90_000, "innerInstructions": [],
                     "logMessages": ["Program data: " + base64.b64encode(e).decode() for e in events]}}


def test_amm_events_reads_this_pool_s_trades_only():
    other = "AUdhJFqiTKMVfETJmtvbbpzzV7XUvrUFtQ4g74pkzEH5"
    tx = tx_with_events([ev(False, 10**14, 80 * 10**9), ev(True, 1, 1, pool=other)])
    got = sp.amm_events(tx, POOL)
    assert len(got) == 1 and not got[0]["buy"] and got[0]["pb"] == 10**14 and got[0]["user"] == USER
    assert abs(sp.price_of(got[0]) - 80 / 10**8) < 1e-15


def test_path_of_takes_the_reserves_before_the_first_trade_at_or_after_each_lag():
    def tr(slot, idx, pq):
        return {"slot": slot, "idx": idx, "buy": False, "pb": 10**14, "pq": pq, "tok": 1, "sol": 1, "user": USER}
    interval = {"slot": 500, "idx": 10, "agent": {"pb": 10**14, "pq": 100 * 10**9},
                "trades": [tr(500, 4, 99 * 10**9),     # before the agent in its block: not part of the path
                           tr(500, 12, 102 * 10**9),   # right after it: the state at lag 0 (its lift)
                           tr(503, 1, 101 * 10**9), tr(510, 0, 100 * 10**9), tr(530, 2, 97 * 10**9)],
                "full_cut": 514}
    p = sp.path_of(interval, (1, 3, 4, 10, 11, 20, 50))
    assert p[-1] == 100 / 10**8 and p[0] == 102 / 10**8
    assert p[1] == p[3] == 101 / 10**8          # the first trade at or after slot 501 / 503 is the one at 503
    assert p[4] == p[10] == 100 / 10**8
    assert p[11] == p[20] == 97 / 10**8         # 530 is a sampled trade: exact for lags past the full range
    assert 50 not in p                          # nothing read at or after 550
    # a read capped at slot 508: lags 9-14 may hide an unread trade, so they are left out; 20 is still exact
    capped = sp.path_of({**interval, "full_cut": 508}, (1, 4, 9, 12, 20))
    assert capped[1] == 101 / 10**8 and capped[4] == 100 / 10**8 and 9 not in capped and 12 not in capped
    assert capped[20] == 97 / 10**8
    assert sp.path_of({**interval, "agent": None}, (1,)) is None
    # points: the stake's tokens (0.053 SOL at 0.91x the graduation price) sold 1% lower lose ~1.1 points
    pts = sp.points(0.99 * 1e-7, 1e-7)
    assert -1.2 < pts < -1.0 or abs(pts) < 5    # the exact value depends on the graduation price constant
    assert sp.points(1e-7, 1e-7) == 0.0 and sp.points(0.99e-7, 1e-7) < 0


def test_pool_rows_reduce_a_block_to_the_pool_s_transactions_with_their_position():
    block = {"transactions": [tx_with_events([], keys=("A", "B", "C")),            # not on the pool
                              tx_with_events([ev(False, 10**14, 80 * 10**9)], fee=25_000),
                              tx_with_events([ev(True, 10**14, 80 * 10**9)], err={"x": 1})]}
    rows = sp.pool_rows(block, 777, POOL)
    assert [r["idx"] for r in rows] == [1, 2] and rows[0]["slot"] == 777
    assert rows[0]["prio"] == 20_000 and rows[0]["sells"] and not rows[0]["failed"]
    assert rows[0]["apps"] == [PUMP_AMM_PROGRAM]
    assert rows[1]["failed"] and rows[1]["buys"]


def test_supply_of_and_the_websocket_table():
    raw = bytearray(82)
    struct.pack_into("<Q", raw, 36, 123_456)
    assert sp.supply_of(base64.b64encode(bytes(raw)).decode()) == 123_456
    rec = {"poll_s": 2.0, "ws": [{"at": 10.0, "slot": 1, "supply": 100}, {"at": 20.05, "slot": 2, "supply": 90}],
           "slots": [{"at": 10.0, "slot": 1}, {"at": 20.0, "slot": 2}],
           "polls": [{"asked": 19.0, "at": 19.2, "slot": 1, "supply": 100},
                     {"asked": 21.0, "at": 21.2, "slot": 2, "supply": 90}]}
    text = sp.ws_table(rec)
    assert "1 supply drops" in text and "median 0.050 s" in text and "poll saw it +1.15 s after the websocket" in text
