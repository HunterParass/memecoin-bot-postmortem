"""The fee / rebate chain check (research/fees_rebates_check.py): its decoders on synthetic accounts, no network."""

import importlib.util
import struct
import sys
from pathlib import Path

from memebot.risk.costs import PUMPSWAP_FEE_TIERS_SOL

_spec = importlib.util.spec_from_file_location(
    "fees_rebates_check", Path(__file__).resolve().parents[1] / "research" / "fees_rebates_check.py")
frc = importlib.util.module_from_spec(_spec)
sys.modules["fees_rebates_check"] = frc
_spec.loader.exec_module(frc)


def _fees(lp: int, protocol: int, creator: int) -> bytes:
    return struct.pack("<QQQ", lp, protocol, creator)


def _fee_config(tiers: list[tuple[float, int, int, int]], stable: list | None = None) -> bytes:
    raw = frc.FEE_CONFIG_DISC + bytes([255]) + bytes(32) + _fees(25, 5, 0)
    for group in (tiers, stable or []):
        raw += struct.pack("<I", len(group))
        for mcap_sol, lp, protocol, creator in group:
            raw += int(mcap_sol * 1e9).to_bytes(16, "little") + _fees(lp, protocol, creator)
    return raw + _fees(1, 2, 3)


def _tiers_like_costs_py() -> list[tuple[float, int, int, int]]:
    """The on-chain shape of costs.py's table: a tier starts at the previous tier's upper bound; the first at 0."""
    lows = [0.0] + [up for up, _ in PUMPSWAP_FEE_TIERS_SOL]
    fees = [fee for _, fee in PUMPSWAP_FEE_TIERS_SOL] + [0.30]
    out = []
    for low, fee in zip(lows, fees):
        bps = round(fee * 100)
        out.append((low, 20, 5, bps - 25) if bps > 25 else (low, 20, 5, 5))
    out[0] = (0.0, 2, 93, 30)   # the first tier splits differently (1.25% all the same)
    return out


def test_fee_config_decodes_tiers_and_matches_the_cost_model():
    cfg = frc.decode_fee_config(_fee_config(_tiers_like_costs_py(), [(0.0, 1, 1, 1)]))
    assert cfg["flat_fees"] == {"lp_bps": 25, "protocol_bps": 5, "creator_bps": 0}
    assert len(cfg["fee_tiers"]) == len(PUMPSWAP_FEE_TIERS_SOL) + 1
    assert cfg["fee_tiers"][1] == {"mcap_sol": 420.0, "lp_bps": 20, "protocol_bps": 5, "creator_bps": 95}
    assert cfg["stable_fee_tiers"] == [{"mcap_sol": 0.0, "lp_bps": 1, "protocol_bps": 1, "creator_bps": 1}]
    assert cfg["exotic_flat_fees"] == {"lp_bps": 1, "protocol_bps": 2, "creator_bps": 3}
    assert frc.tiers_vs_cost_model(cfg["fee_tiers"]) == []


def test_a_changed_tier_is_reported():
    tiers = _tiers_like_costs_py()
    tiers[2] = (1470.0, 20, 5, 150)   # pump.fun raises the 1470-2460 SOL tier
    cfg = frc.decode_fee_config(_fee_config(tiers))
    diffs = frc.tiers_vs_cost_model(cfg["fee_tiers"])
    assert len(diffs) == 1 and diffs[0].startswith("tier 2:")


def test_pool_flags_and_short_accounts():
    raw = bytearray(8 + 1 + 2 + 32 * 6 + 8 + 32 + 1 + 1 + 16 + 8 + 1 + 1 + 8 + 8)
    raw[:8] = frc.POOL_DISC
    raw[243] = 1              # Mayhem
    raw[244] = 0              # not a cashback coin
    raw[270] = 1              # holder rewards
    struct.pack_into("<Q", raw, 261, 150)
    struct.pack_into("<QQ", raw, 271, 5_000_000, 7_000_000)
    pool = frc.decode_struct(bytes(raw), frc.POOL, frc.POOL_DISC)
    assert pool["is_mayhem_mode"] and not pool["is_cashback_coin"] and pool["is_holder_reward"]
    assert pool["creator_fee_bps"] == 150 and pool["protocol_fees"] == 5_000_000 and pool["creator_fees"] == 7_000_000
    # a pool written before the appended fields existed: the missing ones are simply absent (read as 0 / false)
    old = frc.decode_struct(bytes(raw[:261]), frc.POOL, frc.POOL_DISC)
    assert "creator_fee_bps" not in old and old["is_mayhem_mode"]


def test_wrong_discriminator_is_refused():
    try:
        frc.decode_fee_config(bytes(64))
    except ValueError:
        return
    raise AssertionError("a non-FeeConfig account decoded")
