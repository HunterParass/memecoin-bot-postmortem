"""The live-path dry run of Nov 8 (research/LIVE_DRYRUN_NOV08.md, research/live_dryrun.py): the guard's fix for spam
airdrops (a token account that arrives with the spammer's close authority no longer blocks every trade; a change to a
delegate or close authority still does), the authorities read with the wallet's accounts, and the dry run's own
helpers (a watch-only wallet that signs nothing, an executor that stops where it would send)."""

import base64
import importlib.util
from pathlib import Path

import pytest
from solders.keypair import Keypair
from solders.pubkey import Pubkey

from memebot.config import ExecutionConfig
from memebot.constants import TOKEN_2022_PROGRAM
from memebot.data import chain_takers as ct
from memebot.execution.accounts import TokenAccount, parse_token_accounts
from memebot.execution.live import LiveExecutor
from memebot.execution.route_build import token_guard
from memebot.execution.wallet import WalletError
from memebot.models import Fill, OrderRequest, Side, Stage

ROOT = Path(__file__).resolve().parent.parent
SPAMMER = "Fqx6DJT33Bxy1zYysxFhX7NiWcSYUau5JZiKXcvJooyB"   # the close authority seen on a frozen airdrop, Nov 8
OTHER = "FoMxbd1aQ9AzDedCDXj2u8mLEp6nchXLuP19cBQA8Nsv"


def dryrun():
    spec = importlib.util.spec_from_file_location("live_dryrun", ROOT / "research" / "live_dryrun.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def account(owner: str, amount: int, delegate: str | None = None, close: str | None = None) -> dict:
    """A simulated SPL token account (165 bytes) as simulateTransaction returns it."""
    def opt(key: str | None) -> bytes:
        return (b"\x01\0\0\0" + bytes(Pubkey.from_string(key))) if key else bytes(36)
    raw = bytes(32) + bytes(Pubkey.from_string(owner)) + amount.to_bytes(8, "little") + opt(delegate) \
        + bytes([1]) + bytes(12) + bytes(8) + opt(close)
    assert len(raw) == 165
    return {"data": [base64.b64encode(raw).decode(), "base64"]}


def test_a_spam_airdrop_with_a_close_authority_no_longer_blocks_every_trade():
    me = str(Keypair().pubkey())
    spam = "Spam11111111111111111111111111111111111111"
    after = [account(me, 1_000_000, close=SPAMMER)]
    # as the guard stood (no `before`): the airdrop's close authority read as someone else's hold on our account
    assert "hold on our token account" in token_guard([spam], after, {spam: 1_000_000}, me, {})
    # with what the account carried before the transaction, an unchanged authority passes...
    assert token_guard([spam], after, {spam: 1_000_000}, me, {}, {spam: (None, SPAMMER)}) is None
    # ...a changed or new one is still refused, and so is a change of owner
    assert "hold on" in token_guard([spam], after, {spam: 1_000_000}, me, {}, {spam: (None, OTHER)})
    assert "hold on" in token_guard([spam], [account(me, 1_000_000, delegate=OTHER, close=SPAMMER)],
                                    {spam: 1_000_000}, me, {}, {spam: (None, SPAMMER)})
    assert "hold on" in token_guard([spam], [account(OTHER, 1_000_000, close=SPAMMER)], {spam: 1_000_000}, me, {},
                                    {spam: (None, SPAMMER)})
    # the tokens are still watched
    assert "takes 1 tokens" in token_guard([spam], [account(me, 999_999, close=SPAMMER)], {spam: 1_000_000}, me, {},
                                           {spam: (None, SPAMMER)})


def test_parse_token_accounts_reads_the_delegate_and_close_authority():
    value = [{"pubkey": "A", "account": {"owner": TOKEN_2022_PROGRAM, "lamports": 2_039_280, "data": {"parsed": {
        "info": {"mint": "M", "state": "frozen", "closeAuthority": SPAMMER, "delegate": None,
                 "tokenAmount": {"amount": "5", "decimals": 6}}}}}}]
    [a] = parse_token_accounts(value, TOKEN_2022_PROGRAM)
    assert (a.delegate, a.close_authority, a.state) == (None, SPAMMER, "frozen")
    # older constructions (positional, no authorities) still work
    assert TokenAccount("a", "m", TOKEN_2022_PROGRAM, 1, 6, "initialized", 0).close_authority is None


async def test_held_records_the_authorities_the_guard_compares_with():
    kp = Keypair()

    class Rpc:
        async def get_token_accounts(self, owner):
            return [TokenAccount("A", "M1", TOKEN_2022_PROGRAM, 7, 6, "frozen", 0, None, SPAMMER),
                    TokenAccount("B", "M2", TOKEN_2022_PROGRAM, 0, 6, "initialized", 0, OTHER, None)]

    from memebot.execution.wallet import Wallet
    ex = LiveExecutor(ExecutionConfig(), Wallet(kp), Rpc(), None, None)
    assert await ex._held() == {"A": 7}   # an empty account isn't watched
    assert ex._authorities == {"A": (None, SPAMMER)}


def test_watch_wallet_signs_nothing():
    m = dryrun()
    me = str(Keypair().pubkey())
    w = m.WatchWallet(me)
    assert w.pubkey == me
    with pytest.raises(WalletError):
        w.sign_tx_bytes(b"\0" * 10)


async def test_dry_run_executor_stops_where_it_would_send():
    m = dryrun()
    from solders.hash import Hash
    from solders.message import MessageV0
    from solders.transaction import VersionedTransaction
    kp = Keypair()
    msg = MessageV0.try_compile(kp.pubkey(), [], [], Hash.default())
    signed = bytes(VersionedTransaction(msg, [kp]))
    ex = m.DryRunExecutor(ExecutionConfig(), m.WatchWallet(str(kp.pubkey())), None, None, None)
    req = OrderRequest(mint="M", side=Side.BUY, stage=Stage.CURVE, sol_amount=0.05)
    fill = await ex._send_and_measure(req, signed, 1.0, 0, 6, spend_lamports=50_000_000, fee_sol=0.0001)
    assert isinstance(fill, Fill) and not fill.success and fill.error == m.NOT_SENT
    assert ex.reached_send[0]["signers"] == 1 and ex.reached_send[0]["fee_sol"] == 0.0001


def test_chain_takers_read_wallets_and_coins_from_transaction_records():
    payer = str(Keypair().pubkey())
    tx = {"blockTime": 1_700_000_000, "transaction": {"message": {"accountKeys": [payer, "X"]}},
          "meta": {"err": None, "postBalances": [150_000_000, 1], "preBalances": [200_000_000, 1],
                   "preTokenBalances": [{"owner": payer, "mint": "COIN", "uiTokenAmount": {"amount": "2"}}],
                   "postTokenBalances": [{"owner": payer, "mint": "COIN", "uiTokenAmount": {"amount": "42"}},
                                         {"owner": "X", "mint": "COIN", "uiTokenAmount": {"amount": "9"}}]}}
    assert ct.holder_from_tx(tx, "COIN") == (payer, 42)
    assert ct.holder_from_tx(tx, "OTHER") is None
    assert ct.payer_sol(tx) == (payer, 0.15)
    # the swap-api row shape swap-check reads: [ts, wallet, is_buy, sol, tokens, price]
    assert ct.trade_row(tx, "COIN") == [1_700_000_000, payer, True, 0.05, 40 / 1e6, None]
    assert ct.trade_row(tx, "OTHER") is None
    failed = {**tx, "meta": {**tx["meta"], "err": {"x": 1}}}
    assert ct.holder_from_tx(failed, "COIN") is None and ct.trade_row(failed, "COIN") is None
    # a program-owned fee payer (a PDA) is nobody to simulate as
    pda = str(Pubkey.find_program_address([b"x"], Pubkey.from_string(TOKEN_2022_PROGRAM))[0])
    assert ct.payer_sol({**tx, "transaction": {"message": {"accountKeys": [pda]}}}) is None
    assert ct.mint_of_boost_buy({"meta": {"err": None, "preTokenBalances": [{"mint": ct.SOL_MINT}],
                                          "postTokenBalances": [{"mint": "COIN"}]}}) == "COIN"
    assert ct.mint_of_boost_buy({"meta": {"err": None, "postTokenBalances": [{"mint": "A"}, {"mint": "B"}]}}) is None


async def test_chain_takers_find_coins_on_the_boost_authority_and_the_curve():
    coin = str(Keypair().pubkey())
    curve = ct.bonding_curve_address(coin)
    # a standard curve half-way (virtual reserves keep k), not complete, not Mayhem
    v_tok, v_sol = 800_000_000_000_000, int(30e9 * 1_073_000_000 / 800_000_000)
    raw = bytes(8) + v_tok.to_bytes(8, "little") + v_sol.to_bytes(8, "little") + bytes(24) + bytes(1) + bytes(117)

    class Rpc:
        def __init__(self):
            self.calls = []

        async def get_signatures(self, address, limit=100):
            self.calls.append(("sigs", address))
            return [{"signature": "s1", "err": {"x": 1}}, {"signature": "s2", "err": None}]

        async def get_transaction(self, sig):
            return {"meta": {"err": None, "postBalances": [1], "preTokenBalances": [{"mint": ct.SOL_MINT}],
                             "postTokenBalances": [{"mint": coin, "owner": curve, "uiTokenAmount": {"amount": "1"}}]},
                    "transaction": {"message": {"accountKeys": ["X"]}}}

        async def call(self, method, params):
            assert method == "getAccountInfo" and params[0] == curve
            return {"value": {"data": [base64.b64encode(raw).decode(), "base64"]}}

    rpc = Rpc()
    [pool] = await ct.boost_coins(rpc, 1)
    assert pool["mint"] == coin and pool["pool"] == ct.canonical_pool(coin)
    [c] = await ct.curve_coins(rpc, 1)
    assert c["mint"] == coin and c["curve"] == curve and c["price_sol"] > 0
    assert rpc.calls == [("sigs", ct.BOOST_AUTHORITY), ("sigs", ct.PUMP_PROGRAM)]


def test_dry_run_reads_the_programs_a_simulation_invoked():
    m = dryrun()
    logs = ["Program JUP6LkbZbjS1jKKwapdHNy74zcZ3tLUZoi5QNyVTaV4 invoke [1]", "Program log: Instruction: RouteV2",
            "Program pAMMBay6oceH9fJKBRHGP5D4bD4sWpmSwMn52FMfXEA invoke [2]", "Program log: Instruction: SellV2",
            "Program pAMMBay6oceH9fJKBRHGP5D4bD4sWpmSwMn52FMfXEA success"]
    progs, names = m.invoked(logs)
    assert progs == ["JUP6LkbZbjS1jKKwapdHNy74zcZ3tLUZoi5QNyVTaV4", "pAMMBay6oceH9fJKBRHGP5D4bD4sWpmSwMn52FMfXEA"]
    assert names == ["RouteV2", "SellV2"]
