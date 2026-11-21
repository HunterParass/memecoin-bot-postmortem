"""The decision paths' vault check on real pool transactions (data/chain_paths.pool_rows, Nov 21).

The owner's doctor (Nov 21): all 4 coins read from the chain had pool windows "whose events didn't match the pool's
vault". The buyback agent's boost_buy_and_burn emits two events for its one buy: the pool's BuyEvent (the buyer the PDA
["boost_vault", pool]) and then its BoostBuyAndBurnEvent (the same tokens burned, the pool's tokens after). Read as two
buys, the second's reserve was the vault before the buy while the check expected it after: every agent buy
mismatched, and the agent sits in every pool window. Mechanism counts on pre-Oct-17 pools (public RPC, Nov 21): 4 pools
of Oct 5, 1,594 successful pool transactions in 7 windows (g..g+60, g+20..g+50, g+285..g+330), 342 with the pool's
events; before the fix all 27 of the agent's buys mismatched and nothing else did (0 unreadable, 0 trades without an
event); after it, none, and the agent's own read keeps 27 buys where it kept 0. Today's layout (Nov 21, counts only):
12 of 12 agent buys are the same pair.

The fixture is two real transactions of one Oct 5 pool, unedited (tests/fixtures/pool_boost_tx_oct05.json): an agent
buy and a transaction with two ordinary buys. The tampered copies retell an event in both places a transaction holds
it (its "Program data:" log and its emit_cpi! instruction)."""

import base64
import copy
import json
import struct
from pathlib import Path

import base58
from solders.keypair import Keypair
from solders.pubkey import Pubkey

from memebot.data import chain_paths as cp
from memebot.data.chain_tape import EVENT_IX_TAG, event_payloads

FIX = json.loads((Path(__file__).resolve().parent / "fixtures" / "pool_boost_tx_oct05.json").read_text())
POOL, MINT = FIX["pool"], FIX["mint"]


def events(tx):
    return [r for r in event_payloads(tx) if r[:8] in (cp.BUY_EVENT, cp.SELL_EVENT, cp.BOOST_EVENT)]


def retell(tx, old, new):
    """A copy of `tx` with event `old` told as `new` (None: left out) in its logs and its inner instructions."""
    was = events(tx)
    assert old in was
    tx = copy.deepcopy(tx)
    meta = tx["meta"]
    line = "Program data: " + base64.b64encode(old).decode()
    logs = []
    for x in meta["logMessages"]:
        if x == line:
            if new is None:
                continue
            x = "Program data: " + base64.b64encode(new).decode()
        logs.append(x)
    meta["logMessages"] = logs
    for inner in meta["innerInstructions"]:
        keep = []
        for ix in inner["instructions"]:
            if ix["data"] == base58.b58encode(EVENT_IX_TAG + old).decode():
                if new is None:
                    continue
                ix = dict(ix, data=base58.b58encode(EVENT_IX_TAG + new).decode())
            keep.append(ix)
        inner["instructions"] = keep
    want = [new if y == old else y for y in was]
    assert events(tx) == [y for y in want if y is not None]   # retold in both places, or the old one would stay
    return tx


def with_u64(raw, at, value):
    return raw[:at] + struct.pack("<Q", value) + raw[at + 8:]


def vault(tx, which):
    return cp._balances(tx, which, POOL)[MINT]


def test_the_agents_buy_on_chain_is_two_events_for_one_trade_and_matches_the_vault():
    tx = FIX["boost"]
    buy, boost = events(tx)
    assert buy[:8] == cp.BUY_EVENT and boost[:8] == cp.BOOST_EVENT                     # the pool's, then the agent's
    assert cp._key(buy, 120) == POOL and cp._key(boost, 80) == POOL
    assert cp._key(buy, 152) == cp.boost_authority(POOL)                              # the buyer: the agent's PDA
    assert cp.derive_ata(cp.boost_authority(POOL), cp.SOL_MINT, cp.TOKEN_PROGRAM) == cp.boost_vault(POOL)
    tokens = cp._u64(buy, 16)
    assert cp._u64(boost, 160) == tokens                                              # the same tokens, burned
    assert cp._u64(buy, 48) == vault(tx, "preTokenBalances")                          # the reserve before: the vault
    assert cp._u64(boost, 192) == vault(tx, "postTokenBalances") == vault(tx, "preTokenBalances") - tokens
    for only_agent in (False, True):
        rows, skipped, mismatched = cp.pool_rows(tx, POOL, MINT, 7, only_agent=only_agent)
        assert (len(rows), skipped, mismatched) == (1, 0, 0)
        r = rows[0]
        assert r[cp.R_BUY] is True and r[cp.R_TOK] == tokens / cp.TOKEN_UNITS and r[cp.R_PX] > 0
        assert r[cp.R_WALLET] == cp._key(boost, 112) == tx["transaction"]["message"]["accountKeys"][0]   # signer
        assert r[cp.R_IDX] == 7 * 64 and r[cp.R_TX] == tx["transaction"]["signatures"][0]
    # the BuyEvent's constant-product price and the agent's exact one (with the pool's virtual SOL) agree
    px = cp.post_price(True, tokens, cp._u64(buy, 64), cp._u64(buy, 80), cp._u64(buy, 48))
    assert abs(px / rows[0][cp.R_PX] - 1) < 1e-3


def test_the_pair_is_one_trade_only_when_it_is_the_agents_own_buy():
    """Not looser than needed: an agent event after someone else's buy of the same size, or one whose tokens after
    don't follow the buy, is a second trade the vault didn't make; an agent event alone (no BuyEvent) is read as
    before, against the vault."""
    tx = FIX["boost"]
    buy, boost = events(tx)
    other = bytes(Pubkey.from_string(str(Keypair().pubkey())))
    for bad in (retell(tx, buy, buy[:152] + other + buy[184:]),                       # another buyer
                retell(tx, boost, with_u64(boost, 192, cp._u64(boost, 192) - 1))):    # tokens after off by one
        assert cp.pool_rows(bad, POOL, MINT, 0) == ([], 0, 1)
    alone = retell(tx, buy, None)
    rows, skipped, mismatched = cp.pool_rows(alone, POOL, MINT, 0)
    assert (len(rows), skipped, mismatched) == (1, 0, 0) and rows[0][cp.R_WALLET] == cp._key(boost, 112)
    # the BuyEvent alone (no agent event): one buy by the PDA, matched
    rows, _, mismatched = cp.pool_rows(retell(tx, boost, None), POOL, MINT, 0)
    assert len(rows) == 1 and mismatched == 0 and rows[0][cp.R_WALLET] == cp.boost_authority(POOL)
    assert cp.pool_rows(retell(tx, buy, None), POOL, MINT, 0, only_agent=True)[0]
    assert cp.pool_rows(retell(tx, boost, None), POOL, MINT, 0, only_agent=True) == ([], 0, 0)


def test_two_buys_of_the_pool_in_one_transaction_each_move_the_vault():
    tx = FIX["two_buys"]
    first, second = events(tx)
    assert cp._u64(first, 48) == vault(tx, "preTokenBalances")
    assert cp._u64(second, 48) == cp._u64(first, 48) - cp._u64(first, 16)
    rows, skipped, mismatched = cp.pool_rows(tx, POOL, MINT, 3)
    assert (len(rows), skipped, mismatched) == (2, 0, 0)
    assert [r[cp.R_IDX] for r in rows] == [3 * 64, 3 * 64 + 1] and all(r[cp.R_BUY] for r in rows)
    bad = retell(tx, second, with_u64(second, 48, cp._u64(first, 48)))                 # the second said the first's
    assert cp.pool_rows(bad, POOL, MINT, 3) == ([], 0, 1)
