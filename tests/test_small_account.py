"""Small-bankroll profile, route-aware costs and token-account deposit reclaiming."""

import asyncio

import pytest
import yaml
from solders.keypair import Keypair
from solders.transaction import VersionedTransaction

from memebot.config import Config, ExecutionConfig
from memebot.constants import TOKEN_2022_PROGRAM, TOKEN_ACCOUNT_RENT_SOL, TOKEN_PROGRAM
from memebot.execution.accounts import (
    ACCOUNTS_PER_TX,
    TokenAccount,
    build_reclaim_messages,
    burn_ix,
    close_account_ix,
    parse_token_accounts,
    plan_reclaim,
    reclaim_accounts,
    unsigned_tx_bytes,
)
from memebot.execution.wallet import Wallet
from memebot.models import Stage
from memebot.profiles import apply_overrides, bankroll_overrides
from memebot.risk.costs import CostModel

from .test_engine import make_engine
from .conftest import make_candidate

BLOCKHASH = "4sGjMW1sUnHzSxGspuhpqLDx6wiyjNtZAMdL4VZHirAn"
MINT_A = "So11111111111111111111111111111111111111112"
MINT_B = "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"


def acct(mint=MINT_A, amount=0, program=TOKEN_PROGRAM, state="initialized"):
    return TokenAccount(address=str(Keypair().pubkey()), mint=mint, program=program, amount=amount, decimals=6,
                        state=state, lamports=2_039_280)


# ---------------------------------------------------------------- profile
def test_bankroll_profile_rewrites_config_and_keeps_comments():
    text = open("config.example.yaml").read()
    out = apply_overrides(text, bankroll_overrides(0.8))
    cfg = Config(**yaml.safe_load(out))
    assert cfg.risk.starting_balance_sol == 0.8
    assert cfg.risk.max_open_positions == 3
    assert cfg.risk.max_position_sol == pytest.approx(0.12)
    assert cfg.risk.min_position_sol == pytest.approx(0.04)
    assert cfg.review.enabled is False
    # other sections with an `enabled` key are untouched
    assert cfg.strategies.boost.enabled and cfg.ml.enabled
    assert "# kill switch: stop everything until you reset it" in out
    assert out.count("\n") == text.count("\n")


def test_big_bankroll_only_sets_balance():
    assert bankroll_overrides(10) == {("risk", "starting_balance_sol"): 10.0}


def test_apply_overrides_appends_missing_keys():
    out = apply_overrides("risk:\n  a: 1\nexits:\n  b: 2\n", {("risk", "c"): 3, ("new", "d"): True})
    data = yaml.safe_load(out)
    assert data == {"risk": {"a": 1, "c": 3}, "exits": {"b": 2}, "new": {"d": True}}


def test_small_account_positions_are_worth_their_fees():
    cfg = Config(**yaml.safe_load(apply_overrides(open("config.example.yaml").read(), bankroll_overrides(0.8))))
    cm = CostModel(cfg.execution)
    rt = cm.round_trip(cfg.risk.min_position_sol, Stage.MIGRATED, 60_000, 130, 250_000, "pumpswap", 1)
    assert rt.fixed_pct < 3.0  # network fees stay a minor part of the cost even at the minimum size


# ------------------------------------------------------------------ costs
def test_fixed_cost_depends_on_route():
    cm = CostModel(ExecutionConfig(router="auto", priority_fee_sol=0.002, jupiter_tx_cost_sol=0.0003))
    assert cm.fixed_cost_sol(Stage.CURVE) == pytest.approx(0.002005)
    assert cm.fixed_cost_sol(Stage.MIGRATED) == pytest.approx(0.000305)
    jup_only = CostModel(ExecutionConfig(router="jupiter", priority_fee_sol=0.002, jupiter_tx_cost_sol=0.0003))
    assert jup_only.fixed_cost_sol(Stage.CURVE) == pytest.approx(0.000305)


def test_unreclaimed_deposit_is_a_cost():
    keep = CostModel(ExecutionConfig(close_empty_accounts=True)).round_trip(0.05, Stage.MIGRATED, 1e6, 130, 1e6, "raydium", 48)
    lose = CostModel(ExecutionConfig(close_empty_accounts=False)).round_trip(0.05, Stage.MIGRATED, 1e6, 130, 1e6, "raydium", 48)
    assert lose.fixed_pct - keep.fixed_pct == pytest.approx((TOKEN_ACCOUNT_RENT_SOL - 0.00001) / 0.05 * 100)


# --------------------------------------------------------------- accounts
def test_parse_token_accounts():
    value = [{"pubkey": "Acc1", "account": {"owner": TOKEN_2022_PROGRAM, "lamports": 2074080, "data": {"parsed": {
        "info": {"mint": MINT_A, "state": "initialized", "tokenAmount": {"amount": "0", "decimals": 6}}}}}},
             {"pubkey": "Bad", "account": {"data": {"parsed": {"info": {}}}}}]
    [a] = parse_token_accounts(value, TOKEN_PROGRAM)
    assert (a.address, a.mint, a.program, a.amount, a.lamports) == ("Acc1", MINT_A, TOKEN_2022_PROGRAM, 0, 2074080)


def test_instruction_layouts():
    owner = str(Keypair().pubkey())
    a = acct()
    close = close_account_ix(a.address, owner, TOKEN_PROGRAM)
    assert bytes(close.data) == bytes([9])
    assert [str(m.pubkey) for m in close.accounts] == [a.address, owner, owner]
    assert close.accounts[2].is_signer and not close.accounts[0].is_signer and close.accounts[1].is_writable
    burn = burn_ix(a.address, MINT_A, owner, 1234, TOKEN_2022_PROGRAM)
    assert bytes(burn.data) == bytes([8]) + (1234).to_bytes(8, "little")
    assert str(burn.program_id) == TOKEN_2022_PROGRAM


def test_plan_reclaim_is_conservative():
    empty, dust, frozen, held = acct(), acct(MINT_B, amount=5), acct(state="frozen"), acct("Held111", amount=0)
    chosen, skipped = plan_reclaim([empty, dust, frozen, held], protect_mints=["Held111"])
    assert chosen == [empty]
    assert len(skipped) == 3 and any("--burn" in s for s in skipped)
    chosen, _ = plan_reclaim([empty, dust], burn_mints=[MINT_B])
    assert chosen == [empty, dust]
    chosen, _ = plan_reclaim([empty, dust], only_mints=[MINT_B], burn_mints=[MINT_B])
    assert chosen == [dust]


def test_reclaim_transactions_are_signable_and_batched():
    kp = Keypair()
    wallet = Wallet(kp)
    accounts = [acct() for _ in range(ACCOUNTS_PER_TX + 3)] + [acct(MINT_B, amount=7)]
    msgs = build_reclaim_messages(wallet.pubkey, accounts, BLOCKHASH)
    assert len(msgs) == 2
    for m in msgs:
        raw = wallet.sign_tx_bytes(unsigned_tx_bytes(m))
        assert len(raw) <= 1232
        tx = VersionedTransaction.from_bytes(raw)
        assert tx.verify_with_results() == [True]


class FakeRpc:
    def __init__(self, fail=False):
        self.sent = []
        self.fail = fail

    async def get_latest_blockhash(self):
        return BLOCKHASH

    async def send_transaction(self, tx_b64, skip_preflight=True):
        assert skip_preflight is False
        self.sent.append(tx_b64)
        return f"sig{len(self.sent)}"

    async def signature_status(self, sig):
        return {"err": {"InstructionError": [2, "x"]}} if self.fail else {"confirmationStatus": "confirmed"}


async def test_reclaim_accounts_reports_sol():
    wallet = Wallet(Keypair())
    rpc = FakeRpc()
    res = await reclaim_accounts(rpc, wallet, [acct(), acct()])
    assert res.closed == 2 and res.sol_reclaimed == pytest.approx(2 * 0.00203928) and len(rpc.sent) == 1
    bad = await reclaim_accounts(FakeRpc(fail=True), wallet, [acct()])
    assert bad.closed == 0 and bad.errors
    dry = await reclaim_accounts(rpc, wallet, [acct(amount=3)], dry_run=True)
    assert dry.closed == 1 and dry.burned == 1 and len(rpc.sent) == 1


async def test_engine_closes_the_account_after_a_full_exit():
    eng, market, clock = make_engine()
    calls = []

    async def closer(mints, protect=()):
        calls.append((mints, list(protect)))
        return 1

    eng.executor.close_token_accounts = closer
    eng.executor.simulated = False  # pretend to be live
    await eng.add_candidate(make_candidate("GOOD"))
    await eng.evaluate_once()
    clock.advance(25)
    await eng.evaluate_once()
    [p] = eng.portfolio.open_positions()
    assert await eng.sell_position(p.mint) == f"Sold {p.symbol}."
    await asyncio.sleep(0)
    assert calls == [([p.mint], [])]
