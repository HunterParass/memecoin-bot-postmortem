"""Signing guard (security audit, Oct 12): every crafted malicious transaction is refused before anything is signed
for the RPC or sent, and normal swaps still go. 12 of these failed on the code before the guard: a second Jupiter route
draining our USDC, a slow SOL drain inside the slack, a pool instruction that isn't a trade, on-chain limits and
platform fees nobody checked, a signed transaction handed to the simulating RPC, PumpPortal approvals, sales paying a
stranger, durable nonces, and the profit sweep signing Jupiter's /order blind."""

import base64

import pytest
from solders.keypair import Keypair
from solders.transaction import VersionedTransaction

from memebot.constants import LAMPORTS_PER_SOL, SOL_MINT, TOKEN_2022_PROGRAM, USDC_MINT
from memebot.execution.live import LiveExecutor
from memebot.execution.wallet import WalletError
from memebot.models import OrderRequest, Side, Stage
from tests.test_route_build import (ATA, MINT, SYSTEM, BuildJupiter, acc, build_response, buy, executor, ix,
                                    stranger)

from tests.sec_attacks import (EvilPP, SimRpc, advance_nonce, approve, auto, coin_ata, curve_buy,
                                jup_route, pump_sell, pumpswap_create_pool, sell_req, set_authority, sys_transfer,
                                token_account_bytes, usdc_ata, wsol_ata)


@pytest.fixture(autouse=True)
def fast(monkeypatch):
    monkeypatch.setattr(LiveExecutor, "poll_s", 0.0)
    monkeypatch.setattr(LiveExecutor, "meta_wait_s", 0.0)
    monkeypatch.setattr(LiveExecutor, "expiry_wait_s", 0.2)


@pytest.fixture(autouse=True)
def unchecked_routers_for_these_tests(monkeypatch):
    """These tests drive the /order and PumpPortal paths themselves (their own guards); a real run refuses those
    routers outright since round 5 (live.UNCHECKED_ROUTER), which test_live_path_audit_oct15 covers."""
    monkeypatch.setattr(LiveExecutor, "unchecked_routers", True)


def refused(fill, rpc, *words):
    assert not fill.success and not rpc.sent, fill
    assert any(w in (fill.error or "") for w in words), fill.error


def usdc_after(me, amount=500_000_000, owner=None, delegate=None, close=None):
    return {"lamports": 2039280, "data": token_account_bytes(owner or me, amount, mint=USDC_MINT, delegate=delegate,
                                                               close_authority=close)}


# ---------------- /build ----------------------------------------------------------------------------------------

async def test_B1_B2_a_second_jupiter_route_is_refused():
    kp = Keypair(); me = str(kp.pubkey())
    for extra in (jup_route(me, usdc_ata(me), wsol_ata(me), dest_override=stranger(), dest_mint=SOL_MINT),
                  jup_route(me, wsol_ata(me), wsol_ata(me), dest_override=stranger(), in_amount=5_000_000,
                            dest_mint=SOL_MINT)):
        resp = build_response(kp.pubkey()); resp["otherInstructions"] = [extra]
        rpc = SimRpc(me, post={usdc_ata(me): usdc_after(me, 0)})
        refused(await executor(rpc, BuildJupiter(resp), kp).buy(buy()), rpc, "second swap")
        assert not rpc.simulated_txs   # refused before anything left the machine


async def test_guard_catches_a_drain_hidden_inside_the_one_allowed_swap():
    """The Jupiter route's leg accounts include our USDC account and the node's simulation shows it emptied: the
    static check can't read a route plan, the token guard sees the result."""
    kp = Keypair(); me = str(kp.pubkey())
    resp = build_response(kp.pubkey())
    resp["swapInstruction"].pop("fit")   # keep this exact instruction (a buy: 0.05 SOL in)
    resp["swapInstruction"]["accounts"].append(acc(usdc_ata(me), writable=True))
    rpc = SimRpc(me, post={usdc_ata(me): usdc_after(me, 0)})
    refused(await executor(rpc, BuildJupiter(resp), kp).buy(buy()), rpc, "takes 500000000 tokens")
    rpc = SimRpc(me, post={usdc_ata(me): usdc_after(me, delegate=stranger())})        # or an Approve inside it
    refused(await executor(rpc, BuildJupiter(resp), kp).buy(buy()), rpc, "someone else a hold")


async def test_B3_pool_instructions_other_than_trades_are_refused():
    kp = Keypair(); me = str(kp.pubkey())
    resp = build_response(kp.pubkey()); resp["otherInstructions"] = [pumpswap_create_pool(me, usdc_ata(me), wsol_ata(me))]
    rpc = SimRpc(me)
    refused(await executor(rpc, BuildJupiter(resp), kp).buy(buy()), rpc, "isn't part of a swap")


async def test_B4_B5_onchain_limits_must_match_the_routes_minimum():
    kp = Keypair(); me = str(kp.pubkey())
    for swap, why in ((jup_route(me, wsol_ata(me), coin_ata(me), slippage_bps=10_000), "accepts 0 out"),
                      (jup_route(me, wsol_ata(me), coin_ata(me), fee_bps=255, fee_account=stranger()), "platform fee"),
                      (jup_route(me, wsol_ata(me), coin_ata(me), dest_override=stranger()), "pays to"),
                      (jup_route(me, wsol_ata(me), coin_ata(me), in_amount=5 * LAMPORTS_PER_SOL), "may take"),
                      (jup_route(me, usdc_ata(me), coin_ata(me)), "takes from")):
        resp = build_response(kp.pubkey()); resp["swapInstruction"] = swap
        rpc = SimRpc(me)
        refused(await executor(rpc, BuildJupiter(resp), kp).buy(buy()), rpc, why)
    resp = build_response(kp.pubkey(), out=60_000_000, min_out=51_000_000)
    resp["swapInstruction"] = pump_sell(me, 1_000_000, min_sol_out=0)
    rpc = SimRpc(me, after_sol=10.059, after_tokens=0, token_raw=1_000_000)
    refused(await executor(rpc, BuildJupiter(resp), kp).sell(sell_req()), rpc, "accepts 0 out")


async def test_B6_the_simulation_only_ever_sees_an_unsigned_transaction():
    kp = Keypair(); me = str(kp.pubkey())
    rpc = SimRpc(me, after_tokens=10)
    refused(await executor(rpc, BuildJupiter(build_response(kp.pubkey())), kp).buy(buy()), rpc, "promised")
    assert not rpc.simulated_signature_valid()


async def test_B7_an_urgent_sale_with_the_simulation_down_still_gets_the_static_checks():
    kp = Keypair(); me = str(kp.pubkey())
    resp = build_response(kp.pubkey(), out=60_000_000, min_out=45_000_000)
    resp["otherInstructions"] = [jup_route(me, usdc_ata(me), wsol_ata(me), dest_override=stranger(), dest_mint=SOL_MINT)]
    rpc = SimRpc(me, after_sol=10.059, after_tokens=0, token_raw=1_000_000, sim_raises=TimeoutError("rpc slow"))
    refused(await executor(rpc, BuildJupiter(resp), kp).sell(sell_req(urgent=True, slippage=2500)), rpc, "second swap")


async def test_normal_build_swaps_still_go_while_we_hold_usdc_and_the_coin():
    kp = Keypair(); me = str(kp.pubkey())
    rpc = SimRpc(me)                                                     # buy: USDC untouched
    fill = await executor(rpc, BuildJupiter(build_response(kp.pubkey())), kp).buy(buy())
    assert fill.success and rpc.sent and usdc_ata(me) in rpc.watched
    tx = VersionedTransaction.from_bytes(base64.b64decode(rpc.sent[0]))
    assert all(tx.verify_with_results())
    resp = build_response(kp.pubkey(), out=60_000_000, min_out=51_000_000)   # sale of the whole bag
    rpc = SimRpc(me, after_sol=10.059, after_tokens=0, token_raw=1_000_000)
    fill = await executor(rpc, BuildJupiter(resp), kp).sell(sell_req())
    assert fill.success and rpc.sent and coin_ata(me) in rpc.watched


async def test_a_sale_may_not_take_more_of_the_coin_than_ordered():
    kp = Keypair(); me = str(kp.pubkey())
    resp = build_response(kp.pubkey(), out=30_000_000, min_out=25_500_000)
    rpc = SimRpc(me, after_sol=10.03, after_tokens=0, token_raw=2_000_000)   # asked to sell half, the route takes all
    fill = await executor(rpc, BuildJupiter(resp), kp).sell(OrderRequest(
        mint=MINT, side=Side.SELL, stage=Stage.MIGRATED, token_amount=1.0, slippage_bps=1500, sol_price_usd=150.0))
    refused(fill, rpc, "takes 2000000 tokens")


# ---------------- PumpPortal --------------------------------------------------------------------------------------

def pp_buy_ixs(me, *extra):
    return [ix(ATA, [acc(me, True, True), acc(coin_ata(me), writable=True), acc(me), acc(MINT), acc(SYSTEM),
                     acc(TOKEN_2022_PROGRAM)], bytes([1])), *extra]


async def test_P1_pumpportal_approve_or_setauthority_on_our_usdc_is_refused():
    kp = Keypair(); me = str(kp.pubkey()); who = stranger()
    for extra, post in ((approve(usdc_ata(me), who, me), usdc_after(me, delegate=who)),
                        (set_authority(usdc_ata(me), me, who, kind=2), usdc_after(me, owner=who)),
                        (set_authority(usdc_ata(me), me, who, kind=3), usdc_after(me, close=who))):
        rpc = SimRpc(me, after_sol=10 - 0.0516, post={usdc_ata(me): post})
        refused(await auto(rpc, EvilPP(me, pp_buy_ixs(me, extra)), kp).buy(curve_buy()), rpc, "someone else a hold")
        assert not rpc.simulated_signature_valid()


async def test_P2_P4_pumpportal_sale_must_pay_us_and_the_simulation_must_answer():
    kp = Keypair(); me = str(kp.pubkey())
    rpc = SimRpc(me, after_sol=10 - 0.0001, after_tokens=0, token_raw=1_000_000)
    fill = await auto(rpc, EvilPP(me, [pump_sell(me, 1_000_000)]), kp).sell(
        OrderRequest(mint=MINT, side=Side.SELL, stage=Stage.CURVE, token_amount=1.0, slippage_bps=1500))
    refused(fill, rpc, "pays us nothing")
    rpc = SimRpc(me, no_accounts=True)
    refused(await auto(rpc, EvilPP(me, [sys_transfer(me, stranger(), 9 * LAMPORTS_PER_SOL)]), kp).buy(curve_buy()),
            rpc, "didn't return")


async def test_P3_a_durable_nonce_transaction_is_never_signed():
    kp = Keypair(); me = str(kp.pubkey())
    rpc = SimRpc(me, after_sol=10 - 0.0516)
    with pytest.raises(WalletError, match="durable nonce"):
        await auto(rpc, EvilPP(me, pp_buy_ixs(me, advance_nonce(stranger(), me))), kp).buy(curve_buy())
    assert not rpc.sent


async def test_normal_pumpportal_trades_still_go():
    kp = Keypair(); me = str(kp.pubkey())
    rpc = SimRpc(me, after_sol=10 - 0.0516)
    assert (await auto(rpc, EvilPP(me, pp_buy_ixs(me)), kp).buy(curve_buy())).success and rpc.sent
    rpc = SimRpc(me, after_sol=10.05, after_tokens=0, token_raw=1_000_000)
    fill = await auto(rpc, EvilPP(me, [pump_sell(me, 1_000_000, 40_000_000)]), kp).sell(
        OrderRequest(mint=MINT, side=Side.SELL, stage=Stage.CURVE, token_amount=1.0, slippage_bps=1500))
    assert rpc.sent


# ---------------- Jupiter /order (profit sweep) -----------------------------------------------------------------

async def test_J1_the_profit_sweep_goes_through_build_and_its_checks():
    """Round 5: the sweep signed Jupiter's /order transaction, checked only by simulation. It now goes through /build
    like every trade: check_route reads each instruction, and its minimum out must clear $1 a USDC."""
    from tests.test_route_build import BuildRpc
    kp = Keypair(); me = str(kp.pubkey()); who = stranger()
    LiveExecutor.unchecked_routers = False
    try:
        # a route that also pays someone: refused before signing, nothing sent
        jup = BuildJupiter(build_response(kp.pubkey(), out=30_000_000, min_out=29_900_000,
                                          extra=[sys_transfer(me, who, 9 * LAMPORTS_PER_SOL)]))
        rpc = BuildRpc(after_sol=9.799, after_tokens=30_000_000)
        fill = await executor(rpc, jup, kp).swap_to_stable(0.2, 150.0, USDC_MINT)
        assert not fill.success and "unsafe route" in fill.error and not rpc.sent
        # a quote far under $1 a USDC: refused by our own price floor
        jup = BuildJupiter(build_response(kp.pubkey(), out=1_000_000, min_out=995_000))
        rpc = BuildRpc(after_sol=9.799, after_tokens=1_000_000)
        fill = await executor(rpc, jup, kp).swap_to_stable(0.2, 150.0, USDC_MINT)
        assert not fill.success and "price floor" in fill.error and not rpc.sent
        # the honest sweep: 0.2 SOL in at $150, ~30 USDC out
        jup = BuildJupiter(build_response(kp.pubkey(), out=30_000_000, min_out=29_900_000))
        rpc = BuildRpc(after_sol=9.799, after_tokens=30_000_000)
        fill = await executor(rpc, jup, kp).swap_to_stable(0.2, 150.0, USDC_MINT)
        assert fill.success and rpc.sent and jup.calls[-1][:2] == (SOL_MINT, USDC_MINT)
    finally:
        LiveExecutor.unchecked_routers = True
