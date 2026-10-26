"""The real-money path after pump.fun's unannounced Oct 19 redeploy (research/LIVE_PATH_OCT26.md): every assumption
the bot makes about the curve, PumpSwap and fee programs, checked on accounts, transactions and Jupiter routes recorded
from mainnet on Oct 26 (tests/fixtures/pump_accounts_oct26.json, pump_txs_oct26.json, jupiter_build_oct26.json).
The transactions are read for their structure only: no price or return is computed from them."""

import base64
import importlib.util
import struct
from pathlib import Path

import pytest
from base58 import b58decode
from solders.pubkey import Pubkey

from memebot.constants import (
    PUMP_AMM_PROGRAM,
    PUMP_CURVE_K,
    PUMP_INITIAL_REAL_TOKENS,
    PUMP_INITIAL_VIRTUAL_SOL,
    PUMP_INITIAL_VIRTUAL_TOKENS,
    PUMP_PROGRAM,
    SOL_MINT,
    TOKEN_2022_PROGRAM,
    TOKEN_ACCOUNT_RENT_SOL,
    TOKEN_PROGRAM,
)
from memebot.data.pool_price import (
    POOL_BOOST_SOL,
    VIRTUAL_QUOTE_OFFSET,
    bonding_curve_address,
    canonical_pool,
    decode_curve,
    mint_problem,
    pool_kept_fees_sol,
    pool_virtual_quote_sol,
)
from memebot.data.pumpswap_config import decode_config, deployed_slot, program_data_address
from memebot.data.solana_rpc import derive_ata, parse_mint_account
from memebot.execution.live import _complete, fill_from_tx
from memebot.execution.route_build import (
    JUP_ROUTE_V2,
    JUP_SHARED_V2,
    POOL_TRADES,
    UnsafeRoute,
    _anchor,
    assemble,
    token_accounts,
)

from .conftest import load_fixture

ROOT = Path(__file__).resolve().parent.parent
BOOST_AUTHORITY = "HTVZVEQMBsNanubDPTs3CxDAEGNFQHJY8c1441iy2S5r"   # pump.fun's buyback agent (GlobalConfig, byte 907)
OCT_19_SLOTS = {"pump.fun curve": 458921440, "PumpSwap": 458921517, "pump.fun fees": 456132171}
ANCHOR_EVENT_TAG = bytes.fromhex("e445a52e51cb9a1d")   # emit_cpi!: an event as an inner instruction


def research(name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / "research" / f"{name}.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def raw(acc: dict) -> bytes:
    return base64.b64decode(acc["data"][0])


def keys_of(tx: dict) -> list[str]:
    msg = tx["transaction"]["message"]
    keys = [k if isinstance(k, str) else k["pubkey"] for k in msg["accountKeys"]]
    loaded = tx["meta"].get("loadedAddresses") or {}
    return keys + list(loaded.get("writable") or []) + list(loaded.get("readonly") or [])


def instructions(tx: dict, program: str) -> list[tuple[bytes, list[str]]]:
    """(data, accounts) of the top-level instructions of `program`."""
    keys = keys_of(tx)
    return [(b58decode(ix["data"]), [keys[i] for i in ix["accounts"]])
            for ix in tx["transaction"]["message"]["instructions"] if keys[ix["programIdIndex"]] == program]


def inner(tx: dict) -> list[tuple[str, bytes]]:
    keys = keys_of(tx)
    return [(keys[ix["programIdIndex"]], b58decode(ix["data"])) for g in tx["meta"].get("innerInstructions") or []
            for ix in g["instructions"] if ix.get("data")]


def test_the_program_slot_watch_reads_the_oct_19_deploys():
    """The hourly watch (engine.program_watch_once) reads each program's ProgramData slot: the Oct 19 redeploy of the
    curve and PumpSwap (and the Oct 12 one of the fee program) are what it shows, and no newer one as of Oct 26."""
    fx = load_fixture("pump_accounts_oct26.json")["programs"]
    for name, slot in OCT_19_SLOTS.items():
        p = fx[name]
        assert program_data_address(raw(p["account"])) == p["program_data"]
        assert deployed_slot(raw(p["program_data_head"])) == slot


def test_pumpswap_global_config_still_decodes_the_boost_switch_and_its_authority():
    fx = load_fixture("pump_accounts_oct26.json")["pumpswap_global_config"]
    data = raw(fx["account"])
    assert len(data) == 949
    assert decode_config(data) == {"lp_fee_bps": 20, "protocol_fee_bps": 5, "coin_creator_fee_bps": 5,
                                   "buyback_bps": 5000, "boost_authority": BOOST_AUTHORITY, "boost_enabled": True}
    # the IDL's boost_authority (pubkey at 907, right before boost_enabled at 939) is the agent whose buys the engine
    # times the BOOST sale on
    assert str(Pubkey.from_bytes(data[907:939])) == BOOST_AUTHORITY


def test_the_curve_program_keeps_the_standard_curve_parameters():
    """pump.fun's Global account: the curve the trigger math assumes (30 SOL x 1.073B tokens, 793.1M real)."""
    data = raw(load_fixture("pump_accounts_oct26.json")["pump_global"]["account"])
    v_tok, v_sol, real_tok, supply = struct.unpack_from("<4Q", data, 73)
    assert (v_tok / 1e6, v_sol / 1e9, real_tok / 1e6, supply / 1e6) == \
        (PUMP_INITIAL_VIRTUAL_TOKENS, PUMP_INITIAL_VIRTUAL_SOL, PUMP_INITIAL_REAL_TOKENS, 1e9)
    assert struct.unpack_from("<Q", data, 105)[0] == 95   # the protocol's 0.95% (the creator's 0.30% is the fee tier's)


def test_curve_pool_and_mint_accounts_decode_after_the_redeploy():
    fx = load_fixture("pump_accounts_oct26.json")
    # a curve mid-way: 166 bytes (the IDL's size, unchanged by the Oct 19 redeploy), the standard SOL curve
    live = fx["live_curve"]
    data = raw(live["account"])
    assert len(data) == 166 and live["account"]["owner"] == PUMP_PROGRAM
    assert bonding_curve_address(live["mint"]) == live["curve"]
    cp = decode_curve(live["account"]["data"][0])
    assert cp is not None and not cp.complete and not cp.mayhem and cp.creator_fee_bps == 0
    assert cp.v_sol > PUMP_INITIAL_VIRTUAL_SOL and cp.price_sol > 0
    assert abs(cp.v_sol * (cp.v_sol / cp.price_sol) / PUMP_CURVE_K - 1) < 0.02
    # a graduated coin's curve: complete, its reserves zero (no curve price, as the engine expects)
    done = decode_curve(fx["paid_curve"]["account"]["data"][0])
    assert done.complete and done.v_sol == 0 and done.price_sol == 0
    # its canonical PumpSwap pool: 301 bytes now (the IDL's 287 plus 14 reserved bytes); the virtual SOL (i128 at 245)
    # and the kept fees (271) still read, and together they are the BOOST
    pool = fx["paid_pool"]
    data = raw(pool["account"])
    assert len(data) == 301 and data[287:] == bytes(14) and pool["account"]["owner"] == PUMP_AMM_PROGRAM
    assert canonical_pool(pool["mint"]) == pool["pool"]
    assert str(Pubkey.from_bytes(data[43:75])) == pool["mint"] and str(Pubkey.from_bytes(data[75:107])) == SOL_MINT
    virtual, kept = pool_virtual_quote_sol(pool["account"]), pool_kept_fees_sol(pool["account"])
    assert virtual is not None and kept >= 0 and abs(virtual + kept - POOL_BOOST_SOL) < 0.02
    assert VIRTUAL_QUOTE_OFFSET == 245
    # the pool's vaults are its associated token accounts (Token-2022 for the coin, SPL Token for SOL): what
    # PoolPriceWatcher._discover derives and verifies
    assert str(Pubkey.from_bytes(data[139:171])) == derive_ata(pool["pool"], pool["mint"], TOKEN_2022_PROGRAM)
    assert str(Pubkey.from_bytes(data[171:203])) == derive_ata(pool["pool"], SOL_MINT, TOKEN_PROGRAM)
    # the mint: Token-2022 with the metadata extensions only, 6 decimals, authorities revoked
    mi = parse_mint_account(live["mint"], live["mint_account"])
    assert mint_problem(live["mint_account"]) is None and mi.is_token2022 and mi.decimals == 6
    assert set(mi.extensions) == {"metadataPointer", "tokenMetadata"}


def test_todays_jupiter_build_routes_pass_the_signing_guard():
    """Jupiter's /build on Oct 26: route_v2 for the curve and the PumpSwap pool, a shared multi-leg route for a big
    sale. Each passes check_route as the executor assembles it, and the on-chain amount limit is read from it."""
    fx = load_fixture("jupiter_build_oct26.json")
    me = fx["taker"]
    cases = (("curve_buy", (SOL_MINT, fx["curve_coin"]), 50_000_000), ("curve_sell", (fx["curve_coin"], SOL_MINT),
             1_000_000_000), ("pool_buy", (SOL_MINT, fx["pool_coin"]), 50_000_000),
             ("pool_sell", (fx["pool_coin"], SOL_MINT), 1_000_000_000))
    for name, mints, amount in cases:
        resp = fx[name]
        assert base64.b64decode(resp["swapInstruction"]["data"])[:8] in (JUP_ROUTE_V2, JUP_SHARED_V2)
        swap = assemble(resp, me, 300_000, 0.0001, mints=mints, max_in=amount)
        assert swap.min_out == int(resp["otherAmountThreshold"]) > 0 and swap.in_amount == amount
        assert swap.route[0] == ("Pump.fun" if name.startswith("curve") else "Pump.fun Amm" if name == "pool_buy"
                                 else "Meteora DLMM")
        with pytest.raises(UnsafeRoute, match="may take|lamports out of the wallet"):
            assemble(resp, me, 300_000, 0.0001, mints=mints, max_in=amount - 1)


def test_a_graduation_still_creates_the_canonical_pool_the_bot_derives():
    tx = load_fixture("pump_txs_oct26.json")["migration"]["tx"]
    assert tx["meta"]["err"] is None
    [(data, accs)] = [(d, a) for d, a in instructions(tx, PUMP_PROGRAM) if d[:8] == _anchor("migrate")]
    mint, curve, pool = accs[2], accs[3], accs[9]
    assert curve == bonding_curve_address(mint) and pool == canonical_pool(mint)
    assert any(p == PUMP_AMM_PROGRAM and d[:8] == _anchor("create_pool") for p, d in inner(tx))


def test_the_buyback_agent_burns_from_the_pool_as_the_sale_timing_assumes():
    """boost_buy_and_burn by the boost authority: SOL into the pool's quote vault, the coin burned straight out of
    the pool's base vault (a Token-2022 Burn), so the mint's supply and the pool's tokens fall together, which is
    what engine.py's agent-buy detection (#263) reads."""
    fx = load_fixture("pump_txs_oct26.json")["buyback"]["tx"]
    assert fx["meta"]["err"] is None and keys_of(fx)[0] == BOOST_AUTHORITY
    [(data, accs)] = instructions(fx, PUMP_AMM_PROGRAM)
    assert data[:8] == _anchor("boost_buy_and_burn") and accs[1] == BOOST_AUTHORITY
    pool, mint = accs[0], accs[3]
    assert canonical_pool(mint) == pool and accs[4] == SOL_MINT
    base_vault = derive_ata(pool, mint, TOKEN_2022_PROGRAM)
    keys = keys_of(fx)
    pre = {b["accountIndex"]: int(b["uiTokenAmount"]["amount"]) for b in fx["meta"]["preTokenBalances"]}
    post = {b["accountIndex"]: int(b["uiTokenAmount"]["amount"]) for b in fx["meta"]["postTokenBalances"]}
    i = keys.index(base_vault)
    assert post[i] < pre[i]
    assert any(p == TOKEN_2022_PROGRAM and d[:1] == bytes([8]) for p, d in inner(fx))   # Burn
    ms = research("margin_study")
    events = [ms.decode_amm_event(p) for p in ms.event_payloads(fx)]
    assert [e["side"] for e in events if e] == ["buy", "buy"]   # the BuyEvent, logged and emitted


def test_the_research_trade_event_decoder_survives_the_appended_quote_transfer_fee():
    """pump-sdk 4.2.0 (Oct 19) appended quote_transfer_fee (u64) to TradeEvent; everything before it, which the
    research reads (fees, flags, the instruction's name), keeps its offset."""
    tx = load_fixture("pump_txs_oct26.json")["curve_trade"]["tx"]
    ms, ca = research("margin_study"), research("cost_audit_study")
    payloads = [p for p in ms.event_payloads(tx) if p[:8] == ca.TRADE_EVENT]
    assert payloads
    ev = ca.decode_trade_event(payloads[0])
    assert ev["is_buy"] and ev["fee_bps"] == 95 and ev["creator_fee_bps"] == 30 and ev["cashback_bps"] == 0
    assert ev["ix"] == "buy_exact_quote_in"
    assert struct.unpack_from("<Q", payloads[0], len(payloads[0]) - 8)[0] == 0   # quote_transfer_fee: SOL has none
    # the trade itself used the v3 instruction (Oct 8): the guard knows only the plain ones, so a route calling such
    # an instruction directly is refused, never misread (Jupiter's routes call pump.fun from inside its program)
    [(data, _)] = instructions(tx, PUMP_PROGRAM)
    assert data[:8] == _anchor("buy_exact_quote_in_v3") and data[:8] not in POOL_TRADES


def test_a_fill_is_still_read_from_a_landed_transactions_record():
    fx = load_fixture("pump_txs_oct26.json")["jupiter_buy"]
    tx, mint = fx["tx"], fx["mint"]
    owner = keys_of(tx)[0]
    assert _complete(tx) and tx["version"] == 0
    meas = fill_from_tx(tx, owner, mint, token_accounts(owner, mint))
    assert meas["err"] is None and meas["d_raw"] > 0 and meas["d_lamports"] < 0 and meas["decimals"] == 6
    assert meas["fee"] == tx["meta"]["fee"] and meas["rent"] in (0, int(TOKEN_ACCOUNT_RENT_SOL * 1e9))
