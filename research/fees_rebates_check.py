"""Fees and rebates, read from the chain (Nov 8; research/FEES_REBATES_NOV08.md). Public RPC, 0.3 requests a second.

What it reads, mechanism data only (fee rates, flags, rent; no prices, no trade results):

1. pump.fun's fee program: the FeeConfig tiers both programs charge (the pump_fees IDL, pfeeUx...), against the table
   in memebot/risk/costs.py (PUMPSWAP_FEE_TIERS_SOL), and the two global configs' cashback / holder-reward switches.
2. A sample of recent graduations (the migration wallet's newest transactions, as boost_monitor_calibrate.py finds
   them): how many pools are cashback coins, holder-rewards coins, Mayhem, or carry a creator-set fee. A cashback coin
   is the only kind that pays a trader anything back, and no new one can be created since Sept 12.
3. The token-account rent the live closer reclaims after each sale (getMinimumBalanceForRentExemption), in points of
   a 0.05 SOL stake.
4. With --wallet: that wallet's unclaimed cashback on both programs (lamports in the pump UserVolumeAccumulator above
   its rent; the WSOL balance of the PumpSwap one's token account). No key is needed: a read only.

  python research/fees_rebates_check.py --n 30 [--wallet <pubkey>]
"""

from __future__ import annotations

import argparse
import asyncio
import base64
import collections
import struct
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from memebot.constants import (  # noqa: E402
    PUMP_AMM_PROGRAM,
    PUMP_PROGRAM,
    SOL_MINT,
    TOKEN_ACCOUNT_RENT_SOL,
    TOKEN_PROGRAM,
)
from memebot.data.pool_price import canonical_pool  # noqa: E402
from memebot.data.solana_rpc import SolanaRpc, derive_ata, derive_pda  # noqa: E402
from memebot.risk.costs import PUMPSWAP_FEE_TIERS_SOL  # noqa: E402
from memebot.strategy import buyback_watch as bw  # noqa: E402

PUMP_FEES_PROGRAM = "pfeeUxB6jkeY1Hxd7CsFCAjcbHA9rWtchMGdZ6VojVZ"
MIGRATION_WALLET = "9C4nRvhhVquCKATjDCx5FKvNS9PNgNqgyWy9AcoDjYv5"   # signs pump.fun's MigrateV2 (Oct 26)
FEE_CONFIG_DISC = bytes([143, 52, 146, 187, 219, 123, 76, 155])
POOL_DISC = bytes([241, 154, 109, 4, 17, 177, 109, 188])
LAMPORTS = 1e9
STAKE_SOL = 0.05   # the planned live stake: points are per cent of it

# Field lists copied from pump.fun's public IDLs (github.com/pump-fun/pump-public-docs at 639b87f, Oct 13 2026).
# Only flat types appear: bool u8 u16 u64 i64 u128 i128 pubkey, and "pubkey*N" for a fixed array.
PUMP_GLOBAL = (
    ("initialized", "bool"), ("authority", "pubkey"), ("fee_recipient", "pubkey"),
    ("initial_virtual_token_reserves", "u64"), ("initial_virtual_sol_reserves", "u64"),
    ("initial_real_token_reserves", "u64"), ("token_total_supply", "u64"), ("fee_basis_points", "u64"),
    ("withdraw_authority", "pubkey"), ("enable_migrate", "bool"), ("pool_migration_fee", "u64"),
    ("creator_fee_basis_points", "u64"), ("fee_recipients", "pubkey*7"), ("set_creator_authority", "pubkey"),
    ("admin_set_creator_authority", "pubkey"), ("create_v2_enabled", "bool"), ("whitelist_pda", "pubkey"),
    ("reserved_fee_recipient", "pubkey"), ("mayhem_mode_enabled", "bool"), ("reserved_fee_recipients", "pubkey*7"),
    ("is_cashback_enabled", "bool"), ("buyback_fee_recipients", "pubkey*8"), ("buyback_basis_points", "u64"),
    ("initial_virtual_quote_reserves", "u64"), ("whitelisted_quote_mints", "pubkey*1"),
    ("creator_fee_configurable", "bool"), ("max_configurable_creator_fee_bps", "u64"),
    ("holder_reward_claim_authority", "pubkey"), ("is_holder_reward_enabled", "bool"), ("max_curve_depth", "u8"),
)
AMM_GLOBAL_CONFIG = (
    ("admin", "pubkey"), ("lp_fee_basis_points", "u64"), ("protocol_fee_basis_points", "u64"),
    ("disable_flags", "u8"), ("protocol_fee_recipients", "pubkey*8"), ("coin_creator_fee_basis_points", "u64"),
    ("admin_set_coin_creator_authority", "pubkey"), ("whitelist_pda", "pubkey"), ("reserved_fee_recipient", "pubkey"),
    ("mayhem_mode_enabled", "bool"), ("reserved_fee_recipients", "pubkey*7"), ("is_cashback_enabled", "bool"),
    ("buyback_fee_recipients", "pubkey*8"), ("buyback_basis_points", "u64"), ("boost_authority", "pubkey"),
    ("boost_enabled", "bool"), ("creator_fee_configurable", "bool"), ("max_configurable_creator_fee_bps", "u64"),
)
POOL = (
    ("pool_bump", "u8"), ("index", "u16"), ("creator", "pubkey"), ("base_mint", "pubkey"), ("quote_mint", "pubkey"),
    ("lp_mint", "pubkey"), ("pool_base_token_account", "pubkey"), ("pool_quote_token_account", "pubkey"),
    ("lp_supply", "u64"), ("coin_creator", "pubkey"), ("is_mayhem_mode", "bool"), ("is_cashback_coin", "bool"),
    ("virtual_quote_reserves", "i128"), ("creator_fee_bps", "u64"), ("can_edit_creator_fee", "bool"),
    ("is_holder_reward", "bool"), ("protocol_fees", "u64"), ("creator_fees", "u64"),
)
SIZES = {"bool": 1, "u8": 1, "u16": 2, "u64": 8, "i64": 8, "u128": 16, "i128": 16, "pubkey": 32}


def decode_struct(raw: bytes, fields: tuple, disc: bytes | None = None) -> dict:
    """A flat Anchor struct after its 8-byte discriminator. Fields the account is too short for (appended since it
    was written) are left out, as pump.fun's docs say to read them."""
    if disc is not None and raw[:8] != disc:
        raise ValueError("not the expected account type")
    out: dict = {}
    off = 8
    for name, typ in fields:
        n = int(typ.split("*")[1]) if "*" in typ else 1
        base = typ.split("*")[0]
        size = SIZES[base] * n
        if off + size > len(raw):
            break
        if base == "pubkey":
            vals = [base64.b64encode(raw[off + 32 * i:off + 32 * (i + 1)]).decode() for i in range(n)]
            out[name] = vals if n > 1 else vals[0]
        elif base == "bool":
            out[name] = raw[off] == 1
        elif base in ("u128", "i128"):
            out[name] = int.from_bytes(raw[off:off + 16], "little", signed=base == "i128")
        else:
            fmt = {"u8": "<B", "u16": "<H", "u64": "<Q", "i64": "<q"}[base]
            out[name] = struct.unpack_from(fmt, raw, off)[0]
        off += size
    return out


def decode_fee_config(raw: bytes) -> dict:
    """FeeConfig (pump_fees IDL): flat fees, then the market-cap tiers (threshold in lamports, lp / protocol /
    creator bps), the stable-coin tiers and the exotic flat fees."""
    if raw[:8] != FEE_CONFIG_DISC:
        raise ValueError("not a FeeConfig account")
    off = 8 + 1 + 32
    fees = lambda o: dict(zip(("lp_bps", "protocol_bps", "creator_bps"), struct.unpack_from("<QQQ", raw, o)))  # noqa
    out = {"flat_fees": fees(off)}
    off += 24
    for key in ("fee_tiers", "stable_fee_tiers"):
        n = struct.unpack_from("<I", raw, off)[0]
        off += 4
        tiers = []
        for _ in range(n):
            threshold = int.from_bytes(raw[off:off + 16], "little")
            tiers.append({"mcap_sol": threshold / LAMPORTS, **fees(off + 16)})
            off += 40
        out[key] = tiers
    out["exotic_flat_fees"] = fees(off)
    return out


def tiers_vs_cost_model(tiers: list[dict]) -> list[str]:
    """Where the on-chain tiers differ from costs.py's table (each tier's upper bound and total fee in percent)."""
    diffs = []
    chain = [(tiers[i + 1]["mcap_sol"], (t["lp_bps"] + t["protocol_bps"] + t["creator_bps"]) / 100.0)
             for i, t in enumerate(tiers[:-1])]
    last = tiers[-1]
    chain_last = (last["lp_bps"] + last["protocol_bps"] + last["creator_bps"]) / 100.0
    for i, (up_to, fee) in enumerate(PUMPSWAP_FEE_TIERS_SOL):
        if i >= len(chain):
            diffs.append(f"costs.py tier {i}: no on-chain tier")
            continue
        c_up, c_fee = chain[i]
        if abs(c_up - up_to) > 1.0 or abs(c_fee - fee) > 0.0051:
            diffs.append(f"tier {i}: chain up to {c_up:.0f} SOL at {c_fee:.3f}% vs costs.py {up_to} at {fee}%")
    if len(chain) > len(PUMPSWAP_FEE_TIERS_SOL):
        diffs.append(f"chain has {len(chain) + 1} tiers, costs.py {len(PUMPSWAP_FEE_TIERS_SOL) + 1}")
    if abs(chain_last - 0.30) > 0.0051:
        diffs.append(f"top tier on chain {chain_last:.3f}% vs costs.py 0.30%")
    return diffs


def _raw(acc: dict | None) -> bytes | None:
    data = (acc or {}).get("data")
    try:
        return base64.b64decode(data[0]) if isinstance(data, list) and data else None
    except (TypeError, ValueError):
        return None


def coin_of(tx: dict) -> str | None:
    keys = set(bw._keys(tx))
    for m in sorted({b["mint"] for b in tx["meta"].get("postTokenBalances") or []} - {SOL_MINT}):
        if canonical_pool(m) in keys:
            return m
    return None


def pts(sol: float) -> str:
    return f"{sol:.6f} SOL = {100 * sol / STAKE_SOL:.2f} points of a {STAKE_SOL} SOL stake"


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=30, help="recent graduations to sample")
    ap.add_argument("--wallet", default=None, help="read this wallet's unclaimed cashback (no key needed)")
    ap.add_argument("--rps", type=float, default=0.3)
    ap.add_argument("--rpc", default="https://api.mainnet-beta.solana.com")
    args = ap.parse_args()
    rpc = SolanaRpc(args.rpc, args.rps, timeout_s=30, max_retries=6)
    rpc.max_retry_wait_s = 20.0
    try:
        # 1. the fee program and the two global configs
        addrs = [derive_pda([b"fee_config", PUMP_PROGRAM], PUMP_FEES_PROGRAM),
                 derive_pda([b"fee_config", PUMP_AMM_PROGRAM], PUMP_FEES_PROGRAM),
                 derive_pda([b"global"], PUMP_PROGRAM), derive_pda([b"global_config"], PUMP_AMM_PROGRAM)]
        res = await rpc.call("getMultipleAccounts", [addrs, {"encoding": "base64", "commitment": "confirmed"}])
        accs = (res or {}).get("value") or [None] * 4
        print("== 1. fee program (on-chain) ==")
        for label, acc in (("curve", accs[0]), ("PumpSwap", accs[1])):
            raw = _raw(acc)
            if raw is None:
                print(f"{label}: FeeConfig not found")
                continue
            cfg = decode_fee_config(raw)
            tiers = cfg["fee_tiers"]
            print(f"{label} FeeConfig: {len(tiers)} tiers, flat (non-pump pools) {cfg['flat_fees']}")
            for t in tiers[:3] + ([tiers[-1]] if len(tiers) > 3 else []):
                print(f"   from {t['mcap_sol']:.0f} SOL mcap: lp {t['lp_bps']} + protocol {t['protocol_bps']} + "
                      f"creator {t['creator_bps']} bps")
            if label == "curve":   # costs.py charges the curve one flat rate
                total = sum(tiers[0][k] for k in ("lp_bps", "protocol_bps", "creator_bps")) / 100.0
                flat = len(tiers) == 1 and total == 1.25
                print(f"   vs memebot/risk/costs.py (1.25% flat): {'MATCH' if flat else total}")
            else:
                diffs = tiers_vs_cost_model(tiers)
                print(f"   vs memebot/risk/costs.py: {'MATCH' if not diffs else '; '.join(diffs)}")
        g = decode_struct(_raw(accs[2]) or b"", PUMP_GLOBAL) if _raw(accs[2]) else {}
        c = decode_struct(_raw(accs[3]) or b"", AMM_GLOBAL_CONFIG) if _raw(accs[3]) else {}
        print("pump Global:", {k: g.get(k) for k in ("fee_basis_points", "creator_fee_basis_points",
                                                     "buyback_basis_points", "is_cashback_enabled",
                                                     "is_holder_reward_enabled", "creator_fee_configurable",
                                                     "max_configurable_creator_fee_bps")})
        print("PumpSwap GlobalConfig:", {k: c.get(k) for k in ("lp_fee_basis_points", "protocol_fee_basis_points",
                                                               "coin_creator_fee_basis_points", "buyback_basis_points",
                                                               "is_cashback_enabled", "boost_enabled",
                                                               "creator_fee_configurable")})

        # 3. rent (cheap; before the slow sample)
        rent = int(await rpc.call("getMinimumBalanceForRentExemption", [165])) / LAMPORTS
        print("\n== 3. token-account rent the closer reclaims ==")
        print(f"rent for a 165-byte token account: {pts(rent)} "
              f"(constants.TOKEN_ACCOUNT_RENT_SOL {TOKEN_ACCOUNT_RENT_SOL})")

        # 4. a wallet's unclaimed cashback
        if args.wallet:
            print(f"\n== 4. unclaimed cashback of {args.wallet[:8]}... ==")
            uva_pump = derive_pda([b"user_volume_accumulator", args.wallet], PUMP_PROGRAM)
            uva_amm = derive_pda([b"user_volume_accumulator", args.wallet], PUMP_AMM_PROGRAM)
            ata_amm = derive_ata(uva_amm, SOL_MINT, TOKEN_PROGRAM)
            res = await rpc.call("getMultipleAccounts", [[uva_pump, ata_amm], {"encoding": "base64"}])
            acc_pump, acc_ata = ((res or {}).get("value") or [None, None])[:2]
            if acc_pump is None:
                print("curve: no volume accumulator yet (the wallet never traded with the v2/v3 instructions)")
            else:
                size = len(_raw(acc_pump) or b"")
                keep = int(await rpc.call("getMinimumBalanceForRentExemption", [size])) / LAMPORTS
                print(f"curve: {pts(max(0.0, acc_pump['lamports'] / LAMPORTS - keep))} claimable")
            amt = bw.token_amount(acc_ata)
            print("PumpSwap: no cashback token account" if amt is None
                  else f"PumpSwap: {pts(amt / LAMPORTS)} claimable")

        # 2. recent graduations: which kinds of coin graduate now
        print(f"\n== 2. {args.n} recent graduations (flags only) ==")
        sigs = await rpc.get_signatures(MIGRATION_WALLET, 1000)
        now = time.time()
        old = [s for s in sigs if s.get("err") is None and s.get("blockTime") and now - s["blockTime"] > 900]
        picks = old[:: max(1, len(old) // args.n)][: args.n]
        mints = []
        for s in picks:
            tx = await rpc.get_transaction(s["signature"])
            m = coin_of(tx) if tx else None
            if m:
                mints.append(m)
        pools = await rpc.get_multiple_accounts_parsed([canonical_pool(m) for m in mints])
        rows = []
        for acc in pools:
            raw = _raw(acc)
            if raw is None or acc.get("owner") != PUMP_AMM_PROGRAM:
                continue
            rows.append(decode_struct(raw, POOL, POOL_DISC))
        if old:
            span = (old[0]["blockTime"] - old[-1]["blockTime"]) / 3600
            print(f"migration wallet: {len(old)} transactions over {span:.1f} h; {len(mints)} coins found, "
                  f"{len(rows)} pools read")
        kinds = collections.Counter()
        for r in rows:
            kinds["cashback"] += r.get("is_cashback_coin", False)
            kinds["holder rewards"] += r.get("is_holder_reward", False)
            kinds["Mayhem"] += r.get("is_mayhem_mode", False)
            kinds["creator-set fee"] += r.get("creator_fee_bps", 0) > 0
            kinds["plain"] += not (r.get("is_cashback_coin") or r.get("is_holder_reward") or r.get("is_mayhem_mode")
                                   or r.get("creator_fee_bps", 0))
        for k in ("plain", "holder rewards", "cashback", "Mayhem", "creator-set fee"):
            print(f"   {k:>16}: {kinds[k]} of {len(rows)}")
        kept = [(r.get("protocol_fees", 0) + r.get("creator_fees", 0)) / LAMPORTS for r in rows]
        if kept:
            print(f"   fees waiting in the pool (unswept): median {sorted(kept)[len(kept) // 2]:.4f} SOL")
    finally:
        await rpc.close()


if __name__ == "__main__":
    asyncio.run(main())
