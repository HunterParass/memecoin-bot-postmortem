"""Direct pump.fun instructions (memebot.execution.pump_direct) against recorded live data of Nov 8 2026. No network.

The fixture holds three live transactions by other wallets (a v1 curve `buy`, a PumpSwap `sell`, a curve `sell_v2`),
the accounts the builders read (pump.fun's Global, a bonding curve, PumpSwap's GlobalConfig, two pools) and the messages
the probe built and simulated (research/direct_swap_probe.py). Structure only: no BOOST-rule outcome is in it.
"""

import base64
import json
from pathlib import Path

import base58
import pytest
from solders.message import MessageV0
from solders.transaction import VersionedTransaction

from memebot.constants import (
    PUMP_AMM_PROGRAM,
    PUMP_PROGRAM,
    SOL_MINT,
    TOKEN_2022_PROGRAM,
    TOKEN_PROGRAM,
)
from memebot.data.solana_rpc import derive_ata
from memebot.execution import pump_direct as pd
from memebot.execution.route_build import UnsafeRoute, check_route

FIX = json.loads((Path(__file__).parent / "fixtures" / "pump_direct_nov08.json").read_text())
BLOCKHASH = "11111111111111111111111111111111"
DIBJ = "DibJB8nE7LJNfm9HNpSeUBYEmq52P8eE4TjA51yEpump"
H52U = "H52uyrT2F2YCdV1ycrV1Zi3wkKk2UP4Kb3NhMteupump"
H52U_POOL = "AAWhs64558DR9aY4PneMVDER7iVWi2Ek8UeBqGhkoPri"
DKB2 = "DKb2jDPYRUYZLXhk8HD7kv8qtrBED6cntS4pKApspump"
DKB2_POOL = "3w7cHYbbuPXBP642bZT29CmAMhcRFHNGPNsJ9JGvXZux"


def raw(address: str) -> bytes:
    return base64.b64decode(FIX["accounts"][address])


def live_ix(key: str) -> tuple[list[str], bytes, dict]:
    """A live transaction's pump.fun / PumpSwap instruction: its accounts, data and the message's writable flags."""
    tx = FIX["live"][key]["tx"]
    msg = tx["transaction"]["message"]
    la = tx["meta"].get("loadedAddresses") or {}
    keys = msg["accountKeys"] + la.get("writable", []) + la.get("readonly", [])
    hdr = msg["header"]
    n_static = len(msg["accountKeys"])
    writable = {}
    for i, k in enumerate(keys):
        if i < n_static:
            w = (i < hdr["numRequiredSignatures"] - hdr["numReadonlySignedAccounts"]) or \
                (hdr["numRequiredSignatures"] <= i < n_static - hdr["numReadonlyUnsignedAccounts"])
        else:
            w = i < n_static + len(la.get("writable", []))
        writable[k] = writable.get(k, False) or w
    inner = [i for grp in (tx["meta"].get("innerInstructions") or []) for i in grp["instructions"]]
    for ix in msg["instructions"] + inner:
        prog = keys[ix["programIdIndex"]]
        if prog in (PUMP_PROGRAM, PUMP_AMM_PROGRAM) and len(ix["accounts"]) >= 14:
            return [keys[i] for i in ix["accounts"]], base58.b58decode(ix["data"]), writable
    raise AssertionError("no trade instruction in the fixture")


def metas_of(ix) -> list[tuple[str, bool]]:
    return [(str(m.pubkey), m.is_writable) for m in ix.accounts]


# ---- account layouts and derivations against the chain ---------------------------------------------------------

def test_global_decodes_the_recipients_pump_fun_names():
    recipients = pd.global_fee_recipients(raw(pd.PUMP_GLOBAL))
    assert len(recipients) == 8
    # the reserved recipient is what the live v1 buy named (and the only one the simulation accepted)
    assert recipients[-1] == "GesfTA3X2arioaHp8bbKdjG9vJtskViWACZoYvxp4twS" == live_ix("curve_buy_v1")[0][1]
    # the zero-fee trader of Nov 8 is Global's whitelisted account
    assert pd.global_whitelist(raw(pd.PUMP_GLOBAL)) == live_ix("curve_buy_v1")[0][6]


def test_buyback_vaults_are_the_fee_programs_pdas():
    # the SDK's static list and Global's buyback_fee_recipients are the same eight PDAs
    assert pd.BUYBACK_VAULTS[2] == "GXPFM2caqTtQYC2cJ5yJRi9VDkpsYZXzYdwYpGnLmtDL"
    g = raw(pd.PUMP_GLOBAL)
    from solders.pubkey import Pubkey
    on_chain = [str(Pubkey.from_bytes(g[o:o + 32])) for o in range(741, 741 + 256, 32)]   # buyback_fee_recipients[8]
    assert on_chain == list(pd.BUYBACK_VAULTS)


def test_config_decodes_the_protocol_fee_recipient_the_live_sale_named():
    recipients = pd.config_protocol_fee_recipients(raw(pd.AMM_GLOBAL_CONFIG))
    assert len(recipients) == 8
    assert live_ix("pool_sell_v1")[0][9] in recipients


def test_curve_state_decodes():
    c = pd.decode_curve_state(DIBJ, raw(pd.derive_pda([b"bonding-curve", DIBJ], PUMP_PROGRAM)))
    assert c.creator == "3KUPHmuVVqBUx3kYmkhec5AGvDBvwqHcEKVgqAHxB8kj" and not c.complete and not c.cashback
    # this curve's virtual SOL (19.2) sits under the 30 SOL start while its initial_virtual_quote field says 30: a
    # curve pump.fun's own program adjusted (the bot's decode_curve skips it as non-standard); the builder only needs
    # the reserves as they are
    assert (c.virtual_sol, c.virtual_tokens, c.real_tokens) == (19_203_314_433, 1_068_479_004_572_538,
                                                                788_579_004_572_538)


def test_pool_state_decodes_and_matches_the_live_sale():
    p = pd.decode_pool_state(H52U_POOL, raw(H52U_POOL))
    accs, _, _ = live_ix("pool_sell_v1")
    assert (p.base_mint, p.quote_mint) == (H52U, SOL_MINT)
    assert (p.base_vault, p.quote_vault) == (accs[7], accs[8])
    assert pd.derive_pda([b"creator_vault", p.coin_creator], PUMP_AMM_PROGRAM) == accs[18]
    assert not p.cashback


def test_curve_buy_accounts_reproduce_the_live_v1_buy():
    accs, data, writable = live_ix("curve_buy_v1")
    curve = pd.decode_curve_state(DIBJ, raw(pd.derive_pda([b"bonding-curve", DIBJ], PUMP_PROGRAM)))
    user = accs[6]
    ix = pd.curve_buy_ix(user, curve, TOKEN_2022_PROGRAM, accs[1], "GXPFM2caqTtQYC2cJ5yJRi9VDkpsYZXzYdwYpGnLmtDL",
                         amount=1, limit=1)
    ours = metas_of(ix)
    # the 16 IDL accounts and the buyback vault match the live instruction exactly, flags included (the wrapper marked
    # the global volume accumulator, index 12, writable; the IDL and the accepted simulation have it read-only); the
    # wrapper passed another account where the SDK passes bonding-curve-v2 (the program accepted both in simulation)
    assert [k for k, _ in ours[:16]] == accs[:16]
    flags = [(k, w, writable[k]) for i, (k, w) in enumerate(ours[:16]) if i != 12 and w != writable[k]]
    assert not flags, flags
    assert ours[17] == (accs[17], True)
    assert data[:8] == pd.IX_BUY and ix.data[:8] == pd.IX_BUY


def test_pool_sell_accounts_reproduce_the_live_sale():
    accs, data, writable = live_ix("pool_sell_v1")
    pool = pd.decode_pool_state(H52U_POOL, raw(H52U_POOL))
    base_in, min_out = int.from_bytes(data[8:16], "little"), int.from_bytes(data[16:24], "little")
    ix = pd.pool_sell_ix(accs[1], pool, TOKEN_2022_PROGRAM, accs[9], "GXPFM2caqTtQYC2cJ5yJRi9VDkpsYZXzYdwYpGnLmtDL",
                         base_in, min_out)
    ours = metas_of(ix)
    assert [k for k, _ in ours] == accs            # all 24: 21 IDL accounts, pool-v2, the vault and its wSOL account
    assert all(w == writable[k] for k, w in ours), [(k, w, writable[k]) for k, w in ours if w != writable[k]]
    assert bytes(ix.data) == data                  # discriminator and the two u64 arguments


def test_curve_quote_matches_the_program():
    # the simulated direct buy and Jupiter's route both received this many tokens for the quoted SOL
    curve = pd.decode_curve_state(DIBJ, raw(pd.derive_pda([b"bonding-curve", DIBJ], PUMP_PROGRAM)))
    got = FIX["results"]["curve"][0]["token_change_raw"]
    quote = curve.tokens_for_sol(FIX["direct_buy"]["sol_in"])
    assert abs(quote - got) / got < 1e-6
    assert curve.sol_for_tokens(quote) <= FIX["direct_buy"]["sol_in"] * 10_000 // (10_000 + pd.CURVE_FEE_BPS) + 1


# ---- whole transactions: the guard, the recorded simulations ----------------------------------------------------

def test_buy_transaction_passes_the_guard_and_matches_the_simulated_message():
    f = FIX["direct_buy"]
    curve = pd.decode_curve_state(DIBJ, raw(pd.derive_pda([b"bonding-curve", DIBJ], PUMP_PROGRAM)))
    recorded = VersionedTransaction.from_bytes(base64.b64decode(f["message_b64"])).message
    assert isinstance(recorded, MessageV0)
    swap = pd.buy_transaction(f["payer"], curve, TOKEN_2022_PROGRAM, f["fee_recipient"], pd.BUYBACK_VAULTS[0],
                              f["sol_in"], 1000, str(recorded.recent_blockhash), 300_000, 0.0001)
    assert bytes(swap.message) == bytes(recorded)       # what was simulated is what the builder builds
    assert f["sim_err"] is None and 80_000 < f["sim_cu"] < 95_000
    assert swap.swap_at == 3 and swap.in_amount == f["sol_in"]


def test_sell_transaction_passes_the_guard_and_matches_the_simulated_messages():
    for key in ("direct_sell", "direct_sell_close"):
        f = FIX[key]
        pool = pd.decode_pool_state(DKB2_POOL, raw(DKB2_POOL))
        recorded = VersionedTransaction.from_bytes(base64.b64decode(f["message_b64"])).message
        swap = pd.sell_transaction(f["payer"], pool, TOKEN_2022_PROGRAM, f["protocol_fee_recipient"],
                                   pd.BUYBACK_VAULTS[0], f["base_in"], f["min_out"], str(recorded.recent_blockhash),
                                   300_000, 0.0001, close_token_account=f["close"])
        assert bytes(swap.message) == bytes(recorded)
        assert f["sim_err"] is None and 80_000 < f["sim_cu"] < 95_000
        n_ix = len(swap.message.instructions)
        assert n_ix == (6 if f["close"] else 5)          # budget x2, wSOL account, sell, close wSOL (, close coin)


def test_guard_refuses_a_sale_that_pays_someone_else():
    f = FIX["direct_sell"]
    pool = pd.decode_pool_state(DKB2_POOL, raw(DKB2_POOL))
    good = pd.sell_transaction(f["payer"], pool, TOKEN_2022_PROGRAM, f["protocol_fee_recipient"], pd.BUYBACK_VAULTS[0],
                               f["base_in"], f["min_out"], BLOCKHASH, 300_000, 0.0001)
    # the same instructions with the wSOL account closed to another wallet: refused before signing
    ixs = list(good.message.instructions)
    other = "9hR7bnjkgHFyhDEujQgQQwxpXEDqWPztBAeaxWF7ULSf"
    from solders.pubkey import Pubkey
    bad_close = pd.close_account_ix(derive_ata(f["payer"], SOL_MINT), other)
    bad_close = pd.Instruction(bad_close.program_id, bad_close.data, [bad_close.accounts[0],
                               pd._meta(other, writable=True), pd._meta(f["payer"], signer=True)])
    rebuilt = [pd.compute_budget_ixs(300_000, 0.0001)[0], pd.compute_budget_ixs(300_000, 0.0001)[1],
               pd.create_ata_ix(f["payer"], f["payer"], SOL_MINT, TOKEN_PROGRAM),
               pd.pool_sell_ix(f["payer"], pool, TOKEN_2022_PROGRAM, f["protocol_fee_recipient"], pd.BUYBACK_VAULTS[0],
                               f["base_in"], f["min_out"]), bad_close]
    msg = MessageV0.try_compile(Pubkey.from_string(f["payer"]), rebuilt, [], good.message.recent_blockhash)
    with pytest.raises(UnsafeRoute):
        check_route(msg, [], f["payer"], (DKB2, SOL_MINT), swap_at=3, max_in=f["base_in"], min_out=f["min_out"])
    assert len(ixs) == 5


def test_guard_holds_the_builders_limits():
    f = FIX["direct_sell"]
    pool = pd.decode_pool_state(DKB2_POOL, raw(DKB2_POOL))
    swap = pd.sell_transaction(f["payer"], pool, TOKEN_2022_PROGRAM, f["protocol_fee_recipient"], pd.BUYBACK_VAULTS[0],
                               f["base_in"], f["min_out"], BLOCKHASH, 300_000, 0.0001)
    with pytest.raises(UnsafeRoute):     # the order wants more out than the instruction guarantees
        check_route(swap.message, [], f["payer"], (DKB2, SOL_MINT), swap_at=swap.swap_at, max_in=f["base_in"],
                    min_out=f["min_out"] * 2)
    with pytest.raises(UnsafeRoute):     # the instruction may take more than the order allows
        check_route(swap.message, [], f["payer"], (DKB2, SOL_MINT), swap_at=swap.swap_at, max_in=f["base_in"] - 1,
                    min_out=f["min_out"])


def test_builders_refuse_what_they_cannot_trade():
    curve = pd.decode_curve_state(DIBJ, raw(pd.derive_pda([b"bonding-curve", DIBJ], PUMP_PROGRAM)))
    with pytest.raises(pd.DirectBuildError):
        pd.curve_buy_ix("3KUPHmuVVqBUx3kYmkhec5AGvDBvwqHcEKVgqAHxB8kj", curve, TOKEN_2022_PROGRAM,
                        "GesfTA3X2arioaHp8bbKdjG9vJtskViWACZoYvxp4twS", "11111111111111111111111111111111", 1, 1)
    pool = pd.decode_pool_state(DKB2_POOL, raw(DKB2_POOL))
    usdc = pd.PoolState(pool.pool, pool.base_mint, "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v", pool.base_vault,
                        pool.quote_vault, pool.coin_creator, False)
    with pytest.raises(pd.DirectBuildError):
        pd.pool_sell_ix("3KUPHmuVVqBUx3kYmkhec5AGvDBvwqHcEKVgqAHxB8kj", usdc, TOKEN_2022_PROGRAM,
                        "JCRGumoE9Qi5BBgULTgdgTLjSgkCMSbF62ZZfGs84JeU", pd.BUYBACK_VAULTS[0], 1, 1)
    with pytest.raises(pd.DirectBuildError):
        pd.token_program_of(PUMP_PROGRAM)


def test_recorded_fees_at_the_sale_window_are_the_second_tier():
    # 3 sales on a boosted pool ~290 s after its creation (market cap above 420 SOL): 1.20%, not the model's 1.25%
    for row in FIX["pool_fees_at_290s"]:
        assert row["fee_pct"] == pytest.approx(1.2, abs=0.001)
        assert row["lp_bps"] + row["protocol_bps"] + row["creator_bps"] == 120


def test_direct_and_jupiter_fills_agree_to_the_lamport():
    for side in ("curve", "pool"):
        direct, jup = FIX["results"][side]
        assert direct["err"] is None and jup["err"] is None
        assert direct["sol_change"] == pytest.approx(jup["sol_change"], abs=1e-9)
        assert direct["token_change_raw"] == jup["token_change_raw"]
